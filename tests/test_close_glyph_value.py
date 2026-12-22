"""닫기 기호는 슬롯 값이 아니다(유형 ID CLOSE-GLYPH-VALUE, 2026-12-21 세트 5 후속 5단계 A1 — s5_15 CMN-04-01).

원리: 글자·숫자가 없는 기호 한 덩어리('×'·'✕'·'√')와 알파벳 x 한 글자는 화면의 버튼·표시이지 고지 칸의 값이 아니다. 값이 라벨 아래 줄에 오는 배치에서
오른쪽 위 닫기 기호가 첫 라벨의 '오른쪽 값'으로 배정되면 진짜 값(아래 줄)을 놓치고, 크고 진한 기호가 '항목 과잉 강조'가 된다.
반례: '-'(해당 없음 표시)와 글자가 든 값은 그대로 값이다.
문구는 세트 5 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from test_structure_units import run, screen, status
from app.services import pipeline

TAIL = ["2. 이용 목적", "설문 응답 분석", "3. 보유 기간", "응답일로부터 6개월", "동의를 거부할 권리가 있으며, 거부하시면 설문에 참여하실 수 없습니다."]
VARIANTS = {
    "times_first_items": [[("독서 모임 정보 수집 동의", 80.0), ("×", 900.0)], "1. 수집 항목", "이름, 관심 분야", *TAIL],
    "letter_x_retention": [[("설문 참여 정보 수집 동의", 80.0), ("X", 900.0)], "보유 기간", "응답일로부터 6개월", "수집 항목", "별명, 나이대", "이용 목적", "설문 응답 분석"],
    "heavy_cross_purpose": [[("체험단 정보 수집 동의", 80.0), ("✕", 760.0)], "이용 목적", "체험 후기 분석", "수집 항목", "별명, 나이대", "보유 기간", "응답일로부터 6개월"],
}
GLYPHS = {"×", "X", "✕"}


@pytest.mark.parametrize("name", sorted(VARIANTS))
def test_CLOSE_GLYPH_VALUE_is_not_a_slot_value(name):
    rows = VARIANTS[name]
    views, _ = run([rows])
    slots = views[0].slots
    ids = {region["id"] for region in views[0].texts if region["text"] in GLYPHS}
    assert ids
    for slot, value in slots.items():
        assert value["value"] not in GLYPHS and not ids & set(value["region_ids"]), (slot, value)
    first = {"times_first_items": ("items", "이름, 관심 분야"), "letter_x_retention": ("retention_period", "응답일로부터 6개월"), "heavy_cross_purpose": ("purpose", "체험 후기 분석")}[name]
    assert slots[first[0]]["value"] == first[1]


@pytest.mark.parametrize("name", sorted(VARIANTS))
def test_CLOSE_GLYPH_VALUE_big_glyph_is_not_over_emphasis(name):
    regions, defs, height = screen([VARIANTS[name]])
    for region in regions:
        if region["text"] in GLYPHS:
            region["visual_features"] = {"is_emphasized": True, "is_larger": True, "font_scale_ratio": 1.6}
    views, _, findings = pipeline.assess(regions, defs, [], {"document_type": "auto"}, height)
    finding = next(f for f in findings if f["rule_id"] == "CMN-04-01" and f["consent_block_id"] == views[0].id)
    assert "over_emphasis" not in finding["reason_codes"], finding["reason"]


@pytest.mark.parametrize("value", ["-", "O형 혈액", "x-ray 촬영 기록"])
def test_CLOSE_GLYPH_VALUE_counterexamples_keep_value(value):
    views, _ = run([["건강 강좌 정보 수집 동의", [("수집 항목", 80.0), (value, 400.0)], [("이용 목적", 80.0), ("강좌 배정", 400.0)], [("보유 기간", 80.0), ("강좌 종료일로부터 1개월", 400.0)]]])
    assert views[0].slots["items"]["value"] == value
