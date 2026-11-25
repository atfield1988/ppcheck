"""텍스트 정규화. 패턴은 '압축 텍스트'(NFC, 기호 통일, 동의어 치환, 공백 제거)에 적용한다."""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from app import config


@lru_cache(maxsize=None)
def _rules() -> tuple[dict[int, str], list[tuple[re.Pattern[str], str]]]:
    cfg = config.patterns()["normalize"]
    char_map = {ord(src): dst for src, dst in cfg["char_map"].items()}
    corrections = [(re.compile(entry["from"]), entry["to"]) for entry in cfg.get("ocr_corrections", [])]   # OCR 오독 보정을 먼저(1.0.37)
    synonyms = [(re.compile(src), dst) for src, dst in cfg["synonyms"]]
    return char_map, corrections + synonyms


def normalize(text: str) -> str:
    """NFC + 기호 통일 + 공백 1칸 통합. 사람이 읽는 값(슬롯 value)에 쓴다."""
    text = unicodedata.normalize("NFC", text or "").translate(_rules()[0])
    return re.sub(r"\s+", " ", text).strip()


def compact(text: str) -> str:
    """normalize + OCR 오독 보정·동의어 치환 + 공백 제거. 패턴 매칭 전용."""
    text = re.sub(r"\s+", "", normalize(text))
    for pattern, replacement in _rules()[1]:
        text = pattern.sub(replacement, text)
    return text


def original_span(text: str, start: int, end: int) -> str:
    """compact(text)의 [start, end) 범위에 해당하는 원문(normalize — NFC·기호 통일·공백 1칸, 띄어쓰기 유지)을 돌려준다(R4-1 사유 인용).

    압축은 공백을 지우고 동의어를 치환한다. 동의어 치환이 없으면 공백만 건너뛰어 글자를 맞춘다. 치환이 있으면 압축 조각을 공백만 지운
    원문에서 찾아 맞추고, 못 찾으면(치환이 그 조각을 바꿈) 압축 조각을 그대로 돌려준다.
    """
    value = normalize(text)
    positions = [index for index, char in enumerate(value) if not char.isspace()]
    plain = "".join(value[index] for index in positions)
    packed = compact(text)
    start, end = max(0, start), min(len(packed), end)
    if end <= start:
        return ""
    if plain != packed:
        fragment = packed[start:end]
        found = plain.find(fragment)
        if found < 0:
            return fragment
        start, end = found, found + len(fragment)
    return value[positions[start]: positions[end - 1] + 1]


def original_of(text: str, fragment: str) -> str:
    """원문 text 에서 압축 조각 fragment(compact 결과의 일부)에 해당하는 원문. 못 찾으면 fragment."""
    found = compact(text).find(fragment)
    return original_span(text, found, found + len(fragment)) if fragment and found >= 0 else fragment


@lru_cache(maxsize=None)
def rx(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern)


@lru_cache(maxsize=None)
def phrase(name: str) -> re.Pattern[str]:
    return re.compile(config.patterns()["phrases"][name])


@lru_cache(maxsize=None)
def marker(name: str) -> re.Pattern[str]:
    return re.compile(config.patterns()["markers"][name])
