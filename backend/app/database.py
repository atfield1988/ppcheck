from __future__ import annotations

import hashlib
import logging
import os
import sqlite3
import sys
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app import config


class Base(DeclarativeBase):
    pass


def require_storage_dir() -> None:
    """실제 저장 폴더(backend/storage)는 앱 서버(run.py → python -m uvicorn)만 기본값으로 연다. 디버그·측정 스크립트는 PPCHECK_STORAGE_DIR 로 다른 폴더를
    정하지 않으면 실행을 거부한다(STORAGE-GUARD, 2026-12-24 사용자 지시 — 디버그 실행이 실제 DB 의 구조를 바꾸고 시험 프로젝트를 만든 일의 재발 방지)."""
    program = Path(sys.argv[0]) if sys.argv and sys.argv[0] else Path("-")
    if os.environ.get("PPCHECK_STORAGE_DIR") or "uvicorn" in (program.stem, program.parent.name):
        return
    raise SystemExit("PPCHECK_STORAGE_DIR 이 없어 실행하지 않습니다. 앱 서버가 아닌 스크립트는 실제 저장 폴더(backend/storage)를 쓰지 않도록 임시 폴더를 정해야 합니다.\n"
                     "PowerShell: $env:PPCHECK_STORAGE_DIR = \"$env:TEMP\\ppcheck-scripts\"")


require_storage_dir()
config.STORAGE_DIR.mkdir(parents=True, exist_ok=True)
config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
config.GENERATED_DIR.mkdir(parents=True, exist_ok=True)
engine = create_engine(f"sqlite:///{config.DB_PATH.as_posix()}", connect_args={"check_same_thread": False, "timeout": 30},
                       hide_parameters=True)   # DB 오류 로그에 저장하려던 값(화면의 글자, 메모)을 찍지 않는다(IA-52)


@event.listens_for(engine, "connect")
def _pragmas(connection, _record) -> None:
    cursor = connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA secure_delete=ON")   # 지운 행의 자리를 0 으로 덮어쓴다(IA-48): 삭제한 화면의 글자가 DB 파일에 남지 않는다
    cursor.close()


def empty_wal() -> None:
    """WAL 파일의 내용을 DB 에 옮기고 비운다. 지우기 전의 페이지가 WAL 에 남아 있기 때문이다. 다른 연결이 읽는 중이면 다음 정리(서버 종료 포함)로 미룬다."""
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)")


SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
logger = logging.getLogger(__name__)
BACKUP_DIR = config.STORAGE_DIR / "backups"

# 기존 DB 에 없을 수 있는 컬럼: (테이블, 컬럼, ADD COLUMN 정의). create_all 은 기존 테이블에 컬럼을 더하지 않는다.
COLUMN_MIGRATIONS: list[tuple[str, str, str]] = [
    ("assets", "capture_state", "VARCHAR(24) NOT NULL DEFAULT 'unknown'"),
    ("analyses", "mapping_version", "VARCHAR(16)"),  # 2026-11-21: 결정론 버전에 ISMS-P 매핑 버전 추가(이전 분석은 NULL)
    ("analyses", "engine_version", "VARCHAR(16)"),  # 2026-12-12: S6-02 엔진 소스 해시(기록만, 이전 분석은 NULL)
    ("analyses", "runtime_versions", "JSON"),  # 2026-12-12: S6-02 실제 설치 패키지 버전·모델 파일 대조(기록만)
    ("reviews", "client_reason", "TEXT NOT NULL DEFAULT ''"),  # 2026-12-24: 검수자가 새로 지적한 행의 제출용 사유(IA-66)
    # 2026-12-26: 사용자가 입력한 동의 수단(CONSENT-INPUT) — 캡처마다, 동의마다(NULL 이면 캡처 입력을 따름), 동의 입력을 바꾼 이력의 블록
    ("assets", "consent_control", "VARCHAR(8) NOT NULL DEFAULT 'unknown'"),
    ("assets", "initial_state", "VARCHAR(12) NOT NULL DEFAULT 'unknown'"),
    ("consent_blocks", "consent_control", "VARCHAR(8)"),
    ("consent_blocks", "initial_state", "VARCHAR(12)"),
    ("corrections", "consent_block_id", "VARCHAR(36)"),
]


