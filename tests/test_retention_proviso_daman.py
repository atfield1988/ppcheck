"""괄호 안 '다만' 단서(유형 ID RET-PROVISO-DAMAN, 2026-12-26 사용자 지시 시범 적용 A-2).

원리: 주 문장에 구체적 보유기간이 있고 법령 보존이 괄호 안 단서로만 붙으면, 단서가 '다만'으로 시작해도 '단'으로 시작한 것과 같다(2026-11-22 결정의 예외 단서).
반례: 주 문장이 없거나 기산점 없는 기간뿐이면 지금처럼 미흡이다. 법령과 관계없는 '다만'은 법령 보존 단서가 아니다.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_retention_proviso_forms import retention_status
from test_rule_and_html import make_block, status_of

PROVISO = {
    "duty_follow": "독서 모임 탈퇴 시까지(다만, 법령상 별도의 보존의무가 있는 경우 그에 따름)",
    "no_comma_period": "전시 종료일로부터 1년 (다만 관계 법령에서 정한 보존 기간이 있는 경우 해당 기간까지 보관)",
    "law_first": "동의 철회 시까지(다만, 다른 법률에 따라 보존해야 하는 때에는 그 법률에 따라 보관합니다)",
    "polite": "수강 종료일로부터 60일(다만, 관련 법령에 보존 의무가 정해진 경우에는 그에 따릅니다)",
    "no_condition": "멤버십 해지 시까지(다만, 관계 법령에 따라 보존)",
    "outside": "예약 취소 후 30일. 다만, 법령상 보존의무가 있는 경우 그에 따름",
}
NOT_PROVISO = {
    "no_main": "(다만, 법령상 별도의 보존의무가 있는 경우 그에 따름)",
    "duration_only": "2년(다만, 법령상 별도의 보존의무가 있는 경우 그에 따름)",
    "law_is_main": "관계 법령에 따른 기간(다만, 회원이 요청한 경우 그에 따름)",
}


@pytest.mark.parametrize("name", sorted(PROVISO))
def test_RET_PROVISO_DAMAN_is_the_same_exception_clause(name):
    assert retention_status(PROVISO[name])[0] == "conforming", retention_status(PROVISO[name])
    assert retention_status(PROVISO[name].replace("다만", "단"))[0] == "conforming"


@pytest.mark.parametrize("name", sorted(NOT_PROVISO))
def test_RET_PROVISO_DAMAN_counterexamples_stay_deficient(name):
    assert retention_status(NOT_PROVISO[name])[0] == "deficient", retention_status(NOT_PROVISO[name])


def test_RET_PROVISO_DAMAN_counterexample_other_condition_is_kept():
    text = "회원 탈퇴 시까지(다만, 운영상 필요한 경우 계속 보관)"
    assert rule_engine.without_law_proviso(text) == text


def test_RET_PROVISO_DAMAN_wrapped_line_belongs_to_the_value():
    """단서가 다음 줄로 갈려도 보유기간의 이어짐이지 처리의 법적 근거 문장이 아니다."""
    view = make_block(["[선택] 독서 모임 정보 수집·이용 동의", "수집 목적: 모임 조 편성", "수집 항목: 이름", "보유 기간: 모임 탈퇴 시까지", "(다만, 관계 법령에 따라 보존이 필요한 경우 그에 따름)",
                       "동의를 거부할 권리가 있으며, 거부하셔도 불이익이 없습니다."], checked=False)
    assert view.slots["retention_period"]["value"].endswith("그에 따름)") and "legal_basis" not in view.slots
    assert status_of(rule_engine.evaluate([view]), "CMN-03-01", view.id) == "conforming"


def test_RET_PROVISO_DAMAN_emphasised_proviso_is_not_the_main_sentence():
    """단서만 강조하고 주 문장은 보통 글씨면 '단'과 같이 강조 미흡이다."""
    def status(word: str) -> str:
        view = make_block(["[선택] 독서 모임 정보 수집·이용 동의", "수집 목적: 모임 조 편성", "수집 항목: 이름", "보유 기간: 모임 탈퇴 시까지", f"({word}, 관계 법령에 따라 보존이 필요한 경우 그에 따름)",
                           "동의를 거부할 권리가 있으며, 거부하셔도 불이익이 없습니다."], checked=False, features={4: {"is_emphasized": True, "has_underline": True}})
        return status_of(rule_engine.evaluate([view]), "CMN-04-01", view.id)
    assert status("다만") == status("단") == "deficient"
