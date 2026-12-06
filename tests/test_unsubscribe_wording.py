"""수신거부 절차 점검의 사유·등급(외부 감사 S4-03·S4-06, 2026-12-07 사용자 지시 'D 5건 중 S4-03·S4-06 구현').

S4-03(유형 ID UNSUB-CONDITIONAL): C5-05 는 동의 화면에 적힌 철회 방법만 본다. 정보통신망법 제50조제4항제2호의 의무는 광고성 정보에 쉬운
수신거부 방법을 밝히는 것이고, 제5항제1호(회피·방해 금지)는 그와 구분되는 형벌 조항이다(8차 안내서 21·22쪽). 화면의 로그인·본인인증
문구만으로 '법률 위반'을 단정하지 않는다 — 판정(확인필요)은 그대로, 사유는 조건문('…해당할 수 있음')으로.
S4-06(유형 ID UNSUB-SETTINGS-ONLY): 광고 메시지의 수신거부가 설정 메뉴 경로 안내뿐이고 전화번호(080 등)·수신거부 버튼·링크가 없으면
미흡이다. 8차 안내서 54쪽 "앱 푸시 광고 문구에 단순히 수신거부 경로(설정→수신거부)를 안내 … 는 수신거부를 어렵게 하는 행위", 53쪽(문자:
수신거부용 전화번호 또는 이를 갈음하는 쉬운 방식), 50쪽(전자우편: 본문 [수신거부] 링크로 곧바로). 버튼·링크 표지가 있으면 지적하지 않는다.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_rule_and_html import make_block

COMPLEX = [
    ["[선택] 광고성 정보 수신 동의", "이메일로 할인 소식을 보내드립니다.", "수신 동의 철회는 로그인 후 마이페이지 > 알림 설정에서 하실 수 있습니다.", "동의를 거부할 권리가 있으며 거부해도 회원가입이 가능합니다."],
    ["[선택] 광고성 정보 수신 동의", "문자로 신상품 소식을 전송합니다.", "전화로 수신거부하시려면 본인인증이 필요합니다.", "동의하지 않으셔도 서비스를 이용하실 수 있습니다."],
    ["광고성 정보 수신 동의 (선택)", "동의를 거부하셔도 서비스 이용에 제한이 없습니다.", "앱 푸시 광고를 보내드립니다.", "수신거부 방법: 회원정보 수정 화면에서 아이디와 비밀번호로 로그인 후 변경"],
]
SETTINGS_ONLY = [
    ["(광고) 마바쇼핑", "주말 특가 최대 40% 할인!", "수신거부: 앱 설정 > 알림 설정에서 해제"],
    ["(광고)아자차몰 신상품 입고 안내", "이번 주 신상품을 만나보세요.", "수신을 거부하시려면 마이페이지 > 마케팅 수신 설정을 변경하세요. 고객센터 1588-0000"],
    ["[광고] 타파하카드", "가을 맞이 캐시백 이벤트", "알림 설정 메뉴에서 수신거부 가능"],
]
EASY = [
    ["(광고) 마바쇼핑", "주말 특가 최대 40% 할인!", "[수신거부] 버튼을 누르면 바로 수신거부됩니다(무료). 설정에서도 변경 가능"],
    ["(광고)아자차몰", "신상품 안내", "수신거부: 본문 하단 수신거부 링크 클릭(무료), 또는 설정 > 알림"],
    ["[광고] 타파하카드", "캐시백 이벤트", "무료수신거부 080-123-4567 / 앱 설정에서도 해제 가능"],
]


def _finding(lines, rule_id, controls=True):
    block = make_block(lines, checked=False) if controls else make_block(lines)
    found = [f for f in rule_engine.evaluate([block]) if f["rule_id"] == rule_id and f["consent_block_id"] in (block.id, None)]
    assert found, rule_id
    return found[0]


@pytest.mark.parametrize("lines", COMPLEX, ids=["login_mypage", "phone_identity", "id_password"])
def test_UNSUB_CONDITIONAL_complex_procedure_reason_is_not_a_verdict(lines):
    result = _finding(lines, "C5-05")
    assert result["status"] == "needs_review", result["reason"]
    assert "법률 위반입니다" not in result["reason"] and "제50조제4항제2호" in result["reason"], result["reason"]
    assert "해당할 수 있" in result["reason"], result["reason"]


@pytest.mark.parametrize("lines", SETTINGS_ONLY, ids=["app_settings", "mypage_with_cs_phone", "menu_sentence"])
def test_UNSUB_SETTINGS_ONLY_menu_path_only_is_deficient(lines):
    result = _finding(lines, "SPAM-OUT-02", controls=False)
    assert result["status"] == "deficient", (result["status"], result["reason"])
    assert "54쪽" in result["reason"], result["reason"]


@pytest.mark.parametrize("lines", EASY, ids=["button", "link", "phone_080"])
def test_UNSUB_SETTINGS_ONLY_with_button_link_or_phone_is_not_flagged(lines):
    result = _finding(lines, "SPAM-OUT-02", controls=False)
    assert "설정 메뉴" not in result["reason"] and "54쪽" not in result["reason"], (result["status"], result["reason"])
