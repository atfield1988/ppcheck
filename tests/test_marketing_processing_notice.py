"""개인정보를 마케팅에 활용하는 처리 동의의 고지 누락(MARKETING-NOTICE, 2026-12-24 사용자 지시 묶음 8-1, 외부 감사 검증 IA-149). OCR 없음.

원리: 개인정보를 마케팅에 활용하는 동의도 개인정보 처리 동의라 목적·항목·보유기간을 알려야 한다(법 제15조제2항). 빠지면 C1-01 미흡이다.
- 광고 수신만 받는 동의(정보통신망법 제50조)와 거래 알림뿐인 동의에는 적용하지 않는다.
- 상세가 다른 화면에 있는 목록 항목은 기존대로 확인필요다.
- 다른 Case 규칙이 고지 칸을 보는 동의(제3자 제공 등)와 '수집·이용' 제목이 있는 동의(C-1)는 기존 규칙이 본다.
- 거부권은 CMN-02-02 가 보고, 거부 불이익(C1-02)은 C5-08 과 같은 사실이라 새로 평가하지 않는다.
문구는 감사 재현 화면·회귀 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from table_screens import consent_table
from test_processing_denial import screen
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

PURPOSE = "이용 목적: 신간 도서 홍보"
ITEMS = "이용 항목: 이름, 이메일 주소"
KEEP = "보유 기간: 동의 철회 시까지"
REFUSE = "동의를 거부하실 수 있으며, 거부 시 신간 홍보 안내를 받으실 수 없습니다."
TITLES = ["[선택] 고객정보 마케팅 이용 동의", "신간 홍보 목적의 회원정보 활용 동의(선택)", "[선택] 서점 마케팅 활용에 관한 동의", "[필수] 독자정보 마케팅 활용 동의"]


def applied(result, rule: str) -> bool:
    return any(item["rule_id"] == rule and item["reason_codes"] != ["not_selected"] for item in result["findings"])


@pytest.mark.parametrize("title", TITLES)
@pytest.mark.parametrize("lines,missing", [((PURPOSE, REFUSE), ("개인정보 항목", "보유 및 이용 기간")), ((REFUSE, ITEMS, KEEP), ("이용 목적",)), ((PURPOSE, KEEP, REFUSE), ("개인정보 항목",)),
                                           ((ITEMS, PURPOSE, REFUSE), ("보유 및 이용 기간",))])
def test_MARKETING_NOTICE_missing_fields_are_deficient(title, lines, missing, analyse):  # noqa: F811
    status, reason = found(analyse(screen(title, *lines)), "C1-01")
    assert status == "deficient" and all(name in reason for name in missing) and "제15조제2항" in reason, reason


@pytest.mark.parametrize("title", TITLES)
def test_MARKETING_NOTICE_complete_fields_are_conforming(title, analyse):  # noqa: F811
    assert found(analyse(screen(title, PURPOSE, ITEMS, KEEP, REFUSE)), "C1-01")[0] == "conforming"


@pytest.mark.parametrize("head,row,expected", [(["이용 목적", "이용 항목"], ["신간 도서 홍보", "이름, 이메일 주소"], "deficient"), (["이용 항목", "보유 기간"], ["이름, 이메일 주소", "동의 철회 시까지"], "deficient"),
                                               (["이용 목적", "이용 항목", "보유 기간"], ["신간 도서 홍보", "이름, 이메일 주소", "동의 철회 시까지"], "conforming")])
def test_MARKETING_NOTICE_table_without_a_column(head, row, expected, analyse):  # noqa: F811
    result = analyse(consent_table("[선택] 고객정보 마케팅 이용 동의", [40 + 320 * i for i in range(len(head) + 1)], [head, row], [REFUSE]))
    assert found(result, "C1-01")[0] == expected


def test_MARKETING_NOTICE_purpose_alone_in_the_body(analyse):  # noqa: F811
    """제목에 마케팅이 없어도 목적 칸이 홍보이면 마케팅에 활용하는 처리 동의다."""
    assert found(analyse(screen("[선택] 독서 취향 정보 활용 동의", "이용 목적: 신간 도서 홍보 및 판매 권유", REFUSE)), "C1-01")[0] == "deficient"


# ----- 적용하지 않는 것 --------------------------------------------------------------------------
@pytest.mark.parametrize("title,lines", [("[선택] 서점 광고성 정보 문자 수신 동의", ("신간이 나오면 문자로 알려 드립니다.", "수신거부는 무료 080-000-0000 으로 하실 수 있습니다.", REFUSE)),
                                         ("[선택] 광고성 정보 이메일 수신에 동의합니다", ("전송자: 가온서점", "한 달에 두 번 보내 드립니다.", REFUSE)),
                                         ("[선택] 도서 배송 상태 문자 수신 동의", (ITEMS, KEEP, "동의를 거부하실 수 있으며, 거부 시 배송 문자를 받으실 수 없습니다."))])
def test_MARKETING_NOTICE_does_not_apply_to_reception_only_consents(title, lines, analyse):  # noqa: F811
    assert not applied(analyse(screen(title, *lines)), "C1-01")


def test_MARKETING_NOTICE_does_not_repeat_the_third_party_check(analyse):  # noqa: F811
    result = analyse(screen("[선택] 홍보를 위한 개인정보 제3자 제공 동의", "제공받는 자: 주식회사 나래문고(02-000-0000)", "제공 목적: 신간 도서 홍보", REFUSE))
    assert found(result, "C3-01")[0] == "deficient" and not applied(result, "C1-01")


@pytest.mark.parametrize("title", ["[선택] 고객정보 마케팅 이용 동의 >", "[선택] 서점 마케팅 활용에 관한 동의 보기", "[선택] 고객정보 마케팅 이용 동의"])
def test_MARKETING_NOTICE_list_items_stay_needs_review(title, analyse):  # noqa: F811
    assert found(analyse(screen(title)), "C1-01")[0] == "needs_review"


def test_MARKETING_NOTICE_refusal_right_is_left_to_the_common_rule(analyse):  # noqa: F811
    result = analyse(screen("[선택] 고객정보 마케팅 이용 동의", PURPOSE, ITEMS, KEEP))
    status, reason = found(result, "C1-01")
    assert status == "conforming" and "CMN-02-02" in reason and found(result, "CMN-02-02")[0] == "deficient"


def test_MARKETING_NOTICE_does_not_add_the_disadvantage_rule(analyse):  # noqa: F811
    result = analyse(screen("[선택] 고객정보 마케팅 이용 동의", PURPOSE, "동의하지 않으시면 회원가입을 하실 수 없습니다."))
    assert not applied(result, "C1-02") and found(result, "C5-08")[0] == "violation"


def test_MARKETING_NOTICE_finding_belongs_to_the_marketing_case(analyse):  # noqa: F811
    result = analyse(screen("[선택] 고객정보 마케팅 이용 동의", PURPOSE, REFUSE))
    assert next(item for item in result["findings"] if item["rule_id"] == "C1-01")["case_id"] == "C-5"
