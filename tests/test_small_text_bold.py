"""작은 글씨의 굵기 신호만으로는 '일반 항목 과잉 강조'(CMN-04-01)를 지적하지 않는다(2026-11-25, 캐세이 CMN-04-01 오탐 원인 수정).

원리(유형 ID SMALL-TEXT-BOLD): 굵기는 '획 두께 ÷ 글자 높이'를 기준선과 비교하는데, 작은 글씨는 획 두께가 글자 크기만큼 줄지 않아
보통 굵기여도 비율이 부풀 수 있다. 실측으로 두 경우를 수치로 가를 수 없었다 — 크기비 0.846에서 web_cathay_partner_01 '제공하는 항목'
(보통 굵기) 획 비율 1.20, mobile_chanel_membership '제공받는 자'(굵음) 1.21. 그래서 계측은 그대로 두고, 판정에서 불확실하면 미흡을 내지 않는다:
- 과잉 강조(일반 항목·목적을 강조하면 미흡): 기준선보다 분명히 작은 줄(크기비 ≤ emphasis.small_text_scale_max)이고 강조 신호가 굵기뿐
  (밑줄·색·크기 없음)이면 강조로 세지 않는다.
- 강조 누락(중요 내용 강조 없음): 지금처럼 굵기 신호를 강조로 인정한다(샤넬 '제공받는 자' 굵게 = 강조).
반례: 같은 크기의 굵은 일반 항목, 작아도 밑줄·색이 있는 일반 항목은 계속 과잉 강조(미흡).

화면은 영역 좌표를 직접 만들고 강조 속성을 붙인다(OCR 없음). 문구는 실제 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import pipeline
from test_structure_units import screen, status

UNDERLINED = {"is_emphasized": True, "has_underline": True, "font_scale_ratio": 1.0, "font_height_px": 13.0, "value_emphasized": True}
PLAIN = {"is_emphasized": False, "font_scale_ratio": 1.0, "font_height_px": 13.0}


def bold_only(scale: float) -> dict:
    return {"is_emphasized": True, "is_bold": True, "has_underline": False, "color_highlight": False, "is_larger": False,
            "font_scale_ratio": scale, "font_height_px": round(13.0 * scale, 2), "value_emphasized": True}


def third_party(items_line: str, items_features: dict, recipient_features: dict = UNDERLINED):
    rows = ["[필수] 개인정보 제3자 제공 안내", "제공받는 자: 다온항공 주식회사", "제공 목적: 항공 마일리지 적립", items_line,
            "제공받는 자의 보유·이용 기간: 마일리지 회원 탈퇴 시까지", "동의를 거부할 권리가 있으나 거부 시 마일리지 적립이 불가합니다."]
    regions, defs, height = screen([rows])
    for region in regions:
        if region["kind"] != "text":
            continue
        text = region["text"]
        if text.startswith("제공받는 자:"):
            region["visual_features"] = dict(recipient_features)
        elif text.startswith(("제공 목적", "제공받는 자의 보유")):
            region["visual_features"] = dict(UNDERLINED)
        elif text == items_line:
            region["visual_features"] = dict(items_features)
        else:
            region["visual_features"] = dict(PLAIN)
    views, _, findings = pipeline.assess(regions, defs, [], {"document_type": "auto"}, height)
    return views[0], findings


def reasons(findings, view) -> str:
    return " ".join(f["reason"] for f in findings if f["rule_id"] == "CMN-04-01" and f["consent_block_id"] == view.id)


@pytest.mark.parametrize("items_line, scale", [
    ("제공 항목: 마일리지 회원번호", 0.85),
    ("· 제공되는 항목: 영문 이름, 회원 등급", 0.80),
    ("제공 항목 : 탑승 편명", 0.92),
])
def test_small_text_bold_only_item_is_not_over_emphasis(items_line, scale):
    view, findings = third_party(items_line, bold_only(scale))
    assert "강조 대상이 아닌" not in reasons(findings, view), reasons(findings, view)
    assert status(findings, "CMN-04-01", view) == "conforming"


def test_small_text_bold_counter_same_size_bold_item():
    """반례: 같은 크기의 굵은 일반 항목은 과잉 강조(미흡)."""
    view, findings = third_party("제공 항목: 마일리지 회원번호", bold_only(1.0))
    assert status(findings, "CMN-04-01", view) == "deficient" and "강조 대상이 아닌" in reasons(findings, view)


def test_small_text_bold_counter_small_underlined_item():
    """반례: 작아도 밑줄이 있으면 과잉 강조(미흡)."""
    view, findings = third_party("제공 항목: 마일리지 회원번호", {**bold_only(0.85), "has_underline": True})
    assert status(findings, "CMN-04-01", view) == "deficient"


def test_small_text_bold_counter_small_bold_recipient_is_emphasis():
    """반례: 중요 내용(제공받는 자)의 작은 굵은 글씨는 계속 강조로 인정한다(강조 누락 미흡을 내지 않음)."""
    view, findings = third_party("제공 항목: 마일리지 회원번호", PLAIN, recipient_features=bold_only(0.85))
    assert status(findings, "CMN-04-01", view) == "conforming", reasons(findings, view)
