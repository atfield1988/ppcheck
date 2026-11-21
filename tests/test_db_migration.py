"""기존 DB(capture_state 컬럼 없음) 업그레이드: 마이그레이션 전 자동 백업, 한 트랜잭션, 실패 시 원 DB 그대로."""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import create_engine

from app import database
from app.database import Base, DatabaseMigrationError, migrate_database
from app.models import domain  # noqa: F401  (테이블 등록)


def make_old_db(path: Path, wal: bool = False) -> None:
    """현재 모델로 만든 뒤 capture_state 를 지운 구 스키마 DB. 프로젝트 1개·자산 2개·분석 1개를 넣는다."""
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    Base.metadata.create_all(engine)
    engine.dispose()
    connection = sqlite3.connect(path)
    connection.execute("ALTER TABLE assets DROP COLUMN capture_state")
    connection.execute("INSERT INTO projects (id, name, service_name, document_type, actor_role, age_group, created_at) VALUES ('p1', 'n', 's', 'auto', 'unknown', 'unknown', '2026-01-01 00:00:00')")
    for index in range(2):
        connection.execute("INSERT INTO assets (id, project_id, filename, stored_name, sha256, mime_type, sort_order, width, height, created_at) VALUES (?, 'p1', 'a.png', ?, ?, 'image/png', ?, 10, 10, '2026-01-01 00:00:00')", (f"a{index}", f"a{index}.png", "0" * 64, index))
    connection.execute("INSERT INTO analyses (id, project_id, status, rule_version, pattern_version, threshold_version, stitch_images, pages, created_at) VALUES ('x1', 'p1', 'completed', '1', '1', '1', 1, '[]', '2026-01-01 00:00:00')")
    connection.commit()
    connection.execute("VACUUM")
    if wal:
        connection.execute("PRAGMA journal_mode=WAL")
    connection.close()


def columns(path: Path, table: str = "assets") -> list[str]:
    connection = sqlite3.connect(path)
    try:
        return [row[1] for row in connection.execute(f"PRAGMA table_info({table})")]
    finally:
        connection.close()


def query(path: Path, sql: str) -> list[tuple]:
    connection = sqlite3.connect(path)
    try:
        return connection.execute(sql).fetchall()
    finally:
        connection.close()


def test_upgrade_adds_column_after_verified_backup(tmp_path):
    db, backups = tmp_path / "app.db", tmp_path / "backups"
    make_old_db(db)
    assert "capture_state" not in columns(db)
    backup = migrate_database(db, backups)
    assert backup is not None and backup.parent == backups
    assert re.fullmatch(r"app-before-assets\.capture_state-[0-9a-f]{12}\.db", backup.name)
    assert [path.name for path in backups.iterdir()] == [backup.name]  # 임시 파일이 남지 않는다
    assert "capture_state" in columns(db)
    assert query(db, "SELECT id, capture_state FROM assets ORDER BY id") == [("a0", "unknown"), ("a1", "unknown")]
    assert query(db, "PRAGMA integrity_check") == [("ok",)]
    # 백업은 마이그레이션 전 상태(컬럼 없음, 행 그대로)이고 무결성이 확인된다.
    assert "capture_state" not in columns(backup)
    assert query(backup, "SELECT count(*) FROM assets") == [(2,)] and query(backup, "SELECT count(*) FROM analyses") == [(1,)]
    assert query(backup, "PRAGMA integrity_check") == [("ok",)]
    # 새 행의 기본값도 unknown 이다(NOT NULL DEFAULT).
    connection = sqlite3.connect(db)
    connection.execute("INSERT INTO assets (id, project_id, filename, stored_name, sha256, mime_type, sort_order, width, height, created_at) VALUES ('a2', 'p1', 'b.png', 'a2.png', ?, 'image/png', 2, 10, 10, '2026-01-01')", ("0" * 64,))
    connection.commit()
    connection.close()
    assert query(db, "SELECT capture_state FROM assets WHERE id = 'a2'") == [("unknown",)]
    # 이미 최신이면 백업도 만들지 않는다.
    assert migrate_database(db, backups) is None
    assert [path.name for path in backups.iterdir()] == [backup.name]


