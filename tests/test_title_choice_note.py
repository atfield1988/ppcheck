"""제목 괄호 안의 '선택사항'·'필수사항'도 유형 표지다(유형 ID TITLE-CHOICE-NOTE, 2026-12-21 세트 5 후속 4단계 B2 — s5_10 CMN-01-01·C1-02).

원리: '(선택)'·'[필수]' 표지에 '사항·항목'이 붙거나 괄호 안에 설명이 이어져도('(선택사항, 거부 가능)') 그 동의의 필수·선택을 밝힌 표지다.
괄호 밖 문장 속 '선택항목은 입력하지 않아도'·'필수 사항이며'는 표지가 아니다.
"""
from __future__ import annotations

import pytest

from test_rule_and_html import make_block

BODY = ["수집 항목: 이름, 전자우편 주소", "이용 목적: 마을 신문 발송", "보유 기간: 구독 해지 시까지", "위 동의를 거부할 권리가 있습니다."]


@pytest.mark.parametrize("title, expected", [
    ("마을 신문 구독 정보 수집·이용 동의 (선택사항, 거부 가능)", "C"),
    ("개인정보 수집·이용 내용 [선택 항목]", "C"),
    ("(선택 사항) 구독자 정보 수집·이용 내역", "C"),
    ("마을 신문 구독 정보 수집·이용 내역 (필수사항)", "B"),
    ("[필수 항목 / 구독 신청] 정보 수집·이용 내역", "B"),
])
def test_TITLE_CHOICE_NOTE_decides_type(title, expected):
    view = make_block([title, *BODY], checked=False)
    assert (view.type, view.type_source) == (expected, "header"), (view.type, view.type_source)


@pytest.mark.parametrize("line", ["선택항목은 적지 않으셔도 구독 신청이 됩니다.", "아래 내용은 구독 신청을 위한 필수 사항이며 빠짐없이 적어 주세요."])
def test_TITLE_CHOICE_NOTE_counterexample_sentences(line):
    view = make_block(["마을 신문 구독 정보 수집·이용 동의", *BODY, line], checked=False)
    assert view.type_source not in ("header", "body"), (view.type, view.type_source)
