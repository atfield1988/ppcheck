"""의미 슬롯(목적·항목·보유기간·제공받는 자 등) 탐지.

실제 동의 화면에서 쓰이는 네 가지 배치를 지원한다.
  1. 머리글 행 표: [목적 | 항목 | 보유기간] 아래에 값이 열로 놓이고 셀 안에서 줄바꿈된다.
  2. 라벨 열 표: 왼쪽 열에 라벨이 세로로 쌓이고 오른쪽에 값(여러 줄일 수 있음)이 온다.
  3. '라벨: 값' 한 줄.
  4. 문장(동의 거부권, 불이익, 법적 근거).
  5. 문장형 고지의 절('…을 목적으로', '기재해 주신 …을', '해당 개인정보는 … 파기'): 줄바꿈으로 잘린 문장을 이어 붙여 목적·항목·보유기간을 뽑는다.
"""
from __future__ import annotations

import math
import re
from typing import Any, Sequence

from app import config
from app.services.layout_cluster import cluster_rows, item_marker_regions
from app.services.textnorm import compact, marker, marks, normalize, phrase, rx

Region = dict[str, Any]
PARTICLE = re.compile(r"^(은|는|이|가|을|를|에|의|으로|로|과|와|달성|외|내|범위|및|등)")
STRONG_PREFIX = {"purpose", "items", "retention_period", "recipient", "provision_purpose", "overseas_country", "overseas_method"}
MAX_CONTINUATION = 3
LABEL_COLUMN_TOLERANCE = 18.0
# 값이 될 수 없는 기호 영역(CLOSE-GLYPH-VALUE): 글자·숫자가 없는 기호('×'·'√' 등)와 닫기 x 한 글자. 해당 없음을 뜻하는 '-'는 값이다.
CLOSE_GLYPH = re.compile(r"(?!\s*[-–—]+\s*$)[^0-9A-Za-z가-힣ㄱ-ㅎㅏ-ㅣ]+|\s*[xX]\s*")
SENTENCE_END = re.compile(r"[.?!。]$")
SENTENCE_CLOSE = re.compile(r"([.?!。]|다)\s*$")  # 문장이 끝난 줄: 문장부호 또는 종결 어미 '다'(마침표 없는 '…없습니다')
TITLE_MAX = 30  # 문장 절 탐색에서 맨 앞 제목 줄로 보는 최대 글자 수(압축)


def _labels() -> list[tuple[str, re.Pattern[str], re.Pattern[str]]]:
    """(슬롯 이름, 전체 일치, 앞부분 일치). 결합 라벨(combined_slot_labels)은 이름을 '+'로 이어 먼저 둔다('overseas_country+overseas_method')."""
    combined = [("+".join(spec["slots"]), spec["label"]) for spec in config.patterns().get("combined_slot_labels") or []]
    single = [(name, spec["label"]) for name, spec in config.patterns()["slots"].items() if spec.get("label")]
    return [(name, rx(f"^(?:{label})$"), rx(f"^(?:{label})")) for name, label in [*combined, *single]]


def slot_names(name: str) -> list[str]:
    """label_of 가 돌려준 이름의 슬롯 목록(결합 라벨이면 여러 개)."""
    return name.split("+")


def _decorations() -> str:
    """라벨 앞뒤의 장식 기호(→ ▶ ■ ※ · - 등, regex_patterns.yaml normalize.label_decorations)."""
    return "[]()<>-·" + config.patterns()["normalize"].get("label_decorations", "")


# 라벨 앞 번호·가나다('1.'·'2)'·'가.'·'①', LABEL-NUMBERED 2026-12-13 사용자 지시). 뗀 나머지 줄 전체가 라벨일 때만 라벨이다.
ENUMERATOR = re.compile(r"^(?:(?:\d{1,2}|[가-하])[.)]|[①-⑳])")


HANGUL_ORDER = "가나다라마바사아자차카타파하"
NUMBERED = re.compile(r"(\d{1,2})([.)])|([가-하])([.)])|([①-⑳])")
QUALIFIED = re.compile(r"(?P<label>[^()\[\]]*[가-힣])[(\[](?P<word>[^()\[\]]+)[)\]]")


def _number(text: str) -> tuple[str, int] | None:
    """줄 앞 번호의 (모양, 차례): '3. …' → ('0.', 3), '나) …' → ('가)', 2), '② …' → ('①', 2). 번호가 없으면 None."""
    match = NUMBERED.match(compact(text).lstrip(_decorations()))
    if match is None:
        return None
    if match[1]:
        return "0" + match[2], int(match[1])
    if match[3]:
        return ("가" + match[4], HANGUL_ORDER.index(match[3]) + 1) if match[3] in HANGUL_ORDER else None
    return "①", ord(match[5]) - ord("①") + 1


def _next_title(label: Region, line: Region, values: Sequence[Region]) -> bool:
    """번호 붙은 라벨의 값이 끝나는 다음 번호의 제목인가(LABEL-QUALIFIED). 값 안에 같은 모양의 번호 목록이 이미 있으면 그 목록의 줄이다."""
    number, found = _number(label["text"]), _number(line["text"])
    if number is None or found != (number[0], number[1] + 1):
        return False
    return not any((_number(value["text"]) or ("", 0))[0] == number[0] for value in values)


def _qualifies(name: str, word: str) -> bool:
    """라벨(슬롯 name) 뒤 괄호 안의 말(압축 텍스트)이 값이 아니라 그 칸을 설명하는 말인가(LABEL-QUALIFIED, 2026-12-26 사용자 지시)."""
    spec = config.patterns()["label_qualifier"]
    if len(word) > spec["max_length"]:
        return False
    return bool(rx(spec["words"]).fullmatch(word)) or ("retention_period" in slot_names(name) and not rx(spec["period_value"]).search(word))


def label_of(text: str) -> str | None:
    """셀 전체가 슬롯 라벨이면 슬롯 이름. 머리글 앞뒤의 장식 기호('➡ 수집 항목', '▶수집항목')와 앞 번호('2. 수집 항목'), 뒤에 붙은 짧은 괄호('보유기간(근거)')는 떼고 본다."""
    name = _label_name(text)
    match = QUALIFIED.fullmatch(compact(text).rstrip(":")) if name is None else None
    if match is None:
        return name
    head = _label_name(match["label"])
    return head if head and _qualifies(head, match["word"]) else None


def _label_name(text: str) -> str | None:
    decorations = _decorations()
    value = compact(text).strip(decorations).rstrip(":").strip(decorations)
    if not value:
        return None
    for candidate in (value, ENUMERATOR.sub("", value, count=1).strip(decorations)):
        name = next((name for name, full, _ in _labels() if candidate and full.match(candidate)), None)
        if name:
            return name
    return None


def _paren_label(text: str) -> tuple[str, str] | None:
    """'(라벨) 값' — 줄 앞(장식 기호 뒤) 괄호 안 전체가 슬롯 라벨이면 (슬롯 이름, 닫는 괄호 뒤 값)(LABEL-PAREN, 2026-12-13 사용자 지시).
    '(단, …)'·'(예: …)'처럼 괄호 안이 라벨이 아니면 None."""
    normalized = normalize(text)
    body = normalized.lstrip(_decorations().replace("(", "").replace(")", "") + " ")
    if not body.startswith("("):
        return None
    close = body.find(")")
    if close <= 1:
        return None
    name = label_of(body[1:close])
    value = body[close + 1:].strip()
    return (name, value) if name and value else None


