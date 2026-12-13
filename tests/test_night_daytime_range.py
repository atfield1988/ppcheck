"""전송 시간대가 주간(08~21시) 안이라고 밝힌 문구는 야간 전송 문구가 아니다(유형 ID NIGHT-DAYTIME-RANGE, 3단계, 2026-12-13 사용자 지시).

원리: 정보통신망법 제50조제3항·시행령 제61조의 야간은 오후 9시부터 다음 날 오전 8시까지다. '오전 8시부터 오후 9시까지'처럼 시각 범위가
그 구간 밖(시작 08시 이후, 끝 21시 이전, 다음 날로 넘어가지 않음)이면 '오전8시'·'오후9시' 글자가 있어도 야간 전송 표지가 아니다.
야간 전송 표지는 21시~08시 구간을 포함한다고 말할 때만이다: '야간'·'심야'·'오후 9시 이후'·'오전 8시 이전', 그 구간에 걸치는 시각 범위
('오후 9시부터 다음날 오전 8시까지', '21시~08시', '오전 7시부터 오후 10시까지'), '24시간 발송'.

변형(주간 범위): '08:00~21:00', '오전 8시~오후 9시', '8시부터 21시까지', '오전 8시 ~ 21시', 두 줄에 걸친 '오전 9시부터 / 오후 8시 30분까지'.
('08:00~21:00'·줄바꿈 변형은 고치기 전에도 통과 — 콜론 표기·'오전9시'는 원래 야간 패턴에 안 걸림. 새 시각 범위 판독이 이들을 야간으로 잡지 않는지 지킨다.)
반례(야간 표지 유지): '오후 9시부터 다음날 오전 8시까지도 발송', '야간(21시~08시)에도 발송', '24시간 발송', 주간 밖으로 걸친 범위,
주간 범위와 야간 문구가 함께 있는 줄. 원래 캡처 문구는 쓰지 않는다.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_consent_units import build, finding

TITLE = "[선택] 광고성 정보 수신 동의"
TAIL = ["보유 기간: 동의 철회 시까지", "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다.", "위 내용에 동의합니다"]


def c5_04(body):
    lines = [TITLE, *body, *TAIL]
    return finding(build(lines, [(len(lines) - 1, [40.0], "checkbox")]), "C5-04")


DAYTIME = {
    "colon_24h": ["신상품 할인 광고를 문자로 08:00~21:00 사이에만 보내드립니다."],
    "am_pm": ["이벤트 소식은 앱 푸시로 오전 8시~오후 9시에 발송됩니다."],
    "hour_24h_words": ["쿠폰 광고는 카카오톡으로 8시부터 21시까지 전송합니다."],
    "mixed_notation": ["알림 광고는 문자로 오전 8시 ~ 21시 사이에 보내드립니다."],
    "wrapped_minutes": ["혜택 광고를 문자로 오전 9시부터", "오후 8시 30분까지 보내드립니다."],
}


@pytest.mark.parametrize("body", DAYTIME.values(), ids=DAYTIME.keys())
def test_NIGHT_DAYTIME_RANGE_daytime_window_is_not_night(body):
    result = c5_04(body)
    assert result["status"] == "not_applicable", result["reason"]


NIGHT_TEXT = {
    "next_morning": ["할인 광고를 문자로 오후 9시부터 다음날 오전 8시까지도 발송합니다."],
    "night_word_range": ["쿠폰 광고는 야간(21시~08시)에도 앱 푸시로 발송될 수 있습니다."],
    "all_day": ["혜택 광고를 문자로 24시간 발송합니다."],
    "range_past_window": ["신상품 광고를 문자로 오전 7시부터 오후 10시까지 보내드립니다."],
    "daytime_and_night_words": ["광고는 문자로 08:00~21:00에 보내며, 오후 9시 이후에도 발송될 수 있습니다."],
}


@pytest.mark.parametrize("body", NIGHT_TEXT.values(), ids=NIGHT_TEXT.keys())
def test_NIGHT_DAYTIME_RANGE_counterexample_night_window_stays_night(body):
    """야간 구간을 포함한다고 말하면 야간 전송 문구다 — 별도 동의 수단이 없으므로 위반(R2-c Q6)."""
    result = c5_04(body)
    assert result["status"] == "violation", result["reason"]


def test_NIGHT_DAYTIME_RANGE_within_24_hours_is_not_night():
    """'24시간 이내 처리'는 처리 기한이지 전송 시간대가 아니다('24시간 발송'과 구분)."""
    result = c5_04(["할인 광고를 문자로 보내드립니다.", "수신 거부 요청은 24시간 이내 처리합니다."])
    assert result["status"] == "not_applicable", result["reason"]


def test_NIGHT_DAYTIME_RANGE_daytime_title_is_not_a_dedicated_night_block():
    """제목의 주간 범위('오전 8시~오후 9시')는 야간 전용 동의 블록이 아니다 — 야간 문구가 있는 다른 블록은 별도 동의가 없어 위반."""
    lines = [TITLE, "할인 광고를 문자로 보내며, 오후 9시 이후에도 발송될 수 있습니다.", *TAIL]
    main = build(lines, [(len(lines) - 1, [40.0], "checkbox")], index=0)
    daytime = build(["[선택] 오전 8시~오후 9시 광고성 정보 수신 동의", "위 시간에 광고성 정보를 받습니다."], [(0, [40.0], "checkbox")], index=1)
    findings = rule_engine.evaluate([main, daytime])
    assert next(f for f in findings if f["rule_id"] == "C5-04" and f["consent_block_id"] == main.id)["status"] == "violation"
