"""표준 양호 HTML 생성기. Jinja2(autoescape) 템플릿만 사용하며 같은 입력이면 같은 바이트를 낸다."""
from __future__ import annotations

from typing import Any, Callable

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from app import config

TEMPLATES = {"A": "type_a_notice.html", "B": "type_b_mandatory.html", "C": "type_c_optional.html"}
NOTICE_FIELDS = ["items", "purpose", "retention_period", "legal_basis"]
AREA_FIELDS = {
    "general": ["purpose", "items", "retention_period"],
    "sensitive": ["purpose", "items", "retention_period"],
    # 제공받는 자의 연락처(결정 6, 표준지침 제7조제3항 — 실사용 점검 의견 14). 정보주체가 고르는 수령자는 render 가 뺀다.
    "third_party": ["recipient", "recipient_contact", "provision_purpose", "items", "retention_period"],
    "out_of_purpose": ["purpose", "items", "retention_period"],
    # 법 제28조의8제2항 각 호(5개 호): 제3호 법인 수령자의 연락처, 제5호 이전을 거부하는 방법·절차·효과(2026-11-20 사용자 결정 배치 3 Q2)
    "overseas": ["items", "overseas_country", "overseas_method", "recipient", "overseas_contact", "provision_purpose", "retention_period", "overseas_refusal"],
    # 광고성 정보 수신 동의: 전송 매체와 수신거부·동의 철회 방법(정보통신망법 제50조제4항제2호, R2-c 기준 2 — 실사용 점검 의견 12)
    "marketing": ["purpose", "items", "retention_period", "ad_media", "ad_unsubscribe"],
    "child": ["purpose", "items", "retention_period"],
    "special_media": ["purpose", "items", "retention_period"],
}
# 슬롯이 아닌 보완 필드의 라벨(화면에서 탐지하지 않으므로 값이 없으면 [입력 필요] 로 남는다).
EXTRA_LABELS = {"overseas_contact": "이전받는 자의 연락처(법인인 경우)", "overseas_refusal": "이전을 거부하는 방법, 절차 및 거부의 효과",
                "ad_media": "전송 매체", "ad_unsubscribe": "수신거부·동의 철회 방법", "recipient_contact": "제공받는 자의 연락처"}
# 근거 법률이 다른 동의는 컨트롤을 나눈다(C5-01: 마케팅 활용 동의와 광고성 정보 수신 동의를 하나로 묶으면 미흡 — 실사용 점검 의견 11, 2026-11-27).
SPLIT_CONTROLS = {
    "C-5": [
        ("marketing_use", "[선택] 개인정보 마케팅 활용 동의(홍보·판매 권유 목적의 개인정보 이용, 「개인정보 보호법」 제22조제1항제7호)"),
        ("ad_receive", "[선택] 광고성 정보 수신 동의(「정보통신망 이용촉진 및 정보보호 등에 관한 법률」 제50조제1항)"),
    ],
}
# 야간 광고 전송 동의: 제목이 야간 전용 동의(규칙 C5-04 dedicated_header 와 같은 패턴)인 블록은 시간대와 근거를 밝힌 별도 양식으로 만든다
# (정보통신망법 제50조제3항 '별도의 사전 동의', 현행·2027-04-01 시행예정본 문언 같음 — 실사용 점검 의견 13, 2026-11-27).
NIGHT_HOURS = "오후 9시부터 다음 날 오전 8시까지"
NIGHT_PATTERN = "night"
NIGHT_TITLE = f"야간({NIGHT_HOURS}) 광고성 정보 수신 동의"
NIGHT_CONTROL = ("ad_night", f"[선택] {NIGHT_HOURS} 광고성 정보를 수신하는 것에 별도로 동의합니다(「정보통신망 이용촉진 및 정보보호 등에 관한 법률」 제50조제3항).")
# 야간 수신 동의 양식 단순화(2차 의견 15): 야간 동의는 광고성 정보 수신 동의를 전제로 한 전송 시간대 추가 동의라 목적·항목·보유기간 표를 다시 두지 않는다.
NIGHT_FIELDS = ["ad_media", "ad_unsubscribe"]
NIGHT_REFUSAL = "귀하는 야간 광고성 정보 수신 동의를 거부할 권리가 있으며, 동의하지 않으시면 이 시간대에는 광고성 정보를 보내지 않습니다."
NIGHT_ATTACHED_NOTE = f"위 광고성 정보 수신에 동의한 경우, {NIGHT_HOURS} 광고성 정보를 보내려면 별도의 동의를 받습니다(「정보통신망 이용촉진 및 정보보호 등에 관한 법률」 제50조제3항)."
ALWAYS_EMPHASIZED = {"retention_period", "recipient", "provision_purpose"}
EMPHASIZED_BY_AREA = {"sensitive": {"items"}, "marketing": {"purpose"}}