def _split_inline(text: str) -> tuple[str, str] | None:
    """'라벨: 값', '(라벨) 값' 또는 '라벨 값'(OCR이 표의 두 칸을 한 행으로 읽은 경우)."""
    paren = _paren_label(text)
    if paren:
        return paren
    normalized = normalize(text)
    if ":" in normalized:
        left, right = normalized.split(":", 1)
        name = label_of(left)
        if name:
            return name, right.strip()
    squeezed = compact(text)
    lead = len(squeezed) - len(squeezed.lstrip(_decorations()))  # 앞의 장식 기호('▶수집 목적 …')
    squeezed = squeezed[lead:]
    for name, _, prefix in _labels():
        if not set(slot_names(name)) <= STRONG_PREFIX:
            continue
        match = prefix.match(squeezed)
        if match and 2 <= len(squeezed) - match.end() and len(match.group(0)) >= 3 and not PARTICLE.match(squeezed[match.end():]):
            remaining, consumed = "", 0
            for index, char in enumerate(normalized):
                if consumed >= lead + len(match.group(0)):
                    remaining = normalized[index:]
                    break
                if not char.isspace():
                    consumed += 1
            remaining = remaining.strip()
            qualifier = re.match(r"[(\[]([^()\[\]]+)[)\]]", remaining)
            if qualifier and _qualifies(name, compact(qualifier[1])):   # '보유 기간(근거) 회원 탈퇴 시까지'
                remaining = remaining[qualifier.end():].strip()
            return (name, remaining) if remaining else None
    return None


def _exact_label(text: str) -> bool:
    """줄 전체가 슬롯 라벨이거나, '라벨: 값'의 라벨 부분이 슬롯 라벨과 정확히 일치하는가(앞부분 일치 _split_inline 의 둘째 경로는 보지 않는다)."""
    if label_of(text):
        return True
    normalized = normalize(text)
    return ":" in normalized and label_of(normalized.split(":", 1)[0]) is not None


def _is_sentence_slot(text: str) -> bool:
    return any(rx(spec["sentence"]).search(text) for spec in config.patterns()["slots"].values() if spec.get("sentence"))


def field_label(region: Region, regions: Sequence[Region]) -> bool:
    """거부권·불이익 문장이 라벨 붙은 칸의 값인가: '동의 거부권: …' 한 줄, 또는 같은 행 왼쪽에 라벨만 있는 칸."""
    if _split_inline(region["text"]) or label_of(region["text"]):
        return bool(_split_inline(region["text"]))
    return any(label_of(other["text"]) and other["bbox"][2] <= region["bbox"][0] and min(other["vy2"], region["vy2"]) > max(other["vy1"], region["vy1"])
               for other in regions if other is not region)


def _is_block_marker(text: str) -> bool:
    if marker("agree_statement").search(text):
        return True
    labelled = marks("mandatory", text) or marks("optional", text) or marker("notice_label").search(text)
    # 표 셀 안의 '[필수]'·'[선택]'만 있는 셀(항목 구분 표시)은 새 블록의 시작이 아니다.
    return bool(labelled) and len(re.sub(r"[\[\]()<>:\s]|필수|선택|안내|고지|알림", "", text)) >= 2


def _is_structural(region: Region) -> bool:
    text = compact(region["text"])
    return bool(_is_sentence_slot(text) or label_of(region["text"]) or _split_inline(region["text"]) or _is_block_marker(text))


def _outside_proviso(before: str, text: str) -> str:
    """text(압축) 중 보유기간 법령 보존 단서('(단, 관계 법령에 … 보관)' 등, phrases.retention_law_proviso)에 덮이지 않은 글자.
    before 는 바로 앞에 이어지는 글(줄바꿈으로 갈린 단서의 앞부분)이다(구조 개선 4단계, 1.0.25)."""
    joined, start = compact(before) + compact(text), len(compact(before))
    covered = [False] * len(joined)
    for match in rx(config.patterns()["phrases"]["retention_law_proviso"]).finditer(joined):
        for index in range(match.start(), match.end()):
            covered[index] = True
    return "".join(char for index, char in enumerate(joined) if index >= start and not covered[index])


def _ad_consent_line(texts: Sequence[Region], index: int) -> bool:
    """광고 수신 동의를 받는 줄인가(AD-CONSENT-CITATION, 2026-12-24 사용자 지시 A-5). 그 줄의 법 조항은 무엇에 대한 동의인지 설명하는 말이다.
    윗줄에서 연 괄호가 닫히지 않았으면 이어진 줄이라 그 줄부터 이어 읽는다."""
    text = compact(texts[index]["text"])
    for start in range(index - 1, max(index - 4, -1), -1):
        above, depth = "".join(compact(region["text"]) for region in texts[start:index]), 0
        for char in above:
            depth = depth + 1 if char == "(" else max(0, depth - 1) if char == ")" else depth
        if depth:
            text = above + text
            break
    return bool(phrase("ad_consent_line").search(text))


def _proviso_tail(before: str, region: Region) -> bool:
    """줄이 앞 줄에 이어지는 법령 보존 단서이고 단서를 빼면 구조(라벨·문장 슬롯·블록 표지)가 남지 않는가."""
    rest = _outside_proviso(before, region["text"])
    if rest == compact(region["text"]):
        return False
    return not _is_structural({"text": rest})


def _center_x(region: Region) -> float:
    return (region["bbox"][0] + region["bbox"][2]) / 2


def _center_y(region: Region) -> float:
    return (region["vy1"] + region["vy2"]) / 2


HEADER_LINES_MAX = 4  # 한 머리글 칸이 갈릴 수 있는 최대 줄 수


def merge_split_labels(texts: Sequence[Region]) -> list[Region]:
    """여러 줄로 나뉜 라벨 칸·머리글 칸('보유' / '기간', '제공받는' / '자')을 한 라벨 영역으로 합친다(4(b), 2026-11-25, 유형 SPLIT-LABEL).

    조건(5단계 C-2 와 같은 원리): 위아래로 붙은 두 줄(사이 간격이 글자 높이 이하, 가로로 겹치고 왼쪽 끝 또는 가운데가 글자 높이 2배 안에서 맞음)이
    각각은 라벨이 아니고, 합친 결과가 기존 슬롯 라벨 어휘와 정확히 일치할 때만. 합친 영역은 윗줄의 id 를 쓰고 모든 줄을 덮는다.
    문구 목록이 아니라 라벨 어휘(label_of)와 위치로만 판별한다.
    윗줄이 '의'로 끝나면('제공받는 자의' / '보유·이용 기간') 이어지는 말이 있는 조각이므로 조각마다 라벨로 읽혀도 합친다
    (SPLIT-LABEL-GENITIVE, 2026-12-21 세트 5 후속 4단계).
    좁은 표의 머리글 행(NARROW-CELL, 2026-12-24 사용자 지시): 같은 높이의 다른 열에 라벨이 있으면 세 줄 이상('제공' / '받는' / '자')이나 아랫줄이
    혼자서도 라벨인 것('제공' / '항목')도 합친다. 머리글마다 줄 수가 달라도 한 행으로 읽히게 그 행의 칸들은 같은 세로 범위로 맞춘다.
    """
    ordered = sorted(texts, key=lambda region: (_center_y(region), region["bbox"][0]))
    consumed: set[str] = set()
    merged: dict[str, Region] = {}

    def join(lines: Sequence[Region]) -> None:
        boxes = [line["bbox"] for line in lines]
        merged[lines[0]["id"]] = {**lines[0], "text": "".join(line["text"] for line in lines), "vy2": lines[-1]["vy2"],
                                  "bbox": [min(box[0] for box in boxes), boxes[0][1], max(box[2] for box in boxes), boxes[-1][3]],
                                  "merged_region_ids": [line["id"] for line in lines[1:]]}
        consumed.update(line["id"] for line in lines[1:])

    for lines in _header_chains(ordered):
        join(lines)
    for upper in ordered:
        genitive = compact(upper["text"]).endswith("의")
        if upper["id"] in consumed or upper["id"] in merged or (label_of(upper["text"]) and not genitive) or re.fullmatch(r"[가-힣]", compact(upper["text"])):
            continue  # 첫 음절만 떨어진 줄('보' / '유기간: …')은 3-0 단계(C-2)가 읽는다(떨어진 글자 줄은 슬롯 영역에 넣지 않음)
        height = upper["vy2"] - upper["vy1"]
        best = None
        for lower in ordered:
            if lower is upper or lower["id"] in consumed or lower["id"] in merged or lower["vy1"] <= upper["vy1"]:
                continue
            gap = lower["vy1"] - upper["vy2"]
            aligned = _overlaps_x(lower, upper) and (abs(lower["bbox"][0] - upper["bbox"][0]) <= height * 2 or abs(_center_x(lower) - _center_x(upper)) <= height * 2)
            if gap > height or not aligned or (label_of(lower["text"]) and not genitive) or not label_of(upper["text"] + lower["text"]):
                continue
            if best is None or lower["vy1"] < best["vy1"]:
                best = lower
        if best is not None:
            join([upper, best])
    kept = [merged.get(region["id"], region) for region in texts if region["id"] not in consumed]
    return _level_header_rows(kept) if merged else kept


