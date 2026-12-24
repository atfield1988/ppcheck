"""검수자가 새로 지적한 행의 '제출용 사유'(2026-12-24 사용자 지시 묶음 9 C-5, 감사 IA-66). OCR 없음.

원리(CLIENT-REASON): 도구가 적합이나 해당없음으로 본 것을 검수자가 지적으로 바꾸면 도구의 사유를 쓸 수 없다. 그 행에는 검수자가 적은 제출용 사유를 싣는다.
- 내부 메모(note)는 제출용에 옮기지 않는다. 적지 않았으면 전과 같이 고정 문장만 나가고, 내부 보고서에 '제출용 사유 보완 필요'라고 적는다.
- 도구도 지적한 행에는 쓰지 않는다(도구의 사유가 있다).
- 기존 DB 에는 칸 하나를 더하고, 그 전에 백업을 만든다. 이미 있던 검수 판정은 그대로다.
"""
from __future__ import annotations

import sqlite3

import pytest

from app import database
from test_api_e2e import client, ocr  # noqa: F401 (fixture)
from test_report_display import MARKETING_ONLY, NOTHING_IMPORTANT, Reports, made, visible  # noqa: F401 (fixture)

MEMO = "내부 메모 7731"
FIXED = "컨설턴트 검토 결과 {label}으로 판정했습니다."


def record(reports: Reports, rule: str, expected: str | None, **extra) -> dict:
    finding = next(item for item in reports.findings() if item["rule_id"] == rule and item["consent_block_id"])
    body = {"rule_id": rule, "consent_block_id": finding["consent_block_id"], "expected_status": expected, "note": MEMO, **extra}
    response = reports.client.put(f"{reports.base}/reviews", json=body)
    assert response.status_code == 200, response.text
    return {**response.json(), "tool": finding["status"], "tool_reason": finding["reason"]}


def client_reason(reports: Reports, rule: str) -> str:
    return next(row["사유"] for row in reports.rows("client") if row["규칙ID"] == rule)


CASES = [("중요한 내용 없음", NOTHING_IMPORTANT, "CMN-03-02", "deficient", "미흡", "보유기간이 화면 아래의 접힌 문단에 아주 작은 글씨로 있습니다."),
         ("매체 없음", MARKETING_ONLY, "C5-03", "deficient", "미흡", "문자와 이메일을 나눠 고를 수 없습니다. <상세 화면> 참고"),
         ("사전 선택", MARKETING_ONLY, "CMN-05-02", "violation", "위반", "가입 화면에서 처음부터 체크되어 있었습니다.")]


@pytest.mark.parametrize("name, screen, rule, expected, label, reason", CASES)
def test_CLIENT_REASON_goes_into_the_client_report(made, name, screen, rule, expected, label, reason):  # noqa: F811
    reports = made(screen)
    saved = record(reports, rule, expected, client_reason=f"  {reason} ")
    assert saved["tool"] in ("conforming", "not_applicable") and saved["client_reason"] == reason
    assert client_reason(reports, rule) == f"{FIXED.format(label=label)} {reason}"
    html = reports.html("client")
    assert reason.replace("<", "&lt;").replace(">", "&gt;") in html and MEMO not in html and MEMO not in str(reports.rows("client"))
    internal = reports.html()
    assert "제출용 사유 보완 필요" not in internal and reason.split("<")[0] in internal and MEMO in internal   # 내부용에는 둘 다 보인다


@pytest.mark.parametrize("extra", [{}, {"client_reason": ""}, {"client_reason": "   "}])
def test_CLIENT_REASON_missing_is_told_inside_only(made, extra):  # noqa: F811
    reports = made(NOTHING_IMPORTANT)
    record(reports, "CMN-03-02", "deficient", **extra)
    assert client_reason(reports, "CMN-03-02") == FIXED.format(label="미흡")
    assert "제출용 사유 보완 필요" in reports.html() and "제출용 사유" not in reports.html("client")
    assert reports.client.get(f"{reports.base}/review-summary").json()["reason_missing"] == 1


def test_CLIENT_REASON_is_not_used_where_the_tool_has_a_reason(made):  # noqa: F811
    reports = made(MARKETING_ONLY)
    saved = record(reports, "C5-02", "needs_review", client_reason="쓰이지 않는 사유 5512")
    assert saved["tool"] == "deficient"
    assert "5512" not in reports.html("client") and "5512" not in str(reports.rows("client"))
    assert reports.client.get(f"{reports.base}/review-summary").json()["reason_missing"] == 0


def test_CLIENT_REASON_does_not_change_the_analysis(made):  # noqa: F811
    reports = made(NOTHING_IMPORTANT)
    before = reports.client.get(reports.base).json()["result_hash"], reports.findings()
    record(reports, "CMN-03-02", "deficient", client_reason="사유")
    assert (reports.client.get(reports.base).json()["result_hash"], reports.findings()) == before


def test_CLIENT_REASON_too_long_is_refused(made):  # noqa: F811
    reports = made(NOTHING_IMPORTANT)
    finding = next(item for item in reports.findings() if item["rule_id"] == "CMN-03-02")
    body = {"rule_id": "CMN-03-02", "consent_block_id": finding["consent_block_id"], "expected_status": "deficient", "client_reason": "가" * 2001}
    assert reports.client.put(f"{reports.base}/reviews", json=body).status_code == 422


# ---- 기존 DB ------------------------------------------------------------------------------------------------

def test_CLIENT_REASON_column_is_added_once_with_a_backup(tmp_path):
    path = tmp_path / "app.db"
    db = sqlite3.connect(path)
    db.executescript("""
        CREATE TABLE reviews (id VARCHAR(36) PRIMARY KEY, analysis_id VARCHAR(36), rule_id VARCHAR(32), consent_block_id VARCHAR(36), expected_status VARCHAR(16), tool_status VARCHAR(16), note TEXT);
        INSERT INTO reviews VALUES ('1', 'a', 'CMN-03-02', 'b', 'deficient', 'conforming', '예전 메모');
    """)
    db.close()
    assert database.migrate_database(path, tmp_path / "backups") is not None
    assert database.migrate_database(path, tmp_path / "backups") is None   # 두 번째 시작에는 할 일이 없다
    db = sqlite3.connect(path)
    assert db.execute("SELECT note, client_reason FROM reviews").fetchall() == [("예전 메모", "")]
    db.close()
    backups = list((tmp_path / "backups").glob("app-*.db"))
    assert len(backups) == 1 and "reviews.client_reason" in backups[0].name
    old = sqlite3.connect(backups[0])
    assert old.execute("SELECT note FROM reviews").fetchall() == [("예전 메모",)] and "client_reason" not in [row[1] for row in old.execute("PRAGMA table_info(reviews)")]
    old.close()


def test_CLIENT_REASON_field_is_on_the_screen(repo_root):
    table = (repo_root / "frontend" / "src" / "components" / "audit" / "IsmsMatrixTable.tsx").read_text(encoding="utf-8")
    assert "제출용 사유" in table and "client_reason" in table
