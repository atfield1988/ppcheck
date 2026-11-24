"""토글 스위치 상태의 신뢰도 — R3 판독(2026-11-24).

원리(유형 ID toggle_state_*): 토글은 색만으로 판정하므로 '꺼짐(미선택)'은 트랙이 무채색이고 연할 때만 확정한다.
유채색(채도 checked_saturation_min 이상)이면 켜짐, 연한 무채색이면 꺼짐, 그 밖(진한 무채색 트랙 — 검정·진회색 켜짐 디자인,
옅은 유채색 트랙 — 흐린 켜짐·옅은 색 꺼짐)은 판정 불가(null, 확인필요)로 둔다. 손잡이 위치는 보지 않는다.

실측(2026-11-24): tests/fixtures/real 41장에 실제 토글 0개(카카오 상태바의 배터리·5G 아이콘 2개가 토글로 잡혔던 것은 R3-1로 제거).
합성 토글 12종 × 크기 3(44×24·60×32·84×44) = 36개에서 고치기 전 27개 맞음, 9개가 '켜짐인데 꺼짐으로 확신'(검정·진회색·옅은 녹색 트랙,
채도 0.00~0.13 ≤ unchecked_saturation_max 0.20). 꺼짐으로 잘못 확신하면 사전 선택(CMN-05-02)을 놓치므로 위험한 쪽의 오류다.
"""
from __future__ import annotations

import numpy as np
import pytest

from app.services import layout_cluster as layout
from app.services.ocr_provider import OcrLine
from screens import Screen

WHITE = (255, 255, 255)
# name: (트랙, 손잡이, 손잡이 위치, 트랙 테두리, 손잡이 테두리, 기대 상태)
STYLES = {
    "toggle_state_dark_track_black": ((25, 25, 25), WHITE, "right", None, None, None),
    "toggle_state_dark_track_gray": ((90, 90, 90), WHITE, "right", None, None, None),
    "toggle_state_faded_green": ((170, 215, 180), WHITE, "right", None, None, None),
    "toggle_state_tinted_off_blue": ((205, 220, 240), WHITE, "left", None, None, None),
    # 지키는 변형: 색이 뚜렷한 켜짐, 연한 무채색 꺼짐
    "toggle_state_guard_green_on": ((52, 199, 89), WHITE, "right", None, None, True),
    "toggle_state_guard_blue_on": ((179, 212, 252), (26, 115, 232), "right", None, None, True),
    "toggle_state_guard_red_on": ((230, 0, 18), WHITE, "right", None, None, True),
    "toggle_state_guard_light_gray_off": ((233, 233, 234), WHITE, "left", None, (200, 200, 200), False),
    "toggle_state_guard_mid_gray_off": ((189, 189, 189), (245, 245, 245), "left", None, (180, 180, 180), False),
    "toggle_state_guard_outline_off": (WHITE, (150, 150, 150), "left", (150, 150, 150), None, False),
}
SIZES = [(44, 24), (84, 44)]


def toggle_screen(style, size) -> Screen:
    track, thumb, side, outline, thumb_outline, _ = style
    w, h = size
    s = Screen(width=700, height=200)
    s.y = 60
    s.text("야간 혜택 알림 수신 동의", x=40, size=26, advance=False)
    x, y = 560, 60 + 17 - h // 2
    s.draw.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=track, outline=outline, width=2 if outline else 0)
    r = h // 2 - 3
    cx = x + w - h // 2 if side == "right" else x + h // 2
    s.draw.ellipse([cx - r, y + h // 2 - r, cx + r, y + h // 2 + r], fill=thumb, outline=thumb_outline, width=1 if thumb_outline else 0)
    return s


@pytest.mark.parametrize("size", SIZES, ids=lambda size: f"{size[0]}x{size[1]}")
@pytest.mark.parametrize("case", sorted(STYLES))
def test_toggle_state(case, size):
    screen = toggle_screen(STYLES[case], size)
    image = np.asarray(screen.image)[:, :, ::-1].copy()
    regions, _ = layout.extract_page(image, [OcrLine(text, bbox, 0.99) for text, bbox in screen.lines], "a", 0)
    controls = [region for region in regions if region["kind"] == "control"]
    assert len(controls) == 1 and controls[0]["visual_features"]["control_type"] == "toggle"
    assert controls[0]["visual_features"]["checked"] is STYLES[case][5]
