"""처리 자체를 부정한 절(PROCESSING-DENIAL, 2026-12-24 사용자 지시 묶음 7 B-1, 외부 감사 검증 IA-131).

'마케팅 목적으로 이용하지 않습니다'·'제3자에게 제공하지 않으며'·'주민등록번호는 수집하지 않음'은 그 처리를 하지 않는다는 말이다. 처리 영역 판정에서는 그 절의
글자를 지우고 본다. 낱말 목록이 아니라 절의 구조로 본다(regex_patterns.yaml processing_denial):
- 서술어: 처리 행위(acts) + 부정('하지 않습니다'·'되지 않으며'·'없습니다'). 조건('않으면'·'않을 경우')은 서술어가 아니다.
- 절의 시작: 문장부호·연결어미('…하며')·관형절('…로 수집한') 뒤. 목적 밖을 가리키는 말('… 목적 외로는'·'다른 목적으로')이 있으면 그 앞은 부정한 것이 아니다.
- 부정으로 보지 않음: 조건의 결과('동의하지 않으시면 … 발송되지 않습니다'), 뒤에 예외가 붙음('다만 다음의 경우 제공합니다'), 야간처럼 때를 한정한 부정.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Sequence

from app import config
from app.services.textnorm import compact, night_mention, rx

Region = dict[str, Any]
Line = tuple[Region, str]
BREAK = "\n"   # 이어지는 문장이 아닌 줄 사이. 지운 글자의 자리에도 쓴다(패턴이 그 자리를 건너 이어지지 않게)


@dataclass(frozen=True)
class Denial:
    start: int
    end: int
    act: str
    clause: int = 0   # 절의 시작. 목적 밖만 부정한 절이면 clause~start 가 그 목적이다('마케팅 목적' + '외로는 이용하지 않습니다')


def _spec() -> dict[str, Any]:
    return config.patterns()["processing_denial"]


def denials(text: str) -> list[Denial]:
    """압축 텍스트(줄 사이는 BREAK)에서 처리 자체를 부정한 절의 범위들."""
    spec = _spec()
    found = []
    for act, cfg in spec["acts"].items():
        for match in rx(f"(?:{cfg['verb']}){spec['predicate']}").finditer(text):
            sentence = max((item.end() for item in rx(r"[.!?。\n]").finditer(text, 0, match.start())), default=0)
            before = text[sentence:match.start()]
            if rx(spec["condition"]).search(before) or night_mention(before) or rx(spec["listed_exception"]).search(before):
                continue
            rest = text[match.end():]
            after = rx(spec["exception"]).match(rest)
            if after and rx(spec["exception_act"]).search(after["rest"].replace(BREAK, "")):
                continue
            start = max((item.end() for item in rx(spec["clause_start"]).finditer(before)), default=0)
            outside = [item.start() for item in rx(spec["outside"]).finditer(before) if item.start() >= start]
            found.append(Denial(sentence + (outside[-1] if outside else start), match.end(), act, sentence + start))
    return sorted(found, key=lambda item: (item.start, item.end, item.act))


def _denies(denial: Denial, area: str, text: str) -> bool:
    spec = _spec()
    if area not in spec["acts"][denial.act]["areas"]:
        return False
    # 정보 항목은 '무엇에 쓰지 않는다'고 한 절에서는 여전히 처리한다('건강정보는 홍보 목적으로 이용하지 않습니다')
    return area not in spec["item_areas"] or not rx(spec["use_named"]).search(text[denial.start:denial.end])


def erase(text: str, area: str) -> str:
    """area 를 부정한 절의 글자를 BREAK 로 바꾼 글(길이 그대로)."""
    out = list(text)
    for denial in denials(text):
        if _denies(denial, area, text):
            out[denial.start:denial.end] = BREAK * (denial.end - denial.start)
    return "".join(out)


def without_denied_purpose(text: str, area: str) -> str:
    """목적 칸의 글(압축)에서 area 를 부정한 절을 지운 글(DENIED-PURPOSE). 쉼표 뒤에서 다른 것을 부정했으면('할인 광고 발송, 제3자에게 제공하지 않습니다') 쉼표 앞은
    따로 적은 목적이라 남긴다."""
    named, out = rx(_spec()["purpose_words"][area]), list(text)
    for denial in denials(text):
        if _denies(denial, area, text):
            comma = text.rfind(",", denial.start, denial.end) + 1
            start = comma if comma and not named.search(text[comma:denial.end]) else denial.start
            out[start:denial.end] = BREAK * (denial.end - start)
    return "".join(out)


def _continues(upper: Region, lower: Region, lines: Sequence[Line]) -> bool:
    """lower 가 upper 의 문장을 이어 쓴 줄인가: 왼쪽 끝이 맞고 줄 간격이 글자 높이 안이며, upper 가 문장·제목으로 끝나지 않고, lower 의 첫 낱말이 upper 의 오른쪽에
    들어갈 자리가 없다(왼쪽 끝이 맞는 줄들의 오른쪽 끝 기준). 짧은 줄 아래의 새 문장은 이어 쓴 줄이 아니다."""
    from app.services.slot_detector import _split_inline, label_of  # 순환 import 방지
    height, gap = upper["vy2"] - upper["vy1"], lower["vy1"] - upper["vy2"]
    slack = max(6.0, height * 1.5)
    if not -height * 0.3 <= gap <= height or abs(lower["bbox"][0] - upper["bbox"][0]) > slack or re.search(r"([.?!。]|다|동의|안내)$", compact(upper["text"])):
        return False
    if rx(config.patterns()["sentence_clauses"]["bullets"]).match(lower["text"].strip()) or label_of(lower["text"]) or _split_inline(lower["text"]):
        return False
    right = max(region["bbox"][2] for region, _ in lines if abs(region["bbox"][0] - upper["bbox"][0]) <= slack)
    words = lower["text"].split() or [""]
    first = (lower["bbox"][2] - lower["bbox"][0]) * len(words[0]) / max(len(lower["text"].strip()), 1)
    return upper["bbox"][2] + first >= right - height


def _joined(lines: Sequence[Line], cells: Sequence[Sequence[Line]]) -> tuple[str, list[tuple[int, int]]]:
    """줄들을 이은 글(이어지는 문장이 아닌 줄 사이는 BREAK)과 줄마다의 범위."""
    in_cell = {id(region): index for index, cell in enumerate(cells) for region, _ in cell}
    joined, spans, previous = "", [], None
    for region, text in lines:
        if previous is not None and not (in_cell.get(id(region), -1) == in_cell.get(id(previous), -2) or _continues(previous, region, lines)):
            joined += BREAK
        spans.append((len(joined), len(joined) + len(text)))
        joined, previous = joined + text, region
    return joined, spans


def reserved(lines: Sequence[Line], area: str, cells: Sequence[Sequence[Line]] = ()) -> list[Region]:
    """'마케팅 목적 외로는 보내지 않습니다'처럼 area 의 목적 밖만 부정한 절이 걸친 줄 — 그 목적으로는 한다는 말이다."""
    if not any(rx(_spec()["quick"]).search(text) for _, text in lines):
        return []
    joined, spans = _joined(lines, cells)
    kept = [denial for denial in denials(joined) if area in _spec()["acts"][denial.act]["areas"] and rx(_spec()["purpose_words"][area]).search(joined[denial.clause:denial.start])]
    return [region for (region, _), (start, end) in zip(lines, spans) if any(start < denial.end and end > denial.clause for denial in kept)]


def without_denied(lines: Sequence[Line], area: str, cells: Sequence[Sequence[Line]] = ()) -> list[Line]:
    """줄(영역, 압축 텍스트)마다 area 를 부정한 절의 글자를 지운다. 줄이 갈린 문장과 표 칸(cells)은 이어서 본다."""
    if not any(rx(_spec()["quick"]).search(text) for _, text in lines):
        return list(lines)
    joined, spans = _joined(lines, cells)
    erased = erase(joined, area)
    return [(region, erased[start:end]) for (region, _), (start, end) in zip(lines, spans)]
