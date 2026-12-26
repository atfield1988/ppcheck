"""'이용하실 수 있는 것은 아닙니다'(유형 ID NOT-THE-CASE, 2026-12-27 사용자 지시 A-2).

원리: '거부하셔도 서비스를 이용하실 수 있는 것은 아닙니다'는 거부하면 이용이 제한된다는 말이다. 거부해도 괜찮다는 고지로 읽지 않고 기존 기준의 제한으로 본다.
'불이익이 없는 것은 아닙니다'·'제한이 없는 것은 아닙니다'도 같다. 대상이 불분명하면 확인필요, 선택 동의에서 본래 서비스가 대상이면 C5-08 등의 기존 기준대로다.
반례: 같은 말을 부정하지 않은 고지는 적합 그대로다.
"""
from __future__ import annotations

import pytest

from app.services import review_scope
from pilot_screens import analyse, draw, units
from test_bare_denied_restriction import CONSENT, judged
from test_refusal_result_forms import judged as refusal_judged

RIGHT = "동의를 거부할 권리가 있으며,"
VAGUE = {
    "open": [f"{RIGHT} 거부하셔도 서비스를 이용하실 수 있는 것은 아닙니다."],
    "possible": [f"{RIGHT} 거부하셔도 서비스 이용이 가능한 것은 아닙니다."],
    "refusing": [f"{RIGHT} 거부 시 서비스를 이용할 수 있는 것은 아닙니다."],
    "harm": [f"{RIGHT} 거부하셔도 불이익이 없는 것은 아닙니다."],
    "occur": [f"{RIGHT} 이에 따른 불이익이 발생하지 않는 것은 아닙니다."],
    "limit": [f"{RIGHT} 거부하셔도 서비스 이용에 제한이 없는 것은 아닙니다."],
    "split": [f"{RIGHT} 거부하셔도 서비스를", "이용하실 수 있는 것은 아닙니다."],
}


@pytest.mark.parametrize("kind", ["marketing", "provision"])
@pytest.mark.parametrize("name", sorted(VAGUE))
def test_NOT_THE_CASE_is_a_limit_with_an_unclear_object(name, kind, tmp_path, monkeypatch):
    found = refusal_judged(kind, VAGUE[name], tmp_path, monkeypatch)[2]
    assert (found["status"], found["reason_codes"], review_scope.not_checked(found)) == ("needs_review", ["refusal_vague"], None), (found["status"], found["reason"])


LIMITED = {
    "join_possible": (f"{RIGHT} 거부하셔도 회원가입이 가능한 것은 아닙니다.", "deficient"),
    "purchase_can": (f"{RIGHT} 거부하셔도 상품 구매를 하실 수 있는 것은 아닙니다.", "deficient"),
    "join_limit": (f"{RIGHT} 거부하셔도 회원가입에 제한이 없는 것은 아닙니다.", "deficient"),
    "service": (f"{RIGHT} 거부하셔도 서비스를 이용하실 수 있는 것은 아닙니다.", "needs_review"),
}


@pytest.mark.parametrize("rule", sorted(CONSENT))
@pytest.mark.parametrize("name", sorted(LIMITED))
def test_NOT_THE_CASE_follows_the_case_rules_of_an_optional_consent(name, rule, tmp_path, monkeypatch):
    line, status = LIMITED[name]
    found, _ = judged(rule, [line], tmp_path, monkeypatch)
    assert found["status"] == status and "forbid" in found["reason_codes"] and review_scope.not_checked(found) is None, (found["status"], found["reason"])


@pytest.mark.parametrize("sentence, code", [
    ("거부하셔도 서비스를 이용하실 수 있습니다.", "refusal_service_open"),
    ("거부하셔도 불이익이 없습니다.", "refusal_no_disadvantage"),
    ("이에 따른 불이익은 발생하지 않습니다.", "refusal_no_disadvantage"),
    ("거부하셔도 서비스 이용에 제한이 없습니다.", "refusal_unrestricted"),
])
def test_NOT_THE_CASE_plain_notice_stays_conforming(sentence, code, tmp_path, monkeypatch):
    found = refusal_judged("marketing", [f"{RIGHT} {sentence}"], tmp_path, monkeypatch)[2]
    assert (found["status"], found["reason_codes"]) == ("conforming", [code]), (found["status"], found["reason"])


def test_NOT_THE_CASE_mandatory_consent_naming_the_service(tmp_path, monkeypatch):
    """필수 동의에서 무엇이 제한되는지 구체적으로 적었으면 기존 기준대로 적합이다(2026-11-24 결정 8)."""
    found = refusal_judged("provision", [f"{RIGHT} 거부하셔도 회원가입이 가능한 것은 아닙니다."], tmp_path, monkeypatch, "필수")[2]
    assert (found["status"], found["reason_codes"]) == ("conforming", ["refusal_concrete"]), (found["status"], found["reason"])


def test_NOT_THE_CASE_later_sentence_limits_the_notice(tmp_path, monkeypatch):
    found = refusal_judged("marketing", [f"{RIGHT} 거부하셔도 불이익은 없습니다.", "다만 모든 서비스를 이용하실 수 있는 것은 아닙니다."], tmp_path, monkeypatch)[2]
    assert (found["status"], found["reason_codes"]) == ("needs_review", ["refusal_vague"]), (found["status"], found["reason"])


@pytest.mark.parametrize("sentence, kind", [("동의하지 않으셔도 서비스를 이용하실 수 있는 것은 아닙니다.", "B"), ("동의하지 않으셔도 서비스를 이용하실 수 있습니다.", "C")])
def test_NOT_THE_CASE_is_not_a_sign_of_an_optional_consent(sentence, kind, tmp_path, monkeypatch):
    lines = ["수집 목적: 강좌 추천 통계", "수집 항목: 이름, 수강 과목", "보유 기간: 등록일로부터 1년", f"동의를 거부할 권리가 있습니다. {sentence}"]
    view, = units(analyse(draw([("개인정보 수집·이용 동의", {"box": "unchecked"}), *lines]), tmp_path, monkeypatch))
    assert view.type == kind, (view.type, view.type_source)
