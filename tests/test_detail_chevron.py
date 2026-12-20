"""행 오른쪽 끝의 셰브런('>') = 상세 표시(목록 항목) — 2026-12-20 사용자 지시(평가용 세트 5 s5_14 블록 5 C5-02 잘못된 위반).

원리(유형 ID DETAIL-CHEVRON-*): 목록형 동의 화면은 동의 줄 오른쪽 끝에 '>' 셰브런을 그려 상세 내용이 다른 화면에 있음을 알린다. OCR 이 그 기호를
글자로 읽지 못하면 상세 표시('>' 글자 영역)를 놓쳐, 제목 아래 하위 줄(매체·각주)이 있는 목록 항목에 목록 항목 원칙(상세가 다른 화면 —
R2-c 위반 게이트는 미흡 상한)이 적용되지 않는다. 그래서 '>' 글자에 기대지 않고 픽셀 모양으로 본다:
  a. 글자 행 오른쪽(같은 행의 다음 글자 영역 전까지)에서 가장 가까운 잉크 덩어리가 '>' 한 획(위·아래 끝이 왼쪽, 꼭짓점이 오른쪽 가운데,
     두 팔이 곧음)이면 그 행에 상세 표시가 있다(visual_features.detail_chevron). 수치는 thresholds.yaml detail_chevron.
  b. 상세 표시가 있는 블록은 '>'·'보기' 글자가 있는 블록과 같다(case_router.detail_marked) — 고지 슬롯이 없으면 목록 항목.
반례: '<'·'∨'·')'·✓, 글자보다 훨씬 큰 화살표, 표 세로 테두리, 줄 앞(글머리)의 '>', 상세 표시가 없는 같은 화면(위반 그대로).
합성 문구는 s5_14 캡처 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import layout_cluster as layout
from app.services import offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen

GRAY, LIGHT_GRAY, DARK, BLUE = (150, 150, 150), (190, 190, 190), (60, 60, 60), (26, 115, 232)


def draw_mark(screen: Screen, box, spec: dict, size: int) -> None:
    """box(글자 bbox, 위아래 3px 여백) 옆에 표시를 그린다. spec: kind, h(글자 높이 대비), aspect(폭/높이), place(after|edge|before), gap(글자 크기 대비)."""
    glyph = box[3] - box[1] - 6
    h = max(6, int(round(glyph * spec.get("h", 0.75))))
    w = max(3, int(round(h * spec.get("aspect", 0.55))))
    mid = (box[1] + box[3]) / 2
    top, bottom = int(round(mid - h / 2)), int(round(mid + h / 2))
    place = spec.get("place", "after")
    if place == "after":
        x = int(box[2] + size * spec.get("gap", 0.4))
    elif place == "edge":
        x = screen.image.width - 36 - w
    else:  # before: 줄 앞 글머리
        x = int(box[0] - size * 0.5 - w)
    color, thick, kind = spec.get("color", GRAY), spec.get("thick", 2), spec.get("kind", "chevron")
    if kind == "chevron":
        screen.draw.line([(x, top), (x + w, (top + bottom) // 2), (x, bottom)], fill=color, width=thick, joint="curve")
    elif kind == "left":
        screen.draw.line([(x + w, top), (x, (top + bottom) // 2), (x + w, bottom)], fill=color, width=thick, joint="curve")
    elif kind == "vee":
        vw = int(h * 1.4)
        screen.draw.line([(x, top + h // 4), (x + vw // 2, bottom - h // 4), (x + vw, top + h // 4)], fill=color, width=thick, joint="curve")
    elif kind == "check":
        cw = int(h * 1.3)
        screen.draw.line([(x, top + int(h * 0.55)), (x + int(cw * 0.35), bottom), (x + cw, top)], fill=color, width=thick, joint="curve")
    elif kind == "paren":
        screen.draw.arc([x - w * 2, top, x + w, bottom], start=-70, end=70, fill=color, width=thick)
    elif kind == "rule":  # 표 세로 테두리
        screen.draw.line([(x, box[1] - size), (x, box[3] + size)], fill=color, width=thick)


def page(rows, size: int = 22, width: int = 720) -> dict[str, bool]:
    screen = Screen(width=width, height=60 + len(rows) * int(size * 2.6))
    screen.y = 30
    for label, spec in rows:
        top = screen.y
        box = screen.text(label, x=70, size=size, advance=False)
        if spec is not None:
            draw_mark(screen, box, spec, size)
        screen.y = top + int(size * 2.6)
    regions, _ = layout.extract_page(screen.array(), [OcrLine(text, bbox, 0.99) for text, bbox in screen.lines], "a", 0)
    return {region["text"]: bool(region["visual_features"].get("detail_chevron")) for region in regions if region["kind"] == "text"}


VARIANTS = {
    "DETAIL-CHEVRON-near-gray": {},
    "DETAIL-CHEVRON-near-dark-thick": {"color": DARK, "thick": 3},
    "DETAIL-CHEVRON-near-light": {"color": LIGHT_GRAY},
    "DETAIL-CHEVRON-near-blue-tall": {"color": BLUE, "h": 0.95},
    "DETAIL-CHEVRON-near-small": {"color": DARK, "h": 0.5},
    "DETAIL-CHEVRON-narrow": {"color": DARK, "aspect": 0.4},
    "DETAIL-CHEVRON-wide": {"color": GRAY, "aspect": 0.8},
    "DETAIL-CHEVRON-far-gap": {"color": GRAY, "gap": 1.5},
    "DETAIL-CHEVRON-right-edge": {"color": GRAY, "place": "edge"},
}
LABELS = ["[선택] 이벤트 혜택 알림 받기", "(필수) 위치기반 서비스 이용약관", "개인정보 제3자 제공 동의"]


@pytest.mark.parametrize("size", [16, 22, 30])
@pytest.mark.parametrize("label", LABELS)
@pytest.mark.parametrize("case", sorted(VARIANTS))
def test_DETAIL_CHEVRON_row_end_chevron_is_detail_mark(case, label, size):
    marked = page([(label, VARIANTS[case]), ("표시가 없는 다른 줄입니다", None)], size)
    assert marked == {label: True, "표시가 없는 다른 줄입니다": False}, (case, size, marked)


NEGATIVES = {
    "DETAIL-CHEVRON-neg-none": None,
    "DETAIL-CHEVRON-neg-left-chevron": {"kind": "left", "color": DARK},
    "DETAIL-CHEVRON-neg-vee": {"kind": "vee", "color": DARK},
    "DETAIL-CHEVRON-neg-check": {"kind": "check", "color": DARK},
    "DETAIL-CHEVRON-neg-paren": {"kind": "paren", "color": DARK, "aspect": 0.35},
    "DETAIL-CHEVRON-neg-big-arrow": {"color": DARK, "h": 2.4, "thick": 3},
    "DETAIL-CHEVRON-neg-table-rule": {"kind": "rule", "color": GRAY, "gap": 0.8},
    "DETAIL-CHEVRON-neg-bullet-before": {"color": DARK, "place": "before"},
}


@pytest.mark.parametrize("size", [16, 22, 30])
@pytest.mark.parametrize("case", sorted(NEGATIVES))
def test_DETAIL_CHEVRON_negatives_are_not_detail_marks(case, size):
    marked = page([("[필수] 회원 정보 처리 안내", NEGATIVES[case])], size)
    assert marked == {"[필수] 회원 정보 처리 안내": False}, (case, size)


def test_DETAIL_CHEVRON_next_text_box_owns_the_chevron():
    """같은 행에 글자 영역이 둘이면 셰브런은 가장 오른쪽 글자 영역의 상세 표시다(앞 영역은 그 사이 글자 영역에 막힌다)."""
    screen = Screen(width=720, height=120)
    screen.y = 40
    screen.text("[선택] 할인 소식 받기", x=70, size=22, advance=False)
    box = screen.text("전체보기 안내", x=360, size=22, advance=False)
    draw_mark(screen, box, {"color": DARK}, 22)
    regions, _ = layout.extract_page(screen.array(), [OcrLine(text, bbox, 0.99) for text, bbox in screen.lines], "a", 0)
    marked = {region["text"]: bool(region["visual_features"].get("detail_chevron")) for region in regions if region["kind"] == "text"}
    assert marked == {"[선택] 할인 소식 받기": False, "전체보기 안내": True}


# ---- 규칙 수준: 상세 표시가 있는 목록 항목은 R2-c 위반 게이트(미흡 상한)를 받는다 --------------------------------------

def analyse(screen: Screen, tmp_path, monkeypatch):
    path = tmp_path / "synthetic.png"
    screen.image.save(path)
    provider = FakeOcrProvider([OcrLine(text, bbox, 0.99) for text, bbox in screen.lines])   # '>'는 글자로 읽히지 않은 것으로 둔다
    monkeypatch.setattr(offline, "get_provider", lambda: provider)
    return offline.analyse_files([path])


def item(screen: Screen, label: str, chevron: dict | None) -> None:
    top = screen.y
    screen.checkbox("unchecked", x=40, size=22)
    box = screen.text(label, x=78, size=20, advance=False)
    if chevron is not None:
        draw_mark(screen, box, chevron, 20)
    screen.y = top + 46


def media_list(chevron: dict | None) -> Screen:
    """목록 항목 둘 + 선택 항목 아래 매체 하위 줄·각주(제목 한 줄 블록이 아님)."""
    s = Screen(width=720, height=460)
    s.y = 30
    item(s, "(필수) 회원 정보 수집 및 이용 동의", chevron)
    item(s, "(선택) 혜택 소식 받기 동의", chevron)
    for label in ("알림 메시지", "문자 메시지", "전자우편"):
        s.text(label, x=110, size=17)
    s.text("* 동의하시면 회원 전용 할인과 새 상품 소식을 받아보실 수 있습니다.", x=40, size=15)
    return s


def edge_paragraph(chevron: dict | None) -> Screen:
    """화면 오른쪽 끝의 셰브런 + 설명 문단 4줄."""
    s = Screen(width=720, height=420)
    s.y = 30
    item(s, "[선택] 이벤트 정보 수신 동의", chevron)
    for line in ("새로 나온 상품과 할인 행사 소식을", "문자와 앱 알림으로 보내 드립니다.", "수신 여부는 언제든지 설정 화면에서", "바꾸실 수 있습니다."):
        s.text(line, x=78, size=16)
    return s


def stacked_rows(chevron: dict | None) -> Screen:
    """굵은 셰브런 + 하위 소식 종류 줄 3개 + 안내 줄."""
    s = Screen(width=720, height=440)
    s.y = 30
    item(s, "[선택] 쇼핑 정보 수신 동의", chevron)
    for label in ("신상품 소식", "할인 행사 소식", "회원 등급 혜택 소식"):
        s.text(label, x=110, size=16)
    s.text("수신 설정은 마이페이지에서 바꿀 수 있습니다.", x=40, size=15)
    return s


SCREENS = {
    "DETAIL-CHEVRON-rule-media-list": (media_list, {"color": GRAY}),
    "DETAIL-CHEVRON-rule-edge-paragraph": (edge_paragraph, {"color": GRAY, "place": "edge"}),
    "DETAIL-CHEVRON-rule-stacked-rows": (stacked_rows, {"color": DARK, "thick": 3}),
}


def optional_block(result):
    units = [view for view in result["blocks"] if not view.is_master and not view.skip_reason and view.type == "C"]
    assert len(units) == 1, [(view.header_text, view.type) for view in result["blocks"]]
    return units[0]


def status(result, view, rule):
    return next((finding["status"] for finding in result["findings"] if finding["rule_id"] == rule and finding.get("consent_block_id") == view.id), None)


@pytest.mark.parametrize("case", sorted(SCREENS))
def test_DETAIL_CHEVRON_list_item_gets_list_gate(case, tmp_path, monkeypatch):
    make, chevron = SCREENS[case]
    result = analyse(make(chevron), tmp_path, monkeypatch)
    view = optional_block(result)
    assert view.has_detail_link, case
    assert status(result, view, "C5-02") == "deficient", case   # 목록 항목: '광고' 표시 없음은 미흡 상한(R2-c 게이트)
    assert not [f for f in result["findings"] if f["status"] == "violation" and f.get("consent_block_id") == view.id], case


@pytest.mark.parametrize("case", sorted(SCREENS))
def test_DETAIL_CHEVRON_same_screen_without_chevron_keeps_violation(case, tmp_path, monkeypatch):
    """반례: 상세 표시가 없으면 상세가 화면에 보이는 동의로 보고 기준 1 위반 그대로(게이트가 셰브런으로만 바뀌는지)."""
    make, _ = SCREENS[case]
    result = analyse(make(None), tmp_path, monkeypatch)
    view = optional_block(result)
    assert not view.has_detail_link, case
    assert status(result, view, "C5-02") == "violation", case
