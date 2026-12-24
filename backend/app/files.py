"""저장 폴더의 파일(업로드한 캡처, 양호 HTML). DB 행과 파일이 어긋나지 않게 하는 일만 한다."""
from __future__ import annotations

import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable, Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config
from app.models import domain as m

logger = logging.getLogger(__name__)
FOLDERS = {"uploads": config.UPLOAD_DIR, "generated": config.GENERATED_DIR}


@contextmanager
def removed_unless_saved(path: Path) -> Iterator[None]:
    """이 안에서 파일을 쓰고 DB 에 저장한다. 어느 쪽이든 실패하면 방금 쓴 파일을 지운다 — DB 에 없는 파일은 프로젝트를 지워도 남는다(IA-49)."""
    try:
        yield
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def delete_noted(session: Session, rows: Iterable[m.FileToDelete]) -> int:
    """기록된 파일을 지우고 지운 것은 기록에서 뺀다. 하나를 지우지 못해도 나머지는 지운다(IA-23). 반환: 지우지 못해 기록에 남은 수."""
    remaining = 0
    for row in rows:
        try:
            (FOLDERS[row.folder] / row.stored_name).unlink(missing_ok=True)
        except OSError as exc:   # 다른 프로그램이 열어 둔 파일(Windows)
            remaining += 1
            logger.warning("지우지 못한 파일: %s/%s (%s)", row.folder, row.stored_name, type(exc).__name__)
        else:
            session.delete(row)
    session.commit()
    return remaining


def unknown_count(known: set[tuple[str, str]]) -> int:
    """저장 폴더의 파일 중 DB 에 기록(캡처·양호 HTML·지울 파일)이 없는 것의 수. 누가 넣은 것인지 알 수 없어 자동으로 지우지 않는다."""
    return sum(1 for folder, path in FOLDERS.items() for item in path.iterdir() if item.is_file() and (folder, item.name) not in known)


def clean_up_at_start(session: Session) -> None:
    """지난번에 지우지 못한 파일을 다시 지운다. 대상은 기록에 있는 파일뿐이고, 기록이 없는 파일은 개수만 알린다."""
    remaining = delete_noted(session, session.scalars(select(m.FileToDelete).order_by(m.FileToDelete.id)).all())
    if remaining:
        logger.warning("지우지 못한 파일 %d개가 남아 있습니다. 다른 프로그램에서 열려 있는지 확인하세요. 다음에 시작할 때 다시 지웁니다.", remaining)
    known = {("uploads", name) for name in session.scalars(select(m.Asset.stored_name))} | {("generated", name) for name in session.scalars(select(m.HtmlArtifact.stored_name))}
    unknown = unknown_count(known | {(row.folder, row.stored_name) for row in session.scalars(select(m.FileToDelete))})
    if unknown:
        logger.warning("저장 폴더에 DB 기록이 없는 파일 %d개가 있습니다. 자동으로 지우지 않습니다.", unknown)
