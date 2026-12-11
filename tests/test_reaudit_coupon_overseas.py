"""재감사 3단계 — 쿠폰·국외 이전(유형 ID COUPON-ENTRY·OVERSEAS-PURPOSE-LABEL·OVERSEAS-COUNTRY-NAME·OVERSEAS-CORP-INDEPENDENT, 2026-12-08 사용자 결정).

원리:
- COUPON-ENTRY(R-12, 재발 S3-10·S3-11): 8차 안내서 13쪽 예시의 예외는 적립식 포인트뿐이다. 이벤트 '응모'로 받은 쿠폰은 이벤트 참여 보상 쿠폰과 같다 —
  동의 없는 알림으로 설명하면 확인필요 + 질의 "이벤트 참여로 받은 쿠폰을 정보주체가 명시적으로 신청한 것인지"(결정 D1 (b)). '응모'를 예외어에서 뺀다.
  고치기 전에는 '응모'가 예외어라 질의 없는 기본 확인필요였고, 같은 구절에 일방 제공 명목(회원가입)이 있어도 위반이 나오지 않았다.
- OVERSEAS-PURPOSE-LABEL(R-13, 재발 S4-11): 국외 이전 동의의 '이전 목적'·'국외 이전 목적' 라벨은 목적 칸이다(국외 이전 블록에서는 이전받는 자의 이용 목적).
- OVERSEAS-COUNTRY-NAME(R-14·재발 CS-F06·AB-F06): 이전되는 국가 칸 값에 국가명이 하나도 없으면 확인필요, 지역·전체 표현('전 세계'·'아시아 지역'·
  '서비스 이용 국가'·'EU 회원국')이면 미흡(법 제28조의8제2항제2호). 예시 문구가 아니라 '국가명 존재'로 판단한다.
- OVERSEAS-CORP-INDEPENDENT(NEW-06): 국가가 포괄적이라는 지적이 이전받는 자의 법인 여부·연락처 확인필요를 가리지 않는다(이전받는 자 자체가 포괄적이거나
  링크일 때만 생략).
"""
from __future__ import annotations

import pytest

from app.services import accuracy
from test_audit_a_rest import by_rule
from test_audit_c_engine import overseas
from test_coupon_8th import _a7

EVENT_QUESTION = "이벤트 참여로 받은 쿠폰을 정보주체가 명시적으로 신청한 것인지"


@pytest.mark.parametrize("line", [
    "경품 이벤트 응모로 받은 할인쿠폰의 소멸 안내는 서비스 알림으로 발송됩니다.",
    "응모 이벤트에서 지급된 적립금의 만료 안내는 수신 동의와 관계없이 전송합니다.",
    "추첨 응모 보상 마일리지의 사용기한 알림은 정보성 메시지로 보내드립니다.",
])
def test_COUPON_ENTRY_entry_coupon_is_event_coupon(line):
    finding = _a7(line)
    assert finding is not None and finding["status"] == "needs_review", finding
    assert not accuracy.is_default_review(finding) and EVENT_QUESTION in " ".join(finding["audit_questions"]), finding


@pytest.mark.parametrize("line", [
    "회원가입 쿠폰은 응모 이벤트와 별개로 수신 동의와 관계없이 서비스 알림으로 발송됩니다.",
    "생일 축하 응모 쿠폰의 소멸 안내는 서비스 알림으로 발송됩니다.",
    "가입 기념 응모 이벤트 적립금 만료 안내는 정보성 메시지로 보내드립니다.",
])
def test_COUPON_ENTRY_unilateral_with_entry_word_is_violation(line):
    finding = _a7(line)
    assert finding is not None and finding["status"] == "violation", finding


def test_COUPON_ENTRY_counterexample_purchase_points_exempt():
    finding = _a7("구매 금액의 2% 적립금 소멸 예정 안내는 거래 정보로 발송됩니다.")
    assert finding is None or accuracy.is_default_review(finding) or finding["status"] == "not_applicable", finding


# ---- 국외 이전 ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("label", ["이전 목적", "국외 이전 목적", "이전의 목적"])
def test_OVERSEAS_PURPOSE_LABEL_transfer_purpose_is_purpose(label):
    lines = [line.replace("이용 목적: 해외 배송", f"{label}: 해외 배송") for line in overseas("Example Inc. (privacy@example.com)", "미국", "[필수]")]
    _, rules = by_rule(lines, checked=False)
    finding = rules["B3-02"]
    assert "제4호" not in finding["reason"], finding["reason"]


def test_OVERSEAS_PURPOSE_LABEL_counterexample_missing_purpose_still_flagged():
    lines = [line for line in overseas("Example Inc. (privacy@example.com)", "미국", "[필수]") if not line.startswith("이용 목적")]
    _, rules = by_rule(lines, checked=False)
    assert "제4호" in rules["B3-02"]["reason"]


@pytest.mark.parametrize("country", ["전 세계", "아시아 지역", "서비스 이용 국가", "EU 회원국", "해외 서버 소재 국가"])
def test_OVERSEAS_COUNTRY_NAME_region_or_whole_is_deficient(country):
    _, rules = by_rule(overseas("Example Inc. (privacy@example.com)", country), checked=False)
    finding = rules["C6-01"]
    assert finding["status"] == "deficient" and "국가" in finding["reason"], (country, finding["reason"])


@pytest.mark.parametrize("country", ["클라우드 리전", "AWS 데이터센터", "Example Inc. 서버 위치"])
def test_OVERSEAS_COUNTRY_NAME_no_country_name_is_review(country):
    _, rules = by_rule(overseas("Example Inc. (privacy@example.com)", country), checked=False)
    finding = rules["C6-01"]
    assert finding["status"] == "needs_review" and "국가명" in finding["reason"] and finding["audit_questions"], (country, finding["reason"])


@pytest.mark.parametrize("country", ["미국", "일본, 싱가포르", "아일랜드(더블린)", "USA", "독일 및 프랑스"])
def test_OVERSEAS_COUNTRY_NAME_counterexample_named_country(country):
    _, rules = by_rule(overseas("Example Inc. (privacy@example.com)", country), checked=False)
    assert rules["C6-01"]["status"] == "conforming", (country, rules["C6-01"]["reason"])


@pytest.mark.parametrize("recipient", ["홍길동", "김하늘", "Lee Minho"])
def test_OVERSEAS_CORP_INDEPENDENT_vague_country_keeps_corp_question(recipient):
    _, rules = by_rule(overseas(recipient, "해외"), checked=False)
    finding = rules["C6-01"]
    assert "overseas_country_vague" in finding["reason_codes"] and "overseas_contact_corp_unknown" in finding["reason_codes"], finding["reason_codes"]


def test_OVERSEAS_CORP_INDEPENDENT_counterexample_vague_recipient_skips_corp_question():
    _, rules = by_rule(overseas("해외 제휴사 등", "미국"), checked=False)
    assert "overseas_contact_corp_unknown" not in rules["C6-01"]["reason_codes"]
