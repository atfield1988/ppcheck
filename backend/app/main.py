from __future__ import annotations

import hashlib
import io
import logging
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote
from uuid import UUID, uuid4

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from jinja2 import Environment, FileSystemLoader, select_autoescape
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import GENERATED_DIR, PATTERN_VERSION, RULE_VERSION, THRESHOLD_VERSION, UPLOAD_DIR
from app.schemas.domain import AnalysisCreate, CorrectionCreate, ProjectCreate, SlotCreate
from app.services.pipeline import AnalysisPipeline

logger = logging.getLogger(__name__)

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_IMAGE_PIXELS = 60_000_000
IMAGE_FORMATS = {"PNG": ("image/png", ".png"), "JPEG": ("image/jpeg", ".jpg")}
STATUS_PRIORITY = ["violation", "deficient", "needs_review", "conforming", "not_applicable"]
EMPHASIS_FLAGS = ("is_bold", "is_larger", "has_underline", "color_highlight")
HTML_FIELDS = [
    ("purpose", "수집·이용 목적", False),
    ("items", "수집 항목", False),
    ("retention_period", "보유 및 이용 기간", True),
    ("recipient", "제공받는 자", True),
    ("provision_purpose", "제공받는 자의 이용 목적", True),
    ("legal_basis", "법적 근거", False),
    ("refusal_right", "동의 거부권 및 불이익", False),
]
ANALYSIS_PUBLIC_KEYS = ("id", "project_id", "status", "rule_version", "pattern_version", "threshold_version", "error_code", "created_at")

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"
jinja_env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR), encoding="utf-8"), autoescape=select_autoescape(["html", "xml"]))

app = FastAPI(title="Privacy Consent Pattern Auditor", version="0.2.1")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 임시 인메모리 저장소. Phase 3에서 SQLite(backend/storage/app.db)로 교체한다.
store_lock = threading.RLock()
ocr_lock = threading.Lock()
projects: dict[UUID, dict[str, Any]] = {}
assets: dict[UUID, dict[str, Any]] = {}
analyses: dict[UUID, dict[str, Any]] = {}
regions: dict[str, dict[str, Any]] = {}
blocks: dict[str, dict[str, Any]] = {}
slots: dict[UUID, dict[str, Any]] = {}
findings: dict[UUID, dict[str, Any]] = {}
corrections: list[dict[str, Any]] = []


class HtmlCreate(BaseModel):
    template_version: str
    fields: dict[str, str]
    consent_block_id: UUID | None = None
    target_case_id: str | None = None


def now() -> datetime:
    return datetime.now(timezone.utc)


def problem(status: int, title: str, detail: str | None = None, errors: list[dict[str, str]] | None = None) -> JSONResponse:
    body: dict[str, Any] = {"type": "about:blank", "title": title, "status": status}
    if detail:
        body["detail"] = detail
    if errors:
        body["errors"] = errors
    return JSONResponse(body, status_code=status, media_type="application/problem+json")


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    return problem(exc.status_code, str(exc.detail))


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [{"field": ".".join(str(part) for part in error["loc"]), "message": error["msg"]} for error in exc.errors()]
    return problem(422, "validation_error", errors=errors)


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled error")
    return problem(500, "internal_error")


def to_dict(item: Any) -> dict[str, Any]:
    if isinstance(item, dict):
        return dict(item)
    if hasattr(item, "model_dump"):
        return item.model_dump(mode="json")
    return dict(vars(item))


def require_project(project_id: UUID) -> dict[str, Any]:
    if project_id not in projects:
        raise HTTPException(404, "project_not_found")
    return projects[project_id]


def require_analysis(analysis_id: UUID) -> dict[str, Any]:
    if analysis_id not in analyses:
        raise HTTPException(404, "analysis_not_found")
    return analyses[analysis_id]


def public_analysis(record: dict[str, Any]) -> dict[str, Any]:
    return {key: record.get(key) for key in ANALYSIS_PUBLIC_KEYS}


def paginate(items: list[dict[str, Any]], cursor: str | None, limit: int) -> dict[str, Any]:
    try:
        offset = int(cursor) if cursor else 0
    except ValueError:
        raise HTTPException(400, "invalid_cursor") from None
    if offset < 0:
        raise HTTPException(400, "invalid_cursor")
    page = items[offset:offset + limit]
    has_more = offset + limit < len(items)
    return {"data": page, "pagination": {"next_cursor": str(offset + limit) if has_more else None, "has_more": has_more}}


