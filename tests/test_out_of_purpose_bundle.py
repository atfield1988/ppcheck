"""수집·이용과 목적 외 이용·제공을 묶은 동의(OUT-OF-PURPOSE-BUNDLE, 2026-12-24 사용자 지시 묶음 8-3, 외부 감사 검증 IA-152). OCR 없음.

원리: 목적 외 이용·제공 동의(법 제18조제2항제1호)는 다른 동의와 구분해 받아야 하는 사항이다(제22조제1항제3호). 수집·이용 등 다른 처리와 한 동의로 받으면 CMN-05-03 미흡이다.
- 목적 외 이용·제공만 받는 동의는 묶음이 아니다. '수집·이용 목적 외 이용'의 '수집·이용'은 목적을 꾸미는 말이고, '목적 외 이용 및 제3자 제공'은 제18조제2항의 한 사항이다.
- 목적 외 이용·제공만 가리키는 동의 수단이 따로 있으면 묶음이 아니다.
- 목적 외로 이용하지 않는다거나 그때 따로 동의를 받겠다는 문장은 동의를 받는 문구가 아니다.
문구는 감사 재현 화면·회귀 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from table_screens import consent_table
from test_processing_denial import screen
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

PURPOSE = "이용 목적: 도서 대출 관리"
ITEMS = "이용 항목: 이름, 대출 이력"
KEEP = "보유 기간: 회원 탈퇴 시까지"
REFUSE = "동의를 거부하실 수 있으며, 거부 시 대출 이력 관리를 받으실 수 없습니다."
FIELDS = (PURPOSE, ITEMS, KEEP, REFUSE)
BUNDLED = ["개인정보 수집·이용 및 목적 외 제공 동의", "개인정보 처리와 목적 외 활용 동의", "목적 외 이용 및 개인정보 수집·이용 동의", "개인정보 수집·이용, 수집 목적 외 이용 동의",
           "개인정보 이용 및 당초 목적 외의 용도로의 이용 동의", "개인정보 제3자 제공, 개인정보 수집·이용 및 목적 외 이용 동의"]
SINGLE = ["개인정보 목적 외 이용 동의", "개인정보 수집·이용 목적 외 이용 동의", "개인정보 수집 목적 외 이용·제공 동의", "개인정보 목적 외 이용 및 제3자 제공 동의", "개인정보의 목적 외의 용도로의 제공 동의"]


@pytest.mark.parametrize("mark", ["[선택]", "[필수]"])
@pytest.mark.parametrize("title", BUNDLED)
def test_OUT_OF_PURPOSE_BUNDLE_is_deficient(title, mark, analyse):  # noqa: F811
    status, reason = found(analyse(screen(f"{mark} {title}", *FIELDS)), "CMN-05-03")
    assert status == "deficient" and "목적 외 이용·제공" in reason and "제22조제1항제3호" in reason, reason


@pytest.mark.parametrize("mark", ["[선택]", "[필수]"])
@pytest.mark.parametrize("title", SINGLE)
def test_OUT_OF_PURPOSE_BUNDLE_single_matter_is_not_a_bundle(title, mark, analyse):  # noqa: F811
    assert found(analyse(screen(f"{mark} {title}", *FIELDS)), "CMN-05-03")[0] == "conforming"


@pytest.mark.parametrize("sentence", ["위 개인정보의 수집 목적 외 이용에도 동의합니다.", "개인정보 수집·이용 및 목적 외 제공에 동의합니다."])
def test_OUT_OF_PURPOSE_BUNDLE_in_the_consent_sentence(sentence, analyse):  # noqa: F811
    result = analyse(screen("[선택] 개인정보 수집·이용 동의", *FIELDS, sentence))
    status, reason = found(result, "CMN-05-03")
    assert status == "deficient" and "목적 외 이용·제공" in reason, reason


@pytest.mark.parametrize("sentence", ["수집한 개인정보는 목적 외의 용도로 이용하지 않습니다.", "목적 외 이용이 필요하면 별도로 동의를 받겠습니다.", "법령에 따른 경우 목적 외 이용이 있을 수 있습니다."])
def test_OUT_OF_PURPOSE_BUNDLE_other_sentences_are_not_consents(sentence, analyse):  # noqa: F811
    assert found(analyse(screen("[선택] 개인정보 수집·이용 동의", *FIELDS, sentence)), "CMN-05-03")[0] == "conforming"


def test_OUT_OF_PURPOSE_BUNDLE_in_a_table(analyse):  # noqa: F811
    result = analyse(consent_table("[필수] 개인정보 이용 및 목적 외 제공 동의", [40, 340, 640, 960], [["이용 목적", "이용 항목", "보유 기간"], ["도서 대출 관리", "이름, 대출 이력", "회원 탈퇴 시까지"]], [REFUSE]))
    assert found(result, "CMN-05-03")[0] == "deficient"


def test_OUT_OF_PURPOSE_BUNDLE_separate_controls(analyse):  # noqa: F811
    s = screen("개인정보 수집·이용 및 목적 외 이용 동의", *FIELDS, control=False)
    for label in ("[선택] 개인정보 수집·이용에 동의합니다.", "[선택] 목적 외 이용에 동의합니다."):
        s.checkbox("unchecked", size=24)
        s.text(label, x=86, size=22)
    result = analyse(s)
    assert found(result, "CMN-05-03")[0] == "conforming", found(result, "CMN-05-03")


def test_OUT_OF_PURPOSE_BUNDLE_does_not_claim_a_single_matter(analyse):  # noqa: F811
    """목적 외 이용이 본문에서 말해지는 동의에 '동의 사항이 하나라 묶음 문제가 없습니다'라고 적지 않는다."""
    reason = found(analyse(screen("[선택] 개인정보 수집·이용 동의", *FIELDS, "법령에 따른 경우 목적 외 이용이 있을 수 있습니다.")), "CMN-05-03")[1]
    assert "하나라" not in reason, reason


@pytest.mark.parametrize("title,lines", [("개인정보 목적 외 제공 동의", ("제공받는 자: 가람시립도서관(02-000-0000)", "제공받는 자의 이용 목적: 상호 대출")), ("개인정보 목적 외 이용·제공 동의", ("제공받는 자: 주식회사 누리책방(02-000-0000)", "이용 목적: 추천 도서 선정"))])
def test_OUT_OF_PURPOSE_BUNDLE_recipient_field_belongs_to_the_out_of_purpose_provision(title, lines, analyse):  # noqa: F811
    """목적 외 제공 동의가 알려야 하는 제공받는 자(제18조제3항제1호)는 다른 동의 사항이 아니다."""
    assert found(analyse(screen(f"[선택] {title}", *lines, ITEMS, KEEP, REFUSE)), "CMN-05-03")[0] != "deficient"


def test_OUT_OF_PURPOSE_BUNDLE_the_other_purpose_itself_is_not_a_second_matter(analyse):  # noqa: F811
    assert found(analyse(screen("[선택] 홍보를 위한 개인정보 목적 외 이용 동의", "이용 목적: 신간 홍보", ITEMS, KEEP, REFUSE)), "CMN-05-03")[0] != "deficient"
