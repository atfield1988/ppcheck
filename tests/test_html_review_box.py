"""양호 HTML 의 확인 표시를 표 밖 '검토 사항' 상자로 모은다(실사용 점검 2차 의견 14, 2026-12-01 사용자 승인). OCR 없음.

원리(유형 ID HTML-REVIEW-BOX): 표 칸 안에 '[줄바꿈 이음 확인: …]'·'[띄어쓰기 확인: …]' 긴 문구가 있으면 운영 화면에 그대로 복사될 위험이 있다.
칸에는 짧은 번호 표시('[확인 N]')만 남기고, 확인할 내용은 문서 맨 위 '검토 사항' 상자에 번호·항목명과 함께 모은다. 'review-check'·'review-box'
요소는 운영 전에 지울 대상이다. 확인 표시가 없으면 상자를 넣지 않는다(반례). '검토 후 사용' footer 는 그대로다.
"""
from __future__ import annotations

import html as html_lib
import re

import pytest

from app.services import html_remediator

JOIN = "줄바꿈 이음 확인: '…반품 회수를 위한 연' + '락…' — 붙여 쓸지 띄어 쓸지 원문 확인"
SPACING = "띄어쓰기 확인: '강좌수강신청접수및출결관리' — OCR 이 띄어쓰기를 빠뜨렸을 수 있어 원문과 대조"


def _single(case_id, key, value, mark):
    return html_remediator.render(case_id, {}, {key: value}, checks={key: [mark]})["html"]


def _combined():
    # 확인 표시는 그 칸 값에 있는 글자를 가리켜야 붙는다(_mark_applies) — 둘째 행 목적 칸의 이음
    groups = [{"purpose": "수강 계약 이행 및 강의 일정 안내", "items": "이름, 휴대전화번호", "retention_period": "수강 종료일로부터 1년"},
              {"purpose": "교재 발송과 반품 회수를 위한 연 락", "items": "주소", "retention_period": "배송 완료 후 3개월"}]
    return html_remediator.render_combined("A-1", groups, [{}, {"purpose": [JOIN]}])["html"]


VARIANTS = {
    "line_join_optional": (lambda: _single("C-1", "purpose", "사은품 발송과 반품 회수를 위한 연 락", JOIN), JOIN),
    "spacing_mandatory": (lambda: _single("B-1", "purpose", "강좌수강신청접수및출결관리", SPACING), SPACING),
    "combined_notice": (_combined, JOIN),
}


@pytest.mark.parametrize("variant", sorted(VARIANTS))
def test_HTML_REVIEW_BOX_marks_moved_out_of_table(variant):
    build, mark = VARIANTS[variant]
    html = build()
    box = re.search(r'<div class="review-box">.*?</div>', html, re.S)
    # 확인 문구의 따옴표는 autoescape(CLAUDE.md 필수)로 &#39; 가 되므로 풀어서 비교한다
    assert box and mark in html_lib.unescape(box.group(0)) and "[확인 1]" in box.group(0), html
    table = re.search(r"<table[^>]*>.*?</table>", html, re.S).group(0)
    assert "[확인 1]" in table and mark not in html_lib.unescape(table), table
    assert html.index('class="review-box"') < html.index("<table")
    assert "검토 후 사용" in html


def test_HTML_REVIEW_BOX_absent_without_marks():
    html = html_remediator.render("C-1", {}, {"purpose": "수강 후기 게시"})["html"]
    assert "review-box" not in html and "[확인" not in html
