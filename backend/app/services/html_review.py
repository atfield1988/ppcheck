"""양호 HTML 의 재료를 만든다: 화면에서 읽은 값, 그 값에 걸린 판정, 표의 목적별 행(묶음 4, 2026-12-24 사용자 지시). 판정을 바꾸지 않는다.

- 위반·미흡인 판정에 쓰인 값은 문서에 그대로 채우지 않고, 확인필요인 값과 OCR 신뢰도가 낮은 값은 채우되 사유를 보인다(html_remediator 가 그린다).
- 저장된 판정(finding)이 기준이다. 판정 하나에 사유가 여럿이면 다시 계산한 점검 결과(BlockView.issues)로 사유마다 어느 칸의 문제인지 나눈다. 다시 계산한 결과가
  저장된 판정과 다르면(다른 버전으로 분석한 것) 저장된 사유와 근거 영역을 그대로 쓴다."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Hashable, Iterable, Mapping, Sequence

from app import config
from app.services import html_remediator, review_scope, rule_engine, slot_detector
from app.services.case_router import BlockView
from app.services.html_remediator import FLAGGED, Reason, Review, Source
from app.services.layout_cluster import cluster_rows
from app.services.slot_detector import _center_x, _center_y, _height, _paired_rows, _row_tops, _spaced_cells, _strip_mark, _table_cells
from app.services.textnorm import compact, normalize, phrase

# 값의 문제가 아니라 양식이 정하는 것의 지적이라 값을 비우거나 표시하지 않는다: 강조·글자 크기·체크박스·라벨·매체별 선택은 양식이 그리고, 이용약관과의 묶음은 문서를 나누면 없어진다.
SOLVED = frozenset({"emphasis", "over_emphasis", "small_text", "checkbox", "no_control", "input_absent", "input_mismatch", "input_on", "agree_button_shared", "recipient_retention_label", "terms_bundle", "multi_media", "media_none", "media_separate"})
# 컨트롤을 마케팅 활용과 광고 수신으로 나누고 전송 매체·수신거부 방법 행을 두는 양식(html_remediator.SPLIT_CONTROLS)이 해결하는 지적
SOLVED_BY_SPLIT = frozenset({"bundled_marketing", "bundled_marketing_purpose", "bundled_marketing_items_reception", "ad_display", "ad_display_purpose", "media_missing", "unsubscribe_missing"})
# 값의 문제가 아닌 기본 확인필요(판정표에서도 뺀다)
DEFAULT_CODES = frozenset({"pass_default", "pass_reason", "pass", "manual", "not_selected", "list_item_unseen", "slots_unseen", "notice_skip"})
PURPOSES = ("purpose", "provision_purpose")
REFUSALS = ("refusal_right", "disadvantage")
# 한 줄에 여러 칸이 함께 있어도(문장형 고지) 어느 칸의 문제인지 정해진 사유. 그 밖의 사유는 근거 영역이 놓인 칸을 쓴다
CODE_SLOTS: dict[str, tuple[str, ...]] = {
    **dict.fromkeys(("law_retention", "document_reference", "abstract_period", "open_ended", "no_sign", "unruled_rows"), ("retention_period",)),
    **dict.fromkeys(("recipient_specificity", "recipient_absent", "foreign_recipient", "overseas_recipient_link", "overseas_recipient_vague", "overseas_contact_corp_unknown"), ("recipient",)),
    **dict.fromkeys(("overseas_country_unnamed", "overseas_country_vague"), ("overseas_country",)),
    **dict.fromkeys(("item_choice", "items_reference", "masked_rrn_document", "multi_area"), ("items",)),
    **dict.fromkeys(("nonconsent_basis", "notice_conversion", "promotion_use", "mandatory_marketing", "optional_marketing", "provision_unclear", "mandatory_type"), PURPOSES),
    "specific_law": ("legal_basis",),
    **dict.fromkeys(("both", "refusal_disadvantage", "refusal_right_missing", "refusal_vague", "refusal_other_category", "refusal_limited", "refusal_concrete", "refusal_no_disadvantage", "refusal_unrestricted", "refusal_own_purpose",
                     "refusal_core_guaranteed", "core_guaranteed", "own_purpose_limited"), REFUSALS),
}
# 근거 영역이 놓인 칸으로 정하는 점검 종류(값이 아닌 곳의 지적은 어느 칸에도 걸리지 않는다). 새 점검을 만들면 위 목록이나 여기에 넣는다(tests/test_html_flagged_values.py)
BY_PLACE = frozenset({"page_join", "forbid", "require", "require_slots", "blank_cells", "blank_cell", "consent_control", "transfer_notice", "if_present", "transaction_notice", "night_ad", "overseas_notice",
                      "consignment_disclosure", "ad_message_labels", "unsubscribe_ease", "unsubscribe_cost", "coupon_notice", "emphasis_dup_note", "multi_area_dup_note", "refusal_dup_note"})
# 표의 한 행에 함께 적히는 고지 칸
ROW_SLOTS = ("recipient", "purpose", "provision_purpose", "items", "overseas_country", "overseas_method", "retention_period", "legal_basis")
MANDATORY_PURPOSE = "홍보·판매 권유 목적은 필수 동의 문서에 넣을 수 없습니다. 선택 동의로 분리해 받아야 합니다(법 제22조제5항)."
MIXED_PURPOSE = "홍보·판매 권유 목적은 다른 목적과 한 동의에 함께 넣을 수 없습니다. 목적마다 구분해 따로 받아야 합니다(법 제22조제1항제7호)."
UNSURE_ROWS = "표에서 어느 값이 어느 목적의 행인지 확정하지 못했습니다. 목적마다 나누어 적으세요."


@dataclass
class Span:
    """화면에서 읽은 값 하나와 그 글자 영역. region_ids 에는 라벨 칸이 들어 있지 않다."""
    name: str
    value: str
    region_ids: list[str] = field(default_factory=list)
    label_ids: list[str] = field(default_factory=list)
    unsure: bool = False   # 행 경계를 몰라 값을 나누지 못했다


@dataclass
class Table:
    """고지 표 하나. rows: 목적별 행(둘 이상일 때만). unsure: 보유기간이 여러 값인데 행으로 나눌 수 없다."""
    slots: dict[str, dict[str, Any]]
    rows: list[dict[str, Span]] = field(default_factory=list)
    unsure: bool = False


# ----- 표의 행 --------------------------------------------------------------------------------------

def tables_of(texts: Sequence[dict[str, Any]]) -> list[Table]:
    """블록의 고지 표들. 목적·항목·보유기간 값이 하나도 없는 조각(거부권 문장 등)은 뺀다."""
    found: list[list[tuple[list[dict[str, Any]], list[list[dict[str, Any]]]]]] = []
    out = []
    for slots, tables in zip(slot_detector.table_group_slots(texts, found), found):
        named = {slot["slot_type"]: slot for slot in slots if slot.get("value") or slot.get("blank")}
        if any((named.get(name) or {}).get("value") for name in ("purpose", "items", "retention_period")):
            out.append(_split_rows(named, tables, texts))
    return out


def _split_rows(slots: dict[str, dict[str, Any]], tables: Sequence[tuple[list[dict[str, Any]], list[list[dict[str, Any]]]]], texts: Sequence[dict[str, Any]]) -> Table:
    """머리글 행 표의 보유기간이 여러 행이면 모든 열을 같은 행으로 나눈다. 행은 판정과 같은 기준으로 안다(slot_detector._value_rows)."""
    retention = slots.get("retention_period") or {}
    table = next(((headers, columns, index) for headers, columns in tables for index, header in enumerate(headers) if header["id"] == (retention.get("region_ids") or [None])[0]), None)
    if table is None:
        return Table(slots)
    headers, columns, index = table
    inside = {region["id"] for region in [*headers, *(region for column in columns for region in column)]}
    last = max((region["vy2"] for column in columns for region in column), default=0.0)
    bottom = min((region["vy1"] for region in texts if region["id"] not in inside and _center_y(region) > last), default=math.inf)
    cells = [_table_cells(header, bottom) for header in headers]
    if not (retention.get("rows") or retention.get("blank_rows")):
        lines = retention.get("loose") or [{"value": normalize(region["text"]), "region_ids": [region["id"]]} for region in sorted(columns[index], key=lambda region: (_center_y(region), region["bbox"][0]))]
        one_cell = any(all(cell[1] <= _center_y(region) <= cell[3] for region in columns[index]) for cell in cells[index])
        return Table(slots, unsure=not one_cell and len(rule_engine._loose_values(lines)) >= 2)
    footnotes, marks = slot_detector._footnotes(cluster_rows(texts))
    referenced = {mark for mark in marks if any(normalize(region["text"]).lstrip("-·• ").startswith(mark) for region in texts if region["id"] in footnotes)}

    def span(name: str, header: dict[str, Any], members: Sequence[dict[str, Any]], unsure: bool = False) -> Span:
        ordered = sorted(members, key=lambda region: (_center_y(region), region["bbox"][0]))
        return Span(name, normalize(" ".join(_strip_mark(region["text"], referenced) for region in ordered)), [region["id"] for region in ordered], [header["id"]], unsure)

    placed = _ruled(headers, columns, cells, index) if any(cells) else _unruled(columns)
    rows: dict[int, dict[str, Span]] = {}
    for column, header in enumerate(headers):
        for name in (name for name in ROW_SLOTS if (slots.get(name) or {}).get("region_ids", [None])[:1] == [header["id"]]):
            by_row = placed[column]
            for row in sorted({row for one in placed for row in (one or {})}):
                rows.setdefault(row, {})[name] = span(name, header, columns[column], unsure=True) if by_row is None else span(name, header, by_row.get(row, []))
    filled = [rows[row] for row in sorted(rows) if any(item.value and not item.unsure for item in rows[row].values())]
    return Table(slots, rows=filled) if len(filled) >= 2 else Table(slots)


def _ruled(headers: Sequence[dict[str, Any]], columns: Sequence[list[dict[str, Any]]], cells: Sequence[list[tuple[float, float, float, float]]], index: int) -> list[dict[int, list[dict[str, Any]]] | None]:
    """표 선으로 나뉜 표: 열마다 {행 번호: 글자}. 위아래로 합쳐진 칸의 글자는 걸친 행마다 넣는다. 글자가 칸에 맞지 않는 열은 None."""
    tolerance = _height(headers[index]) / 2
    tops = _row_tops(cells, tolerance)
    centers = [_center_x(header) for header in headers]
    out: list[dict[int, list[dict[str, Any]]] | None] = []
    for column, own in enumerate(columns):
        by_row: dict[int, list[dict[str, Any]]] = {}
        placed = 0
        for cell in cells[column]:
            members = [region for region in own if cell[1] <= _center_y(region) <= cell[3]]
            if members and cell[0] > -math.inf and cell[2] < math.inf and sum(cell[0] <= center <= cell[2] for center in centers) >= 2:
                placed = -1   # 옆 칸과 합쳐진 칸의 글자가 섞여 있다
                break
            placed += len(members)
            for row, top in enumerate(tops, start=1):
                if members and cell[1] - tolerance <= top < cell[3] - tolerance:
                    by_row[row] = members
        if not cells[column]:
            for region in own:
                row = max((row for row, top in enumerate(tops, start=1) if top <= _center_y(region)), default=1)
                by_row.setdefault(row, []).append(region)
            placed = len(own)
        out.append(by_row if placed == len(own) else None)
    return out


def _unruled(columns: Sequence[list[dict[str, Any]]]) -> list[dict[int, list[dict[str, Any]]] | None]:
    """표 선이 없는 표: 첫 열의 칸과 하나씩 짝을 이루거나 한 행의 높이에만 걸치는 칸을 그 행에 넣는다. 짝을 알 수 없는 열은 None."""
    first = _spaced_cells(columns[0])
    spans = [(min(region["vy1"] for region in cell), max(region["vy2"] for region in cell)) for cell in first]
    out: list[dict[int, list[dict[str, Any]]] | None] = [dict(enumerate(first, start=1))]
    for own in columns[1:]:
        paired = _paired_rows(columns[0], own)
        if paired:
            out.append(dict(paired))
            continue
        by_row: dict[int, list[dict[str, Any]]] | None = {}
        for cell in _spaced_cells(own) if own else []:
            top, bottom = min(region["vy1"] for region in cell), max(region["vy2"] for region in cell)
            hit = [row for row, (start, end) in enumerate(spans, start=1) if top < end and start < bottom]
            if len(hit) != 1 or hit[0] in by_row:
                by_row = None
                break
            by_row[hit[0]] = cell
        out.append(by_row if by_row or not own else None)
    return out


# ----- 판정과 값 ------------------------------------------------------------------------------------

def block_issues(view: BlockView, saved: Iterable[Mapping[str, Any]], fresh: Iterable[Mapping[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
    """이 블록의 위반·미흡·확인필요 사유 [(규칙, 사유)]. 저장된 판정에 있는 것만 낸다. '점검 안 함'은 확인필요로 적지 않는다(보고서·화면과 같은 기준)."""
    again = {finding["rule_id"]: finding for finding in fresh if finding.get("consent_block_id") == view.id}
    out: list[tuple[str, dict[str, Any]]] = []
    for finding in saved:
        codes = set(finding.get("reason_codes") or [])
        if finding.get("consent_block_id") != view.id or finding["status"] not in (*FLAGGED, "needs_review") or (codes and codes <= DEFAULT_CODES) or review_scope.not_checked(finding):
            continue
        other = again.get(finding["rule_id"])
        if other is not None and (other["status"], other["reason"]) == (finding["status"], finding["reason"]) and view.issues.get(finding["rule_id"]):
            out += [(finding["rule_id"], issue) for issue in view.issues[finding["rule_id"]] if issue["status"] in (*FLAGGED, "needs_review")]
            continue
        regions = [{"id": item["region_id"]} for item in finding.get("evidence", []) if item.get("region_id")]
        for code in sorted(codes - DEFAULT_CODES) or [""]:
            out.append((finding["rule_id"], {"status": finding["status"], "reason": finding["reason"], "code": code, "regions": regions, "in_slots": [], "missing": False}))
    return out


def _places(issue: Mapping[str, Any], spans: Mapping[Hashable, Span], case_id: str) -> list[Hashable]:
    """이 사유가 가리키는 값들. 양식이 해결하는 사유와 값이 없다는 사유는 []."""
    code = issue.get("code") or ""
    if issue.get("missing") or code in SOLVED or (code in SOLVED_BY_SPLIT and case_id in html_remediator.SPLIT_CONTROLS):
        return []
    names = tuple(issue.get("in_slots") or ()) or CODE_SLOTS.get(code)
    if code == "notice_conversion" and html_remediator.case_profile(case_id)["type"] == "A":
        # 안내문으로 만들면 해결된다. 회사가 주도하는 처리(만족도 조사 등)가 섞인 목적은 그 부분에 동의가 필요하므로 안내문으로도 해결되지 않는다
        return [key for key, span in spans.items() if span.name in PURPOSES and phrase("company_driven_purpose").search(compact(span.value))]
    if code in ("mandatory_type", "mandatory_marketing") and html_remediator.case_profile(case_id)["type"] == "C":
        # 선택 동의로 만들면 해결된다. 홍보와 다른 목적이 한 목적 칸에 섞였으면 선택 동의로도 해결되지 않는다(CMN-05-03)
        return [key for key, span in spans.items() if span.name in PURPOSES and _mixed_marketing(span.value)]
    ids = {region["id"] for region in issue.get("regions", [])}
    hit = [key for key, span in spans.items() if (names is None or span.name in names) and ids & {*span.region_ids, *(span.label_ids if code == "blank_cell" else ())}]
    if code == "blank_cell":
        return [key for key in hit if not spans[key].value] or hit
    if code == "multi_area" and not hit:
        # 제목에서 묶은 것(근거가 제목뿐): 항목 칸에 민감·고유식별정보가 있으면 문서를 바꿔도 묶음이 남는다
        types = config.patterns()["areas"]["sensitive"]["info_types"].values()
        return [key for key, span in spans.items() if span.name == "items" and any(slot_detector.rx(pattern).search(compact(span.value)) for pattern in types)]
    if code == "mandatory_type" and not hit:
        return [key for key, span in spans.items() if span.name in PURPOSES]   # 근거가 제목뿐이어도 물어보는 것은 목적의 처리 근거다
    refusal = [key for key in hit if spans[key].name in REFUSALS]
    if len(refusal) > 1 and not _same_sentence([spans[key].value for key in refusal]):
        return [key for key in hit if spans[key].name != "refusal_right"]   # 제한을 알리는 문장은 불이익이다. 같은 줄의 거부권 문장은 문제가 아니다
    return hit


def _marketing(purpose: str) -> tuple[str | None, list[str]]:
    check = next(check for check in config.patterns()["rule_checks"]["CMN-05-03"]["checks"] if check["type"] == "optional_marketing")
    return rule_engine.marketing_and_others(purpose, check)


def _mixed_marketing(purpose: str) -> bool:
    return all(_marketing(purpose))


def _unfit_purpose(purpose: str, case_id: str) -> str | None:
    """이 양식에 그대로 적으면 문서가 위반·미흡이 되는 목적의 사유(HTML-FORM-PURPOSE). 화면에는 필수·선택 표시가 없어 지적되지 않았어도 문서는 표시를 단다."""
    kind = html_remediator.case_profile(case_id)["type"]
    if kind == "C" and _mixed_marketing(purpose):
        return MIXED_PURPOSE
    return MANDATORY_PURPOSE if kind == "B" and (rule_engine.names_marketing(purpose) or _marketing(purpose)[0]) else None


def _unslotted_restriction(view: BlockView, spans: Mapping[Hashable, Span], issues: Sequence[tuple[str, Mapping[str, Any]]]) -> list[dict[str, Any]]:
    """거부하면 서비스를 제한한다고 지적된 줄 중 어느 칸의 값으로도 읽히지 않은 줄('미동의 시 …되지 않습니다'). 제목은 문서로 옮기는 값이 아니라 뺀다."""
    known = {region_id for span in spans.values() for region_id in (*span.region_ids, *span.label_ids)} | ({view.header["id"]} if view.header else set())
    found = {region["id"] for _, issue in issues if any(name.startswith("coercion_") for name in issue.get("patterns") or ()) for region in issue.get("regions", [])}
    return [region for region in view.texts if region["id"] in found - known]


def _same_sentence(values: Sequence[str]) -> bool:
    packed = [compact(value) for value in values]
    return any(one in other for index, one in enumerate(packed) for position, other in enumerate(packed) if index != position)


def reviews_of(spans: Mapping[Hashable, Span], issues: Sequence[tuple[str, Mapping[str, Any]]], case_id: str, confidence: Mapping[str, float]) -> dict[Hashable, Review]:
    """값마다 걸린 사유. confidence: 신뢰도를 볼 글자 영역(자동으로 읽고 사람이 고치지 않은 것) → 신뢰도."""
    out: dict[Hashable, Review] = {}

    def add(key: Hashable, reason: Reason) -> None:
        review = out.setdefault(key, Review(spans[key].value))
        if reason not in review.reasons:
            review.reasons.append(reason)

    for key, span in spans.items():
        if span.unsure:
            add(key, Reason(None, "needs_review", UNSURE_ROWS, "unsure_rows"))
    for rule_id, issue in issues:
        for key in _places(issue, spans, case_id):
            add(key, Reason(rule_id, issue["status"], issue["reason"], issue.get("code") or ""))
    for key, span in spans.items():
        reason = _unfit_purpose(span.value, case_id) if span.name in PURPOSES and not (key in out and out[key].flagged) else None
        if reason:
            add(key, Reason(None, "needs_review", reason, "form_purpose"))
    limit = config.thresholds()["ocr"]["minimum_confidence_for_auto_pattern"]
    for key, span in spans.items():
        low = [confidence[region_id] for region_id in span.region_ids if confidence.get(region_id, 1.0) < limit]
        if low and span.value:
            add(key, Reason(None, "needs_review", f"OCR 신뢰도 {min(low):.2f} — 원문과 대조", "low_confidence"))
    return out


# ----- 재료 ----------------------------------------------------------------------------------------

def source_of(view: BlockView, slots: Sequence[Mapping[str, Any]], saved: Sequence[Mapping[str, Any]], fresh: Sequence[Mapping[str, Any]], case_id: str) -> Source:
    """블록 하나의 재료. slots: 저장된 슬롯(자동·수동). saved·fresh: 저장된 판정과 다시 계산한 판정."""
    by_id = {region["id"]: region for region in view.texts}
    chosen: dict[str, Mapping[str, Any]] = {}
    for slot in sorted((slot for slot in slots if slot["value"]), key=lambda slot: slot["source"] == "manual"):   # 수동이 자동을 덮어쓴다
        chosen[slot["slot_type"]] = slot
    manual = {name for name, slot in chosen.items() if slot["source"] == "manual"}

    def whole(name: str, slot: Mapping[str, Any], unsure: bool = False) -> Span:
        ids = list(slot.get("region_ids") or [])
        labels = [region_id for region_id in ids if region_id in by_id and slot_detector.label_of(by_id[region_id]["text"])]
        return Span(name, slot.get("value") or "", [region_id for region_id in ids if region_id not in labels], labels, unsure)

    tables = [] if "retention_period" in manual else tables_of(view.texts)   # 사람이 보유기간을 정했으면 표의 행으로 바꾸지 않는다
    rows: list[dict[str, Span]] = []
    for table in tables:
        rows += table.rows or [{name: whole(name, table.slots[name], unsure=table.unsure and name == "retention_period") for name in ROW_SLOTS if name in table.slots}]
    columns = [name for name in ROW_SLOTS if any(name in row for row in rows)] if len(rows) >= 2 else []
    spans: dict[Hashable, Span] = {name: whole(name, slot, unsure=bool(tables) and tables[0].unsure and name == "retention_period") for name, slot in chosen.items() if name not in columns}
    for number, row in enumerate(rows if columns else [], start=1):
        for name in columns:
            # 사람이 정한 값은 행마다 그대로, 그 표에 없는 칸은 블록의 값(판정과 같은 처리, rule_engine._table_issues)
            spans[(number, name)] = whole(name, chosen[name]) if name in chosen and (name in manual or name not in row) else row.get(name) or Span(name, "")
    trusted = {region_id for name in manual for region_id in chosen[name].get("region_ids") or []}
    confidence = {region["id"]: region["confidence"] for region in view.texts if not region.get("text_corrected") and region["id"] not in trusted}
    issues = block_issues(view, saved, fresh)
    lines = _unslotted_restriction(view, spans, issues)
    if lines:
        found = spans.get("disadvantage") or Span("disadvantage", "")
        spans["disadvantage"] = Span("disadvantage", normalize(" ".join([found.value, *(region["text"] for region in lines)])), [*found.region_ids, *(region["id"] for region in lines)], found.label_ids)
    reviews = reviews_of(spans, issues, case_id, confidence)
    joins = html_remediator.line_join_checks

    def material(keys: Mapping[str, Hashable]) -> Source:
        found = {name: spans[key] for name, key in keys.items()}
        marks = joins({name: [by_id[region_id] for region_id in span.region_ids if region_id in by_id] for name, span in found.items() if name not in manual}, list(view.texts))
        return html_remediator.aliased(case_id, Source({name: span.value for name, span in found.items()}, marks, {name: reviews[key] for name, key in keys.items() if key in reviews}))

    out = material({key: key for key in spans if isinstance(key, str)})
    out.rows = [material({name: (number, name) for name in columns}) for number in range(1, len(rows) + 1)] if columns else []
    out.provides = rule_engine.provides_out_of_purpose(view)
    return out


def as_rows(source: Source) -> list[Source]:
    """합친 안내문의 행들. 표의 열이 아닌 값은 행마다 같은 값을 쓴다."""
    return [Source({**source.detected, **row.detected}, {**source.checks, **row.checks}, {**source.reviews, **row.reviews}) for row in source.rows] or [source]
