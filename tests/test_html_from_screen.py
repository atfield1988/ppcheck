"""양호 HTML: 화면에서 야간 수신 동의 절과 안내문 합치기(HTML-FROM-SCREEN, 2026-12-24 사용자 지시 묶음 4-5, 외부 감사 검증 IA-59). OCR 없음.

화면은 사용자가 고른 Case 만 보내고, 합칠 수 있는 안내문 블록과 야간 절이 붙는지는 입력칸 정보(html-fields)로 안다. 합친 문서도 행마다 비우거나 고칠 수 있다.
"""
from __future__ import annotations

import re

import pytest

from html_maker import consent, maker  # noqa: F401 (fixture)
from table_screens import consent_table, draw_table
from test_api_e2e import client, ocr  # noqa: F401 (fixture)


def add(s, title, *lines):
    s.separator()
    s.checkbox("unchecked", size=24)
    s.text(title, x=86, size=24)
    for value in lines:
        s.text(value, size=22)
    return s


def documents():
    """안내문으로 바꿀 동의 둘 + 동의가 필요한 설문 하나"""
    s = consent("[필수] 천문대 관람 예약 정보 수집·이용 동의", "수집 목적: 관람 예약 접수 및 확인", "수집 항목: 이름, 연락처", "보유 기간: 관람 종료일로부터 1개월")
    add(s, "[선택] 천문대 설문 정보 수집·이용 동의", "수집 목적: 고객 만족도 조사", "수집 항목: 연령대", "보유 기간: 조사 종료일로부터 1개월")
    return add(s, "[필수] 관람료 결제 정보 수집·이용 동의", "수집 목적: 관람료 결제 처리 및 영수증 발송", "수집 항목: 결제 카드 정보", "보유 기간: 환불 완료일로부터 6개월")


@pytest.mark.parametrize("first", [0, 1, 2])
def test_HTML_FROM_SCREEN_lists_the_blocks_that_can_be_combined(first, maker):  # noqa: F811
    maker.start(documents())
    blocks = maker.blocks()
    assert len(blocks) == 3
    assert maker.plan(consent_block_id=blocks[first]["id"])["combinable_block_ids"] == [blocks[0]["id"], blocks[2]["id"]]


def test_HTML_FROM_SCREEN_combined_document_is_edited_by_row(maker):  # noqa: F811
    maker.start(documents())
    ids = [maker.blocks()[index]["id"] for index in (0, 2)]
    plan = maker.plan(consent_block_ids=ids)
    keys = [field["key"] for field in plan["fields"]]
    assert plan["case_id"] == "A-1" and keys == [f"{name}#{row}" for row in (1, 2) for name in ("purpose", "items", "retention_period", "legal_basis")]
    document = maker.make_from_form({"items#1": "", "retention_period#2": "환불 완료일로부터 1년"}, consent_block_ids=ids)
    assert maker.made["template"] == "type_a_combined.html" and [row[0] for row in document.rows] == ["관람 예약 접수 및 확인", "관람료 결제 처리 및 영수증 발송"]
    assert document.rows[0][1] == "[입력 필요: 개인정보 항목]" and "이름, 연락처" not in document.body and document.rows[1][2] == "환불 완료일로부터 1년"
    assert maker.make({}, consent_block_ids=ids).html == maker.make_from_form(consent_block_ids=ids).html


def test_HTML_FROM_SCREEN_combined_document_leaves_flagged_values_open(maker):  # noqa: F811
    s = consent("[필수] 천문대 관람 예약 정보 수집·이용 동의", "수집 목적: 관람 예약 접수 및 확인", "수집 항목: 이름, 연락처 등", "보유 기간: 관람 종료일로부터 1개월")
    add(s, "[필수] 관람료 결제 정보 수집·이용 동의", "수집 목적: 관람료 결제 처리 및 영수증 발송", "수집 항목: 결제 카드 정보", "보유 기간: 2년")
    maker.start(s)
    document = maker.make({}, consent_block_ids=[block["id"] for block in maker.blocks()])
    assert document.rows[0][1].startswith("[입력 필요: ") and document.rows[1][2].startswith("2년 [입력 필요: ") and document.rows[1][1] == "결제 카드 정보"
    assert "1행 개인정보 항목" in document.box and "'이름, 연락처 등'" in document.box and "2행 보유 및 이용 기간" in document.box and "CMN-03-01" in document.box, document.box


