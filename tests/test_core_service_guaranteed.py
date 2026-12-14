"""선택 동의 거부 고지가 본래 서비스 보장을 밝히고 불이익을 그 동의 기능에 한정하면 거부 불이익 규칙은 적합(유형 ID REFUSAL-CORE-GUARANTEED,
2026-12-14 사용자 결정 — decisions.md 2026-12-13 '본래 서비스 보장 명시', 평가용 세트 4 new_12 C1-02·C5-08 정답 적합).

원리: 선택(C형) 동의의 거부 고지가 '동의하지 않아도 서비스(회원가입·구매 등) 이용에는 제한이 없다'고 명시하고, 뒤따르는 불이익이 그 동의의 기능
(블록 처리 영역 어휘 — CMN-02-02 C형 적합과 같은 판별)에 한정되면 C1-02·C2-02·C3-03·C4-04·C5-08·C6-02 는 적합이다. 배치 1의 질의
'회원가입 등 본래 서비스는 이용 가능하다는 사실도 알리는지'에 화면이 답한 경우이며, '위 목적의 서비스'(대상 한정) 결정과 같은 원리다.
반례: '일부 서비스 이용이 제한될 수 있습니다'(대상 불분명)는 기존대로 확인필요. 부정 대상이 서비스가 아닌 것('불이익은 없으나'),
불이익이 다른 기능인 것, 부정만 있고 불이익이 없는 것은 적합으로 올리지 않는다(기본 확인필요 그대로).
문구는 평가용·회귀 세트 캡처와 겹치지 않게 새로 지었다.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from app.services.accuracy import is_default_review
from test_consent_units import build

# 처리(마케팅 활용) 동의 — 일반 수집·이용(C-1)과 마케팅(C-5)이 함께 걸린다
COLLECT = ["[선택] 혜택 안내를 위한 개인정보 수집·이용 동의", "수집 목적: 신규 상품 및 이벤트 정보 안내", "수집 항목: 이름, 휴대전화번호",
           "보유 기간: 동의 철회 시까지", "동의를 거부할 권리가 있습니다."]
# 광고성 정보 수신 동의(C-5)
AD = ["[선택] 광고성 정보 수신 동의", "할인 소식을 문자로 보내드립니다.", "보유 기간: 동의 철회 시까지", "동의를 거부할 권리가 있습니다."]


def findings(base, sentence):
    lines = [*base, sentence, "위 내용에 동의합니다"]
    view = build(lines, [(len(lines) - 1, [40.0], "checkbox")])
    return view, {f["rule_id"]: f for f in rule_engine.evaluate([view]) if f["consent_block_id"] == view.id}


GUARANTEED = {
    # ('…알림이 발송되지 않습니다'는 거부 시 불이익 문장 슬롯(slots.disadvantage.sentence)에 걸리지 않아 쓰지 않음 — 별도 과제)
    "core_unrestricted_then_alert": "동의를 거부하실 경우 기본 서비스 이용에는 제한이 없으며, 할인 소식을 받을 수 없습니다.",
    "signup_purchase_then_event": "동의하지 않으실 경우에도 회원가입과 상품 구매에는 제한이 없고, 이벤트 정보 안내만 받으실 수 없습니다.",
    "without_restriction_then_coupon": "거부하시는 경우에도 제한 없이 서비스를 이용하실 수 있으나, 쿠폰 알림은 받으실 수 없습니다.",
}
CASES = [(COLLECT, "C1-02"), (COLLECT, "C5-08"), (AD, "C5-08")]
CASE_IDS = ["collect-C1-02", "collect-C5-08", "ad-C5-08"]


def test_REFUSAL_CORE_GUARANTEED_bases_route_to_cases():
    """전제: 처리 동의 블록은 C-1·C-5, 광고 수신 블록은 C-5 Case 를 본다(아니면 아래 테스트가 규칙을 찾지 못한다)."""
    view, found = findings(COLLECT, GUARANTEED["core_unrestricted_then_alert"])
    assert view.type == "C" and {"C1-02", "C5-08"} <= set(found), (view.type, sorted(found))
    view, found = findings(AD, GUARANTEED["core_unrestricted_then_alert"])
    assert view.type == "C" and "C5-08" in found, (view.type, sorted(found))


@pytest.mark.parametrize("key", sorted(GUARANTEED))
@pytest.mark.parametrize("base,rule", CASES, ids=CASE_IDS)
def test_REFUSAL_CORE_GUARANTEED_conforming(key, base, rule):
    _, found = findings(base, GUARANTEED[key])
    finding = found[rule]
    assert finding["status"] == "conforming", finding["reason"]
    assert "refusal_core_guaranteed" in finding["reason_codes"], finding["reason_codes"]
    assert finding["audit_questions"], "적합이어도 실제성 질의를 남긴다"


@pytest.mark.parametrize("base,rule", CASES, ids=CASE_IDS)
def test_REFUSAL_CORE_GUARANTEED_conforming_separate_sentences(base, rule):
    """보장 문장과 불이익 문장이 따로 있는 구조('…제한이 없습니다.' + '다만, 거부하시는 경우 …') — 뒤따르는 불이익."""
    lines = [*base[:-1], "동의를 거부할 권리가 있으며, 동의하지 않으셔도 회원 서비스 이용에는 제한되지 않습니다.",
             "다만, 거부하시는 경우 쿠폰 소식을 받을 수 없습니다.", "위 내용에 동의합니다"]
    view = build(lines, [(len(lines) - 1, [40.0], "checkbox")])
    finding = next(f for f in rule_engine.evaluate([view]) if f["consent_block_id"] == view.id and f["rule_id"] == rule)
    assert finding["status"] == "conforming", finding["reason"]


def test_REFUSAL_CORE_GUARANTEED_counter_disadvantage_before_guarantee():
    """불이익 문장이 보장 문장보다 앞이면 '뒤따르는 불이익'이 아니다 — 올리지 않는다."""
    lines = [*AD[:-1], "동의를 거부할 권리가 있으며, 거부하시는 경우 쿠폰 소식을 받을 수 없습니다.",
             "동의하지 않으셔도 회원 서비스 이용에는 제한되지 않습니다.", "위 내용에 동의합니다"]
    view = build(lines, [(len(lines) - 1, [40.0], "checkbox")])
    finding = next(f for f in rule_engine.evaluate([view]) if f["consent_block_id"] == view.id and f["rule_id"] == "C5-08")
    assert finding["status"] != "conforming", finding["reason"]


# ---- 반례 ---------------------------------------------------------------------------------------------------------

def test_REFUSAL_CORE_GUARANTEED_counter_unclear_partial_restriction_stays_review():
    """'일부 서비스 이용이 제한될 수 있습니다'(대상 불분명)는 기존대로 확인필요(기본 판정 아님)."""
    for base, rule in CASES:
        _, found = findings(base, "동의를 거부하실 경우 일부 서비스 이용이 제한될 수 있습니다.")
        finding = found[rule]
        assert finding["status"] == "needs_review" and not is_default_review(finding), finding["reason"]


def test_REFUSAL_CORE_GUARANTEED_counter_guarantee_plus_partial_restriction_stays_review():
    """본래 서비스 보장 뒤에 대상 불분명한 제한이 따로 오면 제한 문구가 남아 확인필요."""
    for base, rule in CASES:
        _, found = findings(base, "동의를 거부하실 경우 회원가입에는 제한이 없으나, 일부 서비스 이용이 제한될 수 있습니다.")
        finding = found[rule]
        assert finding["status"] == "needs_review" and not is_default_review(finding), finding["reason"]


COUNTER_DEFAULT = {
    # 불이익이 그 동의 기능(마케팅)이 아니라 다른 기능
    "other_function": "동의를 거부하실 경우 서비스 이용에는 제한이 없으나, 배송 조회 기능을 이용하실 수 없습니다.",
    # 부정 대상이 서비스가 아님('불이익은 없으나') — 본래 서비스 보장 명시가 아니다
    "not_about_service": "동의를 거부하실 경우 불이익은 없으나, 혜택 알림을 받으실 수 없습니다.",
    # 부정만 있고 뒤따르는 불이익이 없음
    "negation_only": "동의를 거부하실 경우에도 서비스 이용에는 제한이 없습니다.",
}


@pytest.mark.parametrize("key", sorted(COUNTER_DEFAULT))
@pytest.mark.parametrize("base,rule", CASES, ids=CASE_IDS)
def test_REFUSAL_CORE_GUARANTEED_counter_not_raised(key, base, rule):
    _, found = findings(base, COUNTER_DEFAULT[key])
    finding = found[rule]
    assert finding["status"] != "conforming", finding["reason"]
    assert is_default_review(finding), finding["reason"]


def test_REFUSAL_CORE_GUARANTEED_counter_signup_refused_stays_violation():
    """선택 동의 거부로 회원가입 불가를 밝히면 위반 그대로(본래 서비스 보장이 아님)."""
    _, found = findings(AD, "동의를 거부하실 경우 회원가입이 불가합니다.")
    assert found["C5-08"]["status"] == "violation", found["C5-08"]["reason"]
