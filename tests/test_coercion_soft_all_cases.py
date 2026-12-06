"""선택 동의 거부 시 '본래 서비스 제한' 문구는 모든 선택 동의 Case 규칙이 본다(유형 ID COERCION-SOFT-CASES, 외부 감사 S4-01·CS-F01, 2026-12-06 사용자 승인).

원리: 법 제22조제5항은 선택 동의(제1항제7호 홍보·판매 권유 포함)를 거부했다는 이유로 재화·서비스 제공을 거부하지 못하게 한다.
'거부하면 회원가입·구매 등 본래 서비스가 제한된다'(coercion_soft_core)는 미흡, 대상이 분명하지 않은 '서비스 이용이 제한될 수 있다'(coercion_soft)는
확인필요다(2026-11-20 배치 1). C1-02·C3-03 에만 있던 이 점검을 C2-02(민감정보)·C4-04(목적 외)·C5-08(마케팅)·C6-02(국외 이전)에도 둔다.
CMN-02-01 은 같은 블록에 해당 Case 규칙이 있으면 강제 문구를 보지 않으므로(배치 1 Q5), 고치기 전에는 아무 규칙도 이 문구를 지적하지 않았다.
변형: 문장형·'라벨: 값' 형·문장이 항목 앞에 오는 배치, 서로 다른 본래 서비스(가입·구매·결제). 반례: 본래 서비스는 이용할 수 있다고 밝히는 문장.
"""
from __future__ import annotations

import pytest

from test_rule_and_html import make_block, status_of

BLOCKS = {
    "C5-08": ["[선택] 광고성 정보 수신 동의", "할인 행사 광고를 문자와 이메일로 보내드립니다.", "보유 기간: 동의 철회 시까지"],
    "C2-02": ["[선택] 민감정보 수집·이용 동의", "수집 항목: 건강 정보(복용 중인 약)", "수집 목적: 맞춤 영양 상담", "보유 및 이용 기간: 동의 철회 시까지"],
    "C4-04": ["[선택] 개인정보 목적 외 이용 동의", "이용 목적: 제휴 카드 상품 안내", "이용 항목: 이름, 휴대전화번호", "보유 및 이용 기간: 동의 철회 시까지"],
    "C6-02": ["[선택] 개인정보 국외 이전 동의", "이전 항목: 이름, 이메일", "이전 국가: 일본", "이전 시기 및 방법: 신청 시 네트워크 전송",
              "이전받는 자: Example KK(privacy@example.jp)", "이전받는 자의 이용목적: 해외 배송 대행", "보유 및 이용 기간: 배송 완료 후 6개월"],
}
CASE_OF = {"C5-08": "C-5", "C2-02": "C-2", "C4-04": "C-4", "C6-02": "C-6"}

# (이름, 문장, 넣는 위치: end | label | front)
CORE = [
    ("sentence_signup", "동의하지 않으시면 회원가입이 제한됩니다.", "end"),
    ("label_purchase", "거부 시 불이익: 미동의 시 상품 구매가 제한될 수 있습니다.", "label"),
    ("front_payment", "본 동의를 거부할 경우 결제 서비스 이용이 제한됩니다.", "front"),
]
SOFT = "동의를 거부하시면 서비스 이용이 제한될 수 있습니다."
FINE = "동의를 거부하셔도 회원가입과 구매는 그대로 이용하실 수 있습니다."


def _lines(rule: str, sentence: str, where: str) -> list[str]:
    lines = list(BLOCKS[rule])
    if where == "front":
        return [lines[0], sentence, *lines[1:]]
    return [*lines, sentence]


@pytest.mark.parametrize("rule", sorted(BLOCKS))
@pytest.mark.parametrize("name,sentence,where", CORE, ids=[c[0] for c in CORE])
def test_COERCION_SOFT_CASES_core_service_restriction_is_deficient(rule, name, sentence, where):
    block = make_block(_lines(rule, sentence, where), checked=False)
    assert block.type == "C" and CASE_OF[rule] in block.case_ids, (block.type, block.case_ids)
    from app.services import rule_engine
    findings = rule_engine.evaluate([block])
    finding = next(f for f in findings if f["rule_id"] == rule and f["consent_block_id"] == block.id)
    assert finding["status"] == "deficient" and "법 제22조제5항" in finding["reason"], finding["reason"]
    # 같은 사실을 두 번 세지 않는다(배치 1 Q5): CMN-02-01 은 Case 규칙에 맡긴다
    assert status_of(findings, "CMN-02-01", block.id) != "deficient"


@pytest.mark.parametrize("rule", sorted(BLOCKS))
def test_COERCION_SOFT_CASES_unclear_target_is_needs_review(rule):
    from app.services import rule_engine
    block = make_block(_lines(rule, SOFT, "end"), checked=False)
    finding = next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == rule and f["consent_block_id"] == block.id)
    assert finding["status"] == "needs_review" and "제한 대상이 분명하지 않습니다" in finding["reason"], finding["reason"]


@pytest.mark.parametrize("rule", sorted(BLOCKS))
def test_COERCION_SOFT_CASES_counterexample_core_service_available(rule):
    from app.services import rule_engine
    block = make_block(_lines(rule, FINE, "end"), checked=False)
    finding = next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == rule and f["consent_block_id"] == block.id)
    assert finding["status"] not in ("violation", "deficient"), finding["reason"]
    assert "제한" not in " ".join(finding.get("reason_codes") or []) and "본래 서비스(회원가입 등)가 제한" not in finding["reason"]
