"""분석 파이프라인. run_full_analysis 는 OCR부터 전부, rerun_rules_only 는 저장된 영역으로 규칙만 다시 평가한다."""
from __future__ import annotations

import hashlib
import io
import json
import logging
import re
import threading
from bisect import bisect_right
from typing import Any, Callable, Mapping, Sequence
from uuid import NAMESPACE_URL, uuid5

import numpy as np
from PIL import Image, ImageOps
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import config
from app.database import SessionLocal
from app.models import domain as m
from app.services import layout_cluster as layout
from app.services import image_features, review_scope, rule_engine, slot_detector
from app.services import case_router
from app.services.case_router import BlockView, route
from app.services.ocr_provider import get_provider
from app.services.textnorm import compact, marker, marks, rx

logger = logging.getLogger(__name__)
ocr_lock = threading.Lock()  # CPU 전용·16GB 환경: OCR 은 한 번에 한 건만
EMPHASIS_FLAGS = ("is_bold", "is_larger", "has_underline", "color_highlight")
# engine_version·runtime_versions 는 기록만 하고 해시에 넣지 않는다(외부 감사 S6-02, 2026-12-11 사용자 결정 ④ — id·시각과 같은 방식으로 명시)
EXCLUDED_FROM_HASH = {"created_at", "finished_at", "result_hash", "duration_ms", "engine_version", "runtime_versions"}
DARK_MODE_NOTICE = "지원 범위 밖(다크 모드) — 라이트 테마로 다시 캡처하세요"
MODEL_MISMATCH_NOTICE = "OCR 모델 파일이 manifest와 다름 — 결정론 보장 안 됨"
# 점검하지 않은 화면 안내(UNASSESSED-SCREEN, 2026-12-23 사용자 결정 Q4). 안내와 상태는 result_hash 에 들어가지 않는다.
NO_ASSESSED_NOTICE = "점검한 동의 없음 — 개인정보 동의·고지로 점검한 블록이 없습니다. 적합하다는 뜻이 아닙니다."
# 목록 화면만 올린 분석(DOCUMENT-ONLY, 2026-12-26 사용자 지시 D-5). 목록과 상세를 자동으로 연결하지 않는다
DETAIL_NOT_CHECKED_NOTICE = "상세 내용은 점검하지 않았습니다. 목록 화면에 보이는 제목, 필수·선택 표시, '광고' 표시, 체크박스만 점검했습니다."
NO_TEXT_NOTICE = "읽은 글자가 없어 이 장은 점검하지 못했습니다."
NO_NEW_TEXT_NOTICE = "읽은 글자가 없어(글자를 인식하지 못했거나 앞 장과 겹치는 내용뿐) 이 장에서 따로 점검한 내용이 없습니다."
EXCLUDED_FIELDS_NOTICE = "점검에서 제외된 블록에 개인정보 고지 칸(목적·항목·보유기간 등)이 있습니다. 이 장의 동의 내용을 직접 확인하세요."
# 겹치지 않은 장(PAGE-JOIN, 2026-12-24 사용자 지시 묶음 5-2)
PAGE_JOIN_NOTICE = "앞 장과 겹치는 부분이 없습니다. 이어진 화면인지 확인이 필요합니다. 이어진 화면이면 앞 장의 끝부분이 함께 보이게 캡처하세요."
# 글자가 많이 깨진 장(PAGE-READING, 2026-12-24 사용자 지시 묶음 5-4)
GARBLED_NOTICE = "읽은 글자의 평균 신뢰도가 {mean:.2f}로 낮아 글자가 많이 깨졌을 수 있습니다. 이 장의 판정은 원문과 대조해야 합니다. 원본 PNG 캡처로 다시 분석하세요."
PAGE_JOIN_CODE = "page_join"
PAGE_JOIN_REASON = "이 판정에 필요한 내용이 앞뒤 화면과 겹치지 않은 {pages}번째 장에만 있습니다. 같은 동의의 이어진 화면인지 확인이 필요합니다."
PAGE_JOIN_QUESTION = "{own}번째 장과 {pages}번째 장이 사이에 빠진 내용 없이 이어진 한 화면인지"
ASSESSED_TYPES = {"A": "안내·고지", "B": "필수 동의", "C": "선택 동의"}   # 규칙을 평가한 블록의 document_type
MERGED_TYPE = "조각(앞 블록에 합쳐 평가)"


def is_assessed(block: dict[str, Any]) -> bool:
    """규칙을 평가한 블록인가(저장된 블록: is_master·data). 전체 동의, 제외된 블록, 앞 블록에 합친 조각, 영역이 남지 않은 블록은 아니다."""
    data = block.get("data") or {}
    return not block["is_master"] and data.get("document_type") in ASSESSED_TYPES.values() and bool(data.get("region_ids"))


def _excluded_notice_pages(blocks: Sequence[dict[str, Any]], regions: Sequence[dict[str, Any]]) -> set[int]:
    """규칙 평가에서 빠진 블록(합쳐 평가한 조각은 제외)에 값이 있는 고지 칸(fragments.substantive_slots)이 있는 장."""
    pages: set[int] = set()
    for block in blocks:
        if is_assessed(block) or (block.get("data") or {}).get("document_type") == MERGED_TYPE:
            continue
        texts = sorted((region for region in regions if region["kind"] == "text" and region.get("consent_block_id") == block["id"]), key=_order)
        page_of = {region["id"]: region["page_index"] for region in texts}
        slots = {slot["slot_type"]: slot for slot in slot_detector.detect_slots(texts, max(region["vy2"] for region in texts))} if texts else {}
        pages |= {page_of[region_id] for name in case_router.notice_fields(slots) for region_id in slots[name]["region_ids"] if region_id in page_of}
    return pages


def analysis_notices(pages: Sequence[dict[str, Any]], runtime: dict[str, Any] | None = None, blocks: Sequence[dict[str, Any]] | None = None,
                     regions: Sequence[dict[str, Any]] = ()) -> list[dict[str, Any]]:
    """분석 단위 안내(판정 아님). 장마다: 어두운 배경, 글자 0줄, 제외된 블록의 개인정보 고지 칸. 분석 전체(page_index·asset_id 없음): 평가한 블록 없음,
    OCR 모델 파일이 manifest 와 다름. 모두 읽고 평가한 라이트 화면이면 빈 목록이다.

    blocks(저장된 블록 id·is_master·data)·regions 는 끝난 분석에서만 준다(None 이면 점검 여부 안내를 만들지 않는다)."""
    ordered = sorted(pages, key=lambda item: item["page_index"])

    def at(page: dict[str, Any], code: str, message: str) -> dict[str, Any]:
        return {"code": code, "page_index": page["page_index"], "asset_id": page["asset_id"], "message": message}

    notices = [at(page, "dark_mode_unsupported", DARK_MODE_NOTICE) for page in ordered if page.get("dark_background")]
    notices += [at(page, "page_text_garbled", GARBLED_NOTICE.format(mean=page["reading"]["mean_confidence"])) for page in ordered if (page.get("reading") or {}).get("garbled")]
    notices += [at(page, "page_join_unconfirmed", PAGE_JOIN_NOTICE) for page in ordered if page.get("join") == "continued"]
    if blocks is not None:
        read = {region["page_index"] for region in regions if region["kind"] == "text"}
        notices += [at(page, "page_without_text", NO_NEW_TEXT_NOTICE if page.get("overlap") else NO_TEXT_NOTICE) for page in ordered if page["page_index"] not in read]
        excluded = _excluded_notice_pages(blocks, regions)
        notices += [at(page, "excluded_notice_fields", EXCLUDED_FIELDS_NOTICE) for page in ordered if page["page_index"] in excluded]
        if not any(is_assessed(block) for block in blocks):
            notices.append({"code": "no_assessed_block", "page_index": None, "asset_id": None, "message": NO_ASSESSED_NOTICE})
        elif all(block["data"].get("detail_screen", block["data"].get("list_item")) for block in blocks if is_assessed(block)):
            notices.append({"code": "detail_not_checked", "page_index": None, "asset_id": None, "message": DETAIL_NOT_CHECKED_NOTICE})
    if (runtime or {}).get("model_files") == "mismatch":
        notices.append({"code": "ocr_model_mismatch", "page_index": None, "asset_id": None, "message": MODEL_MISMATCH_NOTICE})
    return notices


