"""거부해도 괜찮다는 고지 뒤에 덧붙인 제한(유형 ID REFUSAL-NEXT-LINE, 2026-12-27 사용자 지시).

원리: '거부하셔도 서비스를 이용하실 수 있습니다'와 '불이익은 발생하지 않습니다'도 '제한이 없습니다'(REFUSAL-UNRESTRICTED)와 같게, 고지가 있는 줄에서 끝내지 않고
그 뒤까지 읽는다(CMN-02-02). 뒤에 제한이 있으면 같은 줄이든 다음 줄이든 적합이 아니라 그 제한을 기존 기준으로 판정하고, 확인필요로 보인다('점검 안 함'이 아니다).
반례: 뒤의 줄이 제한이 아님, 뒤의 불이익이 그 동의의 기능뿐, 필수 동의의 구체적인 불이익.
"""
from __future__ import annotations

import pytest

from app.services import review_scope
from pilot_screens import analyse, draw, finding, units
from test_refusal_result_forms import BODY, judged

NOTICE = {
    "open_service": "동의를 거부할 권리가 있으며, 거부하셔도 서비스를 이용하실 수 있습니다.",
    "open_join": "동의를 거부하실 수 있으며, 거부하시더라도 회원가입이 가능합니다.",
    "open_buy": "동의를 거부하실 수 있습니다. 동의하지 않으셔도 상품 구매를 하실 수 있습니다.",
    "none_accordingly": "동의를 거부할 권리가 있으며, 이에 따른 불이익은 발생하지 않습니다.",
    "none_bare": "귀하는 동의를 거부할 권리가 있으며 별도의 불이익은 없습니다.",
    "none_refusing": "동의를 거부하실 수 있습니다. 거부하시더라도 서비스 이용에 대한 불이익은 받지 않습니다.",
}
LIMIT = {
    "part": ("다만 일부 서비스가 제한될 수 있습니다.", "refusal_vague"),
    "part_hard": ("일부 기능 이용이 어려울 수 있습니다.", "refusal_vague"),
    "part_refusing": ("단, 거부 시 일부 서비스 이용이 제한됩니다.", "refusal_vague"),
    "locker": ("단, 사물함 이용은 제한됩니다.", "refusal_other_category"),
    "locker_refusing": ("하지만 거부 시 사물함을 이용하실 수 없습니다.", "refusal_other_category"),
}


@pytest.mark.parametrize("same_line", [False, True], ids=["next_line", "same_line"])
@pytest.mark.parametrize("limit", sorted(LIMIT))
@pytest.mark.parametrize("name", sorted(NOTICE))
def test_REFUSAL_NEXT_LINE_limit_is_what_is_judged(name, limit, same_line, tmp_path, monkeypatch):
    text, code = LIMIT[limit]
    lines = [f"{NOTICE[name]} {text}"] if same_line else [NOTICE[name], text]
    found = judged("marketing", lines, tmp_path, monkeypatch)[2]
    assert (found["status"], found["reason_codes"]) == ("needs_review", [code]), found["reason"]
    assert review_scope.not_checked(found) is None


@pytest.mark.parametrize("kind", ["general", "provision"])
@pytest.mark.parametrize("name", ["open_service", "none_accordingly"])
def test_REFUSAL_NEXT_LINE_in_other_consents(name, kind, tmp_path, monkeypatch):
    found = judged(kind, [NOTICE[name], LIMIT["part"][0]], tmp_path, monkeypatch)[2]
    assert found["reason_codes"] == ["refusal_vague"] and review_scope.not_checked(found) is None, found["reason"]


ONE_SENTENCE = {
    "but": "동의를 거부할 권리가 있으며, 거부하셔도 서비스를 이용하실 수 있으나, 일부 서비스는 제한될 수 있습니다.",
    "but_polite": "동의를 거부할 권리가 있으며, 거부하셔도 서비스를 이용하실 수 있습니다만, 일부 서비스는 제한될 수 있습니다.",
    "but_possible": "동의를 거부하실 수 있으며, 거부하시더라도 회원가입은 가능하지만 일부 서비스는 제한될 수 있습니다.",
    "but_none": "동의를 거부할 권리가 있으며, 이에 따른 불이익은 발생하지 않으나 일부 서비스는 제한될 수 있습니다.",
}


