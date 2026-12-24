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


def marks(name: str, text: str) -> list[re.Match[str]]:
    """'필수'·'선택' 표지의 일치. 바로 뒤에서 부정한 표지('필수 동의가 아닙니다')는 표지가 아니다(TYPE-DENIAL, 2026-12-24 사용자 지시)."""
    return [match for match in marker(name).finditer(text) if not marker("not_marked").search(text[match.end():])]


# 야간 광고 전송 구간(정보통신망법 제50조제3항·시행령 제61조: 오후 9시부터 다음 날 오전 8시까지). 이 밖의 시각은 주간이다.
DAY_START, DAY_END = 8.0, 21.0
_EVENING = ("오후", "저녁", "밤")
_MORNING = ("오전", "새벽", "아침")


def _clock(meridiem: str | None, hour: str, minute: str | None, colon: str | None, half: str | None) -> float:
    value = int(hour)
    if meridiem in _EVENING and value < 12:
        value += 12
    elif meridiem == "밤" and value == 12:
        value = 24
    elif meridiem == "낮" and value < 7:
        value += 12
    elif meridiem in _MORNING and value == 12:
        value = 0
    return value + int(minute or colon or 0) / 60 + (0.5 if half else 0)


def time_window(match: re.Match[str]) -> tuple[float, float, bool]:
    """phrases.time_range 일치의 (시작, 끝, 다음 날로 넘어감). 끝 시각에 오전·오후가 없으면 시작의 것을 이어받는다('오후 1시~9시')."""
    start = _clock(match["m1"], match["h1"], match["n1"], match["c1"], match["half1"])
    end = _clock(match["m2"], match["h2"], match["n2"], match["c2"], match["half2"])
    if match["m2"] is None and match["m1"] is not None:
        inherited = _clock(match["m1"], match["h2"], match["n2"], match["c2"], match["half2"])
        end = inherited if inherited >= start else end
    return start, end, bool(match["next"])


def is_daytime(match: re.Match[str]) -> bool:
    """시각 범위가 주간(08~21시) 안인가 — 시작이 08시 이후, 끝이 21시 이전, 다음 날로 넘어가지 않음(3단계 NIGHT-DAYTIME-RANGE)."""
    start, end, crosses = time_window(match)
    return not crosses and DAY_START <= start < end <= DAY_END


class TimeRanges:
    """주간(daytime=True) 또는 야간 구간에 걸치는(False) 시각 범위만 돌려주는 finditer — BlockView.find 의 pattern·mask 로 쓴다."""

    def __init__(self, daytime: bool):
        self.daytime = daytime

    def finditer(self, text: str):
        return (match for match in phrase("time_range").finditer(text) if is_daytime(match) == self.daytime)


DAYTIME_RANGES, NIGHT_RANGES = TimeRanges(True), TimeRanges(False)


def night_mention(text: str, name: str = "night") -> bool:
    """압축 텍스트가 야간(21시~08시) 구간을 포함한다고 말하는가(3단계 NIGHT-DAYTIME-RANGE, 2026-12-13 사용자 지시).

    주간 시각 범위('오전8시~오후9시'·'08:00~21:00') 안의 '오전8시'·'오후9시'는 야간 표지가 아니다. 그 범위를 지운 나머지에서 야간 패턴(name)을 찾고,
    야간 구간에 걸치는 시각 범위('오후9시부터다음날오전8시까지', '오전7시~오후10시')도 야간 표지로 본다."""
    stripped = text
    for match in sorted(DAYTIME_RANGES.finditer(text), key=lambda item: item.start(), reverse=True):
        stripped = stripped[:match.start()] + "|" + stripped[match.end():]
    return bool(phrase(name).search(stripped)) or any(True for _ in NIGHT_RANGES.finditer(text))
