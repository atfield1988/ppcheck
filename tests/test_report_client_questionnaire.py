"""제출용 현장 질의서 합치기(실사용 점검 2차 의견 6, 2026-12-01 사용자 승인). OCR 없음.

원리(유형 ID CLIENT-QUESTIONNAIRE): 같은 (규칙, 질의)가 여러 블록에 나오면 한 행으로 합치고 '대상 블록 #1, #2'를 적는다. 목록 항목(상세가 다른 화면)의
확인필요 질의는 '상세 화면 제출 요청' 한 행으로 모으고 대상 항목명을 나열한다. 내부용은 판정마다 한 행(반례).
"""
from __future__ import annotations

from report_screens import questionnaire_rows as _rows
from report_screens import reports


def _review_groups(findings):
    groups: dict = {}
    for finding in findings:
        if finding["status"] != "needs_review" or finding.get("automation_level") == "manual":
            continue
        groups.setdefault((finding["rule_id"], tuple(finding.get("audit_questions", []))), []).append(finding)
    return groups


def test_CLIENT_QUESTIONNAIRE_same_question_merged():
    data = reports("two_consents")
    merged = [key for key, items in _review_groups(data["findings"]).items() if len(items) >= 2]
    assert merged, "두 블록에 같은 질의가 나오는 규칙이 있어야 한다"
    rows = _rows(data["client_html"])
    for rule_id, _ in merged:
        mine = [row for row in rows if row["rule"] == rule_id]
        assert len(mine) == 1 and mine[0]["blocks"] == "1,2" and "대상 블록 #1, #2" in mine[0]["html"], (rule_id, mine)
    # 내부용은 판정마다 한 행
    internal = _rows(data["internal_html"])
    assert sum(row["rule"] == merged[0][0] for row in internal) == 2


def test_CLIENT_QUESTIONNAIRE_list_items_grouped_as_detail_request():
    data = reports("list")
    rows = _rows(data["client_html"])
    detail = [row for row in rows if row["rule"] == "detail_request"]
    assert len(detail) == 1, rows
    assert "상세 화면 제출 요청" in detail[0]["html"] and "강좌 소식 문자 수신 동의" in detail[0]["html"] and "체험 수업 혜택 정보 수신 동의" in detail[0]["html"]
    assert not [row for row in rows if row["rule"] != "detail_request" and row["blocks"]], rows   # 목록 항목 블록의 확인필요는 묶음에만
    assert not [row for row in _rows(data["internal_html"]) if row["rule"] == "detail_request"]
