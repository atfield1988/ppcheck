"""제공받는 자 칸의 외국 법인 표지 → 국외 이전 확인 질의(실사용 점검 2차 의견 18, 2026-12-01 사용자 결정).

원리(유형 ID FOREIGN-RECIPIENT): 제공받는 자 이름에 외국 법인 표지(LIMITED·LTD·INC·CORP·CORPORATION·LLC·GMBH·PTE·PLC, 앞뒤가 영문자가 아닌 낱말)가
있으면 국외 이전(법 제28조의8)일 수 있다. B2-02·C3-02 에 "국외 이전에 해당하는지" 질의를 붙이고, 그 규칙이 적합이면 확인필요로 둔다. 미흡(포괄 표현·유형만)은
그대로다. 표지가 다른 낱말 안에 있으면('INCOME', 'CORPS') 표지가 아니다(반례).

합성 문구는 실사용 캡처(캐세이 등) 문구와 겹치지 않게 지었다(OCR 없음).
"""
from __future__ import annotations

import pytest

from test_r2b_batch4 import REFUSE, finding

QUESTION = "국외 이전"
CONTACT = "연락처: 02-1234-5678"


def block(tag, recipient, *extra):
    return [(
        [f"[{tag}] 개인정보 제3자 제공 동의", "제공 목적: 항공 마일리지 적립", f"제공받는 자: {recipient}", *extra, "제공 항목: 이름, 회원번호",
         "제공받는 자의 보유·이용 기간: 제공일로부터 1년", REFUSE], False)]


FOREIGN = ["Blue Harbor Travel Pte. Ltd.", "NORTHWIND LOYALTY INC.", "Rheinfeld Reisen GmbH"]


@pytest.mark.parametrize("recipient", FOREIGN)
def test_FOREIGN_RECIPIENT_optional_conforming_becomes_review(recipient):
    f = finding(block("선택", recipient, CONTACT), "C3-02")
    assert f["status"] == "needs_review", f
    assert any(QUESTION in q for q in f["audit_questions"])


@pytest.mark.parametrize("recipient", FOREIGN)
def test_FOREIGN_RECIPIENT_mandatory_question(recipient):
    f = finding(block("필수", recipient, CONTACT), "B2-02")
    assert f["status"] == "needs_review"
    assert any(QUESTION in q for q in f["audit_questions"])
    assert any("불가피" in q or "불가피" in f["reason"] for q in [*f["audit_questions"], ""])  # B2-02 의 제공 불가피성 확인은 남는다


@pytest.mark.parametrize("recipient", FOREIGN)
def test_FOREIGN_RECIPIENT_contact_missing_review_gets_question(recipient):
    f = finding(block("선택", recipient), "C3-02")
    assert f["status"] == "needs_review" and any(QUESTION in q for q in f["audit_questions"])


def test_FOREIGN_RECIPIENT_deficient_unchanged():
    f = finding(block("선택", "제휴사 등(Skyline Partners LLC 포함)"), "C3-02")
    assert f["status"] == "deficient"


@pytest.mark.parametrize("recipient", ["가온 INCOME 파트너스", "MARINE CORPS 기념재단", "(주)한빛여행"])
def test_FOREIGN_RECIPIENT_not_a_marker(recipient):
    f = finding(block("선택", recipient, CONTACT), "C3-02")
    assert f["status"] == "conforming", f
    assert not any(QUESTION in q for q in f["audit_questions"])
