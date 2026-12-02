"""8차 안내서 쿠폰 기준(2026-12-02 사용자 결정 D1·D2, docs/audit/01_근거원천_스팸안내서8차.md 3절). OCR 없음.

원리(유형 ID COUPON-EVENT, D1 (b)): 8차 안내서 13쪽에서 '이벤트 참여·쿠폰 다운로드로 발급된 쿠폰' 예외가 빠졌다. 쿠폰 다운로드는 정보주체가
쿠폰을 명시적으로 신청한 것(Q&A 01-01 "고객이 명시적으로 신청한 적이 없는 쿠폰")이라 예외를 유지하고, 이벤트 참여 보상 쿠폰은 명시적 신청인지
화면으로 알 수 없어 동의 없는 알림으로 설명하면 위반이 아니라 확인필요(질의)로 둔다. 일방 제공 명목(회원가입·생일 등)이 함께 있으면 위반 그대로.
"""
from __future__ import annotations

import pytest

from app.services import accuracy
from test_r2c import CONSENT, _eval, _status

BASE = ["[선택] 광고성 정보 수신 동의", "광고성 정보를 문자로 받습니다."]


def _a7(line):
    views, findings = _eval(([*BASE, line], CONSENT))
    found = [f for f in findings if f["rule_id"] == "A7-01" and f["consent_block_id"] == views[0].id]
    return found[0] if found else None


@pytest.mark.parametrize("line", [
    "출석체크 이벤트에 참여하여 받은 할인쿠폰의 소멸 예정 안내는 서비스 알림으로 전송합니다.",
    "룰렛 이벤트 참여 보상 적립금의 만료 안내는 수신 동의와 관계없이 발송됩니다.",
    "퀴즈 이벤트에 참여해서 받은 마일리지 사용기한 알림은 정보성 메시지로 보내드립니다.",
])
def test_COUPON_EVENT_participation_coupon_is_needs_review_with_question(line):
    finding = _a7(line)
    assert finding is not None and finding["status"] == "needs_review", finding
    assert not accuracy.is_default_review(finding), finding.get("reason_codes")
    assert any("명시적으로 신청" in question for question in finding["audit_questions"]), finding["audit_questions"]


@pytest.mark.parametrize("line", [
    "쿠폰함에서 다운로드한 쿠폰의 만료 안내는 서비스 알림으로 발송됩니다.",
    "직접 다운로드 받으신 할인쿠폰 소멸 안내는 정보성 알림으로 보내드립니다.",
    "고객님이 신청하신 쿠폰의 사용기한 안내는 수신 동의와 관계없이 발송됩니다.",
])
def test_COUPON_EVENT_download_or_requested_coupon_stays_exempt(line):
    finding = _a7(line)
    assert finding is None or (finding["status"] != "violation" and accuracy.is_default_review(finding)), finding


def test_COUPON_EVENT_unilateral_event_coupon_is_still_violation():
    finding = _a7("가입 축하 이벤트 참여 쿠폰의 소멸 안내는 서비스 알림으로 발송됩니다.")
    assert finding is not None and finding["status"] == "violation"


# 원리(유형 ID COUPON-UNREQUESTED, D2 (b)): 8차 Q&A 01-01(73쪽)은 '고객이 명시적으로 신청한 적이 없는 쿠폰·마일리지'의 발급·소멸 안내를 광고성으로 본다.
# 일방 제공 명목(회원가입·생일 등) 목록 밖의 쿠폰·마일리지·포인트 안내를 동의 없는 알림으로 설명하면, 명시적 신청인지·유상거래 적립인지 화면으로 알 수 없으므로
# 위반이 아니라 확인필요 + 질의 "정보주체가 명시적으로 신청한 쿠폰인지"로 둔다(새 위반을 만들지 않음). 예외(구매 적립·다운로드·신청한 쿠폰)와 알림 설명이 없는 줄은 그대로.
@pytest.mark.parametrize("line", [
    "보유하신 할인쿠폰의 소멸 예정 안내는 서비스 알림으로 발송됩니다.",
    "적립된 마일리지의 만료 안내는 수신 동의와 관계없이 전송합니다.",
    "포인트 소멸 예정 알림은 정보성 메시지로 보내드립니다.",
])
def test_COUPON_UNREQUESTED_coupon_outside_list_is_needs_review_with_question(line):
    finding = _a7(line)
    assert finding is not None and finding["status"] == "needs_review", finding
    assert not accuracy.is_default_review(finding), finding.get("reason_codes")
    assert "정보주체가 명시적으로 신청한 쿠폰인지" in finding["audit_questions"], finding["audit_questions"]


@pytest.mark.parametrize("line", [
    "구매 금액의 1% 적립금 소멸 예정 안내는 거래 정보로 발송됩니다.",   # 구매 적립(유상거래)
    "보유 쿠폰은 마이페이지 쿠폰함에서 확인할 수 있습니다.",            # 알림 설명 없음
    "주문하신 상품의 배송 안내는 서비스 알림으로 발송됩니다.",          # 쿠폰 아님
])
def test_COUPON_UNREQUESTED_exempt_or_no_claim_stays_default(line):
    finding = _a7(line)
    assert finding is None or accuracy.is_default_review(finding) or finding["status"] == "not_applicable", finding
