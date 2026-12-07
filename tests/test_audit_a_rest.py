"""외부 감사 A 묶음 나머지(처리안 04 10절 6단계, 2026-12-07 사용자 지시). OCR 없음. 문구는 감사 재현 입력·실제 캡처 문구와 겹치지 않게 지었다.

원리(유형 ID):
- NO-SLOTS-REVIEW(S2-03): CMN-03-01 은 목적·항목·보유기간(제공 목적) 칸이 하나도 없으면 구체성을 판단할 대상이 없으므로 적합이 아니라 확인필요다
  (목록 항목 list_item_pass 원리를 목록이 아닌 블록에도). 칸이 하나라도 있으면 그 칸으로 판단한다.
- A6-BIZ-TRANSFER(S3-01): A6-04(영업양도 통지, 법 제27조)는 영업양도·합병 표지가 있는 블록에만 적용한다. 처리위탁 안내·위탁을 언급한 동의는 해당없음.
- A6-TRANSFEREE-CONTACT(S3-02): 영업양도 통지에 이전받는 자의 연락처(전화·주소·전자우편)가 없으면 미흡(법 제27조제1항제2호).
- A8-SENTENCE(S3-05): 처리결과 통지를 한 문장으로 적어도 상호('…의 광고성 정보')와 수신동의·거부·철회 사실 옆의 날짜를 알아본다.
- COUPON-CLAUSE(S3-11): 쿠폰 예외(구매 적립·다운로드·주문 등)는 줄 전체가 아니라 쿠폰을 말하는 구절에만 적용한다. 한 줄에 일방 제공 쿠폰과
  예외 단어가 함께 있으면 일방 제공 구절로 판단한다(일방 제공 명목이 함께 있으면 위반 그대로 — CLAUDE.md R2-c 기준 3).
- A7-CLAIM(S3-13): A7-02(기존 거래관계 예외)는 화면이 동의 없는 전송(예외)을 주장할 때만 적용한다. 주장이 없으면 해당없음.
- C5-01-TITLE(S4-02): C5-01 도 C5-02 와 같이 '마케팅 정보 수신' 같은 넓은 표지로 광고 수신을 판정하고, '마케팅 정보 수신 및 활용'의 '활용'을
  마케팅 활용으로 본다(한 블록을 두 규칙이 다르게 분류하지 않음).
- AD-WEB-PREFIX(S4-05): 줄 앞의 통신사 표기('[Web발신]'·'[국제발신]')는 광고 메시지 판정에서 무시한다.
- C4-PURPOSE-LABEL(S4-11): '이용·제공 목적' 라벨은 목적 칸이다. C4-01 목적 누락 사유는 '이용 목적(제공 시에는 제공받는 자의 이용 목적)'(법 제18조제3항제2호).
- C4-RECIPIENT(S4-12): 목적 외 '제공' 동의에는 제공받는 자 칸이 있어야 한다(법 제18조제3항제1호). 목적 외 이용만이면 요구하지 않는다.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_rule_and_html import make_block
from test_structure_units import run, status


def by_rule(lines, checked=...):
    block = make_block(lines, checked) if checked is not ... else make_block(lines)
    findings = rule_engine.evaluate([block])
    return block, {f["rule_id"]: f for f in findings if f["consent_block_id"] in (block.id, None)}


# ---- NO-SLOTS-REVIEW (S2-03) -------------------------------------------------------------------------------
NO_SLOTS = {
    "optional_prose": ["[선택] 매장 이용 의견 개인정보 수집·이용 동의", "회사는 매장 운영을 돌아보기 위해 고객님의 의견을 여쭙습니다.", "응답 내용은 운영 회의 자료로만 씁니다.",
                       "의견 조사는 분기마다 한 번 합니다.", "참여를 원하시면 아래에 체크해 주세요.", "□"],
    "notice_prose": ["[안내] 개인정보 처리 안내", "회사는 택배 접수 내용을 확인하기 위해 고객님의 정보를 처리합니다.", "접수 내역은 배송이 끝나면 정리합니다.",
                     "자세한 내용은 고객센터로 문의해 주십시오.", "고객센터 운영 시간은 평일 9시부터 18시까지입니다."],
    "third_party_prose": ["[필수] 개인정보 제3자 제공 동의", "회사는 수리 접수를 위해 협력 서비스센터와 정보를 나눕니다.", "서비스센터는 수리 안내 연락에만 이 정보를 씁니다.",
                          "수리 일정은 접수 다음 날 알려드립니다.", "내용을 확인하셨다면 체크해 주세요.", "□"],
}


@pytest.mark.parametrize("variant", sorted(NO_SLOTS))
def test_NO_SLOTS_REVIEW_no_notice_slots_is_not_conforming(variant):
    views, findings = run([NO_SLOTS[variant]])
    finding = next(f for f in findings if f["rule_id"] == "CMN-03-01" and f["consent_block_id"] == views[0].id)
    assert finding["status"] == "needs_review", (finding["status"], finding["reason"])
    assert "고지 칸" in finding["reason"] and finding["audit_questions"]


def test_NO_SLOTS_REVIEW_counterexample_with_slots_stays_conforming():
    views, findings = run([["[선택] 매장 이용 의견 개인정보 수집·이용 동의", "수집 목적: 매장 서비스 의견 조사", "수집 항목: 이름, 휴대전화번호",
                            "보유 기간: 조사 종료 후 3개월", "동의를 거부할 수 있으며 거부해도 매장 이용에는 제한이 없습니다.", "□"]])
    assert status(findings, "CMN-03-01", views[0]) == "conforming"


# ---- A6-BIZ-TRANSFER (S3-01) / A6-TRANSFEREE-CONTACT (S3-02) ---------------------------------------------
CONSIGN_ONLY = {
    "notice_consignee": ["개인정보 처리업무 위탁 안내", "회사는 원활한 상품 출고를 위해 다음과 같이 개인정보 처리업무를 위탁합니다.", "수탁자: 다온물류 주식회사", "위탁 업무: 상품 보관 및 출고"],
    "notice_callcenter": ["[안내] 고객센터 운영 위탁", "고객 상담 업무는 전문 업체에 맡겨 운영합니다.", "수탁업체: 바른콜 주식회사", "위탁 업무 내용: 전화 상담 및 불만 접수"],
    "consent_mentions": ["[필수] 개인정보 수집·이용 동의", "수집 목적: 설문 응답 분석", "수집 항목: 이름, 이메일", "보유 기간: 분석 종료 후 6개월",
                         "설문 집계 업무는 수탁자 누리리서치에 위탁합니다.", "동의를 거부할 수 있으며 거부 시 설문 참여가 제한됩니다."],
}


@pytest.mark.parametrize("variant", sorted(CONSIGN_ONLY))
def test_A6_BIZ_TRANSFER_consignment_without_transfer_marker_not_applicable(variant):
    checked = False if variant == "consent_mentions" else ...
    block, rules = by_rule(CONSIGN_ONLY[variant], checked)
    assert "A-6" in block.case_ids, block.case_ids
    finding = rules["A6-04"]
    assert finding["status"] == "not_applicable", (finding["status"], finding["reason"])
    assert "영업양도" in finding["reason"]


TRANSFER_NO_CONTACT = {
    "label": ["영업양도에 따른 개인정보 이전 안내", "회사는 쇼핑몰 사업 부문을 양도함에 따라 회원 개인정보를 이전합니다.", "양수인: 주식회사 새벽마켓", "이전을 원하지 않으시면 회원탈퇴를 해 주시기 바랍니다."],
    "receiver": ["합병에 따른 개인정보 이전 안내", "회사는 1월 1일자로 합병되어 회원 정보가 존속법인으로 이전됩니다.", "이전받는 자: 한결헬스 주식회사", "이전을 원치 않으시면 처리정지를 요청해 주세요."],
    "sentence": ["[안내] 사업 양도에 따른 회원정보 이전", "회사는 영업양도에 따라 교육 사업의 회원 정보를 마루에듀(주)로 이전합니다.", "이전을 원하지 않으시는 회원님은 회원탈퇴를 하실 수 있습니다.", "감사합니다."],
}


@pytest.mark.parametrize("variant", sorted(TRANSFER_NO_CONTACT))
def test_A6_TRANSFEREE_CONTACT_missing_contact_is_deficient(variant):
    block, rules = by_rule(TRANSFER_NO_CONTACT[variant])
    finding = rules["A6-04"]
    assert finding["status"] == "deficient", (finding["status"], finding["reason"])
    assert "연락처" in finding["reason"] and "제27조제1항제2호" in finding["reason"]


@pytest.mark.parametrize("contact", ["양수인 연락처: 02-555-1234", "양수인 주소: 서울특별시 중구 세종대로 1", "양수인 전자우편: help@saebyeok.example"])
def test_A6_TRANSFEREE_CONTACT_counterexample_with_contact(contact):
    lines = [*TRANSFER_NO_CONTACT["label"][:3], contact, TRANSFER_NO_CONTACT["label"][3]]
    block, rules = by_rule(lines)
    assert rules["A6-04"]["status"] != "deficient", rules["A6-04"]["reason"]


# ---- A8-SENTENCE (S3-05) -----------------------------------------------------------------------------------
A8_SENTENCE = {
    "korean_date": ["광고성 정보 수신거부 처리결과 안내", "고객님께서 요청하신 하늘서점의 광고성 정보 수신거부가 2026년 11월 3일 정상적으로 처리되었음을 알려드립니다.", "문의: 고객센터 1600-0000", "감사합니다."],
    "dot_date": ["수신동의 철회 처리 안내", "요청하신 별빛여행의 광고성 정보 수신동의 철회가 2026.10.21 처리 완료되었습니다.", "고객센터 1588-0000", "이용해 주셔서 감사합니다."],
    "dash_date": ["[알림] 광고 수신동의 처리결과", "귀하의 마루약국의 광고성 정보 수신동의가 2026-09-15에 정상 처리되었습니다.", "문의는 고객센터로 해 주세요.", "감사합니다."],
}


@pytest.mark.parametrize("variant", sorted(A8_SENTENCE))
def test_A8_SENTENCE_one_sentence_result_notice_recognised(variant):
    block, rules = by_rule(A8_SENTENCE[variant])
    finding = rules["A8-01"]
    assert finding["status"] != "not_applicable" and "일부가 없습니다" not in finding["reason"], finding["reason"]


def test_A8_SENTENCE_counterexample_without_date_still_missing():
    block, rules = by_rule(["광고성 정보 수신거부 처리결과 안내", "요청하신 하늘서점의 광고성 정보 수신거부가 정상적으로 처리되었음을 알려드립니다.", "문의: 고객센터 1600-0000", "감사합니다."])
    assert "일부가 없습니다" in rules["A8-01"]["reason"]


def test_A8_SENTENCE_counterexample_generic_possessive_is_not_sender():
    block, rules = by_rule(["광고성 정보 수신거부 처리결과 안내", "고객님의 광고성 정보 수신거부가 2026년 11월 3일 정상적으로 처리되었습니다.", "문의: 고객센터 1600-0000", "감사합니다."])
    assert "일부가 없습니다" in rules["A8-01"]["reason"]


# ---- COUPON-CLAUSE (S3-11) ---------------------------------------------------------------------------------
def coupon_block(line):
    return ["앱 알림 안내", line, "광고성 정보는 수신에 동의하신 분께만 보내드립니다.", "알림 설정은 앱에서 바꿀 수 있습니다."]


@pytest.mark.parametrize("line", [
    "회원가입 쿠폰과 주문 내역 안내는 수신동의와 관계없이 서비스 알림으로 발송됩니다.",
    "생일 축하 쿠폰 및 배송 현황은 정보성 알림으로 보내 드립니다.",
    "웰컴 적립금, 응모 결과 안내는 동의 없이 발송됩니다.",
], ids=["signup_order", "birthday_delivery", "welcome_entry"])
def test_COUPON_CLAUSE_unilateral_clause_not_hidden_by_exempt_word(line):
    block, rules = by_rule(coupon_block(line))
    assert "A-7" in block.case_ids, block.case_ids
    assert rules["A7-01"]["status"] == "violation", rules["A7-01"]["reason"]


@pytest.mark.parametrize("line", [
    "구매 적립 포인트와 다운로드 쿠폰 안내는 수신동의와 관계없이 서비스 알림으로 발송됩니다.",
    "주문 완료 시 적립되는 포인트 안내는 서비스 알림으로 발송됩니다.",
], ids=["purchase_download", "order_points"])
def test_COUPON_CLAUSE_counterexample_exempt_clauses_stay_exempt(line):
    block, rules = by_rule(coupon_block(line))
    assert rules["A7-01"]["status"] != "violation", rules["A7-01"]["reason"]


# ---- A7-CLAIM (S3-13) --------------------------------------------------------------------------------------
NO_CLAIM = {
    "news": ["마케팅 정보 수신 안내", "회사는 신상품 소식을 문자로 안내합니다.", "광고성 정보 수신 동의 여부는 마이페이지에서 바꿀 수 있습니다.", "문의: 고객센터 1588-1234"],
    "event": ["이벤트 소식 안내", "수신에 동의하신 회원님께 계절 할인 소식을 이메일로 보내드립니다.", "수신을 원하지 않으시면 설정에서 끄실 수 있습니다.", "감사합니다."],
    "push": ["앱 푸시 알림 안내", "할인 쿠폰 소식을 앱 푸시로 알려드립니다.", "알림 수신 동의는 설정에서 바꿀 수 있습니다.", "문의: 고객센터 1600-0000"],
}


@pytest.mark.parametrize("variant", sorted(NO_CLAIM))
def test_A7_CLAIM_no_exception_claim_not_applicable(variant):
    block, rules = by_rule(NO_CLAIM[variant])
    assert "A-7" in block.case_ids, block.case_ids
    assert rules["A7-02"]["status"] == "not_applicable", rules["A7-02"]["reason"]
    assert "주장" in rules["A7-02"]["reason"]


def test_A7_CLAIM_counterexample_claim_without_relation_basis_stays_review():
    block, rules = by_rule(["구매 고객 혜택 안내", "최근 구매하신 고객님께는 수신 동의 없이 관련 상품 할인 소식을 보내드립니다.", "수신을 원하지 않으시면 080-123-4567로 연락하세요.", "감사합니다."])
    assert "A-7" in block.case_ids
    assert rules["A7-02"]["status"] == "needs_review" and "적용 근거" in rules["A7-02"]["reason"]


# ---- C5-01-TITLE (S4-02) -----------------------------------------------------------------------------------
@pytest.mark.parametrize("title", ["[선택] 마케팅 정보 수신 및 활용 동의", "[선택] 마케팅 정보 활용 및 수신 동의", "[선택] 광고 정보 수신·이용 동의"])
def test_C5_01_TITLE_receive_and_use_title_is_bundled(title):
    block, rules = by_rule([title, "할인·이벤트 안내를 위해 이름과 휴대전화번호를 이용하고, 광고성 정보를 문자로 보내드립니다.", "보유 기간: 동의 철회 시까지",
                            "동의를 거부할 수 있으며 거부해도 회원가입이 가능합니다."], checked=False)
    assert rules["C5-01"]["status"] == "deficient", rules["C5-01"]["reason"]


def test_C5_01_TITLE_counterexample_receive_only_title_is_review():
    block, rules = by_rule(["[선택] 마케팅 정보 수신 동의", "신상품 소식을 문자로 보내드립니다.", "보유 기간: 동의 철회 시까지",
                            "동의를 거부할 수 있으며 거부해도 회원가입이 가능합니다."], checked=False)
    assert rules["C5-01"]["status"] == "needs_review", rules["C5-01"]["reason"]


# ---- AD-WEB-PREFIX (S4-05) ---------------------------------------------------------------------------------
@pytest.mark.parametrize("first", ["[Web발신] (광고)하늘서점", "[WEB발신](광고) 하늘서점", "[국제발신] (광고) 하늘서점"])
def test_AD_WEB_PREFIX_carrier_tag_ignored(first):
    block, rules = by_rule([first, "겨울 독서 주간 할인 행사 안내", "무료수신거부 080-123-4567"])
    assert block.is_ad_message
    assert rules["SPAM-OUT-02"]["status"] != "not_applicable", rules["SPAM-OUT-02"]["reason"]


def test_AD_WEB_PREFIX_counterexample_non_ad_web_message():
    block, rules = by_rule(["[Web발신] 주문하신 상품이 출고되었습니다.", "운송장 번호: 1234-5678", "문의: 고객센터 1600-0000"])
    assert not block.is_ad_message


# ---- C4-PURPOSE-LABEL (S4-11) / C4-RECIPIENT (S4-12) -------------------------------------------------------
REFUSE = "동의를 거부할 수 있으며 거부해도 서비스 이용이 가능합니다."


@pytest.mark.parametrize("label", ["이용·제공 목적: 제휴 보험 상품 안내", "이용 및 제공 목적: 제휴 보험 상품 안내", "이용/제공 목적: 제휴 보험 상품 안내"])
def test_C4_PURPOSE_LABEL_use_and_provision_purpose_is_purpose(label):
    block, rules = by_rule(["[선택] 개인정보 목적 외 이용 동의", label, "항목: 이름, 휴대전화번호", "보유 및 이용 기간: 동의 철회 시까지", REFUSE], checked=False)
    assert "C-4" in block.case_ids
    assert rules["C4-01"]["status"] == "conforming", rules["C4-01"]["reason"]


def test_C4_PURPOSE_LABEL_missing_purpose_uses_s18_term():
    block, rules = by_rule(["[선택] 개인정보 목적 외 이용 동의", "항목: 이름, 휴대전화번호", "보유 및 이용 기간: 동의 철회 시까지", REFUSE], checked=False)
    assert rules["C4-01"]["status"] == "deficient"
    assert "이용 목적(제공 시에는 제공받는 자의 이용 목적)" in rules["C4-01"]["reason"] and "수집·이용 목적" not in rules["C4-01"]["reason"]


PROVISION_NO_RECIPIENT = {
    "provision_title": ["[선택] 개인정보 목적 외 제공 동의", "이용 목적: 제휴 보험 상품 안내", "제공 항목: 이름, 휴대전화번호", "보유 및 이용 기간: 동의 철회 시까지", REFUSE],
    "use_and_provision": ["[선택] 개인정보 목적 외 이용·제공 동의", "목적: 협력 병원 진료 예약 지원", "항목: 이름, 생년월일", "보유 기간: 예약 완료 후 1개월", REFUSE],
    "body_provision": ["[선택] 개인정보 목적 외 이용 동의", "수집한 연락처를 제휴 통신사에 제공하여 요금 할인 안내에 씁니다.", "목적: 요금 할인 안내", "항목: 휴대전화번호",
                       "보유 기간: 동의 철회 시까지", REFUSE],
}


@pytest.mark.parametrize("variant", sorted(PROVISION_NO_RECIPIENT))
def test_C4_RECIPIENT_out_of_purpose_provision_requires_recipient(variant):
    block, rules = by_rule(PROVISION_NO_RECIPIENT[variant], checked=False)
    assert "C-4" in block.case_ids, block.case_ids
    finding = rules["C4-01"]
    assert finding["status"] == "deficient" and "제공받는 자" in finding["reason"] and "제18조제3항제1호" in finding["reason"], finding["reason"]


def test_C4_RECIPIENT_counterexamples():
    _, use_only = by_rule(["[선택] 개인정보 목적 외 이용 동의", "목적: 신규 강좌 기획 참고", "항목: 수강 이력", "보유 기간: 동의 철회 시까지", REFUSE], checked=False)
    assert "제공받는 자" not in use_only["C4-01"]["reason"]
    _, named = by_rule([*PROVISION_NO_RECIPIENT["provision_title"][:1], "제공받는 자: 든든손해보험(주)", *PROVISION_NO_RECIPIENT["provision_title"][1:]], checked=False)
    assert "제공받는 자" not in named["C4-01"]["reason"]
