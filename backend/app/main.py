"""REST API (docs/openapi.yaml). 127.0.0.1 전용 로컬 도구이며 외부 서비스를 호출하지 않는다."""
from __future__ import annotations

import hashlib
import io
import logging
import re
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, NamedTuple
from urllib.parse import quote
from uuid import UUID, uuid4

from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session
from starlette.datastructures import Headers
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import config
from app.database import SessionLocal, empty_wal, get_db, init_db
from app.files import clean_up_at_start, delete_noted, removed_unless_saved
from app.models import domain as m
from app.schemas.dto import AnalysisCreate, CaptureState, ConsentControl, ConsentInputSave, CorrectionCreate, FindingStatus, HtmlCreate, InitialState, ProjectCreate, ReviewSave, SlotCreate, state_needs_a_checkbox
from app.services import html_remediator, html_review, pipeline, report, review_scope, rule_engine
from app.services.html_remediator import Source
from app.storage_lock import ALREADY_RUNNING, StorageLock

logger = logging.getLogger(__name__)
IMAGE_FORMATS = {"PNG": ("image/png", ".png"), "JPEG": ("image/jpeg", ".jpg")}
STATUS_LABELS = {"violation": "위반", "deficient": "미흡", "needs_review": "확인필요", "conforming": "적합", "not_applicable": "해당없음"}


server_lock = StorageLock(config.STORAGE_DIR)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if not server_lock.acquire():   # 다른 서버가 쓰는 폴더다. 진행 중인 분석을 건드리기 전에 멈춘다(IA-82)
        raise RuntimeError(ALREADY_RUNNING)
    try:
        prepare_storage()
        yield
    finally:
        server_lock.release()


def prepare_storage() -> None:
    init_db()
    with SessionLocal() as session:  # 서버가 꺼지며 중단된 분석 정리
        session.execute(update(m.Analysis).where(m.Analysis.status.in_(["queued", "running"])).values(status="failed", error_code="interrupted"))
        session.commit()
        clean_up_at_start(session)


init_db()
app = FastAPI(title="Privacy Consent Audit API", version="0.4.27", lifespan=lifespan, docs_url=None, redoc_url=None)   # /docs·/redoc 은 외부 사이트의 스크립트를 부른다(IA-24)
app.mount("/uploads", StaticFiles(directory=str(config.UPLOAD_DIR)), name="uploads")


def problem(status: int, title: str, detail: str | None = None, errors: list[dict[str, str]] | None = None) -> JSONResponse:
    body: dict[str, Any] = {"type": "about:blank", "title": title, "status": status}
    if detail:
        body["detail"] = detail
    if errors:
        body["errors"] = errors
    return JSONResponse(body, status_code=status, media_type="application/problem+json")


LOCAL_HOST = re.compile(r"(?:127\.0\.0\.1|localhost)(?::\d{1,5})?", re.IGNORECASE)


class LocalHostOnly:
    """Host 가 이 PC(127.0.0.1·localhost)일 때만 받는다(IA-04). 인증이 없는 도구라, 다른 이름을 이 PC 의 주소로 바꿔치기한 웹페이지가
    캡처와 판정을 읽지 못하게 모든 경로에서 막는다."""

    def __init__(self, inner: Any) -> None:
        self.inner = inner

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "http":
            hosts = Headers(scope=scope).getlist("host")
            if len(hosts) != 1 or not LOCAL_HOST.fullmatch(hosts[0]):
                await problem(400, "invalid_host", "이 도구는 http://127.0.0.1 또는 http://localhost 주소로만 열 수 있습니다.")(scope, receive, send)
                return
        await self.inner(scope, receive, send)


if config.CORS_ORIGINS:
    app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])
app.add_middleware(LocalHostOnly)   # 나중에 넣은 것이 바깥이다: Host 를 가장 먼저 본다


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    return problem(exc.status_code, str(exc.detail), getattr(exc, "explanation", None))


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    return problem(422, "validation_error", errors=[{"field": ".".join(str(part) for part in error["loc"]), "message": error["msg"]} for error in exc.errors()])


@app.exception_handler(Exception)
async def unhandled_error_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled error")
    return problem(500, "internal_error")


# ---- 직렬화 -------------------------------------------------------------------------------------

def project_out(row: m.Project) -> dict[str, Any]:
    return {"id": row.id, "name": row.name, "service_name": row.service_name, "document_type": row.document_type, "actor_role": row.actor_role, "age_group": row.age_group, "created_at": row.created_at}


NO_CONSENT_INPUT = {"consent_control": "unknown", "initial_state": "unknown"}


def asset_out(row: m.Asset) -> dict[str, Any]:
    return {"id": row.id, "project_id": row.project_id, "filename": row.filename, "sha256": row.sha256, "mime_type": row.mime_type, "sort_order": row.sort_order, "width": row.width, "height": row.height, "url": f"/uploads/{row.stored_name}", "capture_state": row.capture_state or "unknown", **NO_CONSENT_INPUT, **pipeline.given_input(row.consent_control, row.initial_state)}


def analysis_out(session: Session, row: m.Analysis) -> dict[str, Any]:
    # 확인필요에서 '점검 안 함'을 뺀 수(DOCUMENT-ONLY). 저장된 판정은 그대로다
    counts = Counter(finding["status"] for finding in review_scope.shown(review_scope.mark(data) for data in session.scalars(select(m.Finding.data).where(m.Finding.analysis_id == row.id))))
    return {
        "id": row.id, "project_id": row.project_id, "status": row.status, "rule_version": row.rule_version, "pattern_version": row.pattern_version,
        "threshold_version": row.threshold_version, "stitch_images": row.stitch_images, "error_code": row.error_code, "created_at": row.created_at,
        "finished_at": row.finished_at, "result_hash": row.result_hash, "ocr_model_version": row.ocr_model_version, "mapping_version": row.mapping_version,
        "engine_version": row.engine_version, "runtime_versions": row.runtime_versions,
        "pages": [{**NO_CONSENT_INPUT, **page, "capture_state": page.get("capture_state", "unknown")} for page in row.pages or []],
        "notices": pipeline.load_notices(session, row),
        "finding_counts": {status: counts[status] for status in rule_engine.SHOWN_PRIORITY},
    }


