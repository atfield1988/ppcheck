"""동의 수단 입력의 저장·이력·API(2026-12-26 사용자 지시 C, API 0.4.26). OCR 없음. 판정 기준은 tests/test_consent_input.py.

원리(CONSENT-INPUT): 입력은 캡처를 올릴 때 장마다, 결과 화면에서 동의마다 받는다. 동의의 입력을 바꾸면 규칙만 다시 평가하고 무엇이 바뀌었는지 알리며 이력에 남긴다.
모두 모름이면 입력이 없던 때와 result_hash 까지 같다.
"""
from __future__ import annotations

import re
import sqlite3

import pytest
from sqlalchemy import create_engine, select

from app.database import Base, SessionLocal, migrate_database
from app.models import domain as m
from pilot_screens import draw
from test_agree_button import BODY
from test_api_e2e import MISSING, PROJECT, VERSIONS, all_pages, client, ocr, upload  # noqa: F401 (fixture)
from test_consent_input import NEWS, SURVEY, TERMS, two

MEANS, STATE = "CMN-05-01", "CMN-05-02"
UNKNOWN = {"consent_control": "unknown", "initial_state": "unknown"}


def send(client, project: str, data: bytes, order: int = 0, **given):  # noqa: F811
    return client.post(f"/api/v1/projects/{project}/assets", files={"file": ("capture.png", data, "image/png")}, data={"sort_order": str(order), **given})


class Case:
    """합성 화면들을 올려 분석한다. given: 장마다의 입력."""

    def __init__(self, client, ocr, *screens, given=()) -> None:  # noqa: F811
        self.client = client
        self.project = client.post("/api/v1/projects", json=PROJECT).json()["id"]
        given = list(given) + [{}] * (len(screens) - len(given))
        for order, (screen, values) in enumerate(zip(screens, given)):
            response = send(client, self.project, ocr.register(screen), order, **values)
            assert response.status_code == 201, response.text
        self.id = client.post(f"/api/v1/projects/{self.project}/analyses", json=VERSIONS).json()["id"]
        self.base = f"/api/v1/analyses/{self.id}"
        assert self.analysis()["status"] in ("needs_review", "completed"), self.analysis()

    def analysis(self) -> dict:
        return self.client.get(self.base).json()

    def blocks(self) -> list[dict]:
        return self.client.get(f"{self.base}/consent-blocks").json()

    def put(self, block: int, **body):
        return self.client.put(f"{self.base}/consent-blocks/{self.blocks()[block]['id']}/consent-input", json=body)

    def status(self, rule: str) -> list[str]:
        ids = [block["id"] for block in self.blocks()]
        found = {item["consent_block_id"]: item["status"] for item in all_pages(self.client, f"{self.base}/findings") if item["rule_id"] == rule}
        return [found.get(block_id) for block_id in ids]

    def findings(self) -> list[dict]:
        return [{key: value for key, value in item.items() if key != "id"} for item in all_pages(self.client, f"{self.base}/findings")]

    def report(self, **params) -> str:
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", self.client.get(f"{self.base}/report", params={"format": "html", **params}).text))


# ----- 캡처 입력 ----------------------------------------------------------------------------------
def test_CONSENT_INPUT_is_kept_with_the_capture_and_copied_to_the_analysis(client, ocr):  # noqa: F811
    case = Case(client, ocr, two(None, None), given=[{"consent_control": "present", "initial_state": "on"}])
    asset, = client.get(f"/api/v1/projects/{case.project}/assets").json()
    page, = case.analysis()["pages"]
    for item in (asset, page):
        assert (item["consent_control"], item["initial_state"], item["capture_state"]) == ("present", "on", "unknown")
    assert case.status(MEANS) == ["conforming"] * 2 and case.status(STATE) == ["violation"] * 2


def test_CONSENT_INPUT_defaults_to_unknown(client, ocr):  # noqa: F811
    case = Case(client, ocr, two(None, None))
    asset, = client.get(f"/api/v1/projects/{case.project}/assets").json()
    page, = case.analysis()["pages"]
    assert {key: asset[key] for key in UNKNOWN} == {key: page[key] for key in UNKNOWN} == UNKNOWN
    assert [(block["consent_control"], block["initial_state"], block["takes_consent_input"]) for block in case.blocks()] == [(None, None, True)] * 2


