"""불이익이 발생하지 않는다고 적은 문장(유형 ID DENIED-DISADVANTAGE, 2026-12-27 사용자 결정).

원리: '거부하셔도 회원가입 불가 등의 불이익이 발생하지 않습니다'는 불이익이 없다는 말이다. '불이익이 없습니다'와 같게, 거기에 함께 걸린 '회원가입 불가'를 거부 시 제한한다는
안내로 읽지 않는다. '받지'·'생기지'·'드리지 않습니다', '발생하는 일은 없습니다'도 같다. 같은 기준을 쓰는 C1-02·C2-02·C3-03·C4-04·C5-08·C6-02 가 모두 같다.
반례: 뒤에 실제 제한이 따로 있는 문장, 앞의 제한이 이미 맺어진 문장, 불이익이 발생한다는 문장.
"""
from __future__ import annotations

import pytest

from app.services import review_scope
from test_bare_denied_restriction import CONSENT, RIGHT, judged

DENIED = {
    "arise": "거부하셔도 회원가입 불가 등의 불이익이 발생하지 않습니다.",
    "arise_or": "거부하셔도 회원가입이 제한되거나 불이익이 발생하지 않습니다.",
    "receive": "거부하셔도 상품 구매를 하실 수 없는 등의 불이익은 받지 않습니다.",
    "come": "거부하셔도 회원가입 제한 같은 불이익은 생기지 않습니다.",
    "give": "거부하셔도 회원가입 제한, 구매 불가 등 불이익을 드리지 않습니다.",
    "never_happens": "거부하셔도 회원가입 불가 등의 불이익이 발생하는 일은 없습니다.",
}


@pytest.mark.parametrize("rule", sorted(CONSENT))
@pytest.mark.parametrize("name", sorted(DENIED))
def test_DENIED_DISADVANTAGE_is_not_a_restriction(name, rule, tmp_path, monkeypatch):
    found, _ = judged(rule, [f"{RIGHT} {DENIED[name]}"], tmp_path, monkeypatch)
    assert "forbid" not in found["reason_codes"] and found["status"] == "needs_review", (found["status"], found["reason"])


LIMITED = {
    "then_join": (f"{RIGHT} 거부하셔도 불이익이 발생하지 않습니다. 단, 거부 시 회원가입이 제한됩니다.", "deficient"),
    "join_first": (f"{RIGHT} 거부 시 회원가입은 하실 수 없으나 그 밖의 불이익은 발생하지 않습니다.", "violation"),
    "arises": (f"{RIGHT} 거부하시면 회원가입 불가 등의 불이익이 발생합니다.", "violation"),
}


@pytest.mark.parametrize("rule", sorted(CONSENT))
@pytest.mark.parametrize("name", sorted(LIMITED))
def test_DENIED_DISADVANTAGE_real_restriction_stays(name, rule, tmp_path, monkeypatch):
    line, status = LIMITED[name]
    found, _ = judged(rule, [line], tmp_path, monkeypatch)
    assert found["status"] == status and "forbid" in found["reason_codes"] and review_scope.not_checked(found) is None, (found["status"], found["reason"])
