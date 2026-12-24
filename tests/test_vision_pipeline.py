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
    # 입력 변경(2026-12-24, 사용자 지시 묶음 5-1): 경계에서 잘린 줄을 다음 조각이 온전히 읽은 것을 넣었다. 어느 조각도 온전히 읽지 못한 줄은 이제 버리지 않는다(test_large_capture_tiles.py)
    tiles = [(0, 1800, [OcrLine("a", (0, 100, 50, 130), 0.9), OcrLine("b", (0, 1700, 50, 1730), 0.8), OcrLine("cu", (0, 1790, 50, 1800), 0.95)]),
             (1560, 3360, [OcrLine("b", (0, 140, 50, 170), 0.95), OcrLine("cut", (0, 230, 50, 260), 0.9), OcrLine("c", (0, 900, 50, 930), 0.9)])]
    merged = merge_tiled(tiles)
    assert [(line.text, line.bbox[1], line.confidence) for line in merged] == [("a", 100, 0.9), ("b", 1700, 0.95), ("cut", 1790, 0.9), ("c", 2460, 0.9)]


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


# 오류 4(평가용 첫 측정 원인, 개발용 합성 화면으로 재현): '…동의' 줄 근처의 글자 선택지 쌍은 □가 탐지되지 않아도 동의 수단이다.
# 2026-11-19 사용자 결정(CMN-05-01). 선택 상태는 글자로 알 수 없으므로 checked=None(판정불가).
def _rows(lines, controls=()):
    regions = []
    for index, item in enumerate(lines):
        texts = item if isinstance(item, (list, tuple)) else [item]
        x = 40.0
        for column, text in enumerate(texts):
            y = 40.0 + index * 40
            regions.append({"id": f"t{index}-{column}", "asset_id": "asset-0", "page_index": 0, "kind": "text", "text": text, "confidence": 0.99,
                            "bbox": [x, y, x + len(text) * 20, y + 26], "vy1": y, "vy2": y + 26, "visual_features": {}})
            x += len(text) * 20 + 60
    for index, row in enumerate(controls):
        y = 40.0 + row * 40
        regions.append({"id": f"c{index}", "asset_id": "asset-0", "page_index": 0, "kind": "control", "text": "", "confidence": 1.0,
                        "bbox": [10.0, y, 34.0, y + 24], "vy1": y, "vy2": y + 24, "visual_features": {"checked": False, "control_type": "checkbox"}})
    return regions


CONSENT_QUESTION = "위와 같이 개인정보를 수집·이용하는 데 동의하십니까?"
TITLE = "개인정보 수집·이용 동의서"


@pytest.mark.parametrize("choice", ["예아니오", "□ 예 □ 아니오", ("□ 예", "□ 아니오"), "동의함 동의하지 않음", "○동의 ○미동의", "( ) 예  ( ) 아니오", "동의 / 미동의", "예 아니요"])
def test_glyph_choice_pair_is_a_consent_means(choice):
    regions = _rows([TITLE, "수집 목적: 상담 예약 확인", CONSENT_QUESTION, choice])
    marked = layout.mark_glyph_choices(regions, 1000)
    assert len(marked) == 1 and marked[0]["id"] == "t3-0"
    assert marked[0]["visual_features"] == {"checked": None, "control_type": "glyph_choice"}
    # '…동의' 제목 바로 아래(같은 블록, 다음 줄)여도 된다.
    regions = _rows([TITLE, choice])
    assert [region["id"] for region in layout.mark_glyph_choices(regions, 1000)] == ["t1-0"]
    # '…동의' 줄과 같은 줄의 다른 칸이어도 된다.
    same_row = _rows([[TITLE, *(choice if isinstance(choice, tuple) else [choice])]])
    assert [region["id"] for region in layout.mark_glyph_choices(same_row, 1000)] == ["t0-1"]


@pytest.mark.parametrize("lines", [
    [TITLE, "예를 들어 상담 희망 시간을 적어 주세요.", CONSENT_QUESTION],
    [TITLE, CONSENT_QUESTION, "'아니오'라고 답한 경우 상담 예약이 취소됩니다."],
    [TITLE, CONSENT_QUESTION, "예약 변경을 원하시면 고객센터로 연락 바랍니다."],
    [TITLE, "수집 목적: 상담 예약 확인", "수집 항목: 이름, 연락처", "보유 기간: 상담 완료일로부터 1년", "예 아니오"],   # '…동의' 줄과 멀다(3줄 아래)
    ["만 14세 이상입니까?", "예 아니오"],   # 근처에 '동의' 줄이 없다
    [TITLE, "예"],   # 쌍이 아니다
    [TITLE, "동의함"],
])
def test_glyph_choice_false_positives(lines):
    assert layout.mark_glyph_choices(_rows(lines), 1000) == []


def test_glyph_choice_leaves_pixel_controls_and_glyph_checks_alone():
    # 선택지 옆 체크박스를 픽셀로 찾았으면 그 컨트롤이 동의 수단이다.
    assert layout.mark_glyph_choices(_rows([TITLE, CONSENT_QUESTION, "예 아니오"], controls=[2]), 1000) == []
    # 글자 체크 기호로 선택 상태가 보이는 칸('√동의')은 그대로 둔다.
    regions = _rows([TITLE, CONSENT_QUESTION, ("√동의", "동의하지 않음")])
    regions[2]["visual_features"] = {"checked": True, "control_type": "glyph"}
    assert layout.mark_glyph_choices(regions, 1000) == []
    assert regions[2]["visual_features"] == {"checked": True, "control_type": "glyph"}


