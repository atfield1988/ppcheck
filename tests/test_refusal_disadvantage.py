"""CMN-02-02 동의 거부에 따른 불이익 — 화면 기준 적합(2026-11-24 사용자 결정 8).

원리(유형 ID refusal_disadv_*):
- B형(필수): 동의 거부권 문장 + 대상이 구체적인 불이익 문장이 있으면 적합(필수 동의는 거부 시 그 서비스 이용 불가가 정당한 고지).
- C형(선택): 거부권 문장 + 불이익이 그 동의 기능에만 한정되면 적합. 한정 여부는 블록 범주(처리 영역 — 마케팅·제3자 제공 등)와
  불이익 문장(거부 조건 뒤의 결과 절)이 같은 범주 어휘(regex_patterns.yaml areas 의 그 영역 패턴)에 걸리는지로 본다. 문구 목록을 따로 두지 않는다.
  본래 서비스 제한(강제 문구)은 C1-02 등 기존 규칙이 본다.
- 확인필요 유지: 대상 불분명('서비스 이용이 제한될 수 있습니다' — 배치 1), 다른 범주의 불이익, 목록 항목, 강제 문구 있음.
- 적합이어도 질의 "실제 불이익이 고지 내용과 같은지(운영 증거)"를 남긴다(실제성 검증 규칙).
문구·회사명은 원래 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_rule_and_html import make_block

QUESTION = "실제 불이익이 고지 내용과 같은지(운영 증거)"


def finding(lines, checked=False):
    view = make_block(lines, checked=checked)
    found = [item for item in rule_engine.evaluate([view]) if item["rule_id"] == "CMN-02-02"]
    assert len(found) == 1
    return view, found[0]


B_CASES = {
    "refusal_disadv_b_third_party": [
        "[필수] 개인정보 제3자 제공 동의",
        "제공받는 자: 하늘길항공 주식회사",
        "제공 목적: 항공권 발권",
        "제공 항목: 영문 성명, 생년월일",
        "제공받는 자의 보유·이용 기간: 탑승일로부터 1년",
        "동의를 거부할 권리가 있으며, 거부하실 경우 항공권 발권이 불가합니다."],
    "refusal_disadv_b_sensitive": [
        "[필수] 건강정보 수집·이용 동의",
        "수집 목적: 요가 수업 중 부상 예방",
        "수집 항목: 허리 질환 병력",
        "보유 및 이용기간: 수강 종료일로부터 3개월",
        "동의하지 않으실 수 있으나, 동의하지 않으면 수강 신청이 접수되지 않아 수업 참여가 제한됩니다."],
    "refusal_disadv_b_two_sentences": [
        "[필수] 개인정보 제3자 제공 동의",
        "제공받는 자: 바른택배 주식회사",
        "제공 목적: 정기 배송 상품 전달",
        "제공 항목: 수령인 성명, 주소, 연락처",
        "제공받는 자의 보유·이용 기간: 배송 완료 후 6개월",
        "고객님은 위 제공에 대한 동의를 거부할 권리가 있습니다.",
        "다만 거부하시면 정기 배송 상품을 받으실 수 없습니다."],
}

C_CASES = {
    "refusal_disadv_c_marketing_discount": [
        "[선택] 마케팅 정보 수신 동의",
        "목적: 신상품 할인 소식 안내",
        "항목: 휴대전화번호",
        "보유 및 이용기간: 동의 철회 시까지",
        "동의를 거부할 권리가 있으며, 거부하실 경우 할인 소식 안내를 받으실 수 없습니다."],
    "refusal_disadv_c_third_party": [
        "[선택] 개인정보 제3자 제공 동의",
        "제공받는 자: 든든손해보험 주식회사",
        "제공 목적: 여행자 보험 상담",
        "제공 항목: 성명, 연락처",
        "제공받는 자의 보유·이용 기간: 상담 종료 후 3개월",
        "동의를 거부하실 수 있으며, 거부하시면 제3자에게 제공되지 않아 보험 상담 연락을 받으실 수 없습니다."],
    "refusal_disadv_c_ad_sms": [
        "[선택] 광고성 정보 문자 수신 동의",
        "목적: 문자로 보내는 광고성 정보 발송",
        "항목: 휴대전화번호",
        "보유 및 이용기간: 동의 철회 시까지",
        "귀하는 동의하지 않으실 수 있으며, 이 경우 문자로 보내 드리는 광고성 정보를 받으실 수 없습니다."],
}


@pytest.mark.parametrize("case", sorted(B_CASES))
def test_b_type_concrete_disadvantage_conforming(case):
    view, item = finding(B_CASES[case])
    assert view.type == "B"
    assert item["status"] == "conforming", item["reason"]
    assert QUESTION in item["audit_questions"]


@pytest.mark.parametrize("case", sorted(C_CASES))
def test_c_type_limited_disadvantage_conforming(case):
    view, item = finding(C_CASES[case])
    assert view.type == "C"
    assert item["status"] == "conforming", item["reason"]
    assert QUESTION in item["audit_questions"]


COUNTER = {
    # 대상 불분명(배치 1): '서비스 이용이 제한될 수 있습니다'
    "refusal_disadv_vague_b": [
        "[필수] 개인정보 제3자 제공 동의",
        "제공받는 자: 하늘길항공 주식회사",
        "제공 목적: 항공권 발권",
        "제공 항목: 영문 성명",
        "제공받는 자의 보유·이용 기간: 탑승일로부터 1년",
        "동의를 거부할 권리가 있으며, 거부 시 서비스 이용이 제한될 수 있습니다."],
    "refusal_disadv_vague_c": [
        "[선택] 마케팅 정보 수신 동의",
        "목적: 신상품 할인 소식 안내",
        "항목: 휴대전화번호",
        "보유 및 이용기간: 동의 철회 시까지",
        "동의를 거부할 권리가 있으며, 거부하실 경우 서비스 이용이 제한될 수 있습니다."],
    # 다른 범주의 불이익: 마케팅 수신 동의 거부로 포인트 적립이 막힘
    "refusal_disadv_other_category": [
        "[선택] 마케팅 정보 수신 동의",
        "목적: 신상품 할인 소식 안내",
        "항목: 휴대전화번호",
        "보유 및 이용기간: 동의 철회 시까지",
        "동의를 거부할 권리가 있으며, 거부하실 경우 구매 포인트 적립을 받으실 수 없습니다."],
    # 강제 문구: 선택 동의 거부로 본래 서비스 제한
    "refusal_disadv_coercion": [
        "[선택] 마케팅 정보 수신 동의",
        "목적: 신상품 할인 소식 안내",
        "항목: 휴대전화번호",
        "보유 및 이용기간: 동의 철회 시까지",
        "동의를 거부할 권리가 있으며, 동의를 거부하시면 회원가입이 불가합니다."],
}


@pytest.mark.parametrize("case", sorted(COUNTER))
def test_counter_examples_stay_review(case):
    _, item = finding(COUNTER[case])
    assert item["status"] != "conforming", item["reason"]


def test_list_item_stays_review():
    """목록 항목(상세가 다른 화면)은 거부권 문장이 화면에 없어 적합이 아니다."""
    _, item = finding(["[선택] 마케팅 정보 수신 동의 >", "할인 소식을 문자로 보내 드립니다."])
    assert item["status"] == "needs_review"


@pytest.mark.parametrize("case", ["refusal_disadv_vague_b", "refusal_disadv_vague_c", "refusal_disadv_other_category"])
def test_review_has_specific_reason(case):
    """확인필요로 남는 블록은 기본 사유가 아니라 무엇을 확인할지 적힌 사유를 낸다."""
    _, item = finding(COUNTER[case])
    assert item["status"] == "needs_review"
    assert "운영 사실 확인이 필요합니다" not in item["reason"]

