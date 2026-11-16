from __future__ import annotations

import numpy as np
import pytest

from app import config
from app.services import image_features as features
from app.services import layout_cluster as layout
from app.services.ocr_provider import OcrLine, RapidOcrProvider, merge_tiled, tile_spans
from screens import BLUE, Screen, standard_screen


def analyse(screen: Screen):
    image = screen.array()
    lines = [OcrLine(text, bbox, 0.99) for text, bbox in screen.lines]
    regions, separators = layout.extract_page(image, lines, "asset-0", 0)
    regions = layout.apply_virtual_coordinates([regions], [(0.0, 0.0)])
    blocks = layout.build_blocks(regions, separators, image.shape[0])
    layout.apply_emphasis(regions, blocks)
    return regions, blocks, separators


def by_text(regions, needle):
    return next(region for region in regions if needle in region["text"])


@pytest.mark.parametrize("dark", [False, True])
def test_blocks_emphasis_and_checkboxes(dark):
    regions, blocks, separators = analyse(standard_screen(dark=dark))
    assert len(separators) == 2
    assert len(blocks) == 2
    assert [block["header"]["text"][:4] for block in blocks] == ["[필수]", "[선택]"]

    emphasized = by_text(regions, "회원 탈퇴 시까지")["visual_features"]
    assert emphasized["is_emphasized"] and emphasized["is_larger"] and emphasized["color_highlight"]
    assert emphasized["font_scale_ratio"] >= 1.2 and emphasized["color_distance"] >= 65
    plain = by_text(regions, "수집 항목")["visual_features"]
    assert not plain["is_emphasized"]
    assert not any(by_text(regions, text)["visual_features"]["has_underline"] for text in ("수집 목적", "제공 목적"))

    controls = [[region for region in block["regions"] if region["kind"] == "control"] for block in blocks]
    assert [len(items) for items in controls] == [1, 1]
    assert controls[0][0]["visual_features"]["checked"] is True
    assert controls[1][0]["visual_features"]["checked"] is False
    assert controls[0][0]["visual_features"]["control_type"] == "checkbox"
    assert by_text(regions, "회원가입 약관 동의")["_block"] is None


def test_bold_underline_and_control_states():
    s = Screen()
    s.labelled_checkbox("filled", "[필수] 서비스 이용 동의")
    s.text("으뜸 그룹의 그림 서비스 안내입니다")
    s.text("일반 본문 한 줄입니다")
    s.text("굵게 표시한 중요한 내용입니다", bold=True)
    s.text("밑줄로 표시한 중요한 내용입니다", underline=True)
    s.text("일반 본문 두 번째 줄입니다")
    s.text("O 0 ㅇ 으로 시작하는 줄입니다")
    s.separator()
    s.labelled_checkbox("faint", "[선택] 마케팅 정보 수신 동의")
    s.text("광고성 정보 수신에 동의합니다")
    regions, blocks, _ = analyse(s)
    assert len(blocks) == 2
    bold = by_text(regions, "굵게")["visual_features"]
    assert bold["is_bold"] and not bold["is_larger"] and not bold["has_underline"]
    underlined = by_text(regions, "밑줄로")["visual_features"]
    assert underlined["has_underline"] and underlined["is_emphasized"] and not underlined["is_bold"]
    for text in ("으뜸", "일반 본문 한 줄", "O 0"):
        assert not by_text(regions, text)["visual_features"]["is_emphasized"], text
    # 줄 맨 앞의 'O'는 빈 라디오 버튼과 픽셀로 구분되지 않으므로 미선택 컨트롤 후보로 남을 수 있다(재현율 우선).
    controls = [region for region in regions if region["kind"] == "control" and region.get("_label") is not None and "동의" in region["_label"]["text"]]
    assert [control["visual_features"]["checked"] for control in controls] == [True, None]


def test_agree_statement_layout_and_master_toggle():
    s = Screen()
    s.labelled_checkbox("unchecked", "전체 동의")
    s.separator()
    s.text("개인정보 수집·이용 안내")
    s.text("수집 목적: 상담 예약")
    s.text("수집 항목: 이름, 연락처")
    s.labelled_checkbox("unchecked", "동의합니다")
    s.text("개인정보 제3자 제공 안내")
    s.text("제공받는 자: 주식회사 가나다")
    s.text("제공 목적: 배송")
    s.labelled_checkbox("unchecked", "동의합니다")
    _, blocks, _ = analyse(s)
    assert [block["is_master"] for block in blocks] == [True, False, False]
    assert [sum(region["kind"] == "control" for region in block["regions"]) for block in blocks] == [1, 1, 1]
    assert "제3자" in blocks[2]["regions"][0]["text"]


