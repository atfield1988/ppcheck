"""보유기간: 법령 보존 단서의 다른 모양과 '동의받은 기간'(2026-12-21 세트 5 후속 4단계 B2 — s5_13·15·17 CMN-03-01).

원리 RET-PROVISO-FORM: 주 문장에 구체적 보유기간이 있고 법령 보존이 '…경우'라는 조건으로만 덧붙으면 예외 단서다(2026-11-22 사용자 결정).
'단'이 괄호 안에서 생략되거나('(법령에 … 경우 … 보관)'), '단/다만' 뒤에 다른 조건('별도의 동의를 얻은 경우')이 먼저 와도 단서다.
조건 없이 법령에 따라 보관한다고만 하거나('관계 법령에 따라 보관'), 법령 이름·기간이 보유기간의 본문이면 기존대로 미흡이다.
원리 RET-ABSTRACT-CONSENTED: '동의를 받은 기간'처럼 화면에 값이 없는 기간을 가리키기만 하면 만료 시점을 특정하지 못하는 추상 기간이다
(보유기간 표 '만료 시점이 없는 추상 기간', 2026-12-12 결정 D). 같은 부분에 만료 이벤트·기간이 있으면 양호.
문구는 평가용 캡처와 겹치지 않게 새로 지었다.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_rule_and_html import make_block, status_of

PROVISO = {
    "paren_without_dan": "수강 종료일로부터 60일(관계 법령에 별도의 보존 의무가 있는 경우 그 법령에 따라 보존)",
    "paren_when": "멤버십 해지 시까지 (다른 법령에서 보존을 요구할 때에는 해당 법령에 따라 보관함)",
    "dan_other_condition_first": "예약 취소 시 즉시 파기합니다. 단, 회원이 장기 보관을 요청한 경우 또는 법률이 일정 기간 보존을 의무로 정한 경우에는 그 기간 동안 분리하여 보관합니다.",
    "daman": "서비스 해지 시까지 보관합니다. 다만 관련 법령에서 보존 기간을 정하고 있는 경우에는 해당 기간 동안 보관합니다.",
}
NOT_PROVISO = {
    "law_only_paren": "3년(관계 법령에 따라 보관)",                       # 조건('경우') 없음 — 기간만 + 법령 언급
    "law_is_body": "관련 법령에서 보존을 요구하는 경우 그 기간까지 보관",       # 주 문장이 없음 — 법령 보존이 보유기간의 전부
    "or_law": "회원 탈퇴 시까지 또는 관련 법령에 따른 보존 기간",              # 대등한 선택지
    "duration_only_with_proviso": "2년(법령에 특별한 규정이 있는 경우 그에 따라 보관)",   # 단서를 빼도 기산점 없는 기간
}
ABSTRACT = ["고객이 동의한 기간 동안 보관 후 파기", "수집 때 동의를 얻은 기간까지 보유", "동의하신 기간이 지나면 지체 없이 파기"]
CONCRETE = ["동의한 날부터 1년간 보관 후 파기", "동의 철회 시까지", "동의받은 기간(수집일로부터 6개월) 동안 보관"]


def block(retention: str):
    return make_block(["[선택] 독서 모임 정보 수집·이용 동의", "수집 목적: 모임 조 편성", "수집 항목: 이름, 연락처", f"보유 및 이용 기간: {retention}",
                       "동의를 거부할 권리가 있으며, 거부하셔도 도서관은 이용하실 수 있습니다."], checked=False)


def retention_status(retention: str) -> tuple[str, str]:
    view = block(retention)
    findings = rule_engine.evaluate([view])
    return status_of(findings, "CMN-03-01", view.id), " ".join(f["reason"] for f in findings if f["rule_id"] == "CMN-03-01")


@pytest.mark.parametrize("name", sorted(PROVISO))
def test_RET_PROVISO_FORM_is_exception_clause(name):
    assert retention_status(PROVISO[name])[0] == "conforming", retention_status(PROVISO[name])


@pytest.mark.parametrize("name", sorted(NOT_PROVISO))
def test_RET_PROVISO_FORM_counterexamples_stay_deficient(name):
    assert retention_status(NOT_PROVISO[name])[0] == "deficient", retention_status(NOT_PROVISO[name])


def test_RET_PROVISO_FORM_dan_inside_word_is_not_a_proviso():
    """'수단'·'중단'의 '단'은 단서가 아니다."""
    text = "연락 수단, 회원이 요청한 경우 또는 법령이 의무로 정한 경우 보관"
    assert rule_engine.without_law_proviso(text) == text


@pytest.mark.parametrize("retention", ABSTRACT)
def test_RET_ABSTRACT_CONSENTED_period_reference_is_deficient(retention):
    status, reason = retention_status(retention)
    assert status == "deficient" and "만료 시점" in reason, (status, reason)


@pytest.mark.parametrize("retention", CONCRETE)
def test_RET_ABSTRACT_CONSENTED_counterexamples(retention):
    assert retention_status(retention)[0] == "conforming", retention_status(retention)
