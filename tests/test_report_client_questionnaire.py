"""제출용 확인필요 사항 합치기(실사용 점검 2차 의견 6, 2026-12-01 사용자 승인. 2026-12-26 사용자 지시 D로 목록 항목의 처리를 바꿈). OCR 없음.

원리(유형 ID CLIENT-QUESTIONNAIRE): 같은 (규칙, 확인할 내용)이 여러 블록에 나오면 한 행으로 합치고 '대상 블록 #1, #2'를 적는다. 내부용은 판정마다 한 행(반례).
목록 항목(상세가 다른 화면)의 내용은 확인필요로 두고 '상세 화면 제출 요청' 행에 모았으나, 이제 '점검 안 함'이고 그 사실을 안내 한 줄로 알린다.
"""
from __future__ import annotations

from report_screens import questionnaire_rows as _rows
from report_screens import reports


def _review_groups(findings):
    groups: dict = {}
    for finding in findings:
        if finding["status"] != "needs_review" or finding["not_checked"]:
            continue
        groups.setdefault((finding["rule_id"], tuple(finding["look_at"])), []).append(finding)
    return groups


def test_CLIENT_QUESTIONNAIRE_same_question_merged():
    data = reports("two_consents")
    merged = [key for key, items in _review_groups(data["findings"]).items() if len(items) >= 2]
    assert merged, "두 블록에 같은 확인필요가 나오는 규칙이 있어야 한다"
    rows = _rows(data["client_html"])
    for rule_id, _ in merged:
        mine = [row for row in rows if row["rule"] == rule_id]
        assert len(mine) == 1 and mine[0]["blocks"] == "1,2" and "대상 블록 #1, #2" in mine[0]["html"], (rule_id, mine)
    # 내부용은 판정마다 한 행
    internal = _rows(data["internal_html"])
    assert sum(row["rule"] == merged[0][0] for row in internal) == 2


def test_CLIENT_QUESTIONNAIRE_list_items_are_left_out_and_announced():
    data = reports("list")
    unseen = {finding["rule_id"] for finding in data["findings"] if finding["not_checked"] == "detail_screen"}
    assert {"CMN-03-01", "CMN-04-01", "CMN-02-02"} <= unseen
    for audience in ("internal", "client"):
        html = data[f"{audience}_html"]
        assert not [row for row in _rows(html) if row["rule"] in unseen or row["rule"] == "detail_request"]
        assert html.count("상세 내용은 점검하지 않았습니다") == 1
