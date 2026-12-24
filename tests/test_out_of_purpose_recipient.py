"""목적 외 '이용'만 받는 동의에는 제공받는 자를 요구하지 않는다(OUT-OF-PURPOSE-USE, 2026-12-24 사용자 결정 A-2, 법 제18조제3항제1호). OCR 없음.

원리: 제18조제3항의 '개인정보를 제공받는 자'는 목적 외로 제공할 때 알리는 사항이다. 제공이 함께 있으면 요구한다.
- 제공이 아닌 것: 제공하지 않는다는 문장, 정보주체에게 보내 주는 것('회원에게 제공합니다'), 정보주체가 제공받는 서비스, 다른 동의를 가리키는 문장, 법문을 옮긴 조건('제공 시에는 …').
- 제공인 것: 제목의 '목적 외 이용·제공', 다른 곳에 보낸다는 문장('연구 기관에게 제공합니다'), 제공 목적 칸.
- 양식도 같다: 이용만 받으면 제목이 '목적 외 이용'이고, 제공이 있으면 '목적 외 이용·제공'과 제공받는 자 칸이다.
문구는 감사 재현 화면·회귀 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from html_maker import maker  # noqa: F401 (fixture)
from table_screens import consent_table
from test_api_e2e import client, ocr  # noqa: F401 (fixture)
from test_html_round_trip import redraw
from test_processing_denial import screen
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

USE = "[선택] 도서 대출 이력의 목적 외 이용 동의"
PURPOSE = "이용 목적: 독서 경향 통계 분석"
REST = ("이용 항목: 이름, 대출 이력", "보유 기간: 회원 탈퇴 시까지", "동의를 거부하실 수 있으며, 거부 시 독서 경향 분석 결과를 받으실 수 없습니다.")
NEED = "제공받는 자"
USE_ONLY = {
    "plain": (),
    "denied-third-party": ("이 정보는 제3자에게 제공하지 않습니다.",),
    "denied-provision": ("목적 외 제공은 하지 않습니다.",),
    "denied-wrapped": ("도서관은 분석에 쓰는 이름과 대출 이력을 다른 기관이나 업체 등 제3자에게", "제공하지 않습니다."),
    "service-received": ("도서관 서비스를 제공받는 동안 이용합니다.",),
    "to-the-member": ("분석 결과는 신청한 회원에게 제공합니다.",),
    "to-the-applicant": ("독서 경향 보고서를 신청자 본인에 제공하며 따로 비용은 없습니다.",),
    "other-consent": ("제3자 제공 동의는 따로 받습니다.",),
}
PROVIDED = {
    "to-an-institute": ("대출 이력을 독서 연구 기관에게 제공합니다.",),
    "to-libraries": ("대출 이력을 협력 도서관에 제공합니다.",),
    "to-a-third-party": ("분석을 위해 제3자에게 제공할 수 있습니다.",),
    "purpose-cell": ("제공 목적: 공동 독서 연구",),
    "own-separate-consent": ("위 정보의 목적 외 제공에 별도로 동의합니다.",),
    "provided-but-not-for-ads": ("협력 도서관에 제공하며, 광고 업체에는 제공하지 않습니다.",),
}


@pytest.mark.parametrize("mark", ["[선택]", "[필수]"])
@pytest.mark.parametrize("name", sorted(USE_ONLY))
def test_OUT_OF_PURPOSE_USE_needs_no_recipient(name, mark, analyse):  # noqa: F811
    status, reason = found(analyse(screen(USE.replace("[선택]", mark), PURPOSE, *USE_ONLY[name], *REST)), "C4-01")
    assert status == "conforming", reason


@pytest.mark.parametrize("label", ["이용 목적(제공 시에는 제공받는 자의 이용 목적)", "개인정보의 이용 목적(제공 시에는 제공받는 자의 이용 목적을 말한다)"])
def test_OUT_OF_PURPOSE_USE_statute_wording_is_a_condition(label, analyse):  # noqa: F811
    status, reason = found(analyse(screen(USE, f"{label}: 독서 경향 통계 분석", *REST)), "C4-01")
    assert status == "conforming", reason


def test_OUT_OF_PURPOSE_USE_in_a_table(analyse):  # noqa: F811
    rows = [["이용 목적", "이용 항목", "보유 기간"], ["독서 경향 통계 분석\n(제3자에게 제공하지 않음)", "이름, 대출 이력", "회원 탈퇴 시까지"]]
    status, reason = found(analyse(consent_table(USE, [40, 400, 680, 1000], rows, [REST[2]])), "C4-01")
    assert status == "conforming", reason


@pytest.mark.parametrize("name", sorted(PROVIDED))
def test_OUT_OF_PURPOSE_USE_with_provision_needs_a_recipient(name, analyse):  # noqa: F811
    status, reason = found(analyse(screen(USE, PURPOSE, *PROVIDED[name], *REST)), "C4-01")
    assert status == "deficient" and NEED in reason and "제18조제3항제1호" in reason, reason


@pytest.mark.parametrize("title", ["[선택] 도서 대출 이력의 목적 외 이용·제공 동의", "[선택] 대출 이력의 목적 외 제공 동의", "[필수] 대출 이력의 수집 목적 외 이용 및 제3자 제공 동의"])
def test_OUT_OF_PURPOSE_USE_provision_in_the_title(title, analyse):  # noqa: F811
    status, reason = found(analyse(screen(title, PURPOSE, *REST)), "C4-01")
    assert status == "deficient" and NEED in reason, reason
    named = found(analyse(screen(title, "제공받는 자: 나루대학교 독서연구소", PURPOSE, *REST)), "C4-01")
    assert NEED not in named[1], named


# ----- 양식 -------------------------------------------------------------------------------------
def test_OUT_OF_PURPOSE_USE_form(maker):  # noqa: F811
    maker.start(screen(USE, PURPOSE, "이 정보는 제3자에게 제공하지 않습니다.", *REST))
    document = maker.make()
    assert "목적 외 이용에 동의합니다" in document.body and "이용·제공" not in document.body and "제공받는" not in document.body
    assert "recipient" not in {field["key"] for field in maker.plan()["fields"]}
    maker.start(redraw(document.html))
    assert "deficient" not in maker.findings("C4-01")


@pytest.mark.parametrize("name", ["to-libraries", "to-an-institute"])
def test_OUT_OF_PURPOSE_USE_form_with_provision(name, maker):  # noqa: F811
    maker.start(screen(USE, PURPOSE, *PROVIDED[name], *REST))
    document = maker.make()
    assert "목적 외 이용·제공에 동의합니다" in document.body and "[입력 필요: 제공받는 자]" in document.body and "recipient" in maker.made["placeholders"]


def test_OUT_OF_PURPOSE_USE_form_with_a_recipient(maker):  # noqa: F811
    maker.start(screen("[선택] 대출 이력의 목적 외 이용·제공 동의", "제공받는 자: 나루대학교 독서연구소", PURPOSE, *REST))
    document = maker.make()
    assert document.cells["제공받는 자"].startswith("나루대학교 독서연구소")
    maker.start(redraw(document.html))
    assert "deficient" not in maker.findings("C4-01")