def test_HTML_FROM_SCREEN_combined_document_splits_table_rows(maker):  # noqa: F811
    head = ["수집 목적", "수집 항목", "보유 기간"]
    rows = [["관람 예약 접수 및 확인", "이름, 연락처", "관람 종료일로부터 1개월"], ["예약 변경 문의 회신", "전자우편", "회신 완료일로부터 2개월"]]
    s = consent_table("[필수] 천문대 관람 예약 정보 수집·이용 동의", [40, 420, 740, 1140], [head, *rows])
    s.separator()
    s.checkbox("unchecked", size=24)
    s.text("[필수] 관람료 결제 정보 수집·이용 동의", x=86, size=24)
    draw_table(s, [40, 420, 740, 1140], [head, ["관람료 결제 처리 및 영수증 발송", "결제 카드 정보", "환불 완료일로부터 6개월"]])
    maker.start(s)
    document = maker.make({}, consent_block_ids=[block["id"] for block in maker.blocks()])
    assert [row[:3] for row in document.rows] == [*rows, ["관람료 결제 처리 및 영수증 발송", "결제 카드 정보", "환불 완료일로부터 6개월"]], document.rows


def night_screen():
    s = consent("[선택] 천문대 광고성 정보 수신 동의", "수집 목적: 별자리 행사 할인 광고 발송", "수집 항목: 휴대전화번호", "보유 기간: 동의 철회 시까지", "발송 방법: 문자")
    return add(s, "[선택] 야간(오후 9시~오전 8시) 광고성 정보 수신 동의", "밤 관측 행사 광고를 문자로 보내드립니다.")


@pytest.mark.parametrize("block", [0, 1])
def test_HTML_FROM_SCREEN_night_section(block, maker):  # noqa: F811
    maker.start(night_screen())
    target = {"consent_block_id": maker.blocks()[block]["id"]}
    plan = maker.plan(**target)
    assert plan["attach_night"] is True and plan["case_id"] == "C-5"
    assert "야간(오후 9시부터 다음 날 오전 8시까지) 광고성 정보 수신 동의" in maker.make_from_form(**target).body


@pytest.mark.parametrize("block", [0, 1])
def test_HTML_FROM_SCREEN_night_checkbox_comes_before_its_refusal_right(block, maker):  # noqa: F811
    """야간 동의의 거부권 문장이 체크박스 위에 있으면 화면에서는 앞 동의의 글로 읽혀, 야간 동의에 거부권이 없다는 미흡이 난다. 제목 → 체크박스 → 거부권 문장 순서이고 앞 동의와 선으로 나눈다."""
    maker.start(night_screen())
    html = maker.make_from_form(consent_block_id=maker.blocks()[block]["id"]).html
    section = html[html.index('<section class="night-consent">'):html.index("</section>")]
    assert section.index("<h2>") < section.index('type="checkbox"') < section.index("거부할 권리가 있으며"), section
    assert "checked" not in section and re.search(r"\.night-consent \{[^}]*border-top:", html)


def test_HTML_FROM_SCREEN_no_night_section_when_a_case_is_chosen(maker):  # noqa: F811
    maker.start(night_screen())
    target = {"consent_block_id": maker.blocks()[0]["id"], "target_case_id": "C-1"}
    assert maker.plan(**target)["attach_night"] is False and "야간(" not in maker.make_from_form(**target).body