_env = Environment(loader=FileSystemLoader(str(config.TEMPLATE_DIR), encoding="utf-8"), autoescape=select_autoescape(["html", "xml"]), undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)


class UnknownCaseError(ValueError):
    pass


def case_profile(case_id: str) -> dict[str, Any]:
    """Case -> 템플릿 유형·영역·필드 목록. 주민등록번호는 동의문을 만들지 않고, 마케팅은 필수 동의로 만들지 않는다."""
    case = next((item for item in config.catalog()["cases"] if item["case_id"] == case_id), None)
    if case is None:
        raise UnknownCaseError(case_id)
    matrix = config.patterns()["case_matrix"]
    area = next((name for name, row in matrix.items() if any(case_id in row.get(kind, []) for kind in "ABC")), "general")
    kind = case["type"]
    fields = NOTICE_FIELDS if kind == "A" else AREA_FIELDS.get(area, AREA_FIELDS["general"])
    if kind == "A" and area in ("third_party", "consignment"):
        fields = ["recipient", "provision_purpose", "items", "retention_period", "legal_basis"]
    emphasized = set() if kind == "A" else ALWAYS_EMPHASIZED | EMPHASIZED_BY_AREA.get(area, set())
    return {"case_id": case_id, "type": kind, "area": area, "title": case["expected_exposure"].split("/")[0].strip(), "fields": list(fields), "emphasized": emphasized}


def field_label(profile: dict[str, Any], key: str) -> str:
    """제3자 제공·국외 이전 문서의 보유기간은 '제공받는(이전받는) 자의' 기간으로 표시한다(법 제17조제2항제4호)."""
    if key == "retention_period" and profile["area"] == "third_party":
        return "제공받는 자의 보유 및 이용 기간"
    if key == "retention_period" and profile["area"] == "overseas":
        return "이전받는 자의 보유 및 이용 기간"
    if key == "legal_basis":
        return "처리의 법적 근거(조항·구체적 법률명)"
    if key in EXTRA_LABELS:
        return EXTRA_LABELS[key]
    return config.patterns()["slot_labels"][key]


NOTICE_CASE_BY_AREA = {"rrn": "A-3", "sensitive": "A-2", "third_party": "A-4", "consignment": "A-6"}
LAW = "「개인정보 보호법」"
NEED_LAW = "[입력 필요: 구체적인 법률명·조항]"


def notice_case_for(areas: list[str]) -> str:
    """동의문을 안내문으로 바꿀 때 쓸 A형 Case."""
    return next((NOTICE_CASE_BY_AREA[name] for name in areas if name in NOTICE_CASE_BY_AREA), "A-1")


def suggest_legal_basis(case_id: str, detected: dict[str, str]) -> str:
    """안내문의 법적 근거 열 초안. 화면의 목적 문구에서 근거 유형만 옮기고, 개별 법률명은 지어내지 않고 입력 칸으로 남긴다."""
    from app.services.textnorm import compact, phrase

    area = case_profile(case_id)["area"]
    text = compact(" ".join(detected.get(key, "") for key in ("purpose", "provision_purpose", "retention_period")))
    from app.services.rule_engine import is_subject_negotiation

    # 법령상 의무(제2호)는 목적 칸에서만 본다 — 보유기간의 법령 보존은 수집 근거가 아니라 파기 예외(법 제21조제1항 단서·제3항)이므로
    # 보유기간 행에 적는다(의견 4 A안, 2026-11-27 사용자 결정, privacy-lawyer 조문 대조)
    purposes = compact(" ".join(detected.get(key, "") for key in ("purpose", "provision_purpose")))
    contract, legal = bool(phrase("contract_basis").search(text)) or is_subject_negotiation(detected.get("purpose", "")), bool(phrase("legal_duty_basis").search(purposes))
    request = bool(phrase("request_basis").search(compact(detected.get("purpose", ""))))  # 정보주체 요청 응대(2026-11-19 사용자 결정)
    if area == "rrn":
        return f"{LAW} 제24조의2제1항제1호(법령에서 구체적으로 주민등록번호 처리를 요구·허용) — {NEED_LAW}"
    if area == "sensitive":
        return f"{LAW} 제23조제1항제2호 또는 제24조제1항제2호(법령에서 처리를 요구·허용) — {NEED_LAW}"
    if area == "third_party":
        return f"{LAW} 제17조제1항제2호(법령상 의무 준수 등) — {NEED_LAW}"
    parts = []
    if contract:
        parts.append(f"{LAW} 제15조제1항제4호(계약의 체결 및 이행)")
    if request:
        parts.append(f"{LAW} " + config.patterns()["nonconsent_basis"]["request_html"])
    if legal:
        parts.append(f"{LAW} 제15조제1항제2호(관계 법령상 의무 준수) — {NEED_LAW}")
    return " / ".join(parts)


