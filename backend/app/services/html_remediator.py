"""표준 양호 HTML 생성기. Jinja2(autoescape) 템플릿만 사용하며 같은 입력이면 같은 바이트를 낸다."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from app import config
from app.services import rule_engine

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
USE_ONLY_TITLE = "목적 외 이용"
OVERSEAS_LABELS = {"recipient": "이전받는 자", "provision_purpose": "이전받는 자의 이용 목적"}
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


FLAGGED = ("violation", "deficient")   # 이 판정에 쓰인 값은 문서에 그대로 채우지 않는다
LEFT_OPEN = ("unsure_rows", "form_purpose")   # 판정이 아니어도 채우지 않는 사유: 어느 행의 값인지 모름, 이 양식에 적으면 위반·미흡이 되는 목적
STATUS_LABELS = {"violation": "위반", "deficient": "미흡", "needs_review": "확인필요"}


@dataclass(frozen=True)
class Reason:
    """값 하나에 걸린 사유. rule_id 가 None 이면 규칙이 아니라 읽은 결과의 사유다(표의 행, OCR 신뢰도)."""
    rule_id: str | None
    status: str
    reason: str
    code: str = ""


@dataclass
class Review:
    """값 하나를 문서에 옮기기 전에 볼 것. original: 화면의 원래 문구."""
    original: str
    reasons: list[Reason] = field(default_factory=list)

    @property
    def flagged(self) -> list[Reason]:
        """값을 그대로 채우지 않을 사유: 위반·미흡과 LEFT_OPEN."""
        return [reason for reason in self.reasons if reason.status in FLAGGED or reason.code in LEFT_OPEN]

    @property
    def status(self) -> str:
        return next(name for name in STATUS_LABELS if any(reason.status == name for reason in self.reasons))

    def text(self) -> str:
        ordered = sorted(self.reasons, key=lambda reason: list(STATUS_LABELS).index(reason.status))
        parts = [f"{STATUS_LABELS[reason.status]}({reason.rule_id}): {reason.reason}" if reason.rule_id else reason.reason for reason in ordered]
        return (f"원래 문구 '{self.original}' — " if self.flagged else "") + " / ".join(parts)

    def public(self, value: str) -> dict[str, Any]:
        return {"status": self.status, "original": self.original, "filled": bool(value), "reasons": [{"rule_id": reason.rule_id, "status": reason.status, "reason": reason.reason} for reason in self.reasons]}


@dataclass
class Source:
    """양호 HTML 의 재료: 화면에서 읽은 값, 확인 표시(줄바꿈 이음), 그 값에 걸린 판정. rows 는 표의 목적별 행(둘 이상일 때)이다."""
    detected: dict[str, str] = field(default_factory=dict)
    checks: dict[str, list[str]] = field(default_factory=dict)
    reviews: dict[str, Review] = field(default_factory=dict)
    rows: list["Source"] = field(default_factory=list)
    provides: bool | None = None   # 목적 외 이용·제공 동의에 '제공'이 있는가(rule_engine.provides_out_of_purpose). None 이면 모름


def aliased(case_id: str, source: Source) -> Source:
    """with_aliases 로 옮긴 값에는 그 값의 확인 표시와 사유도 옮긴다."""
    detected = with_aliases(case_id, source.detected)
    reviews = dict(source.reviews)
    if not source.detected.get("provision_purpose") and detected.get("provision_purpose") and "purpose" in reviews:
        reviews.setdefault("provision_purpose", reviews["purpose"])
    return Source(detected, alias_checks(source.detected, detected, source.checks), reviews, source.rows, source.provides)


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


def form_profile(case_id: str, source: Source) -> dict[str, Any]:
    """case_profile 을 이 화면에 맞춘 것. 목적 외 이용만 받는 동의는 제목이 '목적 외 이용'이고, 제공이 있으면(또는 모르면) 제공받는 자 칸을 둔다(OUT-OF-PURPOSE-USE)."""
    profile = case_profile(case_id)
    if profile["area"] == "out_of_purpose":
        if source.provides is False and not source.detected.get("recipient"):
            profile["title"] = USE_ONLY_TITLE
        else:
            profile["fields"].insert(0, "recipient")
    return profile


def field_label(profile: dict[str, Any], key: str) -> str:
    """제3자 제공·국외 이전 문서의 보유기간은 '제공받는(이전받는) 자의' 기간으로 표시한다(법 제17조제2항제4호). 국외 이전에서 받는 자는 '이전받는 자'다
    (법 제28조의8제2항제3호·제4호, OVERSEAS-TRANSFEREE — '제공받는 자'로 적으면 제3자 제공이 함께 묶인 동의로 읽힌다)."""
    if key == "retention_period" and profile["area"] == "third_party":
        return "제공받는 자의 보유 및 이용 기간"
    if key == "retention_period" and profile["area"] == "overseas":
        return "이전받는 자의 보유 및 이용 기간"
    if profile["area"] == "overseas" and key in OVERSEAS_LABELS:
        return OVERSEAS_LABELS[key]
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
    from app.services.textnorm import compact

    packed = compact(value)
    return all(compact(fragment) in packed for fragment in (part.strip("…").strip() for part in re.findall(r"'([^']*)'", mark)) if fragment)


SPACING_MARK = "띄어쓰기 확인"


def spacing_checks(detected: dict[str, str]) -> dict[str, list[str]]:
    """OCR 이 띄어쓰기를 빠뜨렸을 가능성이 큰 곳(patterns html_hints.spacing, 실사용 점검 의견 16). 값은 고치지 않고 표시 문구만 낸다."""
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


def complete_retention(value: str) -> str:
    """사용자가 직접 적은 보유기간: 적은 문구는 바꾸지 않고 빠진 요소만 뒤에 붙인다(2026-12-24 사용자 지시 묶음 4-2 '직접 입력한 값은 유지')."""
    from app.services.rule_engine import GAP_LABELS, retention_gaps, retention_unspecified_parts

    if "[입력 필요:" in value:
        return value
    missing = [*retention_gaps(value), *(["기간", "기산점"] if retention_unspecified_parts(value) else [])]
    return value + " [입력 필요: " + ", ".join(GAP_LABELS[name] for name in GAP_LABELS if name in missing) + "]" if missing else value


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
# 보유기간의 지적 중 빠진 요소를 [입력 필요] 로 밝히면 풀리는 것(의견 7, 2026-11-27·2026-12-13 결정). 그 밖의 지적('영구 보관' 등)은 문구를 남기지 않는다
COMPLETED_BY_REMEDY = {"law_retention", "document_reference", "abstract_period"}
REFUSAL_LABEL = "동의 거부권 및 거부 시 불이익"
SAME_AS_FLAGGED = "직접 입력한 값이 지적된 문구와 같습니다"


def number_checks(cells: Sequence[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    """확인 표시(줄바꿈 이음·띄어쓰기 확인)에 문서 전체에서 1부터 번호를 매긴다. 칸에는 '[확인 N]'만 남기고(check_refs), 내용은 표 밖 '검토 사항'
    상자로 모은다 — 긴 확인 문구가 칸 안에 있으면 운영 화면에 그대로 복사될 수 있다(2차 의견 14). cells: (항목명, 칸) 목록, 칸의 checks 를 읽는다."""
    items: list[dict[str, Any]] = []
    for label, cell in cells:
        cell["check_refs"] = []
        for mark in cell.get("checks") or []:
            items.append({"number": len(items) + 1, "label": label, "text": mark})
            cell["check_refs"].append(len(items))
    return items


def _same(one: str, other: str) -> bool:
    from app.services.textnorm import compact

    return compact(one) == compact(other)


def proposal(key: str, found: str, review: Review | None) -> str:
    """입력칸에 미리 채울 값(그대로 두면 문서에 나갈 값). 지적된 값은 비운다. 보유기간은 빠진 요소를 [입력 필요] 로 밝힌다."""
    if not found:
        return ""
    if key == "retention_period" and "[입력 필요:" not in found:
        remedied = remedy_retention(found)
        if review is None or not review.flagged:
            return remedied
        return remedied if remedied != found and all(reason.code in COMPLETED_BY_REMEDY for reason in review.flagged) else ""
    return "" if review is not None and review.flagged else found


def _given(fields: Mapping[str, str], key: str, name: str) -> str | None:
    """요청에 그 칸이 있으면 그 값(빈 값도 사용자의 뜻이다), 없으면 None. 목적별 행은 '칸#행' 이 먼저이고, 행 번호 없는 칸은 모든 행에 쓴다."""
    value = fields.get(name, fields.get(key))
    return None if value is None else value.strip()


def _cell(case_id: str, key: str, source: Source, fields: Mapping[str, str], number: int | None = None, prefix: str = "") -> dict[str, Any]:
    """문서의 칸 하나. 화면은 미리 채운 값을 그대로 보내므로, 보낸 값이 제안과 같으면 화면에서 읽은 값으로 보고 확인 표시를 단다(IA-58)."""
    profile = case_profile(case_id)
    label, name = field_label(profile, key), f"{key}#{number}" if number else key
    found = (source.detected.get(key) or "").strip()
    review, suggested = source.reviews.get(key), key == "legal_basis" and not found
    if suggested:
        found = suggest_legal_basis(case_id, source.detected) if profile["type"] == "A" else ""
    offered = proposal(key, found, review)
    if number and key == "recipient" and offered and "recipient_contact" in profile["fields"] and not omitted_fields(lambda name: offered if name == "recipient" else ""):
        offered += f" [입력 필요: {EXTRA_LABELS['recipient_contact']}]"   # 행으로 나눈 표에는 연락처 행을 따로 두지 않는다
    given = _given(fields, key, name)
    value, checks = offered, []
    if given is None or _same(given, offered):
        marks = [*source.checks.get(key, []), *(spacing_checks({key: offered}).get(key, []) if not suggested else [])]
        checks = [mark for mark in dict.fromkeys(marks) if _mark_applies(mark, offered)] if offered else []
        checks += [review.text()] if review else []
    else:
        value = complete_retention(given) if key == "retention_period" and given else given
        if review and review.flagged and _same(given, review.original):
            checks = [f"{SAME_AS_FLAGGED} — {review.text()}"]
    return {"key": name, "label": label, "name": f"{prefix}{label}", "value": value, "offered": offered, "detected": found, "review": review, "emphasis": key in profile["emphasized"], "checks": checks}


def _refusal(source: Source, fields: Mapping[str, str], default: str = "", optional: bool = False) -> dict[str, Any]:
    """동의 거부권 문장. 화면의 거부권과 불이익을 한 글로 보여 주고, 지적된 부분만 비운다. 사용자가 거부권 칸을 보내면 그 글이 전부다(불이익을 다시 붙이지 않는다).
    text 가 비었을 때 open 이면 [입력 필요] 만, 아니면 양식의 기본 문장을 쓴다. default: 화면에서 읽은 것이 없을 때 쓰는 문장(야간 수신 동의).
    optional: 선택 동의 문서 — '거부하셔도 불이익은 없습니다'가 거부권 고지를 겸한다(REFUSAL-CASE-STATED)."""
    labels = config.patterns()["slot_labels"]
    parts: list[tuple[tuple[str, ...], str]] = []
    # 거부권과 불이익이 한 문장이면 두 슬롯 값이 같은 문장이다(문장 범위, 1.0.31). 다른 값에 이미 들어 있는 값은 다시 붙이지 않는다.
    for key in ("refusal_right", "disadvantage"):
        text = (source.detected.get(key) or "").strip()
        packed = "".join(text.split())
        if not text:
            continue
        holder = next((index for index, (_, other) in enumerate(parts) if packed in "".join(other.split())), None)
        if holder is not None:
            parts[holder] = ((*parts[holder][0], key), parts[holder][1])
            continue
        inside = [index for index, (_, other) in enumerate(parts) if "".join(other.split()) in packed]
        parts = [part for index, part in enumerate(parts) if index not in inside] + [((*(name for index in inside for name in parts[index][0]), key), text)]
    original = " ".join(text for _, text in parts)
    review = Review(original)
    offered, kept = [], False
    for names, text in parts:
        found = [source.reviews[name] for name in names if name in source.reviews]
        review.reasons += [reason for item in found for reason in item.reasons if reason not in review.reasons]
        if any(item.flagged for item in found):
            offered.append(f"[입력 필요: {labels[names[0]]}]")
        else:
            offered.append(text)
            kept = True
    if kept and not any("refusal_right" in names for names, _ in parts) and not (optional and rule_engine.states_refusal_case(original)):
        offered.insert(0, f"[입력 필요: {labels['refusal_right']}]")   # 화면에 불이익만 있고 거부권 문장이 없다(HTML-REFUSAL-MISSING)
    suggestion = " ".join(offered) if kept else ""
    given, extra = _given(fields, "refusal_right", "refusal_right"), _given(fields, "disadvantage", "disadvantage")
    checks: list[str] = []
    if extra is None and (given is None or _same(given, suggestion)):
        text = suggestion
        checks = [review.text()] if review.reasons else []
    else:
        text = " ".join(part for part in (suggestion if given is None and not any("disadvantage" in names for names, _ in parts) else parts[0][1] if given is None and parts else given or "", extra or "") if part)
        if review.flagged and any(_same(text, one) for one in [original, *(part for _, part in parts)]):
            checks = [f"{SAME_AS_FLAGGED} — {review.text()}"]
    if not text and not original:
        text = default
    return {"key": "refusal_right", "label": REFUSAL_LABEL, "name": REFUSAL_LABEL, "value": text, "offered": suggestion, "detected": original, "review": review if review.reasons else None, "emphasis": False, "checks": checks, "open": bool(original)}


def _layout(case_id: str, source: Source, fields: Mapping[str, str], header_text: str = "", combined: bool = False) -> dict[str, Any]:
    """문서의 칸들: groups(목적별 행), rows(항목 이름과 값), refusal(동의문만)."""
    profile = form_profile(case_id, source)
    night = is_night_consent(case_id, header_text)
    keys = [key for key in profile["fields"] if key in NIGHT_FIELDS] if night else list(profile["fields"])
    groups: list[list[dict[str, Any]]] = []
    if source.rows and not night:
        order = [*COMBINED_FIELDS, *(key for key in keys if key not in COMBINED_FIELDS)] if profile["type"] == "A" else keys
        columns = [key for key in order if key in keys and (any(key in row.detected for row in source.rows) or (key == "legal_basis" and not source.detected.get(key)) or (combined and key in COMBINED_FIELDS))]
        groups = [[_cell(case_id, key, row, fields, number, f"{number}행 " if len(source.rows) > 1 else "") for key in columns] for number, row in enumerate(source.rows, start=1)]
        keys = [key for key in keys if key not in columns and not (key == "recipient_contact" and "recipient" in columns)] if not combined else []
    cells = {key: _cell(case_id, key, source, fields) for key in keys}
    omitted = omitted_fields(lambda key: cells[key]["value"] if key in cells else "")
    rows = [cell for key, cell in cells.items() if key not in omitted]
    refusal = _refusal(source, fields, NIGHT_REFUSAL if night else "", profile["type"] == "C") if profile["type"] != "A" else None
    return {"profile": profile, "night": night, "groups": groups, "rows": rows, "refusal": refusal}


def form_fields(case_id: str, source: Source, header_text: str = "", combined: bool = False) -> list[dict[str, Any]]:
    """보완 입력칸: 화면에서 읽은 값(detected_value), 미리 채울 값(value), 그 값에 걸린 판정(review)."""
    layout = _layout(case_id, source, {}, header_text, combined)
    cells = [cell for group in layout["groups"] for cell in group] + layout["rows"] + ([layout["refusal"]] if layout["refusal"] else [])
    return [{"key": cell["key"], "label": cell["name"], "emphasis": cell["emphasis"], "detected_value": cell["detected"], "value": cell["offered"], "review": cell["review"].public(cell["offered"]) if cell["review"] else None} for cell in cells]


def _draw(case_id: str, template: str, layout: dict[str, Any], fields: Mapping[str, str], template_version: str, result_hash: str, detail_notice: str = "", attach_night: bool = False) -> dict[str, Any]:
    profile, night, refusal = layout["profile"], layout["night"], layout["refusal"]
    cells = [cell for group in layout["groups"] for cell in group] + layout["rows"]
    placeholders = [cell["key"] for cell in cells if not cell["value"] or "[입력 필요:" in cell["value"]]
    if refusal and (not refusal["value"] or "[입력 필요:" in refusal["value"]):
        placeholders.append("refusal_right")
    title = (fields.get("title") or (NIGHT_TITLE if night else profile["title"])).strip()
    slug = case_id.lower().replace("-", "_")
    tag = {"B": "[필수]", "C": "[선택]"}.get(profile["type"], "")
    split = [NIGHT_CONTROL] if night else SPLIT_CONTROLS.get(case_id, [])
    review_items = number_checks([(cell["name"], cell) for cell in [*cells, *([refusal] if refusal else [])]])
    html = _env.get_template(template).render(
        title=title,
        rows=layout["rows"],
        groups=layout["groups"],
        columns=[cell["label"] for cell in layout["groups"][0]] if layout["groups"] else [],
        review_items=review_items,
        controls=[{"name": f"consent_{slug}_{key}", "label": label} for key, label in split] or [{"name": f"consent_{slug}", "label": f"{tag} {title}에 동의합니다."}],
        refusal=refusal,
        detail_notice=detail_notice,
        night_section={"title": NIGHT_TITLE, "note": NIGHT_ATTACHED_NOTE, "refusal": NIGHT_REFUSAL, "name": f"consent_{slug}_{NIGHT_CONTROL[0]}", "label": NIGHT_CONTROL[1]}
        if attach_night and not night and profile["area"] == "marketing" and profile["type"] == "C" else None,
        case_id=case_id,
        template_version=template_version,
        rule_version=config.RULE_VERSION,
        pattern_version=config.PATTERN_VERSION,
        threshold_version=config.THRESHOLD_VERSION,
        result_hash=result_hash[:12],
    )
    return {"html": html, "placeholders": placeholders, "case_id": case_id, "template": template, "fields": field_plan(case_id)}


def render_combined(case_id: str, groups: Sequence[dict[str, str] | Source], checks: list[dict[str, list[str]]] | None = None, template_version: str = config.TEMPLATE_VERSION,
                    fields: Mapping[str, str] | None = None, result_hash: str = "") -> dict[str, Any]:
    """안내문 전환 대상 블록들(과 블록 안의 표들)을 A형 안내 한 장으로 합친다 — 표의 행마다 목적·항목·보유 및 이용 기간·처리의 법적 근거(의견 8).
    법적 근거(의견 4 A안)·보유기간 보완(의견 7)·확인 표시(의견 2·16)·지적된 값(묶음 4)은 행마다 계산한다. 요청 필드는 '칸#행' 이다."""
    if case_profile(case_id)["type"] != "A":
        raise UnknownCaseError(case_id)
    layout = _layout(case_id, combined_source(groups, checks), fields or {}, combined=True)
    return _draw(case_id, "type_a_combined.html", layout, fields or {}, template_version, result_hash)


def combined_source(groups: Sequence[dict[str, str] | Source], checks: list[dict[str, list[str]]] | None = None) -> Source:
    marks = checks or [{}] * len(groups)
    return Source(rows=[group if isinstance(group, Source) else Source(dict(group), dict(mark)) for group, mark in zip(groups, marks)])


def field_plan(case_id: str) -> list[dict[str, Any]]:
    """프론트엔드 보완 입력 폼에 쓰는 필드 목록."""
    profile = case_profile(case_id)
    plan = [{"key": key, "label": field_label(profile, key), "emphasis": key in profile["emphasized"]} for key in profile["fields"]]
    if profile["type"] != "A":
        plan.append({"key": "refusal_right", "label": REFUSAL_LABEL, "emphasis": False})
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


def render(case_id: str, fields: dict[str, str], detected: dict[str, str] | Source | None = None, template_version: str = config.TEMPLATE_VERSION, header_text: str = "",
           checks: dict[str, list[str]] | None = None, list_item: bool = False, attach_night: bool = False, result_hash: str = "") -> dict[str, Any]:
    """HTML 을 만든다. 요청에 있는 칸은 빈 값도 그대로 쓰고, 없으면 화면에서 읽은 값(지적된 값은 비움)을 쓰며, 그래도 없으면 플레이스홀더를 남긴다.
    detected 는 화면에서 읽은 값이거나 판정까지 이은 재료(Source)다. header_text 는 원래 블록의 제목이다(야간 전용 동의 양식 선택에만 쓴다).
    checks 는 탐지 값에 붙일 확인 표시(line_join_checks)다. list_item 이면(목록 항목, 상세가 다른 화면) 맨 위에 상세 화면 캡처가 필요하다는 안내를 넣는다(의견 17).
    야간 전용 동의 블록은 단독 양식(전송 매체·수신거부 방법 행 + 별도 동의 1개), attach_night 이면 일반 광고 수신 양식 아래에 야간 동의 절을 붙인다(2차 의견 15).
    result_hash 는 어느 분석으로 만들었는지 바닥글에 앞 12자리만 적는다(IA-89)."""
    source = detected if isinstance(detected, Source) else aliased(case_id, Source(dict(detected or {}), dict(checks or {})))
    layout = _layout(case_id, source, fields, header_text)
    return _draw(case_id, TEMPLATES[layout["profile"]["type"]], layout, fields, template_version, result_hash, DETAIL_NOTICE if list_item else "", attach_night)
