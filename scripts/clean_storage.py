#!/usr/bin/env python3
"""저장 폴더 정리: 예전 DB 백업을 보고 지우거나, DB 의 빈 공간을 정리한다.

    .venv\\Scripts\\python scripts\\clean_storage.py                    # 목록만 본다(아무것도 바꾸지 않음)
    .venv\\Scripts\\python scripts\\clean_storage.py --delete-backups   # 백업을 지운다(확인을 받음)
    .venv\\Scripts\\python scripts\\clean_storage.py --vacuum           # DB 를 새로 써서 예전에 지운 글자의 흔적과 빈 공간을 없앤다(확인을 받음)

프로젝트를 지워도 그 전에 만든 DB 백업에는 캡처의 글자와 판정이 남아 있다. 백업은 도구가 DB 의 구조를 바꾸기 전에 만든다.
도구(서버)가 켜져 있으면 실행하지 않는다. 대상은 도구의 저장 폴더(PPCHECK_STORAGE_DIR, 없으면 backend/storage)다.
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import config  # noqa: E402
from app.storage_lock import ALREADY_RUNNING, StorageLock  # noqa: E402


def size(path: Path) -> str:
    return f"{path.stat().st_size / 1024:,.0f}KB"


def backups(folder: Path) -> list[Path]:
    """도구가 만든 DB 백업(만들다 만 것 포함). 폴더에 있는 다른 파일은 넣지 않는다."""
    return sorted(path for pattern in ("app-*.db", "app-*.partial") for path in (folder / "backups").glob(pattern) if path.is_file())


def confirmed(question: str) -> bool:
    try:
        answer = input(f"{question} 계속하려면 yes 를 입력하세요: ")
    except EOFError:
        answer = ""
    print()
    if answer.strip().lower() == "yes":
        return True
    print("그대로 두었습니다.")
    return False


def delete_backups(found: list[Path]) -> bool:
    if not found or not confirmed(f"위의 백업 {len(found)}개를 지웁니다. 되돌릴 수 없습니다."):
        return True
    stuck = 0
    for path in found:
        try:
            path.unlink()
        except OSError as exc:
            stuck += 1
            print(f"  지우지 못함: {path.name} ({type(exc).__name__})")
    print(f"백업 {len(found) - stuck}개를 지웠습니다.")
    if stuck:
        print(f"지우지 못한 백업 {stuck}개가 있습니다. 다른 프로그램에서 열려 있는지 확인하세요.")
    return not stuck


def vacuum(db_path: Path) -> bool:
    if not db_path.is_file() or not confirmed("DB 를 새로 써서 빈 공간을 정리합니다. 저장된 프로젝트와 판정은 그대로입니다."):
        return True
    before = size(db_path)
    db = sqlite3.connect(db_path, isolation_level=None, timeout=30)
    try:
        db.execute("PRAGMA temp_store=MEMORY")   # 정리하는 동안의 사본을 디스크의 다른 곳에 남기지 않는다
        db.execute("PRAGMA secure_delete=ON")
        db.execute("VACUUM")
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        sound = db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    finally:
        db.close()
    print(f"DB 정리: {before} → {size(db_path)}, 검사 {'이상 없음' if sound else '실패'}")
    return sound


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--delete-backups", action="store_true", help="예전 DB 백업을 지운다(확인을 받음)")
    parser.add_argument("--vacuum", action="store_true", help="DB 의 빈 공간을 정리한다(확인을 받음)")
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    folder = config.STORAGE_DIR
    print(f"저장 폴더: {folder}")
    if not folder.is_dir():
        print("저장 폴더가 없습니다.")
        return 0
    lock = StorageLock(folder)
    if not lock.acquire():
        print(ALREADY_RUNNING)
        return 1
    try:
        if config.DB_PATH.is_file():
            print(f"DB: {config.DB_PATH.name} {size(config.DB_PATH)}")
        found = backups(folder)
        print(f"예전 DB 백업 {len(found)}개")
        for path in found:
            print(f"  {path.name}  {size(path)}  {datetime.fromtimestamp(path.stat().st_mtime):%Y-%m-%d %H:%M}")
        if not (args.delete_backups or args.vacuum):
            print("\n목록만 보았습니다. 백업을 지우려면 --delete-backups, DB 의 빈 공간을 정리하려면 --vacuum 을 붙이세요.")
            return 0
        done = [delete_backups(found) if args.delete_backups else True, vacuum(config.DB_PATH) if args.vacuum else True]
        return 0 if all(done) else 1
    finally:
        lock.release()


if __name__ == "__main__":
    sys.exit(main())
