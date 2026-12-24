"""컨트롤 탐지와 선택 상태(2026-12-24 사용자 지시 묶음 6 d, 외부 감사 검증 IA-33·IA-40·IA-141).

- CONTROL-AREA-RATIO: 컨트롤 넓이 상한은 글자 높이에 대한 비율이다. 전에는 10000px 고정이라 같은 화면을 3배율로 캡처하면 토글이 후보에서 빠졌다.
- DECLINE-OPTION: '동의함 / 동의하지 않음'에서 '동의하지 않음'이 선택된 것은 동의를 미리 선택한 것이 아니다. 두 선택지의 상태로 어느 쪽이
  선택됐는지 알 수 없으면(한쪽만 보임, 둘 다 선택됨, 한쪽 판정 불가) 확인필요다.
- CHECK-GLYPH-LINE: OCR 이 글자로 읽은 줄 앞의 ✓('√ [선택] …')도 그림으로 찾은 ✓ 아이콘(check_icon)과 같은 동의 수단이고 선택 상태는 알 수 없다.
"""
from __future__ import annotations

import numpy as np
import pytest

from app.services import layout_cluster as layout
from app.services.ocr_provider import OcrLine
from screens import Screen
from test_table_blank_cells import analyse, found  # noqa: F401 (analyse 는 fixture)

GREEN, OFF, WHITE, BLUE = (52, 199, 89), (233, 233, 234), (255, 255, 255), (0, 82, 204)


def controls_of(s: Screen) -> list[tuple[str, bool | None]]:
    regions, _ = layout.extract_page(np.asarray(s.image)[:, :, ::-1].copy(), [OcrLine(text, bbox, 0.99) for text, bbox in s.lines], "a", 0)
    return [(region["visual_features"]["control_type"], region["visual_features"]["checked"]) for region in regions if region["kind"] == "control"]


# ---- CONTROL-AREA-RATIO -------------------------------------------------------------------------------------------------------------
TOGGLES = {"51x31": (51, 31), "52x32": (52, 32), "60x32": (60, 32), "44x24": (44, 24)}   # 화면 단위(1배율 px)


def toggle_page(shape: tuple[int, int], scale: float, on: bool, size: int = 16, title: str = "[선택] 새 강좌와 전시 소식 알림 수신 동의") -> Screen:
    s = Screen(width=int(430 * scale), height=int(260 * scale))
    s.y = int(24 * scale)
    w, h = (int(value * scale) for value in shape)
    x, middle = int(430 * scale) - w - int(16 * scale), s.y + int(size * scale * 0.6)
    y = middle - h // 2
    s.draw.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=GREEN if on else OFF)
    r, cx = h // 2 - max(2, int(2 * scale)), x + (w - h // 2 if on else h // 2)
    s.draw.ellipse([cx - r, middle - r, cx + r, middle + r], fill=WHITE, outline=None if on else (205, 205, 205))
    for value in (title, "수집 목적: 새 강좌 만족도 조사", "수집 항목: 이름, 연락처", "보유 기간: 동의일로부터 1년", "동의를 거부할 권리가 있으며, 거부해도 불이익이 없습니다."):
        s.text(value, x=int(16 * scale), size=round(size * scale))
    return s


@pytest.mark.parametrize("on", [True, False], ids=["on", "off"])
@pytest.mark.parametrize("scale", [1, 2, 3, 4])
@pytest.mark.parametrize("shape", TOGGLES)
def test_CONTROL_AREA_RATIO_same_toggle_at_every_scale(shape, scale, on):
    assert controls_of(toggle_page(TOGGLES[shape], scale, on)) == [("toggle", on)]


@pytest.mark.parametrize("on,status", [(True, "needs_review"), (False, "conforming")])
def test_CONTROL_AREA_RATIO_high_density_verdict(on, status, analyse):  # noqa: F811
    result = analyse(toggle_page(TOGGLES["51x31"], 3, on))
    assert found(result, "CMN-05-01")[0] == "conforming" and found(result, "CMN-05-02")[0] == status


