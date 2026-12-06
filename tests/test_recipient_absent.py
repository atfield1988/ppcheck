"""제공받는 자가 화면에 없으면 '특정되어 있다'·'적합'으로 판정하지 않는다(유형 ID RECIPIENT-ABSENT, 외부 감사 S6-03·S6-04, 2026-12-06 사용자 승인).

원리: 수령자 특정(C3-02·B2-02)은 제공받는 자 값이 있을 때만 판단할 수 있다. 값이 없을 때 빈 결과를 돌려주면 기본(pass) 경로를 타서
C3-02 는 '화면에서 확인할 수 있는 요건을 충족합니다' 적합, B2-02 는 '제공받는 자는 화면에서 특정되어 있습니다'가 나와, 같은 블록의
C3-01·B2-01 '제공받는 자를 찾지 못했습니다' 미흡과 서로 반대되는 사실을 말했다. 값이 없으면 C3-02 는 해당없음(누락은 C3-01 이 지적),
B2-02 는 제공의 불가피성 확인(확인필요)은 그대로 두고 '특정되어 있다'는 문장 대신 수령자가 화면에 없다는 사실을 적는다.
변형: '라벨: 값'형·제공 목적이 먼저 오는 순서·표 머리글형, 선택(C-3)·필수(B-2).
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_rule_and_html import make_block

REFUSE = "동의를 거부할 수 있으며 거부해도 서비스 이용에 제한이 없습니다."
NO_RECIPIENT = [
    ("label", ["제공 목적: 사은품 배송", "제공 항목: 이름, 주소", "보유 및 이용 기간: 배송 완료 후 1개월"]),
    ("purpose_first", ["사은품 배송을 위해 아래 정보를 제공합니다.", "제공 항목: 이름, 휴대전화번호", "제공받는 자의 보유 및 이용 기간: 배송 완료 시까지"]),
    ("table_header", ["제공 목적 | 제공 항목 | 보유 기간", "설문 경품 발송 | 이름, 주소 | 발송 완료 후 3개월"]),
]


def _findings(header, body, mandatory):
    block = make_block([header, *body, REFUSE if not mandatory else "동의를 거부할 수 있으며 거부 시 주문이 불가합니다."], checked=False)
    return block, {f["rule_id"]: f for f in rule_engine.evaluate([block]) if f["consent_block_id"] == block.id}


@pytest.mark.parametrize("name,body", NO_RECIPIENT, ids=[n for n, _ in NO_RECIPIENT])
def test_RECIPIENT_ABSENT_optional_c3_02_is_not_conforming(name, body):
    block, by_rule = _findings("[선택] 개인정보 제3자 제공 동의", body, mandatory=False)
    assert "C-3" in block.case_ids, block.case_ids
    assert by_rule["C3-02"]["status"] == "not_applicable", by_rule["C3-02"]["reason"]
    assert "제공받는 자가 화면에 없어" in by_rule["C3-02"]["reason"]


@pytest.mark.parametrize("name,body", NO_RECIPIENT, ids=[n for n, _ in NO_RECIPIENT])
def test_RECIPIENT_ABSENT_mandatory_b2_02_does_not_claim_specified(name, body):
    block, by_rule = _findings("[필수] 개인정보 제3자 제공 동의", body, mandatory=True)
    assert "B-2" in block.case_ids, block.case_ids
    finding = by_rule["B2-02"]
    assert finding["status"] == "needs_review" and "특정되어 있습니다" not in finding["reason"], finding["reason"]
    assert "제공받는 자가 화면에 없어" in finding["reason"] and "불가피성" in finding["reason"]


LIST_ITEMS = ["[선택] 개인정보 제3자 제공 동의 >", "[선택] 제휴사 정보 제공 동의  보기", "[선택] 개인정보 제3자 제공 동의(상세보기)"]


@pytest.mark.parametrize("title", LIST_ITEMS)
def test_RECIPIENT_ABSENT_list_item_is_needs_review(title):
    """목록 항목(상세가 다른 화면)에서 제공받는 자가 안 보이는 것은 '찾지 못함' — 해당없음이 아니라 확인필요(목록 항목 원칙)."""
    block = make_block([title], checked=False)
    assert block.has_detail_link and "C-3" in block.case_ids, (block.has_detail_link, block.case_ids)
    finding = next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == "C3-02" and f["consent_block_id"] == block.id)
    assert finding["status"] == "needs_review" and "상세" in finding["reason"], finding["reason"]
