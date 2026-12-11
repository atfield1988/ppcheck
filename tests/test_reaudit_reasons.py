"""재감사 6단계 — 사유 문구(유형 ID PASS-NOTE-ONLY·INLINE-CRITERIA-BASIS·MULTI-AREA-DUP-MEMO·A8-NA-REASON, 재감사 R-17·R-18·R-19·NEW-07, 2026-12-08 사용자 지시).

원리(판정은 바뀌지 않는다):
- PASS-NOTE-ONLY(R-17): 적합 사유 사실 문장(PASS_REASONS)은 같은 블록에 메모가 붙으면 쓰지 않는다. '묶음 문제가 없습니다'와 'C5-08에서 판정(마케팅 섞임)'
  메모가 한 사유에 함께 나오던 모순을 없앤다 — 메모 한 문장만 남긴다.
- INLINE-CRITERIA-BASIS(R-18, 재발 S2-18): 보고서 '법적 근거' 칸은 사유 안의 '(검수 기준(…) — …)' 괄호를 '(근거: …)' 꼬리와 같이 원문 전체로 쓴다
  (조문만 뽑으면 '법 제22조제3항'이 근거처럼 읽히는데, 사유는 바로 그 조문이 목적을 요구하지 않는다고 말한다). A형(안내) 블록의 CMN-03-01 적합·해당없음
  행은 카탈로그의 동의 조문 대신 '법 제22조제3항(비동의 처리)'.
- MULTI-AREA-DUP-MEMO(R-19, 재발 S2-11·S3-16): 같은 묶음(영역 묶음·민감정보 혼재)을 이 블록의 Case 규칙(B1-01·C2-01)도 multi_area 로 지적하면 CMN-05-03
  사유에 메모(거부권·강조 중복 메모와 같은 방식, 판정 그대로).
- A8-NA-REASON(NEW-07, 재발 S2-25): A8 통지 종류로 대상 블록을 비운 단계일 때만 그 사유. A-8 블록이 없으면 'A-8 Case 에 해당하는 … 없습니다' 그대로.
"""
from __future__ import annotations

import pytest

from app.services import report, rule_engine
from test_audit_a_rest import by_rule
from test_rule_and_html import make_block

MARKETING_PURPOSES = ["회원 관리 및 신상품 홍보 문자 발송", "주문 처리 및 할인 행사 광고 발송", "회원 식별 및 맞춤 광고 메시지 전송"]


@pytest.mark.parametrize("purpose", MARKETING_PURPOSES)
def test_PASS_NOTE_ONLY_no_contradicting_pass_sentence(purpose):
    _, rules = by_rule(["[필수] 개인정보 수집·이용 동의", f"수집 목적: {purpose}", "수집 항목: 이름, 휴대전화번호", "보유 및 이용 기간: 회원 탈퇴 시까지", "동의를 거부할 권리가 있습니다."], checked=False)
    finding = rules["CMN-05-03"]
    if "C5-08에서 판정" in finding["reason"]:
        assert "묶음 문제가 없습니다" not in finding["reason"], finding["reason"]
    else:   # 이 변형이 C-5 로 가지 않으면 메모가 없다 — 원리가 적용되는 변형이 하나 이상 있어야 한다(아래 단언)
        assert finding["status"] == "deficient"


def test_PASS_NOTE_ONLY_variants_reach_the_memo():
    reached = 0
    for purpose in MARKETING_PURPOSES:
        _, rules = by_rule(["[필수] 개인정보 수집·이용 동의", f"수집 목적: {purpose}", "수집 항목: 이름, 휴대전화번호", "보유 및 이용 기간: 회원 탈퇴 시까지", "동의를 거부할 권리가 있습니다."], checked=False)
        reached += "C5-08에서 판정" in rules["CMN-05-03"]["reason"]
    assert reached >= 1


def test_PASS_NOTE_ONLY_counterexample_plain_pass_sentence_kept():
    _, rules = by_rule(["[필수] 개인정보 수집·이용 동의", "수집 목적: 회원 관리", "수집 항목: 이름, 휴대전화번호", "보유 및 이용 기간: 회원 탈퇴 시까지", "동의를 거부할 권리가 있습니다."], checked=False)
    assert "묶음 문제가 없습니다" in rules["CMN-05-03"]["reason"]


A_TYPE = {
    "vague_purpose": ["개인정보 수집·이용 안내", "수집 목적: 회원 관리, 서비스 제공 등", "수집 항목: 이름, 휴대전화번호", "보유 및 이용 기간: 회원 탈퇴 시까지", "법적 근거: 법 제15조제1항제4호(계약 이행)"],
    "vague_purpose_other": ["[안내] 개인정보 처리 안내", "처리 목적: 주문 처리 및 제반 업무", "처리 항목: 이름, 주소", "보유 기간: 거래 종료일로부터 5년", "법적 근거: 법 제15조제1항제4호"],
    "vague_retention": ["개인정보 처리 안내", "처리 목적: 상품 배송", "처리 항목: 이름, 주소", "보유 기간: 회사가 정한 기간", "법적 근거: 법 제15조제1항제4호"],
}


