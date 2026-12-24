"""지운 내용이 저장 폴더에 남지 않게 하기(2026-12-24 사용자 지시 묶음 10-3, 감사 IA-6·48).

원리:
- SECURE-DELETE: 지운 행의 자리를 0 으로 덮어쓴다. 프로젝트를 지우면 DB 파일과 WAL 파일에서 화면의 글자가 사라진다.
- CLEANUP-COMMAND: 예전 DB 백업과 빈 공간은 따로 정리한다(scripts/clean_storage.py). 기본은 목록만 보이고, 지우거나 정리하려면 확인을 받는다.
  서버가 켜져 있으면 실행을 거부한다. 백업이 아닌 파일은 건드리지 않는다.
명령은 임시 저장 폴더에서만 돌린다.
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from app import config
from app.database import engine
from app.storage_lock import StorageLock
from html_maker import consent
from test_api_e2e import PROJECT, VERSIONS, client, ocr, upload  # noqa: F401 (fixture)

MARK = "ZQXMARK7731"   # 화면에만 있는 글자(ASCII 라 JSON 으로 저장해도 모양이 같다)


def leftovers(folder: Path) -> list[str]:
    return [path.name for path in folder.glob("app.db*") if MARK.encode() in path.read_bytes()]


def analysed_project(client, ocr, *lines: str) -> str:  # noqa: F811
    project_id = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    upload(client, project_id, ocr.register(consent(f"[선택] {MARK} 소식 수집·이용 동의", *lines)))
    assert client.post(f"/api/v1/projects/{project_id}/analyses", json=VERSIONS).status_code == 202
    return project_id


def test_SECURE_DELETE_every_connection():
    with engine.connect() as one, engine.connect() as two:
        assert [connection.exec_driver_sql("PRAGMA secure_delete").scalar() for connection in (one, two)] == [1, 1]


SCREENS = {"짧은 화면": [f"수집 항목: {MARK} 이름"], "긴 화면": [f"수집 목적: {MARK} 관람 후기 {index} 정리" for index in range(14)], "고친 글자": ["수집 항목: 이름"]}


@pytest.mark.parametrize("name", SCREENS)
def test_SECURE_DELETE_deleted_text_is_gone_from_the_files(client, ocr, name):  # noqa: F811
    project_id = analysed_project(client, ocr, *SCREENS[name])
    if name == "고친 글자":
        base = f"/api/v1/analyses/{client.get(f'/api/v1/projects/{project_id}/analyses').json()[0]['id']}"
        region = next(item for item in client.get(f"{base}/regions").json()["data"] if item["text"].startswith("수집 항목"))
        assert client.post(f"{base}/corrections", json={"region_id": region["id"], "patch": {"text": f"수집 항목: {MARK} 전화번호"}}).status_code == 202
    assert leftovers(config.STORAGE_DIR)   # 지우기 전에는 있다
    assert client.delete(f"/api/v1/projects/{project_id}").status_code == 204
    assert leftovers(config.STORAGE_DIR) == []


# ---- 정리 명령 ----------------------------------------------------------------------------------------------

@pytest.fixture()
def storage(tmp_path) -> Path:
    """예전 방식(덮어쓰지 않고)으로 지운 글자가 빈 페이지에 남은 DB, 백업 두 개, 백업이 아닌 파일 하나."""
    folder = tmp_path / "storage"
    (folder / "backups").mkdir(parents=True)
    db = sqlite3.connect(folder / "app.db")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA secure_delete=OFF")
    db.execute("CREATE TABLE regions (id INTEGER PRIMARY KEY, text TEXT)")
    db.executemany("INSERT INTO regions (text) VALUES (?)", [(f"{MARK} {index} " + "가" * 300,) for index in range(200)] + [("남는 글자",)])
    db.commit()
    db.execute("DELETE FROM regions WHERE text LIKE 'ZQX%'")
    db.commit()
    db.close()
    assert leftovers(folder) == ["app.db"]
    for name in ("app-before-assets.capture_state-0a1b2c3d4e5f.db", "app-before-analyses.mapping_version-5e4d3c2b1a00.db"):
        shutil.copyfile(folder / "app.db", folder / "backups" / name)
    (folder / "backups" / "내 메모.txt").write_text("직접 넣은 파일", encoding="utf-8")
    return folder


def clean(repo_root, storage, *args: str, typed: str | None = None) -> tuple[int, str]:
    env = {**os.environ, "PPCHECK_STORAGE_DIR": str(storage), "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run([sys.executable, str(repo_root / "scripts" / "clean_storage.py"), *args], env=env, input=(typed or "").encode("utf-8"), capture_output=True, timeout=120)
    return done.returncode, done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")


def contents(storage: Path) -> dict[str, bytes]:
    return {str(path.relative_to(storage)): path.read_bytes() for path in sorted(storage.rglob("*")) if path.is_file() and path.name != "server.lock"}


def test_CLEANUP_COMMAND_lists_only_by_default(repo_root, storage):
    before = contents(storage)
    code, out = clean(repo_root, storage)
    assert code == 0 and str(storage) in out
    assert "app-before-assets.capture_state-0a1b2c3d4e5f.db" in out and "app-before-analyses.mapping_version-5e4d3c2b1a00.db" in out and "--delete-backups" in out
    assert contents(storage) == before


@pytest.mark.parametrize("typed", ["", "\n", "아니오\n", "y\n", "no\n"])
@pytest.mark.parametrize("option", ["--delete-backups", "--vacuum"])
def test_CLEANUP_COMMAND_needs_a_clear_yes(repo_root, storage, option, typed):
    before = contents(storage)
    code, out = clean(repo_root, storage, option, typed=typed)
    assert code == 0 and "그대로 두었습니다" in out and contents(storage) == before


def test_CLEANUP_COMMAND_deletes_backups_only(repo_root, storage):
    db = (storage / "app.db").read_bytes()
    code, out = clean(repo_root, storage, "--delete-backups", typed="yes\n")
    assert code == 0 and "백업 2개를 지웠습니다" in out
    assert [path.name for path in (storage / "backups").iterdir()] == ["내 메모.txt"] and (storage / "app.db").read_bytes() == db


def test_CLEANUP_COMMAND_vacuum_removes_old_text_and_keeps_the_rows(repo_root, storage):
    size = (storage / "app.db").stat().st_size
    code, out = clean(repo_root, storage, "--vacuum", typed="yes\n")
    assert code == 0, out
    assert leftovers(storage) == [] and (storage / "app.db").stat().st_size < size
    db = sqlite3.connect(storage / "app.db")
    assert db.execute("SELECT text FROM regions").fetchall() == [("남는 글자",)] and db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    db.close()
    assert len(list((storage / "backups").glob("app-*.db"))) == 2


@pytest.mark.parametrize("args", [(), ("--delete-backups",), ("--vacuum",), ("--delete-backups", "--vacuum")])
def test_CLEANUP_COMMAND_refuses_while_the_server_is_on(repo_root, storage, args):
    before, server = contents(storage), StorageLock(storage)
    assert server.acquire()
    try:
        code, out = clean(repo_root, storage, *args, typed="yes\nyes\n")
    finally:
        server.release()
    assert code == 1 and "이미 실행 중" in out and contents(storage) == before


def test_CLEANUP_COMMAND_server_holds_the_same_lock(client):  # noqa: F811
    assert not StorageLock(config.STORAGE_DIR).acquire()


def test_CLEANUP_COMMAND_file_in_use_does_not_stop_the_others(repo_root, storage):
    if os.name != "nt":
        pytest.skip("열린 파일을 지울 수 없는 것은 Windows 의 성질이다")
    held = storage / "backups" / "app-before-analyses.mapping_version-5e4d3c2b1a00.db"
    with held.open("rb"):
        code, out = clean(repo_root, storage, "--delete-backups", typed="yes\n")
    assert code == 1 and "지우지 못한 백업 1개" in out and [path.name for path in (storage / "backups").glob("*.db")] == [held.name]


def test_CLEANUP_COMMAND_does_not_create_a_folder(repo_root, tmp_path):
    code, out = clean(repo_root, tmp_path / "none")
    assert code == 0 and "저장 폴더가 없습니다" in out and not (tmp_path / "none").exists()


def test_CLEANUP_COMMAND_is_told_when_deleting_a_project(repo_root):
    panel = (repo_root / "frontend" / "src" / "components" / "project" / "ProjectPanel.tsx").read_text(encoding="utf-8")
    assert "예전 DB 백업에는 내용이 남을 수 있습니다" in panel and "clean_storage.py --delete-backups" in panel
    assert "clean_storage.py" in (repo_root / "README.md").read_text(encoding="utf-8")
