"""재감사 2단계 — 광고 메시지(유형 ID AD-PREFIX-SAME·AD-NO-LIST-HEURISTIC·A8-SENDER-POSSESSIVE, 재감사 R-09·R-10·R-11·S3-05, 2026-12-08 사용자 결정).

원리:
- AD-PREFIX-SAME(R-09·R-10): 줄 앞 통신사 표기('[Web발신]'·'[국제발신]')는 광고 메시지 판정·전송자 명칭('(광고)' 뒤 상호)·연락처 인식에서 모두 무시한다.
  앞머리가 있는 메시지와 없는 메시지의 SPAM-OUT-02 (상태, 사유 코드, 사유)는 같아야 한다. 고치기 전에는 '(광고)' 뒤 상호 인식이 줄 맨 앞 '(광고)'만 보아
  앞머리가 붙으면 '전송자 명칭이 없습니다'가 나왔다(4줄 이상이면 미흡, 3줄이면 목록 휴리스틱에 가려 차이가 안 보였다).
- AD-NO-LIST-HEURISTIC(R-11): 광고 메시지에는 상세 화면이 없다. '글자 줄 3줄 이하 + 슬롯 없음 = 목록 항목' 휴리스틱을 광고 메시지에는 쓰지 않는다
  (3줄 광고의 미흡이 '상세 내용이 별도 화면' 확인필요로 낮아지지 않는다). '>'·'보기' 같은 상세 표지는 그대로 본다.
- A8-SENDER-POSSESSIVE(S3-05 남은 부분): 처리결과 통지 문장의 '○○의 할인 행사 정보'처럼 '광고성 정보'가 아닌 광고 정보 표현 앞의 상호도 전송자 명칭이다.
  '고객님의 …' 같은 일반 소유격은 상호가 아니다.
"""
from __future__ import annotations

import pytest

from test_audit_a_rest import by_rule

PREFIXES = ["[Web발신] ", "[WEB발신]", "[국제발신] "]
MESSAGES = {
    "four_lines_no_unsubscribe": ["(광고)솔바람서점", "가을 독서 주간 안내", "전 도서 10% 할인", "문의 02-345-6789"],
    "five_lines_full": ["(광고) 들꽃화원", "봄맞이 화분 기획전", "모든 화분 15% 할인", "문의 031-222-3333", "무료수신거부 080-777-8888"],
    "three_lines": ["(광고)구름베이커리", "주말 빵 할인 안내", "무료수신거부 080-555-1212"],
    "four_lines_no_sender_word": ["(광고)", "겨울 이불 특가 안내", "고객센터 1588-4321", "무료수신거부 080-123-9999"],
}


@pytest.mark.parametrize("prefix", PREFIXES)
@pytest.mark.parametrize("name", sorted(MESSAGES))
def test_AD_PREFIX_SAME_carrier_prefix_does_not_change_verdict(name, prefix):
    lines = MESSAGES[name]
    plain = by_rule(lines)[1]["SPAM-OUT-02"]
    block, rules = by_rule([prefix + lines[0], *lines[1:]])
    tagged = rules["SPAM-OUT-02"]
    assert block.is_ad_message
    assert (tagged["status"], tagged["reason_codes"], tagged["reason"]) == (plain["status"], plain["reason_codes"], plain["reason"])


@pytest.mark.parametrize("lines", [
    ["(광고)구름베이커리", "주말 빵 할인 안내", "문의 1588-0000"],
    ["[Web발신] (광고)솔바람서점", "가을 독서 주간 안내", "전 도서 10% 할인"],
    ["(광고) 들꽃화원", "봄맞이 화분 기획전 안내", "문의 031-222-3333"],
])
def test_AD_NO_LIST_HEURISTIC_short_ad_message_is_not_a_list_item(lines):
    block, rules = by_rule(lines)
    finding = rules["SPAM-OUT-02"]
    assert not block.has_detail_link
    assert finding["status"] == "deficient" and "상세 내용이 별도 화면" not in finding["reason"], finding["reason"]


def test_AD_NO_LIST_HEURISTIC_counterexample_detail_marker_kept():
    """상세 표지('>')가 있는 짧은 동의 목록 항목은 그대로 목록 항목이다."""
    block, _ = by_rule(["[선택] 광고성 정보 수신 동의 >", "혜택 소식을 문자로 보내드립니다."], checked=False)
    assert block.has_detail_link


def test_AD_NO_LIST_HEURISTIC_counterexample_short_consent_item_kept():
    """광고 메시지가 아닌 짧은 블록(제목 + 한두 줄)은 지금처럼 목록 항목 휴리스틱을 쓴다."""
    block, _ = by_rule(["[선택] 이벤트 정보 수신 동의", "새 소식을 보내드립니다."], checked=False)
    assert block.has_detail_link


A8_POSSESSIVE = {
    "sale_info": ["광고성 정보 수신거부 처리결과 안내", "요청하신 솔바람서점의 할인 행사 정보 수신거부가 2026년 10월 5일 정상적으로 처리되었습니다.", "문의: 고객센터 1600-1111", "감사합니다."],
    "event_info": ["수신동의 처리결과 안내", "고객님이 신청하신 들꽃화원의 이벤트 정보 수신동의가 2026.09.30 처리 완료되었습니다.", "고객센터 1588-2222", "이용해 주셔서 감사합니다."],
    "benefit_info": ["[알림] 수신동의 철회 처리결과", "구름베이커리의 혜택 알림 정보 수신동의 철회가 2026-08-14에 정상 처리되었습니다.", "문의는 고객센터로 해 주세요.", "감사합니다."],
}


@pytest.mark.parametrize("variant", sorted(A8_POSSESSIVE))
def test_A8_SENDER_POSSESSIVE_business_name_before_ad_info(variant):
    _, rules = by_rule(A8_POSSESSIVE[variant])
    finding = rules["A8-01"]
    assert finding["status"] != "not_applicable" and "일부가 없습니다" not in finding["reason"], finding["reason"]


def test_A8_SENDER_POSSESSIVE_counterexample_generic_possessive():
    _, rules = by_rule(["광고성 정보 수신거부 처리결과 안내", "회원님의 할인 행사 정보 수신거부가 2026년 10월 5일 정상적으로 처리되었습니다.", "문의: 고객센터 1600-1111", "감사합니다."])
    assert "일부가 없습니다" in rules["A8-01"]["reason"]
