"""재감사 4단계 — 주민등록번호 법령상 근거 표지의 범위(유형 ID RRN-BASIS-FIELD, 재감사 R-15, 2026-12-08 사용자 결정 ⑤).

원리: A3-02 의 '개인정보 보호법 외 법률명 + 조항이 있으면 위반 대신 확인필요'(2026-12-06 S3-07 절충안)는 그 법률이 처리 근거로 제시된 곳 —
법적 근거 칸(라벨로 잡힌 legal_basis 슬롯)과 '근거' 라벨 줄('근거: …', '관련 법령: …') — 에서만 본다. 목적 줄 괄호 등 다른 줄의 법률명은 근거가 아니다.
고치기 전에는 화면 모든 줄에서 찾아, 목적 줄 괄호 '(전자상거래법 제6조 …)'만 있어도 위반이 확인필요로 낮아졌다.
'동의 문장이 주민등록번호 처리 동의를 명시하면 위반 유지'는 넣지 않는다(결정 ⑤) — 근거 칸에 법률이 있으면 동의 문장과 관계없이 확인필요 그대로.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_rule_and_html import make_block

TITLE = "[필수] 주민등록번호 수집·이용 동의"


def a3(lines):
    block = make_block(lines, False)
    return next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == "A3-02" and f["consent_block_id"] == block.id)


@pytest.mark.parametrize("purpose", [
    "수집 목적: 본인 확인 및 회원 관리(전자상거래법 제6조 거래기록 보존 포함)",
    "수집 목적: 회원 관리 — 소득세법 제145조에 따른 원천징수 안내 포함",
    "이용 목적: 상품 배송, 통신비밀보호법 제15조의2 로그 보관 안내",
])
def test_RRN_BASIS_FIELD_law_in_purpose_line_is_not_basis(purpose):
    assert a3([TITLE, purpose, "수집 항목: 주민등록번호", "보유 기간: 회원 탈퇴 시까지", "위 주민등록번호 수집·이용에 동의합니다."])["status"] == "violation"


@pytest.mark.parametrize("basis", [
    "법적 근거: 소득세법 제145조",
    "근거 법령: 의료법 제22조",
    "처리 근거: 「전자금융거래법」 제22조",
])
def test_RRN_BASIS_FIELD_law_in_basis_field_is_review(basis):
    result = a3([TITLE, "수집 목적: 원천징수 처리", "수집 항목: 주민등록번호", basis, "보유 기간: 5년", "위 주민등록번호 수집·이용에 동의합니다."])
    assert result["status"] == "needs_review" and result["audit_questions"], result["reason"]


def test_RRN_BASIS_FIELD_counterexample_privacy_act_only_is_violation():
    assert a3([TITLE, "수집 목적: 본인 확인", "수집 항목: 주민등록번호", "법적 근거: 개인정보 보호법 제15조", "위 주민등록번호 수집·이용에 동의합니다."])["status"] == "violation"
