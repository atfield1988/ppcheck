"""표 칸은 버튼이 아니다(TABLE-CELL-NOT-BUTTON, 2026-12-24 사용자 지시, 묶음 8-5에서 발견). OCR 없음.

원리: 버튼은 고지 표 밖, 본문 아래에 따로 놓인 줄이다. 머리글 행 표나 라벨 열 표 안에 있는 글자는 가운데 정렬이고 블록 맨 아래여도 버튼이 아니다. 전에는 표가 블록 맨 아래에 있고
항목 칸이 가운데 열이면 '이름, 주민등록번호'를 버튼으로 읽어 영역 판단에서 빼고, A3-02 위반을 놓친 채 안내문으로 바꾸라고 권했다. 버튼을 보는 곳(영역 분류, 동작·닫기 버튼,
[동의] 버튼, 조각의 제출 버튼)이 모두 같은 판단을 쓴다. 표 바로 아래의 진짜 버튼은 계속 버튼이다.
"""
from __future__ import annotations

import pytest

from app.services import case_router, rule_engine
from screens import Screen, font
from table_screens import MERGED, consent_table, draw_table
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

KEEP = "계약 종료일로부터 3년"
STYLES = {"all": {}, "horizontal": {"borders": "horizontal"}, "none": {"borders": "none"}}
WIDTHS = {820: {"columns": [20, 270, 550, 800], "size": 20, "pad": 12}, 360: {"columns": [10, 120, 238, 350], "size": 13, "pad": 5}}


def unit(result):
    """화면의 첫 판정 단위"""
    return next(view for view in result["blocks"] if not (view.is_master or view.skip_reason))


def table(items: str, width: int, *, order=(0, 1, 2), title="[필수] 고객 확인 정보 수집·이용 동의", purpose="대여 계약 이행", keep="계약 종료 후 3년", after=(), control=True, **style) -> Screen:
    """order: 목적·항목·보유기간 열의 순서. 폭 360 화면은 제목과 아래 문장도 그 폭에 맞는 글자 크기로 그린다."""
    look = {**WIDTHS[width], **style}
    columns, small = look.pop("columns"), min(20, look["size"] + 1)
    cells = [["수집 목적", purpose], ["수집 항목", items], ["보유 기간", keep]]
    s = Screen(width=width, height=900)
    if control:
        s.checkbox("unchecked", x=columns[0], size=small)
    s.text(title, x=columns[0] + (small + 10 if control else 0), size=small)
    draw_table(s, columns, [[cells[index][row] for index in order] for row in (0, 1)], **look)
    for value in after:
        s.text(value, x=columns[0], size=small - 2)
    return s


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("order", [(0, 1, 2), (1, 0, 2), (0, 2, 1)], ids=["items_middle", "items_first", "items_last"])
@pytest.mark.parametrize("after", [(), ("동의를 거부하실 수 있으며 거부 시 대여가 제한됩니다.",)], ids=["bottom", "sentence_below"])
def test_TABLE_CELL_NOT_BUTTON_resident_number_is_found_wherever_the_cell_is(width, style, order, after, analyse):  # noqa: F811
    result = analyse(table("주민등록번호" if width == 360 else "이름, 주민등록번호", width, order=order, after=after, **STYLES[style]))
    assert found(result, "A3-02")[0] == "violation"


@pytest.mark.parametrize("items,rule", [("여권번호", "B1-01"), ("운전면허번호", "B1-01"), ("건강검진 결과", "B1-01")])
@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("style", STYLES)
def test_TABLE_CELL_NOT_BUTTON_special_information_in_the_middle_column(items, rule, width, style, analyse):  # noqa: F811
    """일반 개인정보 동의의 항목 칸에 있는 고유식별정보·민감정보"""
    with_note = analyse(table(items, width, after=("동의를 거부하실 수 있으며 거부 시 대여가 제한됩니다.",), **STYLES[style]))
    alone = analyse(table(items, width, **STYLES[style]))
    assert found(alone, rule)[0] == found(with_note, rule)[0] == "deficient"


@pytest.mark.parametrize("style", STYLES)
def test_TABLE_CELL_NOT_BUTTON_last_line_of_a_wrapped_cell(style, analyse):  # noqa: F811
    """가운데 칸이 세 줄이라 마지막 줄이 옆 칸보다 아래에 홀로 있다"""
    result = analyse(table("이름, 생년월일,\n휴대전화번호,\n주민등록번호", 820, purpose="차량 대여 계약 이행", keep=KEEP, **STYLES[style]))
    assert found(result, "A3-02")[0] == "violation"