def region_out(row: m.Region, letters: str | None) -> dict[str, Any]:
    return {"id": row.id, "asset_id": row.asset_id, "consent_block_id": row.consent_block_id, "page_index": row.page_index, "kind": row.kind, "bbox": row.bbox, "text": row.text, "original_text": row.original_text, "confidence": row.confidence, "visual_features": row.visual_features, "corrected": row.corrected, "letters": letters}


def block_out(row: m.ConsentBlock, takes_input: bool) -> dict[str, Any]:
    data = row.data or {}
    return {
        "id": row.id, "analysis_id": row.analysis_id, "order_index": row.order_index, "is_master": row.is_master, "region_ids": data.get("region_ids", []),
        "document_type": data.get("document_type", "auto"), "block_type": data.get("block_type"), "type_source": data.get("type_source"), "header_text": data.get("header_text", ""),
        "checkbox_region_ids": data.get("checkbox_region_ids", []), "areas": data.get("areas", []), "case_ids": data.get("case_ids", []), "primary_case": data.get("primary_case"), "routing_notes": data.get("routing_notes", []),
        "consent_control": row.consent_control, "initial_state": row.initial_state, "takes_consent_input": takes_input,
    }


def slot_out(row: m.Slot) -> dict[str, Any]:
    return {"id": row.id, "analysis_id": row.analysis_id, "slot_type": row.slot_type, "region_ids": row.region_ids, "value": row.value, "source": row.source, "consent_block_id": row.consent_block_id}


def finding_out(row: m.Finding) -> dict[str, Any]:
    """저장된 판정 + '점검 안 함'의 종류·이유(아니면 None·빈 글)와 남는 확인필요에서 동의서의 무엇을 볼지."""
    kind = review_scope.not_checked(row.data)
    return {"review_causes": [], **row.data, "id": row.id, "status_label": STATUS_LABELS[row.status], "not_checked": kind, "not_checked_reason": review_scope.kind_reason(kind) if kind else "",
            "look_at": review_scope.look_at(row.data)}


def paginate(items: list[Any], cursor: str | None, limit: int) -> dict[str, Any]:
    try:
        offset = int(cursor) if cursor else 0
    except ValueError:
        raise HTTPException(400, "invalid_cursor") from None
    if offset < 0:
        raise HTTPException(400, "invalid_cursor")
    has_more = offset + limit < len(items)
    return {"data": items[offset:offset + limit], "pagination": {"next_cursor": str(offset + limit) if has_more else None, "has_more": has_more}}


def require_project(session: Session, project_id: UUID) -> m.Project:
    row = session.get(m.Project, str(project_id))
    if row is None:
        raise HTTPException(404, "project_not_found")
    return row


def require_analysis(session: Session, analysis_id: UUID) -> m.Analysis:
    row = session.get(m.Analysis, str(analysis_id))
    if row is None:
        raise HTTPException(404, "analysis_not_found")
    return row


def require_finished(analysis: m.Analysis) -> None:
    if analysis.status in ("queued", "running"):
        raise HTTPException(409, "analysis_not_finished")
    if analysis.status == "failed":
        raise HTTPException(409, "analysis_failed")


# ---- 메타 ---------------------------------------------------------------------------------------

@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "mode": "pattern-only"}


@app.get("/api/v1/meta")
def meta() -> dict[str, Any]:
    catalog = config.catalog()
    return {
        "rule_version": config.RULE_VERSION, "pattern_version": config.PATTERN_VERSION, "threshold_version": config.THRESHOLD_VERSION, "mapping_version": config.MAPPING_VERSION, "template_version": config.TEMPLATE_VERSION,
        "engine_version": config.ENGINE_VERSION, "runtime_versions": config.runtime_versions(),
        "catalog_status": catalog["status"], "legal_baseline": catalog["legal_baseline"], "status_labels": STATUS_LABELS, "status_priority": rule_engine.STATUS_PRIORITY,
        "slot_labels": config.patterns()["slot_labels"], "cases": [{"case_id": case["case_id"], "type": case["type"], "title": case["title"]} for case in catalog["cases"]],
        "isms_p_mapping": catalog.get("isms_p_mapping", {}),
    }


# ---- 프로젝트·자산 ------------------------------------------------------------------------------

@app.post("/api/v1/projects", status_code=201)
def create_project(payload: ProjectCreate, session: Session = Depends(get_db)) -> dict[str, Any]:
    row = m.Project(id=str(uuid4()), **payload.model_dump())
    session.add(row)
    session.commit()
    return project_out(row)


@app.get("/api/v1/projects")
def list_projects(cursor: str | None = None, limit: int = Query(20, ge=1, le=500), session: Session = Depends(get_db)) -> dict[str, Any]:
    rows = session.scalars(select(m.Project).order_by(m.Project.created_at.desc(), m.Project.id)).all()
    return paginate([project_out(row) for row in rows], cursor, limit)


class Explained(HTTPException):
    """이유를 사람이 읽을 문장(detail)으로 함께 알리는 오류."""

    def __init__(self, status: int, title: str, explanation: str) -> None:
        super().__init__(status, title)
        self.explanation = explanation


