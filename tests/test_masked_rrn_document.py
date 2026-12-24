"""뒷자리를 가린 주민등록번호 증명서와 A3-02(MASKED-RRN-DOCUMENT, 2026-12-23 결정 Q1·2026-12-24 사용자 지시 묶음 8-4, 외부 감사 검증 IA-130). OCR 없음.

원리: 동의로 처리하는 주민등록번호가 뒷자리를 가린 것뿐이면 주민등록번호를 처리한다고 단정할 수 없다 — A3-02 는 위반이 아니라 확인필요이고, 실제로 가려 받는지·원본을 받거나
보관하는지·근거 법령이 있는지를 묻는다. 가리지 않은 주민등록번호가 하나라도 있으면 위반 그대로다. '가림'이 다른 정보에 관한 말이거나 가리지 않는다는 말이면 가린 것이 아니다.
문구는 감사 재현 화면·회귀 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from table_screens import consent_table
from test_ad_child_basis import questions
from test_processing_denial import screen
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

TITLE = "[필수] 기숙사 입사 서류 정보 수집·이용 동의"
KEEP = "보유 기간: 퇴사일로부터 1년"
MASKED = ["이름, 가족관계증명서(주민등록번호 뒷자리 마스킹)", "이름, 장학금 수혜 확인서(발급일, 주민번호 뒤 7자리 가림)", "이름, 주민등록등본(주민등록번호 뒷자리는 가려서 제출)", "신분증 사본(주민등록번호 뒷부분 삭제 후 제출), 연락처",
          "이름, 통장 사본(주민등록번호 뒷자리 ****** 표시)"]
UNMASKED = ["이름, 주민등록번호", "이름, 가족관계증명서(주민등록번호 포함)", "이름, 주민등록번호, 가족관계증명서(주민등록번호 뒷자리 마스킹)", "주민등록등본(주민등록번호 뒷자리 마스킹), 통장 사본(주민등록번호 기재)"]
OTHER = ["이름, 가족관계증명서(주민등록번호, 사진은 가림)", "이름, 신분증 사본(주민등록번호 뒷자리 포함, 사진 가림)", "이름, 신분증 사본(주민등록번호 뒷자리·주소, 얼굴 사진 비공개)", "이름, 신분증 사본(면허번호 마스킹), 주민등록번호",
         "이름, 신분증 사본(주민등록번호 뒷자리는 가리지 않고 제출)", "이름, 신분증 사본(주민등록번호 뒷자리 마스킹 불가)"]


@pytest.mark.parametrize("items", MASKED)
def test_MASKED_RRN_DOCUMENT_is_needs_review(items, analyse):  # noqa: F811
    result = analyse(screen(TITLE, "수집 목적: 입사 자격 확인", f"수집 항목: {items}", KEEP))
    status, reason = found(result, "A3-02")
    asked = questions(result, "A3-02")
    assert status == "needs_review" and "가린" in reason, reason
    assert all(text in asked for text in ("실제로 가려", "원본", "근거 법령")), asked


@pytest.mark.parametrize("items", UNMASKED + OTHER)
def test_MASKED_RRN_DOCUMENT_unmasked_numbers_stay_violations(items, analyse):  # noqa: F811
    assert found(analyse(screen(TITLE, "수집 목적: 입사 자격 확인", f"수집 항목: {items}", KEEP)), "A3-02")[0] == "violation"


def test_MASKED_RRN_DOCUMENT_title_naming_the_number_stays_a_violation(analyse):  # noqa: F811
    result = analyse(screen("[필수] 주민등록번호 수집·이용 동의", f"수집 항목: {MASKED[0]}", KEEP))
    assert found(result, "A3-02")[0] == "violation"


@pytest.mark.parametrize("items,expected", [("주민등록등본(주민등록번호 뒷자리 비공개)", "needs_review"), ("주민등록등본, 주민등록번호", "violation")])
def test_MASKED_RRN_DOCUMENT_in_a_table(items, expected, analyse):  # noqa: F811
    result = analyse(consent_table(TITLE, [40, 300, 760, 960], [["수집 목적", "수집 항목", "보유 기간"], ["입사 자격 확인", items, "퇴사일로부터 1년"]]))
    assert found(result, "A3-02")[0] == expected


def test_MASKED_RRN_DOCUMENT_item_broken_over_two_lines(analyse):  # noqa: F811
    result = analyse(screen(TITLE, "수집 목적: 입사 자격 확인", "수집 항목: 이름, 가족관계증명서(발급일, 주민등록번호", "뒷자리 마스킹)", KEEP))
    assert found(result, "A3-02")[0] == "needs_review"


def test_MASKED_RRN_DOCUMENT_named_law_is_asked_as_before(analyse):  # noqa: F811
    result = analyse(screen(TITLE, "수집 목적: 입사 자격 확인", f"수집 항목: {MASKED[0]}", KEEP, "법적 근거: 가온장학재단법 제12조"))
    status, reason = found(result, "A3-02")
    assert status == "needs_review" and "가온장학재단법제12조" in reason