def test_stitching_keeps_original_coordinates():
    top, bottom = Screen(height=500), Screen(height=500)
    top.text("[필수] 개인정보 수집·이용 동의")
    top.text("수집 목적: 회원 관리")
    bottom.text("보유 및 이용 기간: 1년")
    images = [top.array(), bottom.array()]
    pages = [layout.extract_page(image, [OcrLine(t, b, 0.99) for t, b in screen.lines], f"asset-{i}", i)[0] for i, (image, screen) in enumerate(zip(images, (top, bottom)))]
    offsets = layout.stitch_offsets(images)
    assert offsets == [(0.0, 0.0), (500.0, 0.0)]
    regions = layout.apply_virtual_coordinates(pages, offsets)
    blocks = layout.build_blocks(regions, [], 1000)
    assert len(blocks) == 1 and len(blocks[0]["regions"]) == 3
    second = by_text(regions, "보유")
    assert second["page_index"] == 1 and second["asset_id"] == "asset-1" and second["bbox"][1] < 100 and second["vy1"] > 500

    # 스크롤 캡처가 겹치면 겹친 높이만큼 가상 좌표를 당기고 중복 행을 버린다.
    long = Screen(height=900)
    for index in range(12):
        long.text(f"{index}번째 줄: 서로 다른 내용 {index * 7}")
    full = long.array()
    first, second_image = full[:600], full[400:]
    offsets = layout.stitch_offsets([first, second_image])
    assert offsets[1] == (400.0, 200.0)


def test_tiling_helpers():
    assert tile_spans(1000, 1800, 240) == [(0, 1000)]
    assert tile_spans(4000, 1800, 240) == [(0, 1800), (1560, 3360), (3120, 4000)]
    tiles = [(0, 1800, [OcrLine("a", (0, 100, 50, 130), 0.9), OcrLine("b", (0, 1700, 50, 1730), 0.8), OcrLine("cut", (0, 1790, 50, 1800), 0.9)]),
             (1560, 3360, [OcrLine("b", (0, 140, 50, 170), 0.95), OcrLine("c", (0, 900, 50, 930), 0.9)])]
    merged = merge_tiled(tiles)
    assert [(line.text, line.bbox[1], line.confidence) for line in merged] == [("a", 100, 0.9), ("b", 1700, 0.95), ("c", 2460, 0.9)]


@pytest.mark.ocr
def test_real_ocr_reads_korean_offline_and_deterministically(monkeypatch):
    import socket

    def blocked(*args, **kwargs):
        raise AssertionError("OCR must not use the network")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    provider = RapidOcrProvider()
    image = standard_screen().array()
    first, second = provider.recognize(image), provider.recognize(image)
    assert first == second
    joined = "".join(line.text for line in first).replace(" ", "")
    for expected in ("[필수]개인정보수집·이용동의", "보유및이용기간", "제휴사등", "[선택]개인정보제3자제공동의"):
        assert expected in joined, expected

    # 실제 OCR 박스는 라벨 옆 체크박스를 포함할 수 있다. 그래도 제목 줄이 '크게'로 오판되면 안 된다.
    regions, _ = layout.extract_page(image, first, "asset-0", 0)
    regions = layout.apply_virtual_coordinates([regions], [(0.0, 0.0)])
    blocks = layout.build_blocks(regions, [], image.shape[0])
    layout.apply_emphasis(regions, blocks)
    headers = [region for region in regions if region["kind"] == "text" and ("[필수]" in region["text"] or "[선택]" in region["text"])]
    assert len(headers) == 2 and not any(region["visual_features"]["is_larger"] for region in headers)
    assert [region["visual_features"]["checked"] for region in regions if region["kind"] == "control"] == [True, False]
    assert by_text(regions, "회원 탈퇴")["visual_features"]["is_emphasized"]

    tall = Screen(height=6400)
    for index in range(55):
        tall.text(f"{index}번 항목: 보유 기간은 회원 탈퇴 시까지", advance=False)
        tall.y += 112
    lines = provider.recognize(tall.array())
    assert sum("회원 탈퇴 시까지".replace(" ", "") in line.text.replace(" ", "") for line in lines) == 55
    assert "54번" in lines[-1].text
