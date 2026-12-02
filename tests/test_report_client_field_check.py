"""제출용 보고서에서 수동 확인 규칙을 '현장 확인 항목'으로 구분한다(실사용 점검 2차 의견 7, 2026-12-01 사용자 승인). OCR 없음.

원리(유형 ID CLIENT-FIELD-CHECK): 수동 확인 규칙(automation_level manual)은 판정(확인필요)과 섞지 않는다 — 질의서·판정 요약의 확인필요 수에서 빼고
'현장 확인 항목' 절에 싣고, CSV 판정 칸은 '현장 확인'. 내부용은 그대로(반례).
"""
from __future__ import annotations

import re

import pytest

from report_screens import questionnaire_rows as _rows
from report_screens import reports
from report_screens import section as _section


@pytest.mark.parametrize("screen", ["standard", "list", "two_consents"])
def test_CLIENT_FIELD_CHECK_manual_rules_separated(screen):
    data = reports(screen)
    manual = {f["rule_id"] for f in data["findings"] if f.get("automation_level") == "manual" and f["status"] == "needs_review"}
    assert manual
    client = data["client_html"]
    assert "현장 확인 항목" in client
    assert not [row for row in _rows(client) if row["rule"] in manual]
    field = _section(client, "현장 확인 항목")
    assert all(rule_id in field for rule_id in manual)
    head = data["client_csv"][0]
    for row in data["client_csv"][1:]:
        if len(row) > 1 and row[head.index("규칙ID")] in manual:
            assert row[0] == "현장 확인", row
    # 판정 요약의 확인필요 수에서 수동 규칙을 뺀다
    reviews = sum(1 for f in data["findings"] if f["status"] == "needs_review" and f.get("automation_level") != "manual")
    counts = re.search(r'<table class="counts">.*?</table>', client, re.S).group(0)
    assert f"<td>{reviews}</td>" in counts
    # 내부용은 수동 규칙도 질의서 행
    assert [row for row in _rows(data["internal_html"]) if row["rule"] in manual]
