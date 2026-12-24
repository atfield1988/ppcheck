"""큰 캡처는 줄이지 않고 나눠 읽는다(LARGE-CAPTURE-TILES, 2026-12-24 사용자 지시 묶음 5-1, 외부 감사 검증 IA-35·IA-13).

원리:
- OCR 엔진은 긴 변이 2,000px을 넘는 그림을 줄여서 읽는다. 폭 1440의 웹 화면을 3,600px까지 캡처하면 '[선택]'이 '[선력]'으로 읽혀 선택 동의가 필수로 바뀌었다. 긴 변이
  2,000px을 넘으면 폭과 높이의 비율과 관계없이 위아래로 나눠 원래 크기로 읽는다. 폭은 나누지 않는다(글줄이 세로로 잘린다).
- 조각은 겹쳐 읽는다. 경계에 걸친 줄은 온전히 읽은 쪽을 쓰고, 어느 쪽도 온전히 읽지 못했으면 버리지 않는다. 겹친 곳의 줄은 한 번만 남긴다.
"""
from __future__ import annotations

import sys
import types

import numpy as np
import pytest

from app import config
from app.services import offline, ocr_provider
from app.services.ocr_provider import OcrLine, RapidOcrProvider, merge_tiled, tile_spans
from screens import Screen

TILE, OVERLAP = 1800, 240


class Recorder(RapidOcrProvider):
    """엔진 대신 조각의 크기를 적는다."""

    def __init__(self) -> None:
        super().__init__()
        self.shapes: list[tuple[int, int]] = []

    def _run(self, image):
        self.shapes.append(image.shape[:2])
        return []


@pytest.mark.parametrize("width, height", [(1440, 3600), (1440, 4200), (1440, 4320), (1080, 2340), (2560, 2400), (3000, 2001), (1999, 5000), (2000, 2001)])
def test_LARGE_CAPTURE_TILES_any_ratio(width, height):
    reader = Recorder()
    reader.recognize(np.zeros((height, width, 3), np.uint8))
    assert len(reader.shapes) >= 2 and all(shape[0] <= TILE and shape[1] == width for shape in reader.shapes), reader.shapes
    assert sum(shape[0] for shape in reader.shapes) >= height + OVERLAP * (len(reader.shapes) - 1)


@pytest.mark.parametrize("width, height", [(1440, 2000), (2000, 2000), (900, 1100), (1999, 400)])
def test_LARGE_CAPTURE_TILES_small_captures_are_read_whole(width, height):
    reader = Recorder()
    reader.recognize(np.zeros((height, width, 3), np.uint8))
    assert reader.shapes == [(height, width)]


@pytest.mark.parametrize("width, height", [(2880, 1700), (3840, 1080)])
def test_LARGE_CAPTURE_TILES_width_is_not_split(width, height):
    reader = Recorder()
    reader.recognize(np.zeros((height, width, 3), np.uint8))
    assert reader.shapes == [(height, width)]


def test_LARGE_CAPTURE_TILES_very_wide_captures_use_shorter_tiles():
    """조각 하나의 넓이를 제한한다 — 메모리는 조각 넓이에 비례한다."""
    reader = Recorder()
    reader.recognize(np.zeros((3000, 12000, 3), np.uint8))
    assert len(reader.shapes) >= 3 and all(high * wide <= config.thresholds()["ocr"]["tile_max_pixels"] for high, wide in reader.shapes), reader.shapes


def test_LARGE_CAPTURE_TILES_engine_does_not_shrink(monkeypatch):
    """폭이 2,000px을 넘는 조각도 엔진이 줄이지 않는다."""
    given = {}
    fake = types.SimpleNamespace(LangRec=types.SimpleNamespace(KOREAN=1), ModelType=types.SimpleNamespace(MOBILE=1), OCRVersion=types.SimpleNamespace(PPOCRV5=1), RapidOCR=lambda params: given.update(params))
    monkeypatch.setitem(sys.modules, "rapidocr", fake)
    reader = RapidOcrProvider()
    monkeypatch.setattr(reader, "_paths", lambda: {"det": "det", "rec": "rec"})
    reader._load()
    assert given["Global.max_side_len"] * 200 >= config.MAX_IMAGE_PIXELS