PURPOSE_ALIAS_AREAS = {"third_party", "overseas"}


def with_aliases(case_id: str, detected: dict[str, str]) -> dict[str, str]:
    """제3자 제공·국외 이전 문서에서 '제공 목적' 칸이 없으면 화면의 '목적' 값을 제공받는 자의 이용 목적으로 쓴다.
    규칙 엔진과 같은 원리(rule_engine.has_slot·_important_groups, 패턴 1.0.27, 실사용 점검 의견 15)."""
    if case_profile(case_id)["area"] in PURPOSE_ALIAS_AREAS and not detected.get("provision_purpose") and detected.get("purpose"):
        return {**detected, "provision_purpose": detected["purpose"]}
    return dict(detected)


def alias_checks(original: dict[str, str], aliased: dict[str, str], checks: dict[str, list[str]] | None) -> dict[str, list[str]]:
    """with_aliases 로 '목적' 값을 제공받는 자의 이용 목적으로 옮겼으면 그 값의 확인 표시도 옮긴다(의견 15·2·16)."""
    out = {key: list(marks) for key, marks in (checks or {}).items()}
    if not original.get("provision_purpose") and aliased.get("provision_purpose") and "purpose" in out:
        out.setdefault("provision_purpose", list(out["purpose"]))
    return out


JOIN_MARK = "줄바꿈 이음 확인"


def line_join_checks(slot_regions: dict[str, list[dict[str, Any]]], block_texts: list[dict[str, Any]]) -> dict[str, list[str]]:
    """셀 안 줄바꿈 이음 중 위치로 붙일지 띄울지 정할 수 없는 것(실사용 점검 의견 2, 2026-11-27 사용자 결정).

    슬롯 값은 줄을 공백으로 잇는다. 윗줄이 셀 — 같은 왼쪽 끝(글자 높이 이내)을 가진 블록 글줄 중 가장 긴 줄의 오른쪽 끝 — 까지
    한 글자(글자 높이) 이내로 차 있으면 글자 단위로 줄이 바뀌었을 수 있어 그 이음에 표시를 단다. 짧게 끝난 줄은 낱말 경계라 달지 않는다.
    slot_regions: 슬롯 이름 → 슬롯 영역(라벨 칸 포함). block_texts: 같은 블록의 글 영역. 반환: 슬롯 이름 → 표시 문구(이음 순서)."""
    from app.services.slot_detector import label_of

    out: dict[str, list[str]] = {}
    for key in sorted(slot_regions):
        lines = sorted((region for region in slot_regions[key] if region.get("kind", "text") == "text" and region.get("text") and not label_of(region["text"])),
                       key=lambda region: (region["bbox"][1], region["bbox"][0]))
        marks = []
        for upper, lower in zip(lines, lines[1:]):
            height = upper["bbox"][3] - upper["bbox"][1]
            if lower["bbox"][1] < upper["bbox"][3] - height / 2:
                continue  # 같은 줄(옆 칸)이지 줄바꿈이 아니다
            right = max([region["bbox"][2] for region in block_texts if abs(region["bbox"][0] - upper["bbox"][0]) <= height] + [upper["bbox"][2]])
            if right - upper["bbox"][2] <= height:
                marks.append(f"{JOIN_MARK}: '…{upper['text'].strip()[-4:]}' + '{lower['text'].strip()[:4]}…' — 붙여 쓸지 띄어 쓸지 원문 확인")
        if marks:
            out[key] = marks
    return out


