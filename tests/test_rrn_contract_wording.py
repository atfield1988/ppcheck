"""주민등록번호 동의에 '동의 형식은 맞습니다'라고 쓰지 않는다(RRN-CONSENT-WORDING, 2026-12-24 사용자 지시 묶음 8-5, 외부 감사 검증 IA-154). OCR 없음.

원리: 주민등록번호는 동의로 처리할 수 없으므로(법 제24조의2제1항) 같은 보고서에서 A3-02 는 위반이라 하고 CMN-01-01 은 동의 형식이 맞다고 하면 모순이다. 계약 이행 목적의
주민등록번호 동의에는 계약 이행도 동의도 근거가 되지 않는다고 적는다. 등급(확인필요)은 그대로다. 민감정보·고유식별정보만 있는 동의의 문장은 바꾸지 않는다.
"""
from __future__ import annotations

import pytest

from table_screens import consent_table
from test_processing_denial import screen
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

KEEP = "보유 기간: 계약 종료일로부터 3년"
RIGHT = "동의 형식은 맞습니다"
PURPOSES = ["수집 목적: 차량 대여 계약 체결 및 이행", "수집 목적: 보관함 이용 계약의 이행", "수집 목적: 측정 기기 임차 계약의 체결"]


@pytest.mark.parametrize("title,items", [("[필수] 주민등록번호 수집·이용 동의", "주민등록번호"), ("[필수] 고객 확인 정보 수집·이용 동의", "이름, 주민등록번호"), ("[선택] 주민번호 처리 동의", "주민번호"),
                                         ("[필수] 고유식별정보 수집·이용 동의", "주민등록번호, 여권번호")])
@pytest.mark.parametrize("purpose", PURPOSES)
def test_RRN_CONSENT_WORDING_never_says_the_consent_form_is_right(title, items, purpose, analyse):  # noqa: F811
    result = analyse(screen(title, purpose, f"수집 항목: {items}", KEEP))
    status, reason = found(result, "CMN-01-01")
    assert status == "needs_review" and RIGHT not in reason and "제24조의2제1항" in reason, reason
    assert found(result, "A3-02")[0] == "violation"


@pytest.mark.parametrize("title,items", [("[필수] 고유식별정보 수집·이용 동의", "여권번호"), ("[필수] 민감정보 수집·이용 동의", "건강검진 결과")])
def test_RRN_CONSENT_WORDING_other_special_information_is_unchanged(title, items, analyse):  # noqa: F811
    status, reason = found(analyse(screen(title, PURPOSES[0], f"수집 항목: {items}", KEEP)), "CMN-01-01")
    assert status == "needs_review" and RIGHT in reason and "제24조의2" not in reason


def test_RRN_CONSENT_WORDING_both_kinds_say_what_applies_to_each(analyse):  # noqa: F811
    reason = found(analyse(screen("[필수] 고유식별정보 수집·이용 동의", PURPOSES[0], "수집 항목: 주민등록번호, 여권번호", KEEP)), "CMN-01-01")[1]
    assert "별도 동의" in reason and "제24조제1항" in reason and "제24조의2제1항" in reason, reason


def test_RRN_CONSENT_WORDING_in_a_table(analyse):  # noqa: F811
    result = analyse(consent_table("[필수] 고객 확인 정보 수집·이용 동의", [40, 300, 760, 960], [["수집 목적", "수집 항목", "보유 기간"], ["차량 대여 계약 이행", "주민등록번호", "계약 종료일로부터 3년"]]))
    status, reason = found(result, "CMN-01-01")
    assert status == "needs_review" and RIGHT not in reason and "제24조의2제1항" in reason, reason