@pytest.mark.parametrize("name", sorted(A_TYPE))
def test_INLINE_CRITERIA_BASIS_report_column_uses_criteria_text(name):
    _, rules = by_rule(A_TYPE[name])
    finding = rules["CMN-03-01"]
    assert finding["status"] == "needs_review", finding["reason"]
    basis = report.judgment_basis(finding)
    assert basis.startswith("검수 기준") and basis != "법 제22조제3항", basis


def test_INLINE_CRITERIA_BASIS_a_type_conforming_row_cites_notice_article():
    _, rules = by_rule(["개인정보 처리 안내", "처리 목적: 상품 배송", "처리 항목: 이름, 주소", "보유 기간: 배송 완료일로부터 3개월", "법적 근거: 법 제15조제1항제4호"])
    finding = rules["CMN-03-01"]
    assert finding["status"] == "conforming", finding["reason"]
    assert report.judgment_basis(finding) == "법 제22조제3항(비동의 처리)"


def test_INLINE_CRITERIA_BASIS_counterexample_consent_block_keeps_catalog_basis():
    _, rules = by_rule(["[선택] 개인정보 수집·이용 동의", "수집 목적: 상품 배송", "수집 항목: 이름, 주소", "보유 기간: 배송 완료일로부터 3개월", "동의를 거부할 권리가 있습니다."], checked=False)
    finding = rules["CMN-03-01"]
    assert finding["status"] == "conforming" and report.judgment_basis(finding) == finding["legal_basis"]


SENSITIVE_MIX = [
    ["[선택] 개인정보 수집·이용 동의", "수집 목적: 맞춤 상담", "수집 항목: 이름, 건강 정보(병력)", "보유 및 이용 기간: 수집일로부터 1년", "동의를 거부할 권리가 있습니다."],
    ["[선택] 개인정보 수집·이용 동의", "수집 목적: 보험 설계", "수집 항목: 연락처, 진료 기록", "보유 및 이용 기간: 상담 완료일로부터 6개월", "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다."],
    ["[필수] 개인정보 수집·이용 동의", "수집 목적: 운전 서비스 배정", "수집 항목: 이름, 운전면허번호", "보유 및 이용 기간: 회원 탈퇴 시까지", "동의를 거부할 권리가 있습니다."],
]


def _dup_case_rules(rules):
    return [rid for rid in ("B1-01", "C2-01") if rid in rules and rules[rid]["status"] == "deficient" and "multi_area" in rules[rid]["reason_codes"]]


@pytest.mark.parametrize("lines", SENSITIVE_MIX)
def test_MULTI_AREA_DUP_MEMO_case_rule_named_in_cmn_reason(lines):
    _, rules = by_rule(lines, checked=False)
    cmn, cases = rules["CMN-05-03"], _dup_case_rules(rules)
    assert cmn["status"] == "deficient" and cases, (cmn["reason"], cases)
    assert all(rid in cmn["reason"] for rid in cases) and "판정은 그대로" in cmn["reason"], cmn["reason"]
    assert cmn["reason"] != rules[cases[0]]["reason"]


def test_MULTI_AREA_DUP_MEMO_counterexample_no_case_rule_no_memo():
    _, rules = by_rule(["[선택] 개인정보 수집·이용 및 제3자 제공 동의", "수집 목적: 경품 배송", "수집 항목: 이름", "제공받는 자: 주식회사 다라마(02-555-0101)", "제공 목적: 경품 배송",
                        "보유 및 이용 기간: 수집일로부터 6개월", "동의를 거부할 권리가 있습니다."], checked=False)
    assert "판정은 그대로" not in rules["CMN-05-03"]["reason"]


@pytest.mark.parametrize("lines", [
    ["[필수] 개인정보 수집·이용 동의", "수집 목적: 회원 관리", "수집 항목: 이름", "보유 기간: 회원 탈퇴 시까지"],
    ["[선택] 광고성 정보 수신 동의", "할인 소식을 문자로 보내드립니다.", "보유 기간: 동의 철회 시까지"],
    ["개인정보 처리 안내", "처리 목적: 상품 배송", "처리 항목: 이름, 주소"],
])
def test_A8_NA_REASON_no_a8_block_keeps_case_reason(lines):
    block = make_block(lines, False)
    findings = {f["rule_id"]: f for f in rule_engine.evaluate([block])}
    for rid in ("A8-01", "A8-02"):
        assert findings[rid]["status"] == "not_applicable"
        assert "A-8 Case" in findings[rid]["reason"], findings[rid]["reason"]