def _overlaps_x(a: Region, b: Region) -> bool:
    """가로 범위가 겹치는가. 겹치지 않으면 다른 칸이다."""
    return a["bbox"][0] < b["bbox"][2] and a["bbox"][2] > b["bbox"][0]


def _header_chains(ordered: Sequence[Region]) -> list[list[Region]]:
    """머리글 행의 여러 줄 칸(위에서 아래로). 같은 열에서 이어진 줄들을 이으면 라벨이 되고, 같은 높이의 다른 열에도 라벨이 있을 때만."""
    chains: list[list[Region]] = []
    singles = [region for region in ordered if label_of(region["text"])]
    for upper in ordered:
        if label_of(upper["text"]):
            continue
        lines, best = [upper], None
        while len(lines) < HEADER_LINES_MAX:
            last = lines[-1]
            height = _height(last)
            below = [lower for lower in ordered if 0 < lower["vy1"] - last["vy1"] and _center_y(lower) > last["vy2"] and lower["vy1"] - last["vy2"] <= height
                     and _overlaps_x(lower, last)]
            if len(below) != 1:
                break   # 아래에 줄이 없거나 두 칸에 걸친 줄이다
            lines = [*lines, below[0]]
            if label_of("".join(line["text"] for line in lines)):
                best = lines
        if best is not None:
            chains.append(best)

    def beside(lines: Sequence[Region], other: Sequence[Region]) -> bool:
        left, right = min(line["bbox"][0] for line in lines), max(line["bbox"][2] for line in lines)
        apart = all(line["bbox"][2] <= left or line["bbox"][0] >= right for line in other)
        return apart and other[0]["vy1"] < lines[-1]["vy2"] and other[-1]["vy2"] > lines[0]["vy1"]

    rows = [lines for lines in chains if any(beside(lines, other) for other in [*chains, *([region] for region in singles)])]
    taken: set[str] = set()
    out = []
    for lines in rows:
        if not any(line["id"] in taken for line in lines):
            taken.update(line["id"] for line in lines)
            out.append(lines)
    return out


def _level_header_rows(texts: Sequence[Region]) -> list[Region]:
    """여러 줄 머리글과 같은 높이에 있는 칸들의 세로 범위를 그 행 전체로 맞춘다(머리글마다 줄 수가 달라도 한 행, NARROW-CELL). 라벨이 둘 이상인 행만."""
    level: dict[str, tuple[float, float]] = {}
    for tall in texts:
        if not tall.get("merged_region_ids"):
            continue
        row = [region for region in texts if tall["vy1"] <= _center_y(region) <= tall["vy2"] and (region is tall or region["bbox"][2] <= tall["bbox"][0] or region["bbox"][0] >= tall["bbox"][2])]
        if sum(1 for region in row if label_of(region["text"])) < 2:
            continue
        top, bottom = min(region["vy1"] for region in row), max(region["vy2"] for region in row)
        for region in row:
            known = level.get(region["id"], (top, bottom))
            level[region["id"]] = (min(top, known[0]), max(bottom, known[1]))
    if not level:
        return list(texts)
    out = []
    for region in texts:
        if region["id"] in level:
            top, bottom = level[region["id"]]
            shift = region["vy1"] - region["bbox"][1]
            region = {**region, "vy1": top, "vy2": bottom, "bbox": [region["bbox"][0], top - shift, region["bbox"][2], bottom - shift]}
        out.append(region)
    return out


# 값 끝의 각주 표시('①'·'1)'·'*', FOOTNOTE-SLOT 2026-12-13 사용자 지시). 글자·닫는 괄호 바로 뒤에 붙은 것만(줄 앞 '(1)' 같은 번호는 아님).
TRAILING_MARK = re.compile(r"(?<=[가-힣A-Za-z0-9)\]])([①-⑳]|\*{1,3}|\d{1,2}\))$")


def _strip_mark(text: str, referenced: set[str]) -> str:
    """값 끝의 각주 표시를 뗀다. 원문자·별표는 늘 떼고, '1)' 같은 번호는 그 번호로 시작하는 각주 줄이 블록에 있을 때만 뗀다."""
    value = text.rstrip()
    match = TRAILING_MARK.search(value)
    if match and (not match.group(1)[0].isdigit() or match.group(1) in referenced):
        return value[: match.start()].rstrip()
    return text


def _footnotes(rows: Sequence[Sequence[Region]]) -> tuple[set[str], set[str]]:
    """(각주 문단 영역 id, 본문에서 참조된 각주 표시). 각주 문단 = 앞 줄 끝에 붙은 각주 표시로 시작하는 줄 + 같은 문단에서 이어지는 줄.
    '※' 참고 줄은 거부권 등 문장 슬롯이 쓰는 줄이라 여기서 보지 않는다."""
    marks: set[str] = set()
    ids: set[str] = set()
    head: Region | None = None
    for row in rows:
        for region in row:
            text = normalize(region["text"]).lstrip("-·• ")
            start = next((mark for mark in marks if text.startswith(mark)), None)
            if start is not None:
                ids.add(region["id"])
                head = region
                continue
            if head is not None and len(row) == 1:
                height = head["vy2"] - head["vy1"]
                if 0 <= region["vy1"] - head["vy2"] <= height and abs(region["bbox"][0] - head["bbox"][0]) <= height * 1.5:
                    ids.add(region["id"])
                    head = region
                    continue
            head = None
            match = TRAILING_MARK.search(compact(region["text"]))
            if match:
                marks.add(match.group(1))
    return ids, marks


