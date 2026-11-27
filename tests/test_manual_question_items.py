"""수동 규칙 CMN-01-03(최소 수집) 질의에 블록의 수집 항목을 넣는다(실사용 점검 의견 10, 2026-11-27 사용자 승인). OCR 없음.

원리(유형 ID):
- MANUAL-ITEMS-QUESTION: 수동 규칙은 캡처만으로 판정하지 않는다(확인필요 그대로). 다만 질의가 일반 문장뿐이면 현장에서 무엇을 물을지
  모호하므로, 패턴 파일 manual_questions 에 적은 규칙(CMN-01-03)은 대상 블록마다 화면에서 읽은 수집 항목 원문을 인용한 질의를 덧붙인다.
  수집 항목을 읽지 못한 블록은 덧붙이지 않고(반례), 판정·사유는 바꾸지 않는다.

합성 문구는 실사용 캡처(캐세이) 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from test_structure_units import run

VARIANTS = {
    "label_value": (["[필수] 캠핑장 예약 정보 수집·이용 동의", "수집 목적: 캠핑장 예약 확인", "수집 항목: 예약자 이름, 차량 번호", "보유 기간: 이용일로부터 3개월", "□"], "예약자 이름, 차량 번호"),
    "table": (["[필수] 강좌 신청 정보 수집·이용 동의", [("수집 항목", 80.0), ("수집 목적", 320.0), ("보유 기간", 560.0)],
               [("보호자 연락처", 80.0), ("강좌 신청 접수", 320.0), ("강좌 종료일로부터 1년", 560.0)], "□"], "보호자 연락처"),
    "bullet": (["[필수] 도서 대출 정보 수집·이용 동의", "· 목적 : 도서 대출 관리", "· 항목 : 대출자 성명, 학번", "· 기간 : 졸업 시까지", "□"], "대출자 성명, 학번"),
}


def _manual(findings):
    rows = [f for f in findings if f["rule_id"] == "CMN-01-03"]
    assert len(rows) == 1, rows
    return rows[0]


@pytest.mark.parametrize("variant", sorted(VARIANTS))
def test_MANUAL_ITEMS_QUESTION_quotes_block_items(variant):
    lines, items = VARIANTS[variant]
    views, findings = run([lines])
    row = _manual(findings)
    assert row["status"] == "needs_review" and row["reason_codes"] == ["manual"]
    extra = [q for q in row["audit_questions"] if items in q]
    assert len(extra) == 1 and "#1" in extra[0] and "최소" in extra[0], row["audit_questions"]


def test_MANUAL_ITEMS_QUESTION_two_blocks_and_block_without_items():
    first, items = VARIANTS["label_value"]
    views, findings = run([first, ["[필수] 행사 참가 정보 수집·이용 동의", "행사 참가를 위해 동의가 필요합니다.", "□"]])
    questions = _manual(findings)["audit_questions"]
    assert sum(items in q for q in questions) == 1
    assert not any("#2" in q for q in questions)  # 수집 항목을 읽지 못한 블록은 덧붙이지 않는다
