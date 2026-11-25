"""문서 맨 아래 공통 거부권 문장 — 4(c)(2026-11-25 사용자 지시, CLAUDE.md 기존 기준 "문서 하단의 공통 거부권 문구는 앞의 모든 동의 블록에 적용").

원리(유형 ID TRAILING-REFUSAL): 거부권 문장이 문서의 마지막 블록(판정 단위가 아닌 조각)이고 특정 영역(마케팅·제3자 제공 등)을 가리키지
않으면, 공통 범위 표지('위 동의' 등)가 없어도 앞의 모든 판정 단위의 거부권·불이익 고지로 본다. 다만 앞 판정 단위의 유형(필수/선택)이
그 문장이 합쳐진 단위와 같을 때만(선택 동의에 '가입 불가'가 번져 잘못된 위반이 생기지 않게).
실측(개발용 mobile_kakao_signup): 표 아래 거부권 문장이 바로 앞 단위(표 2~4)에만 합쳐지고 표 1 단위는 '거부권 찾지 못함'이었다.
반례: 특정 영역을 가리키는 거부권 문장, 뒤에 다른 판정 단위가 오는 문장(문서 끝이 아님), 유형이 다른 앞 단위.

문구는 원래 캡처 문구와 겹치지 않게 지었다(OCR 없음, 영역 좌표를 직접 만든다).
"""
from __future__ import annotations

import pytest

from test_structure_units import run

UNIT_A = ["회원 정보 수집 동의", [("목적", 40.0), ("고객 만족도 조사", 200.0)], [("항목", 40.0), ("이름, 이메일", 200.0)], [("보유 기간", 40.0), ("조사 종료 후 6개월", 200.0)]]
UNIT_B = ["이용 기록 수집 동의", [("목적", 40.0), ("서비스 이용 통계 분석", 200.0)], [("항목", 40.0), ("접속 기록", 200.0)], [("보유 기간", 40.0), ("수집일로부터 1년", 200.0)]]
UNIT_C = ["설문 응답 수집 동의", [("목적", 40.0), ("신상품 선호도 조사", 200.0)], [("항목", 40.0), ("응답 내용", 200.0)], [("보유 기간", 40.0), ("조사 종료 후 3개월", 200.0)]]


@pytest.mark.parametrize("units, refusal", [
    ([UNIT_A, UNIT_B], ["동의를 거부하실 수 있으나 동의하지 않을 경우 서비스 이용이 불가합니다."]),
    ([UNIT_A, UNIT_C], ["귀하는 동의를 거부할 권리가 있으며, 거부 시 가입이 제한됩니다."]),
    ([UNIT_A, UNIT_B, UNIT_C], ["동의를 거부할 수 있습니다. 다만 동의하지 않으면 회원 서비스를 이용하실 수 없습니다."]),
])
def test_trailing_refusal_applies_to_all_earlier_units(units, refusal):
    views, _ = run([*units, refusal])
    judged = [view for view in views if not view.skip_reason]
    assert len(judged) == len(units)
    for view in judged:
        assert "refusal_right" in view.slots or "refusal_right" in view.shared_slots, view.header_text


def test_trailing_refusal_counter_specific_area():
    """반례: 특정 영역(마케팅)을 가리키는 거부권 문장은 앞 단위에 번지지 않는다."""
    views, _ = run([UNIT_A, UNIT_B, ["마케팅 정보 수신 동의를 거부하셔도 기본 서비스는 이용할 수 있습니다."]])
    first = next(view for view in views if view.header_text == UNIT_A[0])
    assert "refusal_right" not in first.slots and "refusal_right" not in first.shared_slots


def test_trailing_refusal_counter_not_document_end():
    """반례: 거부권 문장 뒤에 다른 판정 단위가 오면(문서 끝이 아님) 앞 단위에 번지지 않는다."""
    views, _ = run([UNIT_A, UNIT_B, ["동의를 거부하실 수 있으나 동의하지 않을 경우 서비스 이용이 불가합니다."], UNIT_C])
    first = next(view for view in views if view.header_text == UNIT_A[0])
    assert "refusal_right" not in first.slots and "refusal_right" not in first.shared_slots


def test_trailing_refusal_counter_different_type():
    """반례: 유형이 다른 앞 단위(선택 동의)에는 '이용 불가' 거부권 문장을 번지게 하지 않는다(잘못된 위반 방지)."""
    optional = ["[선택] " + UNIT_A[0], *UNIT_A[1:]]
    views, _ = run([optional, UNIT_B, ["동의를 거부하실 수 있으나 동의하지 않을 경우 서비스 이용이 불가합니다."]])
    first = next(view for view in views if view.header_text == optional[0])
    assert first.type == "C"
    assert "refusal_right" not in first.slots and "refusal_right" not in first.shared_slots
