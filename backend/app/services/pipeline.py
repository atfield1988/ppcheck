"""분석 파이프라인. run_full_analysis 는 OCR부터 전부, rerun_rules_only 는 저장된 영역으로 규칙만 다시 평가한다."""
from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
from typing import Any, Sequence
from uuid import NAMESPACE_URL, uuid5

import numpy as np
from PIL import Image, ImageOps
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import config
from app.database import SessionLocal
from app.models import domain as m
from app.services import layout_cluster as layout
from app.services import image_features, rule_engine, slot_detector
from app.services.case_router import BlockView, route
from app.services.ocr_provider import get_provider
from app.services.textnorm import compact, marker

logger = logging.getLogger(__name__)
ocr_lock = threading.Lock()  # CPU 전용·16GB 환경: OCR 은 한 번에 한 건만
EMPHASIS_FLAGS = ("is_bold", "is_larger", "has_underline", "color_highlight")
EXCLUDED_FROM_HASH = {"created_at", "finished_at", "result_hash", "duration_ms"}
DARK_MODE_NOTICE = "지원 범위 밖(다크 모드) — 라이트 테마로 다시 캡처하세요"


def analysis_notices(pages: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """분석 단위 안내(판정 아님). 어두운 배경으로 감지된 페이지마다 하나. 라이트 화면만 있으면 빈 목록이다."""
    return [{"code": "dark_mode_unsupported", "page_index": page["page_index"], "asset_id": page["asset_id"], "message": DARK_MODE_NOTICE}
            for page in sorted(pages, key=lambda item: item["page_index"]) if page.get("dark_background")]


def new_id(analysis_id: str, kind: str, index: int) -> str:
    return str(uuid5(NAMESPACE_URL, f"ppcheck/{analysis_id}/{kind}/{index}"))


def load_image(path) -> np.ndarray:
    """EXIF 회전을 적용한 BGR 배열. 모든 좌표는 이 배열의 픽셀 기준이다."""
    Image.MAX_IMAGE_PIXELS = config.MAX_IMAGE_PIXELS
    with Image.open(path) as image:
        rgb = ImageOps.exif_transpose(image).convert("RGB")
    return np.ascontiguousarray(np.asarray(rgb)[:, :, ::-1])


def region_dict(row: m.Region) -> dict[str, Any]:
    return {
        "id": row.id, "asset_id": row.asset_id, "page_index": row.page_index, "kind": row.kind, "bbox": list(row.bbox), "text": row.text,
        "confidence": row.confidence, "visual_features": dict(row.visual_features), "vy1": row.virtual_y1, "vy2": row.virtual_y2,
        "consent_block_id": row.consent_block_id, "corrected": row.corrected,
    }


def page_capture_states(pages: Sequence[dict[str, Any]]) -> dict[int, str]:
    """분석 pages 의 page_index → capture_state. 이 키가 생기기 전의 분석은 unknown 으로 읽는다."""
    return {int(page["page_index"]): page.get("capture_state", "unknown") for page in pages}


def assess(regions: Sequence[dict[str, Any]], block_defs: Sequence[dict[str, Any]], manual_slots: Sequence[dict[str, Any]], project: dict[str, Any], total_height: float, capture_states: dict[int, str] | None = None) -> tuple[list[BlockView], list[dict[str, Any]], list[dict[str, Any]]]:
    """영역·블록 구성에서 슬롯, Case, 규칙 판정을 계산한다. DB·이미지에 접근하지 않는 순수 함수다.

    capture_states: page_index → 업로드 시 표시한 캡처 상태(unknown|initial|after_interaction). 없으면 모두 unknown.
    """
    case_types = {case["case_id"]: case["type"] for case in config.catalog()["cases"]}
    views: list[BlockView] = []
    automatic: list[dict[str, Any]] = []
    for definition in sorted(block_defs, key=lambda item: item["index"]):
        members = sorted((region for region in regions if region.get("consent_block_id") == definition["id"]), key=lambda region: (region["vy1"], region["bbox"][0], region["kind"]))
        texts = [region for region in members if region["kind"] == "text"]
        if not texts:
            continue
        controls = [region for region in members if region["kind"] == "control"] + [region for region in texts if "checked" in region["visual_features"]]
        header = next((region for region in texts if region["id"] == definition.get("header_region_id")), texts[0])
        view = BlockView(id=definition["id"], index=definition["index"], texts=texts, controls=controls, header=header, is_master=bool(definition.get("is_master")))
        detected = [] if view.is_master else slot_detector.detect_slots(texts, total_height)
        for slot in detected:
            slot["consent_block_id"] = view.id
        automatic.extend(detected)
        view.slots = slot_detector.merge_manual(detected, [slot for slot in manual_slots if slot.get("consent_block_id") == view.id])
        route(view, project)
        forced = next((region["visual_features"]["manual_case_id"] for region in texts if region["visual_features"].get("manual_case_id") in case_types), None)
        if forced:
            view.case_ids = [forced, *[case_id for case_id in view.case_ids if case_id != forced]]
            view.primary_case, view.type, view.type_source = forced, case_types[forced], "manual"
            view.routing_notes.append(f"검수자가 Case 를 {forced}(으)로 지정했습니다.")
        views.append(view)
    mark_fragments(views)
    # 문서 맨 아래의 공통 고지("위 동의를 거부하실 수 있으나 …")는 앞의 블록들에도 적용된다.
    active = [view for view in views if not view.is_master and not view.skip_reason]
    if len(active) >= 2:
        donor = active[-1]
        for name in ("refusal_right", "disadvantage"):
            slot = donor.slots.get(name)
            if slot and marker("shared_scope").search(compact(slot.get("value", ""))):
                for view in active[:-1]:
                    if name not in view.slots:
                        view.shared_slots[name] = slot
    return views, automatic, rule_engine.evaluate(views, capture_states)


def mark_fragments(views: Sequence[BlockView]) -> None:
    """조각 블록을 규칙 평가에서 뺀다(1.0.22). 레이아웃 분할이 한 동의를 여러 블록으로 나눴을 때 생기는 오탐을 막는다.

    - 이어지는 문단: 동의 컨트롤이 없고, 제목 줄이 거부권·동의 간주 문장으로 시작하며, 목적·항목·보유기간·제공받는 자 슬롯이 없는 블록.
      거부권·불이익 슬롯은 앞 블록에 합친다(공통 범위 문구 '위 동의' 등이면 앞의 모든 블록에).
    - 입력란: 제목 줄이 '…을 입력해 주세요' 같은 입력 안내이고 동의 컨트롤·내용 슬롯이 없는 블록.
    - 개인정보 문구가 없는 안내(A형): 어느 줄에도 개인정보 처리 낱말이 없고 슬롯이 없는 블록(페이지 제목·유의사항).
    """
    spec = config.patterns()["fragments"]
    continuation, prompt, privacy = (re.compile(spec[key]) for key in ("continuation", "input_prompt", "privacy_words"))
    shared = marker("shared_scope")
    title_like = re.compile(spec["title_like"])
    previous: list[BlockView] = []
    pending_title = ""
    for view in views:
        if view.is_master or view.skip_reason:
            continue
        substantive = any(name in view.slots for name in spec["substantive_slots"])
        header = compact(view.header_text)
        head = compact("".join(text for _, text in view.lines[:3]))  # 줄바꿈된 문장('…동의하신 것으로' / '간주됩니다')을 이어 본다
        controls = _controls_near_header(view)  # 아래쪽 '맨 위로' 버튼 등 제목 줄과 떨어진 컨트롤은 동의 수단이 아니다
        if not controls and not substantive and previous and continuation.search(head):
            for name in ("refusal_right", "disadvantage"):
                slot = view.slots.get(name)
                if not slot:
                    continue
                targets = previous if shared.search(compact(slot.get("value", ""))) else previous[-1:]
                for target in targets:
                    if name not in target.slots:
                        target.shared_slots[name] = slot
            view.skip_reason = spec["reasons"]["continuation"]
        elif not controls and not substantive and prompt.search(header):
            view.skip_reason = spec["reasons"]["input_prompt"]
        elif view.type == "A" and not view.slots and not any(privacy.search(compact(text)) for _, text in view.lines):
            view.skip_reason = spec["reasons"]["no_privacy"]
        if view.skip_reason:
            view.routing_notes.append(view.skip_reason)
            if view.skip_reason == spec["reasons"]["no_privacy"] and len(view.texts) <= 2:
                pending_title = view.header_text  # 제목 조각(팝업 제목 등): 다음 블록의 맥락으로 넘긴다
            continue
        if pending_title:
            view.context_titles.append(pending_title)
            pending_title = ""
        elif previous and not controls and not title_like.search(header):
            view.context_titles.append(previous[-1].header_text)  # 표가 행 중간에서 나뉜 이어짐: 앞 블록 제목을 맥락으로(2차)
        previous.append(view)


def _controls_near_header(view: BlockView) -> list[dict[str, Any]]:
    """제목 줄과 세로로 겹치거나 바로 옆(제목 높이 1.5배 안)에 있는 컨트롤."""
    if view.header is None:
        return list(view.controls)
    top, bottom = view.header["vy1"], view.header["vy2"]
    margin = (bottom - top) * 1.5
    return [control for control in view.controls if control["vy1"] <= bottom + margin and control["vy2"] >= top - margin]


def block_payload(view: BlockView) -> dict[str, Any]:
    labels = {"A": "안내·고지", "B": "필수 동의", "C": "선택 동의"}
    return {
        "document_type": "master_toggle" if view.is_master else "이용약관(개인정보 동의 아님)" if view.skip_reason else labels[view.type],
        "block_type": view.type, "type_source": view.type_source, "header_text": view.header_text,
        "areas": view.areas, "case_ids": view.case_ids, "primary_case": view.primary_case, "routing_notes": view.routing_notes,
        "region_ids": [region["id"] for region in sorted([*view.texts, *[c for c in view.controls if c["kind"] == "control"]], key=lambda region: (region["vy1"], region["bbox"][0], region["kind"]))],
        "checkbox_region_ids": [region["id"] for region in view.controls],
    }


def canonical_hash(payload: dict[str, Any], ids: Sequence[str]) -> str:
    """ID·시각을 뺀 정규화 결과의 SHA-256. ID 는 등장 순서 번호로 바꿔 참조 관계만 남긴다."""
    alias = {identifier: f"#{index}" for index, identifier in enumerate(ids)}

    def clean(value: Any) -> Any:
        if isinstance(value, dict):
            return {key: clean(item) for key, item in sorted(value.items()) if key not in EXCLUDED_FROM_HASH}
        if isinstance(value, list):
            return [clean(item) for item in value]
        if isinstance(value, str):
            return alias.get(value, value)
        return value

    return hashlib.sha256(json.dumps(clean(payload), ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _store_assessment(session: Session, analysis: m.Analysis, regions: Sequence[dict[str, Any]], block_defs: Sequence[dict[str, Any]], project: dict[str, Any]) -> None:
    manual_rows = session.scalars(select(m.Slot).where(m.Slot.analysis_id == analysis.id, m.Slot.source == "manual").order_by(m.Slot.order_index)).all()
    manual = [{"slot_type": row.slot_type, "value": row.value, "region_ids": list(row.region_ids), "source": "manual", "consent_block_id": row.consent_block_id} for row in manual_rows]
    total_height = max((region["vy2"] for region in regions), default=0.0)
    views, automatic, findings = assess(regions, block_defs, manual, project, total_height, page_capture_states(analysis.pages or []))

    payloads = {view.id: block_payload(view) for view in views}
    for row in session.scalars(select(m.ConsentBlock).where(m.ConsentBlock.analysis_id == analysis.id)).all():
        row.data = payloads.get(row.id, {**row.data, "region_ids": [], "checkbox_region_ids": [], "case_ids": [], "areas": []})

    session.execute(delete(m.Slot).where(m.Slot.analysis_id == analysis.id, m.Slot.source == "automatic"))
    for index, slot in enumerate(automatic):
        session.add(m.Slot(id=new_id(analysis.id, "slot", index), analysis_id=analysis.id, consent_block_id=slot["consent_block_id"], slot_type=slot["slot_type"], value=slot["value"], region_ids=slot["region_ids"], source="automatic", order_index=index))
    session.execute(delete(m.Finding).where(m.Finding.analysis_id == analysis.id))
    for index, finding in enumerate(findings):
        session.add(m.Finding(id=new_id(analysis.id, "finding", index), analysis_id=analysis.id, order_index=index, rule_id=finding["rule_id"], status=finding["status"], consent_block_id=finding.get("consent_block_id"), data=finding))

    low_confidence = any(region["kind"] == "text" and region["confidence"] < config.thresholds()["ocr"]["minimum_confidence_for_auto_pattern"] and not region.get("corrected") for region in regions)
    open_items = any(finding["status"] in ("violation", "deficient", "needs_review") for finding in findings)
    analysis.status = "needs_review" if open_items or low_confidence or not views else "completed"
    analysis.error_code = None
    analysis.finished_at = m.utcnow()
    ordered_ids = [page["asset_id"] for page in analysis.pages] + [region["id"] for region in regions] + [definition["id"] for definition in block_defs]
    hash_regions = [{key: value for key, value in region.items() if not key.startswith("_")} for region in regions]
    analysis.result_hash = canonical_hash({
        "versions": [analysis.rule_version, analysis.pattern_version, analysis.threshold_version, analysis.ocr_model_version, analysis.mapping_version],
        "pages": analysis.pages, "regions": hash_regions, "blocks": [payloads.get(definition["id"]) for definition in block_defs],
        "slots": [*automatic, *manual], "findings": findings, "summary": rule_engine.rollup(findings),
    }, ordered_ids)


def _project_dict(project: m.Project) -> dict[str, Any]:
    return {"document_type": project.document_type, "age_group": project.age_group, "actor_role": project.actor_role}


def run_full_analysis(analysis_id: str) -> None:
    """백그라운드 작업. 요청 세션을 쓰지 않고 자체 세션을 연다. 실패는 failed + error_code 로 남긴다."""
    with SessionLocal() as session:
        analysis = session.get(m.Analysis, analysis_id)
        if analysis is None:
            return
        try:
            analysis.status = "running"
            session.commit()
            project = session.get(m.Project, analysis.project_id)
            assets = session.scalars(select(m.Asset).where(m.Asset.project_id == analysis.project_id).order_by(m.Asset.sort_order, m.Asset.created_at, m.Asset.id)).all()
            if not assets:
                raise ValueError("asset_required")
            provider = get_provider()
            images = [load_image(config.UPLOAD_DIR / asset.stored_name) for asset in assets]
            with ocr_lock:
                lines = [provider.recognize(image) for image in images]
            pages, separators_by_page = [], []
            for index, (asset, image, page_lines) in enumerate(zip(assets, images, lines)):
                regions, separators = layout.extract_page(image, page_lines, asset.id, index)
                pages.append(regions)
                separators_by_page.append(separators)
            offsets = layout.stitch_offsets(images) if analysis.stitch_images else []
            if not analysis.stitch_images:
                top = 0.0
                for image in images:
                    offsets.append((top, 0.0))
                    top += image.shape[0]
            regions = layout.apply_virtual_coordinates(pages, offsets)
            separators = [value + offset for values, (offset, overlap) in zip(separators_by_page, offsets) for value in values if value > overlap]
            total_height = max((offset + image.shape[0] for image, (offset, _) in zip(images, offsets)), default=0.0)
            page_starts = [] if analysis.stitch_images else [offset for offset, _ in offsets]
            blocks = layout.build_blocks(regions, separators, total_height, page_starts)
            layout.apply_emphasis(regions, blocks)

            for index, region in enumerate(regions):
                region["id"] = new_id(analysis.id, "region", index)
            block_defs = []
            for block in blocks:
                block_id = new_id(analysis.id, "block", block["index"])
                for region in block["regions"]:
                    region["consent_block_id"] = block_id
                block_defs.append({"id": block_id, "index": block["index"], "header_region_id": block["header"]["id"], "is_master": block["is_master"]})

            analysis.ocr_model_version = provider.version
            # 캡처 상태는 분석 시작 시점의 Asset 표시를 페이지에 복사한다(끝난 분석은 자기 복사본을 쓴다, result_hash 에 포함).
            analysis.pages = [{"asset_id": asset.id, "page_index": index, "width": int(image.shape[1]), "height": int(image.shape[0]), "virtual_offset": offset, "overlap": overlap, "capture_state": asset.capture_state or "unknown"} for index, (asset, image, (offset, overlap)) in enumerate(zip(assets, images, offsets))]
            # 다크 모드는 지원 범위 밖: 어두운 배경 페이지에만 표시를 붙인다(라이트 페이지의 결과·해시 구조는 그대로).
            theme_cfg = config.thresholds()["page_theme"]
            for page, image in zip(analysis.pages, images):
                if image_features.page_theme(image, theme_cfg)["dark_background"]:
                    page["dark_background"] = True
            for table in (m.Region, m.ConsentBlock, m.Slot, m.Finding, m.Correction):
                session.execute(delete(table).where(table.analysis_id == analysis.id))
            clean_regions = []
            for index, region in enumerate(regions):
                clean = {key: value for key, value in region.items() if not key.startswith("_")}
                clean.setdefault("consent_block_id", None)
                clean["corrected"] = False
                clean_regions.append(clean)
                session.add(m.Region(id=clean["id"], analysis_id=analysis.id, asset_id=clean["asset_id"], consent_block_id=clean["consent_block_id"], order_index=index, page_index=clean["page_index"], kind=clean["kind"], bbox=clean["bbox"], virtual_y1=clean["vy1"], virtual_y2=clean["vy2"], text=clean["text"], original_text=clean["text"], confidence=clean["confidence"], visual_features=clean["visual_features"]))
            for definition in block_defs:
                session.add(m.ConsentBlock(id=definition["id"], analysis_id=analysis.id, order_index=definition["index"], header_region_id=definition["header_region_id"], is_master=definition["is_master"], data={}))
            session.flush()
            _store_assessment(session, analysis, clean_regions, block_defs, _project_dict(project))
            session.commit()
        except Exception as exc:  # noqa: BLE001 - 어떤 실패든 상태로 남겨야 한다
            logger.exception("analysis %s failed", analysis_id)
            session.rollback()
            analysis = session.get(m.Analysis, analysis_id)
            analysis.status = "failed"
            analysis.error_code = str(exc) if isinstance(exc, ValueError) and str(exc).isidentifier() else type(exc).__name__
            analysis.finished_at = m.utcnow()
            session.commit()


def rerun_rules_only(session: Session, analysis: m.Analysis) -> None:
    """OCR·픽셀 계측을 다시 하지 않고, 저장된(수정 반영된) 영역으로 슬롯·Case·규칙만 다시 평가한다."""
    project = session.get(m.Project, analysis.project_id)
    rows = session.scalars(select(m.Region).where(m.Region.analysis_id == analysis.id).order_by(m.Region.order_index)).all()
    blocks = session.scalars(select(m.ConsentBlock).where(m.ConsentBlock.analysis_id == analysis.id).order_by(m.ConsentBlock.order_index)).all()
    block_defs = [{"id": block.id, "index": block.order_index, "header_region_id": block.header_region_id, "is_master": block.is_master} for block in blocks]
    _store_assessment(session, analysis, [region_dict(row) for row in rows], block_defs, _project_dict(project))


def apply_correction(session: Session, analysis: m.Analysis, region: m.Region, patch: dict[str, Any]) -> None:
    """사람의 수정을 영역에 반영하고 이력을 남긴다. patch 는 요청에 명시된 키만 담는다."""
    features = dict(region.visual_features)
    previous = {"text": region.text, "consent_block_id": region.consent_block_id, "visual_features": dict(features)}
    if "text" in patch and patch["text"] is not None:
        region.text = patch["text"]
    for key in EMPHASIS_FLAGS:
        if patch.get(key) is not None:
            features[key] = patch[key]
    if any(key in patch for key in EMPHASIS_FLAGS):
        features["is_emphasized"] = any(features.get(key) for key in EMPHASIS_FLAGS)
    if "checked" in patch:
        features["checked"] = patch["checked"]  # None = 판정불가로 되돌림
    if "case_id" in patch:
        features["manual_case_id"] = patch["case_id"]
    if "consent_block_id" in patch:
        region.consent_block_id = patch["consent_block_id"]
    region.visual_features = features
    region.corrected = True
    count = len(session.scalars(select(m.Correction.id).where(m.Correction.analysis_id == analysis.id)).all())
    session.add(m.Correction(id=new_id(analysis.id, "correction", count), analysis_id=analysis.id, region_id=region.id, patch=patch, previous=previous))
