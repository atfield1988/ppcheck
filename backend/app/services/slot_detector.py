"""의미 슬롯(목적·항목·보유기간·제공받는 자 등) 탐지. 라벨:값, 표(행/열), 문장 패턴을 지원한다."""
from __future__ import annotations

import re
from typing import Any, Sequence

from app import config
from app.services.layout_cluster import cluster_rows
from app.services.textnorm import compact, marker, normalize, rx

Region = dict[str, Any]
PARTICLE = re.compile(r"^(은|는|이|가|을|를|에|의|으로|로|과|와|달성|외|내|범위|및|등)")
STRONG_PREFIX = {"purpose", "items", "retention_period", "recipient", "provision_purpose", "overseas_country", "overseas_method"}
MAX_CONTINUATION = 3
MAX_TABLE_ROWS = 6  # 좁은 열에서 줄바꿈된 셀까지 값으로 모은다


def _labels() -> list[tuple[str, re.Pattern[str], re.Pattern[str]]]:
    return [(name, rx(f"^(?:{spec['label']})$"), rx(f"^(?:{spec['label']})")) for name, spec in config.patterns()["slots"].items() if spec.get("label")]


def label_of(text: str) -> str | None:
    """셀 전체가 슬롯 라벨이면 슬롯 이름."""
    value = compact(text).rstrip(":").strip("[]()<>-·")
    if not value:
        return None
    return next((name for name, full, _ in _labels() if full.match(value)), None)


def _split_inline(text: str) -> tuple[str, str] | None:
    """'라벨: 값' 또는 '라벨 값'(OCR이 표의 두 칸을 한 행으로 읽은 경우)."""
    normalized = normalize(text)
    if ":" in normalized:
        left, right = normalized.split(":", 1)
        name = label_of(left)
        if name:
            return name, right.strip()
    squeezed = compact(text)
    for name, _, prefix in _labels():
        if name not in STRONG_PREFIX:
            continue
        match = prefix.match(squeezed)
        if match and 2 <= len(squeezed) - match.end() and len(match.group(0)) >= 3 and not PARTICLE.match(squeezed[match.end():]):
            # 원문에서 라벨 길이만큼(공백 제외) 건너뛴 나머지가 값이다.
            remaining, consumed = "", 0
            for index, char in enumerate(normalized):
                if consumed >= len(match.group(0)):
                    remaining = normalized[index:]
                    break
                if not char.isspace():
                    consumed += 1
            return name, remaining.strip()
    return None


def _is_structural(region: Region) -> bool:
    text = compact(region["text"])
    if any(rx(spec["sentence"]).search(text) for spec in config.patterns()["slots"].values() if spec.get("sentence")):
        return True
    return bool(label_of(region["text"]) or _split_inline(region["text"]) or marker("agree_statement").search(text) or marker("mandatory").search(text) or marker("optional").search(text))


def detect_slots(texts: Sequence[Region], total_height: float) -> list[dict[str, Any]]:
    """블록의 텍스트 영역에서 슬롯을 찾는다. 같은 슬롯은 먼저 나온 것 하나만 채택한다."""
    rows = cluster_rows(texts, total_height)
    found: dict[str, dict[str, Any]] = {}

    def add(name: str, value: str, regions: Sequence[Region]) -> None:
        if name not in found and (value or regions):
            unique = list(dict.fromkeys(region["id"] for region in regions))
            found[name] = {"slot_type": name, "value": normalize(value), "region_ids": unique, "source": "automatic"}

    def continuation(row_index: int, start_x: float) -> list[Region]:
        extra: list[Region] = []
        for row in rows[row_index + 1: row_index + 1 + MAX_CONTINUATION]:
            if len(row) != 1 or _is_structural(row[0]) or row[0]["bbox"][0] < start_x - 6:
                break
            extra.append(row[0])
        return extra

    for row_index, row in enumerate(rows):
        label_cells = [(cell, label_of(cell["text"])) for cell in row]
        header_row = sum(1 for _, name in label_cells if name) >= 2
        for cell_index, (cell, name) in enumerate(label_cells):
            if name:
                values: list[Region] = []
                if header_row and row_index + 1 < len(rows):
                    # 표 머리글 행: 아래 행에서 이 열의 x 범위에 들어오는 칸이 값이다.
                    x1 = cell["bbox"][0]
                    next_x = next((other["bbox"][0] for other, _ in label_cells[cell_index + 1:]), float("inf"))
                    for below in rows[row_index + 1: row_index + 1 + MAX_TABLE_ROWS]:
                        if sum(1 for item in below if label_of(item["text"])) >= 2 or any(_is_structural(item) for item in below):
                            break
                        values.extend(item for item in below if x1 - 12 <= (item["bbox"][0] + min(item["bbox"][2], next_x)) / 2 < next_x - 4 and item["bbox"][0] >= x1 - 12)
                elif cell_index + 1 < len(row) and not label_cells[cell_index + 1][1]:
                    values = [row[cell_index + 1]] + continuation(row_index, row[cell_index + 1]["bbox"][0])
                elif row_index + 1 < len(rows) and not _is_structural(rows[row_index + 1][0]):
                    values = [rows[row_index + 1][0]] + continuation(row_index + 1, rows[row_index + 1][0]["bbox"][0])
                add(name, " ".join(item["text"] for item in values), [cell, *values])
                continue
            inline = _split_inline(cell["text"])
            if inline:
                extra = continuation(row_index, cell["bbox"][0]) if len(row) == 1 else []
                add(inline[0], " ".join([inline[1], *(item["text"] for item in extra)]), [cell, *extra])

    for name, spec in config.patterns()["slots"].items():
        if name in found or not spec.get("sentence"):
            continue
        pattern = rx(spec["sentence"])
        hit = next((region for region in texts if pattern.search(compact(region["text"]))), None)
        if hit is not None:
            add(name, hit["text"], [hit])
    return [found[name] for name in config.patterns()["slots"] if name in found]


def merge_manual(automatic: Sequence[dict[str, Any]], manual: Sequence[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """수동 슬롯이 같은 종류의 자동 슬롯보다 우선한다."""
    merged = {slot["slot_type"]: dict(slot) for slot in automatic}
    for slot in manual:
        merged[slot["slot_type"]] = dict(slot)
    return merged
