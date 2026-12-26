"""괄호 설명이 다음 줄까지 이어지는 팝업 제목(유형 ID POPUP-TITLE-NOTE, 2026-12-27 사용자 지시 B-2).

원리: '야간 광고성 정보 수신 동의 (밤 9시 ~' / '익일 오전 8시)'처럼 제목 뒤의 괄호 설명이 줄 끝에서 갈려도 자기 제목으로 시작하는 팝업이다. 닫기 단추가 괄호가 열린
첫 줄 끝에 붙어 읽혀도 같다. 앞 장과 잇지 않고 '이어진 화면인지 확인' 안내도 내지 않는다(POPUP-OWN-TITLE 과 같다).
반례: 괄호 앞이 제목이 아닌 줄, 괄호가 끝내 닫히지 않는 줄, 닫힌 뒤에 다른 말이 이어지는 문장은 자기 제목이 아니다.
"""
from __future__ import annotations

import pytest

from pilot_screens import units
from test_popup_own_title import join_of, row, with_close

POPUPS = {
    "note_glued_close": [row("야간 광고성 정보 수신 동의 (밤×"), row("9시~익일 오전 8시)")],
    "note_two_lines": [row("야간 광고성 정보 수신 동의 (밤 9시 ~"), row("익일 오전 8시)")],
    "note_close_beside": [*with_close("야간 강연 알림 광고 수신 동의(21시부터"), row("다음 날 8시까지)")],
    "note_whole_line": [row("강연회 소식 수신 동의"), row("(문자, 이메일, 앱 알림)")],
    "note_one_line": [row("야간 광고성 정보 수신 동의 (밤 9시 ~ 익일 오전 8시) ×")],
    "note_three_lines": [row("강연회 소식 안내를 위한 개인정보"), row("수집·이용 동의 (강연 신청자와"), row("동반인)")],
    "note_notice": [row("강연 신청 개인정보 처리 안내 (2026년 ×"), row("가을 강연)")],
    "note_centered": [row("야간 광고성 정보 수신 동의 (밤", x=360), row("9시 ~ 익일 오전 8시)", x=400)],
}


@pytest.mark.parametrize("name", sorted(POPUPS))
def test_POPUP_TITLE_NOTE_is_a_separate_screen(name, tmp_path, monkeypatch):
    result, join = join_of(POPUPS[name], tmp_path, monkeypatch)
    assert join == "separate"
    assert {region["page_index"] for region in units(result)[0].texts} == {0}
    assert not [notice for notice in result.get("notices", []) if notice["code"] == "page_join_unconfirmed"]


CONTINUED = {
    "not_a_title": [row("강연 장소와 시간 (본관 2층"), row("대강당)")],
    "never_closed": [row("강연회 소식 수신 (문자로"), row("받는 분에 한합니다")],
    "sentence_after": [row("강연회 소식 수신 동의 (선택"), row("항목)를 하지 않으셔도 됩니다.")],
    "label": [row("보유 및 이용 기간 (동의일"), row("기준)")],
    "refers_above": [row("위 동의 (밤 9시 ~"), row("익일 오전 8시)")],
}


@pytest.mark.parametrize("name", sorted(CONTINUED))
def test_POPUP_TITLE_NOTE_counterexamples_continue(name, tmp_path, monkeypatch):
    assert join_of(CONTINUED[name], tmp_path, monkeypatch)[1] == "continued"
