"""외부 감사 D 묶음 중 결정 난 절충안(2026-12-06 사용자 결정, decisions.md; 2026-12-07 지시로 구현). OCR 없음.
문구는 감사 재현 입력·실제 캡처 문구와 겹치지 않게 지었다.

원리(유형 ID):
- RETENTION-CITE-SPECIFIC(S2-16·CMN-F05): 동의(B·C형) 블록의 보유기간 구체성 사유는 '알려야 할 사항'(법 제15조제2항제3호, 제3자 제공이면 제17조제2항제4호)과
  '동의 내용은 구체적·명확해야 함'(시행령 제17조제1항제2호)을 근거로 들고, 중요한 내용이라는 점(시행령 제17조제3항)을 함께 인용한다. A형 안내문은 그대로.
- OPTIONAL-CONVERT-REVIEW(S2-07·08): 안내문 전환(CMN-01-01)은 필수(B형)는 미흡, 선택(C형)은 확인필요·권고 문체. C형은 전환 대상 예외를 쓰지 않으므로
  거부권(CMN-02-02)·강조(CMN-04-01)·동의 수단(CMN-05-01) 점검을 그대로 한다.
- RRN-LAW-BASIS(S3-07): 주민등록번호를 동의 수단으로 받아도, 화면에 개인정보 보호법 외 법률명 + 조항(법령상 근거)이 있으면 위반 대신 확인필요 + 질의.
  근거 없이 동의 수단만 있으면 위반 그대로('관계 법령에 따라'·개인정보 보호법 조항만 있는 경우 포함).
- OVERSEAS-REFUSAL-BOTH(S3-20): 국외 이전 제5호는 거부 방법·절차와 거부의 효과를 모두 알려야 한다. '거부하시려면 …'은 방법 문장이지 효과가 아니다.
- C5-06-QUESTION(S4-08): C5-06 질의는 '적극적 참여'가 아니라 '고객이 명시적으로 신청한 쿠폰인지'(8차 Q&A 01-01, 결정 D1 (b)).
"""
from __future__ import annotations

import pytest

from app import config
from app.services import rule_engine
from test_rule_and_html import make_block


def by_rule(lines, checked=...):
    block = make_block(lines, checked) if checked is not ... else make_block(lines)
    findings = rule_engine.evaluate([block])
    return block, {f["rule_id"]: f for f in findings if f["consent_block_id"] in (block.id, None)}


REFUSE = "동의를 거부할 수 있으며 거부해도 회원가입이 가능합니다."

# ---- RETENTION-CITE-SPECIFIC (S2-16·CMN-F05) -------------------------------------------------------------
RETENTION = {
    "period_only": "보유 기간: 3년",
    "law_without_start": "보유 기간: 「전자상거래 등에서의 소비자보호에 관한 법률」에 따라 5년",
    "vague": "보유 기간: 회사가 정한 기간",
}


@pytest.mark.parametrize("variant", sorted(RETENTION))
def test_RETENTION_CITE_SPECIFIC_consent_block(variant):
    _, rules = by_rule(["[선택] 사은품 배송 개인정보 수집·이용 동의", "수집 목적: 사은품 배송", "수집 항목: 이름, 주소", RETENTION[variant], REFUSE], checked=False)
    reason = rules["CMN-03-01"]["reason"]
    assert rules["CMN-03-01"]["status"] == "deficient", reason
    assert "법 제15조제2항제3호" in reason and "시행령 제17조제1항제2호" in reason and "시행령 제17조제3항" in reason, reason


@pytest.mark.parametrize("variant", sorted(RETENTION))
def test_RETENTION_CITE_SPECIFIC_third_party_block(variant):
    line = RETENTION[variant].replace("보유 기간", "제공받는 자의 보유·이용 기간")
    _, rules = by_rule(["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 푸른숲캠핑 주식회사(031-222-3333)", "제공 목적: 캠핑장 예약 확인", "제공 항목: 이름, 휴대전화번호",
                        line, REFUSE], checked=False)
    reason = rules["CMN-03-01"]["reason"]
    assert rules["CMN-03-01"]["status"] == "deficient", reason
    assert "법 제17조제2항제4호" in reason and "시행령 제17조제1항제2호" in reason and "법 제15조제2항제3호" not in reason, reason