@app.delete("/api/v1/projects/{project_id}", status_code=204, responses={200: {"description": "Deleted, but some files could not be removed"}})
def delete_project(project_id: UUID, session: Session = Depends(get_db)) -> Response:
    """프로젝트와 업로드 이미지·생성 HTML 을 모두 지운다(캡처에 실제 개인정보가 찍혀 있을 수 있다). 지우지 못한 파일이 있으면 200 과 그 수를 돌려주고 다음에 시작할 때 다시 지운다."""
    project = require_project(session, project_id)
    analyses = session.execute(select(m.Analysis.id, m.Analysis.status).where(m.Analysis.project_id == project.id)).all()
    if any(status in ("queued", "running") for _, status in analyses):
        raise Explained(409, "analysis_running", "분석이 진행 중인 프로젝트는 삭제할 수 없습니다. 분석이 끝난 뒤 다시 삭제하세요.")
    files = [m.FileToDelete(folder="uploads", stored_name=name) for name in session.scalars(select(m.Asset.stored_name).where(m.Asset.project_id == project.id))]
    files += [m.FileToDelete(folder="generated", stored_name=name) for name in session.scalars(select(m.HtmlArtifact.stored_name).where(m.HtmlArtifact.analysis_id.in_([item for item, _ in analyses])))]
    session.add_all(files)   # DB 행을 지우는 저장에 함께 적는다: 파일을 지우다가 꺼져도 무엇이 남았는지 안다
    session.execute(delete(m.Project).where(m.Project.id == project.id))
    session.commit()
    remaining = delete_noted(session, files)
    empty_wal()
    return JSONResponse({"remaining_files": remaining}) if remaining else Response(status_code=204)


@app.post("/api/v1/projects/{project_id}/assets", status_code=201)
async def upload_asset(project_id: UUID, file: UploadFile = File(...), sort_order: int = Form(..., ge=0), capture_state: CaptureState = Form("unknown"),
                       consent_control: ConsentControl = Form("unknown"), initial_state: InitialState = Form("unknown"), session: Session = Depends(get_db)) -> dict[str, Any]:
    project = require_project(session, project_id)
    try:
        state_needs_a_checkbox(consent_control, initial_state)
    except ValueError as exc:
        raise Explained(422, "initial_state_without_checkbox", str(exc)) from None
    data = await file.read(config.MAX_UPLOAD_BYTES + 1)
    if len(data) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(413, "file_too_large")
    try:
        Image.MAX_IMAGE_PIXELS = config.MAX_IMAGE_PIXELS
        with Image.open(io.BytesIO(data), formats=pipeline.CAPTURE_FORMATS) as image:   # 다른 형식의 해독기는 부르지 않는다(IA-46)
            image_format = image.format
            width, height = ImageOps.exif_transpose(image).size
        with Image.open(io.BytesIO(data), formats=pipeline.CAPTURE_FORMATS) as image:
            image.verify()
    except Image.DecompressionBombError:
        raise HTTPException(413, "image_too_large") from None
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise HTTPException(415, "unsupported_image_type") from None
    if image_format not in IMAGE_FORMATS:
        raise HTTPException(415, "unsupported_image_type")
    mime_type, suffix = IMAGE_FORMATS[image_format]
    asset_id = str(uuid4())
    stored_name = f"{asset_id}{suffix}"  # 저장 이름은 서버가 정한다(원본 파일명으로 경로를 만들지 않는다)
    row = m.Asset(id=asset_id, project_id=project.id, filename=Path(file.filename or "upload").name[:255], stored_name=stored_name, sha256=hashlib.sha256(data).hexdigest(), mime_type=mime_type, sort_order=sort_order, width=width, height=height, capture_state=capture_state, consent_control=consent_control, initial_state=initial_state)
    path = config.UPLOAD_DIR / stored_name
    with removed_unless_saved(path):
        path.write_bytes(data)
        session.add(row)
        session.commit()
    return asset_out(row)


@app.get("/api/v1/projects/{project_id}/assets")
def list_assets(project_id: UUID, session: Session = Depends(get_db)) -> list[dict[str, Any]]:
    project = require_project(session, project_id)
    rows = session.scalars(select(m.Asset).where(m.Asset.project_id == project.id).order_by(m.Asset.sort_order, m.Asset.created_at, m.Asset.id)).all()
    return [asset_out(row) for row in rows]


# ---- 분석 ---------------------------------------------------------------------------------------

@app.post("/api/v1/projects/{project_id}/analyses", status_code=202)
def start_analysis(project_id: UUID, payload: AnalysisCreate, background_tasks: BackgroundTasks, session: Session = Depends(get_db)) -> dict[str, Any]:
    project = require_project(session, project_id)
    if not session.scalar(select(func.count()).select_from(m.Asset).where(m.Asset.project_id == project.id)):
        raise HTTPException(400, "asset_required")
    supported = {"rule_version": config.RULE_VERSION, "pattern_version": config.PATTERN_VERSION, "threshold_version": config.THRESHOLD_VERSION, "mapping_version": config.MAPPING_VERSION}
    mismatched = [f"{key}={value}" for key, value in supported.items() if getattr(payload, key) is not None and getattr(payload, key) != value]
    if mismatched:
        raise HTTPException(400, "unsupported_version: this server runs " + ", ".join(mismatched))
    row = m.Analysis(id=str(uuid4()), project_id=project.id, status="queued", pages=[], **{**payload.model_dump(), "mapping_version": config.MAPPING_VERSION, "engine_version": config.ENGINE_VERSION})
    session.add(row)
    session.commit()
    background_tasks.add_task(pipeline.run_full_analysis, row.id)
    return analysis_out(session, row)