@pytest.mark.parametrize("on", [True, False], ids=["on", "off"])
@pytest.mark.parametrize("leading", [1.5, 1.8])
@pytest.mark.parametrize("scale", [1, 2, 3])
def test_CONTROL_AREA_RATIO_toggle_beside_a_two_line_title(scale, leading, on, analyse):  # noqa: F811
    """토글이 두 줄 제목의 가운데 높이에 있어도 그 제목의 동의 수단이다."""
    s = Screen(width=430 * scale, height=300 * scale)
    top, size, w, h = 24 * scale, 16 * scale, 51 * scale, 31 * scale
    for index, value in enumerate(("[선택] 새 강좌와 전시 소식 알림을 위한", "개인정보 수집·이용 동의")):
        s.y = top + index * int(size * leading)
        s.text(value, x=size, size=size, advance=False)
    x, y = 350 * scale, int((s.lines[0][1][1] + s.lines[1][1][3]) / 2 - h / 2)
    s.draw.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=GREEN if on else OFF)
    r, cx = h // 2 - 2 * scale, x + (w - h // 2 if on else h // 2)
    s.draw.ellipse([cx - r, y + h // 2 - r, cx + r, y + h // 2 + r], fill=WHITE, outline=None if on else (205, 205, 205))
    s.y = top + 4 * size
    for value in ("수집 목적: 새 강좌 만족도 조사", "수집 항목: 이름, 연락처", "보유 기간: 동의일로부터 1년", "동의를 거부할 권리가 있으며, 거부해도 불이익이 없습니다."):
        s.text(value, x=size, size=size)
    assert found(analyse(s), "CMN-05-02")[0] == ("needs_review" if on else "conforming")


@pytest.mark.parametrize("scale", [1, 3])
def test_CONTROL_AREA_RATIO_large_picture_is_not_a_control(scale):
    """대조: 글자 높이에 비해 큰 그림(섬네일·배너)은 어느 배율에서도 컨트롤이 아니다."""
    s = Screen(width=430 * scale, height=260 * scale)
    s.y = 90 * scale
    s.draw.rounded_rectangle([300 * scale, 70 * scale, 410 * scale, 130 * scale], radius=8 * scale, fill=(120, 170, 210))
    for value in ("[선택] 새 강좌 소식 수신 동의", "보유 기간: 동의일로부터 1년"):
        s.text(value, x=16 * scale, size=16 * scale)
    assert controls_of(s) == []


# ---- DECLINE-OPTION -----------------------------------------------------------------------------------------------------------------
def radio(s: Screen, x: int, state: bool | None, size: int = 26) -> None:
    y = s.y
    s.draw.ellipse([x, y, x + size, y + size], outline=(90, 90, 90) if not state else BLUE, width=3)
    if state:
        s.draw.ellipse([x + 5, y + 5, x + size - 5, y + size - 5], fill=BLUE)
    elif state is None:
        s.draw.ellipse([x + 5, y + 5, x + size - 5, y + size - 5], fill=(205, 205, 205))


OPTIONS = {"consent": ("동의함", "동의하지 않음"), "yes-no": ("예", "아니오"), "sentence": ("위 내용에 동의합니다", "위 내용에 동의하지 않습니다"), "refuse": ("동의", "거부")}


def choice_page(options: tuple[str, str], states: tuple, placement: str = "row", hidden: int | None = None) -> Screen:
    """placement: row(한 줄) | reversed(거부 선택지가 먼저) | column(두 줄). hidden: 글자 'O'로 읽혀 컨트롤로 잡히지 않는 선택지."""
    s = Screen(width=900, height=520)
    for value in ("[선택] 공방 이용 후기 조사를 위한 개인정보 수집·이용 동의", "수집 목적: 공방 만족도 조사", "수집 항목: 이름, 이용 날짜", "보유 기간: 동의일로부터 6개월",
                  "동의를 거부할 권리가 있으며, 거부하셔도 불이익이 없습니다."):
        s.text(value, size=22)
    order = [1, 0] if placement == "reversed" else [0, 1]
    for place, index in enumerate(order):
        x = 40 + (0 if placement == "column" else 360 * place)
        radio(s, x, states[index])
        if hidden == index:
            s.lines.append(("O", (float(x - 2), float(s.y - 2), float(x + 28), float(s.y + 28))))
        s.text(options[index], x=x + 40, size=22, advance=placement == "column")
    return s




@pytest.fixture()
def judge(tmp_path, monkeypatch):
    """(화면, 캡처 상태) → CMN-05-02 상태와 사유."""
    from app.services import offline
    from app.services.ocr_provider import FakeOcrProvider

    def run(screen: Screen, state: str = "initial") -> tuple[str, str]:
        path = tmp_path / "choice.png"
        screen.image.save(path)
        monkeypatch.setattr(offline, "get_provider", lambda: FakeOcrProvider([OcrLine(text, bbox, 0.99) for text, bbox in screen.lines]))
        return found(offline.analyse_files([path], capture_states=[state]), "CMN-05-02")
    return run


@pytest.mark.parametrize("state,status", [("initial", "conforming"), ("unknown", "conforming"), ("after_interaction", "needs_review")])
@pytest.mark.parametrize("placement", ["row", "reversed", "column"])
@pytest.mark.parametrize("options", OPTIONS)
def test_DECLINE_OPTION_selected_is_not_preselected_consent(options, placement, state, status, judge):
    """'동의하지 않음'이 선택돼 있으면 동의가 선택되지 않은 상태다(조작 후 캡처는 최초 상태를 알 수 없어 확인필요 그대로)."""
    assert judge(choice_page(OPTIONS[options], (False, True), placement), state)[0] == status


@pytest.mark.parametrize("state,status", [("initial", "violation"), ("unknown", "needs_review")])
@pytest.mark.parametrize("placement", ["row", "reversed", "column"])
@pytest.mark.parametrize("options", OPTIONS)
def test_DECLINE_OPTION_agree_selected_stays(options, placement, state, status, judge):
    """대조: '동의함'이 선택돼 있으면 전과 같다."""
    assert judge(choice_page(OPTIONS[options], (True, False), placement), state)[0] == status


@pytest.mark.parametrize("options", OPTIONS)
def test_DECLINE_OPTION_none_selected_is_conforming(options, judge):
    assert judge(choice_page(OPTIONS[options], (False, False)))[0] == "conforming"


@pytest.mark.parametrize("states,hidden", [((True, True), None), ((None, True), None), ((True, None), None), ((None, False), None), ((True, False), 0), ((False, False), 0)],
                         ids=["both", "agree-unknown", "decline-unknown", "agree-unknown-decline-off", "agree-read-as-letter", "agree-read-as-letter-off"])
@pytest.mark.parametrize("placement", ["row", "column"])
def test_DECLINE_OPTION_unclear_choice_needs_review(states, hidden, placement, judge):
    """어느 쪽이 선택됐는지 알 수 없으면 확인필요다(위반도 적합도 아니다)."""
    status, reason = judge(choice_page(OPTIONS["consent"], states, placement, hidden))
    assert status == "needs_review" and "어느 쪽이 선택됐는지" in reason


def merged_page(first: str, second: str, state: bool, apart: bool) -> Screen:
    """첫 선택지의 라디오만 그림으로 잡히고, 둘째 라디오는 OCR 이 'O' 로 읽어 앞 글자에 붙인 화면('동의 O')."""
    s = choice_page((first, second), (state, False))
    s.lines = s.lines[:-2]
    y = float(s.y)
    s.lines += [(f"{first} O", (78.0, y, 428.0, y + 28)), (second, (438.0, y, 560.0, y + 28))] if apart else [(f"{first} O {second}", (78.0, y, 560.0, y + 28))]
    return s


@pytest.mark.parametrize("apart", [True, False], ids=["two-regions", "one-region"])
@pytest.mark.parametrize("first,second,state,status", [("동의", "미동의", False, "conforming"), ("동의", "미동의", True, "violation"), ("예", "아니오", False, "conforming"),
                                                       ("동의하지 않음", "동의함", True, "conforming"), ("동의하지 않음", "동의함", False, "needs_review")])
def test_DECLINE_OPTION_text_ends_at_its_own_option(first, second, state, status, apart, judge):
    """컨트롤의 글자는 자기 선택지까지다. 뒤에 붙어 읽힌 다른 선택지는 이 컨트롤의 것이 아니다."""
    assert judge(merged_page(first, second, state, apart))[0] == status


@pytest.mark.parametrize("states,status", [((False, True), "conforming"), ((True, False), "violation"), ((False, False), "conforming")])
def test_DECLINE_OPTION_labels_on_the_left(states, status, judge):
    """선택지 글자가 라디오의 왼쪽에 있는 배치('동의함 ○  동의하지 않음 ○')."""
    s = choice_page(("", ""), (None, None))
    s.draw.rectangle([0, s.y - 6, 900, s.y + 60], fill=(255, 255, 255))
    s.lines = [line for line in s.lines if line[0]]
    for x, word, state in ((40, "동의함", states[0]), (260, "동의하지 않음", states[1])):
        s.text(word, x=x, size=22, advance=False)
        radio(s, x + 150, state)
    assert judge(s)[0] == status


def test_DECLINE_OPTION_other_checkbox_is_judged_on_its_own(judge):
    """대조: 선택지 쌍 옆의 보통 체크박스가 미리 선택돼 있으면 그 체크박스는 위반 그대로다."""
    s = choice_page(OPTIONS["consent"], (False, True))
    s.y += 50
    s.labelled_checkbox("filled", "문자로 후기 요청 받기에 동의합니다", size=22)
    assert judge(s)[0] == "violation"


# ---- CHECK-GLYPH-LINE ---------------------------------------------------------------------------------------------------------------
GLYPH_TITLES = ["√ [선택] 공방 이용 후기 조사를 위한 개인정보 수집·이용 동의", "✓[선택] 후기 조사 개인정보 수집·이용 동의", "✔ 후기 조사를 위한 개인정보 수집·이용 동의(선택)"]


def ticked(s: Screen, value: str, separate: bool = False, box: bool = False) -> None:
    """✓ 를 선으로 그리고(저장소 글꼴에 ✓·✔ 가 없음) OCR 이 그 ✓ 를 글자로 읽은 줄. separate: ✓ 만 따로 읽음. box: ✓ 가 체크박스 안에 있음."""
    if box:
        s.checkbox("checked", x=40, size=28)
    else:
        s.draw.line([(42, s.y + 12), (49, s.y + 20), (62, s.y + 4)], fill=(20, 20, 20), width=3)
    mark, top = value[0], s.y
    rest = value[1:].strip()
    s.text(rest, x=80, size=22)
    if separate:
        s.lines.append((mark, (40.0, float(top), 64.0, float(top + 28))))
    else:
        s.lines[-1] = (f"{mark} {rest}", (38.0, *s.lines[-1][1][1:]))


def glyph_page(title: str, separate: bool = False, box: bool = False) -> Screen:
    s = Screen(width=900, height=420)
    ticked(s, title, separate, box)
    for value in ("수집 목적: 공방 만족도 조사", "수집 항목: 이름, 이용 날짜", "보유 기간: 동의일로부터 6개월", "동의를 거부할 권리가 있으며, 거부하셔도 불이익이 없습니다."):
        s.text(value, size=22)
    return s


@pytest.mark.parametrize("separate", [False, True], ids=["same-line", "own-region"])
@pytest.mark.parametrize("title", GLYPH_TITLES)
def test_CHECK_GLYPH_LINE_is_a_consent_control_of_unknown_state(title, separate, analyse):  # noqa: F811
    result = analyse(glyph_page(title, separate))
    assert found(result, "CMN-05-01")[0] == "conforming" and found(result, "CMN-05-02")[0] == "needs_review"


@pytest.mark.parametrize("separate", [False, True], ids=["same-line", "own-region"])
def test_CHECK_GLYPH_LINE_real_checkbox_keeps_its_state(separate, judge):
    """대조: 체크박스가 그림으로 잡혔으면 그 상태를 쓰고 ✓ 글자를 따로 세지 않는다."""
    status, reason = judge(glyph_page(GLYPH_TITLES[0], separate, box=True))
    assert status == "violation" and "판정할 수 없습니다" not in reason


@pytest.mark.parametrize("line", ["√ 수집 목적: 공방 만족도 조사", "✓ 수집 항목: 이름, 이용 날짜", "✔ 보유 기간: 동의일로부터 6개월", "√ 동의를 거부할 권리가 있으며, 거부하셔도 불이익이 없습니다."])
def test_CHECK_GLYPH_LINE_bullets_are_not_controls(line, analyse):  # noqa: F811
    """대조: 고지 칸·거부권 문장 앞의 ✓ 글머리는 동의 수단이 아니다."""
    s = Screen(width=900, height=420)
    rows = ["[선택] 후기 조사 개인정보 수집·이용 동의", "수집 목적: 공방 만족도 조사", "수집 항목: 이름, 이용 날짜", "보유 기간: 동의일로부터 6개월", "동의를 거부할 권리가 있으며, 거부하셔도 불이익이 없습니다."]
    rows = [line if line[2:] == row else row for row in rows]
    assert line in rows
    for value in rows:
        ticked(s, value) if value == line else s.text(value, size=22)
    assert found(analyse(s), "CMN-05-01")[0] != "conforming"
