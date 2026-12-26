"""이름과 유형이 섞인 제공받는 자, 화면 아래 주소를 가리키는 안내(유형 ID RECIPIENT-MIXED, 2026-12-27 사용자 지시 시범 적용 B-3).

원리: 이름이 적힌 받는 자와 유형만 적힌 받는 자가 섞이면 유형만 적힌 쪽이 특정되지 않은 것이다. '(아래 주소에서 … 확인)'이나 표 아래의 '제휴사(주소)는 각 홈페이지에서 확인'은
받는 자의 이름이 있는 곳을 가리키는 안내다(RECIPIENT-ELSEWHERE 와 같이 확인필요). 안내의 '주소'는 받는 자의 연락처가 아니다.
반례: 이름 뒤 괄호의 유형('늘봄카드(제휴사)')과 유형 뒤 괄호의 이름('제휴사(늘봄카드)')은 특정된 것이다. 받는 자가 아닌 것을 가리키는 줄('제휴사 할인은 …')은 안내가 아니다.
"""
from __future__ import annotations

import pytest

from app.services import review_scope
from pilot_screens import analyse, draw, finding, units
from table_screens import consent_table
from test_recipient_elsewhere import REFUSAL, RULE, judged

LINKED = "링크·목록으로 안내"


@pytest.mark.parametrize("mark", sorted(RULE))
@pytest.mark.parametrize("who, kind", [
    ("늘봄카드㈜, 제휴사", "제휴사"), ("(주)늘봄카드 및 당사 계열사", "당사 계열사"), ("계열사, 한들택배", "계열사"), ("늘봄카드(02-000-0000), 협력업체", "협력업체"),
    ("제휴사(늘봄카드), 가맹점", "가맹점"),
])
def test_RECIPIENT_MIXED_type_only_side_decides(who, kind, mark, tmp_path, monkeypatch):
    found = judged(mark, who, tmp_path, monkeypatch)
    assert found["status"] == "deficient" and f"'{kind}'처럼 유형으로만" in found["reason"], (found["status"], found["reason"])


@pytest.mark.parametrize("mark", sorted(RULE))
@pytest.mark.parametrize("who", [
    "늘봄카드㈜, 제휴사 (아래 주소에서 업체 목록 확인 가능)", "늘봄카드, 판매자 (하단 링크에서 상세 내역 확인)", "한들택배, 입점사 (하단의 주소를 참고)",
    "제휴사 (아래 주소에서 확인)", "당사 계열사 (하단 URL에서 업체명을 확인하실 수 있습니다)", "아래 주소에서 확인 가능합니다",
])
def test_RECIPIENT_MIXED_pointer_below_is_not_a_contact(who, mark, tmp_path, monkeypatch):
    found = judged(mark, who, tmp_path, monkeypatch)
    assert found["status"] == "needs_review" and LINKED in found["reason"] and review_scope.not_checked(found) is None, (found["status"], found["reason"])


@pytest.mark.parametrize("mark", sorted(RULE))
def test_RECIPIENT_MIXED_named_recipient_with_a_pointer_still_needs_a_contact(mark, tmp_path, monkeypatch):
    found = judged(mark, "늘봄문화재단 (아래 주소에서 상세 내용 확인)", tmp_path, monkeypatch)
    assert found["status"] == "needs_review" and "연락처가 표시되지 않았습니다" in found["reason"] and LINKED not in found["reason"], found["reason"]


def table(mark, who, note, tmp_path, monkeypatch, **style):
    s = consent_table(f"[{mark}] 개인정보 제3자 제공 동의", [40, 300, 500, 680, 940],
                      [["제공받는 자", "제공 목적", "제공 항목", "제공받는 자의 보유 기간"], [who, "공동 전시 운영", "이름", "전시 종료일로부터 1년"]], after=[*note, *REFUSAL], **style)
    result = analyse(s, tmp_path, monkeypatch)
    view, = units(result)
    return finding(result, view, RULE[mark])


NOTES = {
    "address_word": ["제휴사(주소), 입점사(주소)는 각 홈페이지에서 확인하실 수 있습니다."],
    "urls": ["* 제휴사(www.neulbom.example/partner), 판매자(www.neulbom.example/seller)는", "각 홈페이지에서 확인 가능합니다."],
    "list": ["제휴사 목록은 당사 홈페이지에서 확인해 주세요."],
    "recipient": ["제공받는 자의 상세 명칭은 누리집에 게시되어 있습니다."],
}


@pytest.mark.parametrize("borders", ["all", "none"])
@pytest.mark.parametrize("mark", sorted(RULE))
@pytest.mark.parametrize("name", sorted(NOTES))
def test_RECIPIENT_MIXED_note_under_the_table_points_elsewhere(name, mark, borders, tmp_path, monkeypatch):
    for index, who in enumerate(["늘봄카드㈜,\n제휴사", "늘봄카드㈜\n제휴사\n판매자", "제휴사"]):
        folder = tmp_path / str(index)
        folder.mkdir()
        found = table(mark, who, NOTES[name], folder, monkeypatch, borders=borders)
        assert found["status"] == "needs_review" and LINKED in found["reason"], (who, found["status"], found["reason"])


@pytest.mark.parametrize("mark", sorted(RULE))
@pytest.mark.parametrize("note", ["제휴사 할인은 홈페이지에서 확인하세요.", "자세한 내용은 홈페이지에서 확인하세요.", "보유 기간은 홈페이지에서 확인하실 수 있습니다."])
def test_RECIPIENT_MIXED_notes_about_other_things_do_not_name_the_recipient(note, mark, tmp_path, monkeypatch):
    assert LINKED not in table(mark, "제휴사", [note], tmp_path, monkeypatch)["reason"]


@pytest.mark.parametrize("mark", sorted(RULE))
@pytest.mark.parametrize("who", ["늘봄카드㈜(제휴사)", "제휴사(늘봄카드, 한들택배)", "제휴사: 늘봄카드, 한들택배", "카드사(늘봄카드), 한들택배", "늘봄카드, 한들택배(협력업체)"])
def test_RECIPIENT_MIXED_counterexamples_are_named(who, mark, tmp_path, monkeypatch):
    found = judged(mark, who, tmp_path, monkeypatch)
    assert found["status"] == "needs_review" and "연락처가 표시되지 않았습니다" in found["reason"], (found["status"], found["reason"])
