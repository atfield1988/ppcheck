"""이름이 같고 (필수)/(선택)만 다른 두 동의(유형 ID SAME-NAME-CHOICE, 2026-12-26 사용자 지시 시범 적용 B-1).

원리: 같은 제목이 다시 나올 때 앞 제목의 상세인 것은 표지가 없거나 같을 때다. 한쪽은 '필수', 다른 쪽은 '선택'이면 따로 받는 두 동의다.
반례: 표지가 새로 붙어 다시 나온 같은 제목(제목 / 상자 안 '· 같은 제목 (필수)'), 표지가 같은 반복, 줄이 갈린 제목, 표 안의 항목 표지는 지금처럼 나누지 않는다.
"""
from __future__ import annotations

import pytest

from app.services.textnorm import compact
from pilot_screens import analyse, draw, finding, units
from screens import Screen
from table_screens import consent_table
from test_wrapped_title import consent


def box(text, **style):
    return (text, {"box": "unchecked", **style})


TERMS = box("[필수] 도서관 이용약관 동의")
PAIRS = {
    "tag_after": ["개인정보 수집 및 이용 동의 (필수)", "개인정보 수집 및 이용 동의 (선택)"],
    "tag_before": ["[필수] 개인정보 제3자 제공 동의", "[선택] 개인정보 제3자 제공 동의"],
    "detail_mark": ["마케팅 정보 활용 동의(필수) >", "마케팅 정보 활용 동의(선택) >"],
    "optional_first": ["(선택) 개인정보 국외 이전 동의", "(필수) 개인정보 국외 이전 동의"],
    "numbered": ["1. 개인정보 수집·이용 동의 (필수)", "2. 개인정보 수집·이용 동의 (선택)"],
}


@pytest.mark.parametrize("line", [False, True], ids=["plain", "separated"])
@pytest.mark.parametrize("name", sorted(PAIRS))
def test_SAME_NAME_CHOICE_are_two_consents(name, line, tmp_path, monkeypatch):
    first, second = PAIRS[name]
    result = analyse(draw([TERMS, box(first), box(second, line=line), box("[선택] 광고성 정보 수신 동의")]), tmp_path, monkeypatch)
    views = units(result)
    assert [view.header_text for view in views[:2]] == [first, second] and len(views) == 3
    assert {view.type for view in views[:2]} == {"B", "C"} and all(len(view.controls) == 1 for view in views)
    assert all(finding(result, view, "CMN-05-02")["status"] == "conforming" for view in views)


def test_SAME_NAME_CHOICE_details_belong_to_their_own_title(tmp_path, monkeypatch):
    rows = [box("[필수] 개인정보 수집·이용 동의"), "수집 목적: 강좌 신청 접수", "수집 항목: 이름, 연락처", "보유 기간: 강좌 종료일로부터 1년",
            box("[선택] 개인정보 수집·이용 동의", gap=20), "수집 목적: 강좌 만족도 조사", "수집 항목: 직업", "보유 기간: 조사 종료일로부터 3개월"]
    first, second = units(analyse(draw(rows), tmp_path, monkeypatch))
    assert "접수" in first.slots["purpose"]["value"] and "만족도" in second.slots["purpose"]["value"]


REPEATED = {
    "tag_added": [box("개인정보 수집 및 이용 동의"), ("· 개인정보 수집 및 이용 동의 (필수)", {"line": True})],
    "same_tag": [box("[필수] 개인정보 수집 및 이용 동의"), ("개인정보 수집 및 이용 동의 (필수)", {"line": True})],
}


@pytest.mark.parametrize("name", sorted(REPEATED))
def test_SAME_NAME_CHOICE_counterexample_detail_of_the_title(name, tmp_path, monkeypatch):
    rows = [*REPEATED[name], "수집 목적: 회원 관리", "수집 항목: 이름, 연락처", "보유 기간: 회원 탈퇴 시까지"]
    assert len(units(analyse(draw(rows), tmp_path, monkeypatch))) == 1


@pytest.mark.parametrize("name", ["수강 후기 분석을 위한 개인정보 수집·이용 동의 ({})", "[{}] 수강 후기 분석을 위한 개인정보 수집·이용 동의"])
def test_SAME_NAME_CHOICE_counterexample_wrapped_titles_are_not_cut(name, tmp_path, monkeypatch):
    s = Screen(width=1080, height=900)
    titles = ["".join(consent(s, name.format(mark))) for mark in ("필수", "선택")]
    views = units(analyse(s, tmp_path, monkeypatch))
    assert [compact(view.header_text) for view in views] == [compact(title) for title in titles] and all(len(view.controls) == 1 for view in views)


def test_SAME_NAME_CHOICE_wrapped_titles_are_compared_whole(tmp_path, monkeypatch):
    """첫 줄이 같아도 둘째 줄이 다르면 다른 동의다."""
    s = Screen(width=1080, height=900)
    for title in (["[선택] 수강 후기 분석을 위한 개인정보", "수집·이용 동의"], ["[선택] 수강 후기 분석을 위한 개인정보", "제3자 제공 동의"]):
        consent(s, title)
    assert len(units(analyse(s, tmp_path, monkeypatch))) == 2


def test_SAME_NAME_CHOICE_counterexample_item_marks_in_a_table(tmp_path, monkeypatch):
    s = consent_table("[선택] 개인정보 수집·이용 동의", [40, 240, 520, 760], [["구분", "수집 항목", "보유 기간"], ["회원 관리 (필수)", "이름, 연락처", "회원 탈퇴 시까지"], ["회원 관리 (선택)", "직업", "회원 탈퇴 시까지"]])
    assert len(units(analyse(s, tmp_path, monkeypatch))) == 1
