"""양호 HTML 의 '띄어쓰기 확인' 표시(실사용 점검 의견 16, 2026-11-27 사용자 결정 — 원문은 고치지 않고 표시를 먼저 붙인다). OCR 없음.

원리(유형 ID):
- HTML-SPACING-CHECK: 작은 글씨에서 OCR 이 띄어쓰기를 빠뜨리면 슬롯 값이 붙은 글자로 옮겨진다. 원문(슬롯 값)은 그대로 두고,
  띄어쓰기가 빠졌을 가능성이 큰 곳에만 표시를 단다 — ① 공백·문장부호 없이 이어진 한글이 html_hints.spacing.run_min 자 이상
  ② 둥근 괄호(안 글자 2자 이상)를 닫은 바로 뒤에 조사가 아닌 한글이 붙음. '(주)회사명'·'[필수]개인정보'·'…(이름)을' 같은 관행·조사는 표시하지 않는다(반례).
  화면에서 탐지한 값에만 달고 요청으로 받은 값에는 달지 않는다.

합성 문구는 실사용 캡처(캐세이·카카오) 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import html_remediator

MARK = "띄어쓰기 확인"

LONG_RUN = [
    "숙박예약확인및체크인안내문자발송",          # 목적
    "공연티켓현장수령본인확인용으로만이용",
    "강좌수강료환불계좌확인후즉시파기",
]


@pytest.mark.parametrize("value", LONG_RUN)
def test_HTML_SPACING_CHECK_long_hangul_run_is_marked(value):
    checks = html_remediator.spacing_checks({"purpose": f"목적: {value}"})
    assert MARK in checks["purpose"][0] and value[:6] in checks["purpose"][0], checks


BRACKET = [
    "예약 취소 시(7일 이내 환불)또는 이용 종료 시까지",
    "행사 종료 후(경품 발송 완료)지체 없이 파기",
    "이용 종료일(서비스 해지일)다음 날 파기",
]


@pytest.mark.parametrize("value", BRACKET)
def test_HTML_SPACING_CHECK_word_glued_after_parenthesis_is_marked(value):
    checks = html_remediator.spacing_checks({"retention_period": value})
    assert len(checks["retention_period"]) == 1 and MARK in checks["retention_period"][0], checks
    assert ")" in checks["retention_period"][0]


NOT_MARKED = [
    "회원 탈퇴 시까지",                                  # 띄어 쓴 문장
    "개인정보처리방침에 따른 보관",                         # 9자 이하 복합어
    "(주)한빛여행, (유)바른숙박",                         # 법인 표기 관행
    "[필수]개인정보 수집 및 이용",                         # 대괄호 표시
    "휴대전화번호(선택)를 입력한 경우",                     # 괄호 뒤 조사
    "이름(국문)과 생년월일(8자리)은 본인 확인에만 사용",     # 괄호 뒤 조사
]


@pytest.mark.parametrize("value", NOT_MARKED)
def test_HTML_SPACING_CHECK_counterexamples_not_marked(value):
    assert html_remediator.spacing_checks({"items": value}) == {}


def test_HTML_SPACING_CHECK_render_marks_detected_value_only():
    detected = {"purpose": "목적: 숙박예약확인및체크인안내문자발송", "items": "이름, 연락처"}
    checks = html_remediator.spacing_checks(detected)
    html = html_remediator.render("C-1", {}, detected, checks=checks)["html"]
    assert html.count(MARK) == 1 and "숙박예약확인및체크인안내문자발송" in html  # 원문 그대로 + 표시
    assert MARK not in html_remediator.render("C-1", {"purpose": "숙박 예약 확인"}, detected, checks=checks)["html"]


def test_HTML_SPACING_CHECK_follows_purpose_alias_in_third_party_form():
    # 제3자 제공 양식에서 '목적' 값을 제공받는 자의 이용 목적으로 옮기면(의견 15) 확인 표시도 함께 옮긴다 — 이미 옮긴 값을 받아도 같다
    detected = {"recipient": "주식회사 푸른숲캠핑", "purpose": "캠핑장예약확인및입실안내문자발송"}
    checks = html_remediator.spacing_checks(detected)
    for given in (detected, html_remediator.with_aliases("B-2", detected)):
        assert html_remediator.render("B-2", {}, given, checks=html_remediator.alias_checks(detected, given, checks))["html"].count(MARK) == 1
