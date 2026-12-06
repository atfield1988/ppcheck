"""제목이 '광고 수신'이고 본문에 광고 발송 문장이 있으면 마케팅(C-5)이다(유형 ID ROUTE-AD-RECEIVE, 2026-12-07 사용자 지시).

원리: 마케팅 영역 표지는 '광고성 정보'·'마케팅' 등이고 '광고' 단독은 표지가 아니다(광고 매체·'광고 없이' 같은 문구 오탐 방지). 그래서
'[선택] 광고 수신 동의'처럼 제목이 '광고 … 수신'이면 본문이 광고 발송을 설명해도 일반 수집·이용(C-1)으로 라우팅되어 C5-02·C5-04 등
광고 규칙이 빠졌다(2026-12-06 야간 묶음 구현 중 발견). 구조 신호 두 가지 — 제목 줄의 '광고'+'수신', 본문 줄의 광고 발송 문장 — 가 함께
있을 때만 마케팅 영역으로 본다. 제목만 있고 발송 문장이 없으면(목록 항목 등) 그대로 둔다.
변형: 제목('[선택] 광고 수신 동의'·'야간 광고 수신 동의 (선택)'·'광고 알림 수신에 대한 동의') × 발송 문장(문자·이메일·앱 푸시, 문장 위치).
"""
from __future__ import annotations

import pytest

from test_rule_and_html import make_block

ROUTED = [
    ["[선택] 광고 수신 동의", "회사는 신상품·할인 광고를 문자(SMS)로 발송합니다.", "동의를 거부할 권리가 있으며 거부해도 회원가입은 가능합니다."],
    ["야간 광고 수신 동의 (선택)", "동의를 거부하셔도 서비스 이용에 제한이 없습니다.", "오후 9시부터 다음 날 오전 8시 사이에도 이벤트 광고를 앱 푸시로 보내드립니다."],
    ["광고 알림 수신에 대한 동의", "수신 매체: 이메일", "쿠폰·혜택 등 광고성 메시지를 이메일로 전송합니다.", "동의하지 않으셔도 서비스를 이용하실 수 있습니다."],
]
UNCHANGED = [
    ["[선택] 광고 수신 동의 >"],                                   # 목록 항목(상세가 다른 화면) — 발송 문장 없음
    ["[선택] 광고 수신 동의", "수집 항목: 휴대전화번호", "보유 기간: 회원 탈퇴 시까지"],  # 발송 문장 없음
]


@pytest.mark.parametrize("lines", ROUTED, ids=["sms", "push_night", "email_label"])
def test_ROUTE_AD_RECEIVE_title_and_send_sentence_is_marketing(lines):
    block = make_block(lines, checked=False)
    assert "marketing" in block.areas and block.primary_case == "C-5", (block.areas, block.case_ids, block.routing_notes)


@pytest.mark.parametrize("lines", UNCHANGED, ids=["list_item", "no_send_sentence"])
def test_ROUTE_AD_RECEIVE_title_without_send_sentence_is_unchanged(lines):
    block = make_block(lines, checked=False)
    assert "marketing" not in block.areas, (block.areas, block.case_ids)


def test_ROUTE_AD_RECEIVE_counterexample_ad_free_service_is_not_marketing():
    """제목에 '광고'·'수신'이 없으면 본문의 '광고 없이' 같은 문구로는 마케팅이 아니다."""
    block = make_block(["[필수] 개인정보 수집 및 이용 동의", "수집 목적: 광고 없이 주문 내역을 문자로 발송", "보유 기간: 회원 탈퇴 시까지"], checked=False)
    assert "marketing" not in block.areas, block.areas
