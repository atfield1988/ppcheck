"""매체 이름이 둘 이상이거나 괄호가 붙은 매체별 항목(유형 ID MEDIA-CHILD-LISTED, 2026-12-27 사용자 지시 B-1).

원리: 수신 동의 줄 아래에 들여 쓴 줄이 매체 이름으로만 되어 있으면, 매체를 둘 이상 묶어 적었거나 괄호 안에 매체를 더 적었어도 그 수신 동의의 매체별 선택이다
(MEDIA-CHILD-NAMED 와 같다). 그 줄에서 멈추지 않으므로 뒤에 이어지는 매체 항목도 함께 묶인다.
반례: 매체 이름에 다른 말이 섞인 줄(계정 연동, 인증번호, 제3자 제공)은 따로 받는 동의다.
"""
from __future__ import annotations

import pytest

from pilot_screens import analyse, draw, finding, units
from test_media_children_named import PARENTS, TERMS, child

LISTED = {
    "names_and_note": "[선택]SMS,SNS(카카오톡)수신 동의",
    "note_kinds": "[선택] 문자(SMS, LMS) 수신 동의",
    "note_and_more": "[선택] SNS(카카오톡 등) 수신",
    "joined_and": "이메일 및 우편 수신 동의 (선택)",
    "joined_or": "(선택) 전화 또는 문자메시지 수신 동의",
    "two_notes": "[선택] 카카오톡(알림톡)/앱 푸시(PUSH)",
    "plain": "SMS, SNS",
}
BUNDLED = {"joined_or", "two_notes"}


@pytest.mark.parametrize("parent", sorted(PARENTS))
@pytest.mark.parametrize("name", sorted(LISTED))
def test_MEDIA_CHILD_LISTED_belongs_to_the_reception_consent(name, parent, tmp_path, monkeypatch):
    rows = [TERMS, (PARENTS[parent], {"box": "unchecked"}), child("[선택] 이메일 수신 동의"), child(LISTED[name]), child("[선택] 앱 푸시 수신 동의")]
    result = analyse(draw(rows), tmp_path, monkeypatch)
    view, = units(result)
    assert len(view.texts) == 4 and len(view.controls) == 4, [text["text"] for text in view.texts]
    assert finding(result, view, "C5-02")["status"] == "conforming", finding(result, view, "C5-02")["reason"]
    # 전화와 문자처럼 다른 매체를 한 항목으로 묶은 줄은 기존 기준대로 매체별 선택 권고가 남는다(CONSENT-COVER)
    selection = finding(result, view, "C5-03")
    assert (selection["status"], selection["reason_codes"]) == (("needs_review", ["multi_media"]) if name in BUNDLED else ("conforming", selection["reason_codes"])), selection["reason"]


def test_MEDIA_CHILD_LISTED_next_consent_stays_separate(tmp_path, monkeypatch):
    """매체 항목 다음의 야간 수신 동의(들여 쓰지 않음)는 따로 받는 동의다."""
    rows = [TERMS, (PARENTS["title"], {"box": "unchecked"}), child(LISTED["names_and_note"]), child("[선택] 앱 푸시 수신 동의"), ("[선택] 야간 광고성 정보 수신 동의", {"box": "unchecked"})]
    assert [len(view.texts) for view in units(analyse(draw(rows), tmp_path, monkeypatch))] == [3, 1]


@pytest.mark.parametrize("line", ["[선택] SNS 계정 연동 동의", "[선택] SMS 인증번호 수신 동의", "[선택] 문자 및 제3자 제공 동의", "[선택] SNS(카카오톡) 친구 추가 동의"])
def test_MEDIA_CHILD_LISTED_counterexamples_stay_separate(line, tmp_path, monkeypatch):
    rows = [TERMS, (PARENTS["title"], {"box": "unchecked"}), child("[선택] 이메일 수신 동의"), child(line)]
    assert [view.header_text for view in units(analyse(draw(rows), tmp_path, monkeypatch))] == [PARENTS["title"], line]


def test_MEDIA_CHILD_LISTED_counterexample_parent_without_ad_word(tmp_path, monkeypatch):
    rows = [TERMS, ("[선택] 혜택 소식 수신 동의", {"box": "unchecked"}), child(LISTED["names_and_note"])]
    result = analyse(draw(rows), tmp_path, monkeypatch)
    view = next(view for view in units(result) if "혜택 소식" in view.header_text)
    assert finding(result, view, "C5-02")["status"] in ("violation", "deficient")