@app.get("/api/v1/projects/{project_id}/analyses")
def list_analyses(project_id: UUID, session: Session = Depends(get_db)) -> list[dict[str, Any]]:
    project = require_project(session, project_id)
    rows = session.scalars(select(m.Analysis).where(m.Analysis.project_id == project.id).order_by(m.Analysis.created_at.desc(), m.Analysis.id)).all()
    return [analysis_out(session, row) for row in rows]


@app.get("/api/v1/analyses/{analysis_id}")
def get_analysis(analysis_id: UUID, session: Session = Depends(get_db)) -> dict[str, Any]:
    return analysis_out(session, require_analysis(session, analysis_id))


@app.get("/api/v1/analyses/{analysis_id}/regions")
def list_regions(analysis_id: UUID, cursor: str | None = None, limit: int = Query(20, ge=1, le=500), session: Session = Depends(get_db)) -> dict[str, Any]:
    analysis = require_analysis(session, analysis_id)
    rows = session.scalars(select(m.Region).where(m.Region.analysis_id == analysis.id).order_by(m.Region.order_index)).all()
    letters = pipeline.letters_states(session, analysis)
    return paginate([region_out(row, letters[row.id]) for row in rows], cursor, limit)


@app.get("/api/v1/analyses/{analysis_id}/consent-blocks")
def list_consent_blocks(analysis_id: UUID, session: Session = Depends(get_db)) -> list[dict[str, Any]]:
    analysis = require_analysis(session, analysis_id)
    rows = session.scalars(select(m.ConsentBlock).where(m.ConsentBlock.analysis_id == analysis.id).order_by(m.ConsentBlock.order_index)).all()
    taking = pipeline.takes_consent_input(session, analysis)
    return [block_out(row, row.id in taking) for row in rows]


CONSENT_INPUT_NOT_USED = "이 블록에서는 동의 수단을 점검하지 않아 입력을 쓰지 않습니다. 안내문, 안내문으로 바꿔야 하는 동의, 이용약관, 전체 동의, 광고 메시지가 그렇습니다."


@app.put("/api/v1/analyses/{analysis_id}/consent-blocks/{consent_block_id}/consent-input")
def save_consent_input(analysis_id: UUID, consent_block_id: UUID, payload: ConsentInputSave, session: Session = Depends(get_db)) -> dict[str, Any]:
    """동의 하나의 동의 수단 입력(체크박스 있음·없음, 처음 상태)을 바꾸고 규칙만 다시 평가한다."""
    analysis = require_analysis(session, analysis_id)
    require_finished(analysis)
    block = session.scalar(select(m.ConsentBlock).where(m.ConsentBlock.id == str(consent_block_id), m.ConsentBlock.analysis_id == analysis.id))
    if block is None:
        raise HTTPException(404, "consent_block_not_found")
    if payload.consent_control is not None and block.id not in pipeline.takes_consent_input(session, analysis):
        raise Explained(409, "consent_input_not_used", CONSENT_INPUT_NOT_USED)
    before = _judged(session, analysis)
    pipeline.apply_consent_input(session, analysis, block, payload.consent_control, payload.initial_state)
    session.flush()
    pipeline.rerun_rules_only(session, analysis)
    session.flush()
    changes = _changes(before, _judged(session, analysis))
    session.commit()
    return {**analysis_out(session, analysis), "changes": changes}


@app.get("/api/v1/analyses/{analysis_id}/slots")
def list_slots(analysis_id: UUID, session: Session = Depends(get_db)) -> list[dict[str, Any]]:
    analysis = require_analysis(session, analysis_id)
    rows = session.scalars(select(m.Slot).where(m.Slot.analysis_id == analysis.id).order_by(m.Slot.source.desc(), m.Slot.order_index)).all()
    manual = {(row.consent_block_id, row.slot_type) for row in rows if row.source == "manual"}
    return [slot_out(row) for row in rows if row.source == "manual" or (row.consent_block_id, row.slot_type) not in manual]


@app.post("/api/v1/analyses/{analysis_id}/slots", status_code=201)
def create_slot(analysis_id: UUID, payload: SlotCreate, session: Session = Depends(get_db)) -> dict[str, Any]:
    """수동 슬롯 지정(같은 블록·같은 종류는 덮어쓴다). 수동 슬롯은 자동 탐지보다 우선한다."""
    analysis = require_analysis(session, analysis_id)
    require_finished(analysis)
    region_ids = [str(item) for item in payload.region_ids]
    regions = session.scalars(select(m.Region).where(m.Region.analysis_id == analysis.id, m.Region.id.in_(region_ids))).all()
    if len(regions) != len(set(region_ids)):
        raise HTTPException(400, "region_not_in_analysis")
    block_id = str(payload.consent_block_id) if payload.consent_block_id else regions[0].consent_block_id
    if block_id is None or session.scalar(select(m.ConsentBlock.id).where(m.ConsentBlock.id == block_id, m.ConsentBlock.analysis_id == analysis.id)) is None:
        raise HTTPException(400, "consent_block_not_in_analysis")
    ordered = sorted(regions, key=lambda region: region.order_index)
    value = payload.value if payload.value is not None else " ".join(region.text for region in ordered)
    row = session.scalar(select(m.Slot).where(m.Slot.analysis_id == analysis.id, m.Slot.source == "manual", m.Slot.consent_block_id == block_id, m.Slot.slot_type == payload.slot_type))
    if row is None:
        row = m.Slot(id=str(uuid4()), analysis_id=analysis.id, consent_block_id=block_id, slot_type=payload.slot_type, source="manual", order_index=session.scalar(select(func.count()).select_from(m.Slot).where(m.Slot.analysis_id == analysis.id)) or 0)
        session.add(row)
    row.value, row.region_ids = value, [region.id for region in ordered]
    session.flush()
    if payload.rerun_rules:
        pipeline.rerun_rules_only(session, analysis)
    session.commit()
    return slot_out(row)


