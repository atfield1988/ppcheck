"""의미 슬롯(목적·항목·보유기간·제공받는 자 등) 탐지.

실제 동의 화면에서 쓰이는 네 가지 배치를 지원한다.
  1. 머리글 행 표: [목적 | 항목 | 보유기간] 아래에 값이 열로 놓이고 셀 안에서 줄바꿈된다.
  2. 라벨 열 표: 왼쪽 열에 라벨이 세로로 쌓이고 오른쪽에 값(여러 줄일 수 있음)이 온다.
  3. '라벨: 값' 한 줄.
  4. 문장(동의 거부권, 불이익, 법적 근거).
"""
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
LABEL_COLUMN_TOLERANCE = 18.0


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
            remaining, consumed = "", 0
            for index, char in enumerate(normalized):
                if consumed >= len(match.group(0)):
                    remaining = normalized[index:]
                    break
                if not char.isspace():
                    consumed += 1
            return name, remaining.strip()
    return None


def _is_sentence_slot(text: str) -> bool:
    return any(rx(spec["sentence"]).search(text) for spec in config.patterns()["slots"].values() if spec.get("sentence"))


def _is_block_marker(text: str) -> bool:
    if marker("agree_statement").search(text):
        return True
    labelled = marker("mandatory").search(text) or marker("optional").search(text) or marker("notice_label").search(text)
    # 표 셀 안의 '[필수]'·'[선택]'만 있는 셀(항목 구분 표시)은 새 블록의 시작이 아니다.
    return bool(labelled) and len(re.sub(r"[\[\]()<>:\s]|필수|선택|안내|고지|알림", "", text)) >= 2


def _is_structural(region: Region) -> bool:
    text = compact(region["text"])
    return bool(_is_sentence_slot(text) or label_of(region["text"]) or _split_inline(region["text"]) or _is_block_marker(text))


def _center_x(region: Region) -> float:
    return (region["bbox"][0] + region["bbox"][2]) / 2


def _center_y(region: Region) -> float:
    return (region["vy1"] + region["vy2"]) / 2


