"""부정문은 서비스 제한 문구가 아니다(유형 ID NEG-RESTRICT, 4단계, 2026-12-13 사용자 지시 — 평가용 세트 4 new_12 문장 오인).

원리: '제한이 없습니다'·'제한되지 않습니다'·'제한 없이 이용'·'이용에는 제한이 없으며' 같은 부정 표현은 거부 시 서비스 제한 고지가 아니다.
'제한이 없으나 … 받으실 수 없습니다'처럼 부정 뒤에 실제 불이익이 따로 오면 그 뒷부분만 불이익으로 본다. 거부권·불이익을 보는 모든 규칙
(C1-02·C2-02·C3-03·C4-04·C5-08·C6-02·CMN-02-01·CMN-02-02)이 같은 판단(rule_engine._find_restriction·refusal_disadvantage)을 쓴다.
반례: '이용이 제한됩니다'·'제한될 수 있습니다'·'일부 서비스 이용이 제한'·'회원가입이 제한됩니다'는 지금처럼 제한 문구.
문구는 평가용·회귀 세트 캡처와 겹치지 않게 새로 지었다.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from app.services.accuracy import is_default_review
from test_consent_units import build

SURVEY = ["[선택] 설문 응답 정보 수집·이용 동의", "수집 목적: 서비스 만족도 분석", "수집 항목: 연령대, 이용 빈도", "보유 기간: 분석 완료 후 6개월",
          "동의를 거부할 권리가 있습니다."]
AD = ["[선택] 광고성 정보 수신 동의", "할인 행사 소식을 문자로 보내드립니다.", "보유 기간: 동의 철회 시까지", "동의를 거부할 권리가 있습니다."]


def findings(base, sentence):
    lines = [*base, sentence, "위 내용에 동의합니다"]
    view = build(lines, [(len(lines) - 1, [40.0], "checkbox")])
    return view, {f["rule_id"]: f for f in rule_engine.evaluate([view]) if f["consent_block_id"] == view.id}


NEGATED = {
    "no_restriction": "동의하지 않으셔도 회원 서비스 이용에는 제한이 없습니다.",
    "not_restricted_core": "동의를 거부하셔도 기본 서비스 이용이 제한되지 않습니다.",
    "without_restriction": "동의하지 않으시더라도 제한 없이 서비스를 이용하실 수 있습니다.",
    "signup_not_restricted": "동의를 거부하셔도 회원가입에는 제한이 없으며, 경품 안내만 받으실 수 없습니다.",
}


@pytest.mark.parametrize("key", sorted(NEGATED))
@pytest.mark.parametrize("base,rule", [(SURVEY, "C1-02"), (AD, "C5-08")], ids=["C1-02", "C5-08"])
def test_NEG_RESTRICT_negated_sentence_is_not_coercion(key, base, rule):
    _, found = findings(base, NEGATED[key])
    finding = found[rule]
    assert finding["status"] not in ("violation", "deficient"), finding["reason"]
    assert is_default_review(finding), finding["reason"]


@pytest.mark.parametrize("key", sorted(NEGATED))
def test_NEG_RESTRICT_negated_sentence_is_not_cmn_02_01(key):
    _, found = findings(SURVEY, NEGATED[key])
    assert is_default_review(found["CMN-02-01"]), found["CMN-02-01"]["reason"]


def test_NEG_RESTRICT_disadvantage_after_negation_is_the_target():
    """'제한이 없으나 … 받으실 수 없습니다' — 부정 뒤의 불이익만 대상으로 본다(인용에 부정 부분이 들어가지 않는다)."""
    _, found = findings(AD, "동의를 거부하시는 경우에도 서비스 이용에는 제한이 없으나, 할인 광고성 정보를 받으실 수 없습니다.")
    finding = found["CMN-02-02"]
    assert finding["status"] == "conforming", finding["reason"]
    assert "할인 광고성 정보" in finding["reason"] and "제한이 없" not in finding["reason"], finding["reason"]


def test_NEG_RESTRICT_only_negation_is_no_disadvantage_clause():
    """부정뿐이고 뒤에 불이익이 없으면 CMN-02-02 는 결과 절을 찾지 못한 기본 판정이다(대상 불분명으로 읽지 않는다)."""
    _, found = findings(SURVEY, "동의를 거부하시는 경우에도 제한 없이 서비스를 이용하실 수 있습니다.")
    finding = found["CMN-02-02"]
    assert finding.get("reason_codes") != ["refusal_vague"] and "분명하지 않습니다" not in finding["reason"], finding["reason"]


# ---- 반례: 실제 제한 문구는 그대로 ------------------------------------------------------------------------------

RESTRICTED = {
    "restricted": ("동의를 거부하시면 서비스 이용이 제한됩니다.", "needs_review"),
    "may_be_restricted": ("동의하지 않으시면 서비스 이용이 제한될 수 있습니다.", "needs_review"),
    "partly_restricted": ("동의를 거부하시면 일부 서비스 이용이 제한됩니다.", "needs_review"),
    "signup_restricted": ("동의를 거부하시면 회원가입이 제한됩니다.", "deficient"),
}


@pytest.mark.parametrize("key", sorted(RESTRICTED))
@pytest.mark.parametrize("base,rule", [(SURVEY, "C1-02"), (AD, "C5-08")], ids=["C1-02", "C5-08"])
def test_NEG_RESTRICT_counterexample_restriction_stays(key, base, rule):
    sentence, status = RESTRICTED[key]
    _, found = findings(base, sentence)
    finding = found[rule]
    assert finding["status"] == status and not is_default_review(finding), finding["reason"]
