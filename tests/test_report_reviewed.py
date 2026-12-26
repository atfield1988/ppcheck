"""제출용 보고서에 검수 판정을 반영한다(2026-12-11 사용자 결정 ②, 프로젝트 전체 감사 전 수정 — 설계안 1 승인 2026-12-12). OCR 없음.

원리(유형 ID REVIEWED-CLIENT): 제출용 판정은 검수 판정을 따르고, 검수되지 않은 판정은 건수로 공개한다.
- 검수 판정이 있는 행은 제출용 보고서에 검수 판정으로 싣고, 판정 개수·ISMS-P 요약·블록별 가장 높은 판정도 그 판정으로 계산한다.
- '동의' 검수(expected_status 없음)는 검수 뒤 도구 판정이 바뀌지 않았을 때만 검수로 센다(바뀌었으면 검수 전).
- '점검 안 함'(2026-12-26 사용자 지시 D — 전에는 수동 규칙의 확인필요만)과 블록 없는 해당없음(규칙 자체가 적용되지 않음)은 검수 전 건수에서 뺀다.
- 검수 전 판정이 남아 있으면 머리말이 상태에 맞게 바뀌고 '검수 전 도구 판정 N건'과 상태별 내역을 싣는다. 모두 검수했으면 기존 머리말 그대로.
- 판정이 바뀐 행의 제출용 사유: 지적 계열(위반·미흡·확인필요)끼리 바뀌면 고정 문장 + 도구 사유, 지적 → 적합·해당없음은 고정 문장만(도구 사유·질의
  빼기), 적합·해당없음 → 지적은 고정 문장만 + 내부 보고서에 '제출용 사유 보완 필요'. 검수 메모는 제출용에 쓰지 않는다.
- 내부 보고서는 도구 판정을 그대로 두고, 검수 기록이 있을 때만 검수 반영 개수·ISMS-P 검수 반영 상태를 덧붙인다. 검수 기록이 없으면 지금과 같다.
- 보고서만 바뀐다: finding·result_hash·findings API 는 그대로.
"""
from __future__ import annotations

import csv
import io
import re

import pytest

from report_screens import SCREENS, section

LABELS = {"violation": "위반", "deficient": "미흡", "needs_review": "확인필요", "conforming": "적합", "not_applicable": "해당없음"}
ISSUE = ("violation", "deficient", "needs_review")
FULL_SCOPE = ("본 결과는 자동 점검 도구의 결과를 컨설턴트가 검토하여 작성한 것으로, 동의서에 적힌 내용만 점검했으며 실제 운영은 점검하지 않았습니다. "
              "실제 개인정보 처리(수집·제공·위탁·광고 전송 등)가 동의서에 적힌 내용과 같은지는 따로 확인해야 합니다.")
PARTIAL_HEAD = "본 결과는 자동 점검 도구의 결과에 컨설턴트 검토를 반영한 것으로, 검수 전 도구 판정 {n}건이 포함되어 있습니다."
NONE_HEAD = "본 결과는 자동 점검 도구의 결과로, 컨설턴트 검토 전입니다(검수 전 도구 판정 {n}건)."
SCOPE_TAIL = "동의서에 적힌 내용만 점검했으며 실제 운영은 점검하지 않았습니다."


def excluded(finding: dict) -> bool:
    return bool(finding["not_checked"]) or (finding["status"] == "not_applicable" and not finding.get("consent_block_id"))


def run(screen: str, plan, stale=None) -> dict:
    """화면을 분석하고 plan(findings) → [(rule_id, block_id, expected_status|None)] 대로 검수를 기록한 뒤 보고서를 받는다.
    stale(findings) → (rule_id, block_id): 그 검수의 tool_status 를 다른 값으로 바꿔 '검수 뒤 도구 판정이 바뀐' 상태를 만든다."""
    from fastapi.testclient import TestClient

    from app import main
    from app.database import SessionLocal
    from app.models import domain as m
    from app.services import ocr_provider
    from test_api_e2e import ScreenOcr, analyse

    provider = ScreenOcr()
    ocr_provider.set_provider(provider)
    try:
        with TestClient(main.app, base_url="http://127.0.0.1", raise_server_exceptions=False) as client:
            _, analysis_id = analyse(client, provider, [SCREENS[screen]()])
            base = f"/api/v1/analyses/{analysis_id}"
            before = {"hash": client.get(base).json()["result_hash"], "findings": client.get(f"{base}/findings", params={"limit": 500}).json()["data"]}
            for rule_id, block_id, expected in plan(before["findings"]):
                response = client.put(f"{base}/reviews", json={"rule_id": rule_id, "consent_block_id": block_id, "expected_status": expected, "note": "내부 메모: 도구 오탐"})
                assert response.status_code == 200, response.text
            if stale:
                key = stale(before["findings"])
                with SessionLocal() as session:
                    row = next(r for r in session.query(m.Review).filter_by(analysis_id=analysis_id) if (r.rule_id, r.consent_block_id) == key)
                    row.tool_status = "violation" if row.tool_status != "violation" else "conforming"
                    session.commit()

            def rows(params):
                response = client.get(f"{base}/report", params={"format": "csv", **params})
                assert response.status_code == 200, response.text
                return list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))

            return {"findings": before["findings"], "hash_before": before["hash"], "hash_after": client.get(base).json()["result_hash"],
                    "findings_after": client.get(f"{base}/findings", params={"limit": 500}).json()["data"],
                    "internal_html": client.get(f"{base}/report").text, "client_html": client.get(f"{base}/report", params={"audience": "client"}).text,
                    "internal_csv": rows({}), "client_csv": rows({"audience": "client"})}
    finally:
        ocr_provider.set_provider(None)