def test_failure_during_migration_rolls_back_and_keeps_original_bytes(tmp_path, monkeypatch):
    db, backups = tmp_path / "app.db", tmp_path / "backups"
    make_old_db(db)
    before = db.read_bytes()

    def broken(connection, applied):
        raise RuntimeError("injected")

    monkeypatch.setattr(database, "_verify_schema", broken)
    with pytest.raises(DatabaseMigrationError) as caught:
        migrate_database(db, backups)
    assert caught.value.code == "migration_failed:RuntimeError" and caught.value.backup is not None and caught.value.backup.is_file()
    assert db.read_bytes() == before and "capture_state" not in columns(db)
    assert not (tmp_path / "app.db-journal").exists()


def test_backup_failure_stops_before_touching_the_database(tmp_path, monkeypatch):
    db, backups = tmp_path / "app.db", tmp_path / "backups"
    make_old_db(db)
    before = db.read_bytes()

    def broken(source, backup_dir, label):
        raise OSError("disk full")

    monkeypatch.setattr(database, "backup_database", broken)
    with pytest.raises(DatabaseMigrationError) as caught:
        migrate_database(db, backups)
    assert caught.value.code == "backup_failed:OSError" and caught.value.backup is None
    assert db.read_bytes() == before and "capture_state" not in columns(db)


def test_backup_integrity_failure_stops_migration(tmp_path, monkeypatch):
    db, backups = tmp_path / "app.db", tmp_path / "backups"
    make_old_db(db)
    before = db.read_bytes()
    monkeypatch.setattr(database, "_integrity_ok", lambda path: False)
    with pytest.raises(DatabaseMigrationError) as caught:
        migrate_database(db, backups)
    assert caught.value.code == "backup_integrity_failed"
    assert db.read_bytes() == before and "capture_state" not in columns(db)


def test_up_to_date_or_missing_database_needs_no_backup(tmp_path):
    db, backups = tmp_path / "app.db", tmp_path / "backups"
    assert migrate_database(db, backups) is None and not db.exists()
    engine = create_engine(f"sqlite:///{db.as_posix()}")
    Base.metadata.create_all(engine)
    engine.dispose()
    assert migrate_database(db, backups) is None and not backups.exists()


def test_wal_database_backup_includes_uncheckpointed_rows_and_is_not_overwritten(tmp_path):
    db, backups = tmp_path / "app.db", tmp_path / "backups"
    make_old_db(db, wal=True)
    writer = sqlite3.connect(db)  # 열린 연결이 WAL 에만 쓴 행(체크포인트 전)
    writer.execute("PRAGMA wal_autocheckpoint=0")
    writer.execute("INSERT INTO assets (id, project_id, filename, stored_name, sha256, mime_type, sort_order, width, height, created_at) VALUES ('w1', 'p1', 'w.png', 'w1.png', ?, 'image/png', 9, 10, 10, '2026-01-01')", ("0" * 64,))
    writer.commit()
    try:
        source = sqlite3.connect(db)
        first = database.backup_database(source, backups, "label")
        stamp = first.stat().st_mtime_ns
        second = database.backup_database(source, backups, "label")  # 같은 내용 → 같은 이름, 덮어쓰지 않음
        source.close()
        assert first == second and first.stat().st_mtime_ns == stamp
        assert query(first, "SELECT count(*) FROM assets") == [(3,)]
        assert query(first, "PRAGMA journal_mode") == [("delete",)]  # 백업은 파일 하나(-wal/-shm 없음)
        assert sorted(path.name for path in backups.iterdir()) == [first.name]
        backup = migrate_database(db, backups)
        assert backup is not None and query(db, "SELECT capture_state FROM assets WHERE id = 'w1'") == [("unknown",)]
    finally:
        writer.close()


def test_upgrade_adds_analysis_mapping_version_as_null(tmp_path):
    """2026-11-21: 결정론 버전에 ISMS-P 매핑 버전 추가. 이전 분석은 NULL(보고서·API 에 '기록 없음')."""
    db, backups = tmp_path / "app.db", tmp_path / "backups"
    make_old_db(db)
    connection = sqlite3.connect(db)
    connection.execute("ALTER TABLE analyses DROP COLUMN mapping_version")
    connection.commit()
    connection.close()
    backup = migrate_database(db, backups)
    assert backup is not None and "analyses.mapping_version" in backup.name and "mapping_version" not in columns(backup, "analyses")
    assert "mapping_version" in columns(db, "analyses") and "capture_state" in columns(db)
    assert query(db, "SELECT id, mapping_version FROM analyses") == [("x1", None)]
    assert migrate_database(db, backups) is None  # 두 번째는 할 일 없음