# ----- 경계 -------------------------------------------------------------------------------------
def read(lines: list[OcrLine], height: int) -> list[OcrLine]:
    """그림의 줄들을 조각마다 보이는 만큼 읽는다(잘린 줄은 보이는 부분만)."""
    tiles = []
    for top, bottom in tile_spans(height, TILE, OVERLAP):
        seen = [OcrLine(line.text, (line.bbox[0], max(line.bbox[1], top) - top, line.bbox[2], min(line.bbox[3], bottom) - top), line.confidence)
                for line in lines if min(line.bbox[3], bottom) - max(line.bbox[1], top) >= 6]
        tiles.append((top, bottom, seen))
    return merge_tiled(tiles)


@pytest.mark.parametrize("line_height", [20, 60, 236, 250, 300, 420])
def test_LARGE_CAPTURE_TILES_no_line_is_lost_at_a_border(line_height):
    for y in range(1400, 1900, 5):
        merged = read([OcrLine("큰 제목", (40.0, float(y), 900.0, float(y + line_height)), 0.9)], 4000)
        assert [line.text for line in merged] == ["큰 제목"], (y, merged)
        if line_height <= OVERLAP - 4:
            assert merged[0].bbox[1::2] == (y, y + line_height), (y, merged)


@pytest.mark.parametrize("upper, lower", [
    (["수집 항목 이름, 이메일"], ["수집 항목", "이름, 이메일"]),
    (["수집 항목", "이름, 이메일"], ["수집 항목 이름, 이메일"]),
    (["[선택]", "소식 수신 동의"], ["[선택] 소식 수신", "동의"]),
])
@pytest.mark.parametrize("better", ["upper", "lower"])
def test_LARGE_CAPTURE_TILES_differently_split_lines_are_kept_once(upper, lower, better):
    def boxes(texts: list[str], top: float, confidence: float) -> list[OcrLine]:
        total, x, out = sum(len(text) for text in texts), 40.0, []
        for text in texts:
            width = 600 * len(text) / total
            out.append(OcrLine(text, (x, top, x + width - 6, top + 30), confidence))
            x += width
        return out
    tiles = [(0, 1800, boxes(upper, 1650.0, 0.95 if better == "upper" else 0.8)), (1560, 3360, boxes(lower, 91.0, 0.95 if better == "lower" else 0.8))]
    assert [line.text for line in merge_tiled(tiles)] == (upper if better == "upper" else lower)


def test_LARGE_CAPTURE_TILES_neighbouring_lines_stay():
    lines = [OcrLine(f"줄 {index}", (40.0, 1500.0 + index * 34, 700.0, 1530.0 + index * 34), 0.9) for index in range(16)]
    assert [line.text for line in read(lines, 4000)] == [line.text for line in lines]


# ----- 실제 OCR ----------------------------------------------------------------------------------
@pytest.mark.ocr
@pytest.mark.parametrize("height", [3600, 4200])
def test_LARGE_CAPTURE_TILES_small_letters_in_a_long_page(height, tmp_path):
    """폭 1440 웹 화면을 길게 캡처해도 작은 글씨의 '[선택]'을 읽어 선택 동의로 심사한다."""
    s = Screen(width=1440, height=height)
    s.checkbox("unchecked", x=40, size=16)
    s.text("[선택] 도자기 교실 후기 정보 수집·이용 동의", x=66, size=14)
    for value in ("수집 목적: 후기 공모전 심사", "수집 항목: 이름, 작품 사진", "보유 기간: 공모전 종료일로부터 1개월", "동의를 거부하실 수 있으며, 거부하셔도 불이익이 없습니다."):
        s.text(value, size=14)
    s.separator()
    for number in range(1, (height - s.y) // 27 - 1):
        s.text(f"{number}. 도자기 교실은 매주 토요일에 열리며 재료와 앞치마는 공방에서 준비합니다.", size=14)
    path = tmp_path / "long.png"
    s.image.save(path)
    result = offline.analyse_files([path])
    block = next(view for view in result["blocks"] if not view.skip_code)
    assert block.type == "C" and "[선택]" in block.header_text, block.header_text
    assert {"purpose", "items", "retention_period", "refusal_right"} <= set(block.slots), sorted(block.slots)
    texts = [region["text"] for region in result["regions"] if region["kind"] == "text"]
    assert len(texts) == len(set(texts)), "같은 줄이 두 번 남았다"
