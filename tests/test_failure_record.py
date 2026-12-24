"""분석이 실패했을 때의 기록과 로그(2026-12-24 사용자 지시 묶음 10-4, 감사 IA-85·52).

원리:
- FAILURE-RECORD: 실패를 저장하다가 또 실패하면 새 세션에서 한 번 더 저장한다. 그래도 안 되면 예외를 내지 않고 끝내고, 다음에 시작할 때 중단된 분석으로 정리한다.
- LOG-NO-SCREEN-TEXT: DB 오류가 로그에 남아도 화면의 글자·검수 메모·프로젝트 이름은 찍히지 않는다.
"""
from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app import config, main
from app.database import SessionLocal, engine
from app.models import domain as m
from app.services import pipeline
from html_maker import consent
from screens import standard_screen
from test_api_e2e import PROJECT, VERSIONS, client, ocr, upload  # noqa: F401 (fixture)


def queued(client, data: bytes) -> str:  # noqa: F811
    project_id = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    assert upload(client, project_id, data).status_code == 201
    with SessionLocal() as session:
        row = m.Analysis(id=str(main.uuid4()), project_id=project_id, status="queued", pages=[], rule_version="x", pattern_version="x", threshold_version="x")
        session.add(row)
        session.commit()
    return row.id


def state(analysis_id: str) -> tuple[str, str | None]:
    with SessionLocal() as session:
        row = session.get(m.Analysis, analysis_id)
        return row.status, row.error_code


def break_saving(monkeypatch, step: str, times: int) -> list[int]:
    """실패를 저장하는 단계(step)를 처음 times 번 실패시킨다. 읽기 실패(KeyError)가 난 뒤부터 센다."""
    failed: list[int] = []
    armed: list[int] = []
    recognize = pipeline.get_provider().recognize

    def reading(image):
        armed.append(1)
        return recognize(image)   # 등록하지 않은 화면이라 KeyError

    monkeypatch.setattr(pipeline.get_provider(), "recognize", reading)
    real = getattr(Session, step)

    def broken(self, *args, **kwargs):
        if armed and len(failed) < times:
            failed.append(1)
            raise OperationalError("UPDATE analyses", {}, Exception("disk I/O error"))
        return real(self, *args, **kwargs)

    monkeypatch.setattr(Session, step, broken)
    return failed


@pytest.mark.parametrize("step", ["commit", "get", "rollback"])
def test_FAILURE_RECORD_is_saved_again_in_a_new_session(client, monkeypatch, step):  # noqa: F811
    analysis_id = queued(client, standard_screen().png())
    failed = break_saving(monkeypatch, step, 1)
    pipeline.run_full_analysis(analysis_id)
    assert len(failed) == 1 and state(analysis_id) == ("failed", "KeyError")


def test_FAILURE_RECORD_gives_up_quietly_and_the_next_start_cleans_up(client, monkeypatch):  # noqa: F811
    analysis_id = queued(client, standard_screen().png())
    with monkeypatch.context() as patch:
        failed = break_saving(patch, "commit", 2)
        pipeline.run_full_analysis(analysis_id)
    assert len(failed) == 2 and state(analysis_id) == ("running", None)
    with TestClient(main.app, base_url="http://127.0.0.1"):
        assert state(analysis_id) == ("failed", "interrupted")


def test_FAILURE_RECORD_ordinary_failure_is_unchanged(client):  # noqa: F811
    analysis_id = queued(client, standard_screen().png())
    pipeline.run_full_analysis(analysis_id)
    assert state(analysis_id) == ("failed", "KeyError")


# ---- LOG-NO-SCREEN-TEXT ------------------------------------------------------------------------------------

SECRET = "가온누리공방 7731"


@pytest.fixture()
def refuse_insert():
    """refuse_insert(표): 그 표에 새 행을 넣으면 DB 가 오류를 낸다. 오류에는 넣으려던 값이 딸려 온다."""
    made = []

    def block(table: str) -> None:
        with engine.begin() as connection:
            connection.exec_driver_sql(f"CREATE TRIGGER refuse_{table} BEFORE INSERT ON {table} BEGIN SELECT RAISE(ABORT, 'refused'); END")
        made.append(table)

    yield block
    with engine.begin() as connection:
        for table in made:
            connection.exec_driver_sql(f"DROP TRIGGER refuse_{table}")


def logged(caplog) -> str:
    return caplog.text + "".join(str(record.exc_info[1]) for record in caplog.records if record.exc_info)


@pytest.mark.parametrize("table", ["projects", "regions", "corrections", "reviews"])
def test_LOG_NO_SCREEN_TEXT_in_database_errors(client, ocr, refuse_insert, caplog, table):  # noqa: F811
    screen = ocr.register(consent(f"[선택] {SECRET} 소식 수집·이용 동의", f"수집 항목: {SECRET} 회원 이름"))
    with caplog.at_level(logging.DEBUG, logger="app"):
        if table == "projects":
            refuse_insert(table)
            assert client.post("/api/v1/projects", json={**PROJECT, "name": SECRET}).status_code == 500
        else:
            project_id = client.post("/api/v1/projects", json=PROJECT).json()["id"]
            upload(client, project_id, screen)
            if table == "regions":
                refuse_insert(table)
            analysis = client.post(f"/api/v1/projects/{project_id}/analyses", json=VERSIONS).json()
            base = f"/api/v1/analyses/{analysis['id']}"
            if table == "regions":
                assert client.get(base).json()["error_code"] == "IntegrityError"
            elif table == "corrections":
                refuse_insert(table)
                region = client.get(f"{base}/regions").json()["data"][0]
                assert client.post(f"{base}/corrections", json={"region_id": region["id"], "patch": {"text": f"{SECRET} 고침"}}).status_code == 500
            else:
                refuse_insert(table)
                finding = next(item for item in client.get(f"{base}/findings").json()["data"] if item["consent_block_id"])
                assert client.put(f"{base}/reviews", json={"rule_id": finding["rule_id"], "consent_block_id": finding["consent_block_id"], "note": f"{SECRET} 확인"}).status_code == 500
    text = logged(caplog).replace("\\\\", "\\")   # JSON 으로 저장하는 값은 \\uXXXX 로 찍힌다
    assert "refused" in text   # 오류 자체는 남는다
    assert SECRET not in text and SECRET.encode("unicode_escape").decode() not in text


def test_LOG_NO_SCREEN_TEXT_setting_is_on():
    assert engine.hide_parameters is True and config.DB_PATH.name == "app.db"
