"""회원 서비스 = 본래 서비스(유형 ID CORE-MEMBER-SERVICE, 2026-12-21 사용자 결정 A4 — s5_10 C1-02).

원리: 회원으로서 받는 서비스 자체('회원 서비스'·'통합회원 서비스'·'회원제 서비스')는 회원가입의 결과인 본래 서비스다. 선택 동의 거부로 그 제공이 제한된다고
명시하면 R2-b 배치 1의 '본래 서비스 제한 명시'(미흡)이고, 이용할 수 없다고 하면 같은 표의 '이용 불가'(위반)다.
수식어(2026-12-22 사용자 결정): 회원 서비스가 문장의 대상 그대로일 때만이다. '회원 전용 혜택 서비스'·'프리미엄 회원 서비스'·'제공되는 회원 서비스'처럼 앞이나
가운데에 수식어가 붙거나 '회원 서비스 혜택'처럼 뒤에 다른 말이 이어지면 대상이 좁거나 불분명해 확인필요다. 수식어 목록을 만들지 않고 절의 경계(조건절 끝·쉼표·'당사의')
바로 뒤에 오는지로 본다('통합회원 서비스'는 서비스 이름이 앞에 붙는 말이라 이름은 허용하고 한정어만 막는다).
반례: '해당·관련 회원 서비스'처럼 대상을 흐린 말, 회원에게 주는 개별 혜택('회원 할인 혜택'), 제한이 없다는 부정문은 기존 판정 그대로다.
"""
from __future__ import annotations

import pytest

from test_structure_units import run

ROWS = [[("□", 40.0), ("[선택] 소식지 발송 정보 수집·이용 동의", 80.0)], "수집 목적: 월간 소식지 발송", "수집 항목: 이름, 주소", "보유 기간: 동의일로부터 1년"]


def c1_02(sentence):
    views, findings = run([[*ROWS, sentence]])
    return next(f for f in findings if f["rule_id"] == "C1-02" and f["consent_block_id"] == views[0].id)


@pytest.mark.parametrize("sentence", ["동의를 거부할 권리가 있으나, 동의를 거부하시면 회원 서비스 이용이 제한됩니다.", "동의하지 않을 경우 도서관 통합회원 서비스 제공이 일부 제한될 수 있습니다.",
                                      "동의를 거부할 경우 회원제 서비스 이용에 제한을 받을 수 있습니다."])
def test_CORE_MEMBER_SERVICE_limited_is_deficient(sentence):
    result = c1_02(sentence)
    assert result["status"] == "deficient" and "본래 서비스" in result["reason"], result["reason"]


@pytest.mark.parametrize("sentence", ["동의하지 않으시면 통합회원 서비스를 이용하실 수 없습니다.", "동의를 거부하시는 경우 회원 서비스 이용이 불가합니다.",
                                      "동의를 거부할 경우, 당사의 회원 서비스를 이용할 수 없습니다."])
def test_CORE_MEMBER_SERVICE_unavailable_is_violation(sentence):
    assert c1_02(sentence)["status"] == "violation"


@pytest.mark.parametrize("sentence", ["동의하지 않으시면 회원 전용 혜택 서비스를 이용하실 수 없습니다.", "동의를 거부하시면 프리미엄 회원 서비스를 이용할 수 없습니다.",
                                      "동의를 거부할 경우 이 동의로 제공되는 회원 서비스 이용이 불가합니다.", "동의하지 않으시면 회원 맞춤 추천 서비스를 이용하실 수 없습니다.",
                                      "동의를 거부하시면 추가 통합회원 서비스를 이용할 수 없습니다."])
def test_CORE_MEMBER_SERVICE_modified_target_unavailable_needs_review_with_question(sentence):
    result = c1_02(sentence)
    assert result["status"] == "needs_review", result["reason"]
    assert any("제한되는 서비스" in question for question in result["audit_questions"]), result


@pytest.mark.parametrize("sentence", ["동의를 거부하시면 우수 회원 서비스 이용이 제한됩니다.", "동의를 거부하시면 회원 서비스 혜택이 제한될 수 있습니다.",
                                      "동의를 거부할 경우 회원 전용 할인 서비스 이용이 제한될 수 있습니다."])
def test_CORE_MEMBER_SERVICE_modified_target_limited_needs_review(sentence):
    assert c1_02(sentence)["status"] == "needs_review"


@pytest.mark.parametrize("sentence", ["동의를 거부할 경우 해당 회원 서비스 이용이 제한될 수 있습니다.", "동의를 거부할 경우 관련 회원 서비스 이용이 제한될 수 있습니다.",
                                      "동의를 거부할 경우 회원 할인 혜택이 제한될 수 있습니다.", "동의를 거부하셔도 회원 서비스 이용에는 제한이 없습니다."])
def test_CORE_MEMBER_SERVICE_counterexamples(sentence):
    assert c1_02(sentence)["status"] not in ("deficient", "violation")
