"""'[동의]' 라벨 버튼 = 명시적 동의 수단(유형 ID AGREE-BUTTON, 2026-12-21 사용자 결정 A3 ① — s5_13 CMN-05-01).

원리: 본문과 떨어져 블록 맨 아래에 있는 버튼의 라벨 전체가 '동의'·'동의함'·'동의하기'이면 누르는 행위가 그 동의의 적극적 의사표시다(통합 안내서 2025.7. 121쪽).
닫기 버튼 옆에 있어도 같다. '확인'·'닫기'만 있거나 다른 처리를 실행하는 버튼('신청하기')은 동의 수단이 아니다(기존 기준).
구조 조건: 버튼 아래에는 버튼만 있고, 버튼은 윗줄과 줄 높이보다 많이 떨어져 있다 — 문장이 줄바꿈돼 홀로 남은 '동의' 낱말은 버튼이 아니다.
컨트롤 없는 동의가 같은 화면에 둘 이상이면 버튼 하나가 어느 동의의 것인지 알 수 없어 인정하지 않고, 그 동의들 모두 확인필요 + 질의 "동의를 각각 받는지"다
(2026-12-22 사용자 확정 — 제3자 제공도 같음).
"""
from __future__ import annotations

import pytest

from app.services import pipeline
from test_structure_units import LINE_H, screen, status

BODY = ["[선택] 산책 기록 분석 정보 수집·이용 동의", "수집 목적: 산책 경로 통계 작성", "수집 항목: 이동 거리, 이용 시간", "보유 기간: 동의일로부터 1년",
        "동의를 거부할 권리가 있으며, 거부하시면 산책 통계를 받아보실 수 없습니다."]
THIRD = ["[필수] 개인정보 제3자 제공 동의", "제공받는 자: 주식회사 들꽃여행(02-555-0177)", "제공 목적: 숙소 배정", "제공 항목: 이름, 연락처",
         "제공받는 자의 보유·이용 기간: 숙박 종료일로부터 3개월", "동의를 거부할 권리가 있으며, 거부하시면 숙소 배정을 받으실 수 없습니다."]


def assess(blocks, gap=90.0, buttons=1, **options):
    """마지막 블록의 끝 buttons 줄(버튼 줄)을 본문에서 gap 만큼 내린다."""
    regions, defs, height = screen(blocks)
    tops = sorted({region["vy1"] for region in regions if region["consent_block_id"] == defs[-1]["id"]})
    for region in regions:
        if region["consent_block_id"] == defs[-1]["id"] and region["vy1"] >= tops[-buttons]:
            for key in ("vy1", "vy2"):
                region[key] += gap
            region["bbox"] = [region["bbox"][0], region["bbox"][1] + gap, region["bbox"][2], region["bbox"][3] + gap]
    views, _, findings = pipeline.assess(regions, defs, [], {"document_type": "auto"}, height + gap, **options)
    return views, findings


VARIANTS = {
    "beside_close": ([[*BODY, [("닫기", 120.0), ("동의", 640.0)]]], 1),
    "bracketed_alone": ([[*BODY, [("[동의함]", 420.0)]]], 1),
    "above_cancel": ([[*BODY, [("동의하기", 400.0)], [("취소", 420.0)]]], 2),
    "third_party_beside_confirm": ([[*THIRD, [("동의", 200.0), ("확인", 620.0)]]], 1),
}


@pytest.mark.parametrize("name", sorted(VARIANTS))
def test_AGREE_BUTTON_is_consent_means(name):
    blocks, buttons = VARIANTS[name]
    views, findings = assess(blocks, buttons=buttons)
    assert status(findings, "CMN-05-01", views[0]) == "conforming", [f["reason"] for f in findings if f["rule_id"] == "CMN-05-01"]


NEGATIVES = {
    "confirm_only": ([[*BODY, [("확인", 420.0)]]], 90.0),
    "close_only": ([[*BODY, [("닫기", 420.0)]]], 90.0),
    "action_button": ([[*BODY, [("신청하기", 420.0)]]], 90.0),
    "wrapped_word": ([[*BODY, "본 설명은 산책 통계 서비스 가입 절차 가운데 두 번째 화면의", "동의"]], -float(LINE_H) / 2),
}


@pytest.mark.parametrize("name", sorted(NEGATIVES))
def test_AGREE_BUTTON_counterexamples_need_review(name):
    blocks, gap = NEGATIVES[name]
    views, findings = assess(blocks, gap)
    assert status(findings, "CMN-05-01", views[0]) == "needs_review"


def shared(findings, view):
    result = next(f for f in findings if f["rule_id"] == "CMN-05-01" and f["consent_block_id"] == view.id)
    return result["status"] == "needs_review" and any("동의를 각각 받는지" in question for question in result["audit_questions"])


SHARED = {
    "two_plus_third_party": [BODY, [*THIRD, [("동의", 420.0)]]],
    "third_party_first": [THIRD, [*BODY, [("닫기", 120.0), ("동의함", 640.0)]]],
    "same_kind": [["[선택] 식단 기록 분석 정보 수집·이용 동의", "수집 목적: 식단 통계 작성", "수집 항목: 섭취 시간", "보유 기간: 동의일로부터 1년",
                   "동의를 거부할 권리가 있으며, 거부하시면 식단 통계를 받아보실 수 없습니다."], [*BODY, [("[동의하기]", 420.0)]]],
}


@pytest.mark.parametrize("name", sorted(SHARED))
def test_AGREE_BUTTON_shared_asks_whether_each_consent_is_taken(name):
    views, findings = assess(SHARED[name])
    assert len(views) == 2 and all(shared(findings, view) for view in views), [(f["status"], f["reason"], f["audit_questions"]) for f in findings if f["rule_id"] == "CMN-05-01"]


def test_AGREE_BUTTON_shared_by_two_consents_is_not_counted():
    other = ["[선택] 수면 기록 분석 정보 수집·이용 동의", "수집 목적: 수면 통계 작성", "수집 항목: 수면 시간", "보유 기간: 동의일로부터 1년", "동의를 거부할 권리가 있으며, 거부하시면 수면 통계를 받아보실 수 없습니다."]
    views, findings = assess([other, [*BODY, [("동의", 420.0)]]])
    assert [status(findings, "CMN-05-01", view) for view in views[:2]] == ["needs_review", "needs_review"]
