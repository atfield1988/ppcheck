"""시범 적용에 필요한 보고서 표시(2026-12-24 사용자 지시 묶음 9 C-1·2·3·6, 감사 IA-08·60·155·67·109). OCR 없음.

원리:
- DRAFT-MARK: 카탈로그가 법무·CPO 승인 전이면 제출용 첫머리에 초안이라고 적는다. 승인 상태는 카탈로그의 상태 값에서만 읽고, 승인되었다고 적힌 값이 아니면 모두 승인 전이다.
- INTERNAL-MARK: 내부용 보고서에는 '내부 검토용'이라고 적는다.
- UNCOMPARED: 비교할 내용이 없어 비교하지 않은 적합은 그 수를 따로 적는다. 판정과 집계는 바꾸지 않는다.
- MAPPING-OF-ANALYSIS: 보고서에는 그 분석의 매핑 버전을 적고, 지금 버전과 다르면 알린다.
- SCOPE-CHAPTERS: 제출용에 ISMS-P 1·2장은 점검 범위가 아니라고 적는다.
"""
from __future__ import annotations

import csv
import io
import re

import pytest

from app import config
from app.database import SessionLocal
from app.models import domain as m
from html_maker import consent
from screens import standard_screen
from test_api_e2e import analyse, client, ocr  # noqa: F401 (fixture)

DRAFT = "초안: 이 결과는 법무·CPO 승인 전 기준으로 작성되었습니다. 확정된 점검 결과로 사용할 수 없습니다."


class Reports:
    def __init__(self, client, analysis_id: str) -> None:  # noqa: F811
        self.client, self.base, self.id = client, f"/api/v1/analyses/{analysis_id}", analysis_id

    def html(self, audience: str = "internal") -> str:
        return self.client.get(f"{self.base}/report", params={"audience": audience}).text

    def rows(self, audience: str = "internal") -> list[dict]:
        body = self.client.get(f"{self.base}/report", params={"audience": audience, "format": "csv"}).content.decode("utf-8-sig")
        return list(csv.DictReader(io.StringIO(body)))

    def findings(self) -> list[dict]:
        return self.client.get(f"{self.base}/findings", params={"limit": 500}).json()["data"]


@pytest.fixture()
def made(client, ocr):  # noqa: F811
    return lambda *screens: Reports(client, analyse(client, ocr, list(screens) or [standard_screen()])[1])


def visible(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.split("<body>", 1)[1])).strip()


def set_status(monkeypatch, status: str) -> None:
    monkeypatch.setattr(config, "catalog", (lambda value: lambda: value)({**config.catalog(), "status": status}))


# ---- DRAFT-MARK --------------------------------------------------------------------------------------------

def test_DRAFT_MARK_comes_first_in_the_client_report(made):
    reports = made()
    html = reports.html("client")
    assert visible(html).startswith(DRAFT) and html.count(DRAFT) == 1
    assert reports.rows("client")[0]["판정"] == "안내" and reports.rows("client")[0]["사유"].startswith(DRAFT)
    assert DRAFT not in reports.html() and "승인 전" in reports.html()   # 내부용은 카탈로그 상태를 그대로 적는다


@pytest.mark.parametrize("status", ["", "초안", "법무 검토 중", "법무·CPO 승인 완료 전", "법무 승인 완료, CPO 승인 대기", "운영판정 가능"])
def test_DRAFT_MARK_stays_unless_the_status_says_approved(made, monkeypatch, status):
    reports = made()
    set_status(monkeypatch, status)
    assert DRAFT in reports.html("client") and DRAFT in reports.rows("client")[0]["사유"]


def test_DRAFT_MARK_is_gone_after_approval(made, monkeypatch):
    reports = made()
    set_status(monkeypatch, "법무·CPO 승인 완료")
    assert "초안" not in visible(reports.html("client")) and "초안" not in str(reports.rows("client"))


def test_DRAFT_MARK_old_analysis_made_before_the_approved_catalog(made, monkeypatch):
    """승인된 카탈로그가 들어온 뒤에도, 그 전의 카탈로그로 만든 분석은 승인 전 기준으로 만든 것이다."""
    reports = made()
    with SessionLocal() as session:
        session.get(m.Analysis, reports.id).rule_version = "1.0.0"
        session.commit()
    set_status(monkeypatch, "법무·CPO 승인 완료")
    assert DRAFT in reports.html("client")


# ---- INTERNAL-MARK -----------------------------------------------------------------------------------------

def test_INTERNAL_MARK_only_on_internal_reports(made):
    reports = made()
    assert "내부 검토용" in visible(reports.html())[:80] and "내부 검토용" in reports.html().split("</title>")[0]
    assert reports.rows()[0]["판정"] == "안내" and "내부 검토용" in reports.rows()[0]["사유"]
    assert "내부 검토용" not in reports.html("client") and "내부 검토용" not in str(reports.rows("client"))


# ---- UNCOMPARED --------------------------------------------------------------------------------------------