def analysis_regions(analysis_id: UUID) -> list[dict[str, Any]]:
    items = [item for item in regions.values() if item["analysis_id"] == str(analysis_id)]
    return sorted(items, key=lambda item: (item.get("page_index", 0), item["bbox"][1], item["bbox"][0]))


def analysis_findings(analysis_id: UUID) -> list[dict[str, Any]]:
    return [item for item in findings.values() if item["analysis_id"] == str(analysis_id)]


def store_findings(analysis_id: UUID, items: list[Any]) -> None:
    for key in [key for key, item in findings.items() if item["analysis_id"] == str(analysis_id)]:
        del findings[key]
    for raw in items:
        item = to_dict(raw)
        for key in ("isms_p_controls", "evidence", "audit_questions", "evidence_required"):
            item.setdefault(key, [])
        finding_id = uuid4()
        findings[finding_id] = {**item, "id": finding_id, "analysis_id": str(analysis_id)}


def review_status(analysis_id: UUID) -> str:
    has_regions = bool(analysis_regions(analysis_id))
    needs_review = any(item["status"] == "needs_review" for item in analysis_findings(analysis_id))
    return "needs_review" if needs_review or not has_regions else "completed"


def run_analysis(analysis_id: UUID, asset_ids: list[UUID]) -> None:
    record = analyses[analysis_id]
    record["status"] = "running"
    try:
        pipeline = AnalysisPipeline()
        all_findings: list[Any] = []
        with ocr_lock:
            results = [pipeline.run(Path(assets[asset_id]["path"]), str(asset_id)) for asset_id in asset_ids]
        with store_lock:
            for page_index, result in enumerate(results):
                block_of_region: dict[str, str] = {}
                for block in result["blocks"]:
                    block_id = str(block["id"])
                    region_ids = [str(region.id) for region in block["regions"]]
                    for region_id in region_ids:
                        block_of_region[region_id] = block_id
                    blocks[block_id] = {
                        "id": block_id,
                        "analysis_id": str(analysis_id),
                        "region_ids": region_ids,
                        "document_type": block.get("document_type", "auto"),
                        "header_text": block.get("header_text") or "",
                        "checkbox_region_ids": [str(item) for item in block.get("checkbox_region_ids", [])],
                        "case_ids": block.get("case_ids", []),
                    }
                for region in result["regions"]:
                    item = to_dict(region)
                    region_id = str(item["id"])
                    item.update({"id": region_id, "analysis_id": str(analysis_id), "page_index": page_index, "consent_block_id": block_of_region.get(region_id)})
                    regions[region_id] = item
                all_findings.extend(result["findings"])
            store_findings(analysis_id, all_findings)
            record["status"] = review_status(analysis_id)
    except Exception as exc:
        logger.exception("analysis %s failed", analysis_id)
        record["status"] = "failed"
        record["error_code"] = type(exc).__name__


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "mode": "pattern-only"}


@app.post("/api/v1/projects", status_code=201)
def create_project(payload: ProjectCreate) -> dict[str, Any]:
    project_id = uuid4()
    record = {"id": project_id, **payload.model_dump(), "created_at": now()}
    projects[project_id] = record
    return record


@app.get("/api/v1/projects")
def list_projects(cursor: str | None = None, limit: int = Query(20, ge=1, le=100)) -> dict[str, Any]:
    return paginate(sorted(projects.values(), key=lambda item: item["created_at"]), cursor, limit)


@app.post("/api/v1/projects/{project_id}/assets", status_code=201)
async def upload_asset(project_id: UUID, file: UploadFile = File(...), sort_order: int = Form(..., ge=0)) -> dict[str, Any]:
    require_project(project_id)
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "file_too_large")
    try:
        with Image.open(io.BytesIO(data)) as image:
            image_format, (width, height) = image.format, image.size
            image.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise HTTPException(415, "unsupported_image_type") from None
    if image_format not in IMAGE_FORMATS:
        raise HTTPException(415, "unsupported_image_type")
    if width * height > MAX_IMAGE_PIXELS:
        raise HTTPException(413, "image_too_large")
    mime_type, suffix = IMAGE_FORMATS[image_format]
    asset_id = uuid4()
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    target = UPLOAD_DIR / f"{asset_id}{suffix}"
    target.write_bytes(data)
    record = {
        "id": asset_id,
        "project_id": project_id,
        "filename": Path(file.filename or "upload").name,
        "path": str(target),
        "sha256": hashlib.sha256(data).hexdigest(),
        "mime_type": mime_type,
        "sort_order": sort_order,
        "width": width,
        "height": height,
    }
    assets[asset_id] = record
    return {key: value for key, value in record.items() if key != "path"}