def _mark_applies(mark: str, value: str) -> bool:
    """표시가 가리키는 글자(따옴표 안, 말줄임 제외)가 최종 값에 모두 남아 있는가. 보유기간 보완(remedy_retention)으로 바뀐 부분의 표시는 뺀다."""
    import re

    from app.services.textnorm import compact

    packed = compact(value)
    return all(compact(fragment) in packed for fragment in (part.strip("…").strip() for part in re.findall(r"'([^']*)'", mark)) if fragment)


SPACING_MARK = "띄어쓰기 확인"


def spacing_checks(detected: dict[str, str]) -> dict[str, list[str]]:
    """OCR 이 띄어쓰기를 빠뜨렸을 가능성이 큰 곳(patterns html_hints.spacing, 실사용 점검 의견 16). 값은 고치지 않고 표시 문구만 낸다."""
    import re

    spec = config.patterns()["html_hints"]["spacing"]
    run, glued, particles = re.compile(spec["run"]), re.compile(spec["glued_paren"]), set(spec["particles"])
    out: dict[str, list[str]] = {}
    for key in sorted(detected):
        value = detected[key] or ""
        spots = [match.group(0)[:20] for match in run.finditer(value)]
        spots += [f"{match.group(1)[-6:]}){match.group(2)[:4]}" for match in glued.finditer(value) if match.group(2) not in particles]
        if spots:
            out[key] = [f"{SPACING_MARK}: " + ", ".join(f"'{spot}'" for spot in dict.fromkeys(spots)) + " — OCR 이 띄어쓰기를 빠뜨렸을 수 있어 원문과 대조"]
    return out


def omitted_fields(value_of: Callable[[str], str]) -> set[str]:
    """값이 없을 때 행을 내지 않는 보완 필드. 제공받는 자의 연락처: 정보주체가 수령자를 고르는 경우(2026-11-25 결정, 연락처 요건 적용 안 함)와
    화면의 제공받는 자 값에 이미 연락처가 있는 경우(규칙 C3-02 와 같은 recipient_contact 패턴)."""
    from app.services.rule_engine import subject_selected_recipient
    from app.services.textnorm import phrase

    if value_of("recipient_contact"):
        return set()
    recipient = value_of("recipient")
    if recipient and (subject_selected_recipient(recipient) or phrase("recipient_contact").search(recipient)):
        return {"recipient_contact"}
    return set()


ART21_STORAGE = "동안 다른 개인정보와 분리하여 보관(「개인정보 보호법」 제21조제1항 단서·제3항)"


def remedy_retention(value: str) -> str:
    """보유기간의 보완 표시(의견 7, 2026-11-27 사용자 결정). '또는'으로 나눈 부분마다 본다(규칙 retention_gaps 와 같은 단위).
    - 법령을 언급하면서 보존 기간이 없는 부분('법령 언급뿐'): 그 부분을 "[입력 필요: 빠진 요소] 동안 다른 개인정보와 분리하여 보관(제21조…)"으로 바꾼다.
      구체적 법률명이 있으면 "<법률명>에 따라 "를 앞에 남긴다.
    - 그 밖에 빠진 요소(기간이 있는 법령 보존의 기산점 등): 지금처럼 뒤에 [입력 필요: …]를 붙인다.
    - 다른 문서 지시뿐('처리방침에서 정한 기간')·만료 시점 없는 추상 기간('서비스 이용 기간 동안') 부분(retention_unspecified_parts,
      2026-12-12 결정 D): 원문을 두고 뒤에 빠진 요소(보존 기간, 기산점)를 붙인다 — CMN-03-01 판정과 생성 HTML 을 맞춘다(2026-12-13 결정).
    단서형('…시까지(단, 관계법령에 … 따라 보관)')·구체적 보유기간은 retention_gaps 가 비어 그대로다."""
    import re

    from app.services.rule_engine import GAP_LABELS, is_law_only, retention_gaps, retention_unspecified_parts, without_law_proviso
    from app.services.textnorm import compact, original_span, phrase

    unspecified = ["기간", "기산점"] if retention_unspecified_parts(value) else []
    if not retention_gaps(value) and not unspecified:
        return value
    parts, replaced = [], False
    for segment in re.split(r"\s*또는\s*", value):
        if is_law_only(segment):
            packed = compact(without_law_proviso(segment))
            named = phrase("specific_law").search(packed)
            gaps = [name for name in GAP_LABELS if name != "법률명" or not named]
            prefix = f"{original_span(segment, named.start(), named.end())}에 따라 " if named else ""
            parts.append(f"{prefix}[입력 필요: " + ", ".join(GAP_LABELS[name] for name in gaps) + f"] {ART21_STORAGE}")
            replaced = True
        else:
            parts.append(segment.strip())
    result = " 또는 ".join(part for part in parts if part) if replaced else value
    rest = retention_gaps(" 또는 ".join(part for part in parts if "[입력 필요:" not in part)) if replaced else retention_gaps(value)
    rest = [name for name in GAP_LABELS if name in rest or name in unspecified]
    if rest:
        result += " [입력 필요: " + ", ".join(GAP_LABELS[name] for name in rest) + "]"
    return result


