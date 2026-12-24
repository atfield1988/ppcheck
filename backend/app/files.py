"""저장 폴더의 파일(업로드한 캡처, 양호 HTML). DB 행과 파일이 어긋나지 않게 하는 일만 한다."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


@contextmanager
def removed_unless_saved(path: Path) -> Iterator[None]:
    """이 안에서 파일을 쓰고 DB 에 저장한다. 어느 쪽이든 실패하면 방금 쓴 파일을 지운다 — DB 에 없는 파일은 프로젝트를 지워도 남는다(IA-49)."""
    try:
        yield
    except BaseException:
        path.unlink(missing_ok=True)
        raise
