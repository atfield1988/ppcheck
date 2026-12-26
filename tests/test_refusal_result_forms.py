"""거부의 결과를 적은 여러 표현(유형 ID REFUSAL-RESULT-FORMS, 2026-12-26 사용자 지시 시범 적용 B-2).

원리: 거부권과 함께 거부의 결과를 적었으면 표현이 달라도 이미 정한 기준으로 판정한다(CMN-02-02).
  a. 불이익이 없다는 고지 — '이에 따른 불이익은 발생하지 않습니다'처럼 거부 조건을 되풀이하지 않아도, '서비스 이용에 대한 불이익'이라고 적어도 같다(2026-12-19 결정).
     '거부하셔도 서비스를 이용하실 수 있습니다'도 거부해도 불이익이 없다는 고지다.
  b. 선택 동의의 불이익이 그 동의의 기능뿐 — '받아보실 수 없습니다'도 '받으실 수 없습니다'와 같다(2026-11-24 결정 8).
  c. 필수 동의의 구체적인 불이익 — '회원가입서비스를 이용하실 수 없습니다', '동의하셔야 가입이 가능합니다'(2026-11-24 결정 8).
줄이 갈려도 같다. 반례: 뒤에 다른 불이익이 있음, 일부만 이용 가능, 대상이 분명하지 않음, 다른 기능, 선택 동의에서 본래 서비스를 막음(위반 그대로).
"""
from __future__ import annotations

import pytest

from pilot_screens import analyse, draw, finding, units

BODY = {
    "general": ("[선택] 강좌 후기 정보 수집·이용 동의", ["수집 목적: 강좌 후기 분석", "수집 항목: 수강 과목", "보유 기간: 등록일로부터 1년"]),
    "marketing": ("[선택] 마케팅 활용 동의", ["수집 목적: 새 강좌 홍보와 행사 안내", "수집 항목: 이름, 연락처", "보유 기간: 동의 철회 시까지"]),
    "provision": ("[선택] 개인정보 제3자 제공 동의", ["제공받는 자: 늘봄문화재단 (02-000-0000)", "제공 목적: 공동 전시 운영", "제공 항목: 이름", "제공받는 자의 보유·이용 기간: 전시 종료일로부터 1년"]),
}


def judged(kind: str, lines: list[str], tmp_path, monkeypatch, mark: str = "선택"):
    title, body = BODY[kind]
    result = analyse(draw([(title.replace("선택", mark), {"box": "unchecked"}), *body, *lines]), tmp_path, monkeypatch)
    view, = units(result)
    return result, view, finding(result, view, "CMN-02-02")


NONE = {
    "accordingly": ["동의를 거부할 권리가 있으며, 이에 따른 불이익은 발생하지 않습니다."],
    "of_refusal": ["동의를 거부하실 수 있으며 거부에 따른 불이익은 없습니다."],
    "bare": ["귀하는 동의를 거부할 권리가 있으며 별도의 불이익은", "발생하지 않습니다."],
    "of_service": ["동의를 거부할 권리가 있으며, 거부 시 서비스 이용에 대한 불이익은 발생하지 않습니다."],
    "next_sentence": ["동의를 거부하실 수 있습니다.", "동의 거부로 인한 어떠한 불이익도 발생하지 않습니다."],
}
OPEN = {
    "service": ["동의를 거부할 권리가 있으며, 거부하셔도 서비스를 이용하실 수 있습니다."],
    "member": ["동의를 거부하실 수 있습니다.", "동의하지 않으셔도 회원 서비스는 이용하실 수", "있습니다."],
    "join": ["동의를 거부하실 수 있으며, 거부하시더라도 회원가입이 가능합니다."],
    "buy": ["동의를 거부할 권리가 있으며, 거부하신 경우에도 상품 구매와 서비스 이용이 가능합니다."],
}


@pytest.mark.parametrize("kind", sorted(BODY))
@pytest.mark.parametrize("name", sorted(NONE))
def test_REFUSAL_RESULT_no_disadvantage(name, kind, tmp_path, monkeypatch):
    found = judged(kind, NONE[name], tmp_path, monkeypatch)[2]
    assert found["status"] == "conforming" and "불이익이 없다" in found["reason"], found["reason"]


@pytest.mark.parametrize("kind", sorted(BODY))
@pytest.mark.parametrize("name", sorted(OPEN))
def test_REFUSAL_RESULT_service_stays_open(name, kind, tmp_path, monkeypatch):
    found = judged(kind, OPEN[name], tmp_path, monkeypatch)[2]
    assert found["status"] == "conforming" and "이용할 수 있다는 사실" in found["reason"], found["reason"]


