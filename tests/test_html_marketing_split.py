"""C-5 양호 HTML: 개인정보 마케팅 활용 동의와 광고성 정보 수신 동의를 따로 받는다(실사용 점검 의견 11·12, 2026-11-27 사용자 승인).

원리(유형 ID):
- HTML-MKT-SPLIT: C5-01 은 마케팅 활용 동의(법 제22조제1항제7호)와 광고성 정보 수신 동의(정보통신망법 제50조제1항)를 하나의 컨트롤로
  묶으면 미흡이다. 도구가 만드는 양호 HTML 도 같은 기준을 지켜 체크박스 두 개(이름이 다르고 둘 다 미선택)로 나눈다.
  다른 Case(C-1·C-3 등)는 체크박스 하나를 유지한다(반례).

합성 블록 문구는 실사용 캡처(신세계디에프 목록 화면) 문구와 겹치지 않게 지었다(OCR 없음).
"""
from __future__ import annotations

import re

import pytest

from app.services import html_remediator
from test_structure_units import run

MARKETING_VARIANTS = {
    # 표 형태 라벨: 값
    "label_value": ["[선택] 혜택 정보 수신 및 마케팅 활용 동의", "목적: 신상품 홍보 및 이벤트 안내", "항목: 이름, 휴대전화번호, 이메일", "보유 및 이용 기간: 동의 철회 시까지", "□"],
    # 제목만 바꾼 목록형 문장
    "sentence": ["[선택] 할인 쿠폰 및 이벤트 소식 알림 동의", "고객님의 연락처를 이용하여 기획전 소식을 문자와 앱 푸시로 보내 드립니다.", "보유 기간: 회원 탈퇴 시까지", "□"],
    # 광고 문구가 들어간 제목
    "ad_title": ["[선택] 광고성 정보 수신 동의", "전송 목적: 상품·서비스 홍보", "수집 항목: 휴대전화번호", "보유기간: 수신 동의 철회 시까지", "□"],
}


def _render_block(lines):
    views, _ = run([lines])
    view = views[0]
    assert view.primary_case == "C-5", (view.primary_case, view.areas)
    detected = {name: slot["value"] for name, slot in view.slots.items() if slot.get("value")}
    return html_remediator.render(view.primary_case, {}, detected)["html"]


def _checkboxes(html: str) -> list[str]:
    return re.findall(r'<input type="checkbox"[^>]*>', html)


@pytest.mark.parametrize("variant", sorted(MARKETING_VARIANTS))
def test_HTML_MKT_SPLIT_two_separate_controls(variant):
    html = _render_block(MARKETING_VARIANTS[variant])
    boxes = _checkboxes(html)
    assert len(boxes) == 2, boxes
    names = [re.search(r'name="([^"]+)"', box).group(1) for box in boxes]
    assert len(set(names)) == 2, names
    assert not any(re.search(r"\bchecked\b", box) for box in boxes)
    # 각 컨트롤 라벨이 근거 법률을 밝힌다
    assert "제22조제1항제7호" in html and "제50조제1항" in html
    # 두 동의를 한 문장으로 묶은 라벨('…+ 광고성 정보 수신동의에 동의합니다')은 없다
    assert "+ 광고성 정보 수신동의에 동의합니다" not in html


@pytest.mark.parametrize("case_id", ["C-1", "C-3", "B-2"])
def test_HTML_MKT_SPLIT_other_cases_keep_single_control(case_id):
    html = html_remediator.render(case_id, {})["html"]
    assert len(_checkboxes(html)) == 1
