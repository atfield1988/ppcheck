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
    "overseas": ["items", "overseas_country", "overseas_method", "recipient", "provision_purpose", "retention_period"],
    "marketing": ["purpose", "items", "retention_period"],
    "child": ["purpose", "items", "retention_period"],
    "special_media": ["purpose", "items", "retention_period"],
}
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
    return config.patterns()["slot_labels"][key]


def field_plan(case_id: str) -> list[dict[str, Any]]:
    """프론트엔드 보완 입력 폼에 쓰는 필드 목록."""
    profile = case_profile(case_id)
    labels = config.patterns()["slot_labels"]
    plan = [{"key": key, "label": field_label(profile, key), "emphasis": key in profile["emphasized"]} for key in profile["fields"]]
    if profile["type"] != "A":
        plan.append({"key": "refusal_right", "label": "동의 거부권 및 거부 시 불이익", "emphasis": False})
    return plan


def render(case_id: str, fields: dict[str, str], detected: dict[str, str] | None = None, template_version: str = config.TEMPLATE_VERSION) -> dict[str, Any]:
    """HTML 을 만든다. 요청 필드가 우선이고, 없으면 화면에서 탐지한 슬롯 값을 쓰며, 그래도 없으면 플레이스홀더를 남긴다."""
    profile = case_profile(case_id)
    labels = config.patterns()["slot_labels"]
    detected = detected or {}

    def value_of(key: str) -> str:
        return (fields.get(key) or detected.get(key) or "").strip()

    rows = [{"key": key, "label": field_label(profile, key), "value": value_of(key), "emphasis": key in profile["emphasized"]} for key in profile["fields"]]
    placeholders = [row["key"] for row in rows if not row["value"]]
    refusal = " ".join(part for part in (value_of("refusal_right"), value_of("disadvantage")) if part)
    if profile["type"] != "A" and not refusal:
        placeholders.append("refusal_right")
    html = _env.get_template(TEMPLATES[profile["type"]]).render(
        title=(fields.get("title") or profile["title"]).strip(),
        rows=rows,
        refusal=refusal,
        case_id=case_id,
        case_slug=case_id.lower().replace("-", "_"),
        template_version=template_version,
        rule_version=config.RULE_VERSION,
        pattern_version=config.PATTERN_VERSION,
        threshold_version=config.THRESHOLD_VERSION,
    )
    return {"html": html, "placeholders": placeholders, "case_id": case_id, "template": TEMPLATES[profile["type"]], "fields": field_plan(case_id)}
