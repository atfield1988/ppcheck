"""선택 동의 거부 불이익을 '이 동의의 목적'으로 한정(유형 ID REFUSAL-OWN-PURPOSE, 7단계, 2026-12-13 사용자 결정 — 평가용 세트 4 new_06).

원리: 선택(C형) 동의 거부 시 제한되는 대상을 '위 목적의 서비스'처럼 이 동의의 목적으로 문면에 한정하면 C1-02·C2-02·C3-03·C4-04·C5-08·C6-02 와
CMN-02-02 는 적합이다(+ 실제성 질의). 가리키는 목적이 화면(목적 칸)에 있어야 하고, 그 목적이 본래 서비스(회원가입·구매 등)이면 적합으로 보지 않는다.
반례: '해당·관련·일부 서비스'·'위 서비스'(목적을 가리키지 않음)는 확인필요 그대로, 목적 한정 뒤에 다른 제한이 더 붙은 문장, 본래 서비스 제한.
문구는 평가용·회귀 세트 캡처와 겹치지 않게 새로 지었다.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_consent_units import build

SURVEY = ["[선택] 산책 기록 수집·이용 동의", "수집 목적: 산책 경로 추천", "수집 항목: 위치 기록", "보유 기간: 수집일부터 6개월"]
AD = ["[선택] 광고성 정보 수신 동의", "이용 목적: 할인 행사 광고 문자 발송", "보유 기간: 동의 철회 시까지"]
BASES = [(SURVEY, "C1-02"), (AD, "C5-08")]


def findings(base, *sentences):
    lines = [*base, *sentences, "위 내용에 동의합니다"]
    view = build(lines, [(len(lines) - 1, [40.0], "checkbox")])
    return {f["rule_id"]: f for f in rule_engine.evaluate([view]) if f["consent_block_id"] == view.id}


LIMITED = {
    "according-to-purpose": ["동의를 거부하실 수 있으며, 거부 시 상기 이용 목적에 따른 서비스 제공이 제한될 수 있습니다."],
    "related-to-purpose": ["동의를 거부할 권리가 있습니다.", "동의하지 않으시는 경우 위 수집·이용 목적과 관련된 서비스 이용이 제한됩니다."],
    "purpose-of-this-consent": ["동의를 거부할 권리가 있습니다.", "동의를 거부할 경우 본 동의의 목적에 해당하는 혜택 제공이 제한될 수 있습니다."],
    "cannot-use": ["동의를 거부할 권리가 있으나, 동의를 거부하시면 위 목적의 기능을 이용하실 수 없습니다."],
}


@pytest.mark.parametrize("key", sorted(LIMITED))
@pytest.mark.parametrize("base,rule", BASES, ids=["C1-02", "C5-08"])
def test_REFUSAL_OWN_PURPOSE_limited_to_this_consent_is_conforming(key, base, rule):
    found = findings(base, *LIMITED[key])
    for rule_id in (rule, "CMN-02-02"):
        finding = found[rule_id]
        assert finding["status"] == "conforming", (rule_id, finding["reason"])
        assert any("실제 불이익이 고지 내용과 같은지" in question for question in finding["audit_questions"]), finding["audit_questions"]


UNCLEAR = {
    "that-service": "동의를 거부하실 수 있으며, 거부 시 해당 서비스 이용이 제한될 수 있습니다.",
    "related-service": "동의를 거부하실 수 있으며, 동의를 거부할 경우 관련 서비스 이용이 제한될 수 있습니다.",
    "some-service": "동의를 거부하실 수 있으며, 동의를 거부할 경우 일부 서비스 이용이 제한될 수 있습니다.",
    "above-service": "동의를 거부하실 수 있으며, 동의를 거부할 경우 위 서비스 이용이 제한될 수 있습니다.",
    "purpose-and-some": "동의를 거부하실 수 있으며, 동의를 거부할 경우 위 목적의 서비스 및 일부 서비스 이용이 제한될 수 있습니다.",
    "purpose-then-some": "동의를 거부하실 수 있으며, 동의를 거부할 경우 위 목적의 기능이 제한되고 일부 서비스 이용이 제한될 수 있습니다.",
}


@pytest.mark.parametrize("key", sorted(UNCLEAR))
@pytest.mark.parametrize("base,rule", BASES, ids=["C1-02", "C5-08"])
def test_REFUSAL_OWN_PURPOSE_counterexample_unclear_target(key, base, rule):
    found = findings(base, UNCLEAR[key])
    assert found[rule]["status"] == "needs_review", found[rule]["reason"]
    assert found["CMN-02-02"]["status"] == "needs_review", found["CMN-02-02"]["reason"]


@pytest.mark.parametrize("base,rule", BASES, ids=["C1-02", "C5-08"])
def test_REFUSAL_OWN_PURPOSE_counterexample_core_service_also_restricted(base, rule):
    found = findings(base, "동의를 거부할 경우 위 목적의 기능을 이용하실 수 없습니다.", "또한 동의를 거부하시면 회원가입이 제한됩니다.")
    assert found[rule]["status"] == "deficient", found[rule]["reason"]


def test_REFUSAL_OWN_PURPOSE_counterexample_purpose_not_on_screen():
    """가리키는 목적이 화면에 없으면 한정됐는지 알 수 없다."""
    found = findings([SURVEY[0], *SURVEY[2:]], "동의를 거부하실 수 있으며, 동의를 거부할 경우 위 목적의 서비스 제공이 제한될 수 있습니다.")
    assert found["C1-02"]["status"] == "needs_review", found["C1-02"]["reason"]


def test_REFUSAL_OWN_PURPOSE_counterexample_purpose_is_core_service():
    """가리키는 목적이 회원가입이면 '위 목적의 서비스' 제한은 본래 서비스 제한이다."""
    found = findings([SURVEY[0], "수집 목적: 회원가입 및 회원 관리", *SURVEY[2:]], "동의를 거부하실 수 있으며, 동의를 거부할 경우 위 목적의 서비스 제공이 제한될 수 있습니다.")
    assert found["C1-02"]["status"] == "needs_review", found["C1-02"]["reason"]


CASE_BLOCKS = {
    "C2-02": ["[선택] 민감정보 수집·이용 동의", "수집 항목: 건강 정보(알레르기 여부)", "수집 목적: 식단 추천", "보유 및 이용 기간: 동의 철회 시까지"],
    "C3-03": ["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 주식회사 다라마(02-555-0101)", "제공 목적: 제휴 숙소 할인 안내", "제공 항목: 이름", "제공받는 자의 보유·이용 기간: 제공일부터 1년"],
    "C4-04": ["[선택] 개인정보 목적 외 이용 동의", "이용 목적: 제휴 카드 상품 안내", "이용 항목: 이름", "보유 및 이용 기간: 동의 철회 시까지"],
    "C6-02": ["[선택] 개인정보 국외 이전 동의", "이전 항목: 이름", "이전 국가: 일본", "이전 시기 및 방법: 신청 시 네트워크 전송", "이전받는 자: Example KK(privacy@example.jp)",
              "이전받는 자의 이용목적: 현지 관광 예약 대행", "보유 및 이용 기간: 이용일부터 6개월"],
}


@pytest.mark.parametrize("rule", sorted(CASE_BLOCKS))
def test_REFUSAL_OWN_PURPOSE_all_case_rules(rule):
    """여섯 Case 규칙이 같은 판단을 쓴다(C1-02·C5-08 은 위). C2-02 는 대체수단 확인필요가 따로 남는다(배치 1 — 민감정보 없이도 제공 가능한지)."""
    limited = findings(CASE_BLOCKS[rule], LIMITED["according-to-purpose"][0])[rule]
    assert "이 동의의 목적으로 한정" in limited["reason"] and "분명하지 않습니다" not in limited["reason"], limited["reason"]
    if rule != "C2-02":
        assert limited["status"] == "conforming", limited["reason"]
    unclear = findings(CASE_BLOCKS[rule], UNCLEAR["some-service"])[rule]
    assert unclear["status"] == "needs_review" and "제한 대상이 분명하지 않습니다" in unclear["reason"], unclear["reason"]


@pytest.mark.parametrize("sentence", [
    "동의를 거부할 권리가 있으나, 동의를 거부하시면 서비스 이용이 제한됩니다.",
    "동의를 거부할 권리가 있으나, 동의하지 않으시는 경우 일부 서비스 이용이 제한됩니다.",
    "동의를 거부할 권리가 있으나, 거부하시면 혜택 이용이 제한될 수 있습니다.",
])
def test_REFUSAL_CONDITION_honorific_si_is_not_the_condition_word(sentence):
    """'거부하시면'·'않으시는 경우'의 존칭 '시'를 '거부 시'로 읽어 대상이 '면서비스이용이'가 되면 일반어뿐인 대상을 구체적이라고 본다."""
    lines = ["[필수] 강습 신청 정보 수집·이용 동의", "수집 목적: 수강생 선발 심사", "수집 항목: 이름", "보유 기간: 심사 종료일부터 1개월"]
    finding = findings(lines, sentence)["CMN-02-02"]
    assert finding["status"] == "needs_review" and "대상이 분명하지 않습니다" in finding["reason"], finding["reason"]
