"""보유기간 판정 표에 더한 두 유형(2026-12-12 사용자 결정 D).

원리: 보유기간의 '또는' 부분이 기간·기산점·종료 사유 없이 ① 다른 문서(처리방침·약관)를 가리키기만 하거나(RET-DOC-REF, '법령 언급뿐'과 같은 성격)
② 만료 시점을 특정하지 못하는 추상적인 기간('서비스 제공기간' 같은 표현)만 적으면, 화면만으로 파기 시점을 알 수 없으므로 미흡이다(RET-ABSTRACT).
같은 부분에 구체적 만료 이벤트('…계약 종료 시까지', '회원 탈퇴 시까지')나 기산점+기간이 있으면 양호 그대로다.

변형은 원래 캡처 문구('개인정보 처리방침 보유기간에 따라 관리', '개별 서비스 제공기간')와 겹치지 않게 문구·위치·표 구조를 바꿨다.
"""
from __future__ import annotations

import pytest

from app.services import case_router, html_remediator, rule_engine, slot_detector
from app.services.case_router import BlockView
from test_rule_and_html import make_block

DOC_REF = [
    "개인정보처리방침에서 정한 보유기간에 따름",
    "회사 개인정보 처리방침에 명시된 기간 동안 보관",
    "이용약관에 따른 보존 기간까지",
    "당사 처리방침 제7조의 보유기간을 적용",
]
ABSTRACT = [
    "각 서비스 이용 기간 동안",
    "해당 서비스의 제공 기간",
    "제휴 서비스 제공 기간 동안 보관",
    "서비스 이용기간 중 보유",
]
GOOD = [
    "서비스 이용계약 종료 시까지",
    "회원 탈퇴 시까지",
    "서비스 이용계약 해지 시까지",
    "개인정보 처리방침에 따라 수집일로부터 3년",   # 문서를 가리켜도 기산점+기간이 화면에 있으면 양호
    "서비스 제공 계약 만료 시까지",
]


def general(retention: str, first: bool = False):
    body = ["수집 목적: 사은품 배송", "수집 항목: 이름, 주소"]
    line = f"보유 및 이용 기간: {retention}"
    return make_block(["[선택] 사은품 배송 정보 수집·이용 동의", *([line] + body if first else body + [line])], checked=False)


def third_party(retention: str):
    return make_block(["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 주식회사 가나다물류(02-1234-5678)", "제공 목적: 사은품 배송",
                       "제공 항목: 이름, 주소", f"제공받는 자의 보유 및 이용 기간: {retention}",
                       "동의를 거부할 권리가 있으며 거부하셔도 서비스 이용이 가능합니다."], checked=False)


def table(retention: str):
    """라벨 열 표(라벨 칸과 값 칸이 같은 행의 다른 영역)."""
    rows = [("[필수] 정기 배송 정보 수집·이용 동의", None), ("수집 목적", "정기 배송"), ("수집 항목", "이름, 주소, 연락처"), ("보유기간", retention)]
    texts = []
    for row, (label, value) in enumerate(rows):
        y = 40.0 + row * 50
        for col, (text, x) in enumerate(((label, 80.0), (value, 420.0))):
            if text is None:
                continue
            texts.append({"id": f"t{row}-{col}", "asset_id": "asset-0", "page_index": 0, "kind": "text", "text": text, "confidence": 0.99,
                          "bbox": [x, y, x + len(text) * 24, y + 30], "vy1": y, "vy2": y + 30,
                          "visual_features": {"is_emphasized": False, "font_scale_ratio": 1.0}})
    controls = [{"id": "c0", "asset_id": "asset-0", "page_index": 0, "kind": "control", "text": "", "confidence": 1.0, "bbox": [40.0, 40.0, 70.0, 70.0],
                 "vy1": 40.0, "vy2": 70.0, "visual_features": {"checked": False, "control_type": "checkbox"}}]
    view = BlockView(id="block-0", index=0, texts=texts, controls=controls, header=texts[0])
    view.slots = slot_detector.merge_manual(slot_detector.detect_slots(texts, 1000), [])
    return case_router.route(view)


SHAPES = {"general": general, "general_first": lambda r: general(r, first=True), "third_party": third_party, "table": table}


def cmn_03_01(view):
    return next(f for f in rule_engine.evaluate([view]) if f["rule_id"] == "CMN-03-01")


@pytest.mark.parametrize("shape", sorted(SHAPES))
@pytest.mark.parametrize("retention", DOC_REF)
def test_RET_DOC_REF_document_reference_without_period_is_deficient(shape, retention):
    view = SHAPES[shape](retention)
    assert view.slots["retention_period"]["value"].endswith(retention.split()[-1]), view.slots
    finding = cmn_03_01(view)
    assert finding["status"] == "deficient", (shape, retention, finding["reason"])
    assert "다른 문서" in finding["reason"]


