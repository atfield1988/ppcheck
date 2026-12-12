"""테두리 없는 체크 표시(✓) 아이콘 = 동의 수단(control_type check_icon) — 2026-12-13 사용자 결정 A.

원리(유형 ID CHECK-ICON-*): 목록형 동의 화면은 상자·원 테두리 없이 ✓ 한 획만 그린 아이콘을 체크 컨트롤로 쓴다. 네 변 윤곽(frame_coverage_min)만
인정하면 이 컨트롤을 놓쳐 '동의 수단을 찾지 못함'(CMN-05-01 확인필요)이 된다. 그래서
  a. ✓ 한 획 모양(왼팔이 내려가 꼭짓점 → 오른팔이 위 끝까지)이고 OCR 글자 영역 밖이면 동의 수단으로 인정한다.
  b. 선택 상태는 항상 null(연한 무채색 ✓가 미선택이라는 근거가 없다 — 판정 신뢰가 낮으면 null). CMN-05-02 는 확인필요.
  c. 같은 행 오른쪽 가까이의 라벨에 [필수]·[선택]·동의 표지가 있을 때만 인정한다(장식용 ✓ 글머리 방지).
임계값(thresholds.yaml checkbox.check_icon)은 아래 합성 변형으로 정했고, 평가용 두 장(posqr·josun)으로 정하지 않았다.
반례: 표지 없는 장식 ✓ 글머리·장식 목록, '∨' 펼침 화살표, '>' 표시, 라벨 오른쪽의 ✓, 테두리 체크박스 안의 ✓(중복 탐지 없음).
"""
from __future__ import annotations

import numpy as np
import cv2
import pytest

from app.services import layout_cluster as layout
from app.services.ocr_provider import OcrLine
from screens import Screen
from test_rule_and_html import make_block, status_of
from app.services import rule_engine

LIGHT_GRAY, GRAY, DARK, BLUE, RED = (200, 200, 200), (150, 150, 150), (60, 60, 60), (26, 115, 232), (230, 60, 60)


def draw_icon(image, x, y, w, h, color, thick, kind="check", vertex=0.35):
    if kind == "check":
        points = [(x, y + int(h * 0.55)), (x + int(w * vertex), y + h), (x + w, y)]
    elif kind == "vee":
        points = [(x, y), (x + w // 2, y + h), (x + w, y)]
    else:  # chevron '>'
        points = [(x, y), (x + w, y + h // 2), (x, y + h)]
    cv2.polylines(image, [np.array(points, np.int32)], False, color[::-1], thick, cv2.LINE_AA)


def run(rows, text_size=26, framed=False):
    """rows: (라벨, 아이콘 스펙 또는 None). 반환: 컨트롤 영역 목록."""
    screen = Screen(width=760, height=80 + len(rows) * int(text_size * 2.2))
    screen.y = 40
    icons = []
    for label, spec in rows:
        top = screen.y
        if framed:
            screen.checkbox("checked", x=40, size=int(text_size * 1.1))
        box = screen.text(label, x=40 + int(text_size * 1.6), size=text_size, advance=False)
        if spec:
            height = int(round((box[3] - box[1] - 6) * spec.get("h", 0.7)))
            width = int(round(height * spec.get("aspect", 1.35)))
            gap = int(round(text_size * spec.get("gap", 0.35)))
            x = int(box[0]) + 2 - gap - width if spec.get("side", "left") == "left" else int(box[2]) + gap
            icons.append((x, int((box[1] + box[3]) / 2 - height / 2), width, height, spec))
        screen.y = top + int(text_size * 2.2)
    image = np.asarray(screen.image)[:, :, ::-1].copy()
    for x, y, w, h, spec in icons:
        draw_icon(image, x, y, w, h, spec.get("color", LIGHT_GRAY), spec.get("thick", 2), spec.get("kind", "check"), spec.get("vertex", 0.35))
    regions, _ = layout.extract_page(image, [OcrLine(text, bbox, 0.99) for text, bbox in screen.lines], "a", 0)
    return [region for region in regions if region["kind"] == "control"]


VARIANTS = {
    "CHECK-ICON-color-lightgray": {"color": LIGHT_GRAY},
    "CHECK-ICON-color-gray-thick": {"color": GRAY, "thick": 3},
    "CHECK-ICON-color-dark-large": {"color": DARK, "h": 1.0},
    "CHECK-ICON-color-blue-small": {"color": BLUE, "h": 0.55},
    "CHECK-ICON-color-red-wide": {"color": RED, "aspect": 1.55},
    "CHECK-ICON-position-far": {"color": DARK, "gap": 1.0},
    "CHECK-ICON-position-near": {"color": GRAY, "gap": 0.2},
    "CHECK-ICON-vertex-left": {"color": DARK, "vertex": 0.28},
    "CHECK-ICON-vertex-right": {"color": DARK, "vertex": 0.42},
}
LABELS = ["[필수] 서비스 이용 정보 수집 동의", "[선택] 이벤트 알림 수신", "위치 기반 추천 이용에 동의합니다"]


@pytest.mark.parametrize("size", [18, 26, 34])
@pytest.mark.parametrize("label", LABELS)
@pytest.mark.parametrize("case", sorted(VARIANTS))
def test_CHECK_ICON_detected_with_null_state(case, label, size):
    controls = run([(label, VARIANTS[case])], size)
    assert len(controls) == 1 and controls[0]["visual_features"]["control_type"] == "check_icon", (case, label, size, controls)
    assert controls[0]["visual_features"]["checked"] is None


NEGATIVES = {
    "CHECK-ICON-neg-deco-bullet": [("무료 배송 혜택 안내", {"color": DARK})],
    "CHECK-ICON-neg-deco-list": [("빠른 배송", {"color": BLUE}), ("포인트 적립", {"color": BLUE}), ("회원 전용 할인", {"color": BLUE})],
    "CHECK-ICON-neg-vee-arrow": [("[선택] 맞춤 혜택 정보 수신 동의", {"kind": "vee", "aspect": 1.6, "color": GRAY})],
    "CHECK-ICON-neg-chevron": [("[필수] 개인정보 처리 동의", {"kind": "chevron", "aspect": 0.6, "color": GRAY})],
    "CHECK-ICON-neg-right-side": [("[필수] 이용약관 동의", {"side": "right", "color": DARK})],
}


@pytest.mark.parametrize("size", [18, 26, 34])
@pytest.mark.parametrize("case", sorted(NEGATIVES))
def test_CHECK_ICON_negatives_are_not_controls(case, size):
    assert run(NEGATIVES[case], size) == []


def test_CHECK_ICON_tick_inside_framed_checkbox_is_not_duplicated():
    controls = run([("[필수] 회원 정보 수집 동의", None), ("[선택] 소식 받기 동의", None)], framed=True)
    assert [control["visual_features"]["control_type"] for control in controls] == ["checkbox", "checkbox"]


def test_CHECK_ICON_counts_as_consent_means_and_state_needs_review():
    """b. 동의 수단(CMN-05-01 적합)이지만 선택 상태는 알 수 없어 CMN-05-02 확인필요."""
    block = make_block(["[선택] 이벤트 알림 수신 동의", "수집 목적: 이벤트 안내", "수집 항목: 휴대전화번호", "보유 및 이용 기간: 동의 철회 시까지"], checked=None)
    block.controls[0]["visual_features"]["control_type"] = "check_icon"
    findings = rule_engine.evaluate([block])
    assert status_of(findings, "CMN-05-01") == "conforming"
    assert status_of(findings, "CMN-05-02") == "needs_review"
