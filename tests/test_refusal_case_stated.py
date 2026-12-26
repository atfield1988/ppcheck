"""거부하는 경우를 직접 말하는 고지(유형 ID REFUSAL-CASE-STATED, 2026-12-27 사용자 결정 — 같은 날의 이전 A-3과 a4b5410의 '한 문장만으로는 적합이 아님'을 대신한다).

원리: 선택 동의에서 '거부하셔도'·'동의하지 않으셔도'처럼 거부하는 경우를 직접 말하면서 불이익이나 서비스 제한이 없다고 밝히면, 거부할 수 있다는 사실을 알린 것이다.
거부권 문장이 따로 없어도 CMN-02-02 는 적합이고, 고지사항 누락을 보는 규칙(C1-01·C2-01·C3-01·C4-01)도 같은 문장을 거부권 고지로 인정한다.
반례: 거부하는 경우를 말하지 않은 '서비스 이용에 제한이 없습니다', 불이익만 적은 문구, 다른 것을 거부하는 말(수신거부, 쿠키 저장), 필수 동의(바꾸지 않음).
뒤에 실제 제한이 있으면 그 제한을 기존 기준대로 본다.
"""
from __future__ import annotations

import pytest

from app.services import review_scope
from pilot_screens import analyse, draw, finding, units
from test_bare_denied_restriction import CONSENT
from test_refusal_result_forms import BODY
from test_refusal_result_forms import judged as refusal_judged

NOTICE_RULE = {"C1-02": "C1-01", "C2-02": "C2-01", "C3-03": "C3-01", "C4-04": "C4-01"}


def both(rule: str, lines: list[str], tmp_path, monkeypatch, mark: str = "선택"):
    """(고지사항 누락을 보는 규칙, CMN-02-02, 거부 시 제한을 보는 규칙)의 판정."""
    title, body = CONSENT[rule]
    result = analyse(draw([(title.replace("선택", mark), {"box": "unchecked"}), *body, *lines]), tmp_path, monkeypatch)
    view, = units(result)
    return tuple(finding(result, view, name) for name in (NOTICE_RULE[rule], "CMN-02-02", rule))


STATED = {
    "harm": (["거부하셔도 불이익은 없습니다."], "refusal_no_disadvantage"),
    "harm_consent": (["동의를 거부하시더라도 어떠한 불이익도", "발생하지 않습니다."], "refusal_no_disadvantage"),
    "harm_not_agreeing": (["동의를 하지 않으셔도 불이익은 없습니다."], "refusal_no_disadvantage"),
    "harm_when": (["동의 거부 시 별도의 불이익은 없습니다."], "refusal_no_disadvantage"),
    "harm_by_refusal": (["동의 거부로 인한 불이익은 없습니다."], "refusal_no_disadvantage"),
    "limit": (["거부하셔도 서비스 이용에 제한이 없습니다."], "refusal_unrestricted"),
    "limit_consent": (["동의를 거부하셔도 서비스 이용에 제한이 없습니다."], "refusal_unrestricted"),
    "limit_not_agreeing": (["동의하지 않으셔도 회원가입과 상품 구매에 제한을 받지 않습니다."], "refusal_unrestricted"),
    "open": (["거부하신 경우에도 서비스를 이용하실 수 있습니다."], "refusal_service_open"),
    "open_join": (["동의하지 않으셔도 회원가입이 가능합니다."], "refusal_service_open"),
    "open_spaced": (["동의를 하지 않으셔도 서비스를 이용하실 수 있습니다."], "refusal_service_open"),
}


@pytest.mark.parametrize("rule", sorted(NOTICE_RULE))
@pytest.mark.parametrize("name", sorted(STATED))
def test_REFUSAL_CASE_STATED_is_a_refusal_notice_for_every_rule(name, rule, tmp_path, monkeypatch):
    lines, code = STATED[name]
    missing, notice, _ = both(rule, lines, tmp_path, monkeypatch)
    assert (notice["status"], notice["reason_codes"]) == ("conforming", [code]), (notice["status"], notice["reason"])
    assert "거부권" not in missing["reason"] and missing["status"] != "deficient", (missing["status"], missing["reason"])


def test_REFUSAL_CASE_STATED_reason_says_there_is_no_separate_sentence(tmp_path, monkeypatch):
    alone = refusal_judged("marketing", ["거부하셔도 불이익은 없습니다."], tmp_path, monkeypatch)[2]["reason"]
    written = refusal_judged("marketing", ["동의를 거부할 권리가 있으며, 거부하셔도 불이익은 없습니다."], tmp_path, monkeypatch)[2]["reason"]
    assert "거부권 문장은 따로 없으나" in alone and "거부권 문장은 따로 없으나" not in written, (alone, written)


NOT_STATED = {
    "no_refusal_limit": ["서비스 이용에 제한이 없습니다."],
    "no_refusal_harm": ["별도의 불이익은 없습니다."],
    "accordingly": ["이에 따른 불이익은 없습니다."],
    "unsubscribe": ["수신을 거부하셔도 불이익은 없습니다."],
    "cookie": ["쿠키 저장을 거부하셔도 서비스를 이용하실 수 있습니다."],
    "survey": ["설문에 참여하지 않으셔도 불이익은 없습니다."],
    "only_harm": ["거부 시 할인 혜택을 받으실 수 없습니다."],
    "partly": ["거부하셔도 일부 서비스 이용에는 제한이 없습니다."],
    "not_so": ["거부하셔도 불이익이 없는 것은 아닙니다."],
}


