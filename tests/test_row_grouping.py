"""한 행으로 묶는 허용치는 캡처 전체 높이가 아니라 글자 높이로 정한다(2026-12-24 사용자 지시 묶음 3, 외부 감사 검증 IA-28). OCR 없음.

원리(ROW-LETTER-HEIGHT): 같은 화면은 아래에 무엇이 얼마나 이어지든 같은 행으로 읽힌다. 전에는 허용치가 전체 높이의 0.5%라, 긴 문서(또는 여러 장을
이어 붙인 분석)에서는 위아래 줄이 한 행으로 묶여 고지 칸을 놓치거나 다른 칸의 값을 읽었다.
- 변형: 아래가 빈 긴 캡처, 아래에 다른 문단이 이어지는 긴 캡처, 여러 장 / '라벨: 값' 줄, 라벨 열 표, 머리글 행 표 / 배율.
대조: 같은 행의 칸은 글자 크기가 달라 가운데가 조금 어긋나도 그대로 한 행이고, 칸 안에서 줄이 바뀐 위아래 줄은 한 행이 아니다.
"""
from __future__ import annotations

import pytest

from app.services import offline
from app.services.layout_cluster import cluster_rows
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen

TITLE = "[선택] 독서 모임 후기 수집·이용 동의"
REFUSAL = "동의를 거부할 권리가 있으며, 거부하셔도 불이익이 없습니다."
LINES = ("수집 목적: 모임 운영 방식 분석", "수집 항목: 이름, 참여 횟수", "보유 기간: 모임 종료일로부터 6개월")
CELLS = (("수집 목적", "모임 운영 방식 분석"), ("수집 항목", "이름, 참여 횟수"), ("보유 기간", "모임 종료일로부터 6개월"))


def lines(s: Screen) -> None:
    for value in LINES:
        s.text(value, size=22)


def label_table(s: Screen) -> None:
    for label, value in CELLS:
        s.text(label, x=40, size=22, advance=False)
        s.text(value, x=280, size=22)


def header_table(s: Screen) -> None:
    for row in zip(*CELLS):
        for x, value in zip((40, 330), row):
            s.text(value, x=x, size=22, advance=False)
        s.text(row[2], x=600, size=22)


BODIES = {"lines": lines, "label_table": label_table, "header_table": header_table}


def screen(body, height: int, filler: int = 0) -> Screen:
    s = Screen(width=900, height=height)
    s.checkbox("unchecked", size=24)
    s.text(TITLE, x=86, size=24)
    body(s)
    s.text(REFUSAL, size=22)
    if filler:
        s.separator()
        s.text("시설 이용 안내", size=28)
        for number in range(1, filler + 1):
            s.text(f"{number}번 열람실은 평일 저녁까지 운영하며 휴관일은 게시판으로 알립니다.", size=22)
    return s


@pytest.fixture()
def analyse(tmp_path, monkeypatch):
    def run(*screens: Screen):
        paths, by_height = [], {}
        for index, item in enumerate(screens):
            paths.append(tmp_path / f"page{index}.png")
            item.image.save(paths[-1])
            by_height[item.image.height] = [OcrLine(text, bbox, 0.99) for text, bbox in item.lines]
        monkeypatch.setattr(offline, "get_provider", lambda: FakeOcrProvider(lambda image: by_height[image.shape[0]]))
        return offline.analyse_files(paths)
    return run


def first_consent(result) -> tuple:
    """맨 위 동의의 고지 칸 값과 판정(뒤에 이어지는 문단은 비교하지 않는다)."""
    view = next(view for view in result["blocks"] if "독서 모임" in (view.header_text or ""))
    slots = {name: slot["value"] for name, slot in view.slots.items()}
    return slots, sorted((finding["rule_id"], finding["status"]) for finding in result["findings"] if finding["consent_block_id"] == view.id)


@pytest.mark.parametrize("body", sorted(BODIES))
def test_ROW_LETTER_HEIGHT_blank_space_below_changes_nothing(body, analyse):
    slots, verdicts = first_consent(analyse(screen(BODIES[body], 700)))
    assert {"purpose", "items", "retention_period"} <= set(slots)
    assert first_consent(analyse(screen(BODIES[body], 9000))) == (slots, verdicts)


@pytest.mark.parametrize("body", sorted(BODIES))
def test_ROW_LETTER_HEIGHT_long_document_below_changes_nothing(body, analyse):
    expected = first_consent(analyse(screen(BODIES[body], 1200, filler=3)))
    assert first_consent(analyse(screen(BODIES[body], 9000, filler=60))) == expected


@pytest.mark.parametrize("body", sorted(BODIES))
def test_ROW_LETTER_HEIGHT_more_pages_change_nothing(body, analyse):
    """여러 장은 이어 붙인 높이로 계산하므로 장마다 짧아도 같은 문제가 난다."""
    def guide(height: int, filler: int) -> Screen:
        s = Screen(width=900, height=height)
        for number in range(1, filler + 1):
            s.text(f"{number}번 열람실은 평일 저녁까지 운영하며 휴관일은 게시판으로 알립니다.", size=22)
        return s
    expected = first_consent(analyse(screen(BODIES[body], 700), guide(600, 3)))
    assert first_consent(analyse(screen(BODIES[body], 700), *(guide(2400 + n, 3) for n in range(4)))) == expected


def boxes(scale: float, *cells: tuple[float, float, str]) -> list[dict]:
    """(위, 아래, 글자) → 영역. 가로 위치는 적은 순서."""
    return [{"vy1": top * scale, "vy2": bottom * scale, "bbox": [index * 200 * scale, top * scale, (index * 200 + 150) * scale, bottom * scale], "text": text}
            for index, (top, bottom, text) in enumerate(cells)]


def grouped(regions) -> list[list[str]]:
    return [[region["text"] for region in row] for row in cluster_rows(regions)]


@pytest.mark.parametrize("scale", [1, 1.5, 2, 3, 4])
def test_ROW_LETTER_HEIGHT_same_grouping_at_every_scale(scale):
    """같은 행의 큰 글씨 칸과 작은 글씨 칸은 묶이고, 바로 아래 줄은 배율이 커져도 따로다."""
    regions = boxes(scale, (100, 124, "보유 기간"), (103, 129, "종료일로부터 6개월"), (130, 154, "아래 줄"), (160, 184, "그 아래 줄"))
    assert grouped(regions) == [["보유 기간", "종료일로부터 6개월"], ["아래 줄"], ["그 아래 줄"]]


@pytest.mark.parametrize("scale", [1, 2, 3])
def test_ROW_LETTER_HEIGHT_counterexample_wrapped_cell_lines_stay_apart(scale):
    regions = boxes(scale, (100, 122, "휴대전화번호, 이메일,"), (126, 148, "참여 횟수"))
    assert grouped(regions) == [["휴대전화번호, 이메일,"], ["참여 횟수"]]