LIMITED = {
    "news": ["동의를 거부할 권리가 있으며, 거부 시 이벤트·프로모션 안내, 광고를 받아보실 수 없습니다."],
    "split": ["동의를 거부할 권리가 있습니다. 거부 시 행사·프로모션 안내,", "광고를 받아보실 수 없습니다."],
    "watch": ["동의를 거부하실 수 있으나 거부하시면 할인 광고를 받아 볼 수 없습니다."],
    "only_if": ["동의를 거부할 권리가 있습니다. 동의하셔야 할인 광고를 받으실 수 있습니다."],
}


@pytest.mark.parametrize("name", sorted(LIMITED))
def test_REFUSAL_RESULT_limited_to_the_consent(name, tmp_path, monkeypatch):
    found = judged("marketing", LIMITED[name], tmp_path, monkeypatch)[2]
    assert found["status"] == "conforming" and "한정된 불이익" in found["reason"], found["reason"]


CONCRETE = {
    "member_join": ["동의를 거부할 권리가 있으나, 거부 시 회원가입서비스를 이용하실 수 없습니다."],
    "split": ["동의를 거부할 권리가 있으나, 동의하지 않으시는 경우 회원가입서비스를", "이용하실 수 없습니다."],
    "only_if": ["동의를 거부하실 수 있습니다. 단, 필수 항목에 동의하셔야 가입이 가능합니다."],
    "only_if_split": ["동의를 거부하실 수 있으나, 위 항목에 동의하셔야 회원가입이", "가능합니다."],
    "only_then": ["동의를 거부할 권리가 있습니다. 동의하셔야만 전시 관람 신청을 하실 수 있습니다."],
}


@pytest.mark.parametrize("name", sorted(CONCRETE))
def test_REFUSAL_RESULT_concrete_in_a_mandatory_consent(name, tmp_path, monkeypatch):
    found = judged("provision", CONCRETE[name], tmp_path, monkeypatch, mark="필수")[2]
    assert found["status"] == "conforming" and "구체적으로 알립니다" in found["reason"], found["reason"]


@pytest.mark.parametrize("lines", [["동의를 거부할", "권리가 있으며, 거부 시 전시 관람권을 받으실 수", "없습니다."], ["귀하는 동의를 거부", "하실 수 있으나 거부 시 전시 관람권을 받으실", "수 없습니다."]], ids=["word", "syllable"])
def test_REFUSAL_RESULT_right_split_across_lines(lines, tmp_path, monkeypatch):
    """거부권 문장의 낱말이 줄 사이에서 갈려도 거부권 고지다."""
    found = judged("provision", lines, tmp_path, monkeypatch, mark="필수")[2]
    assert found["status"] == "conforming", found["reason"]


COUNTER = {
    "then_limited": ("general", "선택", ["동의를 거부하실 수 있으며, 거부하셔도 서비스를 이용하실 수 있습니다. 다만 일부 서비스 이용이 제한될 수 있습니다."]),
    "none_then_limited": ("general", "선택", ["동의를 거부할 권리가 있으며, 이에 따른 불이익은 발생하지 않습니다. 다만 거부 시 일부 기능 이용이 제한됩니다."]),
    "partly_open": ("general", "선택", ["동의를 거부할 권리가 있으며, 거부하셔도 일부 서비스는 이용하실 수 있습니다."]),
    "vague": ("provision", "필수", ["동의를 거부하실 수 있습니다. 동의하셔야 서비스 이용이 가능합니다."]),
    "other_feature": ("marketing", "선택", ["동의를 거부할 권리가 있으며, 거부 시 사물함을 이용하실 수 없습니다."]),
}


@pytest.mark.parametrize("name", sorted(COUNTER))
def test_REFUSAL_RESULT_counterexamples_need_review(name, tmp_path, monkeypatch):
    kind, mark, lines = COUNTER[name]
    found = judged(kind, lines, tmp_path, monkeypatch, mark=mark)[2]
    assert found["status"] == "needs_review", (found["status"], found["reason"])


@pytest.mark.parametrize("lines", [["동의를 거부하실 수 있습니다. 동의하셔야 가입이 가능합니다."], ["동의를 거부하실 수 있으나, 거부 시 회원가입서비스를 이용하실 수 없습니다."]], ids=["only_if", "blocked"])
def test_REFUSAL_RESULT_optional_consent_blocking_the_service_stays_a_violation(lines, tmp_path, monkeypatch):
    result, view, found = judged("marketing", lines, tmp_path, monkeypatch)
    assert finding(result, view, "C5-08")["status"] == "violation" and found["status"] != "conforming"
