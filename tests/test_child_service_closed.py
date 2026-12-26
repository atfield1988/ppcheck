"""만 14세 미만에게 서비스를 제공하지 않는다는 안내(유형 ID CHILD-SERVICE-CLOSED, 2026-12-26 사용자 지시 시범 적용 B-3).

원리: 아동의 가입이나 서비스 이용을 받지 않는다고 밝힌 동의에서는 법정대리인 동의가 해당하지 않는다(2026-11-20 배치 3 Q4). '가입을 받지 않습니다'뿐 아니라
'회원가입 서비스를 제공하지 않습니다', '회원가입은 허용되지 않습니다'도 같은 말이다. 줄이 갈려도 같다.
반례: 아동의 정보를 다른 곳에 제공하지 않는다는 말, 광고를 보내지 않는다는 말, 보호자와 함께라면 된다는 말은 가입을 받지 않는다는 말이 아니다.
"""
from __future__ import annotations

import pytest

from pilot_screens import analyse, draw, finding, units

BODY = ["수집 목적: 맞춤 강좌 추천", "수집 항목: 이름, 관심 분야", "보유 기간: 회원 탈퇴 시까지"]
CLOSED = {
    "join_service": ["만 14세 미만 회원가입 서비스를 제공하지 않습니다."],
    "split": ["본 도서관은 만 14세 미만 회원가입 서비스를", "제공하지 않습니다."],
    "service": ["만 14세 미만 아동에게는 서비스를 제공하지 않습니다."],
    "allowed": ["만 14세 미만의 회원가입은 허용되지 않습니다."],
    "limited": ["만 14세 미만 어린이의 가입은 제한됩니다."],
}
OTHER = {
    "third_party": ["만 14세 미만 아동의 정보는 제3자에게 제공하지 않습니다."],
    "ad": ["만 14세 미만 아동에게는 광고성 정보를 제공하지 않습니다."],
    "ad_service": ["만 14세 미만 아동에게는 맞춤 광고 서비스를 제공하지 않습니다."],
    "guardian": ["만 14세 미만은 보호자 없이 회원가입 서비스를 제공하지 않습니다."],
}


def judged(mark, rule, lines, tmp_path, monkeypatch):
    result = analyse(draw([(f"[{mark}] 개인정보 수집·이용 동의", {"box": "unchecked"}), *BODY, *lines]), tmp_path, monkeypatch)
    view, = units(result)
    return finding(result, view, rule)


@pytest.mark.parametrize("mark, rule", [("필수", "B4-01"), ("선택", "C7-01")])
@pytest.mark.parametrize("name", sorted(CLOSED))
def test_CHILD_SERVICE_CLOSED_is_not_applicable(name, mark, rule, tmp_path, monkeypatch):
    found = judged(mark, rule, CLOSED[name], tmp_path, monkeypatch)
    assert found["status"] == "not_applicable" and "받지 않는다고 안내" in found["reason"], found["reason"]


@pytest.mark.parametrize("mark, rule", [("필수", "B4-01"), ("선택", "C7-01")])
@pytest.mark.parametrize("name", sorted(OTHER))
def test_CHILD_SERVICE_CLOSED_counterexamples(name, mark, rule, tmp_path, monkeypatch):
    assert judged(mark, rule, OTHER[name], tmp_path, monkeypatch)["status"] in ("deficient", "needs_review")
