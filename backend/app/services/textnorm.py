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
    synonyms = [(re.compile(src), dst) for src, dst in cfg["synonyms"]]
    return char_map, synonyms


def normalize(text: str) -> str:
    """NFC + 기호 통일 + 공백 1칸 통합. 사람이 읽는 값(슬롯 value)에 쓴다."""
    text = unicodedata.normalize("NFC", text or "").translate(_rules()[0])
    return re.sub(r"\s+", " ", text).strip()


def compact(text: str) -> str:
    """normalize + 동의어 치환 + 공백 제거. 패턴 매칭 전용."""
    text = re.sub(r"\s+", "", normalize(text))
    for pattern, replacement in _rules()[1]:
        text = pattern.sub(replacement, text)
    return text


@lru_cache(maxsize=None)
def rx(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern)


@lru_cache(maxsize=None)
def phrase(name: str) -> re.Pattern[str]:
    return re.compile(config.patterns()["phrases"][name])


@lru_cache(maxsize=None)
def marker(name: str) -> re.Pattern[str]:
    return re.compile(config.patterns()["markers"][name])
