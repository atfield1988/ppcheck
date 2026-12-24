"""투명 배경 캡처는 흰 바탕에 합친 뒤 읽는다(TRANSPARENT-BACKGROUND, 2026-12-24 사용자 지시 묶음 5-3, 외부 감사 검증 IA-34).

원리: 투명한 곳에는 색이 없다. 그대로 RGB로 바꾸면 투명한 곳에 남아 있던 값(보통 검정)이 바탕이 되어 검은 글씨가 사라지고, '다크 모드' 안내가 잘못 나온다.
투명한 화소는 흰 바탕에 합친다. 불투명한 캡처는 한 화소도 달라지지 않는다. 흰 바탕에 합쳐도 읽은 글자가 0줄이면(흰 글씨) 기존 안내를 낸다.
"""
from __future__ import annotations

import io

import numpy as np
import pytest
from PIL import Image

from app.services import offline, pipeline
from screens import Screen, standard_screen
from test_api_e2e import PROJECT, VERSIONS, client, ocr, upload  # noqa: F401  (fixture)


def transparent(screen: Screen, letters=None) -> Image.Image:
    """화면의 흰 바탕을 투명하게(숨은 색은 검정) 바꾼 RGBA 그림. letters 를 주면 글자색을 그 색으로 바꾼다."""
    pixels = np.asarray(screen.image.convert("RGB")).astype(np.int32)
    alpha = 255 - pixels.min(axis=2)   # 흰색 0, 검정 255
    colour = np.zeros_like(pixels) if letters is None else np.full_like(pixels, letters)
    if letters is None:   # 흰 바탕에 합치면 원래 색이 되는 글자색
        solid = alpha > 0
        colour[solid] = np.clip(np.rint((pixels[solid] - (255 - alpha[solid])[:, None]) * 255.0 / alpha[solid][:, None]), 0, 255)
    return Image.fromarray(np.dstack([colour, alpha]).astype(np.uint8), "RGBA")


def black_letters() -> Screen:
    s = Screen(height=640)
    s.fg = (0, 0, 0)
    s.labelled_checkbox("unchecked", "[선택] 전시회 소식 수집·이용 동의")
    for line in ("수집 목적: 전시회 관람 후기 정리", "수집 항목: 이름", "보유 기간: 전시회 종료일로부터 1개월", "동의를 거부하실 수 있으며, 거부하셔도 불이익이 없습니다."):
        s.text(line)
    return s


def palette(screen: Screen) -> Image.Image:
    """색상표 PNG: 흰색 칸이 투명이다."""
    image = screen.image.convert("P", palette=Image.Palette.ADAPTIVE, colors=32)
    white = min(range(32), key=lambda index: -sum(image.getpalette()[index * 3:index * 3 + 3]))
    image.info["transparency"] = white
    return image


def gray_alpha(screen: Screen) -> Image.Image:
    gray = np.asarray(screen.image.convert("L")).astype(np.int32)
    return Image.fromarray(np.dstack([np.zeros_like(gray), 255 - gray]).astype(np.uint8), "LA")


def saved(tmp_path, image: Image.Image, name: str = "capture.png"):
    path = tmp_path / name
    options = {"transparency": image.info["transparency"]} if image.mode == "P" else {}
    image.save(path, "PNG", **options)
    return path


@pytest.mark.parametrize("make", [transparent, palette, gray_alpha], ids=["rgba", "palette", "gray_alpha"])
def test_TRANSPARENT_BACKGROUND_is_white(tmp_path, make):
    screen = black_letters()
    loaded = pipeline.load_image(saved(tmp_path, make(screen)))
    assert tuple(loaded[5, 5]) == (255, 255, 255)
    assert np.abs(loaded.astype(int) - screen.array().astype(int)).max() <= (40 if make is palette else 2)


def test_TRANSPARENT_BACKGROUND_part_of_the_screen(tmp_path):
    """팝업 바깥만 투명하거나 그림자가 반투명이어도 같은 원리다."""
    image = black_letters().image.convert("RGBA")
    pixels = np.array(image)
    pixels[:20, :] = (0, 0, 0, 0)          # 팝업 바깥
    pixels[20:30, :] = (0, 0, 0, 51)       # 그림자: 검정 20%
    loaded = pipeline.load_image(saved(tmp_path, Image.fromarray(pixels, "RGBA")))
    assert tuple(loaded[5, 5]) == (255, 255, 255) and abs(int(loaded[25, 5, 0]) - 204) <= 1


@pytest.mark.parametrize("mode", ["RGB", "RGBA", "P", "L"])
def test_TRANSPARENT_BACKGROUND_opaque_captures_do_not_change(tmp_path, mode):
    image = standard_screen().image.convert(mode)
    path = saved(tmp_path, Image.frombytes(image.mode, image.size, image.tobytes()) if mode != "P" else image) if mode != "P" else tmp_path / "opaque.png"
    if mode == "P":
        image.save(path, "PNG")
    before = np.asarray(Image.open(path).convert("RGB"))[:, :, ::-1]
    assert np.array_equal(pipeline.load_image(path), before)


def png(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def test_TRANSPARENT_BACKGROUND_is_not_dark_mode(client, ocr, tmp_path):
    import hashlib
    from app.services.ocr_provider import OcrLine
    screen = black_letters()
    image = transparent(screen)
    loaded = pipeline.load_image(saved(tmp_path, image))
    ocr.known[hashlib.sha256(loaded.tobytes()).hexdigest()] = [OcrLine(text, box, 0.99) for text, box in screen.lines]
    project = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    assert upload(client, project, png(image)).status_code == 201
    analysis = client.get(f"/api/v1/analyses/{client.post(f'/api/v1/projects/{project}/analyses', json=VERSIONS).json()['id']}").json()
    assert analysis["status"] in ("needs_review", "completed") and not analysis["pages"][0].get("dark_background")
    assert "dark_mode_unsupported" not in [notice["code"] for notice in analysis["notices"]]


@pytest.mark.ocr
def test_TRANSPARENT_BACKGROUND_reads_the_same_letters(tmp_path):
    """검은 글씨 투명 PNG도 흰 바탕 캡처와 같은 글자·체크 상태·판정이 나온다."""
    screen = black_letters()
    white = offline.analyse_files([saved(tmp_path, screen.image, "white.png")])
    clear = offline.analyse_files([saved(tmp_path, transparent(screen), "clear.png")])

    def rows(result):
        return ([region["text"] for region in result["regions"]], [region["visual_features"].get("checked") for region in result["regions"] if region["kind"] == "control"],
                [(finding["rule_id"], finding["status"]) for finding in result["findings"]])
    assert rows(clear) == rows(white) and len(rows(white)[0]) >= 5


@pytest.mark.ocr
def test_TRANSPARENT_BACKGROUND_white_letters_are_reported_as_unread(tmp_path):
    """흰 글씨 투명 PNG는 흰 바탕에서 보이지 않는다. 읽은 글자가 0줄이면 그 장을 점검하지 못했다고 알린다."""
    path = saved(tmp_path, transparent(black_letters(), letters=(255, 255, 255)))
    result = offline.analyse_files([path])
    assert not [region for region in result["regions"] if region["kind"] == "text"]
    pages = [{"page_index": 0, "asset_id": "a"}]
    codes = [notice["code"] for notice in pipeline.analysis_notices(pages, None, [], result["regions"])]
    assert "page_without_text" in codes and "dark_mode_unsupported" not in codes