@pytest.mark.parametrize("style", STYLES)
def test_TABLE_CELL_NOT_BUTTON_row_beside_merged_cells(style, analyse):  # noqa: F811
    """목적·보유기간 칸이 두 행에 걸쳐 합쳐져 마지막 행에는 가운데 항목 칸만 있다"""
    rows = [["수집 목적", "수집 항목", "보유 기간"], ["차량 대여 계약 이행", "이름, 연락처", KEEP], [MERGED, "주민등록번호", MERGED]]
    assert found(analyse(consent_table("[필수] 고객 확인 정보 수집·이용 동의", [20, 270, 550, 800], rows, size=20, **STYLES[style])), "A3-02")[0] == "violation"


@pytest.mark.parametrize("labels", [["수집 목적", "수집 항목"], ["보유 기간", "수집 항목"], ["수집 목적", "보유 기간", "수집 항목"]], ids=["two", "keep", "three"])
@pytest.mark.parametrize("borders", ["all", "none"])
@pytest.mark.parametrize("value", ["주민등록번호", "이름, 연락처,\n주민등록번호"], ids=["one_line", "wrapped"])
def test_TABLE_CELL_NOT_BUTTON_label_column_table(labels, borders, value, analyse):  # noqa: F811
    """라벨 열 표의 마지막 값 칸이 블록의 가운데에 온다"""
    values = {"수집 목적": "대여 계약 이행", "보유 기간": KEEP, "수집 항목": value}
    s = Screen(width=840, height=700)
    s.checkbox("unchecked", size=24)
    s.text("[필수] 고객 확인 정보 수집·이용 동의", x=86, size=24)
    draw_table(s, [20, 190, 800], [[label, values[label]] for label in labels], borders=borders, tint=None, size=20)
    assert found(analyse(s), "A3-02")[0] == "violation"


@pytest.mark.parametrize("cell", ["동의", "확인", "신청", "×"])
@pytest.mark.parametrize("style", STYLES)
def test_TABLE_CELL_NOT_BUTTON_every_reader_uses_the_same_answer(cell, style, analyse):  # noqa: F811
    """버튼 글자와 같은 말이 표의 마지막 행 칸에 있어도 버튼이 아니다"""
    rows = [["제공 목적", "제공 여부", "제공 항목"], ["보험 가입 심사", cell, "이름, 연락처"]]
    view = unit(analyse(consent_table("[필수] 개인정보 제3자 제공 동의", [20, 270, 550, 800], rows, size=20, control=False, **STYLES[style])))
    line = next(region for region in view.texts if region["text"] == cell)
    assert not case_router.is_button_line(view, line)
    assert line["id"] not in {region["id"] for region, _ in rule_engine.button_kinds(view)}
    assert rule_engine.agree_button(view) is None


BUTTONS = ["동의", "가입하기", "[동의]", "확인"]


@pytest.mark.parametrize("button", BUTTONS)
@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("box", [False, True], ids=["plain", "boxed"])
def test_TABLE_CELL_NOT_BUTTON_counterexample_real_button_below_the_table(button, width, style, box, analyse):  # noqa: F811
    s = table("이름, 연락처", width, purpose="만족도 조사", keep="조사 종료일까지", title="[필수] 개인정보 제3자 제공 동의", control=False, **STYLES[style])
    view = unit(analyse(with_button(s, button, box=box)))
    line = next(region for region in view.texts if region["text"] == button)
    assert line["id"] in {region["id"] for region, _ in rule_engine.button_kinds(view)}
    assert (rule_engine.agree_button(view) is not None) == (button in ("동의", "[동의]"))


@pytest.mark.parametrize("style", STYLES)
def test_TABLE_CELL_NOT_BUTTON_counterexample_two_buttons_side_by_side(style, analyse):  # noqa: F811
    s = table("이름, 연락처", 820, purpose="만족도 조사", keep="조사 종료일까지", control=False, **STYLES[style])
    s.y += 20
    s.text("취소", x=300, size=20, advance=False)
    s.text("동의하기", x=470, size=20)
    view = unit(analyse(s))
    assert {region["text"] for region, _ in rule_engine.button_kinds(view)} == {"취소", "동의하기"}


@pytest.mark.parametrize("style", STYLES)
def test_TABLE_CELL_NOT_BUTTON_counterexample_marketing_word_on_a_button(style, analyse):  # noqa: F811
    """표 아래 가운데 버튼의 '혜택' 글자는 여전히 영역 판단에 쓰지 않는다(2026-11-22 사용자 지시)"""
    s = with_button(table("이름, 연락처", 820, **STYLES[style]), "등록하고 혜택받기")
    assert "marketing" not in unit(analyse(s)).areas


def with_button(s: Screen, text: str, box: bool = False) -> Screen:
    """표 아래 가운데 버튼"""
    size, middle = 14, s.image.width / 2
    s.y += 24
    left, _, right, _ = s.draw.textbbox((0, 0), text, font=font(size))
    x = int(middle - (right - left) / 2)
    if box:
        s.draw.rectangle([x - 40, s.y - 12, x + (right - left) + 40, s.y + size + 14], outline=(120, 120, 120), width=1)
    s.text(text, x=x, size=size)
    return s