@app.get("/api/v1/analyses/{analysis_id}/isms-p-summary")
def isms_summary(analysis_id: UUID, session: Session = Depends(get_db)) -> dict[str, Any]:
    analysis = require_analysis(session, analysis_id)
    return {"analysis_id": analysis.id, "isms_p_mapping": report.mapping_meta(), "items": report.summary_items(session, analysis.id), "isms_p_unchecked": report.unchecked_items(), "isms_p_unchecked_note": report.UNCHECKED_SCOPE_NOTE,
            "isms_p_unmapped_rules": report.unmapped_rules(), "isms_p_unmapped_note": report.UNMAPPED_NOTE}


@app.get("/api/v1/analyses/{analysis_id}/findings")
def list_findings(analysis_id: UUID, cursor: str | None = None, limit: int = Query(20, ge=1, le=500), status: FindingStatus | None = None, consent_block_id: UUID | None = None, rule_id: str | None = None, control_id: str | None = None, session: Session = Depends(get_db)) -> dict[str, Any]:
    analysis = require_analysis(session, analysis_id)
    rows = session.scalars(select(m.Finding).where(m.Finding.analysis_id == analysis.id).order_by(m.Finding.order_index)).all()
    items = [finding_out(row) for row in rows if (status is None or row.status == status) and (consent_block_id is None or row.consent_block_id == str(consent_block_id)) and (rule_id is None or row.rule_id == rule_id) and (control_id is None or control_id in row.data.get("isms_p_controls", []))]
    items.sort(key=lambda item: rule_engine.STATUS_PRIORITY.index(item["status"]))  # 안정 정렬: 같은 상태 안에서는 카탈로그 순서
    return paginate(items, cursor, limit)


LETTERS_NOT_UNSURE = "읽은 글자가 맞는지 확인할 줄이 아닙니다. 신뢰도가 낮고 아직 확인하거나 고치지 않은 글자 줄만 확인할 수 있습니다."
LETTERS_NOT_CONFIRMED = "취소할 확인이 없습니다. '읽은 글자가 맞음'으로 확인해 둔 줄만 취소할 수 있습니다."


def _judged(session: Session, analysis: m.Analysis) -> dict[tuple[str, str | None], tuple[str, str, str]]:
    """(규칙, 블록) → (판정, 사유, 규칙 이름). 판정 순서대로. '점검 안 함'은 not_checked 로 적는다."""
    rows = session.scalars(select(m.Finding).where(m.Finding.analysis_id == analysis.id).order_by(m.Finding.order_index)).all()
    return {(row.rule_id, row.consent_block_id): ("not_checked" if review_scope.not_checked(row.data) else row.status, row.data["reason"], row.data["title"]) for row in rows}


def _changes(before: dict[tuple[str, str | None], tuple[str, str, str]], after: dict[tuple[str, str | None], tuple[str, str, str]]) -> dict[str, Any]:
    """다시 평가해서 달라진 것(LETTERS-BUTTON): 판정이 바뀐 것은 전·후를, 사유만 바뀐 것은 건수를 적는다. 한쪽에만 있는 판정의 다른 쪽은 None."""
    findings, reason_only = [], 0
    for key in [*after, *(key for key in before if key not in after)]:
        old, new = before.get(key), after.get(key)
        if old and new and old[0] == new[0]:
            reason_only += old[1] != new[1]
            continue
        findings.append({"rule_id": key[0], "title": (new or old)[2], "consent_block_id": key[1], "before": old[0] if old else None, "after": new[0] if new else None})
    return {"findings": findings, "reason_only": reason_only}


@app.post("/api/v1/analyses/{analysis_id}/corrections", status_code=202)
def save_correction(analysis_id: UUID, payload: CorrectionCreate, session: Session = Depends(get_db)) -> dict[str, Any]:
    analysis = require_analysis(session, analysis_id)
    require_finished(analysis)
    region = session.scalar(select(m.Region).where(m.Region.id == str(payload.region_id), m.Region.analysis_id == analysis.id))
    if region is None:
        raise HTTPException(404, "region_not_found")
    patch = payload.patch.model_dump(mode="json", exclude_unset=True)  # 명시한 키만: "checked": null 은 판정불가 지정이다
    if patch.get("consent_block_id") is not None and session.scalar(select(m.ConsentBlock.id).where(m.ConsentBlock.id == patch["consent_block_id"], m.ConsentBlock.analysis_id == analysis.id)) is None:
        raise HTTPException(400, "consent_block_not_in_analysis")
    if patch.get("case_id") is not None and patch["case_id"] not in {case["case_id"] for case in config.catalog()["cases"]}:
        raise HTTPException(400, "unknown_case_id")
    if "text_confirmed" in patch:
        letters = pipeline.letters_states(session, analysis)[region.id]
        if patch["text_confirmed"] and letters != "unsure":
            raise Explained(409, "letters_not_unsure", LETTERS_NOT_UNSURE)
        if not patch["text_confirmed"] and letters != "confirmed":
            raise Explained(409, "letters_not_confirmed", LETTERS_NOT_CONFIRMED)
    before = _judged(session, analysis)
    pipeline.apply_correction(session, analysis, region, patch)
    session.flush()
    if payload.rerun_rules:
        pipeline.rerun_rules_only(session, analysis)
        session.flush()
    changes = _changes(before, _judged(session, analysis))
    session.commit()
    return {**analysis_out(session, analysis), "changes": changes}


# ---- 양호 HTML ----------------------------------------------------------------------------------

