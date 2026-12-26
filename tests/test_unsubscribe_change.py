"""수신 여부를 바꾸는 방법도 수신거부 방법이다(유형 ID UNSUB-CHANGE, 2026-12-26 사용자 지시 시범 적용 B-4).

원리: '광고성 정보 수신의 변경은 고객센터·수신설정에서'처럼 수신을 바꾸거나 해제하는 길을 적었으면 수신거부·철회 방법을 알린 것이다(C5-05). '거부'라는 낱말이 없어도 같다.
그 길에 로그인이 필요하면 확인필요와 그 사유다(R2-c 기준 2). 같은 문장이면 로그인이 다른 줄에 있어도 같다.
반례: 바꿀 수 있다는 사실만 적음, 회원정보·수신 번호의 변경은 수신거부 방법이 아니다.
"""
from __future__ import annotations

import pytest

from pilot_screens import analyse, draw, finding, units

BODY = ["수집 목적: 새 강좌 홍보와 행사 안내", "수집 항목: 이름, 연락처", "보유 기간: 동의 철회 시까지", "동의를 거부할 권리가 있으며, 거부 시 할인 광고를 받으실 수 없습니다."]
METHOD = {
    "change": ["광고성정보수신의 변경은 고객센터·수신설정에서 하실 수 있습니다."],
    "split": ["광고성 정보 수신 여부의 변경은 고객센터,", "수신설정에서 가능합니다."],
    "release": ["알림 설정에서 광고 수신을 해제하실 수 있습니다."],
    "switch_off": ["앱 하단의 수신 설정 버튼을 눌러 언제든지 수신을 중단하실 수 있습니다."],
}
LOGIN = {
    "same_line": ["수신 동의 변경은 로그인 후 마이페이지에서 하실 수 있습니다."],
    "split": ["수신 동의 변경은 홈페이지에 로그인 후", "고객센터 메뉴에서 하실 수 있습니다."],
    "login_first": ["로그인하신 뒤 고객센터 화면에서", "광고 수신을 해제하실 수 있습니다."],
    "identity": ["광고 수신의 해제는 본인인증을 거쳐", "고객센터에서 하실 수 있습니다."],
}
NONE = {
    "fact": ["광고 수신은 언제든지 변경하실 수 있습니다."],
    "member_info": ["회원정보 변경은 고객센터에서 하실 수 있습니다."],
    "number": ["수신 번호가 바뀌면 고객센터에서 변경하실 수 있습니다."],
}


def judged(lines, tmp_path, monkeypatch):
    result = analyse(draw([("[선택] 마케팅 활용 및 광고성 정보 수신 동의", {"box": "unchecked"}), *BODY, *lines]), tmp_path, monkeypatch)
    view, = units(result)
    return finding(result, view, "C5-05")


@pytest.mark.parametrize("name", sorted(METHOD))
def test_UNSUB_CHANGE_is_a_method(name, tmp_path, monkeypatch):
    found = judged(METHOD[name], tmp_path, monkeypatch)
    assert found["status"] == "conforming", found["reason"]


@pytest.mark.parametrize("name", sorted(LOGIN))
def test_UNSUB_CHANGE_behind_a_login_needs_review(name, tmp_path, monkeypatch):
    found = judged(LOGIN[name], tmp_path, monkeypatch)
    assert found["status"] == "needs_review" and "복잡한 절차" in found["reason"] and any(word in found["reason"].split("복잡한 절차(")[1].split(")")[0] for word in ("로그인", "본인인증")), found["reason"]


@pytest.mark.parametrize("name", sorted(NONE))
def test_UNSUB_CHANGE_counterexamples_have_no_method(name, tmp_path, monkeypatch):
    found = judged(NONE[name], tmp_path, monkeypatch)
    assert found["status"] == "needs_review" and "화면에 없습니다" in found["reason"], found["reason"]
