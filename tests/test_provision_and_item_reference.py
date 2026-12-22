"""CMN-03-01 확인필요 두 가지(2026-12-21 사용자 결정 A3 ⑥·⑦ — s5_11, s5_19).

PROVISION-NO-RECIPIENT 원리: 고지 칸 값 밖의 문장·제목이 개인정보의 처리 행위로 '수집·이용'과 '제공'을 나란히 적었는데 제공받는 자 칸이 없고
  제3자 제공 블록으로도 보이지 않으면, 제3자 제공이 있는지 화면으로 알 수 없다 → 확인필요 + 질의.
  '정보 제공'·'서비스 제공'처럼 제공의 대상이 개인정보가 아닌 말, '제공하지 않습니다', 고지 칸(목적 등) 값 속의 말은 보지 않는다.
ITEMS-REFERENCE-ONLY 원리: 항목 칸의 모든 절이 다른 동의의 개인정보를 가리키거나('…에 동의한 개인정보') 추가 항목이 없다는 말뿐이면 이 화면에서 항목을 특정할 수 없다
  → 확인필요 + 질의. 구체적 항목이 하나라도 적힌 절이 있으면 해당하지 않는다.
"""
from __future__ import annotations

import pytest

from test_structure_units import run

REFUSAL = "동의를 거부할 권리가 있으며, 거부하시면 강좌 추천을 받아보실 수 없습니다."
HEAD = [("□", 40.0), ("[선택] 강좌 추천 정보 수집·이용 동의", 80.0)]
SLOTS = ["수집 목적: 강좌 추천 통계", "수집 항목: 이름, 나이대", "보유 기간: 동의일로부터 1년", REFUSAL]


def retention(rows):
    views, findings = run([rows])
    return next(f for f in findings if f["rule_id"] == "CMN-03-01" and f["consent_block_id"] == views[0].id)


PROVISION = {
    "intro_sentence": [HEAD, "배움터는 다음과 같이 고객의 개인정보를 수집·이용·제공합니다.", *SLOTS],
    "with_particle": [HEAD, *SLOTS, "회원 정보의 이용 및 제공에 관한 자세한 내용은 고객센터에 문의하십시오."],
    "title": [[("□", 40.0), ("[선택] 개인정보 수집, 이용 및 제공 동의", 80.0)], *SLOTS],
}


@pytest.mark.parametrize("name", sorted(PROVISION))
def test_PROVISION_NO_RECIPIENT_needs_review(name):
    result = retention(PROVISION[name])
    assert result["status"] == "needs_review" and "provision_unclear" in result["reason_codes"], result
    assert any("제3자 제공이 있는지, 있다면 제공받는 자를 고지하는지" in question for question in result["audit_questions"])


PROVISION_NEG = {
    "service_provision": [HEAD, "서비스 이용 및 제공에 필요한 최소한의 정보만 받습니다.", *SLOTS],
    "information_offer": [HEAD, "추천 강좌 정보 제공을 위해 개인정보를 수집·이용합니다.", *SLOTS],
    "negated": [HEAD, "개인정보를 목적 외로 이용하거나 제공하지 않으며, 개인정보를 이용·제공하지 않습니다.", *SLOTS],
    "purpose_value": [HEAD, "수집 목적: 회원 정보 이용 및 제공 이력 확인", *SLOTS[1:]],
    "recipient_named": [HEAD, "배움터는 다음과 같이 개인정보를 수집·이용·제공합니다.", *SLOTS[:3], "제공받는 자: 주식회사 새봄(02-555-0134)", REFUSAL],
}


@pytest.mark.parametrize("name", sorted(PROVISION_NEG))
def test_PROVISION_NO_RECIPIENT_counterexamples(name):
    assert "provision_unclear" not in retention(PROVISION_NEG[name])["reason_codes"]


REFERENCE = ["회원가입 시 동의한 개인정보", "필수 동의서에 기재된 항목과 동일", "추가 수집 항목 없음, 가입 신청에 동의하신 정보를 활용", "수강 신청 동의 항목과 같음"]


@pytest.mark.parametrize("value", REFERENCE)
def test_ITEMS_REFERENCE_ONLY_needs_review(value):
    result = retention([HEAD, SLOTS[0], f"수집 항목: {value}", *SLOTS[2:]])
    assert result["status"] == "needs_review" and "items_reference" in result["reason_codes"], result
    assert any("가리키는 동의의 항목과 같은지, 추가 수집 항목이 있는지" in question for question in result["audit_questions"])


@pytest.mark.parametrize("value", ["이름, 나이대", "회원가입 시 동의한 개인정보(이름, 나이대)", "마케팅 수신 동의 여부", "수강 신청에 동의한 개인정보, 직업", "문자 수신 동의(휴대전화번호)"])
def test_ITEMS_REFERENCE_ONLY_counterexamples(value):
    assert "items_reference" not in retention([HEAD, SLOTS[0], f"수집 항목: {value}", *SLOTS[2:]])["reason_codes"]
