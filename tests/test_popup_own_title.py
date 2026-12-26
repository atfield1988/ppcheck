"""자기 제목으로 시작하는 팝업은 앞 장의 이어진 화면이 아니다(유형 ID POPUP-OWN-TITLE, 2026-12-26 사용자 지시 시범 적용 B-6).

원리: 겹치지 않은 다음 장이 자기 동의·안내 제목으로 시작하면 별도 화면이다(PAGE-JOIN). 팝업 제목에는 닫기 단추(×·X·닫기)가 같은 줄에 있거나 글자에 붙어 읽히고,
제목이 가운데에 있거나 두 줄로 갈리기도 한다. 닫기 단추는 제목의 글이 아니므로 떼고 본다.
반례: 제목 없이 고지 칸으로 시작하는 장은 닫기 단추가 있어도 이어진 화면이다.
"""
from __future__ import annotations

import pytest

from pilot_screens import analyse, draw, units

FIRST = [("[선택] 도서 추천 정보 수집·이용 동의", {"box": "unchecked"}), "수집 목적: 추천 도서 목록 작성", "수집 항목: 이름, 관심 분야"]
FIELDS = ["수집 목적: 강연 소식 안내", "수집 항목: 이름, 연락처", "보유 기간: 동의일로부터 1년", "동의를 거부하실 수 있으며, 거부하셔도 불이익이 없습니다."]


def row(text, **style):
    return (text, style)


def with_close(text, close="×", at=900, **style):
    """제목과 같은 줄 오른쪽 끝의 닫기 단추. 두 줄 제목이면 첫 줄에 있다."""
    return [row(text, **style), row(close, x=at, gap=-41)]


POPUPS = {
    "glued": [row("강연회 소식 안내를 위한 개인정보 수집·이용 동의 ×")],
    "glued_x": [row("강연회 소식 수신 동의 X")],
    "glued_notice": [row("강연 신청 개인정보 처리 안내✕")],
    "beside": with_close("강연회 소식 안내를 위한 개인정보 수집·이용 동의"),
    "beside_letter": with_close("강연회 소식 수신 동의", "X"),
    "beside_word": with_close("강연회 참가 개인정보 수집·이용 동의서", "닫기"),
    "close_first": [row("×", x=900), row("강연회 소식 안내를 위한 개인정보 수집·이용 동의")],
    "centered": [row("강연회 소식 수신 동의", x=390)],
    "two_lines": [row("강연회 소식 안내를 위한 개인정보"), row("수집·이용 동의")],
    "two_lines_close": [*with_close("강연회 소식 안내를 위한 개인정보"), row("수집·이용 동의")],
    "two_lines_glued": [row("강연회 소식 안내를 위한 개인정보 ×"), row("수집·이용 동의")],
    "two_lines_centered": [row("강연회 소식 안내를 위한", x=360), row("개인정보 수집·이용 동의", x=360)],
}


def join_of(second, tmp_path, monkeypatch):
    result = analyse([draw(FIRST), draw([*second, *FIELDS])], tmp_path, monkeypatch)
    return result, result["pages"][1].get("join")


@pytest.mark.parametrize("name", sorted(POPUPS))
def test_POPUP_OWN_TITLE_is_a_separate_screen(name, tmp_path, monkeypatch):
    result, join = join_of(POPUPS[name], tmp_path, monkeypatch)
    assert join == "separate"
    first = units(result)[0]
    assert {region["page_index"] for region in first.texts} == {0}
    assert not [notice for notice in result.get("notices", []) if notice["code"] == "page_join_unconfirmed"]


CONTINUED = {
    "close_only": [row("×", x=900)],
    "close_word": [row("닫기", x=900)],
    "bare_statement": [row("위 내용에 동의합니다 ×")],
    "centered_button": [row("확인 및 동의", x=420)],
    "value_cell": [row("강연회 소식 수신 동의", x=640)],
    "label": [row("보유 및 이용 기간 ×"), row("동의일로부터 1년")],
}


@pytest.mark.parametrize("name", sorted(CONTINUED))
def test_POPUP_OWN_TITLE_counterexamples_continue(name, tmp_path, monkeypatch):
    assert join_of(CONTINUED[name], tmp_path, monkeypatch)[1] == "continued"
