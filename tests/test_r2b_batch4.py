"""R2-b 배치 4: 마케팅 분리·안내문·위탁·제3자 미흡(검수자 확정, 2026-11-21, docs/meetings/decisions.md 배치 4 Q1~Q9).

- Q1 C5-01: 제목·동의 문구 줄에 마케팅 활용과 광고 수신이 함께 있을 때만 묶음 미흡. 안내 문장·수신 목적 설명은 근거로 쓰지 않음. '맞춤형 서비스'만이면 확인필요.
- Q2 C5-01: 광고 수신 동의만 있고 화면에 마케팅 처리 동의(법 제22조제1항제7호)가 없으면 확인필요.
- Q3 A1-02·A2-02: 항목·법적 근거 누락은 미흡(2026-12-06 S3-08로 확인필요 + 처리방침 공개 질의로 변경), 목적·보유기간 누락은 확인필요(권고).
- Q4 A4-02: 항목·법적 근거 누락은 미흡(2026-12-06 S3-08로 확인필요로 변경), 받는 자·목적 누락은 확인필요. 근거가 계약 이행이면 확인필요 질의.
- Q5 A6-02: 일반 위탁은 해당없음 + 처리방침 공개 질의(법 제26조제2항), 홍보·판매 권유 위탁은 확인필요(같은 조 제3항).
- Q6 C3-02: 제공받는 자 칸에서만 봄. 포괄 표현·유형만 적음 = 미흡, 링크·목록 안내 = 확인필요, 연락처 없음 = 확인필요(표준지침 제7조제3항).
- Q7 SPAM-OUT-02: '(광고)' 뒤 상호·서비스명을 전송자 명칭으로 인정. 연락처 없음·설정 메뉴 수신거부·무료 명시 없음은 확인필요.
- Q8 광고 메시지 블록은 SPAM 규칙만 평가(A1-02 등 개인정보 처리 규칙 제외).
- Q9 C5-05: 판정표·지표 행에서만 뺌(보고서에는 남음).
- docs/reviews/R2b_batch4_마케팅분리_안내문_위탁_제3자.md "엔진 실행 예시"의 과대 판정 줄을 회귀로 고정한다.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from app.services.accuracy import is_default_review
from test_rule_and_html import make_block

REFUSE = "동의를 거부하셔도 서비스 이용이 가능합니다."
THIRD = ["[선택] 개인정보 제3자 제공 동의", "제공 목적: 제휴 서비스 안내", "제공 항목: 이름, 휴대전화번호", "제공받는 자의 보유·이용 기간: 제공일로부터 1년", REFUSE]
AD = ["(광고) 가나다몰 신상품 출시 안내", "가을 신상품이 입고되었습니다.", "지금 구매하시면 10% 할인 쿠폰을 드립니다.", "기간: 11월 1일 ~ 11월 30일", "자세한 내용은 앱에서 확인하세요."]


def finding(blocks, rule_id, index=0):
    views = [make_block(lines, index=i) if checked is ... else make_block(lines, checked=checked, index=i) for i, (lines, checked) in enumerate(blocks)]
    findings = rule_engine.evaluate(views)
    return next(f for f in findings if f["rule_id"] == rule_id and f["consent_block_id"] in (f"block-{index}", None))


def third_party(recipient, *extra):
    return [(THIRD[:1] + [f"제공받는 자: {recipient}", *extra] + THIRD[1:], False)]


# ---- Q1·Q2 C5-01 ----

def test_bundled_title_is_deficient():
    f = finding([(["[선택] 마케팅 활용 및 광고성 정보 수신 동의", "수집 목적: 신상품 홍보", "SMS로 광고성 정보를 수신합니다.", REFUSE], False)], "C5-01")
    assert f["status"] == "deficient" and "묶여" in f["reason"]


def test_bundled_in_consent_statement_is_deficient():
    lines = ["[선택] 마케팅 활용 동의", "수집 목적: 신상품 홍보", "마케팅 활용 및 SMS 광고성 정보 수신에 동의합니다.", REFUSE]
    assert finding([(lines, False)], "C5-01")["status"] == "deficient"


def test_explanatory_sentence_is_not_a_bundle():
    """과대 판정 (나): 본문의 '아래에서 따로 받습니다'는 묶음 근거가 아니다. 아래의 수신 동의 블록도 같은 화면의 마케팅 동의가 있어 적합."""
    blocks = [(["[선택] 마케팅 목적 개인정보 수집·이용 동의", "수집 목적: 신상품 홍보", "광고성 정보 수신 동의는 아래에서 따로 받습니다.", REFUSE], False),
              (["[선택] 광고성 정보 수신 동의", "SMS로 광고성 정보를 수신합니다.", REFUSE], False)]
    assert finding(blocks, "C5-01", 0)["status"] == "conforming"
    assert finding(blocks, "C5-01", 1)["status"] == "conforming"


def test_reception_only_needs_review():
    """과대 판정 (바): 수신 목적의 '홍보 목적'은 묶음 근거가 아니다. 마케팅 처리 동의가 화면에 없으면 확인필요(Q2)."""
    f = finding([(["[선택] 광고성 정보 수신 동의", "수신 목적: 신상품 홍보 목적의 광고성 정보 전송", "전송 매체: SMS", REFUSE], False)], "C5-01")
    assert f["status"] == "needs_review" and "법 제22조제1항제7호" in f["reason"]
    assert "홍보 목적의 개인정보 이용 동의(법 제22조제1항제7호)를 다른 곳에서 받는지" in f["audit_questions"]


def test_personalized_service_only_needs_review():
    f = finding([(["[선택] 맞춤형 서비스 안내 및 앱 푸시 수신 동의", "이용 목적: 맞춤형 서비스 추천", REFUSE], False)], "C5-01")
    assert f["status"] == "needs_review" and "맞춤형 서비스" in f["reason"]


def test_marketing_only_consent_has_no_c5_01_issue():
    f = finding([(["[선택] 마케팅 목적 개인정보 수집·이용 동의", "수집 목적: 신상품 홍보 및 이벤트 안내", REFUSE], False)], "C5-01")
    assert f["status"] == "conforming"


# ---- Q3 A1-02·A2-02 ----

@pytest.mark.parametrize("rule_id, lines", [
    ("A2-02", ["[안내] 민감정보 처리 안내", "처리 항목: 건강정보(진료 기록)", "법적 근거: 의료법 제22조"]),
    ("A1-02", ["[안내] 개인정보 처리 안내", "처리 항목: 이름, 휴대전화번호", "법적 근거: 개인정보 보호법 제15조제1항제4호"]),
])
def test_notice_without_purpose_and_retention_is_advice(rule_id, lines):
    f = finding([(lines, ...)], rule_id)
    assert f["status"] == "needs_review" and f["reason"].startswith("(권고)")
    assert "법 제22조제3항이 요구하는 것은 항목과 처리의 법적 근거이며, 목적·보유기간은 법정 필수는 아니나 함께 적기를 권고" in f["reason"]
    assert "처리방침(법 제30조)" in f["reason"]


@pytest.mark.parametrize("rule_id, lines, missing", [
    ("A2-02", ["[안내] 민감정보 처리 안내", "처리 목적: 진료", "처리 항목: 건강정보(진료 기록)", "보유 기간: 진료 종료일로부터 10년"], "법적 근거"),
    ("A1-02", ["[안내] 개인정보 처리 안내", "처리 목적: 상품 배송", "보유 기간: 배송 완료 후 3개월", "법적 근거: 개인정보 보호법 제15조제1항제4호"], "개인정보 항목"),
])
def test_notice_without_items_or_legal_basis_is_needs_review(rule_id, lines, missing):
    # 2026-12-06 사용자 결정(외부 감사 S3-08): Q3 의 '항목·법적 근거 누락은 미흡'을 확인필요 + 처리방침 공개 질의로 바꿈 —
    # 법 제22조제3항은 '제30조제2항에 따라 공개하거나 … 알려야'라 처리방침 공개로도 이행 가능(tests/test_notice_policy_disclosure.py).
    f = finding([(lines, ...)], rule_id)
    assert f["status"] == "needs_review" and missing in f["reason"] and "제30조제2항" in f["reason"]


# ---- Q4 A4-02 ----

def test_statutory_provision_missing_legal_basis_is_needs_review():
    # 2026-12-06 사용자 결정(외부 감사 S3-08): Q4 의 '법적 근거 누락은 미흡' → 확인필요 + 질의(처리방침 제30조제2항 공개로도 이행 가능)
    f = finding([(["[안내] 개인정보 제3자 제공 안내", "제공받는 자: 관세청", "제공 항목: 이름, 개인통관고유부호"], ...)], "A4-02")
    assert f["status"] == "needs_review" and "법적 근거" in f["reason"] and "처리방침(제30조제2항)에 처리 근거를 공개했는지" in f["audit_questions"]


def test_statutory_provision_missing_purpose_is_advice():
    lines = ["[안내] 개인정보 제3자 제공 안내", "회사는 관계 법령에 따라 아래와 같이 개인정보를 제공합니다.", "제공받는 자: 관세청", "제공 항목: 이름, 개인통관고유부호", "법적 근거: 관세법 제241조"]
    f = finding([(lines, ...)], "A4-02")
    assert f["status"] == "needs_review" and "내부 강화 공개기준" in f["reason"]


def test_statutory_provision_with_everything_conforms():
    lines = ["[안내] 개인정보 제3자 제공 안내", "제공받는 자: 관세청", "제공 목적: 수입 통관", "제공 항목: 이름, 개인통관고유부호", "법적 근거: 관세법 제241조"]
    assert finding([(lines, ...)], "A4-02")["status"] == "conforming"


def test_statutory_provision_on_contract_basis_asks():
    lines = ["[안내] 개인정보 제3자 제공 안내", "제공받는 자: 씨제이대한통운㈜", "제공 목적: 상품 배송", "제공 항목: 이름, 주소", "법적 근거: 개인정보 보호법 제15조제1항제4호(계약 이행)"]
    f = finding([(lines, ...)], "A4-02")
    assert f["status"] == "needs_review" and "법 제17조제1항제2호" in f["reason"]
    assert "계약 이행을 근거로 한 제공이 동의가 필요한 제3자 제공인지, 실제로는 처리위탁인지" in f["audit_questions"]


# ---- Q5 A6-02 ----

@pytest.mark.parametrize("lines, checked", [
    (["[안내] 개인정보 처리업무 위탁 안내", "회사는 서비스 제공을 위하여 개인정보 처리업무를 외부 전문업체에 위탁하고 있습니다.", "위탁 계약 시 필요한 사항을 규정하고 있습니다.",
      "위탁업체가 변경될 경우 처리방침을 통하여 알려 드립니다.", "자세한 내용은 개인정보 처리방침을 확인하시기 바랍니다."], ...),
    (["[필수] 개인정보 수집·이용 동의", "수집 목적: 상품 배송", "수집 항목: 이름, 주소", "보유 기간: 배송 완료일로부터 3개월", "개인정보 처리 위탁: 배송 업무(택배사)",
      "동의를 거부할 권리가 있으며 거부 시 주문이 제한됩니다."], False),
])
def test_general_consignment_missing_on_screen_is_not_applicable(lines, checked):
    """과대 판정 (마)(바): 일반 위탁 공개는 처리방침(홈페이지) 사항이다."""
    f = finding([(lines, checked)], "A6-02")
    assert f["status"] == "not_applicable" and "법 제26조제2항" in f["reason"]
    assert "홈페이지(개인정보 처리방침)에 위탁하는 업무의 내용과 수탁자(재수탁자 포함)를 지속적으로 게재하는지" in f["audit_questions"]


def test_promotion_consignment_missing_on_screen_needs_review():
    f = finding([(["[선택] 마케팅 목적 개인정보 처리 위탁 동의", "이벤트 안내 문자 발송 업무를 외부에 맡깁니다.", REFUSE], False)], "A6-02")
    assert f["status"] == "needs_review" and "법 제26조제3항" in f["reason"]


def test_consignment_with_consignee_and_task_passes():
    f = finding([(["[선택] 마케팅 목적 개인정보 처리 위탁 동의", "수탁자: ㈜다라마케팅", "위탁 업무 내용: 이벤트 안내 문자 발송", REFUSE], False)], "A6-02")
    assert f["status"] == "needs_review" and "운영 사실 확인" in f["reason"]


# ---- Q6 C3-02 ----

@pytest.mark.parametrize("recipient, status, words", [
    ("제휴사 등", "deficient", "포괄 표현"),
    ("당사 계열사", "deficient", "유형으로만"),
    ("제휴사", "deficient", "유형으로만"),
    ("제휴사 등(제휴사 목록 보기)", "needs_review", "링크·목록"),
    ("주식회사 가나다페이", "needs_review", "연락처"),
    ("주식회사 가나다페이(02-1234-5678)", "conforming", "충족"),
    ("㈜가나다, ㈜라마바, ㈜사아자 (총 3개 계열사) 고객센터 1588-1234", "conforming", "충족"),
])
def test_recipient_specificity(recipient, status, words):
    f = finding(third_party(recipient), "C3-02")
    assert f["status"] == status and words in f["reason"]


def test_recipient_contact_on_its_own_line_counts():
    assert finding(third_party("주식회사 가나다페이", "연락처: 02-1234-5678"), "C3-02")["status"] == "conforming"


def test_vague_words_outside_the_recipient_cell_are_ignored():
    """과대 판정 (다): 제공 목적 줄의 '가맹점 등'은 수령자 표현이 아니다."""
    lines = ["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 주식회사 가나다페이(02-1234-5678)", "제공 목적: 가맹점 등 결제처 이용 시 포인트 적립",
             "제공 항목: 이름", "제공받는 자의 보유·이용 기간: 제공일로부터 1년", REFUSE]
    assert finding([(lines, False)], "C3-02")["status"] == "conforming"


# ---- Q7·Q8 SPAM-OUT-02 ----

def test_ad_sender_after_mark_counts_as_name():
    """과대 판정 (라): '(광고) 가나다몰'의 상호는 전송자 명칭이다."""
    f = finding([(AD + ["고객센터 1588-1234", "무료수신거부 080-123-4567"], ...)], "SPAM-OUT-02")
    assert f["status"] == "needs_review" and "운영 사실 확인" in f["reason"]


def test_ad_without_contact_needs_review():
    f = finding([(AD + ["무료수신거부 080-123-4567"], ...)], "SPAM-OUT-02")
    assert f["status"] == "needs_review" and "연락처" in f["reason"]
    assert "발신번호(회신번호)로 전송자에게 직접 연락이 닿는지" in f["audit_questions"]


def test_ad_without_unsubscribe_is_deficient():
    f = finding([(AD + ["고객센터 02-123-4567"], ...)], "SPAM-OUT-02")
    assert f["status"] == "deficient" and "수신거부 방법" in f["reason"]


def test_ad_without_name_is_deficient():
    lines = ["(광고)", "가을 신상품이 입고되었습니다.", "지금 구매하시면 10% 할인 쿠폰을 드립니다.", "기간: 11월 1일 ~ 11월 30일", "고객센터 02-123-4567", "무료수신거부 080-123-4567"]
    f = finding([(lines, ...)], "SPAM-OUT-02")
    assert f["status"] == "deficient" and "전송자 명칭" in f["reason"]


def test_app_push_settings_unsubscribe_and_free_notice_need_review():
    # 기대값 변경(2026-12-07, 외부 감사 S4-06): 설정 메뉴 경로 안내뿐이면 확인필요(배치 4 Q7) → 미흡(8차 안내서 54쪽). 무료 미표시는 확인필요 그대로.
    lines = ["(광고) 가나다몰 주말 특가", "주말 한정 최대 50% 할인", "기간: 11월 22일 ~ 11월 23일", "고객센터 1588-1234", "수신 거부: 설정 > 알림 설정에서 변경"]
    f = finding([(lines, ...)], "SPAM-OUT-02")
    assert f["status"] == "deficient" and "설정 메뉴" in f["reason"] and "무료" in f["reason"]


@pytest.mark.parametrize("rule_id", ["A1-02", "CMN-01-02", "CMN-03-01", "CMN-03-02"])
def test_ad_message_block_skips_privacy_rules(rule_id):
    """과대 판정: 광고 메시지가 일반 수집·이용(A-1)으로 라우팅돼 A1-02 미흡이 나오던 것(Q8)."""
    f = finding([(AD + ["무료수신거부 080-123-4567"], ...)], rule_id)
    assert f["status"] == "not_applicable" and f["consent_block_id"] is None


def test_ad_message_block_routing_note():
    block = make_block(AD + ["무료수신거부 080-123-4567"])
    assert block.is_ad_only and any("SPAM-OUT" in note for note in block.routing_notes)
    consent = make_block(["[선택] (광고) 문자 수신 동의", "SMS로 광고성 정보를 수신합니다."], checked=False)
    assert not consent.is_ad_only  # 동의 컨트롤이 있는 블록은 광고 메시지가 아니다


# ---- Q9 C5-05 ----

def test_c5_05_is_excluded_from_review_sheets_only():
    f = finding([(["[선택] 광고성 정보 수신 동의", "SMS로 광고성 정보를 수신합니다.", REFUSE], False)], "C5-05")
    assert f["status"] == "needs_review" and "수신거부" in f["reason"]  # 보고서·화면에는 그대로 남는다
    assert is_default_review(f)
    assert not is_default_review({**f, "rule_id": "C5-03"})
