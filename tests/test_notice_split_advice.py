"""CMN-01-01 안내문 전환 사유 끝에 "불가피하지 않은 항목은 별도 동의(선택)로 분리" 단서를 붙인다(실사용 점검 2차 의견 11, 2026-12-01 사용자 승인). OCR 없음.

원리(유형 ID):
- NOTICE-SPLIT-ADVICE: 일반 개인정보를 동의 아닌 적법근거(계약 이행·법령상 의무)로 처리해 안내문으로 바꾸라는 사유는, 블록의 항목 중 그 근거에
  불가피하지 않은 항목이 섞여 있을 수 있으므로 "그 항목은 별도 동의(선택)로 분리"를 사유 끝에 덧붙인다. 근거 이름은 판정에 쓴 근거를 따른다.
  판정은 그대로다.
반례: 안내문 전환이 아닌 블록(일반 목적)에는 붙이지 않는다.

합성 문구는 실사용 캡처 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from test_structure_units import run

PURPOSES = {
    "contract": ("수강 계약 이행 및 강의실 배정", "계약 이행에 필요하지 않은"),
    "member": ("동호회 회원 가입 의사 확인 및 회원 관리", "계약 이행에 필요하지 않은"),
    "legal": ("교습비 영수증 발급 등 관계 법령에 따른 의무 이행", "법령상 의무 이행에 불가피하지 않은"),
}

# 기대 문구 변경(2026-12-07, 외부 감사 S2-15): 계약 이행은 현행 법 제15조제1항제4호 문언대로 '필요하지 않은'(2023.3.14 개정 전 '불가피하게'). 법령상 의무는 '불가피하지 않은' 그대로
SPLIT = "그 항목은 별도 동의(선택)로 분리할 것을 권고합니다."


def _reason(purpose):
    views, findings = run([["[필수] 수강생 정보 수집·이용 동의", f"수집 목적: {purpose}", "수집 항목: 이름, 휴대전화번호, 취미", "보유 기간: 수강 종료일로부터 1년", "□"]])
    (row,) = [f for f in findings if f["rule_id"] == "CMN-01-01" and f["consent_block_id"] == views[0].id]
    return row


@pytest.mark.parametrize("variant", sorted(PURPOSES))
def test_NOTICE_SPLIT_ADVICE_appended_to_notice_conversion(variant):
    purpose, basis = PURPOSES[variant]
    row = _reason(purpose)
    assert row["status"] == "deficient", row
    assert row["reason"].endswith(f"항목 중 {basis} 것이 있으면 {SPLIT}"), row["reason"]


def test_NOTICE_SPLIT_ADVICE_not_for_general_purpose():
    row = _reason("강좌 추천을 위한 수강 이력 통계 분석")
    assert SPLIT not in row["reason"]
