"""라벨 뒤에 짧은 괄호가 붙은 제목과 번호 제목의 끝(유형 ID LABEL-QUALIFIED, 2026-12-26 사용자 지시 시범 적용 A-1).

원리:
- '3. 보유기간(근거)'·'수집 항목(필수)'처럼 라벨 뒤에 붙은 짧은 괄호가 그 칸이 무엇인지 덧붙이는 말이고 값이 아래 줄(또는 콜론 뒤)에 오면 줄 전체가 라벨이다.
- 번호가 붙은 라벨의 값은 다음 번호의 제목에서 끝난다. 그 제목이 고지 라벨이 아니어도('4. 문의처') 같다.
반례: 괄호 안이 값인 것('보유 기간(동의일로부터 1년)', '수집 항목(이름, 이메일)', 아래에 값이 없는 '제공받는 자(늘봄택배)')은 지금처럼 괄호 안이 값이다.
값 안의 번호 목록('1. … 2. …')과 번호가 이어지지 않는 줄은 값을 끊지 않는다.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from pilot_screens import analyse, draw, finding, units
from test_rule_and_html import make_block, status_of

REFUSAL = "동의를 거부할 권리가 있으며, 거부하셔도 불이익이 없습니다."


def slots(lines):
    view = make_block(lines, checked=False)
    return view, {name: slot["value"].replace(" ", "") for name, slot in view.slots.items()}


TITLES = {
    "basis": (["[선택] 독서 모임 정보 수집·이용 동의", "1. 수집 목적", "모임 조 편성", "2. 수집 항목", "이름, 연락처", "3. 보유기간(근거)", "모임 종료일로부터 1년", "4. 동의 거부권", REFUSAL],
              {"purpose": "모임조편성", "items": "이름,연락처", "retention_period": "모임종료일로부터1년"}),
    "required_items": (["[선택] 요리 강좌 정보 수집·이용 동의", "가. 이용 목적 (상세)", "강좌 반 배정", "나. 수집 항목 (필수)", "이름, 생년월일", "다. 보유 및 이용 기간 (파기)", "강좌 종료 후 6개월", REFUSAL],
                       {"purpose": "강좌반배정", "items": "이름,생년월일", "retention_period": "강좌종료후6개월"}),
    "unnumbered": (["[선택] 산책 모임 정보 수집·이용 동의", "수집 목적", "참가자 만족도 조사", "수집 항목(선택 항목)", "연령대, 관심 코스", "보유 기간(법적 근거)", "산책 모임 종료일로부터 3개월", REFUSAL],
                   {"purpose": "참가자만족도조사", "items": "연령대,관심코스", "retention_period": "산책모임종료일로부터3개월"}),
    "colon": (["[선택] 사진전 정보 수집·이용 동의", "① 수집 목적(개요): 관람객 의견 조사", "② 수집 항목(필수): 이름, 이메일", "③ 보유 기간(근거): 전시 종료일로부터 60일", REFUSAL],
              {"purpose": "관람객의견조사", "items": "이름,이메일", "retention_period": "전시종료일로부터60일"}),
}


@pytest.mark.parametrize("name", sorted(TITLES))
def test_LABEL_QUALIFIED_title_with_short_parenthesis_is_a_label(name):
    lines, expected = TITLES[name]
    view, found = slots(lines)
    assert {key: found.get(key) for key in expected} == expected
    findings = rule_engine.evaluate([view])
    assert status_of(findings, "C1-01", view.id) != "deficient", [f["reason"] for f in findings if f["rule_id"] == "C1-01"]


NEXT_TITLE = {
    "contact": (["[선택] 독서 모임 정보 수집·이용 동의", "1. 수집 목적", "모임 조 편성", "2. 수집 항목", "이름, 연락처", "3. 보유기간(근거)", "모임 종료일로부터 1년", "4. 문의처", "도서관 안내 데스크", REFUSAL], "모임종료일로부터1년"),
    "inline": (["[선택] 요리 강좌 정보 수집·이용 동의", "1) 수집 목적: 강좌 반 배정", "2) 수집 항목: 이름", "3) 보유 기간: 강좌 종료 후 6개월", "4) 그 밖의 사항", "자세한 내용은 강사에게 문의", REFUSAL], "강좌종료후6개월"),
    "hangul": (["[선택] 산책 모임 정보 수집·이용 동의", "가. 수집 목적", "코스 추천", "나. 수집 항목", "연령대", "다. 보유 기간", "모임 종료일로부터 3개월", "라. 담당 부서", "총무팀", REFUSAL], "모임종료일로부터3개월"),
}


@pytest.mark.parametrize("name", sorted(NEXT_TITLE))
def test_LABEL_QUALIFIED_value_ends_at_the_next_numbered_title(name):
    lines, retention = NEXT_TITLE[name]
    assert slots(lines)[1].get("retention_period") == retention


VALUES_IN_PARENTHESES = {
    "period": (["[선택] 독서 모임 정보 수집·이용 동의", "수집 목적: 모임 조 편성", "수집 항목: 이름", "보유 기간(동의일로부터 1년)", REFUSAL], "retention_period", "동의일로부터1년"),
    "event": (["[선택] 독서 모임 정보 수집·이용 동의", "수집 목적: 모임 조 편성", "수집 항목: 이름", "보유 기간(회원 탈퇴 시)", "까지 보관", REFUSAL], "retention_period", "회원탈퇴시"),
    "items": (["[선택] 독서 모임 정보 수집·이용 동의", "수집 목적: 모임 조 편성", "수집 항목(이름, 이메일)", "보유 기간: 모임 종료일로부터 1년", REFUSAL], "items", "이름,이메일"),
    "no_value_below": (["[선택] 개인정보 제3자 제공 동의", "제공받는 자(늘봄택배)", "제공 목적: 경품 배송", "제공 항목: 이름, 주소", "제공받는 자의 보유 기간: 배송 완료 후 3개월", REFUSAL], "recipient", "늘봄택배"),
}


@pytest.mark.parametrize("name", sorted(VALUES_IN_PARENTHESES))
def test_LABEL_QUALIFIED_counterexample_value_in_parentheses(name):
    lines, slot, value = VALUES_IN_PARENTHESES[name]
    assert value in slots(lines)[1].get(slot, ""), slots(lines)[1]


def test_LABEL_QUALIFIED_counterexample_numbered_list_inside_a_value():
    """값 안의 번호 목록은 값이다 — 같은 모양의 번호가 1부터 다시 시작한다."""
    found = slots(["[선택] 독서 모임 정보 수집·이용 동의", "1. 수집 목적", "1. 모임 조 편성", "2. 다음 모임 안내", "2. 수집 항목", "이름, 연락처", "3. 보유 기간", "모임 종료일로부터 1년", REFUSAL])[1]
    assert found["purpose"] == "1.모임조편성2.다음모임안내" and found["items"] == "이름,연락처"


def test_LABEL_QUALIFIED_counterexample_number_out_of_order():
    found = slots(["[선택] 독서 모임 정보 수집·이용 동의", "1. 수집 목적", "모임 조 편성", "5. 권역별 모임 안내", "2. 수집 항목", "이름", "3. 보유 기간", "모임 종료일로부터 1년", REFUSAL])[1]
    assert found["purpose"] == "모임조편성5.권역별모임안내"


def test_LABEL_QUALIFIED_item_title_with_marker_does_not_split_the_consent(tmp_path, monkeypatch):
    """'2. 수집 항목(필수)'의 '(필수)'는 항목의 표지다. 그 줄에서 동의를 나누지 않는다."""
    rows = [("[선택] 독서 모임 정보 수집·이용 동의", {"box": "unchecked"}), "1. 수집 목적", "모임 조 편성", "2. 수집 항목(필수)", "이름, 연락처", "3. 보유기간(근거)", ("모임 종료일로부터 1년", {"underline": True, "bold": True}), REFUSAL]
    result = analyse(draw(rows), tmp_path, monkeypatch)
    view, = units(result)
    assert view.type == "C" and {"purpose", "items", "retention_period"} <= set(view.slots)
    assert finding(result, view, "C1-01")["status"] != "deficient" and finding(result, view, "CMN-04-01")["status"] == "conforming"
