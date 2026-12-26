"""'점검 안 함'을 화면·보고서·ISMS-P 표에 같은 기준으로 보인다(2026-12-26 사용자 지시 D, API 0.4.27). OCR 없음. 나누는 기준은 tests/test_review_scope.py.

원리(DOCUMENT-ONLY): 저장된 판정은 그대로 두고, 확인필요 건수에서 '점검 안 함'을 빼고 그 수를 따로 알린다. 목록은 기본으로 넣지 않고 고르면 부록으로 붙인다.
남는 확인필요에는 운영·증빙 질의 대신 동의서에서 볼 내용을 적는다.
"""
from __future__ import annotations

import csv
import io
import re

import pytest
from sqlalchemy import select

from app.database import SessionLocal
from app.models import domain as m
from pilot_screens import draw
from test_agree_button import BODY, THIRD
from test_api_e2e import all_pages, client, ocr  # noqa: F401 (fixture)
from test_consent_input import NEWS, NOTICE, TERMS
from test_consent_input_api import Case
from test_review_scope import LIST, SHORT, listed, one

ONLY = "동의서에 적힌 내용만 점검했으며 실제 운영은 점검하지 않았습니다"
NO_DETAIL = "상세 내용은 점검하지 않았습니다"
SCREENS = {"본문": lambda: one(BODY), "광고 수신": lambda: one(NEWS), "제3자 제공": lambda: one(THIRD), "안내문": lambda: one(NOTICE, None), "목록": lambda: listed(*LIST)}


def shown(finding: dict) -> str:
    return "not_checked" if finding["not_checked"] else finding["status"]


def count(findings: list[dict], status: str) -> int:
    return sum(shown(finding) == status for finding in findings)


def raw(case: Case, **params) -> str:
    return case.client.get(f"{case.base}/report", params={"format": "html", **params}).text


def rows(case: Case, **params) -> list[dict]:
    text = case.client.get(f"{case.base}/report", params={"format": "csv", **params}).content.decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text)))


def part(html: str, start: str, end: str) -> str:
    begin = html.index(start)
    return html[begin:html.index(end, begin)]


def counts(html: str) -> list[int]:
    return [int(value) for value in re.findall(r"<td>(\d+)</td>", part(html, '<table class="counts">', "</table>"))]


@pytest.mark.parametrize("name", SCREENS)
def test_DOCUMENT_ONLY_same_count_everywhere(name, client, ocr):  # noqa: F811
    case = Case(client, ocr, SCREENS[name]())
    findings = all_pages(client, f"{case.base}/findings")
    remaining, left_out = count(findings, "needs_review"), count(findings, "not_checked")
    sizes = [finding for finding in findings if finding["not_checked"] and finding["status"] == "conforming"]   # 목록 항목에서 비교하지 않은 글자 크기
    assert {finding["rule_id"] for finding in sizes} == ({"CMN-03-02"} if name == "목록" else set())
    assert left_out and remaining + left_out == sum(finding["status"] == "needs_review" for finding in findings) + len(sizes)   # 저장된 상태는 그대로
    totals = case.analysis()["finding_counts"]
    assert (totals["needs_review"], totals["not_checked"]) == (remaining, left_out)
    assert sum(totals.values()) == len(findings)
    for audience in ("internal", "client"):
        html = raw(case, audience=audience)
        assert counts(html) == [count(findings, status) for status in ("violation", "deficient", "needs_review", "conforming", "not_applicable")], audience
        assert f"점검 안 함 {left_out}건" in html
        table = rows(case, audience=audience)
        assert sum(row["판정"] == "확인필요" for row in table) == remaining and not [row for row in table if row["판정"] == "점검 안 함"]
        assert any(f"점검 안 함 {left_out}건" in row["사유"] for row in table if row["판정"] == "안내")


@pytest.mark.parametrize("name", SCREENS)
def test_DOCUMENT_ONLY_list_is_an_appendix_only_when_asked(name, client, ocr):  # noqa: F811
    case = Case(client, ocr, SCREENS[name]())
    left_out = {finding["rule_id"] for finding in all_pages(client, f"{case.base}/findings") if finding["not_checked"]}
    for audience in ("internal", "client"):
        assert "부록. 점검 안 함" not in raw(case, audience=audience)
        html = raw(case, audience=audience, include_not_checked="true")
        appendix = part(html, "부록. 점검 안 함", "<footer>")
        assert set(re.findall(r'data-left-out="([^"]+)"', appendix)) == left_out
        assert {row["규칙ID"] for row in rows(case, audience=audience, include_not_checked="true") if row["판정"] == "점검 안 함"} == left_out
        assert counts(html) == counts(raw(case, audience=audience))   # 부록을 붙여도 건수는 같다