def find(findings: list[dict], rule_id: str, status: str) -> dict:
    return next(f for f in findings if f["rule_id"] == rule_id and f["status"] == status and f.get("consent_block_id"))


def client_row(data: dict, rule_id: str, block_label_prefix: str = "블록") -> dict:
    return next(row for row in data["client_csv"] if row["규칙ID"] == rule_id and row["블록"].startswith(block_label_prefix))


def issue_headings(html: str) -> list[str]:
    return re.findall(r"<h3><span class=\"s [a-z_]+\">.*?</h3>", section(html, "<h2>4.", "<h2>5."), re.S)


def counts_row(html: str) -> list[int]:
    part = section(html, "<h2>2.", "<h3>동의 블록</h3>")
    return [int(value) for value in re.findall(r"<td>(\d+)</td>", re.search(r"<tbody><tr>(.*?)</tr>", part, re.S).group(1))]


@pytest.mark.parametrize("screen", ["standard", "survey"])
def test_REVIEWED_CLIENT_override_to_conforming(screen):
    """REV-01 지적 → 적합: 제출용 지적에서 빠지고 개수·ISMS-P 가 검수 판정을 따른다. 도구 사유·메모는 제출용에 나오지 않는다. 내부용은 둘 다."""
    data = run(screen, lambda fs: [(f["rule_id"], f["consent_block_id"], "conforming") for f in fs if f["status"] in ("violation", "deficient") and f.get("consent_block_id")])
    tool_issues = [f for f in data["findings"] if f["status"] in ("violation", "deficient")]
    assert tool_issues
    client = data["client_html"]
    assert "위반·미흡으로 판정된 사항이 없습니다." in client
    assert 'class="s deficient"' not in section(client, "<h2>3.", "<h2>4.") and 'class="s violation"' not in section(client, "<h2>3.", "<h2>4.")
    assert counts_row(client)[:2] == [0, 0]
    for finding in tool_issues:
        assert finding["reason"].split(".")[0] not in client
        row = next(row for row in data["client_csv"] if row["규칙ID"] == finding["rule_id"] and row["판정"] == "적합" and row["사유"].startswith("컨설턴트 검토 결과 적합으로"))
        assert row["사유"] == "컨설턴트 검토 결과 적합으로 판정했습니다." and row["충족 조건"] == "" and row["확인할 내용"] == ""
    assert "내부 메모" not in client and "내부 메모" not in str(data["client_csv"])
    # 내부용: 도구 판정 그대로(지적 사항·4-1) + 검수 반영 개수 줄
    internal = data["internal_html"]
    assert all(f["rule_id"] in section(internal, "<h2>4.", "<h2>5.") for f in tool_issues)
    assert "4-1. 검수 판정이 도구 판정과 다른 항목" in internal and "검수 반영" in internal


def test_REVIEWED_CLIENT_issue_to_issue_keeps_tool_reason():
    """REV-02 확인필요 → 미흡: 지적 사항으로 옮겨지고 질의서에서 빠진다. 사유는 고정 문장 + 도구 사유."""
    def plan(fs):
        target = find(fs, "CMN-02-02", "needs_review")
        assert not target["not_checked"]
        return [("CMN-02-02", target["consent_block_id"], "deficient")]
    data = run("two_consents", plan)
    client = data["client_html"]
    heading = next(h for h in issue_headings(client) if "CMN-02-02" in h)
    assert 'class="s deficient"' in heading
    left = re.search(r'<tr data-rule="CMN-02-02" data-blocks="([^"]*)">', section(client, "<h2>5.", "<footer>"))
    assert left and left.group(1) == "2"   # 다른 블록의 확인필요는 남는다
    row = client_row(data, "CMN-02-02")
    assert row["판정"] == "미흡" and row["사유"].startswith("컨설턴트 검토 결과 미흡으로 판정했습니다. ") and len(row["사유"]) > len("컨설턴트 검토 결과 미흡으로 판정했습니다. ")