@pytest.mark.parametrize("shape", sorted(SHAPES))
@pytest.mark.parametrize("retention", ABSTRACT)
def test_RET_ABSTRACT_service_period_without_expiry_is_deficient(shape, retention):
    view = SHAPES[shape](retention)
    finding = cmn_03_01(view)
    assert finding["status"] == "deficient", (shape, retention, finding["reason"])
    assert "만료 시점" in finding["reason"]


@pytest.mark.parametrize("shape", sorted(SHAPES))
@pytest.mark.parametrize("retention", GOOD)
def test_RET_DOC_REF_ABSTRACT_counterexamples_stay_conforming(shape, retention):
    finding = cmn_03_01(SHAPES[shape](retention))
    assert finding["status"] == "conforming", (shape, retention, finding["reason"])


@pytest.mark.parametrize("retention", ["회원 탈퇴 시까지 또는 처리방침에서 정한 기간", "동의 철회 시까지 또는 각 서비스 이용 기간 동안"])
def test_RET_DOC_REF_ABSTRACT_any_or_part_counts(retention):
    """'또는'으로 나눈 부분마다 본다(보유기간 표 공통 원리)."""
    assert cmn_03_01(general(retention))["status"] == "deficient"


def test_RET_DOC_REF_ABSTRACT_parts_helper():
    assert rule_engine.retention_unspecified_parts("회원 탈퇴 시까지") == []
    assert [kind for _, kind in rule_engine.retention_unspecified_parts("처리방침에서 정한 기간 또는 각 서비스 이용 기간 동안")] == ["document_reference", "abstract_period"]


@pytest.mark.parametrize("retention", [DOC_REF[0], ABSTRACT[1], DOC_REF[2]])
def test_RET_DOC_REF_ABSTRACT_notice_is_needs_review(retention):
    """A형 안내문은 보유기간을 처리방침 공개로 갈음할 수 있어(법 제22조제3항·제30조, S3-08과 같은 원리) 미흡으로 단정하지 않는다."""
    view = make_block(["[안내] 행사 참가자 개인정보 수집·이용 안내", "수집 목적: 행사 참가 확인", "수집 항목: 이름", f"보유 및 이용 기간: {retention}"])
    assert view.type == "A"
    finding = cmn_03_01(view)
    assert finding["status"] == "needs_review", finding["reason"]
    assert any("파기 시점(기산점과 기간 또는 끝나는 사유)을 특정하는지" in question for question in finding["audit_questions"])


# 판정과 생성 HTML 일치(2026-12-13 사용자 결정 D 보완): 새 두 유형에도 양호 HTML 보유기간 칸에 빠진 요소 보완 문구가 붙는다.
# 빠진 것은 법령이 아니라 기간·기산점이므로 '[입력 필요: 보존 기간, 기산점(언제부터인지)]'(CLAUDE.md 보유기간 표의 보완 형식).
RET_PLACEHOLDER = "[입력 필요: 보존 기간, 기산점(언제부터인지)]"


def retention_cell(html: str) -> str:
    return html.split("보유 및 이용 기간")[1].split("</tr>")[0]


@pytest.mark.parametrize("case", ["A-1", "B-1", "C-1"])
@pytest.mark.parametrize("retention", DOC_REF + ABSTRACT)
def test_RET_DOC_REF_ABSTRACT_html_gets_placeholder(case, retention):
    result = html_remediator.render(case, {"retention_period": retention})
    assert RET_PLACEHOLDER in retention_cell(result["html"]) and "retention_period" in result["placeholders"], retention
    assert retention.split()[0] in retention_cell(result["html"])   # 원문은 남기고 뒤에 붙인다


@pytest.mark.parametrize("retention", GOOD)
def test_RET_DOC_REF_ABSTRACT_html_counterexamples_unchanged(retention):
    result = html_remediator.render("C-1", {"retention_period": retention})
    assert "[입력 필요:" not in retention_cell(result["html"]) and "retention_period" not in result["placeholders"]


def test_RET_DOC_REF_ABSTRACT_html_mixed_with_law_only():
    """'또는'으로 법령 언급뿐 부분과 섞이면 법령 부분은 기존대로 바꾸고, 문서 지시 부분의 보완은 뒤에 붙인다(요소 중복 없이)."""
    value = html_remediator.remedy_retention("처리방침에서 정한 기간 또는 법령에 따른 보존기간")
    assert "분리하여 보관" in value and value.endswith(RET_PLACEHOLDER)
