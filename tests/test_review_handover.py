"""검수 기록과 제출용 내려받기(2026-12-24 사용자 지시 묶음 9 C-2·4·7, 감사 IA-60·62·61 일부). OCR 없음.

원리:
- REVIEW-SUMMARY: 제출용을 받기 전에 검수 전 판정이 몇 건인지 서버가 센다. 보고서가 적는 수와 같다.
- UNMATCHED-REVIEW: 글자 수정이나 Case 변경으로 짝이 되는 판정이 없어진 검수 판정은 사라지지 않고 내부 보고서와 화면에 목록으로 나온다. 제출용에는 나오지 않는다.
- REANALYSE-ASK: 다시 분석하기 전에 검수 판정과 수정이 옮겨지지 않는다고 묻는다.
"""
from __future__ import annotations

import re

import pytest

from test_api_e2e import client, ocr  # noqa: F401 (fixture)
from test_report_display import Reports, made, visible  # noqa: F401 (fixture)


def summary(reports: Reports) -> dict:
    response = reports.client.get(f"{reports.base}/review-summary")
    assert response.status_code == 200, response.text
    return response.json()


def review(reports: Reports, finding: dict, expected: str | None = None, note: str = "") -> None:
    body = {"rule_id": finding["rule_id"], "consent_block_id": finding["consent_block_id"], "expected_status": expected, "note": note}
    assert reports.client.put(f"{reports.base}/reviews", json=body).status_code == 200


def countable(findings: list[dict]) -> list[dict]:
    return [item for item in findings if not (item["automation_level"] == "manual" and item["status"] == "needs_review") and not (item["status"] == "not_applicable" and not item["consent_block_id"])]


# ---- REVIEW-SUMMARY ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("done", ["없음", "하나", "모두"])
def test_REVIEW_SUMMARY_counts_what_is_not_reviewed(made, done):  # noqa: F811
    reports = made()
    rows = countable(reports.findings())
    reviewed = {"없음": [], "하나": rows[:1], "모두": rows}[done]
    for finding in reviewed:
        review(reports, finding)
    counted = summary(reports)
    left = rows[len(reviewed):]
    assert counted["pending"] == len(left) and counted["reviewed"] == len(reviewed) and counted["unmatched"] == 0
    assert counted["pending_by_status"] == {status: sum(1 for item in left if item["status"] == status) for status in ("violation", "deficient", "needs_review", "conforming", "not_applicable")}
    text = visible(reports.html("client"))
    assert (f"검수 전 도구 판정 {len(left)}건" in text) == bool(left)


def test_REVIEW_SUMMARY_needs_a_finished_analysis(client):  # noqa: F811
    assert client.get("/api/v1/analyses/00000000-0000-0000-0000-000000000000/review-summary").status_code == 404


# ---- UNMATCHED-REVIEW --------------------------------------------------------------------------------------

def lose_the_verdict(reports: Reports, how: str) -> dict:
    """동의에만 있는 판정(CMN-05-01) 또는 광고 수신에만 있는 판정(C5-02)을 검수한 뒤, 그 판정이 없어지게 고친다. 검수한 판정을 돌려준다."""
    rule = {"Case 변경": "CMN-05-01", "글자 수정": "C5-02"}[how]
    finding = next(item for item in reports.findings() if item["rule_id"] == rule and item["consent_block_id"])
    review(reports, finding, "conforming" if finding["status"] != "conforming" else "deficient", "가맹점 확인 메모 77")
    region = next(item for item in reports.client.get(f"{reports.base}/regions").json()["data"] if item["kind"] == "text" and item["consent_block_id"] == finding["consent_block_id"])
    if how == "Case 변경":
        patches = [(region["id"], {"case_id": "A-1"})]
    else:
        regions = [item for item in reports.client.get(f"{reports.base}/regions").json()["data"] if item["kind"] == "text" and item["consent_block_id"] == finding["consent_block_id"]]
        patches = [(item["id"], {"text": re.sub(r"마케팅|홍보|신상품", "도서관", item["text"])}) for item in regions if re.search(r"마케팅|홍보|신상품", item["text"])]
    for region_id, patch in patches:
        assert reports.client.post(f"{reports.base}/corrections", json={"region_id": region_id, "patch": patch, "rerun_rules": True}).status_code == 202
    assert not any((item["rule_id"], item["consent_block_id"]) == (finding["rule_id"], finding["consent_block_id"]) for item in reports.findings())
    return finding


@pytest.mark.parametrize("how", ["Case 변경", "글자 수정"])
def test_UNMATCHED_REVIEW_is_listed(made, how):  # noqa: F811
    from test_report_display import MARKETING_ONLY
    reports = made(MARKETING_ONLY)
    finding = lose_the_verdict(reports, how)
    assert summary(reports)["unmatched"] == 1
    listed = reports.client.get(f"{reports.base}/reviews").json()
    assert [(row["rule_id"], row["matched"]) for row in listed] == [(finding["rule_id"], False)]
    internal = visible(reports.html())
    part = internal[internal.index("짝이 되는 판정이 없는 검수 판정"):]
    assert "4-2." in internal and finding["rule_id"] in part and "블록 1" in part and "가맹점 확인 메모 77" in part
    client_text = reports.html("client") + str(reports.rows("client"))
    assert "짝이 되는 판정이 없는" not in client_text and "가맹점 확인 메모 77" not in client_text


def test_UNMATCHED_REVIEW_is_not_a_disagreement(made):  # noqa: F811
    from test_report_display import MARKETING_ONLY
    reports = made(MARKETING_ONLY)
    lose_the_verdict(reports, "Case 변경")
    assert "4-1." not in reports.html() and "도구 판정과 다름" not in reports.html()


def test_UNMATCHED_REVIEW_nothing_to_list(made):  # noqa: F811
    reports = made()
    review(reports, countable(reports.findings())[0])
    assert "짝이 되는 판정이 없는" not in reports.html()
    assert [row["matched"] for row in reports.client.get(f"{reports.base}/reviews").json()] == [True]


# ---- 화면(정적 확인 — 실제 화면은 브라우저로 본다) -------------------------------------------------------------

def test_SCREEN_has_the_client_download_the_list_and_the_question(repo_root):
    source = repo_root / "frontend" / "src"
    table, panel, api = ((source / name).read_text(encoding="utf-8") for name in ("components/audit/IsmsMatrixTable.tsx", "components/project/ProjectPanel.tsx", "api/client.ts"))
    assert "제출용" in table and "검수 전" in table and "짝이 되는 판정이 없는 검수 판정" in table
    assert "audience" in api and "review-summary" in api
    assert "검수 판정과 수정이 새 분석으로 옮겨지지 않습니다" in panel