@pytest.mark.parametrize("given", [{"consent_control": "maybe"}, {"initial_state": "half"}, {"initial_state": "on"}, {"consent_control": "absent", "initial_state": "off"}, {"consent_control": "unknown", "initial_state": "as_shown"}])
def test_CONSENT_INPUT_refuses_values_that_do_not_fit(client, ocr, given):  # noqa: F811
    """처음 상태는 체크박스가 '있음'일 때만 적는다."""
    project = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    assert send(client, project, ocr.register(two(None, None)), **given).status_code == 422
    assert client.get(f"/api/v1/projects/{project}/assets").json() == []


@pytest.mark.parametrize("boxes", [(None, None), ("checked", "unchecked"), ("checked", "checked")])
def test_CONSENT_INPUT_all_unknown_leaves_the_result_as_before(client, ocr, boxes):  # noqa: F811
    plain, unknown = Case(client, ocr, two(*boxes)), Case(client, ocr, two(*boxes), given=[UNKNOWN])
    assert plain.analysis()["result_hash"] == unknown.analysis()["result_hash"] and plain.status(MEANS) == unknown.status(MEANS)
    with SessionLocal() as session:   # 모름은 결과에 적지 않는다 — 입력 칸이 생기기 전의 분석과 같다
        assert not set(session.get(m.Analysis, unknown.id).pages[0]) & set(UNKNOWN)
        assert not any("consent_input" in row.data for row in session.scalars(select(m.ConsentBlock).where(m.ConsentBlock.analysis_id == unknown.id)))
    given = Case(client, ocr, two(*boxes), given=[{"consent_control": "present"}])
    assert given.analysis()["result_hash"] != plain.analysis()["result_hash"]


# ----- 동의 입력 ----------------------------------------------------------------------------------
def test_CONSENT_INPUT_of_one_consent_reruns_the_rules_and_is_kept(client, ocr):  # noqa: F811
    case = Case(client, ocr, two(None, None), given=[{"consent_control": "present", "initial_state": "off"}])
    before, blocks = case.findings(), case.blocks()
    response = case.put(1, consent_control="absent")
    assert response.status_code == 200, response.text
    assert case.status(MEANS) == ["conforming", "deficient"] and case.status(STATE) == ["conforming", None]
    changed = {(item["rule_id"], item["consent_block_id"]): (item["before"], item["after"]) for item in response.json()["changes"]["findings"]}
    assert changed[MEANS, blocks[1]["id"]] == ("conforming", "deficient") and {block for _, block in changed} <= {blocks[1]["id"], None}
    assert [(block["consent_control"], block["initial_state"]) for block in case.blocks()] == [(None, None), ("absent", "unknown")]
    assert case.put(1, consent_control=None).status_code == 200   # 캡처 입력을 다시 따른다
    assert case.findings() == before and case.blocks()[1]["consent_control"] is None
    with SessionLocal() as session:
        rows = session.scalars(select(m.Correction).where(m.Correction.analysis_id == case.id)).all()
        rows.sort(key=lambda row: row.patch["consent_control"] is None)
        assert [row.patch for row in rows] == [{"consent_control": "absent", "initial_state": "unknown"}, {"consent_control": None, "initial_state": None}]
        assert [row.previous for row in rows] == [{"consent_control": None, "initial_state": None}, {"consent_control": "absent", "initial_state": "unknown"}]
        assert {row.consent_block_id for row in rows} == {blocks[1]["id"]}


def test_CONSENT_INPUT_of_one_consent_can_be_undone_exactly(client, ocr):  # noqa: F811
    case = Case(client, ocr, two("checked", "unchecked"))
    before = case.analysis()["result_hash"], case.findings()
    assert case.put(0, consent_control="present", initial_state="on").status_code == 200 and case.status(STATE) == ["violation", "conforming"]
    assert case.analysis()["result_hash"] != before[0]
    assert case.put(0, consent_control=None).status_code == 200 and (case.analysis()["result_hash"], case.findings()) == before


