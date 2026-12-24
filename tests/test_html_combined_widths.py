"""칸이 많은 표의 폭: 합친 안내문(2026-12-24 사용자 지시, 템플릿 consent-v5)과 한 건짜리 문서(2026-12-25 사용자 지시, consent-v6).

원리(HTML-COMBINED-WIDTH): 여러 안내를 표 한 장으로 합친 문서는 머리글 칸이 넷 이상이다. 항목 이름을 왼쪽에 두는 한 건짜리 표의 칸 폭(32%)을 그대로 쓰면
앞 세 칸이 96%를 차지해 마지막 칸이 한 글자 폭으로 찌그러진다. 합친 표는 칸 수에 관계없이 폭을 똑같이 나눈다.
원리(HTML-WIDE-TABLE): 한 건짜리 문서도 목적별 행으로 나뉘고 칸이 넷 이상이면 같은 까닭으로 찌그러지므로 같은 폭 규칙을 쓴다. 칸이 셋 이하인 표와 항목 이름을 왼쪽에 두는 표의 모양은 그대로다.
실제 브라우저의 폭 360·1080px 확인은 커밋 전에 따로 한다(docs/metrics/history.md).
"""
from __future__ import annotations

import re

import pytest

from app import config
from app.services import html_remediator
from app.services.html_remediator import Source

ROW = {"purpose": "강좌 수강 신청 접수", "items": "이름, 연락처", "retention_period": "수강 종료 시까지"}
LONG = {"purpose": "수강료 환불 처리 및 관계 법령상 의무 준수", "items": "reservation.contact@classroom-example.kr 형식의 전자우편 주소, 환불 계좌번호", "retention_period": "환불 완료일로부터 5년"}
TAKER = {**ROW, "recipient": "한빛문화재단", "provision_purpose": "출석 확인"}
COMBINED = {"두 행": ("A-1", [ROW, LONG]), "값이 빈 행": ("A-1", [ROW, {"purpose": "분실물 보관 연락"}, LONG]), "제공받는 자가 있는 안내": ("A-4", [TAKER, TAKER])}


def declarations(html: str) -> dict[str, dict[str, str]]:
    """<style> 의 선택자 → 선언. 쉼표로 묶은 선택자는 나누고 뒤에 나온 선언이 이긴다."""
    out: dict[str, dict[str, str]] = {}
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", re.search(r"<style>(.*?)</style>", html, re.S)[1]):
        pairs = dict(tuple(part.strip() for part in item.split(":", 1)) for item in body.split(";") if ":" in item)
        for selector in selectors.split(","):
            out.setdefault(" ".join(selector.split()), {}).update(pairs)
    return out


@pytest.mark.parametrize("name", COMBINED)
def test_HTML_COMBINED_WIDTH_columns_share_the_table_evenly(name):
    case_id, rows = COMBINED[name]
    html = html_remediator.render_combined(case_id, rows)["html"]
    css = declarations(html)
    assert html.count('<th scope="col">') >= 4
    assert css[".combined"]["table-layout"] == "fixed"          # 글의 길이가 아니라 정한 폭을 따른다
    assert css[".combined th"]["width"] == "auto"               # 한 건짜리 표의 32% 를 쓰지 않는다 — 고정 배치의 auto 는 남은 폭을 똑같이 나눈다
    assert css[".combined td"]["overflow-wrap"] == css[".combined th"]["overflow-wrap"] == "anywhere"   # 긴 영문 주소가 옆 칸을 덮지 않는다


@pytest.mark.parametrize("case_id", ["A-1", "B-1", "C-1", "C-3"])
def test_HTML_COMBINED_WIDTH_single_documents_keep_their_table(case_id):
    html = html_remediator.render(case_id, {}, {"purpose": "강좌 안내", "items": "이름", "retention_period": "수강 종료 시까지"})["html"]
    css = declarations(html)
    assert css["th"]["width"] == "32%" and not [selector for selector in css if ".combined" in selector]


ABROAD = {**TAKER, "recipient": "Hanbit Classroom Inc.", "overseas_country": "일본", "overseas_method": "가입 시 전용망으로 전송"}
# 한 건짜리 문서의 목적별 행: (Case, 행들, 머리글 칸 수)
WIDE = {"선택 제3자 제공": ("C-3", [TAKER, {**TAKER, "recipient": "두레공방"}], 4), "필수 제3자 제공 세 행": ("B-2", [TAKER, TAKER, {**TAKER, "recipient": "두레공방"}], 4),
        "제공받는 자가 있는 안내": ("A-4", [TAKER, TAKER], 5), "국외 이전": ("C-6", [ABROAD, {**ABROAD, "overseas_country": "호주"}], 6)}
THREE = {"선택 수집·이용": ("C-1", [ROW, LONG]), "필수 수집·이용 세 행": ("B-1", [ROW, LONG, ROW]), "마케팅": ("C-5", [ROW, LONG])}


def single(case_id: str, rows: list[dict[str, str]]) -> str:
    return html_remediator.render(case_id, {}, Source(rows=[Source(dict(row)) for row in rows]))["html"]


@pytest.mark.parametrize("name", WIDE)
def test_HTML_WIDE_TABLE_single_document_shares_the_width_evenly(name):
    case_id, rows, columns = WIDE[name]
    html = single(case_id, rows)
    css = declarations(html)
    assert html.count('<th scope="col">') == columns and html.count('<tr class="purpose-row">') == len(rows)
    assert css[".combined"]["table-layout"] == "fixed" and css[".combined th"]["width"] == "auto"
    assert css[".combined td"]["overflow-wrap"] == css[".combined th"]["overflow-wrap"] == "anywhere"
    assert css["th"]["width"] == "32%"   # 같은 문서에서 항목 이름을 왼쪽에 두는 표는 그대로다


@pytest.mark.parametrize("name", THREE)
def test_HTML_WIDE_TABLE_three_columns_keep_their_shape(name):
    html = single(*THREE[name])
    css = declarations(html)
    assert html.count('<th scope="col">') == 3
    assert css["th"]["width"] == "32%" and not [selector for selector in css if ".combined" in selector]


def test_HTML_WIDE_TABLE_same_rule_as_the_combined_table():
    combined = declarations(html_remediator.render_combined("A-1", [ROW, LONG])["html"])
    wide = declarations(single("C-3", [TAKER, TAKER]))
    rules = lambda css: {selector: body for selector, body in css.items() if ".combined" in selector}  # noqa: E731
    assert rules(wide) == rules(combined) != {}


def test_HTML_COMBINED_WIDTH_template_version():
    assert config.TEMPLATE_VERSION == "consent-v6"
    assert "template consent-v6" in html_remediator.render_combined("A-1", [ROW, LONG])["html"]