def test_REVIEWED_CLIENT_conforming_to_issue_needs_reason():
    """REV-03 적합 → 미흡: 제출용 사유는 고정 문장만, 내부 보고서에 '제출용 사유 보완 필요'."""
    def plan(fs):
        target = find(fs, "CMN-05-01", "conforming")
        return [("CMN-05-01", target["consent_block_id"], "deficient")]
    data = run("standard", plan)
    row = client_row(data, "CMN-05-01")
    assert row["판정"] == "미흡" and row["사유"] == "컨설턴트 검토 결과 미흡으로 판정했습니다."
    assert any("CMN-05-01" in h for h in issue_headings(data["client_html"]))
    assert "제출용 사유 보완 필요" in data["internal_html"] and "제출용 사유 보완 필요" not in data["client_html"]


def test_REVIEWED_CLIENT_partial_review_discloses_count():
    """REV-04 일부 검수: 머리말·요약에 검수 전 건수와 상태별 내역, 지적 제목·CSV·ISMS-P 에 검수 전 표시."""
    def plan(fs):
        return [(f["rule_id"], f["consent_block_id"], None) for f in fs if f["status"] == "deficient" and f["rule_id"] in ("C3-01", "C3-02")]
    data = run("standard", plan)
    reviewed = {(f["rule_id"], f["consent_block_id"]) for f in data["findings"] if f["status"] == "deficient" and f["rule_id"] in ("C3-01", "C3-02")}
    pending = [f for f in data["findings"] if not excluded(f) and (f["rule_id"], f.get("consent_block_id")) not in reviewed]
    client = data["client_html"]
    assert PARTIAL_HEAD.format(n=len(pending)) in client and SCOPE_TAIL in client and FULL_SCOPE not in client
    breakdown = " · ".join(f"{LABELS[s]} {sum(1 for f in pending if f['status'] == s)}" for s in LABELS)
    assert f"검수 전 도구 판정 {len(pending)}건 포함 — {breakdown}." in client
    for heading in issue_headings(client):
        assert ("검수 전" in heading) == (not any(rule in heading for rule in ("C3-01", "C3-02"))), heading
    assert "검수 전 판정 포함" in section(client, "<h2>3.", "<h2>4.")
    marks = {(row["규칙ID"], row["판정"]): row["검수"] for row in data["client_csv"] if row["규칙ID"] in ("C3-01", "C3-02", "CMN-04-01")}
    assert marks[("C3-01", "미흡")] == "검수 완료" and marks[("CMN-04-01", "미흡")] == "검수 전"


def test_REVIEWED_CLIENT_all_reviewed_keeps_header():
    """REV-05·REV-08 점검 안 함·블록 없는 해당없음을 빼고 모두 동의 검수: 기존 머리말 그대로, 검수 전 표시 없음."""
    data = run("standard", lambda fs: [(f["rule_id"], f.get("consent_block_id"), None) for f in fs if not excluded(f)])
    client = data["client_html"]
    assert FULL_SCOPE in client and "검수 전" not in client
    assert {row["검수"] for row in data["client_csv"] if row["판정"] not in ("안내", "구간")} == {"검수 완료"}


def test_REVIEWED_CLIENT_no_review_header():
    """REV-06 검수 0건: '컨설턴트 검토 전' 머리말과 검수 전 건수(점검 안 함·블록 없는 해당없음 제외)."""
    data = run("standard", lambda fs: [])
    pending = [f for f in data["findings"] if not excluded(f)]
    client = data["client_html"]
    assert NONE_HEAD.format(n=len(pending)) in client and SCOPE_TAIL in client and FULL_SCOPE not in client
    assert "컨설턴트가 검토하여 작성" not in client
    assert data["client_csv"][0]["판정"] == "안내" and NONE_HEAD.format(n=len(pending)) in data["client_csv"][0]["사유"]


def test_REVIEWED_CLIENT_stale_agreement_counts_as_pending():
    """REV-07 '동의' 검수 뒤 도구 판정이 바뀌었으면 검수 전으로 센다(판정은 도구 판정)."""
    def plan(fs):
        return [(f["rule_id"], f.get("consent_block_id"), None) for f in fs if not excluded(f)]
    data = run("standard", plan, stale=lambda fs: ("CMN-04-01", find(fs, "CMN-04-01", "deficient")["consent_block_id"]))
    assert PARTIAL_HEAD.format(n=1) in data["client_html"]
    row = client_row(data, "CMN-04-01")
    assert row["검수"] == "검수 전" and row["판정"] == "미흡"


def test_REVIEWED_CLIENT_report_only():
    """보고서만 바뀐다: finding·result_hash·findings API 는 검수 기록 전후로 같다. 검수 기록이 없으면 내부 보고서에 검수 반영 줄이 없다."""
    data = run("standard", lambda fs: [(f["rule_id"], f["consent_block_id"], "conforming") for f in fs if f["status"] == "deficient"])
    assert data["hash_before"] == data["hash_after"]
    assert [(f["rule_id"], f["status"], f["reason"]) for f in data["findings"]] == [(f["rule_id"], f["status"], f["reason"]) for f in data["findings_after"]]
    plain = run("standard", lambda fs: [])
    assert "검수 반영" not in plain["internal_html"] and "제출용 사유 보완 필요" not in plain["internal_html"]
