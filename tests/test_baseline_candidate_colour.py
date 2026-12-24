"""색으로 강조한 중요 줄이 많은 짧은 화면의 강조 기준 색(유형 ID BASELINE-CANDIDATE-COLOUR, 2026-12-24 사용자 지시 묶음 6 c, 외부 감사 검증 N-07).

원인: 본문 문장 줄이 적은(baseline_prose_min_rows 미만) 화면은 블록 줄 전체의 중앙값을 기준으로 쓴다. 중요한 내용을 색으로 강조한 줄이 절반 가까이면
기준 글자색이 강조 색 쪽으로 밀려, 보통 글씨인 '항목' 줄이 색으로 강조된 것처럼 재어지고(과잉 강조 미흡) 강조한 줄은 강조가 없는 것처럼 재어진다.
원리: 기준 색은 강조 후보(중요한 내용) 줄을 뺀 보통 줄의 색이다. 크기·굵기 기준은 바꾸지 않는다(줄이 적으면 계측 흔들림이 커서 1.0.10에서 정한 대로 둔다).
"""
from __future__ import annotations

import pytest

from screens import Screen, font
from test_emphasis_baseline import row
from test_table_blank_cells import analyse, found  # noqa: F401 (analyse 는 fixture)

BLUE, RED, ORANGE = (0, 82, 204), (200, 30, 30), (214, 90, 0)
GRAY, LIGHT = (90, 90, 90), (150, 150, 150)
YELLOW = (255, 226, 90)
PLAIN: dict = {}


def write(s: Screen, value: str, style: dict, **where) -> None:
    style = dict(style)
    ground = style.pop("ground", None)
    size = style.setdefault("size", 22)
    if ground:   # 형광펜
        x, y = where.get("x", 40), s.y
        width = s.draw.textlength(value, font=font(size, style.get("bold", False)))
        s.draw.rectangle([x - 4, y - 5, x + width + 4, y + size + 7], fill=ground)
    s.text(value, **where, **style)


def ad_lines(mark: dict, items: dict, body: dict) -> Screen:
    """'라벨: 값' 네 줄. 중요한 내용(홍보 목적, 보유기간) 두 줄, 보통 줄 둘."""
    s = Screen(width=900, height=420)
    s.labelled_checkbox("unchecked", "[선택] 공방 체험 광고성 정보 수신을 위한 개인정보 수집·이용 동의", size=22)
    write(s, "이용 목적: 새 체험 강좌 홍보 및 할인 행사 안내", mark)
    write(s, "수집 항목: 이름, 휴대전화번호, 관심 분야", items)
    write(s, "보유 기간: 동의 철회 시까지", mark)
    write(s, "동의를 거부할 권리가 있으며, 거부하시면 할인 행사 안내를 받으실 수 없습니다.", body)
    return s


def provision_lines(mark: dict, items: dict, body: dict) -> Screen:
    """제3자 제공. 중요한 내용이 세 줄, 보통 줄은 항목과 거부권뿐이고 순서가 다르다."""
    s = Screen(width=900, height=460)
    s.labelled_checkbox("unchecked", "[선택] 개인정보 제3자 제공 동의", size=22)
    write(s, "제공 항목: 이름, 연락처, 예약 내역", items)
    write(s, "제공받는 자: 물빛도예 주식회사(02-000-0000)", mark)
    write(s, "제공 목적: 가마 대여 예약 확인", mark)
    write(s, "제공받는 자의 보유 및 이용 기간: 대여 종료일로부터 3개월", mark)
    write(s, "제공에 동의하지 않을 수 있으며, 동의하지 않으면 가마 대여 예약을 확인할 수 없습니다.", body)
    return s


def provision_table(mark: dict, items: dict, body: dict) -> Screen:
    """머리글 행 표. 값 칸 넷 중 셋이 중요한 내용이다."""
    s = Screen(width=1040, height=420)
    s.labelled_checkbox("unchecked", "[선택] 개인정보 제3자 제공 동의", size=22)
    s.draw.rectangle([30, s.y - 6, 1010, s.y + 92], outline=(190, 190, 190))
    cells = ((40, "제공받는 자", "누리책방 주식회사", mark), (290, "제공 목적", "독서 모임 좌석 배정", mark),
             (530, "제공 항목", "이름, 연락처, 모임 날짜", items), (800, "보유 및 이용 기간", "모임 종료 후 1개월", mark))
    for x, label, _, _ in cells:
        write(s, label, {"size": 20, **body}, x=x, advance=False)
    s.y += 48
    for x, _, value, style in cells:
        write(s, value, {"size": 20, **style}, x=x, advance=False)
    s.y += 70
    write(s, "동의를 거부할 권리가 있으며, 거부하시면 좌석을 미리 배정받을 수 없습니다.", {"size": 20, **body})
    return s


LAYOUTS = {"lines": (ad_lines, "수집 항목"), "provision": (provision_lines, "제공 항목"), "table": (provision_table, "이름, 연락처, 모임")}
MARKS = {"blue": {"color": BLUE}, "red-bold": {"color": RED, "bold": True}, "orange": {"color": ORANGE}, "marker": {"ground": YELLOW}}