@pytest.mark.parametrize("rule", sorted(NOTICE_RULE))
@pytest.mark.parametrize("name", sorted(NOT_STATED))
def test_REFUSAL_CASE_STATED_counterexamples_are_still_missing_the_right(name, rule, tmp_path, monkeypatch):
    missing, notice, _ = both(rule, NOT_STATED[name], tmp_path, monkeypatch)
    assert notice["status"] == "deficient" and "거부권" in notice["reason"], (notice["status"], notice["reason"])
    assert missing["status"] == "deficient" and "거부권" in missing["reason"], (missing["status"], missing["reason"])


@pytest.mark.parametrize("rule", sorted(NOTICE_RULE))
@pytest.mark.parametrize("sentence", ["거부하셔도 불이익은 없습니다.", "거부하셔도 서비스 이용에 제한이 없습니다.", "거부하셔도 서비스를 이용하실 수 있습니다."])
def test_REFUSAL_CASE_STATED_later_limit_is_what_is_judged(sentence, rule, tmp_path, monkeypatch):
    missing, notice, _ = both(rule, [sentence, "다만 일부 서비스가 제한될 수 있습니다."], tmp_path, monkeypatch)
    assert (notice["status"], notice["reason_codes"], review_scope.not_checked(notice)) == ("needs_review", ["refusal_vague"], None), (notice["status"], notice["reason"])
    assert "거부권" not in missing["reason"], missing["reason"]
    _, _, limited = both(rule, [sentence, "단, 거부 시 회원가입이 제한됩니다."], tmp_path, monkeypatch)
    assert limited["status"] == "deficient" and "forbid" in limited["reason_codes"], (limited["status"], limited["reason"])


MANDATORY = {
    "harm": ("거부하셔도 불이익은 없습니다.", "deficient", "require_slots"),
    "harm_consent": ("동의를 거부하셔도 불이익은 없습니다.", "conforming", "refusal_no_disadvantage"),
    "limit": ("거부하셔도 서비스 이용에 제한이 없습니다.", "deficient", "require_slots"),
    "limit_consent": ("동의를 거부하셔도 서비스 이용에 제한이 없습니다.", "needs_review", "pass_default"),
    "open": ("거부하셔도 서비스를 이용하실 수 있습니다.", "deficient", "require_slots"),
    "open_consent": ("동의를 거부하셔도 서비스를 이용하실 수 있습니다.", "conforming", "refusal_service_open"),
}


@pytest.mark.parametrize("name", sorted(MANDATORY))
def test_REFUSAL_CASE_STATED_mandatory_consent_is_unchanged(name, tmp_path, monkeypatch):
    sentence, status, code = MANDATORY[name]
    found = refusal_judged("provision", [sentence], tmp_path, monkeypatch, "필수")[2]
    assert found["status"] == status and code in found["reason_codes"] and "따로 없으나" not in found["reason"], (found["status"], found["reason_codes"], found["reason"])


def test_REFUSAL_CASE_STATED_shared_notice_applies_to_the_optional_consent_only(tmp_path, monkeypatch):
    """문서 맨 아래의 공통 고지도 같다. 함께 있는 필수 동의는 바뀌지 않는다."""
    rows = [(BODY["provision"][0].replace("선택", "필수"), {"box": "unchecked", "line": True, "gap": 20}), *BODY["provision"][1],
            (BODY["marketing"][0], {"box": "unchecked", "line": True, "gap": 20}), *BODY["marketing"][1], "위 각 동의에 대해 거부하셔도 불이익은 없습니다."]
    result = analyse(draw(rows), tmp_path, monkeypatch)
    assert [(view.type, finding(result, view, "CMN-02-02")["status"]) for view in units(result)] == [("B", "deficient"), ("C", "conforming")]


SHORT = {
    "case_noun": ["미동의 시에도 서비스 이용은 가능합니다."],
    "case_noun_open": ["미동의 시에도 회원가입을 하실 수 있습니다."],
    "after_benefit": ["동의하시면 강연 할인 정보를 받아보실 수 있으며,", "미동의 시에도 서비스 이용에는 제한이 없습니다."],
    "not_agreeing": ["동의를 하지 않으셔도 불이익은 없습니다."],
    "refusing": ["거부하셔도 서비스를 이용하실 수 있습니다."],
}


@pytest.mark.parametrize("mark", ["", " >"])
@pytest.mark.parametrize("name", sorted(SHORT))
def test_REFUSAL_CASE_STATED_short_consent_is_judged_on_the_sentence_it_shows(name, mark, tmp_path, monkeypatch):
    """고지 칸이 하나도 없는 짧은 동의나 목록 줄이라도, 고지가 그 자리에 적혀 있으면 그 문장으로 판정한다. 상세 화면에 있는 것으로 넘기지 않는다."""
    result = analyse(draw([("[선택] 강연 소식 마케팅 정보 수신 동의" + mark, {"box": "unchecked"}), *SHORT[name]]), tmp_path, monkeypatch)
    view, = units(result)
    found = finding(result, view, "CMN-02-02")
    assert found["status"] == "conforming" and review_scope.not_checked(found) is None, (found["status"], found["reason_codes"])


@pytest.mark.parametrize("lines", [[], ["강연 할인 정보를 보내 드립니다."]], ids=["title", "other"])
def test_REFUSAL_CASE_STATED_list_line_without_the_notice_stays_on_the_detail_screen(lines, tmp_path, monkeypatch):
    result = analyse(draw([("[선택] 강연 소식 마케팅 정보 수신 동의 >", {"box": "unchecked"}), *lines]), tmp_path, monkeypatch)
    found = finding(result, units(result)[0], "CMN-02-02")
    assert found["status"] == "needs_review" and review_scope.not_checked(found) == "detail_screen", (found["status"], found["reason_codes"])