class DatabaseMigrationError(RuntimeError):
    """마이그레이션 중단. code 는 오류 코드, backup 은 만들어 둔 백업 경로(없으면 None)."""

    def __init__(self, code: str, backup: Path | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.backup = backup


def _columns(connection: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}


def _tables(connection: sqlite3.Connection) -> set[str]:
    return {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


def pending_migrations(connection: sqlite3.Connection) -> list[tuple[str, str, str]]:
    """아직 적용되지 않은 컬럼 추가. 테이블 자체가 없으면 create_all 이 새로 만들므로 대상이 아니다."""
    tables = _tables(connection)
    return [item for item in COLUMN_MIGRATIONS if item[0] in tables and item[1] not in _columns(connection, item[0])]


def _integrity_ok(path: Path) -> bool:
    connection = sqlite3.connect(path)
    try:
        return [row[0] for row in connection.execute("PRAGMA integrity_check")] == ["ok"]
    finally:
        connection.close()


def backup_database(source: sqlite3.Connection, backup_dir: Path, label: str) -> Path:
    """SQLite 온라인 백업 API 로 일관된 사본을 만들고 다시 열어 integrity_check 를 확인한다.

    이름은 app-<label>-<내용 SHA-256 앞 12자>.db 로 결정론적이다. 같은 이름의 백업이 있으면(같은 내용) 덮어쓰지 않고 그것을 쓴다.
    """
    backup_dir.mkdir(parents=True, exist_ok=True)
    temporary = backup_dir / f"app-{label}.partial"
    temporary.unlink(missing_ok=True)
    target = sqlite3.connect(temporary)
    try:
        source.backup(target)
        # 원본이 WAL 모드여도 백업은 파일 하나로 두어, 열어 볼 때 -wal/-shm 이 생기지 않게 한다.
        target.execute("PRAGMA journal_mode=DELETE")
    finally:
        target.close()
    digest = hashlib.sha256(temporary.read_bytes()).hexdigest()[:12]
    final = backup_dir / f"app-{label}-{digest}.db"
    if final.exists():
        temporary.unlink()
    else:
        temporary.replace(final)
    if not _integrity_ok(final):
        raise DatabaseMigrationError("backup_integrity_failed", final)
    return final


def _verify_schema(connection: sqlite3.Connection, applied: list[tuple[str, str, str]]) -> None:
    for table, column, _ in applied:
        if column not in _columns(connection, table):
            raise DatabaseMigrationError("column_missing_after_migration")


def migrate_database(db_path: Path, backup_dir: Path) -> Path | None:
    """기존 DB 에 빠진 컬럼을 더한다. 필요할 때만 먼저 백업하고, 한 트랜잭션으로 실행해 실패하면 롤백한다.

    반환: 만든(또는 재사용한) 백업 경로. 마이그레이션이 필요 없으면 None(백업도 만들지 않음).
    백업이 실패하면 원 DB 를 건드리지 않고 DatabaseMigrationError 로 멈춘다.
    """
    if not db_path.is_file():
        return None
    connection = sqlite3.connect(db_path, isolation_level=None, timeout=30)
    backup: Path | None = None
    try:
        pending = pending_migrations(connection)
        if not pending:
            return None
        names = [f"{table}.{column}" for table, column, _ in pending]
        label = "before-" + ("-".join(names) if len(names) <= 2 else f"{names[0]}-and-{len(names) - 1}-more")   # 칸이 많으면 파일 이름이 Windows 의 길이 한도를 넘는다
        try:
            backup = backup_database(connection, backup_dir, label)
        except DatabaseMigrationError:
            raise
        except Exception as exc:  # noqa: BLE001 - 백업 실패면 마이그레이션하지 않는다
            raise DatabaseMigrationError("backup_failed:" + type(exc).__name__) from exc
        try:
            connection.execute("BEGIN IMMEDIATE")
            for table, column, definition in pending:
                connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
            _verify_schema(connection, pending)
            connection.execute("COMMIT")
        except Exception as exc:  # noqa: BLE001 - 어떤 실패든 롤백하고 멈춘다
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            code = exc.code if isinstance(exc, DatabaseMigrationError) else type(exc).__name__
            raise DatabaseMigrationError("migration_failed:" + code, backup) from exc
        return backup
    finally:
        connection.close()


def init_db() -> None:
    from app.models import domain  # noqa: F401  (테이블 등록)

    try:
        backup = migrate_database(config.DB_PATH, BACKUP_DIR)
    except DatabaseMigrationError as exc:
        logger.error("database migration stopped: code=%s backup=%s", exc.code, exc.backup)
        raise
    if backup is not None:
        logger.info("database migrated; backup=%s", backup)
    Base.metadata.create_all(engine)


def get_db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
