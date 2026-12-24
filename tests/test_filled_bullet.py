"""채운 글머리('■'·'●')와 동의 수단(2026-12-24 사용자 지시 A-1, 묶음 6에서 발견).

원리(FILLED-BULLET): 속까지 한 색으로 채운 사각형·원은 글머리일 수도 있고 종이 양식의 선택 표시일 수도 있다. 같은 줄이 동의 문구
('…동의합니다'·'동의'·'예' 같은 선택지)이거나 동의 이름에 [필수]·[선택] 표지가 붙었거나, 같은 줄에 비어 있는 '□'·'○'가 있을 때만 동의 수단이다.
제목과 목록의 글머리는 동의 수단이 아니다. 전에는 '■ 개인정보 수집·이용 동의' 제목의 '■'를 선택된 체크박스로 보아 동의 수단이 있는 것으로 판정했다.
속이 비었거나(테두리·흰 ✓·라디오의 틈) 다른 색이 섞인 컨트롤은 이 원리와 관계없다.
"""
from __future__ import annotations

import numpy as np
import pytest

from app.services import layout_cluster as layout
from app.services.ocr_provider import OcrLine
from screens import Screen
from test_table_blank_cells import analyse, found  # noqa: F401 (analyse 는 fixture)

BLACK, BLUE, GRAY = (20, 20, 20), (0, 82, 204), (120, 120, 120)
NOTICE = ("수집 목적: 공방 만족도 조사", "수집 항목: 이름, 이용 날짜", "보유 기간: 동의일로부터 6개월", "동의를 거부할 권리가 있으며, 거부하셔도 불이익이 없습니다.")


def bullet(s: Screen, shape: str, color=BLACK, x: int = 40, size: int = 20) -> None:
    box = [x, s.y + 5, x + size, s.y + 5 + size]
    (s.draw.rectangle if shape == "square" else s.draw.ellipse)(box, fill=color)


def bulleted(s: Screen, value: str, shape: str = "square", color=BLACK, read: bool = False, x: int = 40) -> None:
    """글머리 + 글. read: OCR 이 글머리까지 한 줄로 읽음."""
    y = s.y
    bullet(s, shape, color, x)
    box = s.text(value, x=x + 32, size=24)
    if read:
        s.lines[-1] = (("■ " if shape == "square" else "● ") + value, (x - 2.0, min(box[1], y + 3.0), *box[2:]))


def controls_of(s: Screen) -> list[bool | None]:
    regions, _ = layout.extract_page(np.asarray(s.image)[:, :, ::-1].copy(), [OcrLine(text, bbox, 0.99) for text, bbox in s.lines], "a", 0)
    return [region["visual_features"]["checked"] for region in regions if region["kind"] == "control"]


STYLES = {"black-square": ("square", BLACK), "blue-square": ("square", BLUE), "gray-circle": ("circle", GRAY), "black-circle": ("circle", BLACK)}
TITLES = {"consent-name": "공방 이용 후기 수집·이용 동의", "notice-name": "공방 이용 개인정보 처리 안내", "tagged-notice": "[필수] 공방 이용 개인정보 처리 안내", "chapter": "개인정보 제3자 제공"}
ITEMS = {"sentence": "모은 자료는 조사 목적으로만 씁니다.", "items": "수집 항목: 이름(필수), 주소(선택)", "tagged-items": "[필수] 이름, 이용 날짜", "tagged-label": "[필수] 수집 항목: 이름", "words": "이름, 이용 날짜", "refusal": "동의를 거부할 권리가 있습니다."}


