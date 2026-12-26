"""거부해도 괜찮다는 고지만 있고 거부권 문장이 따로 없는 동의(유형 ID REFUSAL-RIGHT-MISSING, 2026-12-27 사용자 결정 A-3).

원리: '동의를 거부하셔도 불이익은 없습니다'만으로는 동의를 거부할 수 있다는 것을 직접 적은 것이 아니다. '…서비스 이용에 제한이 없습니다'와 '…서비스를 이용하실 수 있습니다'도 같다.
CMN-02-02 는 세 문구 모두 적합이 아니라 확인필요이고 '점검 안 함'으로 숨기지 않는다.
반례: 거부할 수 있다는 문장이 고지 앞이나 뒤에 따로 있으면 적합 그대로다. '동의는 선택이며 거부하셔도 …', '동의하지 않으셔도 됩니다'도 거부할 수 있다는 말이다(2026-12-24 묶음 7 B-2).
"""
from __future__ import annotations

import pytest

from app.services import html_review, review_scope
from pilot_screens import analyse, draw, finding, units
from test_refusal_result_forms import BODY, judged

ALONE = {
    "no_disadvantage": ["동의를 거부하셔도 불이익은 없습니다."],
    "not_arising": ["동의를 거부하시더라도 어떠한 불이익도", "발생하지 않습니다."],
    "by_refusal": ["동의 거부로 인한 불이익은 없습니다. 동의를 거부하셔도 서비스 이용에 제한이 없습니다."],
    "unrestricted": ["동의를 거부하셔도 서비스 이용에 제한이 없습니다."],
    "not_limited": ["동의를 거부하신 경우에도 회원가입과 상품 구매에 제한을 받지 않습니다."],
    "not_agreeing": ["동의하지 않으셔도 서비스 이용에 제한이 없습니다."],
    "open": ["동의를 거부하셔도 서비스를 이용하실 수 있습니다."],
    "open_join": ["동의하지 않으셔도 회원가입이 가능합니다."],
}


@pytest.mark.parametrize("mark", ["선택", "필수"])
@pytest.mark.parametrize("kind", ["marketing", "provision"])
@pytest.mark.parametrize("name", sorted(ALONE))
def test_REFUSAL_RIGHT_MISSING_is_to_be_checked(name, kind, mark, tmp_path, monkeypatch):
    found = judged(kind, ALONE[name], tmp_path, monkeypatch, mark)[2]
    assert (found["status"], found["reason_codes"]) == ("needs_review", ["refusal_right_missing"]), (found["status"], found["reason"])
    assert review_scope.not_checked(found) is None and "거부할 수 있다는 문장" in found["reason"] and any("거부할 수 있다" in item for item in review_scope.look_at(found))


WRITTEN = {
    "before": (["동의를 거부할 권리가 있으며, 거부하셔도 불이익은 없습니다."], "refusal_no_disadvantage"),
    "before_line": (["동의를 거부하실 수 있습니다.", "동의를 거부하셔도 서비스 이용에 제한이 없습니다."], "refusal_unrestricted"),
    "after": (["동의를 거부하셔도 서비스 이용에 제한이 없습니다. 귀하는 동의를 거부할 권리가 있습니다."], "refusal_unrestricted"),
    "after_line": (["동의를 거부하셔도 서비스를 이용하실 수 있습니다.", "귀하는 동의하지 않을 권리가 있습니다."], "refusal_service_open"),
    "named": (["귀하에게는 동의 거부권이 있으며, 동의를 거부하셔도 불이익은 없습니다."], "refusal_no_disadvantage"),
    "choice": (["동의는 선택이며 동의를 거부하셔도 불이익은 없습니다."], "refusal_no_disadvantage"),
    "choice_unrestricted": (["이 동의는 선택 사항이며 거부하셔도 서비스 이용에 제한이 없습니다."], "refusal_unrestricted"),
    "may_not": (["동의하지 않으셔도 됩니다. 이에 따른 불이익은 없습니다."], "refusal_no_disadvantage"),
}


@pytest.mark.parametrize("kind", ["marketing", "provision"])
@pytest.mark.parametrize("name", sorted(WRITTEN))
def test_REFUSAL_RIGHT_MISSING_written_right_stays_conforming(name, kind, tmp_path, monkeypatch):
    lines, code = WRITTEN[name]
    found = judged(kind, lines, tmp_path, monkeypatch)[2]
    assert (found["status"], found["reason_codes"]) == ("conforming", [code]), (found["status"], found["reason"])


def test_REFUSAL_RIGHT_MISSING_later_limit_is_judged_first(tmp_path, monkeypatch):
    """뒤에 실제 제한이 있으면 기존 기준대로 그 제한을 본다."""
    for sentence in ("동의를 거부하셔도 불이익은 없습니다.", "동의를 거부하셔도 서비스 이용에 제한이 없습니다."):
        found = judged("marketing", [sentence, "다만 일부 서비스가 제한될 수 있습니다."], tmp_path, monkeypatch)[2]
        assert (found["status"], found["reason_codes"]) == ("needs_review", ["refusal_vague"]), (found["status"], found["reason"])


def test_REFUSAL_RIGHT_MISSING_no_notice_at_all_is_still_deficient(tmp_path, monkeypatch):
    assert judged("marketing", ["문의: 고객센터"], tmp_path, monkeypatch)[2]["status"] == "deficient"


def test_REFUSAL_RIGHT_MISSING_shared_notice_at_the_bottom(tmp_path, monkeypatch):
    rows = [row for kind in ("general", "marketing") for row in ((BODY[kind][0], {"box": "unchecked", "line": True, "gap": 20}), *BODY[kind][1])]
    result = analyse(draw([*rows, "위 동의를 거부하셔도 불이익은 없습니다."]), tmp_path, monkeypatch)
    codes = [finding(result, view, "CMN-02-02")["reason_codes"] for view in units(result)]
    assert codes == [["refusal_right_missing"]] * 2, codes


def test_REFUSAL_RIGHT_MISSING_belongs_to_the_refusal_field():
    assert html_review.CODE_SLOTS["refusal_right_missing"] == html_review.REFUSALS
