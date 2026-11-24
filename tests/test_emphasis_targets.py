"""강조 판정 대상 줄 — 구조 개선 5단계 C(2026-11-24 사용자 승인, 순서 C → A+B).

원리(유형 ID):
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

