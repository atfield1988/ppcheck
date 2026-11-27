"""표준 양호 HTML 생성기. Jinja2(autoescape) 템플릿만 사용하며 같은 입력이면 같은 바이트를 낸다."""
from __future__ import annotations

from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from app import config

TEMPLATES = {"A": "type_a_notice.html", "B": "type_b_mandatory.html", "C": "type_c_optional.html"}
NOTICE_FIELDS = ["items", "purpose", "retention_period", "legal_basis"]
AREA_FIELDS = {
    "general": ["purpose", "items", "retention_period"],
    "sensitive": ["purpose", "items", "retention_period"],
    "third_party": ["recipient", "provision_purpose", "items", "retention_period"],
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
                "ad_media": "전송 매체", "ad_unsubscribe": "수신거부·동의 철회 방법"}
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

    contract, legal = bool(phrase("contract_basis").search(text)) or is_subject_negotiation(detected.get("purpose", "")), bool(phrase("legal_duty_basis").search(text))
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
    from app.services.textnorm import compact, phrase

    return case_profile(case_id)["area"] == "marketing" and case_profile(case_id)["type"] == "C" and bool(header_text) and bool(phrase(NIGHT_PATTERN).search(compact(header_text)))


def render(case_id: str, fields: dict[str, str], detected: dict[str, str] | None = None, template_version: str = config.TEMPLATE_VERSION, header_text: str = "") -> dict[str, Any]:
    """HTML 을 만든다. 요청 필드가 우선이고, 없으면 화면에서 탐지한 슬롯 값을 쓰며, 그래도 없으면 플레이스홀더를 남긴다.
    header_text 는 원래 블록의 제목이다(야간 전용 동의 양식 선택에만 쓴다)."""
    profile = case_profile(case_id)
    night = is_night_consent(case_id, header_text)
    labels = config.patterns()["slot_labels"]
    detected = with_aliases(case_id, detected or {})

    def value_of(key: str) -> str:
        return (fields.get(key) or detected.get(key) or "").strip()

    rows = [{"key": key, "label": field_label(profile, key), "value": value_of(key), "emphasis": key in profile["emphasized"]} for key in profile["fields"]]
    from app.services.rule_engine import GAP_LABELS, retention_gaps

    for row in rows:
        # 법률명·기간·기산점이 빠진 보유기간은 그대로 옮기지 않고 빠진 요소를 보완 칸으로 붙인다.
        gaps = retention_gaps(row["value"]) if row["key"] == "retention_period" and row["value"] and "[입력 필요:" not in row["value"] else []
        if gaps:
            row["value"] += " [입력 필요: " + ", ".join(GAP_LABELS[name] for name in gaps) + "]"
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
    if profile["type"] != "A" and not refusal:
        placeholders.append("refusal_right")
    title = (fields.get("title") or (NIGHT_TITLE if night else profile["title"])).strip()
    slug = case_id.lower().replace("-", "_")
    tag = {"B": "[필수]", "C": "[선택]"}.get(profile["type"], "")
    split = [NIGHT_CONTROL] if night else SPLIT_CONTROLS.get(case_id, [])
    controls = [{"name": f"consent_{slug}_{key}", "label": label} for key, label in split] or [{"name": f"consent_{slug}", "label": f"{tag} {title}에 동의합니다."}]
    html = _env.get_template(TEMPLATES[profile["type"]]).render(
        title=title,
        rows=rows,
        controls=controls,
        refusal=refusal,
        case_id=case_id,
        template_version=template_version,
        rule_version=config.RULE_VERSION,
        pattern_version=config.PATTERN_VERSION,
        threshold_version=config.THRESHOLD_VERSION,
    )
    return {"html": html, "placeholders": placeholders, "case_id": case_id, "template": TEMPLATES[profile["type"]], "fields": field_plan(case_id)}