def load_notices(session: Session, analysis: m.Analysis) -> list[dict[str, Any]]:
    """저장된 분석의 안내. 끝나지 않았거나 실패한 분석은 블록이 없으므로 점검 여부 안내를 만들지 않는다."""
    if analysis.status not in ("needs_review", "completed"):
        return analysis_notices(analysis.pages or [], analysis.runtime_versions)
    blocks = [{"id": row.id, "is_master": row.is_master, "data": row.data or {}}
              for row in session.scalars(select(m.ConsentBlock).where(m.ConsentBlock.analysis_id == analysis.id).order_by(m.ConsentBlock.order_index)).all()]
    regions = [region_dict(row) for row in session.scalars(select(m.Region).where(m.Region.analysis_id == analysis.id, m.Region.kind == "text")).all()]
    return analysis_notices(analysis.pages or [], analysis.runtime_versions, blocks, regions)


def new_id(analysis_id: str, kind: str, index: int) -> str:
    return str(uuid5(NAMESPACE_URL, f"ppcheck/{analysis_id}/{kind}/{index}"))


CAPTURE_FORMATS = ("PNG", "JPEG")   # 해독하는 형식은 이 둘뿐이다


def load_image(path) -> np.ndarray:
    """path 는 파일 경로이거나 파일처럼 읽는 것(BytesIO)이다. EXIF 회전을 적용한 BGR 배열. 모든 좌표는 이 배열의 픽셀 기준이다. 투명한 곳은 흰 바탕에 합친다 — 색이 없는 화소를 그대로 RGB 로 바꾸면
    숨은 값(보통 검정)이 바탕이 되어 검은 글씨가 사라진다(TRANSPARENT-BACKGROUND, 외부 감사 검증 IA-34). 불투명한 캡처는 그대로다."""
    Image.MAX_IMAGE_PIXELS = config.MAX_IMAGE_PIXELS
    with Image.open(path, formats=CAPTURE_FORMATS) as image:
        upright = ImageOps.exif_transpose(image)
        if upright.has_transparency_data:
            clear = upright.convert("RGBA")
            upright = Image.alpha_composite(Image.new("RGBA", clear.size, (255, 255, 255, 255)), clear)
        rgb = upright.convert("RGB")
    return np.ascontiguousarray(np.asarray(rgb)[:, :, ::-1])


def page_reading(lines: Sequence[Any]) -> dict[str, Any]:
    """한 장을 읽은 결과(PAGE-READING): 읽은 줄 수, 평균 신뢰도, 버린 줄 수, 글자가 많이 깨졌는가(참일 때만). 배정되지 않은 줄 수는 with_unassigned_lines 가 더한다."""
    mean = round(sum(line.confidence for line in lines) / len(lines), 4) if lines else None
    garbled = mean is not None and mean < config.thresholds()["ocr"]["garbled_mean_confidence"]
    return {"lines": len(lines), "mean_confidence": mean, "dropped_lines": len(getattr(lines, "lost", ())), **({"garbled": True} if garbled else {})}