def table_group_slots(texts: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """블록 글줄을 표 단위로 나눠 표마다 슬롯을 찾는다(slot_detector.table_group_slots — 판정의 표 단위와 같은 기준, 2차 의견 1)."""
    from app.services.slot_detector import table_group_slots as split

    return split(texts)


def table_groups(texts: list[dict[str, Any]]) -> list[dict[str, str]]:
    """table_group_slots 의 표마다 슬롯 이름 → 값. 목적·항목·보유기간이 하나도 없는 조각(거부권 문장 등)은 뺀다."""
    out = []
    for slots in table_group_slots(texts):
        values = {slot["slot_type"]: slot["value"] for slot in slots if slot.get("value")}
        if any(values.get(key) for key in ("purpose", "items", "retention_period")):
            out.append(values)
    return out


COMBINED_FIELDS = ["purpose", "items", "retention_period", "legal_basis"]


def number_checks(cells: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    """확인 표시(줄바꿈 이음·띄어쓰기 확인)에 문서 전체에서 1부터 번호를 매긴다. 칸에는 '[확인 N]'만 남기고(check_refs), 내용은 표 밖 '검토 사항'
    상자로 모은다 — 긴 확인 문구가 칸 안에 있으면 운영 화면에 그대로 복사될 수 있다(2차 의견 14). cells: (항목명, 칸) 목록, 칸의 checks 를 읽는다."""
    items: list[dict[str, Any]] = []
    for label, cell in cells:
        cell["check_refs"] = []
        for mark in cell.get("checks") or []:
            items.append({"number": len(items) + 1, "label": label, "text": mark})
            cell["check_refs"].append(len(items))
    return items


def render_combined(case_id: str, groups: list[dict[str, str]], checks: list[dict[str, list[str]]] | None = None, template_version: str = config.TEMPLATE_VERSION) -> dict[str, Any]:
    """안내문 전환 대상 블록들(과 블록 안의 표들)을 A형 안내 한 장으로 합친다 — 표의 행마다 목적·항목·보유 및 이용 기간·처리의 법적 근거(의견 8).
    법적 근거(의견 4 A안)·보유기간 보완(의견 7)·확인 표시(의견 2·16)는 행마다 계산한다."""
    profile = case_profile(case_id)
    if profile["type"] != "A":
        raise UnknownCaseError(case_id)
    labels = {key: field_label(profile, key) for key in COMBINED_FIELDS}
    rows, placeholders = [], []
    for number, group in enumerate(groups, start=1):
        values = dict(group)
        if not values.get("legal_basis"):
            values["legal_basis"] = suggest_legal_basis(case_id, values)
        if values.get("retention_period") and "[입력 필요:" not in values["retention_period"]:
            values["retention_period"] = remedy_retention(values["retention_period"])
        marks = (checks or [{}] * len(groups))[number - 1] if checks else {}
        cells = []
        for key in COMBINED_FIELDS:
            value = (values.get(key) or "").strip()
            cell_marks = [mark for mark in dict.fromkeys([*marks.get(key, []), *(spacing_checks({key: value}).get(key, []) if value and key != "legal_basis" else [])]) if _mark_applies(mark, value)] if value else []
            cells.append({"key": key, "label": labels[key], "value": value, "checks": cell_marks})
            if not value or "[입력 필요:" in value:
                placeholders.append(f"{key}#{number}")
        rows.append({"number": number, "cells": cells})
    review_items = number_checks([(f"{group['number']}행 {cell['label']}" if len(rows) > 1 else cell["label"], cell) for group in rows for cell in group["cells"]])
    html = _env.get_template("type_a_combined.html").render(
        title=profile["title"], rows=[], groups=rows, columns=[labels[key] for key in COMBINED_FIELDS], controls=[], refusal="", detail_notice="", review_items=review_items,
        case_id=case_id, template_version=template_version, rule_version=config.RULE_VERSION, pattern_version=config.PATTERN_VERSION, threshold_version=config.THRESHOLD_VERSION,
    )
    return {"html": html, "placeholders": placeholders, "case_id": case_id, "template": "type_a_combined.html", "fields": field_plan(case_id)}


def field_plan(case_id: str) -> list[dict[str, Any]]:
    """프론트엔드 보완 입력 폼에 쓰는 필드 목록."""
    profile = case_profile(case_id)
    labels = config.patterns()["slot_labels"]
    plan = [{"key": key, "label": field_label(profile, key), "emphasis": key in profile["emphasized"]} for key in profile["fields"]]
    if profile["type"] != "A":
        plan.append({"key": "refusal_right", "label": "동의 거부권 및 거부 시 불이익", "emphasis": False})
    return plan


def is_night_consent(case_id: str, header_text: str) -> bool:
    """마케팅 동의 블록의 제목이 야간 전용 동의인가(본문의 운영 시간 '오전 8시' 등은 보지 않는다)."""
    from app.services.textnorm import compact, night_mention

    # 주간 시각 범위('오전 8시~오후 9시')는 야간 표지가 아니다(3단계 NIGHT-DAYTIME-RANGE)
    return case_profile(case_id)["area"] == "marketing" and case_profile(case_id)["type"] == "C" and bool(header_text) and night_mention(compact(header_text), NIGHT_PATTERN)


def _general_ad(block: dict[str, Any]) -> bool:
    """일반 광고성 정보 수신 동의 블록인가 — 마케팅 영역 C형이고 제목이 야간 전용 동의가 아니다."""
    case_id = block.get("primary_case")
    if not case_id:
        return False
    try:
        profile = case_profile(case_id)
    except UnknownCaseError:
        return False
    return profile["area"] == "marketing" and profile["type"] == "C" and not is_night_consent(case_id, block.get("header_text") or "")


def _night(block: dict[str, Any]) -> bool:
    case_id = block.get("primary_case")
    try:
        return bool(case_id) and is_night_consent(case_id, block.get("header_text") or "")
    except UnknownCaseError:
        return False


def night_host(blocks: list[dict[str, Any]], index: int) -> int | None:
    """야간 전용 동의 블록(index)을 이어 붙일 같은 화면의 일반 광고 수신 블록 번호((나)). 없으면 None((가) 단독 양식). blocks 는 화면 순서이고
    각 항목은 primary_case·header_text 를 가진다. 여러 개면 화면에서 가장 앞의 것."""
    if not _night(blocks[index]):
        return None
    return next((i for i, block in enumerate(blocks) if i != index and _general_ad(block)), None)


def night_partner(blocks: list[dict[str, Any]], index: int) -> int | None:
    """일반 광고 수신 블록(index)에 이어 붙일 같은 화면의 야간 전용 동의 블록 번호. 이 블록이 그 야간 블록의 이어 붙일 대상일 때만 돌려준다."""
    night = next((i for i, block in enumerate(blocks) if _night(block)), None)
    return night if night is not None and night_host(blocks, night) == index else None


DETAIL_NOTICE = "상세 화면 캡처 필요 — 이 항목은 상세 내용이 별도 화면('>'·'보기')에 있어 이 캡처로는 고지 내용을 확인할 수 없습니다. 상세 화면을 캡처해 함께 점검한 뒤 아래 빈 양식을 채우세요."


def render(case_id: str, fields: dict[str, str], detected: dict[str, str] | None = None, template_version: str = config.TEMPLATE_VERSION, header_text: str = "",
           checks: dict[str, list[str]] | None = None, list_item: bool = False, attach_night: bool = False) -> dict[str, Any]:
    """HTML 을 만든다. 요청 필드가 우선이고, 없으면 화면에서 탐지한 슬롯 값을 쓰며, 그래도 없으면 플레이스홀더를 남긴다.
    header_text 는 원래 블록의 제목이다(야간 전용 동의 양식 선택에만 쓴다). checks 는 탐지 값에 붙일 확인 표시(line_join_checks)다.
    list_item 이면(목록 항목, 상세가 다른 화면) 맨 위에 상세 화면 캡처가 필요하다는 안내를 넣는다(의견 17).
    야간 전용 동의 블록은 단독 양식(전송 매체·수신거부 방법 행 + 별도 동의 1개), attach_night 이면 일반 광고 수신 양식 아래에 야간 동의 절을 붙인다(2차 의견 15)."""
    profile = case_profile(case_id)
    night = is_night_consent(case_id, header_text)
    labels = config.patterns()["slot_labels"]
    original = dict(detected or {})
    detected = with_aliases(case_id, original)
    checks = alias_checks(original, detected, checks)

    def value_of(key: str) -> str:
        return (fields.get(key) or detected.get(key) or "").strip()

    keys = [key for key in profile["fields"] if key in NIGHT_FIELDS] if night else profile["fields"]
    rows = [{"key": key, "label": field_label(profile, key), "value": value_of(key), "emphasis": key in profile["emphasized"]} for key in keys if key not in omitted_fields(value_of)]
    for row in rows:
        if row["key"] == "retention_period" and row["value"] and "[입력 필요:" not in row["value"]:
            row["value"] = remedy_retention(row["value"])
    for row in rows:
        # 확인 표시는 화면에서 탐지한 값을 그대로 쓴 칸에만 단다(요청으로 받은 값에는 달지 않는다). 보완하며 바뀐 글자를 가리키는 표시는 뺀다.
        # 띄어쓰기 확인은 최종 값으로 계산한다(의견 16).
        if row["value"] and not (fields.get(row["key"]) or "").strip():
            marks = [*checks.get(row["key"], []), *spacing_checks({row["key"]: row["value"]}).get(row["key"], [])]
            row["checks"] = [mark for mark in dict.fromkeys(marks) if _mark_applies(mark, row["value"])]
        else:
            row["checks"] = []
    placeholders = [row["key"] for row in rows if not row["value"] or "[입력 필요:" in row["value"]]
    # 거부권과 불이익이 한 문장이면 두 슬롯 값이 같은 문장이다(문장 범위, 1.0.31). 다른 값에 이미 들어 있는 값은 다시 붙이지 않는다.
    parts = [part for part in (value_of("refusal_right"), value_of("disadvantage")) if part]
    kept: list[str] = []
    for part in parts:
        key = "".join(part.split())
        if any(key in "".join(other.split()) for other in kept):
            continue  # 앞 값에 이미 들어 있다
        kept = [other for other in kept if "".join(other.split()) not in key] + [part]  # 이 값에 들어 있는 앞 값은 뺀다
    refusal = " ".join(kept)
    if night and not refusal:
        refusal = NIGHT_REFUSAL
    if profile["type"] != "A" and not refusal:
        placeholders.append("refusal_right")
    title = (fields.get("title") or (NIGHT_TITLE if night else profile["title"])).strip()
    slug = case_id.lower().replace("-", "_")
    tag = {"B": "[필수]", "C": "[선택]"}.get(profile["type"], "")
    split = [NIGHT_CONTROL] if night else SPLIT_CONTROLS.get(case_id, [])
    controls = [{"name": f"consent_{slug}_{key}", "label": label} for key, label in split] or [{"name": f"consent_{slug}", "label": f"{tag} {title}에 동의합니다."}]
    review_items = number_checks([(row["label"], row) for row in rows])
    html = _env.get_template(TEMPLATES[profile["type"]]).render(
        title=title,
        rows=rows,
        review_items=review_items,
        controls=controls,
        refusal=refusal,
        detail_notice=DETAIL_NOTICE if list_item else "",
        night_section={"title": NIGHT_TITLE, "note": NIGHT_ATTACHED_NOTE, "refusal": NIGHT_REFUSAL, "name": f"consent_{slug}_{NIGHT_CONTROL[0]}", "label": NIGHT_CONTROL[1]}
        if attach_night and not night and profile["area"] == "marketing" and profile["type"] == "C" else None,
        case_id=case_id,
        template_version=template_version,
        rule_version=config.RULE_VERSION,
        pattern_version=config.PATTERN_VERSION,
        threshold_version=config.THRESHOLD_VERSION,
    )
    return {"html": html, "placeholders": placeholders, "case_id": case_id, "template": TEMPLATES[profile["type"]], "fields": field_plan(case_id)}
