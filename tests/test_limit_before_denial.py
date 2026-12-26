"""실제 제한 뒤에 이어진 부정문(유형 ID LIMIT-BEFORE-DENIAL, 2026-12-27 사용자 지시 A-1).

원리: '거부 시 회원가입은 하실 수 없으나 둘러보기에는 제한이 없습니다'의 뒤 부정문은 둘러보기에 관한 말이다. 앞의 회원가입 제한은 그대로 제한이다.
부정이 가리는 것은 부정된 서술어 자체와, '제한되거나 불이익이 없습니다'처럼 그 부정에 함께 걸린 제한뿐이다. 같은 기준을 쓰는 C1-02·C2-02·C3-03·C4-04·C5-08·C6-02 가
모두 같고, 표시 없는 동의의 필수·선택 판정도 같은 판단을 쓴다.
반례: 부정에 함께 걸린 제한('제한되거나 불이익이 없습니다', '이용 제한 등의 불이익이 없습니다'), 앞도 부정한 문장.
"""
from __future__ import annotations

import pytest

from app.services import review_scope
from pilot_screens import analyse, draw, finding, units
from test_bare_denied_restriction import CONSENT, RIGHT, judged

LIMITED = {
    "cannot_but": ([f"{RIGHT} 거부 시 회원가입은 하실 수 없으나 둘러보기에는 제한이 없습니다."], "violation"),
    "unable_however": (["동의를 거부하실 수 있습니다.", "거부하시면 회원가입이 불가하지만 매장 방문에는 제한이 없습니다."], "violation"),
    "purchase_and": ([f"{RIGHT} 동의하지 않으시면 상품 구매를 하실 수 없으며, 전시 관람은 제한 없이 가능합니다."], "violation"),
    "copula": ([f"{RIGHT} 거부 시 회원가입은 불가이나 둘러보기에는 제한이 없습니다."], "violation"),
    "split_line": ([RIGHT, "거부 시 회원가입은 하실 수 없으나", "둘러보기에는 제한이 없습니다."], "violation"),
    "limited_but": ([f"{RIGHT} 거부 시 회원가입이 제한되나 둘러보기에는 제한이 없습니다."], "deficient"),
    "limited_core_twice": ([f"{RIGHT} 거부 시 가입은 제한되나 구매에는 제한이 없습니다."], "deficient"),
    "limited_may": ([f"{RIGHT} 거부 시 회원가입이 제한될 수 있지만 둘러보기는 제한되지 않습니다."], "deficient"),
    "vague_but": ([f"{RIGHT} 거부 시 서비스 이용이 제한되나 전시 관람에는 제한이 없습니다."], "needs_review"),
    "vague_and": ([f"{RIGHT} 거부 시 서비스 이용이 어려우며, 그 밖의 불이익은 없습니다."], "needs_review"),
}


@pytest.mark.parametrize("rule", sorted(CONSENT))
@pytest.mark.parametrize("name", sorted(LIMITED))
def test_LIMIT_BEFORE_DENIAL_stays_a_restriction(name, rule, tmp_path, monkeypatch):
    lines, status = LIMITED[name]
    found, _ = judged(rule, lines, tmp_path, monkeypatch)
    assert found["status"] == status and "forbid" in found["reason_codes"] and review_scope.not_checked(found) is None, (found["status"], found["reason"])


DENIED = {
    "or_disadvantage": [f"{RIGHT} 동의를 거부하셔도 회원가입이 제한되거나 불이익이 없습니다."],
    "noun_or": [f"{RIGHT} 동의를 거부하셔도 회원가입 제한이나 불이익이 없습니다."],
    "listed": [f"{RIGHT} 동의를 거부하셔도 회원가입 불가, 구매 제한 등의 불이익이 없습니다."],
    "due_to": [f"{RIGHT} 동의를 거부하셔도 회원가입 제한에 따른 불이익이 없습니다."],
    "such_as": [f"{RIGHT} 동의를 거부하셔도 회원가입이 제한되는 불이익은 없습니다."],
    "both_denied": [f"{RIGHT} 동의를 거부하셔도 회원가입이 제한되지 않으며 상품 구매에도 제한이 없습니다."],
    "only_denied": [f"{RIGHT} 동의를 거부하셔도 회원가입에는 제한이 없습니다."],
}


@pytest.mark.parametrize("rule", sorted(CONSENT))
@pytest.mark.parametrize("name", sorted(DENIED))
def test_LIMIT_BEFORE_DENIAL_under_the_same_denial_is_not_a_restriction(name, rule, tmp_path, monkeypatch):
    found, _ = judged(rule, DENIED[name], tmp_path, monkeypatch)
    assert "forbid" not in found["reason_codes"] and found["status"] == "needs_review", (found["status"], found["reason"])


UNMARKED = ["수집 목적: 강좌 추천 통계", "수집 항목: 이름, 수강 과목", "보유 기간: 등록일로부터 1년"]


@pytest.mark.parametrize("sentence, kind", [
    ("거부 시 회원가입은 하실 수 없으나 둘러보기에는 제한이 없습니다.", "B"),
    ("거부 시 회원가입은 하실 수 없습니다.", "B"),
    ("동의를 거부하셔도 회원가입 불가, 구매 제한 등의 불이익이 없습니다.", "other"),
])
def test_LIMIT_BEFORE_DENIAL_decides_an_unmarked_consent_the_same_way(sentence, kind, tmp_path, monkeypatch):
    result = analyse(draw([("개인정보 수집·이용 동의", {"box": "unchecked"}), *UNMARKED, f"{RIGHT} {sentence}"]), tmp_path, monkeypatch)
    view, = units(result)
    assert (view.type, view.type_source) == ("B", "inferred") if kind == "B" else view.type_source != "inferred" or view.type == "C", (view.type, view.type_source)