@pytest.mark.parametrize("mark", MARKS)
@pytest.mark.parametrize("layout", LAYOUTS)
def test_BASELINE_CANDIDATE_COLOUR_plain_items_are_not_emphasised(layout, mark, analyse):  # noqa: F811
    screen, items = LAYOUTS[layout]
    result = analyse(screen(MARKS[mark], PLAIN, PLAIN))
    view = next(view for view in result["blocks"] if view.slots)
    features = row(view, items)["visual_features"]
    assert (features["color_highlight"], features["is_emphasized"]) == (False, False)
    assert found(result, "CMN-04-01")[0] == "conforming"


@pytest.mark.parametrize("layout", LAYOUTS)
def test_BASELINE_CANDIDATE_COLOUR_black_marks_on_light_text(layout, analyse):  # noqa: F811
    """본문이 연한 회색이고 중요한 내용만 검은 글씨인 화면도 같다."""
    screen, items = LAYOUTS[layout]
    result = analyse(screen({"color": (0, 0, 0)}, {"color": LIGHT}, {"color": LIGHT}))
    assert row(next(view for view in result["blocks"] if view.slots), items)["visual_features"]["is_emphasized"] is False
    assert found(result, "CMN-04-01")[0] == "conforming"


@pytest.mark.parametrize("mark", MARKS)
@pytest.mark.parametrize("layout", LAYOUTS)
def test_BASELINE_CANDIDATE_COLOUR_marked_items_stay_deficient(layout, mark, analyse):  # noqa: F811
    """일반 항목까지 같은 색으로 강조하면 과잉 강조다(강조한 줄이 대부분이어도 남은 보통 줄이 기준이다)."""
    screen, _ = LAYOUTS[layout]
    status, reason = found(analyse(screen(MARKS[mark], MARKS[mark], PLAIN)), "CMN-04-01")
    assert status == "deficient" and "강조 대상이 아닌 내용" in reason and "개인정보 항목" in reason


@pytest.mark.parametrize("mark", MARKS)
@pytest.mark.parametrize("layout", LAYOUTS)
def test_BASELINE_CANDIDATE_COLOUR_only_items_marked(layout, mark, analyse):  # noqa: F811
    """대조: 항목만 강조하고 중요한 내용은 보통 글씨면 둘 다 지적한다(기준 색을 항목의 색으로 삼지 않는다)."""
    screen, _ = LAYOUTS[layout]
    status, reason = found(analyse(screen(PLAIN, MARKS[mark], PLAIN)), "CMN-04-01")
    assert status == "deficient" and "강조 대상이 아닌 내용" in reason and "강조(크기·색·굵기·밑줄)되어 있지 않습니다" in reason


@pytest.mark.parametrize("colour", [None, GRAY, BLUE], ids=["black", "gray", "all-blue"])
@pytest.mark.parametrize("layout", LAYOUTS)
def test_BASELINE_CANDIDATE_COLOUR_one_colour_screen_has_no_emphasis(layout, colour, analyse):  # noqa: F811
    """대조: 모든 줄이 한 색이면(파란 글씨뿐인 화면 포함) 강조가 없다."""
    style = {"color": colour} if colour else {}
    status, reason = found(analyse(LAYOUTS[layout][0](style, style, style)), "CMN-04-01")
    assert status == "deficient" and "강조 대상이 아닌 내용" not in reason


def no_refusal(mark: dict, items: dict) -> Screen:
    """보통 줄이 항목 하나뿐인 화면(거부권 문장이 없음)."""
    s = Screen(width=900, height=360)
    s.labelled_checkbox("unchecked", "[선택] 공방 체험 광고성 정보 수신을 위한 개인정보 수집·이용 동의", size=22)
    write(s, "이용 목적: 새 체험 강좌 홍보 및 할인 행사 안내", mark)
    write(s, "수집 항목: 이름, 휴대전화번호, 관심 분야", items)
    write(s, "보유 기간: 동의 철회 시까지", mark)
    return s


@pytest.mark.parametrize("mark,items,flagged,missing", [
    (MARKS["blue"], PLAIN, False, False), (MARKS["marker"], PLAIN, False, False),
    (PLAIN, MARKS["blue"], True, True), (PLAIN, MARKS["marker"], True, True),
], ids=["marks-blue", "marks-marker", "items-blue", "items-marker"])
def test_BASELINE_CANDIDATE_COLOUR_single_plain_line(mark, items, flagged, missing, analyse):  # noqa: F811
    """보통 줄이 하나뿐이면 그 줄의 색이 강조 색일 수도 있다 — 무채색에 가까운 쪽을 보통 글씨로 본다."""
    status, reason = found(analyse(no_refusal(mark, items)), "CMN-04-01")
    assert status == ("deficient" if flagged or missing else "conforming")
    assert ("강조 대상이 아닌 내용" in reason) is flagged and ("되어 있지 않습니다" in reason) is missing
