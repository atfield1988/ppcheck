"""외부 감사 보류 건 결정(2026-12-07 사용자 결정): S3-16 메모, CMN-F01 국외 이전 인용, AB-F05 (가). OCR 없음.
문구는 감사 재현 입력·실제 캡처 문구와 겹치지 않게 지었다.

원리(유형 ID):
- EMPHASIS-DUP-MEMO(S3-16): 같은 강조 누락을 Case 규칙(B1-02 등)도 지적하면 CMN-04-01 사유에 메모(판정 그대로) — S2-11 좁힌 대안과 같은 원리.
- OVERSEAS-LEGAL-CITE(CMN-F01, privacy-lawyer 권고안 채택): 법령상 의무로 국외 이전하는 근거는 법 제28조의8제1항제2호(법률·조약 등의 특별한 규정).
  국외 이전만 있으면 그 조문, 제3자 제공과 함께면 법 제17조제1항제2호와 함께. 제3자 제공 단독은 법 제17조제1항제2호 그대로.
- B1-THIRD-NOTE(AB-F05 (가)): 민감·고유식별정보 제3자 제공 블록에서는 고지사항(제공받는 자 등, 법 제17조제2항) 점검을 B2-01 에 맡기고,
  B1-02 는 수집·이용 기준(법 제15조제2항) 칸 누락으로 미흡을 내지 않고 메모만 둔다. 강조 점검은 그대로.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_rule_and_html import make_block


def by_rule(lines, checked=False):
    block = make_block(lines, checked=checked)
    findings = rule_engine.evaluate([block])
    return block, {f["rule_id"]: f for f in findings if f["consent_block_id"] in (block.id, None)}


# ---- EMPHASIS-DUP-MEMO (S3-16) -----------------------------------------------------------------------------
EMPHASIS_DUP = {
    "health": ["[필수] 민감정보 처리 동의", "수집 항목: 진료 기록(과거 병력)", "수집 목적: 맞춤 재활 운동 상담", "보유 및 이용 기간: 상담 완료 후 1년",
               "동의를 거부할 권리가 있으며, 거부 시 상담이 제한됩니다."],
    "passport": ["[필수] 고유식별정보 수집·이용 동의", "수집 항목: 여권번호", "수집 목적: 항공권 발권", "보유 기간: 여행 종료 후 3개월",
                 "동의를 거부할 수 있으며 거부 시 항공권 발권이 어렵습니다."],
    "license": ["[필수] 운전면허 정보 수집 동의", "수집 항목: 운전면허번호, 면허 종류", "수집 목적: 차량 대여 자격 확인", "보유 기간: 대여 종료 후 1년",
                "동의를 거부할 권리가 있으며 거부 시 차량 대여가 불가합니다."],
}


@pytest.mark.parametrize("variant", sorted(EMPHASIS_DUP))
def test_EMPHASIS_DUP_MEMO_common_rule_notes_case_rule(variant):
    _, rules = by_rule(EMPHASIS_DUP[variant])
    assert rules["B1-02"]["status"] == "deficient" and rules["CMN-04-01"]["status"] == "deficient"   # 판정 그대로
    assert "Case 규칙 B1-02도 지적" in rules["CMN-04-01"]["reason"], rules["CMN-04-01"]["reason"]


def test_EMPHASIS_DUP_MEMO_counterexample_no_case_emphasis_rule():
    _, rules = by_rule(["[선택] 체험단 개인정보 수집·이용 동의", "수집 목적: 체험단 선정 연락", "수집 항목: 이름, 휴대전화번호", "보유 기간: 체험 종료 후 3개월",
                        "동의를 거부할 수 있으며 거부해도 회원가입이 가능합니다."])
    assert "Case 규칙" not in rules["CMN-04-01"]["reason"]


# ---- OVERSEAS-LEGAL-CITE (CMN-F01) -------------------------------------------------------------------------
OVERSEAS_ONLY = {
    "customs": ["[필수] 개인정보 국외 이전 동의", "이전 항목: 이름, 주소", "이전되는 국가: 미국", "이전받는 자: Example Inc. (privacy@example.com)",
                "이용 목적: 관계 법령에 따른 세관 신고 의무 이행", "보유 및 이용 기간: 신고 완료 후 1년"],
    "treaty": ["[필수] 해외 송금 정보 국외 이전 동의", "이전 항목: 이름, 계좌번호", "이전되는 국가: 일본", "이전받는 자: Sakura Bank Ltd. (info@sakura.example)",
               "이용 목적: 법령에 따른 외화 송금 신고 의무 이행", "보유 및 이용 기간: 송금 완료 후 5년"],
    "tax": ["[필수] 국외 이전 동의", "이전 항목: 이름, 납세자 번호", "이전되는 국가: 독일", "이전받는 자: Muster GmbH (kontakt@muster.example)",
            "이용 목적: 관계 법령상 조세 정보 교환 의무 이행", "보유 및 이용 기간: 이전일로부터 3년"],
}


@pytest.mark.parametrize("variant", sorted(OVERSEAS_ONLY))
def test_OVERSEAS_LEGAL_CITE_overseas_only(variant):
    _, rules = by_rule(OVERSEAS_ONLY[variant])
    reason = rules["CMN-01-01"]["reason"]
    assert rules["CMN-01-01"]["status"] == "deficient" and "(법 제28조의8제1항제2호)" in reason and "제17조제1항제2호" not in reason, reason


def test_OVERSEAS_LEGAL_CITE_with_third_party():
    _, rules = by_rule(["[필수] 개인정보 국외 제3자 제공 동의", "제공받는 자: Example Inc. (privacy@example.com)", "이전되는 국가: 미국",
                        "제공 목적: 관계 법령에 따른 자료제출 의무 이행", "제공 항목: 이름", "제공받는 자의 보유·이용 기간: 1년"])
    assert "(법 제17조제1항제2호, 제28조의8제1항제2호)" in rules["CMN-01-01"]["reason"], rules["CMN-01-01"]["reason"]


def test_OVERSEAS_LEGAL_CITE_counterexample_third_party_only():
    _, rules = by_rule(["[필수] 개인정보 제3자 제공 동의", "제공받는 자: 관할 세무서", "제공 목적: 관계 법령에 따른 자료제출 의무 이행", "제공 항목: 이름",
                        "제공받는 자의 보유·이용 기간: 1년"])
    reason = rules["CMN-01-01"]["reason"]
    assert "(법 제17조제1항제2호)" in reason and "제28조의8" not in reason, reason


# ---- B1-THIRD-NOTE (AB-F05 (가)) ---------------------------------------------------------------------------
THIRD_SENSITIVE = {
    "health_insurer": ["[필수] 민감정보 제3자 제공 동의", "제공받는 자: 든든손해보험(주)(02-111-2222)", "제공 항목: 진료 기록", "동의를 거부할 수 있으며 거부 시 보험 심사가 지연됩니다."],
    "passport_agency": ["[필수] 고유식별정보 제3자 제공 동의", "제공받는 자: 하늘여행사(02-333-4444)", "제공 항목: 여권번호", "동의를 거부할 수 있으며 거부 시 발권이 어렵습니다."],
    "license_rental": ["[필수] 운전면허번호 제3자 제공 동의", "제공받는 자: 바람렌터카(주)(02-555-6666)", "제공 항목: 운전면허번호", "동의를 거부할 수 있으며 거부 시 대여가 어렵습니다."],
}


@pytest.mark.parametrize("variant", sorted(THIRD_SENSITIVE))
def test_B1_THIRD_NOTE_third_party_block_defers_to_b2_01(variant):
    block, rules = by_rule(THIRD_SENSITIVE[variant])
    assert block.context["third_party"] and "B-1" in block.case_ids, (block.case_ids, block.context["third_party"])
    finding = rules["B1-02"]
    assert "필수 고지사항을 화면에서 찾지 못했습니다" not in finding["reason"] and "B2-01" in finding["reason"], finding["reason"]


def test_B1_THIRD_NOTE_counterexample_collection_block_still_checked():
    _, rules = by_rule(["[필수] 민감정보 처리 동의", "수집 항목: 진료 기록", "수집 목적: 재활 상담", "동의를 거부할 수 있으며 거부 시 상담이 제한됩니다."])
    finding = rules["B1-02"]
    assert finding["status"] == "deficient" and "보유 및 이용 기간" in finding["reason"] and "법 제15조제2항" in finding["reason"], finding["reason"]
