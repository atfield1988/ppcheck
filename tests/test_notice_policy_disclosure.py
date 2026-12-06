"""안내문(동의 없이 처리)의 항목·법적 근거가 화면에 없을 때 — 처리방침 공개로도 이행 가능하므로 확인필요(유형 ID NOTICE-POLICY-DISCLOSURE,
외부 감사 S3-08, 2026-12-06 사용자 결정, 배치 4 Q3·Q4 의 '항목·법적 근거 누락은 미흡'을 바꿈).

원리: 법 제22조제3항은 동의 없이 처리할 수 있는 개인정보의 항목과 처리의 법적 근거를 "제30조제2항에 따라 공개하거나 … 정보주체에게
알려야 한다". 처리방침(제30조제2항) 공개로도 의무를 이행할 수 있어, 안내 화면에 없다는 사실만으로는 의무 위반을 알 수 없다 →
확인필요 + 질의 "처리방침(제30조제2항)에 처리 근거를 공개했는지"(항목이면 "… 항목을 공개했는지"). A1-02(일반)·A2-02(민감·고유식별)·
A4-02(법령상 제3자 제공) 모두 같다. 변형: '라벨: 값'형·문장형·표 머리글형, 빠진 것(법적 근거·항목·둘 다).
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_rule_and_html import make_block

BASIS_Q = "처리방침(제30조제2항)에 처리 근거를 공개했는지"
ITEMS_Q = "처리방침(제30조제2항)에 처리하는 개인정보 항목을 공개했는지"

VARIANTS = [
    # (이름, 규칙, 줄, 빠진 것들)
    ("A1_label_basis_missing", "A1-02", ["[안내] 정기 배송 정보 처리 안내", "처리 목적: 정기 배송", "처리 항목: 이름, 배송지 주소", "보유 기간: 배송 완료 후 3개월"], ["basis"]),
    ("A1_sentence_items_missing", "A1-02", ["회원 등급 산정 안내", "회사는 회원 등급 산정을 위해 아래 근거로 정보를 처리합니다.", "법적 근거: 개인정보 보호법 제15조제1항제4호", "보유 기간: 회원 탈퇴 시까지"], ["items"]),
    ("A1_table_both_missing", "A1-02", ["[안내] 개인정보 처리 안내", "목적 | 보유기간", "환불 처리 | 환불 완료일로부터 6개월"], ["basis", "items"]),
    ("A2_basis_missing", "A2-02", ["[안내] 민감정보 처리 안내", "처리 목적: 응급 처치 대응", "처리 항목: 알레르기 정보", "보유 기간: 행사 종료일로부터 1개월"], ["basis"]),
    ("A2_items_missing", "A2-02", ["[안내] 고유식별정보 처리 안내", "처리 목적: 면세품 판매 신고", "법적 근거: 관세법 시행령 제213조", "보유 기간: 신고일로부터 5년"], ["items"]),
    ("A4_basis_missing", "A4-02", ["[안내] 개인정보 제3자 제공 안내", "제공받는 자: 관세청", "제공 목적: 반입 신고", "제공 항목: 이름, 여권번호"], ["basis"]),
    ("A4_items_missing", "A4-02", ["[안내] 개인정보 제3자 제공 안내", "제공받는 자: 국세청", "제공 목적: 현금영수증 발급", "법적 근거: 조세특례제한법 제126조의3"], ["items"]),
]


@pytest.mark.parametrize("name,rule,lines,missing", VARIANTS, ids=[v[0] for v in VARIANTS])
def test_NOTICE_POLICY_DISCLOSURE_missing_on_screen_is_needs_review(name, rule, lines, missing):
    block = make_block(lines)
    assert block.type == "A", (block.type, block.case_ids)
    finding = next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == rule and f["consent_block_id"] == block.id)
    assert finding["status"] == "needs_review", finding["reason"]
    assert "제30조제2항" in finding["reason"] and "법 제22조제3항" in finding["reason"]
    questions = finding["audit_questions"]
    assert (BASIS_Q in questions) == ("basis" in missing) and (ITEMS_Q in questions) == ("items" in missing), questions
    assert finding["reason"].count("제30조제2항") == 1, finding["reason"]   # 둘 다 빠져도 설명은 한 번(질의만 빠진 것마다)


@pytest.mark.parametrize("rule,lines", [
    ("A1-02", ["[안내] 개인정보 처리 안내", "처리 목적: 상품 배송", "처리 항목: 이름, 주소", "보유 기간: 배송 완료 후 3개월", "법적 근거: 개인정보 보호법 제15조제1항제4호"]),
    ("A4-02", ["[안내] 개인정보 제3자 제공 안내", "제공받는 자: 관세청", "제공 목적: 수입 통관", "제공 항목: 이름, 개인통관고유부호", "법적 근거: 관세법 제241조"]),
])
def test_NOTICE_POLICY_DISCLOSURE_counterexample_everything_on_screen(rule, lines):
    block = make_block(lines)
    finding = next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == rule and f["consent_block_id"] == block.id)
    assert finding["status"] == "conforming"
