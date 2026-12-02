"""야간 수신 동의 양식 단순화와 자동 선택(실사용 점검 2차 의견 15, 2026-12-01 사용자 승인). OCR 없음.

원리:
- HTML-NIGHT-ATTACH((나)): 같은 화면(분석)에 일반 광고성 정보 수신 동의 블록(마케팅 영역 C형, 제목이 야간 전용이 아님)이 있으면, 야간 수신 동의는
  따로 양식을 만들지 않고 그 일반 광고 수신 양식 아래에 '야간 수신 동의' 절(제목 + 별도 동의 컨트롤 1개)로 이어 붙인다. 야간 블록·일반 블록 어느 쪽에서
  만들어도 같은 문서다. 야간 절에는 목적·항목·보유기간 표를 다시 두지 않는다(위 광고 수신 동의를 전제로 한 전송 시간대 추가 동의 — 정보통신망법 제50조제3항).
- HTML-NIGHT-SINGLE((가)): 같은 화면에 일반 광고 수신 블록이 없으면 야간 단독 양식 — 목적·항목·보유기간 행 없이 전송 매체·수신거부 방법 행과 별도 동의
  컨트롤 1개만 둔다.
- 반례: 야간 블록이 없으면 일반 광고 수신 양식에 야간 절을 붙이지 않는다. 다른 영역(C-1 등) 블록은 이어 붙일 대상이 아니다.

합성 블록 문구는 실사용 캡처(신세계디에프 목록 화면) 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import re

import pytest

from app.services import html_remediator

NIGHT = "오후 9시부터 다음 날 오전 8시까지"

# (블록 제목, primary_case) — 화면의 블록 순서
SCREENS = {
    "label_rows": [("[필수] 회원 정보 수집·이용 동의", "B-1"), ("[선택] 혜택 소식 받기 동의", "C-5"), ("[선택] 야간 혜택 소식 받기", "C-5")],
    "night_first": [("[선택] 21시 이후 광고성 정보 수신 동의", "C-5"), ("[선택] 광고성 정보 수신 동의", "C-5")],
    "with_third_party": [("[선택] 제휴사 정보 제공 동의", "C-3"), ("[선택] 이벤트 알림 수신 동의", "C-5"), ("[선택] 밤 9시~오전 8시 이벤트 알림 수신", "C-5")],
}


def _blocks(screen):
    return [{"header_text": title, "primary_case": case} for title, case in SCREENS[screen]]


def _night_index(blocks):
    return next(i for i, block in enumerate(blocks) if html_remediator.is_night_consent(block["primary_case"], block["header_text"]))


@pytest.mark.parametrize("screen", sorted(SCREENS))
def test_HTML_NIGHT_ATTACH_host_is_general_ad_block(screen):
    blocks = _blocks(screen)
    night = _night_index(blocks)
    host = html_remediator.night_host(blocks, night)
    assert host is not None and host != night
    assert blocks[host]["primary_case"] == "C-5" and not html_remediator.is_night_consent("C-5", blocks[host]["header_text"])
    # 일반 블록에서 만들어도 야간 블록을 찾는다
    assert html_remediator.night_partner(blocks, host) == night


@pytest.mark.parametrize("screen", sorted(SCREENS))
def test_HTML_NIGHT_ATTACH_rendered_under_general_form(screen):
    blocks = _blocks(screen)
    host = html_remediator.night_host(blocks, _night_index(blocks))
    detected = {"purpose": "신규 기획전 홍보", "items": "휴대전화번호"}
    html = html_remediator.render("C-5", {}, detected, header_text=blocks[host]["header_text"], attach_night=True)["html"]
    title = re.search(r"<h1>(.*?)</h1>", html, re.S).group(1)
    assert NIGHT not in title  # 문서 제목은 일반 광고 수신 동의
    section = re.search(r'<section class="night-consent">(.*?)</section>', html, re.S)
    assert section and NIGHT in section.group(1) and "제50조제3항" in section.group(1)
    assert "<table" not in section.group(1)  # 목적·항목·보유기간을 다시 두지 않는다
    boxes = re.findall(r'<input type="checkbox"[^>]*>', html)
    assert len(re.findall(r'<input type="checkbox"[^>]*>', section.group(1))) == 1 and len(boxes) >= 2
    assert not any(re.search(r"\bchecked\b", box) for box in boxes)
    assert html.index("consent_c_5_ad_night") > html.rindex("</table>")  # 일반 양식 아래
    assert "검토 후 사용" in html


SINGLE_TITLES = ["[선택] 야간 쇼핑 소식 수신 동의", "[선택] 21시 이후 할인 알림 수신", "[선택] 밤 9시~오전 8시 광고 알림 수신"]


@pytest.mark.parametrize("title", SINGLE_TITLES)
def test_HTML_NIGHT_SINGLE_without_general_block(title):
    blocks = [{"header_text": "[필수] 회원 정보 수집·이용 동의", "primary_case": "B-1"}, {"header_text": title, "primary_case": "C-5"}]
    assert html_remediator.night_host(blocks, 1) is None
    result = html_remediator.render("C-5", {}, {"purpose": "할인 행사 안내"}, header_text=title)
    html = result["html"]
    assert NIGHT in re.search(r"<h1>(.*?)</h1>", html, re.S).group(1)
    for label in ("수집·이용 목적", "개인정보 항목", "보유 및 이용 기간"):
        assert label not in html
    assert "전송 매체" in html and "수신거부·동의 철회 방법" in html
    boxes = re.findall(r'<input type="checkbox"[^>]*>', html)
    assert len(boxes) == 1 and "ad_night" in boxes[0]
    assert {"purpose", "items", "retention_period"}.isdisjoint(result["placeholders"])


def test_HTML_NIGHT_ATTACH_absent_without_night_block():
    blocks = [{"header_text": "[선택] 광고성 정보 수신 동의", "primary_case": "C-5"}, {"header_text": "[선택] 제휴사 정보 제공 동의", "primary_case": "C-3"}]
    assert html_remediator.night_partner(blocks, 0) is None
    html = html_remediator.render("C-5", {}, {})["html"]
    assert "night-consent" not in html and NIGHT not in html


def test_HTML_NIGHT_ATTACH_other_area_is_not_host():
    blocks = [{"header_text": "[선택] 서비스 개선 설문 동의", "primary_case": "C-1"}, {"header_text": "[선택] 야간 혜택 알림 동의", "primary_case": "C-5"}]
    assert html_remediator.night_host(blocks, 1) is None
