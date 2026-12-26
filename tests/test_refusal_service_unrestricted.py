"""선택 동의에서 거부해도 서비스에 제한이 없다는 고지(유형 ID REFUSAL-UNRESTRICTED, 2026-12-26 사용자 결정).

원리: 선택 동의에 거부권 문장과 함께 '거부해도 서비스(회원가입·구매 등) 이용에 제한이 없다'고 적었으면, '거부하셔도 서비스를 이용하실 수 있습니다'와 같이
거부해도 불이익이 없다는 고지다(CMN-02-02 적합). 뒤에 다른 제한이 있으면 그 제한을 보고 기존 기준대로 판정한다.
거부하는 경우를 직접 말한 '거부하셔도 …'에는 거부권 문장이 따로 없어도 된다(2026-12-27 사용자 결정).
반례: 거부하는 경우를 말하지 않고 거부권 문장도 없음, 뒤에 다른 제한이 있음, 제한이 없다는 대상이 서비스가 아님, 일부 서비스만, 동의했을 때의 말, 필수 동의.
다른 규칙의 판정은 바꾸지 않는다(본래 서비스 보장만 적힌 C1-02·C5-08 은 기본 확인필요 그대로 — 2026-12-13 결정).
"""
from __future__ import annotations

import pytest

from app.services import review_scope
from app.services.accuracy import is_default_review
from pilot_screens import analyse, draw, finding, units
from test_refusal_result_forms import BODY, judged

STATED = {
    "no_limit": ["동의를 거부할 권리가 있으며, 거부하셔도 서비스 이용에 제한이 없습니다."],
    "right_only": ["동의를 거부하실 수 있으며, 서비스 이용에는 제한이 없습니다."],
    "next_sentence": ["동의를 거부할 권리가 있습니다.", "동의하지 않으셔도 회원 서비스 이용에는 아무런 제한이 없습니다."],
    "bare_sentence": ["동의를 거부할 권리가 있습니다. 서비스 이용에는 제한이 없습니다."],
    "not_limited": ["동의를 거부할 권리가 있으며, 거부하시더라도 기본 서비스 이용이 제한되지 않습니다."],
    "without_limit": ["동의를 거부하실 수 있습니다. 동의하지 않으시는 경우에도 제한 없이 서비스를 이용하실 수 있습니다."],
    "join_buy": ["동의를 거부할 권리가 있으며, 거부하신 경우에도 회원가입과 상품 구매에 제한을 받지 않습니다."],
    "split": ["귀하는 동의를 거부할 권리가 있으며, 거부하셔도 서비스", "이용에 제한이 없습니다."],
    # 거부하는 경우를 직접 말하면 거부권 문장이 따로 없어도 같다(2026-12-27 사용자 결정, tests/test_refusal_case_stated.py)
    "no_right_sentence": ["거부하셔도 서비스 이용에 제한이 없습니다."],
    "no_right_sentence_consent": ["동의를 거부하셔도 서비스 이용에 제한이 없습니다."],
    "no_right_sentence_not_agreeing": ["동의하지 않으셔도 서비스 이용에 제한이 없습니다."],
}


@pytest.mark.parametrize("kind", sorted(BODY))
@pytest.mark.parametrize("name", sorted(STATED))
def test_REFUSAL_UNRESTRICTED_is_a_notice_of_no_disadvantage(name, kind, tmp_path, monkeypatch):
    found = judged(kind, STATED[name], tmp_path, monkeypatch)[2]
    assert found["status"] == "conforming" and "제한이 없다는 사실" in found["reason"], (found["status"], found["reason"])
    assert found["audit_questions"]


@pytest.mark.parametrize("name", ["no_limit", "not_limited", "without_limit"])
def test_REFUSAL_UNRESTRICTED_leaves_other_rules_alone(name, tmp_path, monkeypatch):
    for kind, rule in (("general", "C1-02"), ("marketing", "C5-08"), ("provision", "C3-03")):
        result, view, _ = judged(kind, STATED[name], tmp_path, monkeypatch)
        assert is_default_review(finding(result, view, rule)), (kind, rule, finding(result, view, rule)["reason"])


