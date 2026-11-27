"""제3자 제공 양호 HTML 의 '제공받는 자의 연락처' 행(실사용 점검 의견 14, 2026-11-27 사용자 결정). OCR 없음.

원리(유형 ID):
- HTML-TP-CONTACT: B-2·C-3 양식에 제공받는 자의 연락처 행([입력 필요])을 둔다(결정 6 — 표준 개인정보 보호지침 제7조제3항 "명칭과 연락처를 함께").
  예외(반례): ① 정보주체가 수령자를 고르는 경우(문의한 브랜드·신청한 제휴사 등 — 2026-11-25 결정, 연락처 요건 적용 안 함, 규칙 C3-02 와 같은
  판단 rule_engine.subject_selected_recipient) ② 화면의 제공받는 자 값에 이미 연락처(전화·메일·주소)가 있음. 다른 Case 에는 넣지 않는다.
  요청으로 연락처를 받으면 예외여도 행을 낸다.

합성 문구는 실사용 캡처(캐세이) 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import html_remediator

LABEL = "제공받는 자의 연락처"

NAMED = [("B-2", "주식회사 푸른숲캠핑"), ("C-3", "(주)한빛여행, 바른숙박(주)"), ("B-2", "GREEN LEAF TRAVEL PTE. LTD.")]


@pytest.mark.parametrize("case_id,recipient", NAMED)
def test_HTML_TP_CONTACT_row_for_named_recipient(case_id, recipient):
    result = html_remediator.render(case_id, {}, {"recipient": recipient})
    assert LABEL in result["html"] and "recipient_contact" in result["placeholders"]
    assert "recipient_contact" in {field["key"] for field in result["fields"]}


SELECTED = ["문의하신 브랜드사", "고객님이 신청한 제휴 업체", "주문하신 상품의 판매자"]


@pytest.mark.parametrize("recipient", SELECTED)
def test_HTML_TP_CONTACT_no_row_when_subject_selects_recipient(recipient):
    result = html_remediator.render("C-3", {}, {"recipient": recipient})
    assert LABEL not in result["html"] and "recipient_contact" not in result["placeholders"]
    # 요청으로 받으면 행을 낸다
    assert "02-555-0101" in html_remediator.render("C-3", {"recipient_contact": "02-555-0101"}, {"recipient": recipient})["html"]


@pytest.mark.parametrize("recipient", ["주식회사 푸른숲캠핑(031-222-3333)", "바른숙박(주) 연락처: help@barun.example", "한빛여행(소재지: 서울시 중구)"])
def test_HTML_TP_CONTACT_no_empty_row_when_contact_already_given(recipient):
    result = html_remediator.render("B-2", {}, {"recipient": recipient})
    assert "recipient_contact" not in result["placeholders"]


@pytest.mark.parametrize("case_id", ["C-1", "C-5", "A-1"])
def test_HTML_TP_CONTACT_not_in_other_cases(case_id):
    assert LABEL not in html_remediator.render(case_id, {})["html"]
