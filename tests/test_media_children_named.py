"""'광고'가 적힌 수신 동의 아래에 들여 쓴 매체별 항목(유형 ID MEDIA-CHILD-NAMED, 2026-12-26 사용자 지시 시범 적용 A-4).

원리: 수신 동의 줄 아래에 들여 쓴 줄이 매체 이름에 '[선택]' 표지나 '수신 동의'만 붙은 것이면 따로 받는 동의가 아니라 그 수신 동의의 매체별 선택이다
(2026-12-21 결정 'CHECK-ICON-MEDIA-CHILD'의 하위 줄과 같다). 그래서 부모 동의의 블록에 속하고, '광고' 표시는 부모 줄에서 보며(C5-02 적합), 매체별 선택이 있는 것이다
(C5-03 적합). 문서 유형을 고르지 않아도 광고 수신 영역이다.
반례: 부모 줄에도 '광고'가 없으면 기존대로 C5-02 지적이다. 부모와 같은 자리에서 시작하는 '이메일 수신 동의', 부모 없는 매체 동의, 매체 이름이 아닌 줄은 각각의 동의다.
"""
from __future__ import annotations

import pytest

from pilot_screens import analyse, draw, finding, units

TERMS = ("[필수] 도서관 이용약관 동의", {"box": "unchecked"})


def child(text, x=130):
    return (text, {"box": "unchecked", "x": x})


CHILDREN = {
    "tagged": ["[선택] 이메일", "[선택] SMS", "[선택] 앱 푸시"],
    "tagged_receive": ["(선택) 문자 수신", "(선택) 이메일 수신", "(선택) 앱 알림 수신"],
    "named_consent": ["이메일 수신 동의", "SMS 수신 동의", "앱 푸시 수신 동의"],
    "tag_after": ["전화 수신 동의 (선택)", "문자메시지 수신 동의 (선택)"],
}
PARENTS = {"title": "[선택] 광고성 정보 수신 동의", "sentence": "[선택] 도서관 행사 광고 수신에 동의합니다.", "all": "광고성 정보 수신 전체 동의 (선택)"}


@pytest.mark.parametrize("parent", sorted(PARENTS))
@pytest.mark.parametrize("name", sorted(CHILDREN))
def test_MEDIA_CHILD_NAMED_belongs_to_the_reception_consent(name, parent, tmp_path, monkeypatch):
    rows = [TERMS, (PARENTS[parent], {"box": "unchecked"}), *(child(text) for text in CHILDREN[name])]
    result = analyse(draw(rows), tmp_path, monkeypatch)
    view, = units(result)
    assert view.type == "C" and view.areas == ["marketing"] and len(view.texts) == len(CHILDREN[name]) + 1
    assert finding(result, view, "C5-02")["status"] == "conforming", finding(result, view, "C5-02")["reason"]
    assert finding(result, view, "C5-03")["status"] == "conforming", finding(result, view, "C5-03")["reason"]
    assert not [other.header_text for other in result["blocks"] if other.is_master]


def test_MEDIA_CHILD_NAMED_parent_without_a_checkbox(tmp_path, monkeypatch):
    rows = [TERMS, ("[선택] 광고성 정보 수신 동의", {"x": 46}), child("이메일 수신 동의", 86), child("SMS 수신 동의", 86)]
    result = analyse(draw(rows), tmp_path, monkeypatch)
    view, = units(result)
    assert len(view.controls) == 2 and finding(result, view, "C5-02")["status"] == "conforming" and finding(result, view, "C5-03")["status"] == "conforming"


@pytest.mark.parametrize("name", ["tagged", "named_consent"])
def test_MEDIA_CHILD_NAMED_counterexample_parent_without_ad_word(name, tmp_path, monkeypatch):
    rows = [TERMS, ("[선택] 혜택 소식 수신 동의", {"box": "unchecked"}), *(child(text) for text in CHILDREN[name])]
    result = analyse(draw(rows), tmp_path, monkeypatch)
    view = next(view for view in units(result) if "혜택 소식" in view.header_text)
    assert finding(result, view, "C5-02")["status"] in ("violation", "deficient")


SEPARATE = {
    "same_indent": [("[선택] 광고성 정보 수신 동의", {"box": "unchecked"}), child("[선택] 이메일 수신 동의", 86), child("[선택] SMS 수신 동의", 86)],
    "no_parent": [child("[선택] 이메일 수신 동의", 86), child("[선택] SMS 수신 동의", 86)],
    "not_media": [("[선택] 광고성 정보 수신 동의", {"box": "unchecked"}), child("[선택] 생일 축하 선물 받기"), child("[선택] 야간 광고 수신 동의")],
}


@pytest.mark.parametrize("name", sorted(SEPARATE))
def test_MEDIA_CHILD_NAMED_counterexamples_stay_separate(name, tmp_path, monkeypatch):
    result = analyse(draw([TERMS, *SEPARATE[name]]), tmp_path, monkeypatch)
    assert [view.header_text for view in units(result)] == [row[0] for row in SEPARATE[name]]
