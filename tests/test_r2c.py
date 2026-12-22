"""R2-c 명시적 사전 동의 기준(2026-11-22 사용자 결정, docs/reviews/R2c_보고서대조.md 6절). OCR 없음.

새 위반(C5-02 '광고' 없는 수신 동의, C5-04 야간, A7-01 쿠폰·촉구 알림)이 생기므로 오탐 테스트를 먼저 둔다.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_rule_and_html import make_block, status_of


def _eval(*blocks):
    views = [make_block(lines, index=i, **kw) for i, (lines, kw) in enumerate(blocks)]
    return views, rule_engine.evaluate(views)


def _status(findings, rule_id, view):
    found = [f for f in findings if f["rule_id"] == rule_id and f["consent_block_id"] == view.id]
    return found[0]["status"] if found else "not_applicable"


CONSENT = {"checked": False}

# ---------------------------------------------------------------- 광고 수신 동의 블록 인식의 오탐(사용자 지시 2026-11-22)
NOT_RECEPTION = [
    ["GOLD 등급 혜택 안내", "마케팅 수신 동의 시 GOLD 등급으로 상향됩니다."],                     # 회원 등급 혜택 안내
    ["멤버십 혜택 안내", "구매 금액에 따라 멤버십 등급별 혜택을 드립니다."],
    ["쿠폰 사용 안내", "다운로드한 쿠폰은 결제 시 사용할 수 있습니다."],
    ["구매 적립 안내", "구매 금액의 1%가 적립금으로 적립됩니다."],
    ["[필수] 이벤트 응모 개인정보 수집·이용 동의", "목적: 응모 접수, 당첨자 추첨 및 당첨 안내", "항목: 이름, 휴대폰 번호", "보유 기간: 경품 발송 완료 후 파기"],
    ["주문·배송 알림 안내", "주문하신 상품의 배송 알림을 문자로 보내드립니다."],
    ["[필수] 재입고 알림 신청 개인정보 수집·이용 동의", "목적: 신청하신 상품의 재입고 알림 발송", "항목: 휴대폰 번호", "보유 기간: 신청일로부터 90일"],
    ["[필수] 개인정보 수집·이용 동의", "목적: 회원 혜택 안내 및 서비스 제공", "항목: 이름", "보유 기간: 회원 탈퇴 시까지"],   # F1
    ["[필수] 개인정보 수집·이용 동의", "목적: 서비스 정보 제공", "항목: 이름", "보유 기간: 회원 탈퇴 시까지"],             # F2
    ["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 주식회사 가나다", "목적: 제휴 혜택 제공", "항목: 이름", "제공받는 자의 보유·이용 기간: 제공일로부터 1년"],  # F3
    ["고객센터 안내", "알림톡 상담 받기는 고객센터 메뉴에서 이용할 수 있습니다."],                                       # F11
]


@pytest.mark.parametrize("lines", NOT_RECEPTION)
def test_non_ad_blocks_are_not_reception_consents(lines):
    views, findings = _eval((lines, CONSENT if "동의" in lines[0] else {}))
    assert rule_engine.is_ad_reception(views[0]) is False
    assert not [f for f in findings if f["rule_id"] in ("C5-02", "A7-01", "C5-04") and f["status"] == "violation"]


MEDIA_ONLY = ("needs_review", ["media_missing"])   # 2026-12-22 사용자 결정: 항목 칸의 휴대폰 번호는 전송매체 고지가 아니다 → 매체 누락(기준 5) 확인필요.
# 아래 합성 화면은 항목 칸에만 '휴대폰 번호'가 있어 기대값을 적합에서 바꿨다. 이 테스트가 보는 기준 1·4('광고' 표시·전송자)의 지적은 여전히 없어야 하므로
# 사유 코드가 매체 누락 하나뿐인지까지 확인한다.


def _c5_02(findings, view):
    result = next(f for f in findings if f["rule_id"] == "C5-02" and f["consent_block_id"] == view.id)
    return result["status"], result["reason_codes"]


# ---------------------------------------------------------------- 기준 1: '광고' 표시 3단계
def test_ad_in_title_is_conforming():
    views, findings = _eval((["[선택] 광고성 정보 수신 동의", "목적: 신상품·이벤트 혜택 알림 발송", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"], CONSENT))  # F4
    assert _c5_02(findings, views[0]) == MEDIA_ONLY
    views, findings = _eval((["[선택] 광고성 정보 수신 동의", "목적: 신상품·이벤트 혜택 알림 문자 발송", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"], CONSENT))
    assert _status(findings, "C5-02", views[0]) == "conforming"   # 매체까지 적으면 적합


@pytest.mark.parametrize("title", ["[선택] 마케팅·광고 정보 수신", "[선택] 이벤트·혜택 정보 수신(광고)", "광고성정보수신동의(선택)"])   # F5·F16·F12
def test_ad_word_variants_conforming(title):
    views, findings = _eval(([title, "목적: 행사 안내", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"], CONSENT))
    assert _c5_02(findings, views[0]) == MEDIA_ONLY
    views, findings = _eval(([title, "목적: 행사 안내 이메일 발송", "항목: 이메일 주소", "보유 기간: 동의 철회 시까지"], CONSENT))
    assert _status(findings, "C5-02", views[0]) == "conforming"


def test_ad_only_in_detail_is_deficient():
    # 조선호텔 형태(F7): 체크 줄·제목은 '마케팅 정보 수신', 상세 동의 문구에만 '광고성 정보'
    views, findings = _eval((["[선택] 마케팅 정보 수신", "공동회원 마케팅 동의", "가나다호텔의 행사 안내를 위하여 개인정보를 수집·이용하고 광고성 정보를 발송하는 데 활용합니다.",
                              "목적: 행사 및 상품정보 안내", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지", "동의를 거부할 경우 다양한 혜택 정보를 받아보실 수 없습니다."], CONSENT))
    assert _status(findings, "C5-02", views[0]) == "deficient"


def test_no_ad_anywhere_full_consent_is_violation():
    views, findings = _eval((["마케팅 수신 동의", "목적: 행사 및 상품정보 안내 및 마케팅 활동", "항목: 이메일, 휴대폰 번호", "보유 기간: 동의 철회 시까지",
                              "고객님은 동의를 거부할 권리가 있으며, 거부 시 마케팅/홍보 안내를 받을 수 없습니다."], {}))
    finding = [f for f in findings if f["rule_id"] == "C5-02"][0]
    assert finding["status"] == "violation"
    assert "제8차 인쇄 15쪽" in finding["reason"] and "발송된다고 가정" in finding["reason"]   # 8차 안내서 반영(2026-12-02, 7차 인쇄 12쪽)


@pytest.mark.parametrize("title", ["[선택] 혜택 알림 수신 동의", "[선택] 쇼핑정보 수신 동의", "[선택] 혜택·소식 받기"])
def test_misleading_titles_without_ad_are_violation(title):
    views, findings = _eval(([title, "목적: 쿠폰·이벤트 등 혜택 정보 발송", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"], CONSENT))
    assert rule_engine.is_ad_reception(views[0])
    assert _status(findings, "C5-02", views[0]) == "violation"


def test_list_item_without_detail_is_capped_at_deficient():
    # 목록 화면 항목('>' 상세 링크, 슬롯 없음): 상세에 '광고'가 있는지 캡처로 알 수 없어 미흡이 상한(⚠1)
    views, findings = _eval((["[선택] 마케팅 수신 동의 >"], CONSENT))
    assert _status(findings, "C5-02", views[0]) == "deficient"


def test_ad_elsewhere_on_screen_prevents_violation():
    # 같은 화면의 다른 블록(상세 펼침 등)에 '광고성 정보'가 있으면 위반으로 단정하지 않는다
    views, findings = _eval((["[선택] 혜택 알림 수신 동의", "목적: 쿠폰 안내", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"], CONSENT),
                            (["상세 안내", "위 혜택 알림은 광고성 정보 수신 동의입니다."], {}))
    assert _status(findings, "C5-02", views[0]) == "deficient"   # F6


def test_withdrawal_sentence_is_not_a_consent_title():
    # F8: 별도 수신 동의 블록 아래의 철회 안내 문장
    views, findings = _eval((["[선택] 광고성 정보 수신 동의", "목적: 행사 안내", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"], CONSENT),
                            (["안내", "혜택 알림 수신 동의는 마이페이지에서 철회할 수 있습니다."], {}))
    assert not [f for f in findings if f["rule_id"] == "C5-02" and f["status"] == "violation"]


def test_processing_consent_only_is_deficient_with_question():
    # 처리(마케팅 활용) 동의만 있고 광고 수신 동의 블록이 없는 화면(뷰티 체험단 형태, F15)
    views, findings = _eval((["개인정보 마케팅 활용을 위한 동의", "목적: 행사 및 상품정보 안내 및 마케팅 활동", "항목: 주소", "보유 기간: 동의 철회 시까지",
                              "동의를 거부할 경우 마케팅/홍보 안내를 받을 수 없습니다."], {}))
    finding = [f for f in findings if f["rule_id"] == "C5-02"][0]
    assert finding["status"] == "deficient" and any("다른 화면에서 받는지" in q for q in finding["audit_questions"])


def test_processing_and_reception_both_present_no_processing_only_issue():
    # F14
    views, findings = _eval((["[선택] 개인정보 마케팅 활용 동의", "목적: 행사 안내", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"], CONSENT),
                            (["[선택] 광고성 정보 수신 동의", "목적: 행사 안내", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"], CONSENT))
    assert _status(findings, "C5-02", views[0]) != "deficient" and _c5_02(findings, views[1]) == MEDIA_ONLY


def test_ad_message_block_is_not_reception_consent():
    views, _ = _eval((["(광고) 가나다몰 주말 특가 안내", "무료수신거부 080-000-0000"], {}))   # F13 광고 메시지는 SPAM-OUT 만
    assert not rule_engine.is_ad_reception(views[0])


# ---------------------------------------------------------------- 기준 4: 전송자 명칭(제휴사·계열사 발송)
def test_affiliate_sender_missing_is_deficient():
    views, findings = _eval((["[선택] 제휴사 광고성 정보 수신 동의", "목적: 제휴사의 행사 안내", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"], CONSENT))   # U5
    finding = [f for f in findings if f["rule_id"] == "C5-02"][0]
    assert finding["status"] == "deficient" and "전송자" in finding["reason"]


def test_affiliate_sender_named_or_own_service_is_fine():
    views, findings = _eval((["[선택] 광고성 정보 수신 동의", "목적: 주식회사 가나다호텔의 행사 안내(제휴사)", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"], CONSENT),
                            (["[선택] 광고성 정보 수신 동의", "목적: 행사 안내", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"], CONSENT))   # U6
    assert _c5_02(findings, views[0]) == MEDIA_ONLY and _c5_02(findings, views[1]) == MEDIA_ONLY


# ---------------------------------------------------------------- C5-04 야간(R1~R3)
NIGHT_BASE = ["[선택] 광고성 정보 수신 동의", "목적: 행사 안내", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"]


def test_night_intent_without_dedicated_consent_is_violation():
    views, findings = _eval(([*NIGHT_BASE, "야간(21시~08시)에도 문자로 발송될 수 있습니다."], CONSENT))
    assert _status(findings, "C5-04", views[0]) == "violation"


def test_no_night_text_is_not_applicable():
    views, findings = _eval((NIGHT_BASE, CONSENT))
    assert _status(findings, "C5-04", views[0]) == "not_applicable"


def test_dedicated_night_consent_is_conforming():   # N4
    views, findings = _eval(([*NIGHT_BASE, "야간(21시~08시)에도 발송될 수 있습니다."], CONSENT), (["[선택] 야간 광고성 정보 수신 동의"], CONSENT))
    assert _status(findings, "C5-04", views[0]) == "conforming"


@pytest.mark.parametrize("line, expected", [
    ("고객센터 운영: 평일 오전 8시~오후 6시", "not_applicable"),            # N1
    ("야간(21시~08시)에는 광고를 발송하지 않습니다.", "not_applicable"),       # N3 (질의 없음)
])
def test_night_false_positives(line, expected):
    views, findings = _eval(([*NIGHT_BASE, line], CONSENT))
    finding = [f for f in findings if f["rule_id"] == "C5-04" and f["consent_block_id"] == views[0].id][0]
    assert finding["status"] == expected
    assert not any("실제로 야간 전송을 하지 않는지" in q for q in finding["audit_questions"])


def test_email_only_night_is_not_applicable():   # N2
    views, findings = _eval((["[선택] 광고성 정보 수신 동의(이메일)", "목적: 행사 안내", "항목: 이메일", "보유 기간: 동의 철회 시까지", "야간에도 이메일로 발송될 수 있습니다."], CONSENT))
    assert _status(findings, "C5-04", views[0]) == "not_applicable"


def test_night_in_list_item_is_capped():
    # 목록 항목(상세 화면이 따로 있음)에서는 위반을 내지 않는다
    views, findings = _eval((["[선택] 마케팅 수신 동의 >", "야간에도 발송될 수 있습니다."], CONSENT))
    assert _status(findings, "C5-04", views[0]) != "violation"


# ---------------------------------------------------------------- 기준 2: 수신거부 절차(C5-05)
@pytest.mark.parametrize("line", ["앱 푸시 수신거부는 로그인 후 [설정]에서 할 수 있습니다.", "전화 수신거부 시 본인인증이 필요합니다.", "이메일 수신거부는 홈페이지 로그인 후 가능합니다."])
def test_complex_unsubscribe_is_needs_review_and_listed(line):
    views, findings = _eval(([*NIGHT_BASE, line], CONSENT))
    finding = [f for f in findings if f["rule_id"] == "C5-05"][0]
    assert finding["status"] == "needs_review" and "복잡한 절차" in finding["reason"]
    from app.services import accuracy
    assert not accuracy.is_default_review(finding)   # 판정표에 남는다


@pytest.mark.parametrize("line", ["무료 수신거부 080-123-4567", "문자 하단의 수신거부 링크로 언제든 철회할 수 있습니다."])
def test_easy_free_unsubscribe_is_conforming(line):   # U3
    views, findings = _eval(([*NIGHT_BASE, line], CONSENT))
    assert _status(findings, "C5-05", views[0]) == "conforming"


def test_missing_unsubscribe_is_default_review():   # U4
    views, findings = _eval((NIGHT_BASE, CONSENT))
    finding = [f for f in findings if f["rule_id"] == "C5-05"][0]
    from app.services import accuracy
    assert finding["status"] == "needs_review" and accuracy.is_default_review(finding)


# ---------------------------------------------------------------- 기준 3: 쿠폰·이용 촉구 알림(A7-01)
@pytest.mark.parametrize("line", [
    "회원가입 축하 쿠폰의 발급·소멸 안내는 수신 동의와 관계없이 서비스 알림으로 발송됩니다.",
    "생일 쿠폰 소멸 안내는 정보성 알림으로 발송됩니다.",
    "장바구니 상품 할인 소식은 정보성 알림으로 발송됩니다.",
])
def test_unilateral_coupon_or_nudge_called_service_notice_is_violation(line):
    views, findings = _eval(([*NIGHT_BASE, line], CONSENT))
    assert "A-7" in views[0].case_ids
    assert _status(findings, "A7-01", views[0]) == "violation"


@pytest.mark.parametrize("line", [
    "구매 적립금 소멸 예정 안내는 거래 정보로 발송됩니다.",                          # G1
    "생일 쿠폰 발급 안내는 광고성 정보 수신에 동의한 경우에만 발송됩니다.",          # G4
    "주문·결제·배송 등 거래 정보는 수신 동의와 관계없이 발송됩니다.",                # G6
    "재입고 알림을 신청하신 상품의 입고 안내는 서비스 알림으로 발송됩니다.",          # G7
    "만족도 조사 안내는 서비스 이용 고객에게 발송됩니다.",                          # G8
])
def test_coupon_notice_false_positives(line):
    views, findings = _eval(([*NIGHT_BASE, line], CONSENT))
    assert not [f for f in findings if f["rule_id"] == "A7-01" and f["status"] == "violation"]


# G2·G3: 7차 안내서 인쇄 11쪽의 '이벤트 참여·쿠폰 다운로드 쿠폰' 예외가 8차 13쪽에서 빠졌다(2026-12-02 결정 D1 (b)).
# 다운로드(G3)는 명시적 신청이라 예외 그대로(기본 확인필요), 이벤트 참여(G2)는 위반이 아니라 확인필요 + 명시적 신청 질의로 기대값을 바꾼다.
def test_event_participation_coupon_is_needs_review_with_question():   # G2
    from app.services import accuracy
    views, findings = _eval(([*NIGHT_BASE, "이벤트 참여로 받은 쿠폰의 만료 안내는 정보성 알림으로 발송됩니다."], CONSENT))
    finding = next(f for f in findings if f["rule_id"] == "A7-01" and f["consent_block_id"] == views[0].id)
    assert finding["status"] == "needs_review" and not accuracy.is_default_review(finding)
    assert any("명시적으로 신청" in question for question in finding["audit_questions"])


def test_downloaded_coupon_stays_exempt():   # G3
    from app.services import accuracy
    views, findings = _eval(([*NIGHT_BASE, "다운로드한 쿠폰의 사용 기한 안내는 서비스 알림으로 발송됩니다."], CONSENT))
    found = [f for f in findings if f["rule_id"] == "A7-01" and f["consent_block_id"] == views[0].id]
    assert not found or (found[0]["status"] != "violation" and accuracy.is_default_review(found[0]))


def test_coupon_word_in_marketing_purpose_is_not_a7_violation():   # G5
    views, findings = _eval((["[선택] 마케팅 정보 수신 동의", "목적: 쿠폰·적립금 소멸 안내 등 혜택 정보 제공", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"], CONSENT))
    assert _status(findings, "A7-01", views[0]) != "violation"


# ---------------------------------------------------------------- C3-02 정보주체 선택형 수령자
THIRD = ["[선택] 개인정보 제3자 제공 동의", "제공받는 자: {r}", "제공 목적: 문의 처리", "제공 항목: 이름", "제공받는 자의 보유·이용 기간: 문의 처리 완료 시까지",
         "동의를 거부할 권리가 있으며 거부 시 담당자가 직접 연락합니다."]


@pytest.mark.parametrize("recipient, expected", [
    ("영업점 내 CS 대상 브랜드 사", "conforming"),   # P1
    ("고객님이 신청한 제휴사", "conforming"),          # P2
    ("당사 계열사", "deficient"),                     # P3
    ("제휴사 등", "deficient"),
    ("문의하신 브랜드사 등", "needs_review"),          # P5 '등'이 붙은 선택형: 확인필요
])
def test_subject_selected_recipient(recipient, expected):
    views, findings = _eval(([line.format(r=recipient) for line in THIRD], CONSENT))
    assert _status(findings, "C3-02", views[0]) == expected


# ---------------------------------------------------------------- 버튼 글자와 영역 분류(2026-11-22 사용자 지시)
from app.services import case_router  # noqa: E402


def _with_button(lines, button, centred=True, **kw):
    """lines 아래에 버튼 줄을 붙인 블록. centred 면 블록 가운데 정렬(버튼 모양)."""
    view = make_block([*lines, button], **kw)
    region = view.texts[-1]
    width = region["bbox"][2] - region["bbox"][0]
    left = 80.0 + (480.0 - width) / 2 if centred else 80.0
    region["bbox"] = [left, region["bbox"][1], left + width, region["bbox"][3]]
    return case_router.route(view)


WEDDING = ["[필수] 멤버십 가입 개인정보 수집·이용 동의", "· 수집 항목: 청첩장 이미지에 포함된 성명, 예식일자",
           "· 수집 목적: 멤버십 가입 대상 확인 및 혜택 제공", "· 보유 및 이용 기간: 판독 완료 후 즉시 파기, 성명은 탈퇴 시까지 보관",
           "· 본 동의는 서비스 제공을 위한 필수 사항이며, 거부 시 가입이 제한될 수 있습니다."]


def test_wedding_membership_button_is_not_marketing():
    # web_wedding_member_01 형태: 하단 버튼 '등록하고 혜택받기'와 목적 속 '혜택 제공'(멤버십 혜택 = 계약 이행)은 마케팅 신호가 아니다
    view = _with_button(WEDDING, "등록하고 혜택받기", checked=False)
    assert case_router.is_button_line(view, view.texts[-1])
    assert "marketing" not in view.areas
    findings = rule_engine.evaluate([view])
    assert not [f for f in findings if f["rule_id"] == "C5-08" and f["status"] != "not_applicable"]
    assert not [f for f in findings if f["status"] == "violation"]


@pytest.mark.parametrize("button", ["가입하기", "확인", "신청", "다음", "등록하고 혜택받기", "혜택 받기"])
def test_bottom_short_button_lines_are_buttons(button):
    view = _with_button(WEDDING, button, checked=False)
    assert case_router.is_button_line(view, view.texts[-1])


def test_body_or_title_lines_are_not_buttons():
    view = _with_button(["[선택] 혜택·소식 받기", "목적: 행사 안내", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"], "확인", checked=False)
    assert not case_router.is_button_line(view, view.texts[0])      # 맨 위 제목
    assert not case_router.is_button_line(view, view.texts[2])      # 본문
    assert "marketing" in view.areas                                 # 제목 형태의 '혜택·소식 받기'는 여전히 수신 동의 표지


def test_long_bottom_sentence_is_not_button():
    view = _with_button(WEDDING, "혜택 소식을 받으시려면 아래에서 따로 동의해 주세요", centred=False, checked=False)
    assert not case_router.is_button_line(view, view.texts[-1])


@pytest.mark.parametrize("line", ["등록하고 혜택받기", "지금 가입하고 혜택 받기", "혜택받기를 누르면 쿠폰이 발급됩니다"])
def test_broad_reception_pattern_needs_title_form(line):
    view = make_block(["[필수] 회원 정보 수집·이용 동의", "목적: 회원 관리", line], checked=False)
    assert "marketing" not in view.areas


def test_violation_quote_uses_consent_lines_only():
    # 블록 제목이 상태바 글자('4:33')로 잡혀도 사유 인용은 동의 문구 줄만
    views, findings = _eval((["4:33", "마케팅 수신 동의", "목적: 행사 및 상품정보 안내 및 마케팅 활동", "항목: 이메일", "보유 기간: 동의 철회 시까지",
                              "고객님은 동의를 거부할 권리가 있으며, 거부 시 마케팅/홍보 안내를 받을 수 없습니다."], {}))
    finding = [f for f in findings if f["rule_id"] == "C5-02"][0]
    assert finding["status"] == "violation" and "4:33" not in finding["reason"] and "마케팅" in finding["reason"].split("(", 1)[1][:30]