def detect_slots(texts: Sequence[Region], total_height: float, tables: list[tuple[list[Region], list[list[Region]]]] | None = None) -> list[dict[str, Any]]:
    """블록의 텍스트 영역에서 슬롯을 찾는다. 같은 슬롯은 먼저 나온 것 하나만 채택한다. total_height 는 쓰지 않는다(호출하는 쪽 때문에 남겨 둠).
    tables: 주면 찾은 표마다 (머리글 칸, 열마다 값)을 넣는다. 라벨 열 표는 머리글 칸이 없고 열은 라벨과 값이다(table_cell_ids)."""
    # 닫기 '×' 같은 기호는 고지 칸의 값이 아니다 — 라벨 오른쪽 위의 기호가 값이 되면 아래 줄의 진짜 값을 놓친다(CLOSE-GLYPH-VALUE, 2026-12-21)
    texts = merge_split_labels([region for region in texts if not CLOSE_GLYPH.fullmatch(region["text"] or "")])
    rows = cluster_rows(texts)
    found: dict[str, dict[str, Any]] = {}
    used: set[str] = set()
    # 표 칸·목록 줄 중간의 '필수'·'선택'은 항목 표지라 새 블록의 시작(블록 표지)이 아니다 — 표·라벨 값·이어지는 줄 읽기를 멈추지 않는다(2단계 원리 1)
    items = item_marker_regions(texts)
    # 각주 문단은 슬롯 값이 아니고, 값 끝의 각주 표시는 값에서 뗀다(FOOTNOTE-SLOT, 2026-12-13 사용자 지시 — new_06 '활용①')
    footnotes, marks = _footnotes(rows)
    referenced = {mark for mark in marks if any(normalize(region["text"]).lstrip("-·• ").startswith(mark) for region in texts if region["id"] in footnotes)}

    def block_marker(region: Region) -> bool:
        return id(region) not in items and _is_block_marker(compact(region["text"]))

    def structural(region: Region) -> bool:
        text = compact(region["text"])
        return bool(_is_sentence_slot(text) or label_of(region["text"]) or _split_inline(region["text"]) or block_marker(region))

    def add(name: str, values: Sequence[Region], label: Region | None = None, text: str | None = None, extra: dict[str, Any] | None = None) -> None:
        if all(slot in found for slot in slot_names(name)):
            return
        ordered = sorted(values, key=lambda region: (_center_y(region), region["bbox"][0]))
        value = text if text is not None else " ".join(_strip_mark(region["text"], referenced) for region in ordered)
        regions = ([label] if label is not None else []) + list(ordered)
        if not value and not regions:
            return
        # 결합 라벨('이전되는 국가, 시기 및 방법')은 같은 값을 슬롯마다 채운다(배치 3 Q2). 이미 채운 슬롯은 건너뛴다.
        for slot in slot_names(name):
            if slot not in found:
                found[slot] = {"slot_type": slot, "value": normalize(value), "region_ids": list(dict.fromkeys(region["id"] for region in regions)), "source": "automatic", **(extra or {})}
        used.update(region["id"] for region in regions)

    def continuation(row_index: int, start_x: float, label: Region, values: Sequence[Region] = (), opened: str = "") -> list[Region]:
        extra: list[Region] = []
        text = opened
        for row in rows[row_index + 1: row_index + 1 + MAX_CONTINUATION]:
            unclosed = text.count("(") > text.count(")")  # 괄호가 열린 채 줄이 바뀌면 다음 줄도 같은 값이다
            # 법령 보존 단서 줄('시까지(단, 관계법령에 … 따라 보관)')은 '법령에 따라 보관'이 법적 근거 문장처럼 보여도 앞 값의 이어짐이다(1.0.25)
            if len(row) != 1 or row[0]["id"] in used or row[0]["id"] in footnotes or row[0]["bbox"][0] < start_x - 6 or _next_title(label, row[0], [*values, *extra]) or (structural(row[0]) and not unclosed and not _proviso_tail(text, row[0])):
                break
            extra.append(row[0])
            text += row[0]["text"]
        return extra

    def sentence_lines(hit: Region, blocked: set[str], pattern: re.Pattern[str]) -> list[Region]:
        """hit 줄이 든 문장의 줄들(위에서 아래로). 거부권·불이익 문장 슬롯(slots.*.sentence_span, R3 판독 2026-11-24)에 쓴다.

        같은 문단의 줄 = 한 줄에 글자 영역이 하나뿐이고, 줄 간격이 행 높이 이하이며, 왼쪽 끝이 맞거나 글머리 들여쓰기만큼(글자 높이
        1.5배 이내) 들어간 줄. 위로는 앞 줄이 문장부호로 끝나거나, 라벨·'라벨: 값'·블록 표지 줄이거나, 이미 다른 슬롯이 쓴 줄이거나,
        지금 줄이 글머리로 시작하면 멈춘다. 아래로는 지금 줄이 문장부호(또는 종결 어미 '다')로 끝나거나 다음 줄이 그런 줄·글머리 줄이면 멈춘다.
        blocked: 표·라벨 단계(1~3단계)가 값으로 쓴 줄. 같은 문장의 다른 문장 슬롯(거부권 줄 ↔ 불이익 줄)이 쓴 줄은 막지 않는다.
        pattern: 슬롯 문장 정규식. hit 줄 안에서 일치 위치 앞에 문장부호가 있으면 문장이 그 줄 가운데서 시작한 것이라 위로 붙이지 않는다.
        """
        index = next((i for i, row in enumerate(rows) if any(region is hit for region in row)), None)
        if index is None or len(rows[index]) != 1:
            return [hit]
        bullets = rx(config.patterns().get("sentence_clauses", {}).get("bullets", r"^[·※\-*]"))

        def plain(region: Region) -> bool:
            return not (region["id"] in blocked or label_of(region["text"]) or _split_inline(region["text"]) or block_marker(region))

        def same_paragraph(upper: Region, lower: Region) -> bool:
            height = upper["vy2"] - upper["vy1"]
            return (lower["vy1"] - upper["vy2"] <= height and upper["bbox"][0] - 6 <= lower["bbox"][0] <= upper["bbox"][0] + max(6.0, height * 1.5))

        lines = [hit]
        head = compact(hit["text"])
        match = pattern.search(head)
        upward = [] if match and re.search(r"[.?!。]", head[: match.start()]) else rows[max(0, index - MAX_CONTINUATION): index]
        for row in reversed(upward):
            top = lines[0]
            if len(row) != 1 or bullets.match(normalize(top["text"])) or SENTENCE_CLOSE.search(normalize(row[0]["text"])) or not plain(row[0]) or not same_paragraph(row[0], top):
                break
            lines.insert(0, row[0])
        for row in rows[index + 1: index + 1 + MAX_CONTINUATION]:
            bottom = lines[-1]
            if SENTENCE_CLOSE.search(normalize(bottom["text"])) or len(row) != 1 or bullets.match(normalize(row[0]["text"])) or not plain(row[0]) or not same_paragraph(bottom, row[0]):
                break
            lines.append(row[0])
        return lines

    # 1. 머리글 행 표 -------------------------------------------------------------------------
    def split_headers(row_index: int) -> list[tuple[Region, str]]:
        """머리글 행의 라벨 셀. 좁은 열에서 두 줄로 나뉜 머리글('보유 및 이용' / '기간')은 아래 줄과 합쳐 읽는다."""
        found_headers, unders = [], []
        below = rows[row_index + 1] if row_index + 1 < len(rows) else []
        for cell in rows[row_index]:
            name = label_of(cell["text"])
            if not name:
                under = next((item for item in below if item["bbox"][0] < cell["bbox"][2] and item["bbox"][2] > cell["bbox"][0] and label_of(cell["text"] + item["text"])), None)
                if under is not None:
                    name = label_of(cell["text"] + under["text"])
                    unders.append(under["id"])
            if name:
                found_headers.append((cell, name))
        if len(found_headers) >= 2:  # 머리글 행 표로 채택될 때만 아래 줄을 쓴 것으로 표시한다(표가 아니면 다른 단계가 읽는다, 5단계 C-2)
            used.update(unders)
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
            if sum(1 for item in below if label_of(item["text"])) >= 2 or any(block_marker(item) for item in below):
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
        body = [region for row in rows[row_index + 1: cursor] for region in row]
        bottom = min((region["vy1"] for region in rows[cursor]), default=math.inf) if cursor < len(rows) else math.inf
        for index, (cell, name) in enumerate(headers):
            if name:
                add(name, columns[index], label=cell, extra={**_wrapped_cells(columns[index], cell, bottom), **_blank_cells([header for header, _ in headers], columns, index, body, bottom), **(_value_rows([header for header, _ in headers], columns, index, bottom, referenced) if "retention_period" in slot_names(name) else {})})
        used.update(cell["id"] for cell, _ in headers)
        if tables is not None:
            tables.append(([header for header, _ in headers], [columns[index] for index in range(len(headers))]))
        row_index = cursor

    # 2. 라벨 열 표 ---------------------------------------------------------------------------
    stacked = sorted((region for region in texts if region["id"] not in used and label_of(region["text"])), key=lambda region: (round(region["bbox"][0] / LABEL_COLUMN_TOLERANCE), _center_y(region)))
    groups: list[list[Region]] = []
    for region in stacked:
        # 왼쪽 끝이나 가운데가 맞는 라벨은 한 라벨 열이다(가운데 정렬 라벨 칸, LABEL-COLUMN-CENTER 2026-12-21 — 머리글 행 표의 열 배정과 같은 기준)
        column = next((group for group in groups if any(abs(other["bbox"][0] - region["bbox"][0]) <= LABEL_COLUMN_TOLERANCE
                                                        or abs(_center_x(other) - _center_x(region)) <= LABEL_COLUMN_TOLERANCE for other in group)), None)
        if column is not None:
            column.append(region)
        else:
            groups.append([region])
    for group in groups:
        group.sort(key=_center_y)
        assigned: dict[str, list[Region]] = {}
        for index, label in enumerate(group):
            center = _center_y(label)
            height = label["vy2"] - label["vy1"]
            gap_up = center - _center_y(group[index - 1]) if index > 0 else None
            gap_down = _center_y(group[index + 1]) - center if index + 1 < len(group) else None
            half_up = (gap_up or gap_down or height * 2.4) / 2
            half_down = (gap_down or gap_up or height * 2.4) / 2
            assigned[label["id"]] = [region for region in texts if region["id"] not in used and region["id"] not in footnotes and region is not label and not label_of(region["text"]) and _right_of(label, region) and center - half_up <= _center_y(region) < center + half_down and not block_marker(region)]
        _cell_assign(group, assigned)
        for label in group:
            if assigned[label["id"]]:
                add(label_of(label["text"]), assigned[label["id"]], label=label)
        if tables is not None and any(assigned.values()):
            tables.append(([], [group, [region for label in group for region in assigned[label["id"]]]]))

    # 3-0. 라벨 첫 글자가 떨어진 줄(5단계 C-2): OCR이 '보' / '유/이용기간: …'처럼 라벨 첫 음절을 따로 읽으면, 이어 붙인 라벨이
    # 기존 슬롯 라벨 어휘와 정확히 일치하고 아래 줄만으로는 라벨이 아닐 때 그 라벨로 읽는다(머리글 두 줄 합치기 split_headers 와 같은 원리).
    # 떨어진 한 글자 줄은 슬롯 영역에 넣지 않는다.
    joined: dict[str, str] = {}
    for row_index, row in enumerate(rows[:-1]):
        one, below = (row[0] if len(row) == 1 else None), rows[row_index + 1][0]
        if one is None or one["id"] in used or below["id"] in used or not re.fullmatch(r"[가-힣]", compact(one["text"])):
            continue
        height = max(one["vy2"] - one["vy1"], below["vy2"] - below["vy1"])
        # '바로 아래 줄': 사이 간격이 목록 항목 간격(글자 높이의 2배) 이하이고 왼쪽 끝이 맞는다
        if below["vy1"] - one["vy2"] > height * 2 or abs(below["bbox"][0] - one["bbox"][0]) > height * 2:
            continue
        combined = compact(one["text"]) + normalize(below["text"])
        if _exact_label(combined) and not _exact_label(below["text"]):
            joined[below["id"]] = combined
            used.add(one["id"])

    # 3. 값이 아래 줄에 오는 라벨, '라벨: 값' --------------------------------------------------
    for row_index, row in enumerate(rows):
        for cell in row:
            if cell["id"] in used:
                continue
            cell = {**cell, "text": joined[cell["id"]]} if cell["id"] in joined else cell
            name = label_of(cell["text"])
            if name:
                if row_index + 1 < len(rows) and not structural(rows[row_index + 1][0]) and rows[row_index + 1][0]["id"] not in used and not _next_title(cell, rows[row_index + 1][0], []):
                    first = rows[row_index + 1][0]
                    add(name, [first, *continuation(row_index + 1, first["bbox"][0], cell, [first])], label=cell)
                continue
            inline = _split_inline(cell["text"])
            if inline:
                extra = continuation(row_index, cell["bbox"][0], cell, opened=inline[1]) if len(row) == 1 else []
                add(inline[0], extra, label=cell, text=" ".join([inline[1], *(item["text"] for item in extra)]))

    structured = set(used)  # 1~3단계(표·라벨)가 값으로 쓴 영역. 5단계 문장 절은 이 영역을 다시 읽지 않는다.

    # 4. 문장 ---------------------------------------------------------------------------------
    previous_text = {region["id"]: (texts[index - 1]["text"] if index else "") for index, region in enumerate(texts)}
    for name, spec in config.patterns()["slots"].items():
        if name in found or not spec.get("sentence"):
            continue
        pattern = rx(spec["sentence"])
        # 법적 근거 문장은 이미 다른 슬롯 값(예: 괄호 안 '관련 법령에 따라 보관')에 쓰인 줄에서 다시 찾지 않는다.
        # 보유기간의 법령 보존 단서(앞 줄에서 이어진 것 포함) 속 '법령에 따라 보관'도 처리의 법적 근거가 아니다(1.0.25, #24). 광고 수신 동의 줄의 조항도 아니다(AD-CONSENT-CITATION).
        hit = next((region for index, region in enumerate(texts) if pattern.search(compact(region["text"])) and not (name == "legal_basis" and (
            region["id"] in used or _ad_consent_line(texts, index) or not pattern.search(_outside_proviso(previous_text[region["id"]], region["text"]))))), None)
        if hit is None and spec.get("sentence_span"):   # 찾는 말이 줄 사이에서 갈린 문장('이용하실 수' / '있습니다')은 이어서 본다(REFUSAL-RESULT-FORMS)
            hit = next((region for region in texts if region["id"] not in structured and pattern.search(compact("".join(line["text"] for line in sentence_lines(region, structured, pattern))))), None)
        if hit is not None:
            if spec.get("sentence_span"):
                lines = sentence_lines(hit, structured, pattern)
                add(name, [line for line in lines if line is not hit], label=hit, text=" ".join(line["text"] for line in lines))
            else:
                add(name, [], label=hit, text=hit["text"])

    # 5. 문장형 고지의 절 ------------------------------------------------------------------------
    clauses = config.patterns().get("sentence_clauses") or {}
    missing = [name for name in clauses.get("slots", {}) if name not in found]
    if missing:
        free = [region for region in texts if region["id"] not in structured]
        for sentence, spans in _sentences(free, rx(clauses["bullets"])):
            for name in missing:
                if name in found:
                    continue
                hit = _clause(sentence, name, clauses)
                if hit is None:
                    continue
                start, end, value = hit
                regions = [region for begin, finish, region in spans if begin < end and finish > start]
                if regions:
                    found[name] = {"slot_type": name, "value": value, "region_ids": list(dict.fromkeys(region["id"] for region in regions)), "source": "automatic", "layout": "sentence"}
                    used.update(region["id"] for region in regions)
    return [found[name] for name in config.patterns()["slots"] if name in found]


