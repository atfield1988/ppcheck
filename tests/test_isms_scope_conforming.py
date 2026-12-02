"""ISMS-P 요약: 적합이지만 연결 규칙 중 해당없음이 섞인 항목에 "화면으로 확인한 범위에서 적합"을 표시한다(실사용 점검 2차 의견 8,
2026-12-01 사용자 승인 — 내부용·제출용 모두). OCR 없음.

원리(유형 ID ISMS-SCOPE-CONFORMING): ISMS-P 항목 상태는 연결 판정 중 가장 나쁜 상태라, 일부 연결 규칙이 해당없음(화면에서 점검하지 않음)이어도
'적합'으로 보인다. 상태는 그대로 두고 그 항목에만 표시를 붙인다. 연결 판정이 모두 적합인 항목에는 붙이지 않는다(반례). CSV 의 'ISMS-P 상태 결정'
칸에도 같은 표시를 붙인다.
"""
from __future__ import annotations

import re

import pytest

from app.services import rule_engine
from report_screens import reports

MARK = "화면으로 확인한 범위에서 적합"


def _row(html: str, code: str) -> str:
    match = re.search(r'<tr><td class="mono">' + re.escape(code) + r"</td>.*?</tr>", html, re.S)
    assert match, code
    return match.group(0)


@pytest.mark.parametrize("screen", ["standard", "contract_lesson", "contract_delivery"])
def test_ISMS_SCOPE_CONFORMING_marked_in_both_reports(screen):
    data = reports(screen)
    items = rule_engine.rollup(data["findings"])
    partial = [item["control_id"] for item in items if item["status"] == "conforming" and item["status_counts"].get("not_applicable")]
    whole = [item["control_id"] for item in items if item["status"] == "conforming" and not item["status_counts"].get("not_applicable")]
    assert partial, items
    for html in (data["internal_html"], data["client_html"]):
        for code in partial:
            row = _row(html, code)
            assert MARK in row and ">적합<" in row, row   # 상태는 그대로
        for code in whole:
            assert MARK not in _row(html, code)
    head = data["internal_csv"][0]
    decided = " ".join(row[head.index("ISMS-P 상태 결정")] for row in data["internal_csv"][1:] if len(row) == len(head))
    assert all(f"{code}(적합, 화면으로 확인한 범위)" in decided for code in partial), decided


@pytest.mark.parametrize("screen", ["list", "two_consents"])
def test_ISMS_SCOPE_CONFORMING_not_marked_when_all_conforming(screen):
    data = reports(screen)
    whole = [item["control_id"] for item in rule_engine.rollup(data["findings"]) if item["status"] == "conforming"]
    assert whole and not [item for item in rule_engine.rollup(data["findings"]) if item["status"] == "conforming" and item["status_counts"].get("not_applicable")]
    for html in (data["internal_html"], data["client_html"]):
        assert all(MARK not in _row(html, code) for code in whole)