@app.post("/api/v1/projects/{project_id}/analyses", status_code=202)
def start_analysis(project_id: UUID, payload: AnalysisCreate, background_tasks: BackgroundTasks) -> dict[str, Any]:
    require_project(project_id)
    project_assets = sorted((item for item in assets.values() if item["project_id"] == project_id), key=lambda item: (item["sort_order"], item["sha256"]))
    if not project_assets:
        raise HTTPException(400, "asset_required")
    supported = {"rule_version": RULE_VERSION, "pattern_version": PATTERN_VERSION, "threshold_version": THRESHOLD_VERSION}
    requested = payload.model_dump()
    mismatched = [key for key, value in supported.items() if requested.get(key) != value]
    if mismatched:
        raise HTTPException(400, "unsupported_version: " + ", ".join(f"{key}={supported[key]} only" for key in mismatched))
    analysis_id = uuid4()
    record = {"id": analysis_id, "project_id": project_id, "status": "queued", "error_code": None, "created_at": now(), **requested}
    analyses[analysis_id] = record
    background_tasks.add_task(run_analysis, analysis_id, [item["id"] for item in project_assets])
    return public_analysis(record)


@app.get("/api/v1/analyses/{analysis_id}")
def get_analysis(analysis_id: UUID) -> dict[str, Any]:
    return public_analysis(require_analysis(analysis_id))


@app.get("/api/v1/analyses/{analysis_id}/regions")
def list_regions(analysis_id: UUID, cursor: str | None = None, limit: int = Query(20, ge=1, le=100)) -> dict[str, Any]:
    require_analysis(analysis_id)
    return paginate(analysis_regions(analysis_id), cursor, limit)


@app.get("/api/v1/analyses/{analysis_id}/consent-blocks")
def list_consent_blocks(analysis_id: UUID) -> list[dict[str, Any]]:
    require_analysis(analysis_id)
    return [item for item in blocks.values() if item["analysis_id"] == str(analysis_id)]


@app.post("/api/v1/analyses/{analysis_id}/slots", status_code=201)
def create_slot(analysis_id: UUID, payload: SlotCreate) -> dict[str, Any]:
    require_analysis(analysis_id)
    data = payload.model_dump(mode="json")
    for region_id in data["region_ids"]:
        if regions.get(str(region_id), {}).get("analysis_id") != str(analysis_id):
            raise HTTPException(400, "region_not_in_analysis")
    block_id = data.get("consent_block_id")
    if block_id is not None and blocks.get(str(block_id), {}).get("analysis_id") != str(analysis_id):
        raise HTTPException(400, "consent_block_not_in_analysis")
    with store_lock:
        existing = next((item for item in slots.values() if item["analysis_id"] == str(analysis_id) and item["slot_type"] == data["slot_type"] and item.get("consent_block_id") == block_id), None)
        slot_id = existing["id"] if existing else uuid4()
        record = {**data, "id": slot_id, "analysis_id": str(analysis_id)}
        slots[slot_id] = record
    return record


@app.get("/api/v1/analyses/{analysis_id}/findings")
def list_findings(analysis_id: UUID, cursor: str | None = None, limit: int = Query(20, ge=1, le=100), status: str | None = None) -> dict[str, Any]:
    require_analysis(analysis_id)
    if status is not None and status not in STATUS_PRIORITY:
        raise HTTPException(400, "invalid_status")
    items = [item for item in analysis_findings(analysis_id) if status is None or item["status"] == status]
    items.sort(key=lambda item: (STATUS_PRIORITY.index(item["status"]) if item["status"] in STATUS_PRIORITY else len(STATUS_PRIORITY), item["rule_id"]))
    return paginate(items, cursor, limit)


@app.get("/api/v1/analyses/{analysis_id}/isms-p-summary")
def isms_summary(analysis_id: UUID) -> dict[str, Any]:
    require_analysis(analysis_id)
    items: dict[str, dict[str, Any]] = {}
    for finding in analysis_findings(analysis_id):
        for control in finding.get("isms_p_controls", []):
            entry = items.setdefault(control, {"control_id": control, "status": "not_applicable", "finding_count": 0, "rule_ids": []})
            entry["finding_count"] += 1
            if finding["rule_id"] not in entry["rule_ids"]:
                entry["rule_ids"].append(finding["rule_id"])
            if finding["status"] in STATUS_PRIORITY and STATUS_PRIORITY.index(finding["status"]) < STATUS_PRIORITY.index(entry["status"]):
                entry["status"] = finding["status"]
    for entry in items.values():
        entry["rule_ids"].sort()
    return {"analysis_id": analysis_id, "items": [items[key] for key in sorted(items)]}


