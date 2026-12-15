"""광고 수신 동의 블록의 강조 누락 근거 표기(유형 ID AD-RECEPTION-CITE, 7단계, 2026-12-13 사용자 결정 — 평가용 세트 4 new_05).

원리: 광고성 정보 수신 동의(정보통신망법 제50조)만 받는 블록의 CMN-04-01 미흡은 판정은 그대로이고, 근거는 '검수 기준 — 시행령 제17조제3항제1호 취지,
ISMS-P 3.1.7 결함 관행'으로 적는다. 강조 의무는 개인정보 처리 동의(법 제22조제2항)의 것이므로 조문을 직접 근거로 쓰지 않고, '정보통신망법 위반'으로도 쓰지 않는다.
반례: 개인정보 처리 동의를 함께 받는 블록(항목·보유기간·제공받는 자 칸이 있거나 제목·동의 문구에 마케팅 활용이 있음)은 법 제22조제2항 근거 그대로.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_consent_units import build

CITE = "검수 기준 — 시행령 제17조제3항제1호 취지, ISMS-P 3.1.7 결함 관행"
LAW = "법 제22조제2항, 시행령 제17조제3항"


def emphasis(lines):
    view = build([*lines, "위 내용에 동의합니다"], [(len(lines), [40.0], "checkbox")])
    return next(f for f in rule_engine.evaluate([view]) if f["rule_id"] == "CMN-04-01" and f["consent_block_id"] == view.id)


@pytest.mark.parametrize("lines", [
    ["[선택] 광고성 정보 수신 동의", "할인 행사 광고를 문자로 발송해 드립니다.", "수신을 원하지 않으시면 언제든지 거부하실 수 있습니다."],
    ["[선택] 홍보 이메일 수신 동의", "신규 강좌 홍보 안내를 이메일로 보내드립니다.", "수신 동의는 설정 메뉴에서 바꿀 수 있습니다."],
    ["[선택] 광고 앱 푸시 수신 동의", "이용 목적: 계절 상품 광고 전송", "동의하지 않아도 앱을 이용할 수 있습니다."],
], ids=["sms", "email", "push-with-purpose"])
def test_AD_RECEPTION_CITE_reception_only_block(lines):
    finding = emphasis(lines)
    assert finding["status"] == "deficient", finding["reason"]
    assert CITE in finding["reason"] and LAW not in finding["reason"], finding["reason"]
    assert "정보통신망법" not in finding["reason"]


@pytest.mark.parametrize("lines", [
    ["[선택] 개인정보 마케팅 활용 동의", "이용 목적: 신상품 홍보 안내", "수집 항목: 휴대전화번호", "보유 기간: 동의 철회 시까지"],
    ["[선택] 광고성 정보 수신 동의", "이용 목적: 할인 광고 문자 발송", "수집 항목: 휴대전화번호", "보유 기간: 동의 철회 시까지"],
    ["[선택] 마케팅 활용 및 광고성 정보 수신 동의", "할인 행사 광고를 문자로 발송해 드립니다.", "수신 동의는 설정 메뉴에서 바꿀 수 있습니다."],
], ids=["processing", "reception-with-processing-notice", "processing-and-reception-title"])
def test_AD_RECEPTION_CITE_counterexample_processing_consent_keeps_law(lines):
    finding = emphasis(lines)
    assert finding["status"] == "deficient", finding["reason"]
    assert LAW in finding["reason"] and CITE not in finding["reason"], finding["reason"]
