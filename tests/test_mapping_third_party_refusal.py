"""매핑 1.5.0: 제3자 제공 블록의 CMN-02-02 는 3.3.1-2(제3자 제공 동의)에도 연결(2차 의견 19, 2026-12-01 사용자 결정, 2026-12-02 범위 축소). OCR 없음.

원리(유형 ID MAP-TP-REFUSAL): 제3자 제공 동의의 거부권·불이익 고지(법 제17조제2항제5호)는 제공 동의(3.3.1-2)의 고지사항이다.
제3자 제공 블록이면 CMN-02-02 의 기존 코드(3.1.2-2·3.1.2-3)에 3.3.1-2 를 더한다. 제3자 제공이 아닌 블록은 그대로(반례).
CMN-02-01 은 제3자 블록에서도 3.3.1-2 에 연결하지 않는다 — 필수 제3자 블록에는 2차 의견 13 의 '거부되는 서비스 범위' 질의가
항상 붙어(확인필요) 3.3.1-2 가 내용과 무관하게 적합이 될 수 없게 되기 때문이다(2026-12-02 사용자 결정).
"""
from __future__ import annotations

import pytest

from test_structure_units import run

THIRD = {
    "airline": ["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 하늘항공 주식회사", "제공 목적: 마일리지 적립", "제공 항목: 이름, 회원번호", "제공받는 자의 보유·이용 기간: 제공일로부터 1년", "□"],
    "insurer": ["[필수] 개인정보 제3자 제공 동의", "제공받는 자: 든든손해보험(주)", "제공 목적: 여행자 보험 가입", "제공 항목: 이름, 생년월일", "제공받는 자의 보유·이용 기간: 보험 계약 종료 시까지", "□"],
    "hotel": ["[선택] 제휴 숙박업체 정보 제공", "제공받는 자: 바다호텔", "이용 목적: 객실 예약 확인", "제공 항목: 이름, 연락처", "제공받는 자의 보유·이용 기간: 숙박 종료 후 3개월", "□"],
}
GENERAL = ["[선택] 강좌 소식 개인정보 수집·이용 동의", "수집 목적: 신규 강좌 안내", "수집 항목: 이름, 휴대전화번호", "보유 기간: 동의 철회 시까지", "□"]


def _codes(lines, rule_id):
    views, findings = run([lines])
    found = [f for f in findings if f["rule_id"] == rule_id and f["consent_block_id"] == views[0].id]
    return found[0]["isms_p_controls"] if found else None


@pytest.mark.parametrize("variant", sorted(THIRD))
def test_MAP_TP_REFUSAL_third_party_block_cmn_02_02_adds_331_2(variant):
    codes = _codes(THIRD[variant], "CMN-02-02")
    assert codes == ["3.1.2-2", "3.1.2-3", "3.3.1-2"], codes


@pytest.mark.parametrize("variant", sorted(THIRD))
def test_MAP_TP_REFUSAL_third_party_block_cmn_02_01_not_331_2(variant):
    codes = _codes(THIRD[variant], "CMN-02-01")
    assert codes is None or "3.3.1-2" not in codes, codes


def test_MAP_TP_REFUSAL_general_block_unchanged():
    assert _codes(GENERAL, "CMN-02-02") == ["3.1.2-2", "3.1.2-3"]
    assert _codes(GENERAL, "CMN-02-01") in (None, ["3.1.2-3"])
