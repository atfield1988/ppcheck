"""거래 알림뿐인 수신 동의를 C-5 규칙이 모두 같은 판단으로 본다(TRANSACTION-ONLY, 2026-12-24 사용자 지시 — 묶음 7 B-4 의 후속). OCR 없음.

원리: 받는 것이 정보주체의 거래·이용에 딸린 알림(예약·점검·배송·결제)뿐이고 화면에 광고 표지가 없으면 광고 수신 동의라고 단정하지 않는다.
그 판단은 한 곳(rule_engine.transaction_notice_only)에서 하고 C-5 규칙과 CMN-04-01 이 같은 결과를 쓴다.
- C5-08: '필수'로 받아도 위반이 아니라 확인필요 + 질의. C5-04: 야간 문구가 있어도 위반·미흡이 아니라 같은 질의의 확인필요.
- C5-01·C5-03·C5-05: 광고 수신 동의를 전제로 한 지적 대신 같은 질의의 확인필요.
- CMN-04-01: 광고를 하지 않는다는 문장을 홍보 연락으로 보지 않는다.
- 할인·신상품·혜택·이벤트 같은 광고 표지가 하나라도 있거나, 동의 문구가 '혜택 알림'·'정보 제공'처럼 모호하면 기존 기준 그대로다.
문구는 감사 재현 화면·회귀 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from table_screens import consent_table
from test_ad_child_basis import questions
from test_processing_denial import screen
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

KEEP = "보유 기간: 동의 철회 시까지"
ITEMS = "이용 항목: 휴대전화번호"
QUESTION = "광고성 정보가 포함되는지"
NOTICES = ["수영장 강습 예약 확인 문자 수신 동의", "보일러 점검 일정 안내 문자 수신 동의", "세탁물 배송 상태 알림톡 수신 동의", "관리비 결제 내역 앱 푸시 수신 동의",
           "강습 예약 확인 문자 수신을 위한 개인정보 이용 동의"]


def asks(result, rule: str) -> bool:
    return found(result, rule)[0] == "needs_review" and QUESTION in questions(result, rule)


# ----- C5-08 ------------------------------------------------------------------------------------
@pytest.mark.parametrize("title", NOTICES)
@pytest.mark.parametrize("lines", [(ITEMS, KEEP), ("시설 이용 중 필요한 때에만 보내 드립니다.",), ("광고성 정보는 보내지 않습니다.", ITEMS, KEEP)])
def test_TRANSACTION_ONLY_mandatory_consent_is_needs_review(title, lines, analyse):  # noqa: F811
    result = analyse(screen(f"[필수] {title}", *lines))
    assert asks(result, "C5-08") and asks(result, "C5-02"), (found(result, "C5-08"), found(result, "C5-02"))


@pytest.mark.parametrize("title", ["[필수] 강습 예약 확인 및 신상품 안내 문자 수신 동의", "[필수] 배송 안내·회원 혜택 문자 수신 동의", "[필수] 점검 일정과 할인 행사 문자 수신 동의",
                                   "[필수] 예약 확인·이벤트 문자 수신 동의", "[필수] 혜택 알림 문자 수신 동의", "[필수] 생활 정보 제공 문자 수신 동의", "[필수] 마케팅 활용 및 광고성 정보 수신 동의"])
def test_TRANSACTION_ONLY_ad_signs_and_vague_titles_stay_violations(title, analyse):  # noqa: F811
    assert found(analyse(screen(title, ITEMS, KEEP)), "C5-08")[0] == "violation"


@pytest.mark.parametrize("sentence", ["강습 이벤트도 함께 알려 드립니다.", "신상품이 나오면 문자로 알려 드립니다.", "회원 혜택을 보내 드립니다.", "수영용품 할인 쿠폰을 드립니다.", "여름 프로모션도 안내합니다."])
def test_TRANSACTION_ONLY_ad_signs_in_the_detail_stay_violations(sentence, analyse):  # noqa: F811
    result = analyse(screen("[필수] 수영장 강습 예약 확인 문자 수신 동의", ITEMS, KEEP, sentence))
    assert found(result, "C5-08")[0] == "violation" and found(result, "C5-02")[0] == "violation"


def test_TRANSACTION_ONLY_refusal_that_blocks_the_core_service_is_still_reported(analyse):  # noqa: F811
    """선택 동의를 거부하면 회원가입을 막는 것은 광고인지와 관계없이 그대로 지적한다(법 제22조제5항)."""
    result = analyse(screen("[선택] 관리비 결제 내역 알림톡 수신 동의", ITEMS, KEEP, "동의하지 않으시면 회원가입을 하실 수 없습니다."))
    assert "violation" in {found(result, rule)[0] for rule in ("C5-08", "CMN-02-01")}


# ----- C5-04 ------------------------------------------------------------------------------------
@pytest.mark.parametrize("title,sentence", [("[선택] 관리비 결제 내역 알림톡 수신 동의", "야간에도 발송합니다."), ("[필수] 세탁물 배송 상태 문자 수신 동의", "오후 9시 이후에도 보내 드립니다."),
                                            ("[선택] 보일러 점검 일정 안내 문자 수신 동의", "알림은 24시간 발송됩니다."), ("[선택] 수영장 강습 예약 확인 문자 수신 동의(야간 포함)", "강습 전날 보내 드립니다.")])
@pytest.mark.parametrize("fields", [(ITEMS, KEEP), ()])
def test_TRANSACTION_ONLY_night_notice_is_needs_review(title, sentence, fields, analyse):  # noqa: F811
    assert asks(analyse(screen(title, *fields, sentence)), "C5-04")


@pytest.mark.parametrize("title,sentence", [("[선택] 수영장 광고성 정보 문자 수신 동의", "야간에도 발송합니다."), ("[선택] 세탁물 배송 상태 문자 수신 동의", "야간에도 할인 소식을 보내 드립니다."),
                                            ("[선택] 혜택 알림 문자 수신 동의", "오후 9시 이후에도 보내 드립니다.")])
def test_TRANSACTION_ONLY_night_ads_stay_violations(title, sentence, analyse):  # noqa: F811
    assert found(analyse(screen(title, ITEMS, KEEP, sentence)), "C5-04")[0] == "violation"


@pytest.mark.parametrize("sentence", ["시설 이용 안내는 관리실에 문의해 주세요.", "야간에는 알림을 발송하지 않습니다."])
def test_TRANSACTION_ONLY_without_night_sending_is_not_applicable(sentence, analyse):  # noqa: F811
    assert found(analyse(screen("[선택] 보일러 점검 일정 안내 문자 수신 동의", ITEMS, KEEP, sentence)), "C5-04")[0] == "not_applicable"


# ----- C5-01·C5-03·C5-05 ------------------------------------------------------------------------
@pytest.mark.parametrize("title", NOTICES)
def test_TRANSACTION_ONLY_bundle_rule_asks_the_same_question(title, analyse):  # noqa: F811
    result = analyse(screen(f"[선택] {title}", ITEMS, KEEP))
    assert asks(result, "C5-01") and "광고성 정보 수신 동의만 있고" not in found(result, "C5-01")[1]


@pytest.mark.parametrize("title", ["[선택] 세탁물 배송 상태 이메일·문자 수신 동의", "[선택] 관리비 결제 내역 이메일, 앱 푸시 수신 동의", "[선택] 보일러 점검 일정 안내 이메일/문자 수신 동의"])
def test_TRANSACTION_ONLY_media_bundle_asks_the_same_question(title, analyse):  # noqa: F811
    assert asks(analyse(screen(title, ITEMS, KEEP)), "C5-03")


@pytest.mark.parametrize("sentence", ["수신거부 시 통화료는 고객 부담입니다.", "수신거부 전화요금은 이용자 부담입니다.", "수신거부 요금은 수신자 부담입니다."])
def test_TRANSACTION_ONLY_unsubscribe_cost_asks_the_same_question(sentence, analyse):  # noqa: F811
    assert asks(analyse(screen("[선택] 보일러 점검 일정 안내 문자 수신 동의", ITEMS, KEEP, sentence)), "C5-05")
    assert found(analyse(screen("[선택] 수영장 광고성 정보 문자 수신 동의", ITEMS, KEEP, sentence)), "C5-05")[0] == "deficient"


def test_TRANSACTION_ONLY_consent_is_not_the_separate_ad_consent(analyse):  # noqa: F811
    """광고 전송이 적힌 처리 동의 옆에 거래 알림 동의가 있어도 광고 수신 동의를 따로 받는 것이 아니다."""
    s = screen("[선택] 개인정보 마케팅 활용 동의", "이용 목적: 신상품 광고성 정보 발송", ITEMS, KEEP)
    s.separator()
    s.checkbox("unchecked", size=24)
    s.text("[선택] 보일러 점검 일정 안내 문자 수신 동의", x=86, size=24)
    s.text("점검 전날 알려 드립니다.", size=22)
    result = analyse(s)
    first = result["blocks"][0].id
    assert next(item for item in result["findings"] if item["rule_id"] == "C5-01" and item["consent_block_id"] == first)["status"] == "deficient"


# ----- CMN-04-01 --------------------------------------------------------------------------------
@pytest.mark.parametrize("sentence", ["광고성 정보는 발송하지 않습니다.", "받은 번호로 홍보 문자를 보내지 않습니다.", "이벤트 광고는 보내 드리지 않습니다.", "이용 목적: 점검 일정 안내(마케팅 목적으로 활용하지 않음)"])
@pytest.mark.parametrize("title", ["[선택] 보일러 점검 일정 안내 문자 수신 동의", "[필수] 관리비 결제 내역 알림톡 수신 동의"])
def test_TRANSACTION_ONLY_denied_ads_are_not_promotional_contact(title, sentence, analyse):  # noqa: F811
    assert "홍보·판매 권유 목적의 연락" not in found(analyse(screen(title, sentence, ITEMS, KEEP)), "CMN-04-01")[1]


@pytest.mark.parametrize("sentence", ["신상품 광고 문자를 보내 드립니다.", "이용 목적: 홍보 문자 발송"])
def test_TRANSACTION_ONLY_real_promotional_contact_is_still_checked(sentence, analyse):  # noqa: F811
    assert "홍보·판매 권유 목적의 연락" in found(analyse(screen("[선택] 보일러 점검 일정 안내 문자 수신 동의", sentence, ITEMS, KEEP)), "CMN-04-01")[1]


# ----- 같은 보고서 안의 문장 ----------------------------------------------------------------------
def test_TRANSACTION_ONLY_other_rules_do_not_claim_marketing_is_mixed_in(analyse):  # noqa: F811
    """거래 알림뿐이라고 본 동의에 '마케팅이 섞여 있다'·'C5-08에서 판정한다'고 적지 않는다. 등급은 그대로다."""
    result = analyse(screen("[필수] 관리비 결제 내역 알림톡 수신 동의", "이용 목적: 결제 내역 안내(마케팅 목적으로 활용하지 않음)", ITEMS, KEEP,
                            "동의를 거부하실 수 있으며, 거부 시 결제 내역 알림을 받으실 수 없습니다."))
    assert found(result, "CMN-02-02")[0] == "needs_review" and "섞여" not in found(result, "CMN-02-02")[1]
    assert found(result, "CMN-05-03")[0] == "conforming" and "C5-08" not in found(result, "CMN-05-03")[1]


def test_TRANSACTION_ONLY_table_layout(analyse):  # noqa: F811
    result = analyse(consent_table("[필수] 세탁물 배송 상태 문자 수신 동의", [40, 340, 640, 960], [["이용 목적", "이용 항목", "보유 기간"], ["배송 상태 안내", "휴대전화번호", "동의 철회 시까지"]]))
    assert asks(result, "C5-08")
