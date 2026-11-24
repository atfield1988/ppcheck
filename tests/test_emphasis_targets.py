"""강조 판정 대상 줄 — 구조 개선 5단계 C(2026-11-24 사용자 승인, 순서 C → A+B).

원리(유형 ID):
- split_label_syllable(C-2): OCR이 라벨 첫 글자를 따로 떼어 한 글자 줄로 읽으면('보' / '유/이용기간: …') 이어 붙인 라벨이
  기존 슬롯 라벨 어휘와 정확히 일치할 때만 라벨로 읽는다.
- tp_purpose_target(C-1): 제3자 제공·국외 이전 블록의 '목적'·'이용 목적' 라벨은 제공받는 자의 이용 목적이다(has_slot·과잉 강조 점검이
  이미 따르는 원리). 그래서 시행령 제17조제3항제4호의 강조 판정 대상(제공받는 자 및 그 이용 목적)에 들어간다.
  반례: 제3자 제공이 아닌 일반 수집·이용 블록의 목적은 강조 대상이 아니다.

문구는 원래 캡처 문구와 겹치지 않게 지었다(OCR 없음, 영역 좌표를 직접 만든다).
"""
from __future__ import annotations

import pytest

from app.services import pipeline, rule_engine
from test_structure_units import screen, status

PURPOSE_LABEL = "제공받는 자의 이용 목적"


def run_with_emphasis(rows, emphasized: tuple[str, ...]):
    """emphasized 에 든 글자가 있는 행만 강조로 표시하고 판정한다."""
    regions, defs, height = screen([rows])
    for region in regions:
        if region["kind"] == "text":
            hit = any(needle in region["text"] for needle in emphasized)
            region["visual_features"] = {"is_emphasized": hit, "font_scale_ratio": 1.0, "font_height_px": 20.0}
    views, _, findings = pipeline.assess(regions, defs, [], {"document_type": "auto"}, height)
    return views[0], findings


def emphasis_reason(findings, view) -> str:
    return " ".join(f["reason"] for f in findings if f["rule_id"] == "CMN-04-01" and f["consent_block_id"] == view.id)


TP_PURPOSE_VARIANTS = {
    "colon_purpose": ["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 한빛렌탈 주식회사", "목적: 정수기 정기 점검 방문 예약",
                      "제공 항목: 이름, 주소, 연락처", "제공받는 자의 보유·이용 기간: 점검 완료 후 6개월",
                      "동의를 거부할 권리가 있으며 거부해도 렌탈 이용은 가능합니다.", [("□", 40.0), ("위 제공에 동의합니다.", 80.0)]],
    "use_purpose": ["[선택] 제휴 보험 상담 정보 제공 동의", "제공받는 자: 다온손해보험", "이용 목적: 여행자 보험 가입 상담 전화",
                    "제공 항목: 이름, 휴대전화번호", "제공받는 자의 보유·이용 기간: 상담 종료 후 3개월",
                    "동의를 거부할 권리가 있으며 거부해도 항공권 예약은 가능합니다.", [("□", 40.0), ("위 제공에 동의합니다.", 80.0)]],
    "table_purpose": ["[선택] 개인정보 제3자 제공 동의", [("제공받는 자", 80.0), ("초록택배", 320.0)], [("목적", 80.0), ("반품 상품 회수", 320.0)],
                      [("제공 항목", 80.0), ("이름, 회수지 주소", 320.0)], [("제공받는 자의 보유·이용 기간", 80.0), ("회수 완료 후 1개월", 320.0)],
                      "동의를 거부할 권리가 있으며 거부해도 주문은 가능합니다.", [("□", 40.0), ("위 제공에 동의합니다.", 80.0)]],
}
TP_EMPHASIZED = ("한빛렌탈", "다온손해보험", "초록택배", "보유·이용 기간")


@pytest.mark.parametrize("name", sorted(TP_PURPOSE_VARIANTS))
def test_tp_purpose_target_plain_purpose_is_flagged(name):
    view, findings = run_with_emphasis(TP_PURPOSE_VARIANTS[name], TP_EMPHASIZED)
    assert status(findings, "CMN-04-01", view) == "deficient", name
    assert PURPOSE_LABEL in emphasis_reason(findings, view)
    assert any(label == PURPOSE_LABEL for label, _ in rule_engine.important_regions(view))


@pytest.mark.parametrize("name", sorted(TP_PURPOSE_VARIANTS))
def test_tp_purpose_target_emphasized_purpose_is_conforming(name):
    view, findings = run_with_emphasis(TP_PURPOSE_VARIANTS[name], (*TP_EMPHASIZED, "점검 방문", "가입 상담", "상품 회수"))
    assert status(findings, "CMN-04-01", view) == "conforming", (name, emphasis_reason(findings, view))


def test_tp_purpose_target_counterexample_general_collection():
    """반례: 일반 수집·이용 블록의 목적은 강조 대상이 아니다(보유기간만 강조돼 있으면 적합)."""
    rows = ["[선택] 맞춤 추천 정보 수집·이용 동의", "목적: 관심 상품 추천", "수집 항목: 구매 이력", "보유 기간: 동의 철회 시까지",
            "동의를 거부할 권리가 있으며 거부해도 서비스 이용은 가능합니다.", [("□", 40.0), ("위 내용에 동의합니다.", 80.0)]]
    view, findings = run_with_emphasis(rows, ("동의 철회 시까지",))
    assert status(findings, "CMN-04-01", view) == "conforming", emphasis_reason(findings, view)
    assert all(label != PURPOSE_LABEL for label, _ in rule_engine.important_regions(view))