def _sentences(regions: Sequence[Region], bullets: re.Pattern[str]) -> list[tuple[str, list[tuple[int, int, Region]]]]:
    """읽는 순서대로 줄을 공백 하나로 이어 붙인 문장 묶음과 각 영역의 글자 범위.

    글머리 기호로 시작하는 줄, 문장부호(. ? !)로 끝난 줄의 다음 줄에서 새 묶음을 연다. 맨 앞의 짧은 제목 줄(문장부호 없음)은 따로 둔다.
    """
    groups: list[tuple[str, list[tuple[int, int, Region]]]] = []
    text, spans = "", []
    for row_index, row in enumerate(cluster_rows(regions)):
        for region in row:
            value = normalize(region["text"])
            if not value:
                continue
            title_ended = row_index == 1 and len(spans) == 1 and len(compact(text)) <= TITLE_MAX and not SENTENCE_END.search(text)
            if text and (bullets.match(value) or SENTENCE_END.search(text) or title_ended):
                groups.append((text, spans))
                text, spans = "", []
            text += " " if text else ""
            spans.append((len(text), len(text) + len(value), region))
            text += value
    if text:
        groups.append((text, spans))
    return groups


def _clause(sentence: str, name: str, clauses: dict[str, Any]) -> tuple[int, int, str] | None:
    """문장 묶음에서 슬롯 값(시작, 끝, 값). 값이 일반 명사뿐이거나(exclude) 보유기간에 기간·기산점 신호가 없으면 버린다."""
    exclude = rx(clauses["exclude"])
    signal = clauses.get("signal", {}).get(name)
    for pattern in clauses["slots"][name]:
        for match in rx(pattern).finditer(sentence):
            start, end = match.span("value")
            value = sentence[start:end]
            stripped = value.lstrip(" ▸▹▶►▷➡➔→·※-*")
            at_head = not sentence[:start].strip(" ▸▹▶►▷➡➔→·※-*") or bool(SENTENCE_END.search(sentence[:start].rstrip()))
            subject = rx(clauses["subject"]).match(stripped) if at_head and clauses.get("subject") else None
            if subject:  # 문장 머리부터 잡은 값의 주어('회사는 ', '해당 개인정보는 ')는 값이 아니다
                stripped = stripped[subject.end():]
            start += len(value) - len(stripped)
            value = stripped.strip()
            if len(compact(value)) < 2 or exclude.search(compact(value)) or (signal and not rx(signal).search(compact(value))):
                continue
            return start, start + len(value), value
    return None


