"""보고서에서 수동 확인 규칙을 판정과 섞지 않는다(실사용 점검 2차 의견 7, 2026-12-01 사용자 승인. 2026-12-26 사용자 지시 D로 '점검 안 함'에 합침). OCR 없음.

원리(유형 ID CLIENT-FIELD-CHECK): 수동 확인 규칙(automation_level manual)은 확인필요와 섞지 않는다 — 확인필요 사항(5절)과 판정 요약의 확인필요 수에서 빼고,
'점검 안 함'으로 센다. 규칙·질의·증빙은 부록을 고를 때만 싣는다. 전에는 제출용에만 '현장 확인 항목' 절을 두었는데, 이제 내부용·제출용이 같다.
"""
from __future__ import annotations

import re

import pytest

from report_screens import questionnaire_rows as _rows
from report_screens import reports


@pytest.mark.parametrize("audience", ["internal", "client"])
@pytest.mark.parametrize("screen", ["standard", "list", "two_consents"])
def test_CLIENT_FIELD_CHECK_manual_rules_separated(screen, audience):
    data = reports(screen)
    manual = {f["rule_id"] for f in data["findings"] if f.get("automation_level") == "manual" and f["status"] == "needs_review"}
    assert manual
    html, table = data[f"{audience}_html"], data[f"{audience}_csv"]
    assert "현장 확인" not in html
    assert not [row for row in _rows(html) if row["rule"] in manual]
    head = table[0]
    assert not [row for row in table[1:] if len(row) > 1 and row[head.index("규칙ID")] in manual and row[0] not in ("미점검", "대응없음")]
    # 판정 요약의 확인필요 수에서 '점검 안 함'(수동 규칙 포함)을 뺀다
    reviews = sum(1 for f in data["findings"] if f["status"] == "needs_review" and not f["not_checked"])
    counts = re.findall(r"<td>(\d+)</td>", re.search(r'<table class="counts">.*?</table>', html, re.S).group(0))
    assert int(counts[2]) == reviews
    assert all(f["not_checked"] == "manual" for f in data["findings"] if f["rule_id"] in manual and f["status"] == "needs_review")