@pytest.mark.parametrize("name", SCREENS)
def test_DOCUMENT_ONLY_open_questions_look_at_the_document(name, client, ocr):  # noqa: F811
    """남는 확인필요: 동의서에서 볼 내용만 적고 카탈로그의 운영·증빙 질의는 적지 않는다."""
    case = Case(client, ocr, SCREENS[name]())
    remaining = [finding for finding in all_pages(client, f"{case.base}/findings") if shown(finding) == "needs_review"]
    for audience in ("internal", "client"):
        section = part(raw(case, audience=audience), "<h2>5.", "<footer>")
        table = [row for row in rows(case, audience=audience) if row["판정"] == "확인필요"]
        for finding in remaining:
            assert finding["look_at"] and all(text in section for text in finding["look_at"]), finding["rule_id"]
            assert not [text for text in [*finding["audit_questions"], *finding["evidence_required"]] if text not in finding["look_at"] and f"<li>{text}</li>" in section], finding["rule_id"]
        for row in table:
            assert row["확인할 내용"] in {" / ".join(finding["look_at"]) for finding in remaining if finding["rule_id"] == row["규칙ID"]} and row["요청 증빙"] == ""


@pytest.mark.parametrize("name", SCREENS)
def test_DOCUMENT_ONLY_isms_p_table_uses_the_same_standard(name, client, ocr):  # noqa: F811
    case = Case(client, ocr, SCREENS[name]())
    findings = all_pages(client, f"{case.base}/findings")
    items = client.get(f"{case.base}/isms-p-summary").json()["items"]
    order = ["violation", "deficient", "needs_review", "conforming", "not_checked", "not_applicable"]
    for item in items:
        linked = [shown(finding) for finding in findings if item["control_id"] in finding["isms_p_controls"]]
        assert item["status"] == min(linked, key=order.index), item["control_id"]
        assert item["finding_count"] == sum(status not in ("not_checked", "not_applicable") for status in linked)
        assert {(found["rule_id"]) for found in item["deciding_findings"]} == {finding["rule_id"] for finding in findings if item["control_id"] in finding["isms_p_controls"] and shown(finding) == item["status"]}
    assert any(item["status"] == "not_checked" for item in items)
    labels = {"violation": "위반", "deficient": "미흡", "needs_review": "확인필요", "conforming": "적합", "not_checked": "점검 안 함"}
    for audience in ("internal", "client"):
        table = part(raw(case, audience=audience), "<h2>3.", "<h2>4.")
        for item in items:
            if item["status"] == "not_applicable":
                continue
            row = next(row for row in re.findall(r"<tr>.*?</tr>", table, re.S) if f'"mono">{item["control_id"]}<' in row)
            assert f">{labels[item['status']]}</span>" in row
            partly = item["status"] == "conforming" and (item["status_counts"].get("not_checked") or item["status_counts"].get("not_applicable"))
            assert ("화면으로 확인한 범위에서 적합" in row) == bool(partly)   # 적합으로만 읽히지 않게 한다


@pytest.mark.parametrize("name", SCREENS)
def test_DOCUMENT_ONLY_reports_open_with_the_scope(name, client, ocr):  # noqa: F811
    case = Case(client, ocr, SCREENS[name]())
    for audience in ("internal", "client"):
        html = raw(case, audience=audience)
        assert ONLY in part(html, "<body>", "<h2>1.") and "현장 확인" not in html
        assert any(ONLY in row["사유"] for row in rows(case, audience=audience)[:3])
    assert "초안:" in raw(case, audience="client")   # 초안 문구는 그대로


MIXED = {"목록만": ([lambda: listed(*LIST)], True), "목록 두 장": ([lambda: listed(LIST[0]), lambda: listed(LIST[1])], True), "상세만": ([lambda: one(NEWS)], False),
         "목록과 상세": ([lambda: listed(LIST[0]), lambda: one(NEWS)], False), "점검한 동의 없음": ([lambda: draw(TERMS)], False),
         "짧은 통지문": ([lambda: draw(SHORT["처리결과 통지"][0])], False)}