class NothingAssessed(Explained):
    """점검한 동의가 없는 분석: 양호 HTML 을 만들지 않고 이유를 알린다(묶음 4-7)."""

    def __init__(self) -> None:
        super().__init__(409, "no_assessed_block", pipeline.NO_ASSESSED_NOTICE + " 그래서 양호 HTML 을 만들지 않습니다.")


class HtmlTarget(NamedTuple):
    case_id: str
    source: Source  # 화면에서 읽은 값과 그 값에 걸린 판정(합치면 rows 가 표의 행들)
    block_id: str | None = None
    header_text: str = ""  # 원래 블록 제목(야간 전용 동의 양식, 의견 13)
    list_item: bool = False  # 목록 항목(상세가 다른 화면, 의견 17)
    attach_night: bool = False  # 일반 광고 수신 양식 아래에 야간 수신 동의 절을 붙인다(2차 의견 15)
    combined: bool = False


class HtmlMaterial:
    """양호 HTML 을 만들 분석 하나: 블록, 저장된 판정·슬롯, 다시 계산한 블록(판정과 값을 잇는 데만 쓴다)."""

    def __init__(self, session: Session, analysis: m.Analysis) -> None:
        self.blocks = list(session.scalars(select(m.ConsentBlock).where(m.ConsentBlock.analysis_id == analysis.id, m.ConsentBlock.is_master.is_(False)).order_by(m.ConsentBlock.order_index)))
        if not any(pipeline.is_assessed({"is_master": block.is_master, "data": block.data}) for block in self.blocks):
            raise NothingAssessed()
        self.saved = [{**(row.data or {}), "rule_id": row.rule_id, "consent_block_id": row.consent_block_id, "status": row.status}
                      for row in session.scalars(select(m.Finding).where(m.Finding.analysis_id == analysis.id).order_by(m.Finding.order_index))]
        self.slots = list(session.scalars(select(m.Slot).where(m.Slot.analysis_id == analysis.id).order_by(m.Slot.source, m.Slot.order_index)))
        views, self.fresh = pipeline.reassess(session, analysis)
        self.views = {view.id: view for view in views}

    def is_notice(self, block: m.ConsentBlock) -> bool:
        """동의문인데 안내문으로 제공해야 한다고 판정된 블록(사유 코드 notice_conversion, R4-1)."""
        return any(finding["consent_block_id"] == block.id and rule_engine.suggests_notice_document(finding) for finding in self.saved)

    def combinable(self) -> list[str]:
        """안내문 한 장으로 합칠 수 있는 블록: 안내문(A형)과 안내문 전환 대상(의견 8)."""
        return [block.id for block in self.blocks if pipeline.is_assessed({"is_master": block.is_master, "data": block.data}) and ((block.data or {}).get("block_type") == "A" or self.is_notice(block))]

    def source(self, block: m.ConsentBlock, case_id: str) -> Source:
        view = self.views.get(block.id)
        if view is None:
            return Source()
        slots = [{"slot_type": row.slot_type, "value": row.value, "region_ids": list(row.region_ids), "source": row.source} for row in self.slots if row.consent_block_id == block.id]
        return html_review.source_of(view, slots, self.saved, self.fresh, case_id)


def _html_target(material: HtmlMaterial, consent_block_id: UUID | None, target_case_id: str | None) -> HtmlTarget:
    blocks = material.blocks
    block = next((item for item in blocks if item.id == str(consent_block_id)), None) if consent_block_id else next((item for item in blocks if (item.data or {}).get("primary_case")), None)
    if consent_block_id and block is None:
        raise HTTPException(404, "consent_block_not_found")
    attach_night = False
    if block is not None and not target_case_id:
        # 야간 수신 동의(2차 의견 15): 같은 화면에 일반 광고 수신 블록이 있으면 그 양식 아래에 이어 붙인다((나)) — 야간 블록에서 만들면 일반 블록의 양식으로 바꾼다.
        summary = [{"primary_case": (item.data or {}).get("primary_case"), "header_text": (item.data or {}).get("header_text") or ""} for item in blocks]
        index = blocks.index(block)
        host = html_remediator.night_host(summary, index)
        if host is not None:
            block, attach_night = blocks[host], True
        elif html_remediator.night_partner(summary, index) is not None:
            attach_night = True
    data = (block.data or {}) if block else {}
    case_id = target_case_id or data.get("primary_case")
    if not target_case_id and block is not None and material.is_notice(block):
        case_id = html_remediator.notice_case_for(data.get("areas", []))   # 안내문으로 제공해야 하는 블록은 A형(안내) 문서를 기본으로 제안한다
    if not case_id:
        raise HTTPException(409, "target_case_required")
    source = material.source(block, case_id) if block is not None else Source()
    return HtmlTarget(case_id, source, block.id if block else None, data.get("header_text") or "", bool(data.get("list_item")), attach_night)


def _combined_target(material: HtmlMaterial, block_ids: list[UUID], target_case_id: str | None) -> HtmlTarget:
    """consent_block_ids: 안내문(A형)·안내문 전환 대상 블록들을 표의 행 단위로(의견 8). 동의가 필요한 블록이 섞이면 409."""
    wanted = {str(block_id) for block_id in block_ids}
    blocks = [block for block in material.blocks if block.id in wanted]
    if len(blocks) != len(wanted):
        raise HTTPException(404, "consent_block_not_found")
    if any((block.data or {}).get("block_type") != "A" and not material.is_notice(block) for block in blocks):
        raise HTTPException(409, "blocks_not_notice")
    case_id = target_case_id or html_remediator.notice_case_for([area for block in blocks for area in (block.data or {}).get("areas", [])])
    return HtmlTarget(case_id, html_remediator.combined_source([row for block in blocks for row in html_review.as_rows(material.source(block, case_id))]), combined=True)


