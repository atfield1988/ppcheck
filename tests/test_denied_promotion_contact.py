"""광고를 보내지 않는다는 문장은 홍보 연락이 아니다(DENIED-CONTACT, 2026-12-24 사용자 결정, 외부 감사 검증 IA-131의 남은 부분). OCR 없음.

원리: CMN-04-01의 강조 대상 '홍보·판매 권유 목적의 연락'은 그 연락을 한다고 적은 문장이다. 하지 않는다는 절은 처리 영역 판정과 같은 부정 처리(services/denial.py)로 뺀다.
'마케팅 목적 외로는 보내지 않습니다'는 마케팅 목적으로는 보낸다는 말이므로 홍보 연락이 있는 것으로 본다.
"""
from __future__ import annotations

import pytest

from table_screens import consent_table
from test_processing_denial import screen
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

CONTACT = "홍보·판매 권유 목적의 연락"
FIELDS = ("이용 목적: 도서 대출 이력 관리", "이용 항목: 이름, 회원증 번호", "보유 기간: 회원 탈퇴 시까지")
DENIED = ["광고 문자를 보내지 않습니다.", "수집한 연락처로 광고 전화를 하지 않습니다.", "홍보 목적의 이메일은 발송되지 않습니다.", "마케팅 활용은 하지 않습니다.", "이 정보는 판매 권유 안내에 이용하지 않음",
          "다른 목적으로 광고 문자를 보내지 않습니다."]
KEPT = ["마케팅 목적 외로는 보내지 않습니다.", "홍보 목적 이외에는 이용하지 않습니다.", "광고 문자를 보내지 않습니다. 다만 이벤트 기간에는 광고 문자를 발송합니다.", "동의하지 않으시면 광고 문자가 발송되지 않습니다.",
        "광고 문자를 보내드립니다.", "야간에는 광고 문자를 발송하지 않습니다."]


def reason_of(result):
    return found(result, "CMN-04-01")[1]


@pytest.mark.parametrize("mark", ["[선택]", "[필수]"])
@pytest.mark.parametrize("sentence", DENIED)
def test_DENIED_CONTACT_is_not_a_promotion_contact(sentence, mark, analyse):  # noqa: F811
    assert CONTACT not in reason_of(analyse(screen(f"{mark} 고유식별정보 이용 동의", sentence, *FIELDS)))


def test_DENIED_CONTACT_wrapped_sentence(analyse):  # noqa: F811
    lines = ("회원증 번호와 이름은 대출 이력을 관리하는 데에만 쓰며 광고 문자를", "보내지 않습니다.")
    assert CONTACT not in reason_of(analyse(screen("[선택] 고유식별정보 이용 동의", *lines, *FIELDS)))


def test_DENIED_CONTACT_in_a_table_cell(analyse):  # noqa: F811
    rows = [["이용 목적", "이용 항목", "비고"], ["도서 대출 이력 관리", "이름, 여권번호", "광고 문자를\n보내지 않음"]]
    assert CONTACT not in reason_of(analyse(consent_table("[선택] 고유식별정보 이용 동의", [40, 340, 640, 960], rows)))


@pytest.mark.parametrize("sentence", KEPT)
def test_DENIED_CONTACT_counterexamples_are_contacts(sentence, analyse):  # noqa: F811
    status, reason = found(analyse(screen("[선택] 고유식별정보 이용 동의", sentence, *FIELDS)), "CMN-04-01")
    assert status == "deficient" and CONTACT in reason, reason


def test_DENIED_CONTACT_another_sentence_still_counts(analyse):  # noqa: F811
    lines = ("제휴사 광고 문자는 보내지 않습니다.", "도서관 행사 홍보 문자를 발송합니다.")
    assert CONTACT in reason_of(analyse(screen("[선택] 고유식별정보 이용 동의", *lines, *FIELDS)))
