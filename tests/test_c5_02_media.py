"""C5-02 명시적 사전 동의의 '전송매체 유형'(2026-12-02 사용자 결정 D3 (a), docs/audit/01_근거원천_스팸안내서8차.md 3절). OCR 없음.

원리(유형 ID AD-MEDIA-TYPE): 8차 안내서 14쪽은 명시적 사전 동의의 정의에 '전송매체 유형'을 더했고, Q&A 02-08 은 "어떤 전송매체를 통해 어떤 광고를
전송받게 되는지 인지할 수 있도록 고지된 상태에서" 동의를 받으라고 한다(매체'별' 선택은 여전히 권장 — C5-03). 광고 수신 동의 블록에 전송매체
(문자·이메일·앱 푸시·전화·메신저)가 하나도 적혀 있지 않으면 C5-02 확인필요 + 질의. 매체가 적혀 있으면 이 사유로는 지적하지 않는다.
이미 미흡·위반인 블록은 상태가 그대로이고 사유만 붙는다.
"""
from __future__ import annotations

import pytest

from app.services import accuracy
from test_r2c import CONSENT, _eval

QUESTION = "어떤 전송매체(문자·이메일·앱 푸시 등)로 광고를 보내는지 동의 화면(상세 포함)에 고지하는지"


def _c5_02(lines):
    views, findings = _eval((lines, CONSENT))
    found = [f for f in findings if f["rule_id"] == "C5-02" and f["consent_block_id"] == views[0].id]
    return found[0] if found else None


@pytest.mark.parametrize("lines", [
    ["[선택] 광고성 정보 수신 동의", "이벤트·할인 혜택 등 광고성 정보를 보내드립니다."],
    ["[선택] 광고성 정보 수신 동의", "목적: 신상품 광고성 정보 전송", "항목: 이름", "보유 기간: 동의 철회 시까지"],
    ["[선택] 가나다몰의 광고성 정보 수신에 동의합니다", "신규 강좌와 특가 소식을 광고로 안내합니다."],
])
def test_AD_MEDIA_TYPE_no_media_is_needs_review_with_question(lines):
    finding = _c5_02(lines)
    assert finding is not None and finding["status"] == "needs_review", finding
    assert not accuracy.is_default_review(finding), finding.get("reason_codes")
    assert QUESTION in finding["audit_questions"], finding["audit_questions"]


@pytest.mark.parametrize("lines", [
    ["[선택] 광고성 정보 수신 동의", "이벤트·할인 혜택 등 광고성 정보를 문자와 이메일로 보내드립니다."],
    ["[선택] 광고성 정보 수신 동의", "목적: 신상품 광고성 정보 앱 푸시 전송", "항목: 이름", "보유 기간: 동의 철회 시까지"],
    ["[선택] 가나다몰의 광고성 정보 수신에 동의합니다", "신규 강좌와 특가 소식을 카카오톡 알림톡으로 안내합니다."],
])
def test_AD_MEDIA_TYPE_media_written_is_conforming(lines):
    finding = _c5_02(lines)
    assert finding is not None and finding["status"] == "conforming", finding


def test_AD_MEDIA_TYPE_existing_deficiency_keeps_status_and_adds_reason():
    finding = _c5_02(["[선택] 마케팅 정보 수신 동의", "이벤트 소식 등 광고성 정보를 보내드립니다."])   # 체크 줄에 '광고' 없고 상세에만 → 미흡
    assert finding["status"] == "deficient"
    assert "전송매체" in finding["reason"]