def html_target(session: Session, analysis: m.Analysis, consent_block_id: UUID | None, consent_block_ids: list[UUID] | None, target_case_id: str | None) -> tuple[HtmlMaterial, HtmlTarget]:
    material = HtmlMaterial(session, analysis)
    try:
        return material, _combined_target(material, consent_block_ids, target_case_id) if consent_block_ids else _html_target(material, consent_block_id, target_case_id)
    except html_remediator.UnknownCaseError:
        raise HTTPException(400, "unknown_case_id") from None


@app.get("/api/v1/analyses/{analysis_id}/html-fields")
def html_fields(analysis_id: UUID, consent_block_id: UUID | None = None, consent_block_ids: list[UUID] | None = Query(None), target_case_id: str | None = None,
                session: Session = Depends(get_db)) -> dict[str, Any]:
    """보완 입력 폼용: 대상 Case 의 필드 목록, 화면에서 읽은 값, 미리 채울 값과 그 값에 걸린 판정."""
    analysis = require_analysis(session, analysis_id)
    require_finished(analysis)
    material, target = html_target(session, analysis, consent_block_id, consent_block_ids, target_case_id)
    try:
        fields = html_remediator.form_fields(target.case_id, target.source, target.header_text, target.combined)
    except html_remediator.UnknownCaseError:
        raise HTTPException(400, "unknown_case_id") from None
    return {"case_id": target.case_id, "consent_block_id": target.block_id, "template_version": config.TEMPLATE_VERSION, "combinable_block_ids": material.combinable(),
            "attach_night": target.attach_night, "fields": fields}


@app.post("/api/v1/analyses/{analysis_id}/html", status_code=201)
def generate_html(analysis_id: UUID, payload: HtmlCreate, session: Session = Depends(get_db)) -> dict[str, Any]:
    analysis = require_analysis(session, analysis_id)
    require_finished(analysis)
    _, target = html_target(session, analysis, payload.consent_block_id, payload.consent_block_ids, payload.target_case_id)
    result_hash = analysis.result_hash or ""
    try:
        if target.combined:
            result = html_remediator.render_combined(target.case_id, target.source.rows, template_version=payload.template_version, fields=payload.fields, result_hash=result_hash)
        else:
            result = html_remediator.render(target.case_id, payload.fields, target.source, payload.template_version, header_text=target.header_text, list_item=target.list_item,
                                             attach_night=target.attach_night, result_hash=result_hash)
    except html_remediator.UnknownCaseError:
        raise HTTPException(400, "unknown_case_id") from None
    artifact_id = str(uuid4())
    row = m.HtmlArtifact(id=artifact_id, analysis_id=analysis.id, template_version=payload.template_version, case_id=target.case_id, placeholders=result["placeholders"], stored_name=f"{artifact_id}.html")
    path = config.GENERATED_DIR / row.stored_name
    with removed_unless_saved(path):
        path.write_text(result["html"], encoding="utf-8", newline="\n")
        session.add(row)
        session.commit()
    return {"id": row.id, "analysis_id": analysis.id, "template_version": row.template_version, "case_id": target.case_id, "template": result["template"], "download_url": f"/api/v1/html/{row.id}/download", "placeholders": row.placeholders}


def review_out(row: m.Review, findings: dict[tuple[str, str | None], m.Finding]) -> dict[str, Any]:
    current = findings.get((row.rule_id, row.consent_block_id))
    now_status = current.status if current else "not_applicable"
    expected = row.expected_status or row.tool_status
    return {"id": row.id, "analysis_id": row.analysis_id, "rule_id": row.rule_id, "consent_block_id": row.consent_block_id, "expected_status": row.expected_status,
            "tool_status": row.tool_status, "current_status": now_status, "agrees": expected == now_status, "matched": current is not None, "note": row.note, "client_reason": row.client_reason, "updated_at": row.updated_at}


def _finding_index(session: Session, analysis: m.Analysis) -> dict[tuple[str, str | None], m.Finding]:
    rows = session.scalars(select(m.Finding).where(m.Finding.analysis_id == analysis.id).order_by(m.Finding.order_index)).all()
    index: dict[tuple[str, str | None], m.Finding] = {}
    for row in rows:
        index.setdefault((row.rule_id, row.consent_block_id), row)
    return index


@app.get("/api/v1/analyses/{analysis_id}/reviews")
def list_reviews(analysis_id: UUID, session: Session = Depends(get_db)) -> list[dict[str, Any]]:
    analysis = require_analysis(session, analysis_id)
    index = _finding_index(session, analysis)
    rows = session.scalars(select(m.Review).where(m.Review.analysis_id == analysis.id).order_by(m.Review.rule_id, m.Review.consent_block_id)).all()
    return [review_out(row, index) for row in rows]


@app.get("/api/v1/analyses/{analysis_id}/review-summary")
def get_review_summary(analysis_id: UUID, session: Session = Depends(get_db)) -> dict[str, Any]:
    """검수 진행: 검수 전 판정 수(제출용 보고서가 적는 수와 같다)와 짝이 되는 판정이 없는 검수 판정 수(0.4.23)."""
    analysis = require_analysis(session, analysis_id)
    require_finished(analysis)
    return {"analysis_id": analysis.id, **report.review_summary(session, analysis)}


