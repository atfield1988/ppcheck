"""한 동의 안에 [필수]·[선택] 항목이 선택 단위 없이 섞임 → CMN-05-03 미흡(유형 ID ITEM-CHOICE-MIXED, 2026-12-21 사용자 결정 A3 ④ — s5_05, 세트 4 new_02).

원리: 항목 칸·항목 줄에 붙은 '[필수]'·'[선택]' 표지가 둘 다 있는데 선택 항목만 가리키는 동의 단위가 따로 없으면, 선택 항목만 거부할 수 없다(법 제22조제1항·제5항 취지).
제목·컨트롤 줄의 표지는 그 동의 자체의 표지라 항목 표지로 세지 않는다.
좁힌 범위(사용자 확인 대상): ① 화면이 '선택 항목은 입력하지 않아도 된다'고 밝히면 입력 여부가 선택 수단이라 지적하지 않는다. ② 필수·선택 표지가 없어
유형을 가정한 동의(type_source assumed)에 동의 수단도 보이지 않으면 선택 단위가 앞 화면에 있을 수 있어 확인필요 + 질의다(유형 미상이면 낮추는 2026-11-22 결정과 같은 원리).
"""
from __future__ import annotations

import pytest

from test_structure_units import run

REFUSAL = "동의를 거부할 권리가 있으며, 거부하시면 강좌 추천을 받아보실 수 없습니다."
HEAD = [("□", 40.0), ("[필수] 강좌 추천 정보 수집·이용 동의", 80.0)]
END = ["보유 기간: 동의일로부터 1년", REFUSAL]


def multi(rows):
    views, findings = run([rows])
    return next(f for f in findings if f["rule_id"] == "CMN-05-03" and f["consent_block_id"] == views[0].id)


VARIANTS = {
    "one_line": [HEAD, "수집 목적: 강좌 추천 통계", "수집 항목: (필수) 이름, 나이대 / (선택) 직업, 관심 분야", *END],
    "two_item_lines": [HEAD, "수집 목적: 강좌 추천 통계", "수집 항목: [필수] 이름, 나이대", "수집 항목: [선택] 직업, 관심 분야", *END],
    "table_cell": [HEAD, [("수집 항목", 80.0), ("수집 목적", 600.0), ("보유 기간", 1000.0)], [("[필수] 이름, 나이대,", 80.0), ("강좌 추천 통계", 600.0), ("동의일로부터 1년", 1000.0)],
                   [("[선택] 직업, 관심 분야", 80.0)], REFUSAL],
}


@pytest.mark.parametrize("name", sorted(VARIANTS))
def test_ITEM_CHOICE_MIXED_is_deficient(name):
    result = multi(VARIANTS[name])
    assert result["status"] == "deficient" and "item_choice" in result["reason_codes"], result["reason"]
    assert "제22조제1항·제5항" in result["reason"]


NEGATIVES = {
    "separate_unit": [HEAD, "수집 목적: 강좌 추천 통계", "수집 항목: (필수) 이름, 나이대 / (선택) 직업, 관심 분야", "보유 기간: 동의일로부터 1년", REFUSAL,
                      [("□", 40.0), ("선택 항목(직업, 관심 분야) 수집에 동의", 80.0)]],
    "only_mandatory": [HEAD, "수집 목적: 강좌 추천 통계", "수집 항목: (필수) 이름, 나이대", *END],
    "title_tag_only": [HEAD, "수집 목적: 강좌 추천 통계", "수집 항목: 이름, 나이대", *END],
    "blank_allowed": [HEAD, "수집 목적: 강좌 추천 통계", "수집 항목: (필수) 이름, 나이대 / (선택) 직업, 관심 분야", "선택 항목은 입력하지 않으셔도 강좌를 신청하실 수 있습니다.", *END],
}


@pytest.mark.parametrize("name", sorted(NEGATIVES))
def test_ITEM_CHOICE_MIXED_counterexamples(name):
    assert "item_choice" not in multi(NEGATIVES[name])["reason_codes"]


def test_ITEM_CHOICE_MIXED_untyped_consent_without_means_needs_review():
    result = multi(["강좌 추천 정보 수집·이용 동의", "수집 목적: 강좌 추천 통계", "수집 항목: (필수) 이름, 나이대 / (선택) 직업, 관심 분야", *END])
    assert result["status"] == "needs_review" and "item_choice" in result["reason_codes"], result["reason"]
    assert any("선택 항목만 따로" in question for question in result["audit_questions"])
