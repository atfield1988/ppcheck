"""제3자 제공 양호 HTML 의 '제공받는 자의 이용 목적' 칸(실사용 점검 의견 15, 2026-11-27 사용자 승인).

원리(유형 ID):
- HTML-TP-PURPOSE: 제3자 제공·국외 이전 블록의 '목적'·'이용 목적' 칸은 제공받는 자의 이용 목적이다. 규칙 엔진은 이미 이렇게 본다
  (rule_engine.has_slot·_important_groups, 패턴 1.0.27). 양호 HTML 과 보완 입력 폼의 탐지값도 같은 원리로 채운다.
  '제공 목적' 칸(provision_purpose)이 따로 있으면 그 값을 쓴다(반례). 일반 수집·이용 블록의 목적은 그대로 '수집·이용 목적'이다(반례).

합성 블록 문구는 실사용 캡처(캐세이 제휴 화면) 문구와 겹치지 않게 지었다(OCR 없음).
"""
from __future__ import annotations

import pytest

from app.services import html_remediator
from test_structure_units import run

VARIANTS = {
    # '라벨: 값' 한 줄
    "label_value": ["[필수] 개인정보 제3자 제공 동의", "제공받는 자: 주식회사 한빛여행", "목적: 항공권 예약 확인 및 좌석 배정", "제공 항목: 영문 성명, 생년월일", "제공받는 자의 보유 및 이용 기간: 여행 종료 후 3개월", "□"],
    # 표 칸(라벨 열 | 값 열)
    "table": ["[필수] 개인정보 제3자 제공 동의", [("제공받는 자", 80.0), ("누리호텔 주식회사", 320.0)], [("이용 목적", 80.0), ("숙박 예약 이행 및 체크인 본인 확인", 320.0)],
              [("제공 항목", 80.0), ("성명, 휴대전화번호", 320.0)], [("제공받는 자의 보유 및 이용 기간", 80.0), ("숙박 종료일로부터 1년", 320.0)], "□"],
    # 글머리 기호 + 붙은 라벨
    "bullet": ["[선택] 제휴 혜택을 위한 개인정보 제3자 제공 동의", "· 제공받는 자 : 바다카드 주식회사", "· 이용목적 : 제휴 카드 포인트 적립", "· 제공 항목 : 카드 회원번호", "· 제공받는 자의 보유·이용 기간 : 제휴 해지 시까지", "□"],
}


def _target(lines):
    views, _ = run([lines])
    view = views[0]
    assert "third_party" in view.areas, view.areas
    detected = {name: slot["value"] for name, slot in view.slots.items() if slot.get("value")}
    return view, detected


@pytest.mark.parametrize("variant", sorted(VARIANTS))
def test_HTML_TP_PURPOSE_purpose_cell_fills_recipient_purpose(variant):
    view, detected = _target(VARIANTS[variant])
    purpose = detected.get("provision_purpose") or detected["purpose"]
    result = html_remediator.render(view.primary_case, {}, detected)
    assert "provision_purpose" not in result["placeholders"], result["placeholders"]
    assert purpose in result["html"]
    assert "[입력 필요: 제공받는 자의 이용 목적]" not in result["html"]
    # 보완 입력 폼의 탐지값도 같은 값
    assert html_remediator.with_aliases(view.primary_case, detected)["provision_purpose"] == purpose


def test_HTML_TP_PURPOSE_separate_provision_purpose_wins():
    detected = {"recipient": "주식회사 별빛", "purpose": "회원 관리", "provision_purpose": "배송 대행"}
    html = html_remediator.render("C-3", {}, detected)["html"]
    assert "배송 대행" in html and "회원 관리" not in html


def test_HTML_TP_PURPOSE_general_block_purpose_unchanged():
    detected = {"purpose": "회원 관리", "items": "이름"}
    assert "provision_purpose" not in html_remediator.with_aliases("C-1", detected)
    assert html_remediator.with_aliases("C-1", detected) == detected