TABLE_SLOTS = ("purpose", "items", "retention_period")


def table_group_slots(texts: Sequence[Region], tables: list[list[tuple[list[Region], list[list[Region]]]]] | None = None) -> list[list[dict[str, Any]]]:
    """블록 글줄을 표 단위로 나눠 표마다 슬롯을 찾는다(실사용 점검 의견 8 양호 HTML 합치기, 2차 의견 1 판정·사유).

    이미 나온 슬롯의 라벨(줄 전체가 라벨 또는 '라벨: 값')이 다시 나오면 새 표다. 경계는 앞 표의 마지막 라벨 줄과 새 라벨 줄 사이 줄 간격 중
    가장 큰 곳(값 첫 줄이 라벨보다 위에 있는 표 대응, 같으면 앞쪽). 반환: 표마다 detect_slots 결과.
    tables: 주면 조각마다 detect_slots 가 찾은 표의 목록을 넣는다(양호 HTML 의 목적별 행)."""
    # 갈린 라벨 조각('제공받는 자의')을 다른 라벨의 재등장으로 읽지 않게 합쳐서 본다(detect_slots 와 같은 라벨, SPLIT-LABEL-GENITIVE)
    lines = sorted(merge_split_labels(texts), key=lambda region: (region["vy1"], region["bbox"][0], region["id"]))
    if not lines:
        return []

    def label(region: Region) -> list[str]:
        name = label_of(region["text"]) or ((_split_inline(region["text"]) or (None, ""))[0])
        return slot_names(name) if name else []

    starts, seen, last = [0], set(), None
    for index, region in enumerate(lines):
        names = set(label(region))
        if not names:
            continue
        if names & seen and last is not None:
            # 머리글 행 표: 새 라벨과 같은 행에 라벨 칸이 둘 이상이면 그 행의 시작이 새 표다(값 행과 머리글 행의 간격이 같아도 값 행을 앞 표에 둔다).
            row = [k for k in range(last + 1, len(lines)) if _same_row(lines[k], region)]
            if sum(1 for k in row if label(lines[k])) >= 2:
                start = min(row)
            else:
                start = max(range(last, index), key=lambda k: (lines[k + 1]["vy1"] - lines[k]["vy2"], -k)) + 1
            starts.append(start)
            seen = {name for line in lines[start:index] for name in label(line)}
        seen |= names
        last = index
    bounds = [*starts, len(lines)]
    height = max(region["vy2"] for region in lines)
    out = []
    for start, end in zip(bounds, bounds[1:]):
        if end > start:
            found: list[tuple[list[Region], list[list[Region]]]] = []
            out.append(detect_slots(lines[start:end], height, tables=found))
            if tables is not None:
                tables.append(found)
    return out


def _blank_cells(headers: Sequence[Region], columns: dict[int, list[Region]], index: int, body: Sequence[Region], bottom: float) -> dict[str, Any]:
    """머리글 행 표의 한 열에서 값이 빈 칸(BLANK-CELL, 2026-12-23 사용자 결정 Q4). 열 전체가 비면 {"blank": True},
    일부 행만 비면 {"blank_rows": [{"row": 표의 몇 번째 행, "label": 그 행 첫 칸의 글자}]}, 빈 칸이 없으면 {}.

    일부 행은 표 선으로 나뉜 칸(visual_features.column_cells)이 있을 때만 본다 — 선이 없으면 위아래로 합쳐진 칸과 구분할 수 없다.
    body: 표의 값 글자, bottom: 표 다음 줄의 위 끝(표 아래의 다른 선을 칸으로 읽지 않는다)."""
    last = len(headers) - 1
    centers = [_center_x(header) for header in headers]
    cells = [_table_cells(header, bottom) for header in headers]

    def inside(cell: tuple[float, float, float, float], region: Region) -> bool:
        return cell[1] <= _center_y(region) <= cell[3]

    def bounded(cell: tuple[float, float, float, float]) -> bool:
        return (cell[0] > -math.inf or index == 0) and (cell[2] < math.inf or index == last)

    def overlaps(cell: tuple[float, float, float, float], region: Region) -> bool:
        """옆 칸과 한 줄로 읽힌 글자도 이 칸에 걸치면 값이 있는 것이다."""
        return min(cell[2], region["bbox"][2]) - max(cell[0], region["bbox"][0]) > (region["vy2"] - region["vy1"]) / 2

    def merged(cell: tuple[float, float, float, float]) -> bool:
        return cell[0] > -math.inf and cell[2] < math.inf and sum(cell[0] <= center <= cell[2] for center in centers) >= 2   # 옆 칸과 합쳐진 칸

    own = {id(region) for region in columns[index]}
    if own and not any(cells):
        return _unseen_rows(columns, index)
    if not own:
        if any(merged(cell) and any(inside(cell, region) for region in body) for cell in cells[index]):
            return {}
        return {"blank": True}   # 비어 있든 옆 칸 글자에 붙어 읽혔든 이 열의 값은 읽지 못한 것이다(UNREAD-COLUMN, 2026-12-24 사용자 지시)
    tops = _row_tops(cells, _height(headers[index]) / 2)
    rows = []
    for cell in cells[index]:
        beside = [region for region in body if inside(cell, region)]
        if merged(cell) or any(overlaps(cell, region) if bounded(cell) else id(region) in own for region in beside):
            continue
        filled = [column for column in sorted(columns) if any(region is other for region in beside for other in columns[column])]
        # 세로선이 없는 표는 표 아래의 다른 글이 한 열로 읽혔을 수 있으므로 다른 열이 둘 이상 차 있을 때만 그 행의 칸이 비었다고 본다
        if len(filled) < (1 if bounded(cell) else 2):
            continue
        label = " ".join(region["text"] for region in sorted((region for region in beside if any(region is other for other in columns[filled[0]])), key=lambda region: (_center_y(region), region["bbox"][0])))
        rows.append({"row": _row_number(tops, cell), "label": normalize(label)})
    return {"blank_rows": rows} if rows else {}


def _unseen_rows(columns: dict[int, list[Region]], index: int) -> dict[str, Any]:
    """표 선이 없는 표에서 다른 열에는 값이 있는데 이 열에는 그 높이에 값이 없는 행이 있으면 {"unseen_rows": True} — 빈 칸인지 위아래로 합쳐진 칸인지 알 수 없다(UNRULED-ROWS,
    2026-12-24 사용자 결정). 행은 다른 열이 둘 이상(열이 둘뿐인 표는 하나) 차 있을 때만 인정한다 — 표 아래의 다른 글이 한 열로 읽혔을 수 있다."""
    others = [column for column in sorted(columns) if column != index]

    def filled(column: int, top: float, bottom: float) -> bool:
        return any(top <= _center_y(region) < bottom for region in columns[column])

    def row_tops(values: Sequence[Region]) -> list[float]:
        """새 행일 수 있는 곳(앞 줄과 줄 간격보다 더 떨어진 줄)의 위 끝."""
        tops, bottom = [], -math.inf
        for region in sorted(values, key=lambda region: (_center_y(region), region["bbox"][0])):
            if region["vy1"] - bottom > LINE_GAP_MAX * _height(region):
                tops.append(region["vy1"])
            bottom = max(bottom, region["vy2"])
        return tops

    for column in others:
        tops = row_tops(columns[column])
        if len(tops) < 2:
            continue
        for top, following in zip(tops, [*tops[1:], math.inf]):
            if not filled(index, top, following) and sum(filled(other, top, following) for other in others) >= min(2, len(others)):
                return {"unseen_rows": True}
    return {}