def test_RETENTION_CITE_SPECIFIC_counterexample_notice_unchanged():
    _, rules = by_rule(["[안내] 개인정보 수집·이용 안내", "수집 목적: 사은품 배송", "수집 항목: 이름, 주소", "보유 기간: 3년", "법적 근거: 법 제15조제1항제4호"])
    assert "시행령 제17조제1항제2호" not in rules["CMN-03-01"]["reason"]


# ---- OPTIONAL-CONVERT-REVIEW (S2-07·08) --------------------------------------------------------------------
OPTIONAL_CONTRACT = {
    "delivery": ["[선택] 주문 정보 수집·이용 동의", "수집 목적: 주문 상품 배송을 위한 계약 이행", "수집 항목: 수령인 이름, 배송지 주소", "보유 기간: 배송 완료 후 3개월"],
    "membership": ["[선택] 회원 정보 수집·이용 동의", "수집 목적: 회원 가입 의사 확인 및 회원 관리", "수집 항목: 이름, 휴대전화번호", "보유 기간: 회원 탈퇴 시까지"],
    "inquiry": ["[선택] 문의 접수 개인정보 수집·이용 동의", "수집 목적: 문의 접수 및 답변 회신", "수집 항목: 이름, 이메일", "보유 기간: 답변 완료 후 6개월"],
}


@pytest.mark.parametrize("variant", sorted(OPTIONAL_CONTRACT))
def test_OPTIONAL_CONVERT_REVIEW_optional_block_is_review(variant):
    block, rules = by_rule(OPTIONAL_CONTRACT[variant], checked=False)
    assert block.type == "C"
    finding = rules["CMN-01-01"]
    assert finding["status"] == "needs_review", (finding["status"], finding["reason"])
    assert "권고" in finding["reason"] and "제공해야 합니다" not in finding["reason"] and finding["audit_questions"]
    assert block.context["notice_kind"] == "consent"   # 전환 대상 예외를 쓰지 않는다


@pytest.mark.parametrize("variant", sorted(OPTIONAL_CONTRACT))
def test_OPTIONAL_CONVERT_REVIEW_optional_block_keeps_consent_checks(variant):
    # 거부권 문장이 없다 — 전환 대상이면 '해당없음/메모'였던 거부권 누락을 C형에서는 지적한다(S2-08)
    block, rules = by_rule(OPTIONAL_CONTRACT[variant], checked=False)
    assert rules["CMN-02-02"]["status"] == "deficient", rules["CMN-02-02"]["reason"]
    assert rules["CMN-05-01"]["status"] != "not_applicable" or "안내문 전환" not in rules["CMN-05-01"]["reason"]
    assert "안내문 전환 대상이라 강조를 점검하지 않음" not in rules["CMN-04-01"]["reason"]


@pytest.mark.parametrize("variant", sorted(OPTIONAL_CONTRACT))
def test_OPTIONAL_CONVERT_REVIEW_counterexample_mandatory_stays_deficient(variant):
    lines = [OPTIONAL_CONTRACT[variant][0].replace("[선택]", "[필수]"), *OPTIONAL_CONTRACT[variant][1:]]
    block, rules = by_rule(lines, checked=False)
    assert block.type == "B" and block.context["notice_kind"] == "convert"
    assert rules["CMN-01-01"]["status"] == "deficient"


# ---- RRN-LAW-BASIS (S3-07) ---------------------------------------------------------------------------------
def rrn_block(basis_line):
    return ["[필수] 주민등록번호 수집·이용 동의", "수집 항목: 주민등록번호", "수집 목적: 원천징수 및 지급명세서 제출", basis_line, "보유 기간: 지급 완료 후 5년",
            "동의를 거부할 수 있으며 거부 시 상금 지급이 제한됩니다."]


