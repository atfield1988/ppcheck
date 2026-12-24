"""좁은 표에서 줄이 갈린 머리글과 값은 같은 칸 안에서 이어 읽는다(2026-12-24 사용자 지시 묶음 6 b, 외부 감사 검증 N-05, B302-4). OCR 없음.

원리(NARROW-CELL): 칸 안의 줄바꿈은 뜻을 바꾸지 않는다. 같은 고지 표는 칸이 넓어 한 줄이든 좁아 여러 줄이든 판정이 같다.
- 머리글: 세 줄 이상으로 갈린 것('제공/받는/자'), 아랫줄이 혼자서도 라벨인 것('제공/항목'), 머리글마다 줄 수가 다른 것(가운데 맞춤·위 맞춤).
- 값: 한 칸의 여러 줄은 이어서 한 값으로 본다('상품 판매 권/유' → 판매 권유, '제휴사/등' → 제휴사 등). 전에는 줄마다 따로 보아 위반이 사라졌다.
- 변형: 처리 영역(제3자 제공·수집·이용·국외 이전·안내문), 줄이 갈리는 자리, 표 선(전체·가로줄만·없음), 글자 위치(위·가운데).
대조(잇지 않음): 이웃 칸의 글자, 다음 행의 글자, 머리글 아래 첫 행의 값.
문구는 감사 재현 화면·회귀 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from table_screens import consent_table
from test_table_blank_cells import REFUSAL, analyse, found  # noqa: F401 (fixture)

WIDE = (40, 420, 760, 1080, 1460)
DENY = "동의를 거부하시면 회원가입을 하실 수 없습니다."

PROVISION = ("[선택] 개인정보 제3자 제공 동의", ["제공받는 자", "제공 목적", "제공 항목", "보유 기간"], ["협력사 등", "신상품 판매 권유", "이름, 주소", "제공일로부터 2년"], DENY)
GENERAL = ("[선택] 전시 관람 후기 정보 수집·이용 동의", ["수집 목적", "수집 항목", "보유 기간"], ["전시 후기 분석", "이름, 관람일", "후기 등록일로부터 1년"], REFUSAL)
OVERSEAS = ("[선택] 개인정보 국외 이전 동의", ["이전받는 자", "이전 국가", "이전 항목", "보유 기간"], ["Garam Art Inc.(help@example.com)", "캐나다", "이름, 관람일", "회원 탈퇴 시까지"], "국외 이전을 거부하실 수 있습니다.")
NOTICE = ("전시 예약 개인정보 처리 안내", ["수집 항목", "처리 목적", "보유 기간"], ["이름, 연락처", "전시 예약 계약의 이행", "예약 종료일로부터 1년"], None)

# (넓은 표, 좁은 표의 열 경계, 줄이 갈린 머리글, 줄이 갈린 값)
CASES = {
    "provision-three-lines": (PROVISION, (40, 130, 250, 340, 480), ["제공\n받는\n자", "제공\n목적", "제공\n항목", "보유\n기간"], ["협력\n사\n등", "신상품\n판매\n권유", "이름,\n주소", "제공일\n로부터\n2년"]),
    "provision-one-letter-left": (PROVISION, (40, 170, 310, 430, 590), ["제공받는\n자", "제공 목적", "제공 항\n목", "보유 기간"], ["협력사\n등", "신상품 판\n매 권유", "이름, 주\n소", "제공일로부\n터 2년"]),
    "provision-last-letter": (PROVISION, (40, 200, 380, 520, 700), ["제공받는 자", "제공 목적", "제공 항목", "보유 기간"], ["협력사 등", "신상품 판매 권\n유", "이름, 주소", "제공일로부터 2\n년"]),
    "general-uneven-headers": (GENERAL, (40, 130, 260, 400), ["수집\n목\n적", "수집 항목", "보유\n기간"], ["전시\n후기\n분석", "이름,\n관람일", "후기 등록\n일로부터\n1년"]),
    "general-label-below": (GENERAL, (40, 140, 240, 380), ["수집\n목적", "수집\n항목", "보유 기간"], ["전시 후\n기 분석", "이름,\n관람일", "후기 등록\n일로부터 1\n년"]),
    "overseas-uneven": (OVERSEAS, (40, 240, 330, 440, 580), ["이전받는 자", "이전\n국가", "이전항\n목", "보유 기간"], ["Garam Art Inc.\n(help@example\n.com)", "캐나\n다", "이름,\n관람일", "회원 탈퇴\n시까지"]),
    "notice-uneven": (NOTICE, (40, 130, 280, 420), ["수집\n항\n목", "처리 목적", "보유\n기간"], ["이름,\n연락처", "전시 예약\n계약의 이행", "예약 종료\n일로부터\n1년"]),
}




def verdicts(result) -> list[tuple[str, str]]:
    return sorted((finding["rule_id"], finding["status"]) for finding in result["findings"])


def draw(columns, *args, **style):
    """제목이 잘리지 않게 화면 폭은 넓은 표와 같게 둔다."""
    from screens import Screen
    from table_screens import draw_table
    title, header, values, after, control = args
    s = Screen(width=WIDE[-1] + 40, height=700)
    if control:
        s.checkbox("unchecked", size=24)
    s.text(title, x=86 if control else 40, size=24)
    draw_table(s, columns, [header, values], **style)
    if after:
        s.text(after, size=22)
    return s


@pytest.mark.parametrize("valign", ["middle", "top"])
@pytest.mark.parametrize("borders", ["all", "horizontal", "none"])
@pytest.mark.parametrize("case", sorted(CASES))
def test_NARROW_CELL_same_verdict_as_wide_table(case, borders, valign, analyse):  # noqa: F811
    (title, header, values, after), columns, narrow_header, narrow_values = CASES[case]
    control = title != NOTICE[0]
    wide = analyse(draw(WIDE[:len(header) + 1], title, header, values, after, control, borders=borders))
    narrow = analyse(draw(columns, title, narrow_header, narrow_values, after, control, borders=borders, valign=valign))
    assert verdicts(narrow) == verdicts(wide)
    slots = [{name: slot["value"].replace(" ", "") for name, slot in result["blocks"][0].slots.items()} for result in (wide, narrow)]
    assert slots[1] == slots[0]


@pytest.mark.parametrize("case", ["provision-three-lines", "provision-one-letter-left", "provision-last-letter"])
def test_NARROW_CELL_wrapped_value_keeps_the_violation(case, analyse):  # noqa: F811
    (title, _, _, after), columns, header, values = CASES[case]
    result = analyse(draw(columns, title, header, values, after, True, valign="middle"))
    assert found(result, "C5-08")[0] == "violation"
    status, reason = found(result, "C3-02")
    assert status == "deficient"
    quotes = [item["quote"] for finding in result["findings"] if finding["rule_id"] == "C3-02" for item in finding["evidence"]]
    assert any("협력" in quote for quote in quotes), reason


# ----- 대조: 다른 칸의 글자는 잇지 않는다 -------------------------------------------------------
def test_NARROW_CELL_neighbour_cell_is_not_joined(analyse):  # noqa: F811
    """목적 '…판매' 옆 칸이 '권유 …'로 시작해도 '판매 권유'가 아니다."""
    header = ["수집 목적", "수집 항목", "보유 기간"]
    result = analyse(draw((40, 200, 380, 620), GENERAL[0], header, ["전시 도록\n판매", "권유 담당자\n이름", "주문 종료일로부터 1\n년"], REFUSAL, True))
    assert "marketing" not in result["blocks"][0].areas


@pytest.mark.parametrize("borders", ["all", "horizontal", "none"])
def test_NARROW_CELL_next_row_is_not_joined(borders, analyse):  # noqa: F811
    """목적 열의 첫 행 '…판매'와 다음 행 '권유 …'는 다른 칸이다."""
    from screens import Screen
    from table_screens import draw_table
    s = Screen(width=900, height=700)
    s.checkbox("unchecked", size=24)
    s.text(GENERAL[0], x=86, size=24)
    rows = [["수집\n목적", "수집 항목", "보유\n기간"], ["전시 도록\n판매", "이름", "주문 종료일로부터 1년"], ["권유 담당자\n배정", "연락처", "주문 종료일로부터 1년"]]
    draw_table(s, (40, 200, 380, 700), rows, borders=borders)
    s.text(REFUSAL, size=22)
    block = analyse(s)["blocks"][0]
    assert "marketing" not in block.areas and "purpose" in block.slots


@pytest.mark.parametrize("borders", ["all", "none"])
def test_NARROW_CELL_first_value_is_not_header(borders, analyse):  # noqa: F811
    """'제공' 아래 첫 행의 값이 '항목 …'이어도 머리글로 잇지 않는다 — 이은 글자가 라벨일 때만 머리글이다."""
    header, values = ["수집 목적", "수집 항목", "보유 기간"], ["목적별 전시 안내 분석", "항목별 만족도", "기간별 통계 작성 후 1년"]
    slots = analyse(draw((40, 360, 620, 940), GENERAL[0], header, values, REFUSAL, True, borders=borders))["blocks"][0].slots
    assert [slots[name]["value"].replace(" ", "") for name in ("purpose", "items", "retention_period")] == [value.replace(" ", "") for value in values]


def test_NARROW_CELL_label_word_is_not_built_across_columns(analyse):  # noqa: F811
    """보유기간 칸의 '제공'과 그 왼쪽 아래 항목 칸의 '처'를 이어 '제공처' 라벨로 읽지 않는다."""
    title, header, _, after = PROVISION
    s = draw((40, 200, 380, 430, 580), title, header[:2] + ["제\n공\n항\n목", "보유\n기간"], ["협력사 등", "신상품 판매\n권유", "연\n락\n처", "\n제공\n일로부터\n2년"], after, True)
    s.lines = [line for line in s.lines if line[0]]
    slots = analyse(s)["blocks"][0].slots
    assert slots["items"]["value"].replace(" ", "") == "연락처" and slots["retention_period"]["value"].replace(" ", "") == "제공일로부터2년"


@pytest.mark.parametrize("coloured,status", [(True, "conforming"), (False, "deficient")])
def test_NARROW_CELL_colour_of_single_letter_lines_counts(coloured, status, analyse):  # noqa: F811
    """칸 전체가 한 글자 줄이어도 색으로 강조한 값은 강조다(한 글자 줄에서 잴 수 없는 것은 크기·획 두께·밑줄이다)."""
    title, header, _, after = PROVISION
    values = ["협\n력\n사\n등", "신상품 판매\n권유", "이름", "제공일로부터\n2년"]
    s = draw((40, 130, 300, 420, 620), title, ["제공\n받는\n자", *header[1:]], ["\n\n\n\n", "", "", ""], after, True)
    for value in ("궁금한 점은 고객센터로 문의해 주시기 바랍니다.", "동의 내용은 마이페이지에서 다시 볼 수 있습니다.", "처리 내용이 바뀌면 화면으로 알려 드립니다."):
        s.text(value, size=22)
    top, step, blue = 180, 33, (0, 82, 204)
    for x, cell, color in ((52, values[0], blue if coloured else s.fg), (142, values[1], blue), (312, values[2], s.fg), (432, values[3], blue)):
        for index, value in enumerate(cell.split("\n")):
            s.y = top + step * index + 60
            s.text(value, x=x, size=22, color=color, advance=False)
    s.lines = [line for line in s.lines if line[0]]
    assert found(analyse(s), "CMN-04-01")[0] == status


def test_NARROW_CELL_value_read_with_the_next_cell_is_unread(analyse):  # noqa: F811
    """OCR 이 옆 칸과 한 줄로 읽어 보유기간 열에 값이 하나도 없으면 적합이 아니라 '값을 읽지 못함'이다(머리글이 갈린 좁은 표)."""
    title, _, _, after = GENERAL
    s = draw((40, 200, 330, 480), title, ["수집 목적", "수집 항목", "보유 기\n간"], ["전시 후기\n분석", "이름, 관람", "5년"], after, True)
    left, right = (next(line for line in s.lines if line[0] == value) for value in ("이름, 관람", "5년"))
    s.lines = [line for line in s.lines if line not in (left, right)] + [("이름, 관람5년", (left[1][0], left[1][1], right[1][2] + 40, right[1][3]))]
    status, reason = found(analyse(s), "CMN-03-01")
    assert status == "needs_review" and "값을 읽지 못함" in reason


@pytest.mark.parametrize("bold,status", [(True, "deficient"), (False, "conforming")])
def test_NARROW_CELL_single_letter_line_does_not_hide_over_emphasis(bold, status, analyse):  # noqa: F811
    """일반 목적 칸이 모두 굵으면 과잉 강조다. 끝에 한 글자만 남은 줄('석')은 계측에서 빼고 그 칸의 다른 줄로 본다."""
    title, header, _, after = GENERAL
    s = draw((40, 220, 420, 720), title, header, ["\n\n", "이름, 관람일", ""], after, True)
    for x, cell, style in ((52, "전시 관람 후기\n통계 자료의 분\n석", {"bold": bold}), (432, "후기 등록일로부터 1년", {"bold": True, "color": (0, 82, 204)})):
        for index, value in enumerate(cell.split("\n")):
            s.y = 155 + 33 * index
            s.text(value, x=x, size=22, advance=False, **style)
    s.lines = [line for line in s.lines if line[0]]
    assert found(analyse(s), "CMN-04-01")[0] == status