def _assess(lines):
    from app.services import pipeline

    regions = _rows(lines)
    layout.mark_glyph_choices(regions, 1000)
    for region in regions:
        region["consent_block_id"] = "block-0"
    _, _, findings = pipeline.assess(regions, [{"id": "block-0", "index": 0, "header_region_id": regions[0]["id"], "is_master": False}], [], {}, 1000)
    return {f["rule_id"]: f for f in findings if f["consent_block_id"] == "block-0"}


def test_glyph_choice_satisfies_cmn_05_01_and_leaves_cmn_05_02_for_review():
    body = [TITLE, "수집 목적: 상담 서비스 품질 분석", "수집 항목: 이름, 연락처", "보유 및 이용 기간: 수집일로부터 1년", "동의를 거부할 권리가 있으며 거부 시 상담 예약이 제한됩니다.", CONSENT_QUESTION]
    findings = _assess([*body, "예아니오"])
    assert findings["CMN-05-01"]["status"] == "conforming"
    # 선택 상태는 글자로 알 수 없다(null) → 사전 선택 점검은 확인필요(체크 상태 null 은 capture_state 와 무관하게 unknown_status).
    cmn0502 = findings["CMN-05-02"]
    assert cmn0502["status"] == "needs_review" and cmn0502["reason"].startswith(config.patterns()["rule_checks"]["CMN-05-02"]["checks"][0]["glyph_choice_reason"])
    assert [item["quote"] for item in cmn0502["evidence"]] == ["예아니오"]
    # 선택지 쌍이 없으면(본문 속 '예를 들어'만) 동의 수단을 찾지 못해 기존처럼 확인필요다.
    without = _assess([*body, "예를 들어 오전·오후 중 희망 시간을 적어 주세요."])
    assert without["CMN-05-01"]["status"] == "needs_review" and "CMN-05-02" not in without  # 컨트롤이 없으면 블록 단위 사전 선택 점검도 없다


def test_glyph_choice_from_drawn_boxes_that_ocr_dropped():
    """□를 그렸지만 OCR이 기호를 버리고 '예아니오'로 읽은 경우: 픽셀 후보는 글자 일부로 걸러지고 선택지 쌍이 동의 수단이 된다."""
    s = Screen()
    s.text("[필수] 상담 예약 개인정보 수집·이용 동의", bold=True)
    s.text("수집 목적: 상담 예약 확인")
    s.text("위 내용에 동의하십니까?")
    left, top, _, bottom = s.text("□ 예    □ 아니오")
    s.lines[-1] = ("예아니오", s.lines[-1][1])
    regions, blocks, _ = analyse(s)
    choice = by_text(regions, "예아니오")
    assert choice["visual_features"]["checked"] is None and choice["visual_features"]["control_type"] == "glyph_choice"
    assert choice["_block"] == 0 and len(blocks) == 1
    # 표 머리글의 장식 기호('□ 수집 항목')는 라벨 칸 안의 기호라 컨트롤로 두지 않는다.
    t = Screen()
    t.text("[필수] 개인정보 수집·이용 동의", bold=True)
    t.text("▶ 수집항목", x=40, advance=False)
    t.text("■ 이용 목적", x=330, advance=False)
    t.text("□ 보유 및 이용 기간", x=600)
    t.text("성명, 연락처", x=40, advance=False)
    t.text("상품 배송", x=330, advance=False)
    t.text("배송 완료 후 3개월", x=600)
    table_regions, _, _ = analyse(t)
    assert not [region for region in table_regions if region["kind"] == "control" or "checked" in region["visual_features"]]


def test_real_checkbox_inside_ocr_box_with_label_like_text_is_kept():
    """OCR 박스가 그린 체크박스까지 포함하고 텍스트가 라벨처럼 보여도('□ 거부', '□ [선택] 수집 항목: 이메일') 진짜 컨트롤은 남는다.
    머리글 라벨 장식 기호 필터는 칸 전체가 슬롯 라벨('□ 수집 항목')일 때만 컨트롤을 지운다."""
    def boxed(s, state, label, x=40, advance=True):
        s.checkbox(state, x=x, size=26)
        _, top, right, bottom = s.text(label, x=x + 36, advance=False)
        s.lines[-1] = ("□ " + label, (float(x - 2), min(top, s.y - 3.0), right, max(bottom, s.y + 29.0)))
        if advance:
            s.y += 50

    s = Screen()
    s.text("[선택] 마케팅 정보 수신 동의", bold=True)
    s.text("수집 목적: 이벤트 안내")
    boxed(s, "checked", "동의", advance=False)
    boxed(s, "unchecked", "거부", x=240)
    labels = ["동의 거부", "마케팅 목적 이용 동의", "이용 목적에 동의합니다", "[선택] 수집 항목: 이메일"]
    for label in labels:
        boxed(s, "unchecked", label)
    boxed(s, "unchecked", "수집 항목")  # 라벨만 있는 칸: 장식 기호로 보고 지운다
    regions, _, _ = analyse(s)
    controls = sorted((region for region in regions if region["kind"] == "control"), key=lambda region: (region["bbox"][1], region["bbox"][0]))
    expected_rows = [s.lines[2][1], s.lines[3][1], *(s.lines[4 + index][1] for index in range(len(labels)))]
    assert len(controls) == len(expected_rows)
    for control, row in zip(controls, expected_rows):
        assert row[0] <= (control["bbox"][0] + control["bbox"][2]) / 2 <= row[2] and row[1] <= (control["bbox"][1] + control["bbox"][3]) / 2 <= row[3]
    assert [control["visual_features"]["checked"] for control in controls] == [True, False, False, False, False, False]
