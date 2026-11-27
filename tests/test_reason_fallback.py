"""한 규칙 안의 기본 경로 확인필요 문장(실사용 점검 의견 1, 2026-11-27 사용자 승인).

원리(유형 ID):
- REASON-FALLBACK: 같은 규칙의 다른 점검이 더 높은 판정(미흡 등)을 확정하면, 그보다 낮은 '기본 경로' 점검(rule_checks 의 fallback: true)의
  확인필요 문장은 사유에서 뺀다(앞은 단정, 뒤는 확인 필요로 충돌). 예: CMN-01-01 에서 계약 이행 → 안내문 대상(미흡)이 정해지면
  "일반 개인정보를 '필수 동의'로 받고 있습니다 … 확인이 필요합니다"를 붙이지 않는다.
  미흡이 없으면 기본 경로 문장은 그대로 남는다(반례). fallback 표지가 없는 낮은 사유는 지우지 않는다(정보가 되는 별개 지적).

합성 블록 문구는 실사용 캡처(카카오 회원가입) 문구와 겹치지 않게 지었다(OCR 없음).
"""
from __future__ import annotations

import pytest

from test_structure_units import run, status

FALLBACK_SENTENCE = "처리할 항목인지 확인이 필요합니다"

CONTRACT_VARIANTS = {
    "member": ["[필수] 개인정보 수집 및 이용 동의", "수집 목적: 회원제 서비스 제공 및 회원 관리", "수집 항목: 이메일, 닉네임", "보유 기간: 회원 탈퇴 시까지", "□"],
    "order": ["[필수] 주문 정보 수집·이용 동의", [("이용 목적", 80.0), ("상품 주문 접수 및 배송 처리", 320.0)], [("항목", 80.0), ("수령인 이름, 배송지 주소", 320.0)], [("보유 기간", 80.0), ("배송 완료일로부터 3개월", 320.0)], "□"],
    "inquiry": ["[필수] 1:1 상담 개인정보 수집 동의", "· 목적 : 상담 문의 접수 및 답변 회신", "· 항목 : 연락처", "· 기간 : 답변 회신 완료 후 지체 없이 파기", "□"],
}


def _cmn_01_01(lines):
    views, findings = run([lines])
    view = views[0]
    rows = [f for f in findings if f["rule_id"] == "CMN-01-01" and f["consent_block_id"] == view.id]
    assert len(rows) == 1
    return view, findings, rows[0]


@pytest.mark.parametrize("variant", sorted(CONTRACT_VARIANTS))
def test_REASON_FALLBACK_deficient_drops_fallback_sentence(variant):
    view, findings, row = _cmn_01_01(CONTRACT_VARIANTS[variant])
    assert status(findings, "CMN-01-01", view) == "deficient"
    assert "안내문" in row["reason"]
    assert FALLBACK_SENTENCE not in row["reason"]
    assert "mandatory_type" not in row["reason_codes"]


def test_REASON_FALLBACK_kept_without_higher_status():
    # 회사 주도 처리(고객 만족도 조사)는 계약 이행이 아니다 → 미흡이 없어 기본 경로 확인필요 문장이 남는다
    view, findings, row = _cmn_01_01(["[필수] 개인정보 수집 및 이용 동의", "수집 목적: 고객 만족도 조사", "수집 항목: 이메일", "보유 기간: 조사 종료 후 1개월", "□"])
    assert status(findings, "CMN-01-01", view) == "needs_review"
    assert FALLBACK_SENTENCE in row["reason"]