def with_unassigned_lines(pages: Sequence[dict[str, Any]], regions: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """장마다 어느 동의(블록)에도 배정되지 않은 글자 줄 수를 더한 pages. 읽은 결과가 없는(이 기록이 생기기 전의) 분석은 그대로 둔다."""
    loose = [region["page_index"] for region in regions if region["kind"] == "text" and not region.get("consent_block_id")]
    return [{**page, "reading": {**page["reading"], "unassigned_lines": loose.count(page["page_index"])}} if page.get("reading") else dict(page) for page in pages]


def region_dict(row: m.Region) -> dict[str, Any]:
    return {
        "id": row.id, "asset_id": row.asset_id, "page_index": row.page_index, "kind": row.kind, "bbox": list(row.bbox), "text": row.text,
        "confidence": row.confidence, "visual_features": dict(row.visual_features), "vy1": row.virtual_y1, "vy2": row.virtual_y2,
        "consent_block_id": row.consent_block_id, "corrected": row.corrected,
    }


# 영역의 내용을 고치는 키. 블록을 옮기거나(consent_block_id) Case 를 정한(case_id) 것은 내용을 확인한 것이 아니다(LETTERS-CONFIRMED, IA-83)
CONTENT_KEYS = frozenset({"text", "checked", *EMPHASIS_FLAGS})


def _corrected_keys(session: Session, analysis: m.Analysis) -> dict[str, set[str]]:
    """영역 id → 사람이 고친 키들(수정 이력에서). '맞음' 확인(text_confirmed)은 취소하면 빠지므로 저장한 차례(이력 id 의 번호)대로 읽는다 — 저장 시각은 같을 수 있다."""
    rows = {row.id: row for row in session.scalars(select(m.Correction).where(m.Correction.analysis_id == analysis.id))}
    order = {new_id(analysis.id, "correction", index): index for index in range(len(rows))}
    keys: dict[str, set[str]] = {}
    for row_id in sorted(rows, key=lambda item: (order.get(item, -1), item)):
        if rows[row_id].consent_block_id:
            continue   # 동의 수단 입력은 영역을 고친 것이 아니다(CONSENT-INPUT)
        found = keys.setdefault(rows[row_id].region_id, set())
        for key, value in rows[row_id].patch.items():
            if key == "text_confirmed" and not value:
                found.discard(key)
            elif value is not None or key == "checked":
                found.add(key)
    return keys


def _letters(kind: str, confidence: float, keys: set[str]) -> str | None:
    """한 줄의 글자 상태(LETTERS-BUTTON): 고친 글자(edited), 사람이 맞다고 확인한 글자(confirmed), 신뢰도가 낮아 확인이 필요한 글자(unsure), 그 밖(clear). 체크박스는 None."""
    if kind != "text":
        return None
    if "text" in keys:
        return "edited"
    if "text_confirmed" in keys:
        return "confirmed"
    return "unsure" if confidence < config.thresholds()["ocr"]["minimum_confidence_for_auto_pattern"] else "clear"


def letters_states(session: Session, analysis: m.Analysis) -> dict[str, str | None]:
    """영역 id → 글자 상태."""
    keys = _corrected_keys(session, analysis)
    rows = session.execute(select(m.Region.id, m.Region.kind, m.Region.confidence).where(m.Region.analysis_id == analysis.id))
    return {region_id: _letters(kind, confidence, keys.get(region_id, set())) for region_id, kind, confidence in rows}


def page_capture_states(pages: Sequence[dict[str, Any]]) -> dict[int, str]:
    """분석 pages 의 page_index → capture_state. 이 키가 생기기 전의 분석은 unknown 으로 읽는다."""
    return {int(page["page_index"]): page.get("capture_state", "unknown") for page in pages}


INPUT_KEYS = ("consent_control", "initial_state")


def given_input(control: str | None, state: str | None) -> dict[str, str]:
    """동의 수단 입력에서 모름이 아닌 것만. 모두 모름이면 빈 것이라 분석 결과(pages)에 아무 키도 더하지 않는다(CONSENT-INPUT)."""
    return {key: value for key, value in zip(INPUT_KEYS, (control, state)) if value and value != "unknown"}


def page_consent_inputs(pages: Sequence[dict[str, Any]]) -> dict[int, dict[str, str]]:
    """분석 pages 의 page_index → 캡처에 입력한 동의 수단(모름이 아닌 것만)."""
    return {int(page["page_index"]): {key: page[key] for key in INPUT_KEYS if page.get(key)} for page in pages}


def consent_inputs(views: Sequence[BlockView], page_inputs: Mapping[int, Mapping[str, str]] | None, block_inputs: Mapping[str, Mapping[str, str]] | None) -> dict[str, rule_engine.ConsentInput]:
    """블록 id → 그 동의에 쓰는 입력. 동의에 직접 입력한 값이 캡처 입력보다 앞선다(합친 조각에 입력한 것도 그 동의의 것).

    캡처 입력은 동의가 놓인 장들의 것을 합친다: 한 장이라도 '있음'이면 있고, 모든 장이 '없음'이어야 없다. 처음 상태는 장마다의 입력이 하나로 모일 때만 쓴다."""
    out = {}
    for view in views:
        pages = sorted({region["page_index"] for region in [*view.texts, *view.controls]})
        own = next((block_inputs[key] for key in (view.id, *view.merged_ids) if key in block_inputs), None) if block_inputs else None
        given = [own] if own is not None else [(page_inputs or {}).get(page, {}) for page in pages]
        controls = [item.get("consent_control", "unknown") for item in given]
        states = {state for item in given if item.get("consent_control") == "present" and (state := item.get("initial_state", "unknown")) != "unknown"}
        control = "present" if "present" in controls else "absent" if controls and set(controls) == {"absent"} else "unknown"
        shown = pages if own is not None else [page for page, item in zip(pages, given) if item.get("initial_state") == "as_shown"]
        made = rule_engine.ConsentInput(control=control, initial=next(iter(states)) if len(states) == 1 and not states & {"as_shown"} else "unknown",
                                        shown_pages=frozenset(shown) if "as_shown" in states else frozenset(), own=own is not None)
        if made != rule_engine.NO_INPUT:
            out[view.id] = made
    return out


def page_joins(pages: Sequence[dict[str, Any]]) -> dict[int, str]:
    """분석 pages 의 page_index → 앞 장과 겹치지 않은 장의 이음 상태(separate|continued, layout.JoinedPages). 겹친 장·첫 장·이 키가 생기기 전의 분석에는 없다."""
    return {int(page["page_index"]): page["join"] for page in pages if page.get("join")}


def assess(regions: Sequence[dict[str, Any]], block_defs: Sequence[dict[str, Any]], manual_slots: Sequence[dict[str, Any]], project: dict[str, Any], total_height: float, capture_states: dict[int, str] | None = None,
           joins: dict[int, str] | None = None, page_inputs: Mapping[int, Mapping[str, str]] | None = None, block_inputs: Mapping[str, Mapping[str, str]] | None = None) -> tuple[list[BlockView], list[dict[str, Any]], list[dict[str, Any]]]:
    """영역·블록 구성에서 슬롯, Case, 규칙 판정을 계산한다. DB·이미지에 접근하지 않는 순수 함수다.

    capture_states: page_index → 업로드 시 표시한 캡처 상태(unknown|initial|after_interaction). 없으면 모두 unknown.
    joins: 앞 장과 겹치지 않은 장(page_joins). 그 장의 값으로만 채워진 적합은 확인필요로 둔다.
    page_inputs·block_inputs: 사용자가 입력한 동의 수단(캡처마다·블록마다, INPUT_KEYS). 없으면 화면에서 본 것으로만 판정한다.
    """
    joins = joins or {}
    views, automatic = build_views(regions, block_defs, manual_slots, project, total_height, joins)
    judge = lambda items: rule_engine.evaluate(items, capture_states, consent_inputs(items, page_inputs, block_inputs))
    findings = judge(views)
    if joins:
        _check_unconnected_pages(findings, views, regions, block_defs, manual_slots, project, total_height, judge, joins)
    return views, automatic, findings


def _check_unconnected_pages(findings: list[dict[str, Any]], views: Sequence[BlockView], regions: Sequence[dict[str, Any]], block_defs: Sequence[dict[str, Any]], manual_slots: Sequence[dict[str, Any]],
                             project: dict[str, Any], total_height: float, judge: Callable[[Sequence[BlockView]], list[dict[str, Any]]], joins: dict[int, str]) -> None:
    """겹치지 않은 다른 장의 값으로만 누락이 채워진 적합을 확인필요로 낮춘다(PAGE-JOIN, 2026-12-24 사용자 지시 묶음 5-2, 외부 감사 검증 IA-31). findings 를 제자리에서 바꾼다.

    동의 제목이 있는 장(과 그 장에 겹쳐 이어진 장)만으로 같은 규칙을 다시 평가해, 거기서 적합이 아닌 판정이 다른 장까지 이으면 적합이 되는 것이 그 경우다.
    강조 계측은 전체에서 잰 값을 그대로 쓴다. 검수자가 직접 지정한 슬롯은 어느 장의 것이든 확인된 값이다."""
    starts = sorted(joins)
    home = {view.id: bisect_right(starts, view.header["page_index"]) for view in views if view.header is not None}
    by_view = {view.id: view for view in views}
    alone: dict[int, dict[tuple[str, str], dict[str, Any]]] = {}
    for finding in findings:
        block_id = finding.get("consent_block_id")
        if finding["status"] != "conforming" or block_id not in home:
            continue
        part = home[block_id]
        if part not in alone:
            own = [{**region, "visual_features": dict(region["visual_features"])} for region in regions if bisect_right(starts, region["page_index"]) == part]
            own_views, _ = build_views(own, block_defs, manual_slots, project, total_height, joins)
            alone[part] = {(item["rule_id"], item.get("consent_block_id")): item for item in judge(own_views)}
        other = alone[part].get((finding["rule_id"], block_id))
        if other is None or other["status"] in ("conforming", "not_applicable"):
            continue
        view = by_view[block_id]
        page_of = {region["id"]: region["page_index"] for region in regions}
        given = {region["page_index"] for region in [*view.texts, *view.controls]} | {page_of[region_id] for slot in view.shared_slots.values() for region_id in slot.get("region_ids", []) if region_id in page_of}
        elsewhere = sorted(page for page in given if bisect_right(starts, page) != part) or sorted(page for page in set(page_of.values()) if bisect_right(starts, page) != part)
        numbers = "·".join(str(page + 1) for page in elsewhere)
        # 다른 장에만 있는 값의 자리를 근거에 더한다(값이 없으면 동의 수단) — 검수자가 볼 곳이고, 양호 HTML 의 '검토 사항'이 어느 값의 문제인지 아는 데도 쓴다
        slot_ids = {region_id for slots in (view.slots, view.shared_slots) for slot in slots.values() for region_id in slot.get("region_ids", [])}
        placed = [region for region in regions if region["id"] in slot_ids and region["page_index"] in elsewhere] or [control for control in view.controls if control["page_index"] in elsewhere]
        finding["evidence"] = [*finding["evidence"], *(item for item in rule_engine.evidence_of(placed) if item not in finding["evidence"])]
        finding.update(status="needs_review", reason_codes=[PAGE_JOIN_CODE], review_causes=[PAGE_JOIN_CODE], reason=PAGE_JOIN_REASON.format(pages=numbers), recommendation=other["recommendation"],
                       audit_questions=[*finding["audit_questions"], PAGE_JOIN_QUESTION.format(own=view.header["page_index"] + 1, pages=numbers)])


def build_views(regions: Sequence[dict[str, Any]], block_defs: Sequence[dict[str, Any]], manual_slots: Sequence[dict[str, Any]], project: dict[str, Any], total_height: float,
                joins: dict[int, str] | None = None) -> tuple[list[BlockView], list[dict[str, Any]]]:
    """assess 의 앞 단계: 블록 구성 → 슬롯 탐지·라우팅 → 판정 단위 병합 → 공통 고지 적용. 규칙 평가는 하지 않는다(강조 속성을 읽지 않는다)."""
    views: list[BlockView] = []
    for definition in sorted(block_defs, key=lambda item: item["index"]):
        members = sorted((region for region in regions if region.get("consent_block_id") == definition["id"]), key=_order)
        texts = [region for region in members if region["kind"] == "text"]
        if not texts:
            continue
        controls = [region for region in members if region["kind"] == "control"] + [region for region in texts if "checked" in region["visual_features"]]
        texts = layout.join_wrapped_titles(texts, controls)   # 체크박스가 가운데에 놓인 여러 줄 제목은 한 영역으로 본다(TITLE-WRAP)
        header = next((region for region in texts if region["id"] == definition.get("header_region_id")), texts[0])
        view = BlockView(id=definition["id"], index=definition["index"], texts=texts, controls=controls, header=header, is_master=bool(definition.get("is_master")))
        _split_controls(view)
        _analyse(view, manual_slots, project, total_height)
        views.append(view)
    resolve_units(views, project, total_height, manual_slots, [page for page, kind in (joins or {}).items() if kind == "separate"])
    automatic = [slot for view in views if not view.merged_into for slot in view.detected_slots]
    # 문서 맨 아래의 공통 고지("위 동의를 거부하실 수 있으나 …")는 앞의 블록들에도 적용된다.
    active = [view for view in views if not view.is_master and not view.skip_reason]
    if len(active) >= 2:
        donor = active[-1]
        for name in ("refusal_right", "disadvantage"):
            slot = donor.slots.get(name)
            if slot and marker("shared_scope").search(compact(slot.get("value", ""))):
                for view in active[:-1]:
                    if name not in view.slots and not _own_refusal(donor, slot, view):
                        view.shared_slots[name] = slot
    for view in views:
        shared = {region_id for slot in view.shared_slots.values() for region_id in slot.get("region_ids", [])}
        view.shared_source = next((other for other in views if other is not view and any(region["id"] in shared for region in other.texts)), None)
    return views, automatic


def _own_refusal(donor: BlockView, slot: dict[str, Any], unit: BlockView, inside: bool = True) -> bool:
    """donor(뒤 동의)의 거부권 고지 slot 이 그 동의의 것이라 앞 동의 unit 에 적용하지 않는가(OWN-REFUSAL, 2026-12-23 결정 Q5 ②).

    - 본문·칸 안(inside 일 때): 고지 문장 아래에 그 동의의 다른 고지 칸이 이어지거나, '거부권' 라벨이 붙은 칸의 값이다.
    - 불이익이 그 동의에만 해당: 고지가 가리키는 처리 영역이 donor 에만 있고 unit 에는 없다. 필수 동의·각 동의를 함께 말하거나 본래 서비스·서비스 이용 제한을
      말하는 고지는 문서 공통 고지다."""
    regions = [region for region in donor.texts if region["id"] in slot.get("region_ids", [])]
    if inside and regions:
        bottom = max(region["vy2"] for region in regions)
        own_ids = {region["id"] for region in regions}
        fields = {region_id for name, other in donor.slots.items() if name not in ("refusal_right", "disadvantage") for region_id in other.get("region_ids", [])}
        if any(region["vy1"] >= bottom for region in donor.texts if region["id"] in fields - own_ids) or any(slot_detector.field_label(region, donor.texts) for region in regions):
            return True
    text = compact(" ".join(donor.slots[name].get("value") or "" for name in ("refusal_right", "disadvantage") if name in donor.slots))
    if marker("shared_all").search(text) or any(rx(config.patterns()["phrases"][name]).search(text) for name in config.patterns()["refusal_disadvantage"]["negatable"]):
        return False
    named = case_router.privacy_matters(text) - {"general"}
    return bool(named & set(donor.areas)) and not named & set(unit.areas)


def baseline_prose(view: BlockView) -> list[dict[str, Any]]:
    """강조 기준선 표본 — 판정 단위의 본문 문장 행(구조 개선 5단계 A, 2026-11-24 사용자 승인). 빼는 것:
    제목 줄, 버튼 줄(rule_engine.button_kinds), 강조 판정 대상 줄(rule_engine._important_groups), 강조가 허용되는 목적 칸
    (rule_engine.purpose_may_be_emphasized, 2026-12-21), 컨트롤과 같은 줄(컨트롤 라벨·링크),
    한글 4자 미만 행(아이콘·기호·OCR 조각), 내용 범위 밖의 행(푸터·상태바 — 문구가 아니라 위치로 판별).
    내용 범위 = 슬롯 영역과 컨트롤의 첫 줄부터 마지막 줄까지, 그리고 마지막 줄에 줄 간격(행 높이 이하)으로 이어지는 문단 줄."""
    excluded = {view.header["id"]} if view.header is not None else set()
    excluded |= {region["id"] for region, _ in rule_engine.button_kinds(view)}
    excluded |= {region["id"] for _, _, members in rule_engine._important_groups(view) for region in members}
    if rule_engine.purpose_may_be_emphasized(view):   # 강조가 허용되는 목적 칸(홍보·판매 권유 목적)은 보통 글씨 표본이 아니다(BASELINE-MARKETING-PURPOSE)
        excluded |= {region["id"] for region in rule_engine._slot_regions(view, "purpose")}
    controls = [control for control in view.controls if control.get("kind") == "control"]
    by_id = {region["id"]: region for region in view.texts}
    content = [by_id[region_id] for slot in view.slots.values() for region_id in slot.get("region_ids", []) if region_id in by_id] + controls
    texts = sorted(view.texts, key=_order)
    if content:
        start, end = min(region["vy1"] for region in content), max(region["vy2"] for region in content)
        for region in texts:
            if region["vy2"] <= end:
                continue  # 이미 범위 안(또는 위)
            if region["vy1"] - end > region["vy2"] - region["vy1"]:
                break  # 행 높이보다 멀리 떨어진 줄부터는 다른 덩어리(푸터 등)
            end = region["vy2"]  # 맞닿거나 겹치거나 줄 간격으로 이어진 문단 줄
    else:
        start, end = float("-inf"), float("inf")

    def on_control_line(region: dict[str, Any]) -> bool:
        center = (region["vy1"] + region["vy2"]) / 2
        return any(control["vy1"] - 2 <= center <= control["vy2"] + 2 for control in controls)

    return [region for region in texts if region["id"] not in excluded and not on_control_line(region)
            and len(re.findall(r"[가-힣]", region["text"])) >= 4 and start - 1 <= (region["vy1"] + region["vy2"]) / 2 <= end + 1]


def refine_emphasis(regions: Sequence[dict[str, Any]], block_defs: Sequence[dict[str, Any]], project: dict[str, Any], total_height: float, joins: dict[int, str] | None = None) -> None:
    """판정 단위(병합 뒤 블록)의 본문 문장 행 기준선으로 강조 속성을 다시 채운다(구조 개선 5단계 A+B). regions 는 계측값(_metrics)·id·
    consent_block_id 가 붙은 원본이고 제자리에서 바뀐다. 판정 단위는 assess 와 같은 build_views 로 정한다(복사본에서 계산).
    본문 문장 행이 emphasis.baseline_prose_min_rows 미만인 단위는 apply_emphasis 기준선에서 색만 바꾼다(B, BASELINE-CANDIDATE-COLOUR)."""
    copies = []
    for region in regions:
        copy = {key: value for key, value in region.items() if not key.startswith("_")}
        copy["visual_features"] = dict(region["visual_features"])
        copy.setdefault("consent_block_id", None)
        copy.setdefault("corrected", False)
        copies.append(copy)
    views, _ = build_views(copies, block_defs, [], project, total_height, joins)
    units = [([region["id"] for region in view.texts], [region["id"] for region in baseline_prose(view)], [region["id"] for region in rule_engine.general_items(view)])
             for view in views if not view.merged_into]
    layout.apply_unit_emphasis(regions, units)


def _order(region: dict[str, Any]) -> tuple:
    return (region["vy1"], region["bbox"][0], region["kind"])


def _split_controls(view: BlockView) -> bool:
    """라벨(같은 행의 가까운 텍스트)이 없는 픽셀 컨트롤을 view.controls 에서 unlabeled_controls 로 옮긴다(구조 개선 2단계).

    라벨은 같은 블록의 텍스트에서 찾는다(레이아웃은 라벨 줄의 행으로 컨트롤을 블록에 넣는다). 옮긴 것이 있으면 True.
    라벨 없는 컨트롤(스크롤바 화살표·닫기·맨 위로 버튼 등)은 동의 수단·유형 판정·체크 상태 점검에 쓰지 않고 블록 영역 목록에만 남긴다.
    """
    labelled = layout.labelled_control_ids([*view.texts, *(control for control in view.controls if control["kind"] == "control")])
    moved = [control for control in view.controls if control["kind"] == "control" and control["id"] not in labelled]
    if not moved:
        return False
    view.controls = [control for control in view.controls if not any(control is item for item in moved)]
    view.unlabeled_controls = sorted([*view.unlabeled_controls, *moved], key=_order)
    return True


def _analyse(view: BlockView, manual_slots: Sequence[dict[str, Any]], project: dict[str, Any] | None, total_height: float | None) -> None:
    """블록의 슬롯 탐지·라우팅·검수자 Case 지정을 (다시) 한다. 합친 조각 블록의 수동 슬롯도 이 블록의 슬롯으로 본다."""
    case_types = {case["case_id"]: case["type"] for case in config.catalog()["cases"]}
    height = total_height if total_height else max((region["vy2"] for region in view.texts), default=0.0)
    ids = {view.id, *view.merged_ids}
    detected = [] if view.is_master else slot_detector.detect_slots(view.texts, height)
    for slot in detected:
        slot["consent_block_id"] = view.id
    keep = {"context_titles": list(view.context_titles), "shared_slots": dict(view.shared_slots), "unlabeled_controls": view.unlabeled_controls,
            "merged_ids": view.merged_ids, "merged_into": view.merged_into}
    fresh = BlockView(id=view.id, index=view.index, texts=view.texts, controls=view.controls, header=view.header, is_master=view.is_master)
    own_manual = [slot for slot in manual_slots if slot.get("consent_block_id") in ids]
    fresh.slots = slot_detector.merge_manual(detected, own_manual)
    # 블록 안 표마다의 슬롯(2차 의견 1). 검수자가 슬롯을 직접 지정한 블록은 그 지정을 따른다(표 나누기를 쓰지 않음).
    fresh.tables = [] if view.is_master or own_manual else slot_detector.table_units(view.texts)
    route(fresh, project)
    forced = next((region["visual_features"]["manual_case_id"] for region in view.texts if region["visual_features"].get("manual_case_id") in case_types), None)
    if forced:
        fresh.case_ids = [forced, *[case_id for case_id in fresh.case_ids if case_id != forced]]
        fresh.primary_case, fresh.type, fresh.type_source = forced, case_types[forced], "manual"
        fresh.routing_notes.append(f"검수자가 Case 를 {forced}(으)로 지정했습니다.")
    view.__dict__.update(fresh.__dict__)
    view.__dict__.update(keep)
    view.detected_slots = detected


def is_judgment_unit(view: BlockView) -> bool:
    """판정 단위인가(구조 개선 2단계, 2026-11-23 Q1 (a) 내용 기준). 다음 중 하나가 있으면 판정 단위다.

    - 값이 있는 고지 슬롯(fragments.substantive_slots: 목적·항목·보유기간·제공받는 자·제공 목적)
    - 동의 수단: 라벨이 붙은 컨트롤·글자 선택지·글자 체크 기호(view.controls), 동의 문장('…에 동의합니다', '…동의' 제목·소제목).
      거부권·동의 간주 문장(refusal_right.sentence, fragments.continuation)은 동의 문장이 아니다.
    - 개인정보 처리를 가리키는 유형 표지 제목('[필수] 개인정보 수집·이용', '[선택] 마케팅 정보 수신' — 상세가 다른 화면에 있는 목록 항목)
    """
    spec = config.patterns()["fragments"]
    if any(compact(view.slots.get(name, {}).get("value", "")) for name in spec["substantive_slots"]):
        return True
    if view.controls or view.is_ad_only:   # 광고 메시지는 개인정보 처리 규칙이 아니라 SPAM-OUT 으로만 본다(RULED-NOTICE-UNIT, 2026-12-23)
        return True
    refusal = re.compile(config.patterns()["slots"]["refusal_right"]["sentence"])
    continuation = re.compile(spec["continuation"])
    statement = re.compile(spec["consent_statement"])
    # 맨 아래 줄이 단어 하나짜리 동의 버튼('동의'·'동의하기')이면 위 동의의 제출 버튼이다 — 이 조각의 동의 수단으로 세지 않는다(ATTACH-REFUSAL-BUTTON, 2026-12-20)
    bottom = max(view.texts, key=lambda region: (region["vy1"], region["bbox"][0])) if len(view.texts) > 1 else None
    if bottom is not None and (not re.search(spec["agree_button"], compact(bottom["text"])) or bottom["id"] in view.table_cells
                               or any(other is not bottom and other["vy1"] < bottom["vy2"] and other["vy2"] > bottom["vy1"] for other in view.texts)):
        bottom = None   # 버튼 꼴이 아니거나 고지 표의 칸이거나 같은 줄에 다른 글자가 있음(선택지 쌍 등)
    for region, text in view.lines:
        if region is bottom or refusal.search(text) or continuation.search(text):
            continue
        if statement.search(text) or marker("agree_statement").search(text) or marker("consent_title").search(text):
            return True
    header = compact(view.header_text)
    if continuation.search(compact("".join(text for _, text in view.lines[:3]))) or refusal.search(header):
        return False  # '필수 개인정보 … 동의하신 것으로 / 간주됩니다' 처럼 표지로 시작하는 간주·거부 문단
    typed = layout._edge_marker(header, "mandatory") or layout._edge_marker(header, "optional") or bool(marker("notice_label").search(header))
    return typed and bool(view.header_text_areas)


def is_ruled_notice(view: BlockView) -> bool:
    """동의도 고지 칸도 없지만 전용 규칙이 있는 안내인가(RULED-NOTICE-UNIT, 2026-12-23 사용자 지시): 광고성 정보 수신동의 처리결과·여부 확인 안내(A-8),
    수탁자와 위탁 업무를 적은 처리위탁 공개(A-6). 앞에 판정 단위가 없을 때 앞머리 조각으로 빼지 않는 데만 쓴다(앞 단위가 있으면 지금처럼 합친다)."""
    if "A-8" in view.case_ids:
        return True
    return "A-6" in view.case_ids and all(view.find(re.compile(config.patterns()["phrases"][name])) for name in ("consignee", "consign_task"))


def resolve_units(views: Sequence[BlockView], project: dict[str, Any] | None = None, total_height: float | None = None, manual_slots: Sequence[dict[str, Any]] = (),
                  separate_pages: Sequence[int] = ()) -> None:
    """판정 단위를 정한다(mark_fragments 대체, 구조 개선 2단계 — 회의록 ④ 2번). views 를 제자리에서 바꾼다.

    판정 단위(is_judgment_unit)가 아닌 블록은 바로 앞 판정 단위에 합치고 그 단위의 슬롯 탐지·라우팅을 다시 한다. 앞 단위가 없으면(맨 앞,
    전체 동의·이용약관 바로 뒤) 규칙 평가에서 빼고, 두 줄 이하의 제목 조각이면 그 제목을 다음 판정 단위의 맥락(context_titles)으로 넘긴다.
    입력란 안내('…을 입력해 주세요')는 합치지 않고 뺀다. 합친 조각의 거부권·불이익 문구가 공통 범위('위 동의' 등)이면 앞의 모든 판정 단위에도 적용한다.
    합친 조각 블록은 views 에 남되(skip_reason·merged_into) 규칙 평가 대상이 아니다. 순서는 블록 index 순이라 결정론적이다.
    separate_pages: 별도 동의로 시작하는 장(page_index). 조각과 제목은 이 경계를 넘어 합치거나 넘기지 않는다(PAGE-JOIN).
    """
    starts = sorted(separate_pages)
    spec = config.patterns()["fragments"]
    reasons = spec["reasons"]
    prompt = re.compile(spec["input_prompt"])
    title_like = re.compile(spec["title_like"])
    shared = marker("shared_scope")
    for view in views:
        if _split_controls(view):
            _analyse(view, manual_slots, project, total_height)
    units: list[BlockView] = []
    target: BlockView | None = None  # 바로 앞 블록이 속한 판정 단위
    pending_title = ""
    part = 0
    for view in views:
        if _page_part(view, starts) != part:
            part, target, pending_title = _page_part(view, starts), None, ""
        if view.is_master or view.skip_reason:
            target = None
            continue
        if is_judgment_unit(view) or (target is None and is_ruled_notice(view)):
            if pending_title:
                view.context_titles.append(pending_title)
                pending_title = ""
            elif units and _page_part(units[-1], starts) == part and not _controls_near_header(view) and not title_like.search(compact(view.header_text)):
                view.context_titles.append(units[-1].header_text)  # 표가 행 중간에서 나뉜 이어짐: 앞 블록 제목을 맥락으로(2차)
            units.append(view)
            target = view
            continue
        if prompt.search(compact(view.header_text)):
            view.skip_reason, view.skip_code = reasons["input_prompt"], "input_prompt"
            target = None
        elif target is None:
            view.skip_reason, view.skip_code = reasons["leading"], "leading"
            if len(view.texts) <= 2:
                pending_title = view.header_text  # 제목 조각(팝업 제목 등): 다음 판정 단위의 맥락으로 넘긴다
        else:
            own = {name: view.slots[name] for name in ("refusal_right", "disadvantage") if name in view.slots}
            target.texts = sorted([*target.texts, *view.texts], key=_order)
            target.controls = sorted([*target.controls, *view.controls], key=_order)
            target.unlabeled_controls = sorted([*target.unlabeled_controls, *view.unlabeled_controls], key=_order)
            target.merged_ids.append(view.id)
            _analyse(target, manual_slots, project, total_height)
            for name, slot in own.items():
                if shared.search(compact(slot.get("value", ""))):
                    for unit in units[:-1]:
                        if name not in unit.slots and not _own_refusal(target, slot, unit, inside=False):
                            unit.shared_slots[name] = slot
            view.merged_into = target.id
            view.skip_reason, view.skip_code = reasons["merged"].format(number=target.index + 1), "merged"
            view.context_titles = [target.header_text]
        view.routing_notes.append(view.skip_reason)
    _merge_line_into_box(views, units, project, total_height, manual_slots, starts)
    _share_trailing_refusal(views, units)


def _page_part(view: BlockView, starts: Sequence[int]) -> int:
    """블록이 시작하는 장이 별도 동의로 시작하는 장(starts)들로 나눈 몇 번째 부분에 있는가."""
    return bisect_right(starts, view.texts[0]["page_index"]) if starts and view.texts else 0


def _merge_line_into_box(views: Sequence[BlockView], units: list[BlockView], project: dict[str, Any] | None, total_height: float | None,
                         manual_slots: Sequence[dict[str, Any]], starts: Sequence[int] = ()) -> None:
    """동의 줄 + 바로 아래 상세 상자를 한 판정 단위로 묶는다(2026-11-25 사용자 승인, 유형 LINE-PLUS-BOX).

    조건: 앞 단위는 동의 수단(컨트롤)만 있고 고지 슬롯이 없으며 상세 표시('>')가 없고, 바로 다음 블록인 뒤 단위는 고지 슬롯만 있고 컨트롤이 없으며,
    두 제목의 [필수]/[선택] 표시가 같다. 앞 단위(동의 줄)를 뒤 단위(상자)에 합친다 — 상자 제목이 단위 제목, 동의 줄의 체크박스가 그 단위의 동의 수단.
    """
    spec = config.patterns()["fragments"]
    reason = spec["reasons"]["merged_into_box"]

    def substantive(view: BlockView) -> bool:
        return any(compact(view.slots.get(name, {}).get("value", "")) for name in spec["substantive_slots"])

    def detail_marked(view: BlockView) -> bool:  # 목록 항목의 상세 표시('>'·'보기'·셰브런 모양) — 슬롯 없는 짧은 줄이라는 이유만으로는 목록 항목이 아니다
        return case_router.detail_marked(view)

    def mark(view: BlockView) -> str | None:
        header = compact(view.header_text)
        return "mandatory" if marks("mandatory", header) else "optional" if marks("optional", header) else None

    position = 0
    while position < len(units) - 1:
        line, box = units[position], units[position + 1]
        if (box.index == line.index + 1 and _page_part(line, starts) == _page_part(box, starts) and line.controls and not substantive(line) and not detail_marked(line) and not line.merged_ids
                and not box.controls and substantive(box) and mark(line) is not None and mark(line) == mark(box)):
            box.texts = sorted([*line.texts, *box.texts], key=_order)
            box.controls = sorted([*line.controls, *box.controls], key=_order)
            box.unlabeled_controls = sorted([*line.unlabeled_controls, *box.unlabeled_controls], key=_order)
            box.merged_ids.append(line.id)
            _analyse(box, manual_slots, project, total_height)
            line.merged_into = box.id
            line.skip_reason, line.skip_code = reason.format(number=box.index + 1), "merged"
            line.context_titles = [box.header_text]
            line.routing_notes.append(line.skip_reason)
            units.pop(position)
            continue
        position += 1


def _names_specific_area(text: str) -> bool:
    """문장이 일반 수집·이용이 아닌 특정 영역(마케팅·제3자 제공·국외 이전 등)을 가리키는가(case_router 영역 패턴, 문구 목록 아님)."""
    value = compact(text)
    for name, spec in config.patterns()["areas"].items():
        if name == "general":
            continue
        cleaned = case_router._strip_excluded(value, spec.get("exclude", []))
        if any(re.search(pattern, cleaned) for pattern in spec["patterns"]):
            return True
    return False


def _share_trailing_refusal(views: Sequence[BlockView], units: Sequence[BlockView]) -> None:
    """문서 맨 끝 공통 거부권(4(c), 2026-11-25, 유형 TRAILING-REFUSAL, CLAUDE.md "문서 하단의 공통 거부권 문구는 앞의 모든 동의 블록에 적용").

    거부권 문장이 문서의 마지막 블록(판정 단위에 합쳐진 조각)이고 특정 영역을 가리키지 않으면, 공통 범위 표지('위 동의' 등)가 없어도
    앞의 모든 판정 단위에 거부권·불이익 고지로 적용한다. 앞 단위의 유형(필수/선택)이 그 문장이 합쳐진 단위와 같을 때만(선택 동의에
    '가입 불가'가 번지면 잘못된 위반이 생긴다). 이미 자기 거부권 문구가 있는 단위는 그대로 둔다.
    """
    if len(units) < 2:
        return
    tail = next((view for view in reversed(views) if not view.is_master and (view.merged_into or any(view is unit for unit in units))), None)
    last = units[-1]
    if tail is None or tail.merged_into != last.id:
        return
    slot = tail.slots.get("refusal_right")
    if slot is None or _names_specific_area(slot.get("value", "")):
        return
    for unit in units[:-1]:
        if unit.type != last.type:
            continue
        for name in ("refusal_right", "disadvantage"):
            if name in tail.slots and name not in unit.slots and name not in unit.shared_slots:
                unit.shared_slots[name] = tail.slots[name]


mark_fragments = resolve_units  # 이전 이름(1.0.22 조각 제외). 지금은 판정 단위 병합이다.


def _controls_near_header(view: BlockView) -> list[dict[str, Any]]:
    """제목 줄과 세로로 겹치거나 바로 옆(제목 높이 1.5배 안)에 있는 컨트롤."""
    if view.header is None:
        return list(view.controls)
    top, bottom = view.header["vy1"], view.header["vy2"]
    margin = (bottom - top) * 1.5
    return [control for control in view.controls if control["vy1"] <= bottom + margin and control["vy2"] >= top - margin]


def block_payload(view: BlockView) -> dict[str, Any]:
    skipped = MERGED_TYPE if view.merged_into else "이용약관(개인정보 동의 아님)" if view.skip_code == "terms" else "규칙 평가 제외"
    return {
        "document_type": "master_toggle" if view.is_master else skipped if view.skip_reason else ASSESSED_TYPES[view.type],
        "block_type": view.type, "type_source": view.type_source, "header_text": view.header_text,
        "areas": view.areas, "case_ids": view.case_ids, "primary_case": view.primary_case, "routing_notes": view.routing_notes,
        "region_ids": [region_id for region in sorted([*view.texts, *[c for c in view.controls if c["kind"] == "control"], *view.unlabeled_controls], key=lambda region: (region["vy1"], region["bbox"][0], region["kind"]))
                       for region_id in (region["id"], *region.get("merged_region_ids", []))],
        "checkbox_region_ids": [region["id"] for region in view.controls],
        # 목록 항목(상세가 다른 화면): 양호 HTML 이 같은 판단으로 "상세 화면 캡처 필요" 안내를 낸다(의견 17)
        "list_item": bool(rule_engine.context_of(view)["list_item"]),
        "detail_screen": bool(rule_engine.context_of(view)["list_item"]) and rule_engine.on_detail_screen(view),   # 본문이 있는 짧은 안내·통지문은 빼고(DOCUMENT-ONLY)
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
    views, automatic, findings, manual = _assess_stored(session, analysis, regions, block_defs, project)

    analysis.pages = with_unassigned_lines(analysis.pages or [], regions)
    payloads = {view.id: block_payload(view) for view in views}
    block_rows = session.scalars(select(m.ConsentBlock).where(m.ConsentBlock.analysis_id == analysis.id)).all()
    for row in block_rows:
        if row.consent_control is not None and row.id in payloads:
            payloads[row.id]["consent_input"] = {"consent_control": row.consent_control, "initial_state": row.initial_state}
    for row in block_rows:
        row.data = payloads.get(row.id, {**row.data, "region_ids": [], "checkbox_region_ids": [], "case_ids": [], "areas": []})

    session.execute(delete(m.Slot).where(m.Slot.analysis_id == analysis.id, m.Slot.source == "automatic"))
    for index, slot in enumerate(automatic):
        session.add(m.Slot(id=new_id(analysis.id, "slot", index), analysis_id=analysis.id, consent_block_id=slot["consent_block_id"], slot_type=slot["slot_type"], value=slot["value"], region_ids=slot["region_ids"], source="automatic", order_index=index))
    session.execute(delete(m.Finding).where(m.Finding.analysis_id == analysis.id))
    for index, finding in enumerate(findings):
        session.add(m.Finding(id=new_id(analysis.id, "finding", index), analysis_id=analysis.id, order_index=index, rule_id=finding["rule_id"], status=finding["status"], consent_block_id=finding.get("consent_block_id"), data=finding))

    low_confidence = any(region["kind"] == "text" and region["confidence"] < config.thresholds()["ocr"]["minimum_confidence_for_auto_pattern"] and not region.get("text_corrected") for region in regions)
    # '점검 안 함'은 검수할 것이 남은 확인필요가 아니다(DOCUMENT-ONLY, 2026-12-26 사용자 지시 D)
    open_items = any(finding["status"] in ("violation", "deficient", "needs_review") and not review_scope.not_checked(finding) for finding in findings)
    # 평가한 블록이 0개면 판정이 없는 것이지 적합이 아니다(UNASSESSED-SCREEN, 2026-12-23 사용자 결정 Q4)
    assessed = any(not view.is_master and not view.skip_reason for view in views)
    garbled = any((page.get("reading") or {}).get("garbled") for page in analysis.pages)   # 글자가 많이 깨진 장(PAGE-READING)
    analysis.status = "needs_review" if open_items or low_confidence or garbled or not assessed else "completed"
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


def uploaded_bytes(asset: m.Asset) -> bytes:
    """업로드한 파일의 바이트. SHA-256 이 업로드 때 값과 다르면 읽지 않는다(ASSET-HASH, IA-45) — 바뀐 파일로 판정하고 옛 해시를 적으면 결과를 되짚을 수 없다."""
    data = (config.UPLOAD_DIR / asset.stored_name).read_bytes()
    if hashlib.sha256(data).hexdigest() != asset.sha256:
        raise ValueError("asset_hash_mismatch")
    return data


def _save_failure(session: Session, analysis_id: str, error_code: str) -> None:
    session.rollback()
    analysis = session.get(m.Analysis, analysis_id)
    if analysis is None:   # 분석 도중 지워졌다: 남길 곳이 없다(ROW-GONE, IA-10)
        logger.warning("analysis %s was deleted while running", analysis_id)
        return
    analysis.status, analysis.error_code, analysis.finished_at = "failed", error_code, m.utcnow()
    session.commit()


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
            images = [load_image(io.BytesIO(uploaded_bytes(asset))) for asset in assets]
            with ocr_lock:
                lines = [provider.recognize(image) for image in images]
            pages, separators_by_page, raw_lines = [], [], []
            for index, (asset, image, page_lines) in enumerate(zip(assets, images, lines)):
                page_raw: list = []
                regions, separators = layout.extract_page(image, page_lines, asset.id, index, page_raw)
                pages.append(regions)
                separators_by_page.append(separators)
                raw_lines.append(page_raw)
            joined = layout.join_pages(images, pages, separators_by_page, raw_lines, analysis.stitch_images)
            regions, total_height = joined.regions, joined.total_height
            blocks = layout.build_blocks(regions, joined.separators, total_height, joined.separate_starts)
            layout.apply_emphasis(regions, blocks)

            for index, region in enumerate(regions):
                region["id"] = new_id(analysis.id, "region", index)
            block_defs = []
            for block in blocks:
                block_id = new_id(analysis.id, "block", block["index"])
                for region in block["regions"]:
                    region["consent_block_id"] = block_id
                block_defs.append({"id": block_id, "index": block["index"], "header_region_id": block["header"]["id"], "is_master": block["is_master"]})
            # 강조 기준선을 판정 단위의 본문 문장 행으로 다시 잡는다(구조 개선 5단계 A+B). 판정 단위는 _store_assessment 의 assess 와 같은 높이로 정한다.
            refine_emphasis(regions, block_defs, _project_dict(project), max((region["vy2"] for region in regions), default=0.0), joined.joins)

            analysis.ocr_model_version = provider.version
            # 실제 설치 패키지 버전과 모델 파일 대조(기록만, S6-02). 재평가에서는 바꾸지 않는다(OCR·픽셀 계측 환경).
            analysis.runtime_versions = {**config.runtime_versions(), "model_files": provider.model_files_status()}
            # 캡처 상태는 분석 시작 시점의 Asset 표시를 페이지에 복사한다(끝난 분석은 자기 복사본을 쓴다, result_hash 에 포함).
            analysis.pages = [{"asset_id": asset.id, "page_index": index, "width": int(image.shape[1]), "height": int(image.shape[0]), **joined.page_info(index), "capture_state": asset.capture_state or "unknown", **given_input(asset.consent_control, asset.initial_state),
                               "reading": page_reading(lines[index])} for index, (asset, image) in enumerate(zip(assets, images))]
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
            error_code = str(exc) if isinstance(exc, ValueError) and str(exc).isidentifier() else type(exc).__name__
            logger.error("analysis %s failed", analysis_id, exc_info=exc)
            try:
                _save_failure(session, analysis_id, error_code)
            except Exception:  # noqa: BLE001 - 저장하지 못하면 '분석 중'으로 남는다. 새 세션에서 한 번 더(FAILURE-RECORD, IA-85)
                logger.warning("analysis %s: failure was not saved, trying once more", analysis_id)
                try:
                    with SessionLocal() as fresh:
                        _save_failure(fresh, analysis_id, error_code)
                except Exception:  # noqa: BLE001 - 다음에 시작할 때 중단된 분석으로 정리된다
                    logger.exception("analysis %s: failure could not be saved", analysis_id)


def _stored(session: Session, analysis: m.Analysis) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """저장된 영역(수정 반영), 블록 구성, 프로젝트."""
    rows = session.scalars(select(m.Region).where(m.Region.analysis_id == analysis.id).order_by(m.Region.order_index)).all()
    blocks = session.scalars(select(m.ConsentBlock).where(m.ConsentBlock.analysis_id == analysis.id).order_by(m.ConsentBlock.order_index)).all()
    block_defs = [{"id": block.id, "index": block.order_index, "header_region_id": block.header_region_id, "is_master": block.is_master} for block in blocks]
    corrected = _corrected_keys(session, analysis)
    regions = []
    for row in rows:
        keys = corrected.get(row.id, set())
        region = {**region_dict(row), "corrected": bool(keys & CONTENT_KEYS)}   # 예전 도구가 블록만 옮긴 줄에 남긴 표시는 따르지 않는다
        if _letters(row.kind, row.confidence, keys) in ("edited", "confirmed"):
            region["text_corrected"] = True   # 사람이 확인한 글자
        regions.append(region)
    return regions, block_defs, _project_dict(session.get(m.Project, analysis.project_id))


def _assess_stored(session: Session, analysis: m.Analysis, regions: Sequence[dict[str, Any]], block_defs: Sequence[dict[str, Any]], project: dict[str, Any]) -> tuple[list[BlockView], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """(블록, 자동 슬롯, 판정, 수동 슬롯)."""
    manual_rows = session.scalars(select(m.Slot).where(m.Slot.analysis_id == analysis.id, m.Slot.source == "manual").order_by(m.Slot.order_index)).all()
    manual = [{"slot_type": row.slot_type, "value": row.value, "region_ids": list(row.region_ids), "source": "manual", "consent_block_id": row.consent_block_id} for row in manual_rows]
    total_height = max((region["vy2"] for region in regions), default=0.0)
    pages = analysis.pages or []
    given = {row.id: given_input(row.consent_control, row.initial_state)
             for row in session.scalars(select(m.ConsentBlock).where(m.ConsentBlock.analysis_id == analysis.id, m.ConsentBlock.consent_control.is_not(None)))}
    return (*assess(regions, block_defs, manual, project, total_height, page_capture_states(pages), page_joins(pages), page_consent_inputs(pages), given), manual)


def reassess(session: Session, analysis: m.Analysis) -> tuple[list[BlockView], list[dict[str, Any]]]:
    """저장된 영역으로 (블록, 판정)을 다시 계산만 한다. 아무것도 저장하지 않는다 — 양호 HTML 이 판정마다 어느 값의 문제인지와 표의 행을 아는 데 쓴다."""
    views, _, findings, _ = _assess_stored(session, analysis, *_stored(session, analysis))
    return views, findings


def rerun_rules_only(session: Session, analysis: m.Analysis) -> None:
    """OCR·픽셀 계측을 다시 하지 않고, 저장된(수정 반영된) 영역으로 슬롯·Case·규칙만 다시 평가한다.
    버전 칸은 실제 계산에 쓴 이 서버의 버전으로 바꾼다(S6-02, 2026-12-11 사용자 결정 ④). OCR 을 다시 하지 않으므로 ocr_model_version·runtime_versions 는 그대로."""
    analysis.rule_version, analysis.pattern_version, analysis.threshold_version = config.RULE_VERSION, config.PATTERN_VERSION, config.THRESHOLD_VERSION
    analysis.mapping_version, analysis.engine_version = config.MAPPING_VERSION, config.ENGINE_VERSION
    _store_assessment(session, analysis, *_stored(session, analysis))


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
        features.pop("value_emphasized", None)  # 사람이 고친 강조 속성을 따른다(값 부분 자동 판정은 버림)
    if "checked" in patch:
        features["checked"] = patch["checked"]  # None = 판정불가로 되돌림
    if "case_id" in patch:
        features["manual_case_id"] = patch["case_id"]
    if "consent_block_id" in patch:
        region.consent_block_id = patch["consent_block_id"]
    region.visual_features = features
    region.corrected = region.corrected or any(key in CONTENT_KEYS and (value is not None or key == "checked") for key, value in patch.items())
    _keep_history(session, analysis, region_id=region.id, patch=patch, previous=previous)


def _keep_history(session: Session, analysis: m.Analysis, **values: Any) -> None:
    count = len(session.scalars(select(m.Correction.id).where(m.Correction.analysis_id == analysis.id)).all())
    session.add(m.Correction(id=new_id(analysis.id, "correction", count), analysis_id=analysis.id, **values))


def apply_consent_input(session: Session, analysis: m.Analysis, block: m.ConsentBlock, control: str | None, state: str | None) -> None:
    """동의 하나의 동의 수단 입력을 바꾸고 이력을 남긴다. control 이 None 이면 캡처 입력을 다시 따른다(CONSENT-INPUT)."""
    previous = {"consent_control": block.consent_control, "initial_state": block.initial_state}
    block.consent_control, block.initial_state = control, state if control is not None else None
    title = block.header_region_id or next(iter((block.data or {}).get("region_ids") or [""]))
    _keep_history(session, analysis, region_id=title, consent_block_id=block.id, patch={"consent_control": block.consent_control, "initial_state": block.initial_state}, previous=previous)


def takes_consent_input(session: Session, analysis: m.Analysis) -> set[str]:
    """동의 수단을 점검한 블록(CMN-05-01 의 판정이 있고 안내문 전환 대상이라 건너뛴 것이 아님). 동의 수단 입력은 이 블록에만 쓰인다."""
    rows = session.scalars(select(m.Finding).where(m.Finding.analysis_id == analysis.id, m.Finding.rule_id == "CMN-05-01", m.Finding.consent_block_id.is_not(None)))
    return {row.consent_block_id for row in rows if row.data.get("reason_codes") != ["notice_skip"]}
