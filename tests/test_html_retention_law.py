"""양호 HTML 의 법령 보존 보유기간 행과 안내문 법적 근거(실사용 점검 의견 7·4, 2026-11-27 사용자 결정 — privacy-lawyer 조문 대조). OCR 없음.

원리(유형 ID):
- HTML-RETENTION-LAW(의견 7): 법령에 따른 보존은 수집 근거가 아니라 파기 예외(법 제21조제1항 단서, 제3항 분리 보관)다. 보유기간을 '또는'으로
  나눈 부분 중 법령을 언급하면서 보존 기간이 없는 부분('법령 언급뿐')은 모호한 문구 뒤에 [입력 필요]를 붙이지 않고 그 부분을
  "[입력 필요: …] 동안 다른 개인정보와 분리하여 보관(「개인정보 보호법」 제21조제1항 단서·제3항)"으로 바꾼다. 원문의 구체적인 부분
  (다른 '또는' 부분, 구체적 법률명)은 그대로 둔다. 반례: 기간이 있는 법령 보존('관세법에 따라 2년')은 지금처럼 빠진 요소만 뒤에 붙이고,
  단서형('…시까지(단, 관계법령에 … 따라 보관)', 2026-11-22 결정으로 양호)과 구체적 보유기간에는 제21조 안내를 붙이지 않는다.
- HTML-LEGAL-BASIS-A(의견 4, A안): 안내문 법적 근거의 제15조제1항제2호(법령상 의무)는 목적 칸에 법령상 의무가 있을 때만 쓴다.
  보유기간에만 법령 보존이 있으면 근거는 계약 이행(제4호)만이다.

합성 문구는 실사용 캡처(카카오 회원가입) 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import html_remediator

ART21 = "다른 개인정보와 분리하여 보관(「개인정보 보호법」 제21조제1항 단서·제3항)"


def _retention(value: str) -> str:
    html = html_remediator.render("A-1", {}, {"retention_period": value, "purpose": "강좌 수강 신청 접수"})["html"]
    return html.split("보유 및 이용 기간</th>", 1)[1].split("</td>", 1)[0]


LAW_ONLY = {
    "general": ("수강 종료 시(7일 이내 파기) 또는 법령에 따른 보존기간", "수강 종료 시(7일 이내 파기)", "구체적인 법률명, 보존 기간, 기산점"),
    "related": ("도서 반납 완료 시까지 또는 관계 법령에 따른 보관 기간", "도서 반납 완료 시까지", "구체적인 법률명, 보존 기간, 기산점"),
    "named_law": ("예약 취소 시까지 또는 전자상거래법에 따른 보존기간", "예약 취소 시까지", "보존 기간, 기산점"),
}


@pytest.mark.parametrize("variant", sorted(LAW_ONLY))
def test_HTML_RETENTION_LAW_law_only_part_is_replaced(variant):
    value, kept, gaps = LAW_ONLY[variant]
    cell = _retention(value)
    assert kept in cell and ART21 in cell and f"[입력 필요: {gaps}" in cell, cell
    assert "에 따른 보존기간 [입력 필요" not in cell and "에 따른 보관 기간 [입력 필요" not in cell  # 모호한 문구 뒤에 붙이지 않음
    if variant == "named_law":
        assert "전자상거래법" in cell  # 구체적 법률명은 남긴다


@pytest.mark.parametrize("value,expected_tail", [
    ("관세법에 따라 2년 보관", "[입력 필요: 기산점(언제부터인지)]"),      # 기간이 있는 법령 보존: 빠진 요소만 붙임
    ("통관 완료 후 소득세법에 따라 5년간 보관", "[입력 필요: 기산점(언제부터인지)]"),
])
def test_HTML_RETENTION_LAW_law_with_duration_keeps_append(value, expected_tail):
    cell = _retention(value)
    assert value in cell and expected_tail in cell and ART21 not in cell, cell


@pytest.mark.parametrize("value", [
    "회원 탈퇴 시까지(단, 관계법령에 특별한 규정이 있을 경우 관련 법령에 따라 보관)",   # 단서형(양호)
    "수강 신청일로부터 1년",
    "동의 철회 시까지",
])
def test_HTML_RETENTION_LAW_no_article21_for_concrete_or_proviso(value):
    cell = _retention(value)
    assert ART21 not in cell and "[입력 필요" not in cell, cell


A_PLAN = [
    {"purpose": "회원제 서비스 제공 및 회원 관리", "retention_period": "회원 탈퇴 시 또는 법령에 따른 보존기간"},
    {"purpose": "상품 주문 접수 및 배송", "retention_period": "배송 완료 후 관계 법령에 따라 보관"},
    {"purpose": "이용 계약 체결 및 요금 정산", "retention_period": "계약 종료 시까지 또는 전자상거래법에 따른 보존기간"},
]


@pytest.mark.parametrize("detected", A_PLAN)
def test_HTML_LEGAL_BASIS_A_retention_law_alone_gives_article_15_4_only(detected):
    basis = html_remediator.suggest_legal_basis("A-1", detected)
    assert "제15조제1항제4호" in basis and "제15조제1항제2호" not in basis, basis


def test_HTML_LEGAL_BASIS_A_legal_duty_in_purpose_keeps_article_15_2():
    basis = html_remediator.suggest_legal_basis("A-1", {"purpose": "물품 구매 계약 이행 및 관계 법령상 의무 준수", "retention_period": "회원 탈퇴 시까지"})
    assert "제15조제1항제4호" in basis and "제15조제1항제2호" in basis, basis


def test_HTML_RETENTION_LAW_drops_marks_on_replaced_text():
    # 바뀐 '법령 언급뿐' 부분을 가리키던 줄바꿈·띄어쓰기 표시는 남기지 않는다(남은 부분의 표시는 유지)
    value = "행사 종료 후(경품 발송 완료)지체 없이 파기 또는 관계 법령에 따른 보존기간"
    checks = {"retention_period": ["줄바꿈 이음 확인: '…관계 법령에' + '따른 보…' — 붙여 쓸지 띄어 쓸지 원문 확인"]}
    html = html_remediator.render("A-1", {}, {"retention_period": value}, checks=checks)["html"]
    assert "줄바꿈 이음 확인" not in html and ART21 in html
    assert "띄어쓰기 확인" in html and "발송 완료)지체" in html  # 남은 부분('…)지체')의 표시는 유지
