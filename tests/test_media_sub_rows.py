"""'…수신 동의' 줄 아래 매체 하위 줄의 ✓ 아이콘(유형 ID CHECK-ICON-MEDIA-CHILD, 2026-12-21 사용자 결정 A3 ③ — s5_14 C5-03, s5_12 CMN-05-02).

원리: 수신 동의 줄 바로 아래에 끊기지 않고 이어지는 줄의 맨 앞 글자가 매체 이름뿐이면, 그 줄은 부모 동의의 매체별 선택 줄이다. 그래서
  a. 그 매체 이름은 ✓ 아이콘(check_icon)의 라벨로 인정한다(상태는 null 그대로). OCR 이 ✓ 를 글자('√')로 읽은 것도 같은 아이콘이다.
  b. 하위 줄은 부모 동의의 블록에 속한다 — 부모 줄에 '모두 동의'가 있어도 화면 전체 동의가 아니라 매체별 일괄 선택이다.
     하위 줄은 고지 내용이 아니므로 제목과 하위 줄뿐인 화면은 목록 항목이다(거부권 등을 '찾지 못함'은 확인필요).
     목록 항목이라도 매체별 선택 줄이 화면에 보이면 C5-03 은 적합이다(상세에 있어 볼 수 없는 경우가 아님).
  c. 매체별 줄이 둘 이상일 때 문자와 메신저를 한 줄('문자, 카카오톡')로 받는 것은 매체별 선택이다(s5_14 검수 결정).
반례: 부모 동의 줄이 없는 매체 이름, 다른 줄로 끊긴 뒤의 매체 이름, 매체 이름이 아닌 하위 줄은 라벨이 아니다.
"""
from __future__ import annotations

import cv2
import numpy as np
import pytest

from app.services import offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen
from test_check_icon import draw_icon

GRAY = (150, 150, 150)


def analyse(rows, tmp_path, monkeypatch, size=22, step=2.1):
    """rows: (글자, 들여쓰기, 아이콘) — 아이콘: 'icon'(OCR 이 못 읽은 ✓) | 'glyph'(OCR 이 '√'로 읽음) | None."""
    s = Screen(width=760, height=90 + int(len(rows) * size * step))
    icons, lines = [], []
    for text, indent, icon in rows:
        top = s.y
        box = s.text(text, x=70 + indent, size=size, advance=False)
        lines.append(OcrLine(text, box, 0.99))
        if icon:
            h = int(size * 0.7)
            spot = (int(box[0]) - 8 - int(h * 1.35), int((box[1] + box[3]) / 2 - h / 2), int(h * 1.35), h)
            icons.append(spot)
            if icon == "glyph":
                lines.append(OcrLine("√", (spot[0] - 2.0, spot[1] - 2.0, spot[0] + spot[2] + 2.0, spot[1] + spot[3] + 2.0), 0.9))
        s.y = top + int(size * step)
    image = np.asarray(s.image)[:, :, ::-1].copy()
    for x, y, w, h in icons:
        draw_icon(image, x, y, w, h, GRAY, 2)
    path = tmp_path / "synthetic.png"
    cv2.imencode(".png", image)[1].tofile(str(path))
    monkeypatch.setattr(offline, "get_provider", lambda: FakeOcrProvider(lines))
    return offline.analyse_files([path])


PARENT = ("[선택] 이벤트 광고성 정보 수신 동의", 0, "icon")
VARIANTS = {
    "three_children": [("[필수] 도서 대출 이용약관 동의", 0, "icon"), PARENT, ("문자", 40, "icon"), ("이메일", 40, "icon"), ("앱 푸시", 40, "icon")],
    "parent_all": [("[필수] 도서 대출 이용약관 동의", 0, "icon"), ("[선택] 이벤트 광고성 정보 수신 전체 동의", 0, "icon"), ("앱푸시", 40, "icon"), ("SMS", 40, "icon"), ("전화", 40, "icon")],
    "glyph_and_grouped": [("[필수] 도서 대출 이용약관 동의", 0, "icon"), PARENT, ("앱푸시", 30, "icon"), ("문자, 알림톡", 30, "icon"), ("이메일", 30, "glyph")],
}


def unit(result):
    return next(view for view in result["blocks"] if "광고성 정보 수신" in view.header_text)


def by_rule(result, view, rule):
    return next(f for f in result["findings"] if f["rule_id"] == rule and f["consent_block_id"] == view.id)


@pytest.mark.parametrize("size", [20, 28])
@pytest.mark.parametrize("name", sorted(VARIANTS))
def test_CHECK_ICON_MEDIA_CHILD_belongs_to_parent_consent(name, size, tmp_path, monkeypatch):
    result = analyse(VARIANTS[name], tmp_path, monkeypatch, size)
    view = unit(result)
    assert not view.is_master and not view.skip_reason and view.type == "C"
    kinds = [(control["visual_features"]["control_type"], control["visual_features"]["checked"]) for control in view.controls]
    assert kinds == [("check_icon", None)] * 4, kinds
    assert by_rule(result, view, "C5-03")["status"] == "conforming"
    assert by_rule(result, view, "CMN-05-02")["status"] == "needs_review"
    assert by_rule(result, view, "CMN-02-02")["status"] == "needs_review" and view.context["list_item"]
    assert not [other for other in result["blocks"] if other.index > view.index], [other.header_text for other in result["blocks"]]


NEGATIVES = {
    "no_parent": [("[필수] 도서 대출 이용약관 동의", 0, "icon"), ("고객 문의 방법", 0, None), ("이메일", 40, "icon"), ("전화", 40, "icon")],
    "broken_chain": [PARENT, ("소식은 매주 월요일에 보내드립니다", 0, None), ("이메일", 40, "icon"), ("문자", 40, "icon")],
    "not_media": [PARENT, ("무료 배송", 40, "icon"), ("생일 축하 선물", 40, "icon")],
}


@pytest.mark.parametrize("name", sorted(NEGATIVES))
def test_CHECK_ICON_MEDIA_CHILD_counterexamples(name, tmp_path, monkeypatch):
    result = analyse(NEGATIVES[name], tmp_path, monkeypatch)
    controls = [region for region in result["regions"] if region["kind"] == "control"]
    assert len(controls) == 1, [control["bbox"] for control in controls]


@pytest.mark.parametrize("line", ["문자, 카카오톡", "문자, 이메일"])
def test_CHECK_ICON_MEDIA_CHILD_single_grouped_line_is_still_bundled(line, tmp_path, monkeypatch):
    """매체별 줄이 하나뿐이거나(문자+메신저) 다른 매체를 묶으면 매체별 선택이 아니다."""
    rows = [("[필수] 도서 대출 이용약관 동의", 0, "icon"), PARENT, (line, 40, "icon")]
    result = analyse(rows, tmp_path, monkeypatch)
    assert by_rule(result, unit(result), "C5-03")["status"] == "needs_review"