COUNTER = {
    "no_refusal": ["서비스 이용에 제한이 없습니다."],
    "then_part": ["동의를 거부할 권리가 있으며, 거부하셔도 서비스 이용에 제한이 없습니다. 다만 일부 서비스가 제한될 수 있습니다."],
    "then_part_line": ["동의를 거부할 권리가 있으며, 거부하셔도 서비스 이용에 제한이 없습니다.", "다만 일부 서비스가 제한될 수 있습니다."],
    "then_join": ["동의를 거부할 권리가 있으며, 거부하셔도 서비스 이용에 제한이 없습니다. 다만 회원가입이 제한됩니다."],
    "then_join_line": ["동의를 거부할 권리가 있으며, 거부하셔도 서비스 이용에 제한이 없습니다.", "단, 거부 시 회원가입이 제한됩니다."],
    "then_other": ["동의를 거부할 권리가 있으며, 거부하셔도 서비스 이용에는 제한이 없으나 사물함을 이용하실 수 없습니다."],
    "then_other_sentence": ["동의를 거부할 권리가 있으며, 거부하셔도 서비스 이용에 제한이 없습니다.", "사물함 이용은 제한됩니다."],
    "then_later": ["동의를 거부할 권리가 있으며, 거부하셔도 서비스 이용에 제한이 없습니다.", "동의는 언제든지 철회하실 수 있습니다.", "단, 거부하시는 경우 사물함을 이용하실 수 없습니다."],
    "before_other": ["동의를 거부할 권리가 있습니다. 거부 시 사물함을 이용하실 수 없으며, 거부하셔도 서비스 이용에는 제한이 없습니다."],
    "not_denied": ["동의를 거부할 권리가 있으며, 거부하셔도 서비스 이용에 제한이 없는 것은 아닙니다."],
    "count": ["동의를 거부할 권리가 있으며, 거부하셔도 신청 횟수 제한이 없습니다."],
    "service_count": ["동의를 거부할 권리가 있습니다. 서비스 이용 횟수에는 제한이 없습니다."],
    "age": ["동의를 거부하실 수 있습니다. 서비스 가입 나이에 제한이 없습니다."],
    "partly": ["동의를 거부할 권리가 있으며, 거부하셔도 일부 서비스 이용에는 제한이 없습니다."],
    "if_agreed": ["동의를 거부할 권리가 있습니다. 동의하시면 서비스 이용에 제한이 없습니다."],
    "only_what_is_open": ["동의를 거부할 권리가 있으며, 거부하셔도 서비스 이용에 제한이 없는 메뉴만 보실 수 있습니다."],
}


@pytest.mark.parametrize("kind", sorted(BODY))
@pytest.mark.parametrize("name", sorted(COUNTER))
def test_REFUSAL_UNRESTRICTED_counterexamples(name, kind, tmp_path, monkeypatch):
    found = judged(kind, COUNTER[name], tmp_path, monkeypatch)[2]
    assert found["status"] != "conforming", found["reason"]


def test_REFUSAL_UNRESTRICTED_blocked_signup_is_still_judged_by_its_rule(tmp_path, monkeypatch):
    result, view, _ = judged("marketing", COUNTER["then_join_line"], tmp_path, monkeypatch)
    assert finding(result, view, "C5-08")["status"] == "deficient"


@pytest.mark.parametrize("name, code", [("then_part", "refusal_vague"), ("then_part_line", "refusal_vague"), ("then_join", "refusal_other_category"), ("then_other", "refusal_other_category")])
def test_REFUSAL_UNRESTRICTED_following_limit_is_what_is_judged(name, code, tmp_path, monkeypatch):
    """뒤의 제한을 보고 판정하므로 사유가 그 제한을 가리키고, 화면에서 확인필요로 남는다('점검 안 함'이 아니다)."""
    found = judged("marketing", COUNTER[name], tmp_path, monkeypatch)[2]
    assert found["reason_codes"] == [code] and review_scope.not_checked(found) is None, (found["reason_codes"], found["reason"])
    assert "제한이 없" not in found["reason"]


@pytest.mark.parametrize("after", ["위 내용을 확인하였으며 동의합니다.", "동의하지 않습니다", "문의: 고객센터"])
def test_REFUSAL_UNRESTRICTED_unrelated_lines_after_it_do_not_matter(after, tmp_path, monkeypatch):
    assert judged("marketing", [*STATED["no_limit"], after], tmp_path, monkeypatch)[2]["status"] == "conforming"


SHARED = "위 동의를 거부할 권리가 있으며, 거부하셔도 서비스 이용에 제한이 없습니다."


@pytest.mark.parametrize("last, status", [([], "conforming"), (["다만 일부 서비스가 제한될 수 있습니다."], "needs_review")], ids=["alone", "then_part"])
def test_REFUSAL_UNRESTRICTED_shared_notice_at_the_bottom(last, status, tmp_path, monkeypatch):
    """문서 맨 아래의 공통 고지도 같고, 그 아래 줄의 제한도 함께 본다."""
    rows = [row for kind in ("general", "marketing") for row in ((BODY[kind][0], {"box": "unchecked", "line": True, "gap": 20}), *BODY[kind][1])]
    result = analyse(draw([*rows, SHARED, *last]), tmp_path, monkeypatch)
    views = units(result)
    assert len(views) == 2 and [finding(result, view, "CMN-02-02")["status"] for view in views] == [status, status]


def test_REFUSAL_UNRESTRICTED_then_limited_to_the_consent_keeps_its_own_reason(tmp_path, monkeypatch):
    """뒤의 불이익이 그 동의의 기능뿐이면 기존 기준대로 그 불이익을 보고 적합이다."""
    found = judged("marketing", ["동의를 거부할 권리가 있으며, 거부하셔도 서비스 이용에 제한이 없으나, 할인 광고를 받으실 수 없습니다."], tmp_path, monkeypatch)[2]
    assert found["status"] == "conforming" and "한정된 불이익" in found["reason"], found["reason"]


@pytest.mark.parametrize("name", ["no_limit", "not_limited"])
def test_REFUSAL_UNRESTRICTED_mandatory_consent_is_unchanged(name, tmp_path, monkeypatch):
    found = judged("provision", STATED[name], tmp_path, monkeypatch, mark="필수")[2]
    assert is_default_review(found), found["reason"]