NOTHING_IMPORTANT = consent("[선택] 관람 후기 정보 수집·이용 동의", "수집 목적: 관람 후기 정리", "수집 항목: 관람 일자, 좌석 번호")
MARKETING_ONLY = consent("[선택] 개인정보 마케팅 활용 동의", "수집 목적: 신상품 홍보", "수집 항목: 이름, 구매 이력", "보유 및 이용 기간: 회원 탈퇴 시까지")


def uncompared(findings: list[dict]) -> list[str]:
    return [item["rule_id"] for item in findings if item["status"] == "conforming" and ("비교할 중요 내용(" in item["reason"] or "매체별 선택 여부를 볼 수 없습니다" in item["reason"])]


@pytest.mark.parametrize("name, screens, rules", [
    ("중요한 내용이 없는 동의", [NOTHING_IMPORTANT], {"CMN-03-02"}),
    ("매체를 적지 않은 마케팅 활용 동의", [MARKETING_ONLY], {"C5-03"}),
    ("두 가지가 함께", [NOTHING_IMPORTANT, MARKETING_ONLY], {"CMN-03-02", "C5-03"}),
])
@pytest.mark.parametrize("audience", ["internal", "client"])
def test_UNCOMPARED_count_is_written_apart(made, name, screens, rules, audience):
    reports = made(*screens)
    found = uncompared(reports.findings())
    assert set(found) == rules
    text = visible(reports.html(audience))
    assert f"비교하지 않은 적합 {len(found)}건" in text and all(rule in text.split("비교하지 않은 적합", 1)[1][:200] for rule in rules)
    counted = sum(1 for item in reports.findings() if item["status"] == "conforming")
    assert re.search(rf"적합 해당없음 (?:현장 확인 )?\d+ \d+ \d+ {counted} ", text)   # 집계는 그대로


def test_UNCOMPARED_nothing_to_say_when_everything_was_compared(made):
    reports = made()
    assert uncompared(reports.findings()) == []
    assert "비교하지 않은 적합" not in reports.html() + reports.html("client")


def test_UNCOMPARED_changed_by_the_reviewer_is_not_counted_for_the_client(made):
    reports = made(NOTHING_IMPORTANT)
    finding = next(item for item in reports.findings() if item["rule_id"] == "CMN-03-02")
    body = {"rule_id": "CMN-03-02", "consent_block_id": finding["consent_block_id"], "expected_status": "deficient"}
    assert reports.client.put(f"{reports.base}/reviews", json=body).status_code == 200
    assert "비교하지 않은 적합" not in reports.html("client") and "비교하지 않은 적합 1건" in visible(reports.html())   # 내부용은 도구 판정 그대로


# ---- MAPPING-OF-ANALYSIS -----------------------------------------------------------------------------------

def set_mapping(analysis_id: str, version: str | None) -> None:
    with SessionLocal() as session:
        session.get(m.Analysis, analysis_id).mapping_version = version
        session.commit()


@pytest.mark.parametrize("version, shown", [("1.0.0", "1.0.0"), ("1.7.0", "1.7.0"), (None, "기록 없음")])
def test_MAPPING_OF_ANALYSIS_old_version_is_written_and_told(made, version, shown):
    reports = made()
    set_mapping(reports.id, version)
    text = visible(reports.html())
    assert f"규칙과 항목의 연결은 매핑 {shown}" in text and f"매핑 {config.MAPPING_VERSION} 기준" not in text
    assert "지금 도구의 매핑" in text and config.MAPPING_VERSION in text.split("지금 도구의 매핑", 1)[1][:40]
    assert all(row["ISMS-P 매핑 버전"].startswith(shown) for row in reports.rows() if row["규칙ID"].startswith("CMN-"))
    told = visible(reports.html("client"))
    assert f"규칙과 항목의 연결은 매핑 {shown}" in told and f"매핑 {config.MAPPING_VERSION} 기준" not in told


def test_MAPPING_OF_ANALYSIS_same_version_is_unchanged(made):
    reports = made()
    text = visible(reports.html())
    assert f"규칙과 항목의 연결은 매핑 {config.MAPPING_VERSION} 기준" in text and "지금 도구의 매핑" not in text
    assert all(row["ISMS-P 매핑 버전"].startswith(f"{config.MAPPING_VERSION} / ") for row in reports.rows() if row["규칙ID"].startswith("CMN-"))


# ---- SCOPE-CHAPTERS ----------------------------------------------------------------------------------------

def test_SCOPE_CHAPTERS_sentence_in_the_client_report(made):
    reports = made()
    sentence = "ISMS-P 1·2장(관리체계 수립 및 운영, 보호대책 요구사항)은 점검 범위가 아닙니다."
    assert sentence in reports.html("client") and any(sentence in row["사유"] for row in reports.rows("client"))


# ---- 화면(정적 확인 — 실제 화면은 브라우저로 본다) -------------------------------------------------------------

def test_TOOL_VERDICT_COUNTS_are_labelled_on_the_screen(repo_root):
    parts = repo_root / "frontend" / "src" / "components"
    table, panel = ((parts / name).read_text(encoding="utf-8") for name in ("audit/IsmsMatrixTable.tsx", "project/ProjectPanel.tsx"))
    assert table.count("도구 판정 기준") >= 3 and "도구 판정 기준" in panel