@app.put("/api/v1/analyses/{analysis_id}/reviews")
def save_review(analysis_id: UUID, payload: ReviewSave, session: Session = Depends(get_db)) -> dict[str, Any]:
    """검수 판정 기록(같은 규칙·블록은 덮어쓴다). expected_status 를 비우면 도구 판정에 동의한 것이다."""
    analysis = require_analysis(session, analysis_id)
    require_finished(analysis)
    block_id = str(payload.consent_block_id) if payload.consent_block_id else None
    index = _finding_index(session, analysis)
    finding = index.get((payload.rule_id, block_id))
    if finding is None:
        raise HTTPException(404, "finding_not_found")
    row = session.scalar(select(m.Review).where(m.Review.analysis_id == analysis.id, m.Review.rule_id == payload.rule_id, m.Review.consent_block_id.is_(None) if block_id is None else m.Review.consent_block_id == block_id))
    if row is None:
        row = m.Review(id=str(uuid4()), analysis_id=analysis.id, rule_id=payload.rule_id, consent_block_id=block_id, tool_status=finding.status)
        session.add(row)
    row.tool_status, row.expected_status, row.note, row.client_reason = finding.status, payload.expected_status, payload.note.strip(), payload.client_reason.strip()
    session.commit()
    return review_out(row, index)


@app.delete("/api/v1/analyses/{analysis_id}/reviews/{review_id}", status_code=204)
def delete_review(analysis_id: UUID, review_id: UUID, session: Session = Depends(get_db)) -> Response:
    analysis = require_analysis(session, analysis_id)
    row = session.scalar(select(m.Review).where(m.Review.id == str(review_id), m.Review.analysis_id == analysis.id))
    if row is None:
        raise HTTPException(404, "review_not_found")
    session.delete(row)
    session.commit()
    return Response(status_code=204)


@app.get("/api/v1/analyses/{analysis_id}/reviews/export")
def export_reviews(analysis_id: UUID, session: Session = Depends(get_db)) -> Response:
    """기록한 판정을 판정표 CSV(scripts/import_review_sheet.py 입력 형식)로 내려받는다."""
    analysis = require_analysis(session, analysis_id)
    body = report.render_review_csv(session, analysis)
    headers = {"Content-Disposition": f"attachment; filename=\"review_{analysis.id[:8]}.csv\""}
    return Response(content=body, media_type="text/csv; charset=utf-8", headers=headers)


@app.get("/api/v1/analyses/{analysis_id}/report")
def download_report(analysis_id: UUID, format: str = Query("html", pattern="^(html|csv)$"), include_not_applicable: bool = False, include_not_checked: bool = False,
                    audience: str = Query("internal", pattern="^(internal|client)$"), session: Session = Depends(get_db)) -> Response:
    """점검 보고서(html) 또는 규칙별 판정표(csv, 엑셀용 UTF-8 BOM). audience=client 는 고객 제출용(0.4.10, 의견 23).
    include_not_checked: '점검 안 함' 목록을 부록으로 붙인다(0.4.27)."""
    analysis = require_analysis(session, analysis_id)
    require_finished(analysis)
    project = session.get(m.Project, analysis.project_id)
    stem = f"{'점검결과' if audience == 'client' else '점검보고서'}_{project.name}_{analysis.id[:8]}"
    if format == "csv":
        body, media, suffix = report.render_csv(session, analysis, include_not_applicable, audience, include_not_checked), "text/csv; charset=utf-8", "csv"
    else:
        body, media, suffix = report.render_html(session, analysis, audience, include_not_checked).encode("utf-8"), "text/html; charset=utf-8", "html"
    headers = {"Content-Disposition": f"attachment; filename=\"audit_report_{analysis.id[:8]}.{suffix}\"; filename*=UTF-8''{quote(f'{stem}.{suffix}')}"}
    return Response(content=body, media_type=media, headers=headers)


@app.get("/api/v1/html/{artifact_id}/download")
def download_html(artifact_id: UUID, session: Session = Depends(get_db)) -> FileResponse:
    row = session.get(m.HtmlArtifact, str(artifact_id))
    path = config.GENERATED_DIR / row.stored_name if row else None
    if row is None or not path.is_file():
        raise HTTPException(404, "html_not_found")
    filename = f"개인정보_동의문_{row.case_id}_{row.id[:8]}.html"
    headers = {"Content-Disposition": f"attachment; filename=\"consent_{row.case_id}_{row.id[:8]}.html\"; filename*=UTF-8''{quote(filename)}"}
    return FileResponse(path, media_type="text/html; charset=utf-8", headers=headers)



# ---- 빌드한 화면 제공(실행 시 Node.js 불필요) --------------------------------------------------------
# frontend/dist 가 있으면 http://127.0.0.1:8000 에서 검수 화면을 바로 연다. 개발 중에는 Vite(5173)를 그대로 쓴다.
def mount_frontend(target: FastAPI, dist: Path) -> None:
    """빌드된 프론트엔드(frontend/dist)를 같은 프로세스에서 제공한다. /api·/uploads 경로는 건드리지 않는다.
    역슬래시·콜론·'/' 시작은 경로 계산(resolve) 전에 거른다 — Windows 에서는 '\\\\호스트\\공유'의 경로를 계산하기만 해도 그 호스트에 접속한다(IA-41)."""
    if not (dist / "index.html").is_file():
        return
    root = dist.resolve()
    if (dist / "assets").is_dir():
        target.mount("/assets", StaticFiles(directory=str(dist / "assets")), name="frontend-assets")

    @target.get("/{full_path:path}", include_in_schema=False)
    def frontend(full_path: str) -> FileResponse:
        if full_path.startswith(("api/", "uploads/", "/")) or "\\" in full_path or ":" in full_path or full_path.split("/")[0] in ("docs", "redoc"):
            raise HTTPException(404, "not_found")
        candidate = (root / full_path).resolve()
        if full_path and candidate.is_file() and root in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(root / "index.html", media_type="text/html; charset=utf-8")


mount_frontend(app, config.FRONTEND_DIST)
