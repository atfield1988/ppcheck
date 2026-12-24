"""저장 폴더 잠금: 한 폴더는 서버(또는 정리 명령) 하나만 쓴다(SECOND-START, IA-82).

두 번째 서버는 시작하면서 진행 중인 분석을 '중단됨'으로 바꾼다. 포트가 겹쳐 곧 꺼지더라도 그 전에 바꾸므로, 분석 기록을 건드리기 전에 잠금으로 막는다.
운영체제의 파일 잠금을 쓴다 — 서버가 갑자기 꺼져도 저절로 풀려 잠금 파일이 남아 있어도 다시 시작할 수 있다. 이 모듈은 저장 폴더를 열지 않는다(app.database 와 따로).
"""
from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import IO

ALREADY_RUNNING = "이 저장 폴더를 쓰는 도구가 이미 실행 중입니다. 열려 있는 화면을 쓰거나, 먼저 그 도구를 끄세요(실행한 창에서 Ctrl+C)."


def _lock(handle: IO[bytes]) -> bool:
    try:
        if os.name == "nt":
            import msvcrt

            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


class StorageLock:
    """같은 프로세스 안에서 겹쳐 잡으면 하나로 센다(시험이 앱을 여러 번 여는 경우)."""

    def __init__(self, folder: Path) -> None:
        self.path = folder / "server.lock"
        self._guard, self._count = threading.Lock(), 0
        self._handle: IO[bytes] | None = None

    def acquire(self) -> bool:
        with self._guard:
            if self._handle is None:
                handle = self.path.open("ab")
                if not _lock(handle):
                    handle.close()
                    return False
                self._handle = handle
            self._count += 1
            return True

    def release(self) -> None:
        with self._guard:
            self._count -= 1
            if self._count <= 0 and self._handle is not None:
                self._handle.close()   # 닫으면 잠금이 풀린다
                self._handle, self._count = None, 0