@pytest.mark.parametrize("name", sorted(ONE_SENTENCE))
def test_REFUSAL_NEXT_LINE_limit_in_the_same_sentence(name, tmp_path, monkeypatch):
    found = judged("marketing", [ONE_SENTENCE[name]], tmp_path, monkeypatch)[2]
    assert found["reason_codes"] == ["refusal_vague"] and "'일부 서비스는 제한될 수 있습니다'" in found["reason"], (found["reason_codes"], found["reason"])


@pytest.mark.parametrize("name", ["open_service", "none_accordingly"])
def test_REFUSAL_NEXT_LINE_after_an_unrelated_line(name, tmp_path, monkeypatch):
    lines = [NOTICE[name], "동의는 언제든지 철회하실 수 있습니다.", "단, 거부하시는 경우 사물함을 이용하실 수 없습니다."]
    found = judged("marketing", lines, tmp_path, monkeypatch)[2]
    assert found["reason_codes"] == ["refusal_other_category"], found["reason"]


@pytest.mark.parametrize("last, status", [([], "conforming"), (["다만 일부 서비스가 제한될 수 있습니다."], "needs_review")], ids=["alone", "then_part"])
@pytest.mark.parametrize("notice", ["위 동의를 거부할 권리가 있으며, 거부하셔도 서비스를 이용하실 수 있습니다.", "위 동의를 거부할 권리가 있으며, 이에 따른 불이익은 발생하지 않습니다."], ids=["open", "none"])
def test_REFUSAL_NEXT_LINE_shared_notice_at_the_bottom(notice, last, status, tmp_path, monkeypatch):
    rows = [row for kind in ("general", "marketing") for row in ((BODY[kind][0], {"box": "unchecked", "line": True, "gap": 20}), *BODY[kind][1])]
    result = analyse(draw([*rows, notice, *last]), tmp_path, monkeypatch)
    views = units(result)
    assert len(views) == 2 and [finding(result, view, "CMN-02-02")["status"] for view in views] == [status, status]


@pytest.mark.parametrize("after", ["자세한 내용은 개인정보처리방침을 참고해 주세요", "위 내용을 확인하였으며 동의합니다.", "동의하지 않습니다", "문의: 고객센터", "동의는 언제든지 철회하실 수 있습니다."])
@pytest.mark.parametrize("name", sorted(NOTICE))
def test_REFUSAL_NEXT_LINE_unrelated_line_stays_conforming(name, after, tmp_path, monkeypatch):
    found = judged("marketing", [NOTICE[name], after], tmp_path, monkeypatch)[2]
    assert found["status"] == "conforming" and found["reason_codes"][0] in ("refusal_service_open", "refusal_no_disadvantage"), found["reason"]


@pytest.mark.parametrize("name", ["open_service", "none_accordingly"])
def test_REFUSAL_NEXT_LINE_limited_to_the_consent_stays_conforming(name, tmp_path, monkeypatch):
    found = judged("marketing", [NOTICE[name], "다만 할인 광고를 받으실 수 없습니다."], tmp_path, monkeypatch)[2]
    assert found["status"] == "conforming" and "한정된 불이익" in found["reason"], found["reason"]


@pytest.mark.parametrize("limit, code", [("다만 일부 서비스가 제한될 수 있습니다.", "refusal_vague"), ("다만 전시 관람권을 받으실 수 없습니다.", "refusal_concrete")], ids=["vague", "concrete"])
@pytest.mark.parametrize("name", ["open_service", "none_accordingly"])
def test_REFUSAL_NEXT_LINE_mandatory_consent_uses_its_own_criteria(name, limit, code, tmp_path, monkeypatch):
    found = judged("provision", [NOTICE[name], limit], tmp_path, monkeypatch, mark="필수")[2]
    assert found["reason_codes"] == [code], found["reason"]