@pytest.mark.parametrize("basis", ["법적 근거: 「소득세법」 제145조", "근거 법령: 소득세법 시행령 제213조", "「의료법」 제22조에 따라 수집합니다."])
def test_RRN_LAW_BASIS_specific_other_law_is_review(basis):
    _, rules = by_rule(rrn_block(basis), checked=False)
    finding = rules["A3-02"]
    assert finding["status"] == "needs_review", (finding["status"], finding["reason"])
    assert any("체크박스가 동의인지 열람 확인인지" in q for q in finding["audit_questions"]), finding["audit_questions"]


@pytest.mark.parametrize("basis", ["관계 법령에 따라 수집합니다.", "「개인정보 보호법」 제24조의2에 따라 수집합니다.", "수집 근거: 회사 내부 규정"])
def test_RRN_LAW_BASIS_counterexample_without_specific_other_law_stays_violation(basis):
    _, rules = by_rule(rrn_block(basis), checked=False)
    assert rules["A3-02"]["status"] == "violation", rules["A3-02"]["reason"]


# ---- OVERSEAS-REFUSAL-BOTH (S3-20) -------------------------------------------------------------------------
OVERSEAS = ["[선택] 개인정보 국외 이전 동의", "이전 항목: 이름, 주소", "이전되는 국가: 미국", "이전 일시 및 방법: 주문 시 네트워크 전송",
            "이전받는 자: Example Inc. (privacy@example.com)", "이용 목적: 해외 배송", "보유 및 이용 기간: 배송 완료 후 1개월"]


@pytest.mark.parametrize("sentence", [
    "국외 이전을 원하지 않으시면 고객센터(1600-0000)로 요청해 주세요.",                       # 방법만
    "이전을 거부하시려면 마이페이지에서 철회를 신청하실 수 있습니다.",                       # 방법만('거부하시려면'은 효과가 아님)
    "국외 이전을 거부하실 수 있으며, 거부 시 해외 직구 서비스를 이용할 수 없습니다.",        # 효과만
], ids=["method_center", "method_mypage", "effect_only"])
def test_OVERSEAS_REFUSAL_BOTH_one_of_method_or_effect_is_deficient(sentence):
    _, rules = by_rule([*OVERSEAS, sentence], checked=False)
    finding = rules["C6-01"]
    assert finding["status"] == "deficient" and "제5호" in finding["reason"], finding["reason"]


@pytest.mark.parametrize("sentence", [
    "국외 이전을 원하지 않으시면 고객센터로 요청해 주세요. 거부하시면 해외 배송을 이용하실 수 없습니다.",
    "이전 거부는 마이페이지에서 신청하실 수 있으며, 거부해도 국내 배송 서비스는 제한 없이 이용하실 수 있습니다.",
    "이전을 거부하시려면 고객센터로 연락해 주세요. 거부 시 해외 배송 서비스가 제한됩니다.",
], ids=["center_effect", "mypage_no_disadvantage", "center_limited"])
def test_OVERSEAS_REFUSAL_BOTH_method_and_effect_is_conforming(sentence):
    _, rules = by_rule([*OVERSEAS, sentence], checked=False)
    assert rules["C6-01"]["status"] == "conforming", rules["C6-01"]["reason"]


# ---- C5-06-QUESTION (S4-08) --------------------------------------------------------------------------------
def test_C5_06_QUESTION_catalog_question_follows_d1b():
    rule = next(rule for rule in config.catalog_rules() if rule["rule_id"] == "C5-06")
    questions = " ".join(rule["audit_questions"] if isinstance(rule["audit_questions"], list) else [rule["audit_questions"]])
    assert "적극적 참여" not in questions and "명시적으로 신청한 쿠폰" in questions, questions