@app.post("/api/v1/analyses/{analysis_id}/corrections", status_code=202)
def save_correction(analysis_id: UUID, payload: CorrectionCreate) -> dict[str, Any]:
    analysis = require_analysis(analysis_id)
    record = regions.get(str(payload.region_id))
    if record is None or record["analysis_id"] != str(analysis_id):
        raise HTTPException(404, "region_not_found")
    # exclude_unset: "checked": null(판정불가로 되돌림)을 명시적 값으로 보존한다.
    patch = payload.patch.model_dump(mode="json", exclude_unset=True)
    block_id = patch.get("consent_block_id")
    if block_id is not None and blocks.get(str(block_id), {}).get("analysis_id") != str(analysis_id):
        raise HTTPException(400, "consent_block_not_in_analysis")
    with store_lock:
        corrections.append({"id": uuid4(), "analysis_id": str(analysis_id), "region_id": str(payload.region_id), "patch": patch, "created_at": now()})
        if "text" in patch:
            record["text"] = patch["text"]
        features = record.setdefault("visual_features", {})
        features.update({key: patch[key] for key in (*EMPHASIS_FLAGS, "checked") if key in patch})
        if any(key in patch for key in EMPHASIS_FLAGS):
            features["is_emphasized"] = any(features.get(key) for key in EMPHASIS_FLAGS)
        if "case_id" in patch:
            record["case_id"] = patch["case_id"]
        if "consent_block_id" in patch:
            for block in blocks.values():
                if str(payload.region_id) in block["region_ids"]:
                    block["region_ids"].remove(str(payload.region_id))
            if block_id is not None:
                blocks[str(block_id)]["region_ids"].append(str(payload.region_id))
            record["consent_block_id"] = block_id
        rerun = getattr(AnalysisPipeline, "rerun_rules", None)
        if payload.rerun_rules and rerun is not None:
            analysis_blocks = [item for item in blocks.values() if item["analysis_id"] == str(analysis_id)]
            analysis_slots = [item for item in slots.values() if item["analysis_id"] == str(analysis_id)]
            store_findings(analysis_id, rerun(AnalysisPipeline(), analysis_regions(analysis_id), analysis_blocks, analysis_slots))
            analysis["status"] = review_status(analysis_id)
    return public_analysis(analysis)


@app.post("/api/v1/analyses/{analysis_id}/html", status_code=201)
def generate_html(analysis_id: UUID, payload: HtmlCreate) -> dict[str, Any]:
    analysis = require_analysis(analysis_id)
    if analysis["status"] in {"queued", "running"}:
        raise HTTPException(409, "analysis_not_finished")
    rows = [{"key": key, "label": label, "emphasis": emphasis, "value": payload.fields.get(key, "").strip()} for key, label, emphasis in HTML_FIELDS]
    html = jinja_env.get_template("base.html").render(
        rows=rows,
        template_version=payload.template_version,
        rule_version=analysis["rule_version"],
        pattern_version=analysis["pattern_version"],
        threshold_version=analysis["threshold_version"],
    )
    artifact_id = uuid4()
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    (GENERATED_DIR / f"{artifact_id}.html").write_text(html, encoding="utf-8")
    return {
        "id": artifact_id,
        "analysis_id": analysis_id,
        "template_version": payload.template_version,
        "download_url": f"/api/v1/html/{artifact_id}/download",
        "placeholders": [row["key"] for row in rows if not row["value"]],
    }


@app.get("/api/v1/html/{artifact_id}/download")
def download_html(artifact_id: UUID) -> FileResponse:
    path = GENERATED_DIR / f"{artifact_id}.html"
    if not path.exists():
        raise HTTPException(404, "html_not_found")
    filename = f"개인정보_동의문_{artifact_id}.html"
    headers = {"Content-Disposition": f"attachment; filename=\"consent_{artifact_id}.html\"; filename*=UTF-8''{quote(filename)}"}
    return FileResponse(path, media_type="text/html; charset=utf-8", headers=headers)