# ---- split_label_syllable(C-2): OCR이 라벨 첫 글자를 따로 떼어 읽은 경우 -------------------------------------------
# 원리: 한 글자(한글 음절 하나)뿐인 줄 바로 아래 줄을 이어 붙였을 때 라벨 부분이 기존 슬롯 라벨 어휘와 '정확히' 일치하고, 아래 줄만으로는
# 라벨이 아니면 그 라벨로 읽는다(머리글 두 줄 합치기 split_headers 와 같은 원리). 떨어져 나온 한 글자 줄은 슬롯 영역에 넣지 않는다.
# 반례: 합친 문자열이 라벨로 시작만 하고 정확히 일치하지 않음('목'+'적지 주소', '기'+'간 한정 이벤트'), 줄 사이가 멀리 떨어짐.
SPLIT_VARIANTS = {
    "retention_colon": (["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 새솔여행사", "제공 목적: 패키지 상품 예약 확인", "보", "유기간: 출발일로부터 1년",
                         "동의를 거부할 권리가 있습니다."], "retention_period", "출발일로부터 1년"),
    "items_colon": (["[필수] 회원 정보 수집·이용 동의", "수집 목적: 회원 식별", "항", "목: 이름, 생년월일", "보유 기간: 회원 탈퇴 시까지"], "items", "이름, 생년월일"),
    "purpose_label_row": (["[선택] 이벤트 정보 수집·이용 동의", "목", "적", "사은품 배송", "수집 항목: 이름, 주소", "보유 기간: 배송 완료 후 1개월"], "purpose", "사은품 배송"),
}


@pytest.mark.parametrize("name", sorted(SPLIT_VARIANTS))
def test_split_label_syllable_is_joined(name):
    rows, slot, value = SPLIT_VARIANTS[name]
    view, _ = run_with_emphasis(rows, ())
    assert slot in view.slots, (name, view.slots)
    assert value.replace(" ", "") in view.slots[slot]["value"].replace(" ", "")
    detached = {region["id"] for region in view.texts if region["text"] == {"retention_period": "보", "items": "항", "purpose": "목"}[slot]}
    assert detached and not detached & set(view.slots[slot]["region_ids"])  # 떨어져 나온 첫 글자 줄은 슬롯 영역이 아니다


@pytest.mark.parametrize("rows, slot", [
    (["[선택] 배송 정보 수집·이용 동의", "목", "적지 주소: 받는 분 주소", "수집 항목: 이름", "보유 기간: 배송 완료 후 1개월"], "purpose"),
    (["[선택] 행사 정보 수집·이용 동의", "기", "간 한정 이벤트: 5월 한 달", "수집 항목: 이름", "수집 목적: 행사 안내"], "retention_period"),
])
def test_split_label_syllable_counterexample_not_exact(rows, slot):
    """반례: 합치면 라벨로 '시작'만 하는 경우는 합치지 않는다."""
    view, _ = run_with_emphasis(rows, ())
    value = view.slots.get(slot, {}).get("value", "")
    assert "주소" not in value and "5월" not in value, (slot, value)


def test_split_label_syllable_counterexample_far_apart():
    """반례: 한 글자 줄과 다음 줄 사이가 줄 높이의 1.5배보다 멀면 합치지 않는다."""
    from test_structure_units import GAP, LINE_H  # noqa: F401
    rows = ["[선택] 여행 정보 수집·이용 동의", "제공 목적: 예약 확인", "보", "유기간: 출발일로부터 1년"]
    regions, defs, height = screen([rows])
    one = next(region for region in regions if region["text"] == "보")
    for key in ("vy1", "vy2"):
        one[key] -= 200.0
    one["bbox"][1] -= 200.0
    one["bbox"][3] -= 200.0
    views, _, _ = pipeline.assess(regions, defs, [], {"document_type": "auto"}, height)
    assert "출발일로부터" not in views[0].slots.get("retention_period", {}).get("value", "").replace(" ", "")


@pytest.mark.parametrize("gap_ratio, joined", [(1.7, True), (2.5, False)])
def test_split_label_syllable_list_item_spacing(gap_ratio, joined):
    """목록 항목 사이 간격(글자 높이의 2배 이하)으로 떨어진 한 글자 줄은 '바로 아래 줄'로 본다. 그보다 멀면 합치지 않는다."""
    rows = ["[선택] 공연 예매 정보 제3자 제공 동의", "제공받는 자: 한울아트홀", "제공 목적: 좌석 배정 및 입장 확인", "보", "유기간: 공연일로부터 1개월",
            "동의를 거부할 권리가 있습니다."]
    regions, defs, height = screen([rows])
    one = next(region for region in regions if region["text"] == "보")
    shift = (one["vy2"] - one["vy1"]) * gap_ratio - (next(r for r in regions if r["text"].startswith("유기간"))["vy1"] - one["vy2"])
    for region in regions:
        if region["vy1"] > one["vy2"]:
            region["vy1"] += shift
            region["vy2"] += shift
            region["bbox"][1] += shift
            region["bbox"][3] += shift
    views, _, _ = pipeline.assess(regions, defs, [], {"document_type": "auto"}, height + shift)
    value = views[0].slots.get("retention_period", {}).get("value", "").replace(" ", "")
    assert ("공연일로부터1개월" in value) is joined, (gap_ratio, views[0].slots)