def _wrapped_cells(own: Sequence[Region], header: Region, bottom: float) -> dict[str, Any]:
    """머리글 행 표의 한 열에서 여러 줄로 갈린 칸마다 그 줄들의 영역 id {"cells": [[id, …], …]}(NARROW-CELL, 2026-12-24 사용자 지시).
    칸은 표 선으로 나뉜 것, 표 선이 없으면 줄 간격으로 분명히 나뉜 것만. 없으면 {}."""
    bounds = _table_cells(header, bottom)
    ordered = sorted(own, key=lambda region: (_center_y(region), region["bbox"][0]))
    cells = [[region for region in ordered if cell[1] <= _center_y(region) <= cell[3] and cell[0] <= _center_x(region) <= cell[2]] for cell in bounds] if bounds else _spaced_cells(own)
    wrapped = [[region["id"] for region in cell] for cell in cells if len(cell) >= 2]
    return {"cells": wrapped} if wrapped else {}


def _value_rows(headers: Sequence[Region], columns: dict[int, list[Region]], index: int, bottom: float, referenced: set[str]) -> dict[str, Any]:
    """머리글 행 표의 한 열을 행으로 나눈 값 {"rows": [{"row": 몇 번째 행, "value": 값, "region_ids": [...]}]}(RETENTION-ROWS, 2026-12-24 사용자 지시).
    행 경계를 확실히 알 때만 넣는다 — ① 표 선으로 나뉜 칸마다 값이 있고 칸 밖의 값이 없음 ② 표 선이 없으면 첫 열의 칸과 이 열의 칸이 하나씩 짝을 이룸.
    표 선이 없고 행 경계를 모르면 줄마다 나눈 {"loose": [{"value": 값, "region_ids": [...]}]}(UNRULED-ROWS, 2026-12-24 사용자 결정)."""
    own = sorted(columns[index], key=lambda region: (_center_y(region), region["bbox"][0]))
    cells = [_table_cells(header, bottom) for header in headers]
    centers = [_center_x(header) for header in headers]
    groups: list[tuple[int, list[Region]]] = []
    if cells[index]:
        tops = _row_tops(cells, _height(headers[index]) / 2)
        placed = 0
        for cell in cells[index]:
            members = [region for region in own if cell[1] <= _center_y(region) <= cell[3]]
            if members and cell[0] > -math.inf and cell[2] < math.inf and sum(cell[0] <= center <= cell[2] for center in centers) >= 2:
                return {}   # 옆 칸과 합쳐진 칸의 글자가 섞여 있다
            if members:
                placed += len(members)
                groups.append((_row_number(tops, cell), members))
        if placed != len(own):
            return {}
    elif not any(cells):
        groups = _paired_rows(columns[0], own) if index > 0 else []

    def value(members: Sequence[Region]) -> dict[str, Any]:
        return {"value": normalize(" ".join(_strip_mark(region["text"], referenced) for region in members)), "region_ids": [region["id"] for region in members]}

    if len(groups) >= 2:
        return {"rows": [{"row": row, **value(members)} for row, members in groups]}
    lines: list[list[Region]] = []
    for region in own if not any(cells) else []:
        if lines and _same_row(lines[-1][0], region):
            lines[-1].append(region)
        else:
            lines.append([region])
    return {"loose": [value(sorted(line, key=lambda region: region["bbox"][0])) for line in lines]} if len(lines) >= 2 else {}


def _paired_rows(first_column: Sequence[Region], own: Sequence[Region]) -> list[tuple[int, list[Region]]]:
    """표 선이 없는 표에서 첫 열의 칸과 하나씩 짝을 이루는 칸 [(몇 번째 행, 그 칸의 글자)]. 짝이 맞지 않으면 []."""
    first, second = _spaced_cells(first_column), _spaced_cells(own)
    if not first or not second or len(first) != len(second) or any(ROW_CONTINUES.match(normalize(cell[0]["text"])) for cell in second[1:]):
        return []
    spans = [[(min(region["vy1"] for region in cell), max(region["vy2"] for region in cell)) for cell in column] for column in (first, second)]
    if any((left[0] < right[1] and right[0] < left[1]) != (row == other) for row, left in enumerate(spans[0]) for other, right in enumerate(spans[1])):
        return []
    return list(enumerate(second, start=1))


# 앞 줄에 딸린 줄의 머리: 단서·참고·각주·괄호 설명. 표 선이 없는 표에서 새 행으로 보지 않는다.
ROW_CONTINUES = re.compile(r"[-·•\s]*(\(|단[,\s]|다만|※|\*)")
LINE_GAP_MAX, ROW_GAP_MIN = 0.5, 0.8   # 글자 높이 대비 간격: 이하면 한 칸의 이어진 줄, 이상이면 다른 칸(그 사이는 알 수 없음)


def _spaced_cells(values: Sequence[Region]) -> list[list[Region]]:
    """세로 간격으로 나눈 칸. 간격이 줄 간격인지 행 간격인지 분명하지 않은 곳이 하나라도 있으면 빈 목록."""
    cells: list[list[Region]] = []
    for region in sorted(values, key=lambda region: (_center_y(region), region["bbox"][0])):
        if not cells:
            cells.append([region])
            continue
        gap = (region["vy1"] - max(item["vy2"] for item in cells[-1])) / min(_height(region), _height(cells[-1][-1]))
        if gap <= LINE_GAP_MAX:
            cells[-1].append(region)
        elif gap >= ROW_GAP_MIN:
            cells.append([region])
        else:
            return []
    return cells


def _row_tops(cells: Sequence[Sequence[tuple[float, float, float, float]]], tolerance: float) -> list[float]:
    """표의 행마다 위 끝(모든 열의 칸에서 모은다)."""
    tops: list[float] = []
    for top in sorted(cell[1] for column in cells for cell in column):
        if not tops or top - tops[-1] > tolerance:
            tops.append(top)
    return tops


def _row_number(tops: Sequence[float], cell: tuple[float, float, float, float]) -> int:
    return max(position for position, top in enumerate(tops, start=1) if top <= cell[1])


def _table_cells(header: Region, bottom: float) -> list[tuple[float, float, float, float]]:
    """머리글 아래 열의 칸(이어 붙인 좌표). 표 다음 줄까지 걸친 칸은 표의 칸이 아니다."""
    shift = header["vy1"] - header["bbox"][1]
    cells = [(-math.inf if x1 is None else x1, y1 + shift, math.inf if x2 is None else x2, y2 + shift) for x1, y1, x2, y2 in (header.get("visual_features") or {}).get("column_cells", [])]
    return [cell for cell in cells if cell[3] <= bottom + _height(header) / 2]


