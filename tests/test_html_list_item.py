"""목록 항목 블록의 양호 HTML: "상세 화면 캡처 필요" 안내 + 빈 양식(실사용 점검 의견 17, 2026-11-27 사용자 결정). OCR 없음.

원리(유형 ID):
- HTML-LIST-ITEM: 목록 화면의 항목('>'·'보기'로 상세가 다른 화면에 있고 고지 슬롯이 없음, 규칙 맥락 list_item)은 이 캡처로 고지 내용을
  볼 수 없다. 양호 HTML 은 빈 양식만 내지 않고 맨 위에 상세 화면 캡처가 필요하다는 안내를 함께 낸다(양식은 그대로 — C-5 분리·야간 양식 유지).
  블록 데이터(ConsentBlock.data)에 list_item 을 남겨 양호 HTML 이 같은 판단을 쓴다.
  상세가 같은 화면에 있거나(고지 슬롯이 있음) 상세 표시가 없는 블록에는 안내를 넣지 않는다(반례).

합성 블록 문구는 실사용 캡처(신세계디에프 목록 화면) 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import html_remediator, pipeline
from test_structure_units import run

NOTICE = "상세 화면 캡처 필요"

LIST_ITEMS = [
    [[("○", 40.0), ("[필수] 도서관 회원 정보 수집·이용 동의 >", 80.0)]],
    [[("○", 40.0), ("[선택] 강좌 소식 알림 수신 동의", 80.0), ("보기", 700.0)]],
    [[("○", 40.0), ("[선택] 제휴 체육관 정보 제공 동의 >", 80.0)]],
]


@pytest.mark.parametrize("lines", LIST_ITEMS)
def test_HTML_LIST_ITEM_notice_with_blank_form(lines):
    views, _ = run([lines])
    view = views[0]
    payload = pipeline.block_payload(view)
    assert payload["list_item"] is True
    result = html_remediator.render(view.primary_case, {}, {}, list_item=payload["list_item"])
    html = result["html"]
    assert NOTICE in html and html.index(NOTICE) < html.index("<table>")
    assert "[입력 필요:" in html and result["placeholders"]  # 빈 양식도 함께


NOT_LIST = [
    # 상세 표시가 있지만 같은 화면에 고지 내용이 있다
    [[("○", 40.0), ("[필수] 도서관 회원 정보 수집·이용 동의 >", 80.0)], "수집 목적: 도서 대출 관리", "수집 항목: 이름, 연락처", "보유 기간: 회원 탈퇴 시까지"],
    # 상세 표시가 없는 일반 동의
    ["[선택] 강좌 소식 알림 수신 동의", "목적: 신규 강좌 안내", "항목: 휴대전화번호", "보유 기간: 동의 철회 시까지", "□"],
]


@pytest.mark.parametrize("lines", NOT_LIST)
def test_HTML_LIST_ITEM_not_for_blocks_with_detail(lines):
    views, _ = run([lines])
    payload = pipeline.block_payload(views[0])
    assert payload["list_item"] is False
    assert NOTICE not in html_remediator.render(views[0].primary_case, {}, {}, list_item=payload["list_item"])["html"]
