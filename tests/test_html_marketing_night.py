"""C-5 양호 HTML 의 전송 매체·수신거부 행과 야간 수신 동의 양식(실사용 점검 의견 12·13, 2026-11-27 사용자 승인).

원리(유형 ID):
- HTML-MKT-ROWS: 광고성 정보 수신 동의 양식에는 전송 매체와 수신거부·동의 철회 방법 행을 둔다(R2-c 기준 2, 정보통신망법 제50조제4항제2호).
  화면에서 찾지 않으므로 [입력 필요]로 남는다. 다른 Case 에는 넣지 않는다(반례).
- HTML-NIGHT: 제목이 야간 전용 동의(야간·21시·오후 9시·밤 9시)인 마케팅 블록은 일반 마케팅 양식이 아니라 야간 수신 동의 양식을 쓴다 —
  제목과 동의 문구에 시간대(오후 9시부터 다음 날 오전 8시까지)와 근거(정보통신망법 제50조제3항 '별도의 사전 동의')를 넣는다.
  본문에만 '오전 8시'(고객센터 운영 시간 등)가 있는 일반 마케팅 블록은 일반 양식이다(반례).

합성 블록 문구는 실사용 캡처(신세계디에프 목록 화면) 문구와 겹치지 않게 지었다(OCR 없음).
"""
from __future__ import annotations

import re

import pytest

from app.services import html_remediator
from test_html_marketing_split import MARKETING_VARIANTS
from test_structure_units import run

NIGHT = "오후 9시부터 다음 날 오전 8시까지"


def _render(lines):
    views, _ = run([lines])
    view = views[0]
    assert view.primary_case == "C-5", (view.primary_case, view.areas)
    detected = {name: slot["value"] for name, slot in view.slots.items() if slot.get("value")}
    return html_remediator.render(view.primary_case, {}, detected, header_text=view.header_text)


def _boxes(html):
    return re.findall(r'<input type="checkbox"[^>]*>', html)


@pytest.mark.parametrize("variant", sorted(MARKETING_VARIANTS))
def test_HTML_MKT_ROWS_media_and_unsubscribe_rows(variant):
    result = _render(MARKETING_VARIANTS[variant])
    assert "전송 매체" in result["html"] and "수신거부·동의 철회 방법" in result["html"]
    assert {"ad_media", "ad_unsubscribe"} <= set(result["placeholders"])
    assert {"ad_media", "ad_unsubscribe"} <= {field["key"] for field in result["fields"]}


@pytest.mark.parametrize("case_id", ["C-1", "C-3", "B-2"])
def test_HTML_MKT_ROWS_not_in_other_cases(case_id):
    assert "수신거부·동의 철회 방법" not in html_remediator.render(case_id, {})["html"]


NIGHT_VARIANTS = {
    "night_word": ["[선택] 야간 혜택 알림 수신 동의", "할인 행사 소식을 앱 푸시로 보내 드립니다.", "□"],
    "clock_21": ["[선택] 21시 이후 광고성 정보 수신 동의", "· 매체 : 문자 메시지", "· 보유 기간 : 동의 철회 시까지", "□"],
    "evening_9": ["[선택] 밤 9시~오전 8시 마케팅 정보 수신", [("전송 매체", 80.0), ("알림톡", 320.0)], "□"],
}


@pytest.mark.parametrize("variant", sorted(NIGHT_VARIANTS))
def test_HTML_NIGHT_dedicated_night_form(variant):
    html = _render(NIGHT_VARIANTS[variant])["html"]
    title = re.search(r"<h1>(.*?)</h1>", html, re.S).group(1)
    assert NIGHT in title and "야간" in title
    boxes = _boxes(html)
    assert len(boxes) == 1 and not re.search(r"\bchecked\b", boxes[0])
    label = re.search(r'<label class="consent-control">(.*?)</label>', html, re.S).group(1)
    assert NIGHT in label and "제50조제3항" in label
    assert "마케팅 활용 동의" not in html  # 일반 마케팅 양식의 두 컨트롤이 아니다


def test_HTML_NIGHT_operating_hours_in_body_is_ordinary_form():
    lines = ["[선택] 이벤트 소식 수신 동의", "신규 이벤트 소식을 문자로 보내 드립니다.", "고객센터 운영: 평일 오전 8시~오후 6시", "□"]
    html = _render(lines)["html"]
    assert NIGHT not in html and len(_boxes(html)) == 2
