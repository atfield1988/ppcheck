"""동의를 거부하면 무엇이 제한되는가, 거부할 수 있다고 알리는가, 그 고지가 어느 동의의 것인가
(2026-12-24 사용자 지시 묶음 7 B-2, 2026-12-23 결정 Q5, 외부 감사 검증 IA-132·136·142, N-06·08·10). OCR 없음.

원리:
- RESTRICTED-OBJECT: 제한되는 대상 전체가 본래 서비스(회원가입·회원 등록·구매·주문·결제·회원 서비스)일 때만 본래 서비스 제한이다. 본래 서비스 낱말이 다른 말을
  꾸미면('구매 포인트 적립'·'가입 혜택') 그 부가 기능이 대상이다. '되지 않습니다'·'진행되지 않습니다'는 이용 불가, '어렵습니다'는 제한과 같고,
  '동의하셔야만 …됩니다'는 동의하지 않으면 안 된다는 말이다.
- REFUSAL-MEANING: '동의하지 않아도 된다', '동의는 선택이며 거부해도 …'처럼 거부할 수 있다는 사실이 드러나면 거부권 고지다. '선택 사항입니다'만으로는 아니다.
- OVERSEAS-EFFECT: 국외 이전 거부의 결과('이용이 어렵습니다')는 거부의 효과다. 거부하면 회원가입이 안 되면 다른 선택 동의와 같이 위반이다.
- UNMARKED-VAGUE(Q5 ①): 필수·선택 표시가 없는 마케팅 동의에서 대상이 불분명한 이용 불가 문구만으로는 필수 동의로 보지 않는다.
- OWN-REFUSAL(Q5 ②): 거부권 문장이 마지막 동의의 본문·칸 안에 있거나 불이익이 그 동의에만 해당하면 앞의 동의에 적용하지 않는다.
문구는 감사 재현 화면·회귀 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from test_structure_units import run

RIGHT = "동의를 거부할 권리가 있습니다. "
KINDS = {
    "marketing": (["[선택] 공방 소식 마케팅 활용 동의", "이용 목적: 공방 행사 홍보", "이용 항목: 이름, 연락처", "보유 기간: 동의 철회 시까지"], "C5-08"),
    "general": (["[선택] 공방 후기 수집·이용 동의", "수집 목적: 후기 분석", "수집 항목: 이름, 이용 날짜", "보유 기간: 후기 등록일로부터 6개월"], "C1-02"),
    "third-party": (["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 주식회사 가온공방(02-000-0000)", "제공 목적: 공동 전시 운영", "제공 항목: 이름", "제공받는 자의 보유·이용 기간: 제공일로부터 1년"], "C3-03"),
}


def boxed(lines: list[str]) -> list:
    return [[("□", 40.0), (lines[0], 80.0)], *lines[1:]]


def status(result, view, rule: str) -> str:
    return next(item["status"] for item in result if item["rule_id"] == rule and item["consent_block_id"] == view.id)


def judged(kind: str, sentence: str) -> dict[str, str]:
    lines, rule = KINDS[kind]
    views, findings = run([boxed([*lines, sentence])])
    return {"case": status(findings, views[0], rule), "CMN-02-02": status(findings, views[0], "CMN-02-02")}


# ----- RESTRICTED-OBJECT ------------------------------------------------------------------------
@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("sentence", ["동의를 거부하시면 구매 적립금 지급이 불가합니다.", "동의하지 않으시면 가입 기념품을 받으실 수 없습니다.", "동의를 거부하실 경우 구매 상품평 작성이 제한됩니다.",
                                      "동의하지 않을 경우 가입 축하 선물 제공이 제한됩니다.", "거부하시면 결제 할인 적용이 불가합니다.", "미동의 시 주문 상태 알림 수신이 되지 않습니다.",
                                      "거부하시면 구매 및 가입 혜택 제공이 불가합니다."])
def test_RESTRICTED_OBJECT_side_feature_is_not_the_core_service(sentence, kind):
    result = judged(kind, RIGHT + sentence)
    assert result["case"] == "needs_review" and result["CMN-02-02"] == "needs_review"


@pytest.mark.parametrize("sentence", ["동의를 거부하시면 구매 고객 할인 소식을 받으실 수 없습니다.", "동의하지 않으시면 가입 회원 이벤트 안내 제공이 제한됩니다.", "미동의 시 구매 혜택 안내가 불가합니다."])
def test_RESTRICTED_OBJECT_own_feature_follows_the_existing_criterion(sentence):
    result = judged("marketing", RIGHT + sentence)
    assert result == {"case": "needs_review", "CMN-02-02": "conforming"}


CORE_BLOCKED = ["미동의 시 회원 등록이 되지 않습니다.", "동의하셔야만 회원가입이 완료됩니다.", "거부하시면 주문이 진행되지 않습니다.", "동의하지 않으시면 회원가입 및 서비스 이용이 불가합니다.",
                "거부 시 결제를 진행하실 수 없습니다.", "동의하신 경우에만 구매하실 수 있습니다.", "동의하지 않을 경우 회원 가입 절차 진행이 불가합니다.", "동의하셔야 회원 등록을 하실 수 있습니다.",
                "동의하지 않으시면 구매하신 상품의 배송이 불가합니다.", "거부하실 경우 회원가입과 포인트 적립이 불가합니다.", "동의하지 않으시면 회원가입 등이 불가합니다.", "거부하시면 구매하실 수가 없습니다."]


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("sentence", CORE_BLOCKED)
def test_RESTRICTED_OBJECT_core_service_unavailable_is_violation(sentence, kind):
    assert judged(kind, sentence)["case"] == "violation"


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("sentence", ["동의하지 않으시면 회원가입이 어렵습니다.", "거부하실 경우 주문 접수가 제한됩니다.", "거부 시 회원 서비스 이용이 어려울 수 있습니다.", "미동의 시 구매 및 결제가 제한됩니다.",
                                      "거부하시면 가입 자격이 제한됩니다.", "동의하지 않을 경우 구매, 적립이 제한됩니다."])
def test_RESTRICTED_OBJECT_core_service_limited_is_deficient(sentence, kind):
    assert judged(kind, sentence)["case"] == "deficient"


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("sentence", ["필수 항목에 동의하셔야 회원가입이 완료됩니다.", "동의하지 않으셔도 회원 등록이 됩니다.", "거부하셔도 주문은 그대로 진행됩니다.", "동의하셔야만 추첨 행사 참여가 완료됩니다.",
                                      "거부하시더라도 구매에는 문제가 되지 않습니다.", "필수 동의 항목에 모두 동의하신 경우에만 가입하실 수 있습니다.",
                                      "동의하신 경우에만 할인된 가격으로 구매하실 수 있습니다.", "이용약관에 동의하셔야 가입이 완료됩니다."])
def test_RESTRICTED_OBJECT_counterexamples(sentence, kind):
    assert judged(kind, RIGHT + sentence)["case"] not in ("violation", "deficient")


# ----- REFUSAL-MEANING ----------------------------------------------------------------------------
@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("sentence", ["동의하지 않으셔도 됩니다.", "이 동의는 선택이며 거부하셔도 불이익은 없습니다.", "동의는 선택 사항이므로 동의하지 않으셔도 이용에 지장이 없습니다.", "동의하지 않을 자유가 있습니다.",
                                      "원하지 않으시면 체크하지 않으셔도 공방을 이용하실 수 있습니다.", "동의 여부는 자유이며 동의하지 않아도 무방합니다."])
def test_REFUSAL_MEANING_is_a_refusal_notice(sentence, kind):
    lines, _ = KINDS[kind]
    views, findings = run([boxed([*lines, sentence])])
    assert "refusal_right" in views[0].slots and status(findings, views[0], "CMN-02-02") != "deficient"


@pytest.mark.parametrize("sentence", ["동의는 선택 사항입니다.", "동의하지 않으시면 안 됩니다.", "설문에 참여하지 않으셔도 됩니다.", "비밀번호는 입력하지 않으셔도 됩니다.", "동의하지 않으셔도 이용 내역은 보관됩니다."])
def test_REFUSAL_MEANING_counterexamples(sentence):
    views, findings = run([boxed([*KINDS["general"][0], sentence])])
    assert "refusal_right" not in views[0].slots and status(findings, views[0], "CMN-02-02") == "deficient"


# ----- OVERSEAS-EFFECT ----------------------------------------------------------------------------
OVERSEAS = ["개인정보 국외 이전 동의", "이전 항목: 이름, 이메일", "이전 국가: 일본", "이전 일시 및 방법: 신청할 때 전산망으로 전송", "이전받는 자: Gaon Studio Ltd.(help@example.com)", "이전받는 자의 이용 목적: 해외 전시 운영",
            "보유 기간: 이전일로부터 1년"]


@pytest.mark.parametrize("effect", ["해외 전시 관람이 어렵습니다", "해외 지점 이용이 어렵습니다", "해외 지점 이용에 어려움이 있습니다", "해외 작품 배송이 어려울 수 있습니다"])
@pytest.mark.parametrize("mark", ["[필수] ", "[선택] "])
def test_OVERSEAS_EFFECT_difficulty_is_the_effect_of_refusal(effect, mark):
    views, findings = run([boxed([mark + OVERSEAS[0], *OVERSEAS[1:], f"고객센터에 연락하여 국외 이전을 거부하실 수 있으며, 거부하시면 {effect}."])])
    rule = "B3-02" if mark.startswith("[필수") else "C6-01"
    finding = next(item for item in findings if item["rule_id"] == rule and item["consent_block_id"] == views[0].id)
    assert "효과" not in finding["reason"], finding["reason"]
    if rule == "C6-01":
        assert status(findings, views[0], "C6-02") not in ("violation", "deficient")


@pytest.mark.parametrize("result,expected", [("회원가입이 불가합니다", "violation"), ("회원 등록이 되지 않습니다", "violation"), ("상품 구매가 어렵습니다", "deficient"), ("해외 지점 이용이 불가합니다", "needs_review")])
def test_OVERSEAS_EFFECT_refusal_that_blocks_the_core_service(result, expected):
    views, findings = run([boxed(["[선택] " + OVERSEAS[0], *OVERSEAS[1:], f"국외 이전을 거부하실 수 있으나, 거부하시면 {result}."])])
    assert status(findings, views[0], "C6-02") == expected


# ----- UNMARKED-VAGUE(Q5 ①) ------------------------------------------------------------------------
@pytest.mark.parametrize("sentence", ["동의하지 않으시면 해당 서비스 이용이 불가합니다.", "동의를 거부하실 경우 관련 서비스를 이용하실 수 없습니다.", "동의하지 않으시면 일부 서비스 제공이 불가합니다."])
def test_UNMARKED_VAGUE_restriction_does_not_make_a_marketing_consent_mandatory(sentence):
    views, findings = run([boxed(["공방 소식 마케팅 활용 동의", *KINDS["marketing"][0][1:], sentence])])
    assert views[0].type_source != "inferred" and status(findings, views[0], "C5-08") == "needs_review"


@pytest.mark.parametrize("sentence", ["동의하지 않으시면 회원가입이 불가합니다.", "미동의 시 회원 등록이 되지 않습니다.", "동의하셔야만 가입이 완료됩니다."])
def test_UNMARKED_VAGUE_named_core_service_is_still_mandatory(sentence):
    views, findings = run([boxed(["공방 소식 마케팅 활용 동의", *KINDS["marketing"][0][1:], sentence])])
    assert (views[0].type, views[0].type_source) == ("B", "inferred") and status(findings, views[0], "C5-08") == "violation"


def test_UNMARKED_VAGUE_other_consents_stay_mandatory():
    views, _ = run([boxed(["공방 후기 수집·이용 동의", *KINDS["general"][0][1:], "동의하지 않으시면 해당 서비스 이용이 불가합니다."])])
    assert (views[0].type, views[0].type_source) == ("B", "inferred")


# ----- OWN-REFUSAL(Q5 ②) ----------------------------------------------------------------------------
FIRST = ["[필수] 공방 이용 후기 수집·이용 동의", "수집 목적: 후기 분석", "수집 항목: 이름, 이용 날짜", "보유 기간: 후기 등록일로부터 6개월"]
LAST = KINDS["marketing"][0]


def shared(last: list, *extra) -> dict:
    views, _ = run([boxed(FIRST), last, *extra])
    first = next(view for view in views if view.header_text == FIRST[0])
    owner = next(view for view in views if view.header_text == LAST[0])
    assert "refusal_right" in owner.slots
    return first.shared_slots


OWN = {
    "effect-only-here": [*LAST, "위 동의를 거부할 권리가 있으며, 거부 시 할인 소식을 받으실 수 없습니다."],
    "effect-only-here-2": [*LAST, "상기 동의를 거부하실 수 있습니다. 다만 거부하시면 이벤트 안내가 제공되지 않습니다."],
    "inside-the-body": [*LAST[:2], "위 동의를 거부하실 수 있습니다.", *LAST[2:]],
    "in-a-field": [*LAST, "동의 거부권: 위 동의를 거부하실 수 있습니다."],
    "field-in-the-middle": [*LAST[:2], [("동의 거부권", 40.0), ("위 동의를 거부하실 수 있습니다.", 300.0)], *LAST[2:]],
}


@pytest.mark.parametrize("case", OWN)
def test_OWN_REFUSAL_is_not_spread_to_other_consents(case):
    assert not shared(boxed(OWN[case]))


def test_OWN_REFUSAL_fragment_below_the_last_consent():
    assert not shared(boxed(LAST), ["위 동의를 거부할 권리가 있으며, 거부 시 공방 행사 홍보 안내를 받으실 수 없습니다."])


@pytest.mark.parametrize("sentence", ["위 동의를 거부하실 수 있습니다.", "위 동의를 거부하실 수 있으며, 거부 시 서비스 이용이 제한될 수 있습니다.",
                                      "각 동의를 거부할 권리가 있으며, 필수 동의를 거부하시면 회원가입이, 선택 동의를 거부하시면 할인 소식 수신이 제한됩니다.",
                                      "위 동의를 거부하실 수 있으며, 거부하시면 회원가입이 제한되거나 할인 소식을 받으실 수 없습니다."])
@pytest.mark.parametrize("separate", [True, False])
def test_OWN_REFUSAL_common_notice_still_applies_to_all(sentence, separate):
    slots = shared(boxed(LAST), [sentence]) if separate else shared(boxed([*LAST, sentence]))
    assert "refusal_right" in slots
