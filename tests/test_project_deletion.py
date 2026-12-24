"""프로젝트 삭제(2026-12-24 사용자 지시 묶음 10-3, 감사 IA-23·10).

원리:
- DELETE-LEFTOVER: 파일 하나를 지우지 못해도 나머지는 지운다. 지울 파일은 DB 행을 지우는 저장에 함께 적어 두고, 지운 것만 기록에서 뺀다 —
  지우다가 도구가 꺼져도 다음에 시작할 때 이어서 지운다. 지우지 못한 수를 응답으로 알린다.
- RETRY-ONLY-NOTED: 시작할 때 다시 지우는 것은 이 기록에 있는 파일뿐이다. DB 에 없는 다른 파일은 개수만 알리고 그대로 둔다.
- DELETE-WHILE-ANALYSING: 분석 중인 프로젝트의 삭제는 409 와 이유다.
- ROW-GONE: 분석 도중 행이 없어져도 분석 작업이 예외를 다시 내지 않는다.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update

from app import config, main
from app.database import SessionLocal
from app.models import domain as m
from app.services import ocr_provider, pipeline
from html_maker import consent
from test_api_e2e import PROJECT, VERSIONS, client, ocr, upload  # noqa: F401 (fixture)

TITLES = ["[선택] 전시회 소식 수집·이용 동의", "[선택] 공방 체험 후기 수집·이용 동의", "[선택] 강좌 추천 수집·이용 동의"]


def make_project(client, ocr, html: bool = True) -> tuple[str, list[Path]]:  # noqa: F811
    """캡처 세 장과 양호 HTML 한 개가 있는 프로젝트. (id, 파일 경로들)"""
    project_id = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    paths = []
    for order, title in enumerate(TITLES):
        asset = upload(client, project_id, ocr.register(consent(title, "수집 목적: 후기 정리", "수집 항목: 이름", "보유 기간: 행사 종료일로부터 1개월")), order).json()
        paths.append(config.UPLOAD_DIR / asset["url"].rsplit("/", 1)[1])
    analysis_id = client.post(f"/api/v1/projects/{project_id}/analyses", json=VERSIONS).json()["id"]
    if html:
        made = client.post(f"/api/v1/analyses/{analysis_id}/html", json={"template_version": config.TEMPLATE_VERSION, "fields": {}})
        assert made.status_code == 201, made.text
        paths.append(config.GENERATED_DIR / f"{made.json()['id']}.html")
    assert all(path.is_file() for path in paths)
    return project_id, paths


@pytest.fixture()
def stuck(monkeypatch):
    """stuck.add(경로): 다른 프로그램이 연 것처럼 그 파일의 삭제를 실패시킨다. stuck.clear() 로 풀린다."""
    held: set[Path] = set()
    unlink = Path.unlink

    def guarded(self, missing_ok=False):
        if self in held:
            raise PermissionError(32, "The process cannot access the file because it is being used by another process")
        return unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", guarded)
    return held


def noted() -> list[str]:
    with SessionLocal() as session:
        return sorted(session.scalars(select(m.FileToDelete.stored_name)))


def restart() -> None:
    with TestClient(main.app, base_url="http://127.0.0.1"):
        pass


@pytest.mark.parametrize("which", [0, 1, 2, 3], ids=["첫 캡처", "가운데 캡처", "마지막 캡처", "양호 HTML"])
def test_DELETE_LEFTOVER_one_stuck_file_does_not_keep_the_others(client, ocr, stuck, which):  # noqa: F811
    project_id, paths = make_project(client, ocr)
    stuck.add(paths[which])
    response = client.delete(f"/api/v1/projects/{project_id}")
    assert response.status_code == 200 and response.json() == {"remaining_files": 1}
    assert [path.is_file() for path in paths] == [index == which for index in range(4)]
    assert client.get(f"/api/v1/projects/{project_id}/assets").status_code == 404 and noted() == [paths[which].name]
    restart()   # 아직 열려 있으면 기록이 남는다
    assert paths[which].is_file() and noted() == [paths[which].name]
    stuck.clear()
    restart()
    assert not paths[which].exists() and noted() == []


def test_DELETE_LEFTOVER_all_stuck(client, ocr, stuck):  # noqa: F811
    project_id, paths = make_project(client, ocr)
    stuck.update(paths)
    assert client.delete(f"/api/v1/projects/{project_id}").json() == {"remaining_files": 4}
    stuck.clear()
    restart()
    assert not any(path.exists() for path in paths) and noted() == []


def test_DELETE_LEFTOVER_nothing_stuck(client, ocr):  # noqa: F811
    project_id, paths = make_project(client, ocr)
    response = client.delete(f"/api/v1/projects/{project_id}")
    assert response.status_code == 204 and response.content == b"" and not any(path.exists() for path in paths) and noted() == []


def test_DELETE_LEFTOVER_stopped_halfway(client, ocr, monkeypatch):  # noqa: F811
    """DB 를 지운 뒤 파일을 지우다가 도구가 꺼져도 남은 파일을 안다."""
    project_id, paths = make_project(client, ocr)
    unlink = Path.unlink

    def stopped(self, missing_ok=False):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", stopped)
        with SessionLocal() as session, pytest.raises(KeyboardInterrupt):
            main.delete_project(project_id, session)
    assert Path.unlink is unlink and all(path.is_file() for path in paths) and noted() == sorted(path.name for path in paths)
    restart()
    assert not any(path.exists() for path in paths) and noted() == []


@pytest.mark.skipif(os.name != "nt", reason="열린 파일을 지울 수 없는 것은 Windows 의 성질이다")
def test_DELETE_LEFTOVER_file_really_open_in_windows(client, ocr):  # noqa: F811
    project_id, paths = make_project(client, ocr)
    with paths[1].open("rb"):
        assert client.delete(f"/api/v1/projects/{project_id}").json() == {"remaining_files": 1}
        assert [path.is_file() for path in paths] == [False, True, False, False]
    restart()
    assert not paths[1].exists()


@pytest.mark.parametrize("folder,name", [("UPLOAD_DIR", "0b0a7a1e-0000-4000-8000-000000000001.png"), ("GENERATED_DIR", "memo.html"), ("UPLOAD_DIR", "직접 넣은 그림.jpg")])
def test_RETRY_ONLY_NOTED_other_files_are_counted_not_deleted(client, ocr, stuck, caplog, folder, name):  # noqa: F811
    project_id, paths = make_project(client, ocr, html=False)
    stuck.add(paths[0])
    client.delete(f"/api/v1/projects/{project_id}")
    stuck.clear()
    other = getattr(config, folder) / name
    other.write_bytes(b"x")
    try:
        with caplog.at_level(logging.WARNING):
            restart()
        assert not paths[0].exists() and other.is_file()
        said = [record.getMessage() for record in caplog.records if "DB 기록이 없는 파일" in record.getMessage()]
        assert len(said) == 1 and "지우지 않" in said[0] and name not in said[0]
    finally:
        other.unlink()


def test_RETRY_ONLY_NOTED_files_in_use_are_not_unknown(client, ocr, caplog):  # noqa: F811
    _, paths = make_project(client, ocr)
    with caplog.at_level(logging.WARNING):
        restart()
    assert all(path.is_file() for path in paths) and not [record for record in caplog.records if "DB 기록이 없는 파일" in record.getMessage()]


@pytest.mark.parametrize("status", ["queued", "running"])
def test_DELETE_WHILE_ANALYSING_is_refused_with_a_reason(client, ocr, status):  # noqa: F811
    project_id, paths = make_project(client, ocr)

    def put(value: str) -> None:
        with SessionLocal() as session:
            session.execute(update(m.Analysis).where(m.Analysis.project_id == project_id).values(status=value))
            session.commit()

    put(status)
    response = client.delete(f"/api/v1/projects/{project_id}")
    assert response.status_code == 409 and response.json()["title"] == "analysis_running" and "분석이 끝난 뒤" in response.json()["detail"]
    assert all(path.is_file() for path in paths) and client.get(f"/api/v1/projects/{project_id}/assets").status_code == 200
    put("needs_review")
    assert client.delete(f"/api/v1/projects/{project_id}").status_code == 204


def remove_project(project_id: str) -> None:
    with SessionLocal() as session:
        session.execute(delete(m.Project).where(m.Project.id == project_id))
        session.commit()


def remove_analysis(project_id: str) -> None:
    with SessionLocal() as session:
        session.execute(delete(m.Analysis).where(m.Analysis.project_id == project_id))
        session.commit()


@pytest.mark.parametrize("remove", [remove_project, remove_analysis])
@pytest.mark.parametrize("moment", ["파일을 읽을 때", "글자를 읽을 때", "저장하기 직전"])
def test_ROW_GONE_during_the_analysis_is_not_an_error(client, ocr, monkeypatch, remove, moment):  # noqa: F811
    project_id = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    upload(client, project_id, ocr.register(consent(TITLES[0], "수집 항목: 이름")))
    with SessionLocal() as session:
        row = m.Analysis(id=main.uuid4().hex, project_id=project_id, status="queued", pages=[], rule_version="x", pattern_version="x", threshold_version="x")
        session.add(row)
        session.commit()
    owner, name = {"파일을 읽을 때": (pipeline, "load_image"), "글자를 읽을 때": (ocr, "recognize"), "저장하기 직전": (pipeline, "_store_assessment")}[moment]
    real, gone = getattr(owner, name), []

    def and_remove(*args, **kwargs):
        if moment == "저장하기 직전":
            args[0].rollback()   # 쓰기 잠금을 놓아야 다른 연결이 지울 수 있다
        if not gone:
            gone.append(1)
            remove(project_id)
        return real(*args, **kwargs)

    monkeypatch.setattr(owner, name, and_remove)
    ocr_provider.set_provider(ocr)
    pipeline.run_full_analysis(row.id)   # 예외가 나오면 실패
    with SessionLocal() as session:
        assert gone and session.get(m.Analysis, row.id) is None and session.scalars(select(m.Region).where(m.Region.analysis_id == row.id)).all() == []


def test_DELETE_LEFTOVER_screen_tells_the_count(repo_root):
    store = (repo_root / "frontend" / "src" / "store" / "useAuditStore.ts").read_text(encoding="utf-8")
    assert "지우지 못한 파일 ${remaining}개" in store