@pytest.mark.parametrize("read", [False, True], ids=["apart", "read-together"])
@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("value", [*TITLES.values(), *ITEMS.values()], ids=[*TITLES, *ITEMS])
def test_FILLED_BULLET_title_and_list_bullets_are_not_controls(value, style, read):
    s = Screen(width=900, height=300)
    bulleted(s, value, *STYLES[style], read=read)
    s.text("보유 기간: 동의일로부터 6개월", size=24)
    assert controls_of(s) == []


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("where", ["title", "list", "both"])
def test_FILLED_BULLET_does_not_stand_for_consent(where, style, analyse):  # noqa: F811
    """글머리만 있는 동의 화면은 동의 수단이 있는 것으로 보지 않는다."""
    s = Screen(width=900, height=420)
    (bulleted if where != "list" else lambda s, value, *_: s.text(value, size=24))(s, TITLES["consent-name"], *STYLES[style])
    for value in NOTICE:
        (bulleted if where != "title" else lambda s, value, *_: s.text(value, size=24))(s, value, *STYLES[style])
    result = analyse(s)
    assert found(result, "CMN-05-01")[0] in ("needs_review", "deficient") and found(result, "CMN-05-02")[0] == "not_applicable"


@pytest.mark.parametrize("shape", ["square", "circle"])
def test_FILLED_BULLET_titles_still_separate_two_consents(shape, analyse):  # noqa: F811
    s = Screen(width=900, height=800)
    for title in ("[선택] 공방 이용 후기 수집·이용 동의", "[선택] 공방 소식 발송을 위한 개인정보 제3자 제공 동의"):
        s.text(title, size=24)
        for value in NOTICE:
            bulleted(s, value, shape)
    assert len(analyse(s)["blocks"]) == 2


# ----- 대조: 동의 수단으로 인정하는 채운 기호 ----------------------------------------------------
KEPT = {"statement": "위 내용에 동의합니다.", "short": "동의함", "tag-head": "[선택] 공방 소식 수신 동의", "tag-tail": "공방 이용 후기 수집·이용 동의 (필수)", "tag-only": "[선택] 공방 소식 받기", "bare": "동의"}


@pytest.mark.parametrize("read", [False, True], ids=["apart", "read-together"])
@pytest.mark.parametrize("style", ["black-square", "blue-square", "black-circle"])
@pytest.mark.parametrize("value", KEPT.values(), ids=KEPT)
def test_FILLED_BULLET_beside_consent_words_is_a_control(value, style, read):
    s = Screen(width=900, height=300)
    bulleted(s, value, *STYLES[style], read=read)
    s.text("보유 기간: 동의일로부터 6개월", size=24)
    assert controls_of(s) == [True]


@pytest.mark.parametrize("filled", [0, 1])
@pytest.mark.parametrize("shape", ["square", "circle"])
@pytest.mark.parametrize("options", [("동의", "미동의"), ("예", "아니오"), ("받겠습니다", "받지 않겠습니다")], ids=["consent", "yes-no", "own-words"])
def test_FILLED_BULLET_paired_with_an_empty_one_is_a_control(options, shape, filled):
    """종이 양식의 '■ 동의 □ 미동의'·'○ 예 ● 아니오'."""
    s = Screen(width=900, height=300)
    s.text("공방 이용 후기 수집·이용 동의", size=24)
    y = s.y
    for index, value in enumerate(options):
        x = 40 + 260 * index
        if index == filled:
            bullet(s, shape, x=x)
        else:
            (s.draw.rectangle if shape == "square" else s.draw.ellipse)([x, y + 5, x + 20, y + 25], outline=BLACK, width=2)
        s.text(value, x=x + 32, size=24, advance=False)
    assert controls_of(s) == [index == filled for index in (0, 1)]


@pytest.mark.parametrize("kind", ["ticked", "outline-ticked", "empty", "radio", "square-in-square"])
def test_FILLED_BULLET_other_controls_beside_a_plain_title(kind):
    """속이 한 색으로 차지 않은 컨트롤은 표지 없는 제목 옆에서도 그대로 동의 수단이다."""
    s = Screen(width=900, height=300)
    x, y = 40, s.y
    if kind in ("ticked", "outline-ticked", "empty"):
        s.checkbox({"ticked": "filled", "outline-ticked": "checked", "empty": "unchecked"}[kind])
    else:
        shape = s.draw.ellipse if kind == "radio" else s.draw.rectangle
        shape([x, y, x + 28, y + 28], outline=BLUE, width=3)
        shape([x + 7, y + 7, x + 21, y + 21], fill=BLUE)
    s.text(TITLES["consent-name"], x=86, size=24)
    assert controls_of(s) == [kind != "empty"]
