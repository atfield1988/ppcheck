"""체크박스가 여러 줄 제목의 가운데에 있으면 그 줄들은 한 제목이다(2026-12-24 사용자 지시 묶음 6 a, 외부 감사 검증 N-04). OCR 없음.

원리(TITLE-WRAP): 컨트롤의 세로 가운데가 왼쪽 끝이 맞는 이어진 줄들의 가운데와 같고, 이어 읽으면 '…동의'·'…안내' 제목(또는 동의 문장)이 되는데
마지막 줄 전에는 끝나지 않은 글이면 그 줄들은 한 제목이다. 전에는 컨트롤에 가까운 둘째 줄이 따로 제목이 되어 한 동의가 둘로 갈리고, '[선택]'이 없는
둘째 줄이 고지 칸을 가져가 선택 동의가 필수 동의로 판정됐다.
- 변형: 화면 폭 360·390·412(3배율, 갈리는 자리가 폭마다 다름), 처리 영역(일반·제3자·마케팅·민감정보·국외 이전), 표지 위치(앞·끝·없음), 동의 문장,
  세 줄 제목, 컨트롤 종류(사각·선택됨·원형), 고지 칸 모양(라벨 열·'라벨: 값').
대조: 한 줄 동의 둘에 체크박스가 각각 있음, 두 줄 제목 둘에 각각 있음, 체크박스가 첫 줄에 있음(전부터 한 블록), 제목 아래 설명 줄, 다른 표지로 시작하는 줄.
문구는 감사 재현 화면·회귀 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services.textnorm import compact
from screens import Screen, font
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

REFUSAL = ["동의를 거부할 권리가 있으며,", "거부하셔도 불이익이 없습니다."]
WIDTHS = (360, 390, 412)
SIZE, BOX, LEFT, LABEL = 50, 72, 72, 180   # 3배율 화면의 글자 크기·체크박스 한 변·여백·제목 왼쪽 끝(px)
GENERAL = [("수집 목적", "강좌 후기 분석"), ("수집 항목", "수강 과목"), ("보유 기간", "등록일로부터 1년")]
PROVISION = [("제공받는 자", "가람문화 등"), ("제공 목적", "공동 전시 운영"), ("제공 항목", "이름"), ("보유 기간", "제공일로부터 1년")]
OVERSEAS = [("이전받는 자", "Garam Inc."), ("이전 국가", "미국"), ("이전 항목", "이름"), ("보유 기간", "이전일로부터 1년")]

TITLES = {
    "optional-general": ("[선택] 수강 후기 분석을 위한 개인정보 수집·이용 동의", GENERAL, "C", "general"),
    "mandatory-general": ("[필수] 수강 후기 분석을 위한 개인정보 수집·이용 동의", GENERAL, "B", "general"),
    "optional-provision": ("[선택] 공동 전시 운영을 위한 개인정보 제3자 제공 동의", PROVISION, "C", "third_party"),
    "optional-marketing": ("[선택] 신규 강좌 소식을 받기 위한 마케팅 목적 이용 동의", GENERAL, "C", "marketing"),
    "mandatory-sensitive": ("[필수] 맞춤 운동 강좌 배정에 필요한 민감정보 처리 동의", GENERAL, "B", "sensitive"),
    "optional-overseas": ("[선택] 해외 전시 예매를 위한 개인정보 국외 이전 동의", OVERSEAS, "C", "overseas"),
    "tag-at-end": ("수강 후기 분석을 위한 개인정보 수집·이용 동의 (선택)", GENERAL, "C", "general"),
    "statement": ("[선택] 수강 후기 분석을 위한 개인정보 수집·이용에 동의합니다", GENERAL, "C", "general"),
}


def wrap(value: str, width: int) -> list[str]:
    """브라우저처럼 글자 단위로 줄을 바꾼다."""
    face, out = font(SIZE), [""]
    for char in value:
        if face.getlength(out[-1] + char) > width:
            out.append("")
        out[-1] += char
    return [line.strip() for line in out]


def consent(s: Screen, title: str | list[str], state: str = "unchecked", at: str = "middle", control: bool = True) -> list[str]:
    """제목(폭에 맞춰 줄바꿈)과 체크박스. at: 체크박스 세로 위치(middle = 제목 전체의 가운데, first = 첫 줄)."""
    rows = title if isinstance(title, list) else wrap(title, s.image.width - LABEL - LEFT)
    top, step = s.y, int(SIZE * 1.6)
    middle = top + SIZE // 2 + (step * (len(rows) - 1) / 2 if at == "middle" else 0)
    if control:
        s.y = int(middle - BOX / 2) + 4
        if state == "round":
            s.draw.ellipse([LEFT, s.y, LEFT + BOX, s.y + BOX], outline=s.fg, width=4)
        else:
            s.checkbox(state, x=LEFT, size=BOX)
    for index, value in enumerate(rows):
        s.y = top + step * index
        s.text(value, x=LABEL, size=SIZE, advance=False)
    s.y = top + step * len(rows) + 40
    return rows


def notice(s: Screen, cells: list[tuple[str, str]], inline: bool = False) -> None:
    for label, value in cells:
        if inline:
            s.text(f"{label}: {value}", x=LEFT, size=SIZE - 4)
        else:
            s.text(label, x=LEFT, size=SIZE - 4, advance=False)
            s.text(value, x=LEFT + 340, size=SIZE - 4)
    for value in REFUSAL:
        s.text(value, x=LEFT, size=SIZE - 4)


def phone(width: int) -> Screen:
    return Screen(width=width * 3, height=1150)


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("case", sorted(TITLES))
def test_TITLE_WRAP_one_consent_keeps_its_type(case, width, analyse):  # noqa: F811
    title, cells, kind, area = TITLES[case]
    s = phone(width)
    rows = consent(s, title)
    assert len(rows) == 2
    notice(s, cells)
    blocks = analyse(s)["blocks"]
    assert [block.type for block in blocks] == [kind]
    assert not blocks[0].skip_reason and len(blocks[0].controls) == 1
    assert compact(blocks[0].header_text) == compact(title)
    assert area in blocks[0].areas


@pytest.mark.parametrize("state,checked", [("filled", True), ("unchecked", False), ("round", False)])
def test_TITLE_WRAP_control_state_reaches_the_consent(state, checked, analyse):  # noqa: F811
    s = phone(390)
    consent(s, TITLES["optional-general"][0], state)
    notice(s, GENERAL, inline=True)
    result = analyse(s)
    assert [(block.type, [control["visual_features"]["checked"] for control in block.controls]) for block in result["blocks"]] == [("C", [checked])]
    assert found(result, "CMN-05-02")[0] == ("needs_review" if checked else "conforming")


def test_TITLE_WRAP_three_lines(analyse):  # noqa: F811
    s = phone(360)
    rows = consent(s, "[선택] 수강 후기 분석 및 다음 학기 강좌 편성 자료 작성을 위한 개인정보 수집·이용 동의")
    assert len(rows) == 3
    notice(s, GENERAL)
    blocks = analyse(s)["blocks"]
    assert [(block.type, compact(block.header_text)) for block in blocks] == [("C", compact("".join(rows)))]


def test_TITLE_WRAP_evidence_covers_both_lines(analyse):  # noqa: F811
    """근거의 위치와 인용문은 제목 전체이고, 둘째 줄 영역도 블록의 영역으로 남는다."""
    from app.services.pipeline import block_payload
    s = phone(360)
    rows = consent(s, TITLES["mandatory-sensitive"][0])
    notice(s, [GENERAL[1]])
    result = analyse(s)
    view = result["blocks"][0]
    cited = [item for finding in result["findings"] for item in finding["evidence"] if item["region_id"] == view.header["id"]]
    assert cited and all(compact(item["quote"]) == compact("".join(rows)) for item in cited)
    tops = [region["bbox"] for region in result["regions"] if region["text"] in rows]
    assert cited[0]["bbox"][1] == min(box[1] for box in tops) and cited[0]["bbox"][3] == max(box[3] for box in tops)
    ids = {region["id"] for region in result["regions"] if region["text"] in rows}
    assert len(ids) == 2 and ids <= set(block_payload(view)["region_ids"])


def test_TITLE_WRAP_two_wrapped_titles_stay_two_consents(analyse):  # noqa: F811
    s = phone(390)
    for case in ("mandatory-general", "optional-provision"):
        consent(s, TITLES[case][0])
    blocks = [block for block in analyse(s)["blocks"] if not block.is_master]
    assert [(block.type, compact(block.header_text)) for block in blocks] == [("B", compact(TITLES["mandatory-general"][0])), ("C", compact(TITLES["optional-provision"][0]))]


# ----- 대조: 합치지 않는다 -----------------------------------------------------------------
@pytest.mark.parametrize("titles", [
    ["[선택] 강좌 소식 수신 동의", "[선택] 전시 초대 수신 동의"],
    ["[필수] 개인정보 수집·이용 동의", "[선택] 개인정보 제3자 제공 동의"],
    ["개인정보 수집·이용 동의", "개인정보 제3자 제공 동의"],
])
def test_TITLE_WRAP_consents_with_their_own_checkbox_stay_apart(titles, analyse):  # noqa: F811
    s = phone(390)
    for title in titles:
        top = s.y
        s.checkbox("unchecked", x=LEFT, size=52)
        s.y = top
        s.text(title, x=LABEL, size=SIZE, advance=False)
        s.y = top + 80   # 두 줄 제목의 줄 간격과 같다
    assert [compact(block.header_text) for block in analyse(s)["blocks"]] == [compact(title) for title in titles]


def test_TITLE_WRAP_checkbox_on_first_line_is_unchanged(analyse):  # noqa: F811
    s = phone(390)
    consent(s, TITLES["optional-general"][0], at="first")
    notice(s, GENERAL)
    assert [block.type for block in analyse(s)["blocks"]] == ["C"]


def test_TITLE_WRAP_description_line_is_not_title(analyse):  # noqa: F811
    """제목이 첫 줄에서 끝났으면 아래 줄은 설명이다. 제목에 붙이지 않고, 체크박스는 제목의 것이다."""
    s = phone(390)
    consent(s, ["[선택] 강좌 소식 수신 동의", "새 강좌가 열리면 문자로 알려 드립니다"])
    notice(s, GENERAL)
    blocks = analyse(s)["blocks"]
    assert [(block.type, compact(block.header_text)) for block in blocks] == [("C", compact("[선택] 강좌 소식 수신 동의"))]


def test_TITLE_WRAP_label_is_title_even_when_description_starts_a_little_left(analyse):  # noqa: F811
    """표지 없는 제목 + 설명 줄: 설명 줄의 글자 영역이 몇 px 왼쪽에서 시작해도 체크박스는 제목의 것이다."""
    s = phone(390)
    consent(s, ["강좌 소식 수신 동의", "새 강좌가 열리면 문자로 알려 드립니다"])
    s.lines[1] = (s.lines[1][0], (s.lines[1][1][0] - 6, *s.lines[1][1][1:]))
    top = s.y
    consent(s, ["전시 초대 수신 동의", "전시가 열리면 문자로 알려 드립니다"])
    assert top > 0
    assert [compact(block.header_text) for block in analyse(s)["blocks"]] == ["강좌소식수신동의", "전시초대수신동의"]


def test_TITLE_WRAP_line_with_another_tag_is_another_title(analyse):  # noqa: F811
    s = phone(390)
    consent(s, ["[필수] 강좌 신청 정보 확인", "[선택] 강좌 소식 수신 동의"])
    headers = [compact(block.header_text) for block in analyse(s)["blocks"]]
    assert compact("[선택] 강좌 소식 수신 동의") in headers
    assert not any("확인[선택]" in header for header in headers)
