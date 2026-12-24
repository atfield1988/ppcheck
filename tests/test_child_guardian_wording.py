"""B4-01 과 C7-01 의 법정대리인 동의 문장을 같은 기준으로(GUARDIAN-WORDING, 2026-12-24 사용자 지시 묶음 8-6, 외부 감사 검증 IA-160). OCR 없음.

원리: 만 14세 미만 아동의 개인정보를 동의를 받아 처리할 때 법정대리인의 동의를 받고 그 동의를 확인하는 것은 필수·선택과 관계없이 법 제22조의2제1항의 의무다. 필수 동의(B4-01)에만
'권고합니다'라고 쓰지 않는다. 미흡 사유는 의무 문장과 조문으로 끝낸다(DUTY-WORDING,
2026-12-07). 동의 외 근거로 처리하는 것일 수 있으면(안내문 전환 대상) 기존대로 묻는다. 등급은 바꾸지 않는다.
"""
from __future__ import annotations

import pytest

from test_ad_child_basis import questions
from test_processing_denial import screen
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

KEEP = "보유 기간: 동의 철회 시까지"
CHILD = ["만 14세 미만 아동 정보 이용 동의", "어린이 회원(만 14세 미만) 개인정보 이용 동의", "만 14세 미만 아동의 개인정보 처리 동의"]


@pytest.mark.parametrize("mark,rule", [("[필수]", "B4-01"), ("[선택]", "C7-01")])
@pytest.mark.parametrize("title", CHILD)
def test_GUARDIAN_WORDING_states_the_legal_duty(title, mark, rule, analyse):  # noqa: F811
    status, reason = found(analyse(screen(f"{mark} {title}", "이용 목적: 독서 취향 조사", "이용 항목: 이름", KEEP)), rule)
    assert status == "deficient" and "법정대리인의 동의를 받아야" in reason and "확인해야 합니다" in reason and "법 제22조의2제1항" in reason and "권고합니다" not in reason, reason


def test_GUARDIAN_WORDING_is_the_same_for_both_rules(analyse):  # noqa: F811
    reasons = [found(analyse(screen(f"{mark} {CHILD[0]}", "이용 목적: 독서 취향 조사", "이용 항목: 이름", KEEP)), rule)[1] for mark, rule in (("[필수]", "B4-01"), ("[선택]", "C7-01"))]
    assert reasons[0] == reasons[1]


@pytest.mark.parametrize("purpose", ["이용 목적: 도서 대여 계약 이행", "이용 목적: 회원가입 및 회원 관리"])
def test_GUARDIAN_WORDING_other_legal_basis_is_asked_as_before(purpose, analyse):  # noqa: F811
    result = analyse(screen(f"[필수] {CHILD[0]}", purpose, "이용 항목: 이름", KEEP))
    status, reason = found(result, "B4-01")
    assert status == "needs_review" and "동의 외 근거" in questions(result, "B4-01") and "받아야 하며" not in reason