def detect_slots(texts: Sequence[Region], total_height: float) -> list[dict[str, Any]]:
    """블록의 텍스트 영역에서 슬롯을 찾는다. 같은 슬롯은 먼저 나온 것 하나만 채택한다."""
    rows = cluster_rows(texts, total_height)
    found: dict[str, dict[str, Any]] = {}
    used: set[str] = set()

    def add(name: str, values: Sequence[Region], label: Region | None = None, text: str | None = None) -> None:
        if name in found:
            return
        ordered = sorted(values, key=lambda region: (_center_y(region), region["bbox"][0]))
        value = text if text is not None else " ".join(region["text"] for region in ordered)
        regions = ([label] if label is not None else []) + list(ordered)
        if not value and not regions:
            return
        found[name] = {"slot_type": name, "value": normalize(value), "region_ids": list(dict.fromkeys(region["id"] for region in regions)), "source": "automatic"}
        used.update(region["id"] for region in regions)

    def continuation(row_index: int, start_x: float, opened: str = "") -> list[Region]:
        extra: list[Region] = []
        text = opened
        for row in rows[row_index + 1: row_index + 1 + MAX_CONTINUATION]:
            unclosed = text.count("(") > text.count(")")  # 괄호가 열린 채 줄이 바뀌면 다음 줄도 같은 값이다
            if len(row) != 1 or row[0]["id"] in used or row[0]["bbox"][0] < start_x - 6 or (_is_structural(row[0]) and not unclosed):
                break
            extra.append(row[0])
            text += row[0]["text"]
        return extra

    # 1. 머리글 행 표 -------------------------------------------------------------------------
    def split_headers(row_index: int) -> list[tuple[Region, str]]:
        """머리글 행의 라벨 셀. 좁은 열에서 두 줄로 나뉜 머리글('보유 및 이용' / '기간')은 아래 줄과 합쳐 읽는다."""
        found_headers = []
        below = rows[row_index + 1] if row_index + 1 < len(rows) else []
        for cell in rows[row_index]:
            name = label_of(cell["text"])
            if not name:
                under = next((item for item in below if item["bbox"][0] < cell["bbox"][2] and item["bbox"][2] > cell["bbox"][0] and label_of(cell["text"] + item["text"])), None)
                if under is not None:
                    name = label_of(cell["text"] + under["text"])
                    used.add(under["id"])
            if name:
                found_headers.append((cell, name))
        return found_headers

    row_index = 0
    while row_index < len(rows):
        headers = split_headers(row_index)
        if len(headers) < 2:
            row_index += 1
            continue
        named = {id(cell) for cell, _ in headers}
        # 슬롯이 아닌 머리글 셀(수집방법, 대상 등)도 열로 둔다. 그 열의 값은 버린다.
        headers = sorted(headers + [(cell, None) for cell in rows[row_index] if id(cell) not in named and cell["id"] not in used and len(compact(cell["text"])) <= 8], key=lambda item: item[0]["bbox"][0])
        table_width = max(cell["bbox"][2] for cell, _ in headers) - min(cell["bbox"][0] for cell, _ in headers)
        columns: dict[int, list[Region]] = {index: [] for index in range(len(headers))}
        cursor = row_index + 1
        while cursor < len(rows):
            below = rows[cursor]
            if sum(1 for item in below if label_of(item["text"])) >= 2 or any(_is_block_marker(compact(item["text"])) for item in below):
                break
            if len(below) == 1:
                only = below[0]
                text = compact(only["text"])
                if text.startswith("※") or _is_sentence_slot(text) or only["bbox"][2] - only["bbox"][0] > table_width * 0.8:
                    break
            for item in below:
                if item["id"] in used:
                    continue
                # 값 셀은 머리글과 가운데가 맞거나(가운데 정렬) 왼쪽 끝이 맞는다(왼쪽 정렬).
                nearest = min(range(len(headers)), key=lambda index: min(abs(_center_x(item) - _center_x(headers[index][0])), abs(item["bbox"][0] - headers[index][0]["bbox"][0])))
                columns[nearest].append(item)
            cursor += 1
        for index, (cell, name) in enumerate(headers):
            if name:
                add(name, columns[index], label=cell)
        used.update(cell["id"] for cell, _ in headers)
        row_index = cursor

    # 2. 라벨 열 표 ---------------------------------------------------------------------------
    stacked = sorted((region for region in texts if region["id"] not in used and label_of(region["text"])), key=lambda region: (round(region["bbox"][0] / LABEL_COLUMN_TOLERANCE), _center_y(region)))
    groups: list[list[Region]] = []
    for region in stacked:
        if groups and abs(groups[-1][-1]["bbox"][0] - region["bbox"][0]) <= LABEL_COLUMN_TOLERANCE:
            groups[-1].append(region)
        else:
            groups.append([region])
    for group in groups:
        group.sort(key=_center_y)
        for index, label in enumerate(group):
            center = _center_y(label)
            height = label["vy2"] - label["vy1"]
            gap_up = center - _center_y(group[index - 1]) if index > 0 else None
            gap_down = _center_y(group[index + 1]) - center if index + 1 < len(group) else None
            half_up = (gap_up or gap_down or height * 2.4) / 2
            half_down = (gap_down or gap_up or height * 2.4) / 2
            values = [region for region in texts if region["id"] not in used and region is not label and not label_of(region["text"]) and region["bbox"][0] >= label["bbox"][2] - 2 and center - half_up <= _center_y(region) < center + half_down and not _is_block_marker(compact(region["text"]))]
            if values:
                add(label_of(label["text"]), values, label=label)

    # 3. 값이 아래 줄에 오는 라벨, '라벨: 값' --------------------------------------------------
    for row_index, row in enumerate(rows):
        for cell in row:
            if cell["id"] in used:
                continue
            name = label_of(cell["text"])
            if name:
                if row_index + 1 < len(rows) and not _is_structural(rows[row_index + 1][0]) and rows[row_index + 1][0]["id"] not in used:
                    first = rows[row_index + 1][0]
                    add(name, [first, *continuation(row_index + 1, first["bbox"][0])], label=cell)
                continue
            inline = _split_inline(cell["text"])
            if inline:
                extra = continuation(row_index, cell["bbox"][0], inline[1]) if len(row) == 1 else []
                add(inline[0], extra, label=cell, text=" ".join([inline[1], *(item["text"] for item in extra)]))

    # 4. 문장 ---------------------------------------------------------------------------------
    for name, spec in config.patterns()["slots"].items():
        if name in found or not spec.get("sentence"):
            continue
        pattern = rx(spec["sentence"])
        # 법적 근거 문장은 이미 다른 슬롯 값(예: 괄호 안 '관련 법령에 따라 보관')에 쓰인 줄에서 다시 찾지 않는다.
        hit = next((region for region in texts if pattern.search(compact(region["text"])) and not (name == "legal_basis" and region["id"] in used)), None)
        if hit is not None:
            add(name, [], label=hit, text=hit["text"])
    return [found[name] for name in config.patterns()["slots"] if name in found]


def merge_manual(automatic: Sequence[dict[str, Any]], manual: Sequence[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """수동 슬롯이 같은 종류의 자동 슬롯보다 우선한다."""
    merged = {slot["slot_type"]: dict(slot) for slot in automatic}
    for slot in manual:
        merged[slot["slot_type"]] = dict(slot)
    return merged
