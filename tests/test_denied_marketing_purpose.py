"""광고에 쓰지 않는다는 목적은 마케팅이 섞인 목적이 아니다(DENIED-PURPOSE, 2026-12-24 사용자 지시 A-3). OCR 없음.

원리: CMN-05-03의 마케팅 판단(필수 동의 속 마케팅, 선택 동의의 묶음, 이용약관 묶음의 광고)은 목적 칸의 글에서 하지 않는다고 적은 처리를 뺀 뒤 본다(services/denial.py —
처리 영역 판정·CMN-04-01과 같은 부정 처리). '마케팅 목적 외로는 이용하지 않습니다'는 마케팅 목적으로는 이용한다는 말이다.
문구는 감사 재현 화면·회귀 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from html_maker import maker  # noqa: F401 (fixture)
from table_screens import consent_table
from test_api_e2e import client, ocr  # noqa: F401 (fixture)
from test_processing_denial import screen
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

REST = ("수집 항목: 이름, 이메일", "보유 기간: 회원 탈퇴 시까지", "동의를 거부하실 수 있으며, 거부 시 대출 이력 관리를 받으실 수 없습니다.")
MIXED = "섞여"
DENIED = ["도서 대출 이력 관리(마케팅 목적으로는 이용하지 않습니다)", "도서 대출 이력 관리(광고 발송에는 활용하지 않음)", "도서 대출 이력 관리. 홍보 문자를 보내지 않습니다", "도서 대출 이력 관리. 광고 전화는 하지 않습니다",
          "도서 대출 이력 관리이며 판매 권유에 이용되지 않습니다", "독서 프로모션 참여 접수 및 추첨(광고 발송에는 활용하지 않음)"]
OPTIONAL_DENIED = ["대출 이력 관리 및 고객 문의 답변(광고 목적으로는 이용하지 않습니다)", "고객 문의 답변. 마케팅에 활용하지 않습니다", "만족도 조사(할인 광고 발송에는 이용하지 않음)"]
KEPT = ["마케팅 목적 외로는 이용하지 않습니다", "도서 대출 이력 관리 및 마케팅 활용", "도서 대출 이력 관리(동의하지 않으시면 광고 문자가 발송되지 않습니다)", "도서 대출 이력 관리, 광고 문자 발송. 제3자에게 제공하지 않습니다",
        "도서 대출 이력 관리 및 할인 광고 발송, 제3자에게 제공하지 않습니다"]


@pytest.mark.parametrize("purpose", DENIED)
def test_DENIED_PURPOSE_mandatory(purpose, analyse):  # noqa: F811
    status, reason = found(analyse(screen("[필수] 도서관 회원 정보 수집·이용 동의", f"수집 목적: {purpose}", *REST)), "CMN-05-03")
    assert status == "conforming", reason


@pytest.mark.parametrize("purpose", OPTIONAL_DENIED)
def test_DENIED_PURPOSE_optional(purpose, analyse):  # noqa: F811
    status, reason = found(analyse(screen("[선택] 도서관 회원 정보 수집·이용 동의", f"수집 목적: {purpose}", *REST)), "CMN-05-03")
    assert status == "conforming", reason


@pytest.mark.parametrize("mark", ["[필수]", "[선택]"])
def test_DENIED_PURPOSE_in_a_table_cell(mark, analyse):  # noqa: F811
    rows = [["수집 목적", "수집 항목", "보유 기간"], ["고객 문의 답변\n(마케팅 목적으로\n이용하지 않음)", "이름, 이메일", "회원 탈퇴 시까지"]]
    status, reason = found(analyse(consent_table(f"{mark} 도서관 회원 정보 수집·이용 동의", [40, 340, 640, 960], rows, [REST[2]])), "CMN-05-03")
    assert status == "conforming", reason


@pytest.mark.parametrize("title", ["[선택] 이용약관 및 개인정보 처리방침 동의", "[필수] 이용약관 및 개인정보 수집·이용 동의"])
def test_DENIED_PURPOSE_terms_bundle(title, analyse):  # noqa: F811
    """이용약관과 묶은 것은 확인필요 그대로이고, 하지 않는다는 광고는 묶음에 섞인 것으로 세지 않는다."""
    status, reason = found(analyse(screen(title, "수집 목적: 대출 이력 관리(광고 목적으로는 이용하지 않습니다)", *REST)), "CMN-05-03")
    assert status == "needs_review" and "광고" not in reason, reason


@pytest.mark.parametrize("purpose", KEPT)
def test_DENIED_PURPOSE_counterexamples_mandatory(purpose, analyse):  # noqa: F811
    result = analyse(screen("[필수] 도서관 회원 정보 수집·이용 동의", f"수집 목적: {purpose}", *REST))
    reason = found(result, "CMN-05-03")[1]
    assert MIXED in reason or "마케팅 섞임" in reason, reason   # C-5 Case 가 걸리면 C5-08 이 판정한다는 메모


@pytest.mark.parametrize("purpose", ["고객 문의 답변. 마케팅 목적 외로는 이용하지 않습니다", "고객 문의 답변 및 할인 광고 발송(제3자에게 제공하지 않음)", "고객 문의 답변, 할인 광고 발송, 국외로 이전하지 않습니다"])
def test_DENIED_PURPOSE_counterexamples_optional(purpose, analyse):  # noqa: F811
    status, reason = found(analyse(screen("[선택] 도서관 회원 정보 수집·이용 동의", f"수집 목적: {purpose}", *REST)), "CMN-05-03")
    assert status == "deficient" and "함께 묶여" in reason, reason


def test_DENIED_PURPOSE_refusal_notice_uses_the_same_judgement(analyse):  # noqa: F811
    """CMN-02-02도 같은 판단을 쓴다: 광고에 쓰지 않는다고 적은 필수 동의는 마케팅이 섞인 필수 동의가 아니므로 거부 시 불이익 고지가 정당하다."""
    plain = found(analyse(screen("[필수] 도서관 회원 정보 수집·이용 동의", "수집 목적: 도서 대출 이력 관리", *REST)), "CMN-02-02")
    denied = found(analyse(screen("[필수] 도서관 회원 정보 수집·이용 동의", f"수집 목적: {DENIED[0]}", *REST)), "CMN-02-02")
    assert plain == denied


def test_DENIED_PURPOSE_form_keeps_the_purpose(maker):  # noqa: F811
    """양호 HTML: 지적되지 않은 목적은 비우지 않는다."""
    maker.start(screen("[선택] 도서관 회원 정보 수집·이용 동의", f"수집 목적: {OPTIONAL_DENIED[0]}", *REST))
    assert "고객 문의 답변" in maker.make().cells["수집·이용 목적"]