@pytest.mark.parametrize("name", MIXED)
def test_DOCUMENT_ONLY_list_alone_is_announced(name, client, ocr):  # noqa: F811
    screens, expected = MIXED[name]
    case = Case(client, ocr, *(screen() for screen in screens))
    notices = [notice for notice in case.analysis()["notices"] if notice["code"] == "detail_not_checked"]
    assert len(notices) == int(expected)
    for audience in ("internal", "client"):
        assert raw(case, audience=audience).count(NO_DETAIL) == int(expected)
    if expected:
        assert notices[0]["page_index"] is None and notices[0]["message"].count(NO_DETAIL) == 1


def test_DOCUMENT_ONLY_unassessed_screen_is_not_a_clean_result(client, ocr):  # noqa: F811
    case = Case(client, ocr, draw(TERMS))
    assert case.analysis()["status"] == "needs_review"
    html = raw(case, audience="client")
    assert "이 화면을 점검하지 못했습니다" in html and "위반·미흡으로 판정된 사항이 없습니다" not in html


def test_DOCUMENT_ONLY_analysis_status_follows_the_same_standard(client, ocr):  # noqa: F811
    """위반·미흡·확인필요가 없고 '점검 안 함'만 있으면 검수할 것이 남은 분석이 아니다."""
    done = Case(client, ocr, one(NOTICE, None))
    assert done.analysis()["finding_counts"]["not_checked"] and not any(done.analysis()["finding_counts"][status] for status in ("violation", "deficient", "needs_review")) and done.analysis()["status"] == "completed"
    assert Case(client, ocr, one(NEWS)).analysis()["status"] == "needs_review"


def test_DOCUMENT_ONLY_analyses_made_before_this_version(client, ocr):  # noqa: F811
    """원인 코드가 없는 예전 분석: 사유 코드로 나누고, 알 수 없는 것은 확인필요로 남긴다."""
    case = Case(client, ocr, one(THIRD))
    before = {finding["rule_id"] for finding in all_pages(client, f"{case.base}/findings") if finding["not_checked"]}
    with SessionLocal() as session:
        for row in session.scalars(select(m.Finding).where(m.Finding.analysis_id == case.id)):
            row.data = {key: value for key, value in row.data.items() if key != "review_causes"}
        session.commit()
    assert {finding["rule_id"] for finding in all_pages(client, f"{case.base}/findings") if finding["not_checked"]} == before
    assert raw(case, audience="client", include_not_checked="true")


def review(case: Case, finding: dict, expected: str | None, **more):
    response = case.client.put(f"{case.base}/reviews", json={"rule_id": finding["rule_id"], "consent_block_id": finding["consent_block_id"], "expected_status": expected, "note": "", **more})
    assert response.status_code == 200, response.text


def test_DOCUMENT_ONLY_reviewer_may_judge_what_was_left_out(client, ocr):  # noqa: F811
    """'점검 안 함'은 검수 전 건수에 들지 않는다. 검수자가 판정하면 그 판정으로 세고, 도구의 '찾지 못했습니다'를 지적의 사유로 쓰지 않는다."""
    case = Case(client, ocr, one(NEWS))
    findings = all_pages(client, f"{case.base}/findings")
    target = next(finding for finding in findings if finding["not_checked"] == "no_problem_found")
    pending = case.client.get(f"{case.base}/review-summary").json()["pending"]
    assert pending == sum(not finding["not_checked"] and not (finding["status"] == "not_applicable" and not finding["consent_block_id"]) for finding in findings)
    review(case, target, "deficient")
    assert case.client.get(f"{case.base}/review-summary").json()["reason_missing"] == 1
    row = next(row for row in rows(case, audience="client") if row["규칙ID"] == target["rule_id"])
    assert (row["판정"], row["사유"]) == ("미흡", "컨설턴트 검토 결과 미흡으로 판정했습니다.")
    review(case, target, "deficient", client_reason="회원가입 화면에서 동의를 거부하면 가입이 끝나지 않습니다.")
    row = next(row for row in rows(case, audience="client") if row["규칙ID"] == target["rule_id"])
    assert row["사유"].endswith("회원가입 화면에서 동의를 거부하면 가입이 끝나지 않습니다.")
    assert case.client.get(f"{case.base}/review-summary").json()["reason_missing"] == 0
    assert "점검 안 함" not in {row["판정"] for row in rows(case, audience="client")}