def test_CONSENT_INPUT_stays_when_something_else_is_corrected(client, ocr):  # noqa: F811
    case = Case(client, ocr, two(None, None))
    case.put(0, consent_control="absent")
    region = next(item for item in all_pages(client, f"{case.base}/regions") if item["text"] == BODY[1])
    response = client.post(f"{case.base}/corrections", json={"region_id": region["id"], "patch": {"text": "수집 목적: 산책 경로 안내"}, "rerun_rules": True})
    assert response.status_code == 202 and case.status(MEANS) == ["deficient", "needs_review"]
    changed = next(item for item in all_pages(client, f"{case.base}/regions") if item["id"] == region["id"])
    assert changed["corrected"] and [item["corrected"] for item in all_pages(client, f"{case.base}/regions")].count(True) == 1   # 입력은 글자를 고친 것이 아니다


@pytest.mark.parametrize("body", [{"consent_control": "maybe"}, {"consent_control": "absent", "initial_state": "on"}, {"consent_control": None, "initial_state": "off"}, {"initial_state": "on"}, {"consent_control": "present", "extra": 1}])
def test_CONSENT_INPUT_of_one_consent_is_checked(client, ocr, body):  # noqa: F811
    case = Case(client, ocr, two(None, None))
    assert case.put(0, **body).status_code == 422 and case.blocks()[0]["consent_control"] is None


def test_CONSENT_INPUT_is_refused_where_consent_means_are_not_checked(client, ocr):  # noqa: F811
    rows = [(TERMS[0], {"box": "unchecked"}), *TERMS[1:], (SURVEY[0], {"line": True, "gap": 20}), *SURVEY[1:]]
    case = Case(client, ocr, draw(rows))
    flags = [block["takes_consent_input"] for block in case.blocks()]
    assert flags.count(True) == 1 and flags.count(False) >= 1
    before = case.analysis()["result_hash"]
    response = case.put(flags.index(False), consent_control="absent")
    assert response.status_code == 409 and response.json()["title"] == "consent_input_not_used" and response.json()["detail"]
    assert case.analysis()["result_hash"] == before
    assert client.put(f"{case.base}/consent-blocks/{MISSING}/consent-input", json={"consent_control": "absent"}).status_code == 404


# ----- 보고서 -------------------------------------------------------------------------------------
def test_CONSENT_INPUT_is_written_in_the_internal_report(client, ocr):  # noqa: F811
    case = Case(client, ocr, two(None, None), given=[{"consent_control": "present", "initial_state": "off"}])
    case.put(1, consent_control="absent")
    internal, handed = case.report(), case.report(audience="client")
    assert "동의 체크박스 입력 1장 있음(처음 꺼짐) · 블록 2 없음" in internal and "사람의 수정 0건" in internal
    assert "사용자 입력" in internal and "사용자 입력" not in handed and "점검자가 확인함" in handed
    assert "동의 체크박스 입력 모두 모름" in Case(client, ocr, two(None, None)).report()


# ----- DB 칸 --------------------------------------------------------------------------------------
def test_CONSENT_INPUT_columns_are_added_once_to_an_old_database(tmp_path):
    db, backups = tmp_path / "app.db", tmp_path / "backups"
    engine = create_engine(f"sqlite:///{db.as_posix()}")
    Base.metadata.create_all(engine)
    engine.dispose()
    added = {"assets": ["consent_control", "initial_state"], "consent_blocks": ["consent_control", "initial_state"], "corrections": ["consent_block_id"]}
    connection = sqlite3.connect(db)
    for table, names in added.items():
        for name in names:
            connection.execute(f"ALTER TABLE {table} DROP COLUMN {name}")
    connection.execute("INSERT INTO projects (id, name, service_name, document_type, actor_role, age_group, created_at) VALUES ('p1', 'n', 's', 'auto', 'unknown', 'unknown', '2026-01-01')")
    connection.execute("INSERT INTO assets (id, project_id, filename, stored_name, sha256, mime_type, sort_order, width, height, created_at) VALUES ('a0', 'p1', 'a.png', 'a0.png', ?, 'image/png', 0, 10, 10, '2026-01-01')", ("0" * 64,))
    connection.commit()
    connection.close()
    backup = migrate_database(db, backups)
    assert backup is not None and len(backup.name) < 100   # 칸이 많아도 파일 이름이 길어지지 않는다
    connection = sqlite3.connect(db)
    try:
        for table, names in added.items():
            assert set(names) <= {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
        assert connection.execute("SELECT consent_control, initial_state FROM assets").fetchall() == [("unknown", "unknown")]
    finally:
        connection.close()
    assert migrate_database(db, backups) is None
