"""거부 조건 없이 적은 '제한이 없습니다'(유형 ID BARE-DENIED-LIMIT, 2026-12-27 사용자 지시).

원리: '거부할 권리가 있습니다. 서비스 이용에는 제한이 없습니다.'처럼 거부권 문장과 다른 문장에 거부 조건 없이 적어도 제한이 없다는 말이다. 거부 시 서비스를 제한한다는
안내로 읽지 않는다. 같은 기준을 쓰는 C1-02·C2-02·C3-03·C4-04·C5-08·C6-02 가 모두 같다. 뒤에 실제 제한이 있으면 그 제한은 거부권 문장에 이어 읽어 그대로 본다.
반례: 뒤의 실제 제한, 부정하지 않은 제한, '제한이 없는 것은 아닙니다'.
"""
from __future__ import annotations

import pytest

from app.services import review_scope
from pilot_screens import analyse, draw, finding, units
from test_refusal_result_forms import BODY

CONSENT = {
    "C1-02": BODY["general"],
    "C2-02": ("[선택] 민감정보 수집·이용 동의", ["수집 목적: 맞춤 운동 강좌 추천", "수집 항목: 건강 상태, 질병 이력", "보유 기간: 등록일로부터 1년"]),
    "C3-03": BODY["provision"],
    "C4-04": ("[선택] 개인정보 목적 외 이용 동의", ["이용 목적: 지역 문화 연구", "이용 항목: 수강 과목", "보유 기간: 등록일로부터 1년"]),
    "C5-08": BODY["marketing"],
    "C6-02": ("[선택] 개인정보 국외 이전 동의", ["이전받는 자: Neulbom Inc (privacy@neulbom.example)", "이전되는 국가, 시기 및 방법: 미국, 신청 시 네트워크 전송",
                                          "이전받는 자의 이용 목적: 강좌 번역", "이전 항목: 수강 과목", "보유 기간: 등록일로부터 1년"]),
}
RIGHT = "동의를 거부할 권리가 있습니다."


def judged(rule: str, lines: list[str], tmp_path, monkeypatch):
    title, body = CONSENT[rule]
    result = analyse(draw([(title, {"box": "unchecked"}), *body, *lines]), tmp_path, monkeypatch)
    view, = units(result)
    return finding(result, view, rule), finding(result, view, "CMN-02-02")


DENIED = {
    "service": [f"{RIGHT} 서비스 이용에는 제한이 없습니다."],
    "next_line": [RIGHT, "서비스 이용에는 어떠한 제한도 없습니다."],
    "join": [f"{RIGHT} 회원가입에는 제한이 없습니다."],
    "not_limited": [f"{RIGHT} 회원가입과 상품 구매가 제한되지 않습니다."],
    "not_put": ["동의를 거부하실 수 있습니다.", "서비스 이용에 제한을 받지 않습니다."],
    "without": [f"{RIGHT} 서비스 이용은 제한 없이 가능합니다."],
    "split": [f"{RIGHT} 서비스 이용에는 제한이", "없습니다."],
}


@pytest.mark.parametrize("rule", sorted(CONSENT))
@pytest.mark.parametrize("name", sorted(DENIED))
def test_BARE_DENIED_LIMIT_is_not_a_restriction(name, rule, tmp_path, monkeypatch):
    found, _ = judged(rule, DENIED[name], tmp_path, monkeypatch)
    assert "forbid" not in found["reason_codes"] and "제한된다고" not in found["reason"] and found["status"] == "needs_review", (found["status"], found["reason"])


@pytest.mark.parametrize("name", ["join", "next_line", "service"])
def test_BARE_DENIED_LIMIT_is_the_notice_of_no_disadvantage(name, tmp_path, monkeypatch):
    """본래 서비스를 제한하는 문구로 읽혀 CMN-02-02 점검이 멈추던 것도 풀린다."""
    assert judged("C5-08", DENIED[name], tmp_path, monkeypatch)[1]["reason_codes"] == ["refusal_unrestricted"]


FREE = "서비스 이용에는 제한이 없습니다."
RESTRICTED = {
    "then_part": ([f"{RIGHT} {FREE} 다만 일부 서비스 이용이 제한될 수 있습니다."], "needs_review"),
    "then_part_line": ([RIGHT, FREE, "다만 일부 서비스 이용이 제한될 수 있습니다."], "needs_review"),
    "then_refusing": ([f"{RIGHT} {FREE}", "단, 거부 시 일부 서비스 이용이 제한됩니다."], "needs_review"),
    "then_join": ([f"{RIGHT} {FREE} 단, 거부 시 회원가입이 제한됩니다."], "deficient"),
    "but_join": ([f"{RIGHT} 상품 구매에는 제한이 없으나, 회원가입이 제한됩니다."], "deficient"),
    "then_blocked": ([f"{RIGHT} {FREE} 단, 거부 시 회원가입을 하실 수 없습니다."], "violation"),
    "real": ([f"{RIGHT} 서비스 이용이 제한됩니다."], "needs_review"),
    "real_join": ([f"{RIGHT} 회원가입이 제한됩니다."], "deficient"),
    "double_negative": ([f"{RIGHT} 서비스 이용에 제한이 없는 것은 아닙니다."], "needs_review"),
}


@pytest.mark.parametrize("rule", sorted(CONSENT))
@pytest.mark.parametrize("name", sorted(RESTRICTED))
def test_BARE_DENIED_LIMIT_real_restriction_stays(name, rule, tmp_path, monkeypatch):
    lines, status = RESTRICTED[name]
    found, _ = judged(rule, lines, tmp_path, monkeypatch)
    assert found["status"] == status and "forbid" in found["reason_codes"] and review_scope.not_checked(found) is None, (found["status"], found["reason"])