def table_cell_ids(texts: Sequence[Region], button: re.Pattern[str]) -> set[str]:
    """머리글 행 표·라벨 열 표의 칸에 든 글자 영역의 id(TABLE-CELL-NOT-BUTTON, 2026-12-24 사용자 지시). button: 버튼 글자(그 줄에 홀로 있거나 버튼끼리만 있으면 표 아래의 버튼).

    detect_slots 는 표 바로 아래의 줄도 가까운 열의 값으로 읽으므로 다음 중 하나일 때만 표의 칸으로 본다.
    ① 표 선으로 나뉜 그 열의 칸 안에 있다 ② 다른 열의 글자와 같은 높이에 있다(그 줄이 모두 버튼 글자면 아님) ③ 표의 칸 바로 아래에 줄 간격만큼만 떨어져 이어진다
    ④ 표 선이 없는 표에서 앞 행과의 간격이 표의 행 간격과 같고 버튼 글자가 아니다(옆 칸이 위 행과 합쳐진 마지막 행)."""
    found: list[tuple[list[Region], list[list[Region]]]] = []
    detect_slots(texts, 0.0, found)
    ids: set[str] = set()
    for headers, columns in found:
        cells = [*headers, *(region for column in columns for region in column)] if not headers else list(headers)
        if headers:
            cells += _header_table_cells(headers, columns, button)
        left, right = min(region["bbox"][0] for region in cells), max(region["bbox"][2] for region in cells)
        inside = {region["id"] for region in cells}
        for region in sorted(texts, key=_center_y):
            if region["id"] in inside:
                continue
            above = [cell for cell in cells if _overlaps_x(cell, region) and cell["vy2"] <= _center_y(region)]
            beside = CLOSE_GLYPH.fullmatch(region["text"] or "") and left <= _center_x(region) <= right and any(_same_row(cell, region) for cell in cells)   # 표 안의 '×'는 값이 아니어도 칸의 글자다
            if beside or (above and region["vy1"] - max(cell["vy2"] for cell in above) <= LINE_GAP_MAX * min(_height(region), min(_height(cell) for cell in above))):
                inside.add(region["id"])
                cells.append(region)
        ids |= inside | {merged for region in cells for merged in region.get("merged_region_ids", [])}
    return ids


def _header_table_cells(headers: Sequence[Region], columns: Sequence[Sequence[Region]], button: re.Pattern[str]) -> list[Region]:
    """머리글 행 표에서 열의 값으로 읽은 글자 중 표의 칸에 든 것(table_cell_ids ①·②·④)."""
    placed = sorted(((region, index) for index, column in enumerate(columns) for region in column), key=lambda item: (item[0]["vy1"], item[0]["bbox"][0]))
    ruled = [_own_cells(header, placed[0][0]["vy1"]) if placed else [] for header in headers]
    cells: list[Region] = []
    bottom, pitch = max(header["vy2"] for header in headers), 0.0
    for region, index in placed:
        row = [other for other, column in placed if column != index and other["vy1"] < region["vy2"] and other["vy2"] > region["vy1"]]
        worded = all(button.fullmatch(compact(other["text"])) for other in (region, *row))
        gap = region["vy1"] - bottom
        if any(cell[1] <= _center_y(region) <= cell[3] for cell in ruled[index]):
            known = True
        elif cells and worded:
            known = False
        else:
            known = bool(row) or not cells or (not any(ruled) and gap <= pitch + _height(region) / 4)
        if known:
            pitch = max(pitch, gap)
            bottom = max(bottom, region["vy2"])
            cells.append(region)
    return cells


def _own_cells(header: Region, first: float) -> list[tuple[float, float, float, float]]:
    """표 선으로 나뉜 그 열의 칸(첫 값 줄 위에서 시작해 끊기지 않고 이어지고 옆 세로선의 자리가 같은 것). 표 아래의 상자(버튼 테두리)는 표와 떨어져 있어 빠진다.
    first: 표의 첫 값 줄의 위 끝."""
    out: list[tuple[float, float, float, float]] = []
    slack, bottom = _height(header) / 2, None
    for cell in _table_cells(header, math.inf):
        if (cell[1] > first if bottom is None else cell[1] - bottom > slack):
            break
        bottom = cell[3]
        same = not out or all(cell[side] == out[0][side] or abs(cell[side] - out[0][side]) <= slack for side in (0, 2))
        if not same and not (cell[0] <= out[0][0] and cell[2] >= out[0][2] and cell[0] > -math.inf and cell[2] < math.inf):
            break   # 옆 칸과 합쳐진 칸(더 넓은 칸)은 건너뛰고 그 아래를 계속 본다
        if same:
            out.append(cell)
    return out


def _height(region: Region) -> float:
    return region["vy2"] - region["vy1"]


def _cell_assign(labels: Sequence[Region], assigned: dict[str, list[Region]]) -> None:
    """라벨 열 표의 값 줄을 값 칸 단위로 다시 배정한다(FOOTNOTE-SLOT, 2026-12-13). 줄 간격 없이(글자 높이 절반 이하) 이어지는 줄은 한 값 칸이고,
    그 칸과 세로로 겹치는 라벨이 하나뿐이면 칸 전체가 그 라벨의 값이다. 라벨이 칸 맨 위에 붙고 값이 여러 줄이면 두 라벨 사이 중간선이
    칸의 마지막 줄을 다음 라벨로 넘기기 때문이다. 겹치는 라벨이 없거나 둘 이상(칸 사이 간격이 없는 촘촘한 표)이면 중간선 배정 그대로."""
    owner = {region["id"]: label_id for label_id, regions in assigned.items() for region in regions}
    lines = sorted((region for regions in assigned.values() for region in regions), key=lambda region: (region["vy1"], region["bbox"][0]))
    cells: list[list[Region]] = []
    for region in lines:
        if cells:
            bottom = max(other["vy2"] for other in cells[-1])
            if region["vy1"] - bottom <= (region["vy2"] - region["vy1"]) * 0.5:
                cells[-1].append(region)
                continue
        cells.append([region])
    for cell in cells:
        top, bottom = min(region["vy1"] for region in cell), max(region["vy2"] for region in cell)
        over = [label for label in labels if label["vy1"] < bottom and label["vy2"] > top]
        if len(over) != 1:
            continue
        for region in cell:
            if owner[region["id"]] != over[0]["id"]:
                assigned[owner[region["id"]]].remove(region)
                assigned[over[0]["id"]].append(region)
                owner[region["id"]] = over[0]["id"]


def _right_of(label: Region, region: Region) -> bool:
    """라벨 오른쪽에 이어지는 글인가. OCR 은 글자 상자를 글자보다 조금 크게 잡아 '목적:' 과 바로 뒤의 값이 가로로 조금 겹칠 수 있으므로, 같은 줄에서 글자 하나(글자 높이)보다
    적게 겹치고 라벨 밖으로 이어지는 글도 라벨 오른쪽의 값이다(LABEL-VALUE-OVERLAP, 2026-12-24)."""
    if region["bbox"][0] >= label["bbox"][2] - 2:
        return True
    return label["bbox"][2] - region["bbox"][0] < min(_height(label), _height(region)) and _center_x(region) > label["bbox"][2] and _same_row(label, region)


def _same_row(a: Region, b: Region) -> bool:
    """세로 중심이 서로의 세로 범위 안에 있으면 같은 행."""
    return a["vy1"] <= _center_y(b) <= a["vy2"] and b["vy1"] <= _center_y(a) <= b["vy2"]


def table_units(texts: Sequence[Region]) -> list[dict[str, dict[str, Any]]]:
    """블록 안 표마다 슬롯(슬롯 이름 → 슬롯). 목적·항목·보유기간 값이 하나도 없는 조각(거부권 문장 등)은 뺀다.
    값이 있는 표가 둘 이상일 때만 돌려준다(하나면 블록 슬롯과 같으므로 빈 목록, 2차 의견 1)."""
    units = []
    for slots in table_group_slots(texts):
        table = {slot["slot_type"]: slot for slot in slots if slot.get("value") or slot.get("blank")}   # 값이 빈 칸도 그 표의 칸이다(앞 표의 값으로 채우지 않는다)
        if any((table.get(name) or {}).get("value") for name in TABLE_SLOTS):
            units.append(table)
    return units if len(units) > 1 else []


def merge_manual(automatic: Sequence[dict[str, Any]], manual: Sequence[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """수동 슬롯이 같은 종류의 자동 슬롯보다 우선한다."""
    merged = {slot["slot_type"]: dict(slot) for slot in automatic}
    for slot in manual:
        merged[slot["slot_type"]] = dict(slot)
    return merged
