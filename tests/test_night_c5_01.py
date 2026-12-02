"""야간 전용 동의 블록에는 C5-01(마케팅 활용 동의와 광고 수신 동의의 묶음)을 적용하지 않는다(실사용 점검 2차 의견 16, 2026-12-01 사용자 결정).

원리(유형 ID NIGHT-C5-01-NA): 야간 전용 동의는 정보통신망법 제50조제3항의 전송 시간대 추가 동의다. 개인정보 마케팅 활용(법 제22조제1항제7호)과
광고 수신(제50조제1항)의 구분은 그 전제가 되는 일반 광고 수신 동의에서 본다. 블록 자체의 제목(또는 팝업 제목)이 야간 전용이면 C5-01 은 해당없음.
반례: 일반 광고 수신 블록은 같은 화면에 야간 블록이 있어도 C5-01 을 그대로 본다. 본문에만 운영 시간('오전 8시')이 있는 블록도 야간 전용이 아니다.

합성 문구는 실사용 캡처(신세계디에프) 문구와 겹치지 않게 지었다(OCR 없음).
"""
from __future__ import annotations

import pytest

from test_r2b_batch4 import REFUSE, finding

NIGHT_BLOCKS = {
    "night_word": ["[선택] 야간 마케팅 활용 및 광고성 정보 수신 동의", "SMS로 할인 소식을 보내 드립니다.", REFUSE],
    "clock_21": ["[선택] 21시 이후 혜택 알림 수신 동의", "수신 목적: 신상품 홍보", "앱 푸시로 광고성 정보를 수신합니다.", REFUSE],
    "evening_9": ["[선택] 밤 9시~오전 8시 광고성 정보 수신 동의", "전송 매체: 문자 메시지", REFUSE],
}


@pytest.mark.parametrize("variant", sorted(NIGHT_BLOCKS))
def test_NIGHT_C5_01_NA_dedicated_night_block(variant):
    f = finding([(NIGHT_BLOCKS[variant], False)], "C5-01")
    assert f["status"] == "not_applicable", f
    assert "제50조제3항" in f["reason"]


@pytest.mark.parametrize("variant", sorted(NIGHT_BLOCKS))
def test_NIGHT_C5_01_NA_general_block_on_same_screen_still_checked(variant):
    general = ["[선택] 마케팅 활용 및 광고성 정보 수신 동의", "수집 목적: 신상품 홍보", "SMS로 광고성 정보를 수신합니다.", REFUSE]
    blocks = [(general, False), (NIGHT_BLOCKS[variant], False)]
    assert finding(blocks, "C5-01", 0)["status"] == "deficient"
    assert finding(blocks, "C5-01", 1)["status"] == "not_applicable"


def test_NIGHT_C5_01_NA_operating_hours_in_body_is_not_night_block():
    lines = ["[선택] 마케팅 활용 및 광고성 정보 수신 동의", "고객센터 운영: 평일 오전 8시~오후 6시", "SMS로 광고성 정보를 수신합니다.", REFUSE]
    assert finding([(lines, False)], "C5-01")["status"] == "deficient"
