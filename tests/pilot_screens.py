"""시범 적용에서 나온 오류를 재현하는 합성 화면 도우미. 문구는 시범 캡처와 겹치지 않게 새로 짓는다."""
from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from app.services import offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen


def draw(rows: Sequence[str | tuple], size: int = 22, step: float = 1.9, width: int = 1000) -> Screen:
    """rows: 글자, 또는 (글자, {"x": 왼쪽 끝, "box": 체크박스 상태, "gap": 위에 더 둘 간격, "line": 위에 구분선, "color"·"bold"·"underline"·"size"})."""
    s = Screen(width=width, height=120 + int(len(rows) * size * step * 1.6))
    for row in rows:
        text, style = (row, {}) if isinstance(row, str) else row
        style = dict(style)
        s.y += style.pop("gap", 0)
        if style.pop("line", False):
            s.separator()
        x, box, letters = style.pop("x", 86), style.pop("box", None), style.pop("size", size)
        if box:
            s.checkbox(box, x=x - 40, size=24)
        s.text(text, x=x, size=letters, advance=False, **style)
        s.y += int(letters * step)
    return s


def analyse(screens: Sequence[Screen] | Screen, tmp_path: Path, monkeypatch, **options) -> dict:
    """합성 화면을 저장해 분석한다(글자는 그린 그대로 읽은 것으로 준다)."""
    screens = [screens] if isinstance(screens, Screen) else list(screens)
    paths, pages = [], []
    for index, screen in enumerate(screens):
        path = tmp_path / f"synthetic_{index}.png"
        screen.image.save(path)
        paths.append(path)
        pages.append([OcrLine(text, box, 0.99) for text, box in screen.lines])

    left = iter(pages)
    provider = FakeOcrProvider(lambda image: next(left))   # 장마다 그 장의 줄
    monkeypatch.setattr(offline, "get_provider", lambda: provider)
    return offline.analyse_files(paths, **options)


def units(result: dict) -> list:
    """평가한 동의 블록(판정 단위)만."""
    return [view for view in result["blocks"] if not view.is_master and not view.skip_reason]


def finding(result: dict, view, rule_id: str) -> dict:
    return next(item for item in result["findings"] if item["rule_id"] == rule_id and item["consent_block_id"] == view.id)
