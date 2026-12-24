"""광고 수신·아동·근거 판단의 남은 오독(2026-12-24 사용자 지시 묶음 7 B-4, 외부 감사 검증 IA-138·139·140·143·144·146·161). OCR 없음.

원리:
- TRANSACTION-NOTICE(IA-144): 받는 것이 정보주체의 거래·이용에 딸린 알림(예약·점검·배송)뿐이고 화면에 광고 표지가 없으면 광고 수신 동의 위반이 아니라 확인필요다.
  할인·신상품·혜택이 함께 있으면 거래 낱말이 있어도 광고 수신 동의다. '정보'·'소식'·'혜택 알림' 같은 모호한 표현은 기존 기준(R2-c 기준 1) 그대로다.
- CHILD-WITH-GUARDIAN(IA-138): 아동이 보호자와 함께 가입할 수 있다는 말은 아동 가입을 받지 않는다는 말이 아니다.
- WITHDRAW-FACT(IA-139): 철회·거부할 수 있다는 말만으로는 방법을 적은 것이 아니다. 같은 문장에 수단(경로·연락처·버튼)이 있어야 한다. 전화번호 가운데의 '080'은 무료 거부 번호가 아니다.
- NIGHT-ITEMS(IA-140): 야간 전송 점검도 항목 칸의 연락처를 전송매체로 세지 않는다(C5-02·C5-03 과 같은 판단).
- SAME-LAW-DECREE(IA-143): '같은 법 시행령'은 앞에 적은 법률의 시행령이다.
- RECIPIENT-TYPES(IA-146): 제공받는 자를 유형 여러 개로만 적은 것도 유형만 적은 것이다.
- PROVISION-BASIS(IA-161): 법령상 제공 안내의 근거가 '관계 법령'뿐이면 다른 안내(A1-02)와 같이 확인필요다.
문구는 감사 재현 화면·회귀 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from test_processing_denial import screen
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

KEEP = "보유 기간: 동의 철회 시까지"
ITEMS = "이용 항목: 휴대전화번호"


def questions(result, rule: str) -> str:
    return " ".join(next(item for item in result["findings"] if item["rule_id"] == rule)["audit_questions"])


# ----- TRANSACTION-NOTICE -----------------------------------------------------------------------
@pytest.mark.parametrize("title", ["[선택] 공방 예약 확인 문자 수신 동의", "[선택] 승강기 점검 일정 안내 문자 수신 동의", "택배 배송 상태 알림톡 수신 동의(선택)", "[선택] 수강 신청 결과 및 강의실 예약 변경 안내 문자 수신에 동의",
                                   "[선택] 대여 도서 반납 알림 앱 푸시 수신 동의", "[선택] 택배 배송 정보 문자 수신 동의"])
@pytest.mark.parametrize("lines", [(ITEMS, KEEP), ("도서관 이용 중 필요한 때에만 보내 드립니다.",)])
def test_TRANSACTION_NOTICE_is_needs_review(title, lines, analyse):  # noqa: F811
    result = analyse(screen(title, *lines))
    assert found(result, "C5-02")[0] == "needs_review" and "광고성 정보가 포함되는지" in questions(result, "C5-02")


@pytest.mark.parametrize("title", ["[선택] 예약 확인 및 신상품 할인 문자 수신 동의", "[선택] 배송 안내·회원 혜택 문자 수신 동의", "[선택] 상담 일정과 특가 소식 알림톡 수신 동의"])
def test_TRANSACTION_NOTICE_with_promotion_is_an_ad_consent(title, analyse):  # noqa: F811
    assert found(analyse(screen(title, ITEMS, KEEP)), "C5-02")[0] == "violation"


@pytest.mark.parametrize("title", ["[선택] 혜택 알림 문자 수신 동의", "[선택] 유용한 정보 제공 문자 수신 동의", "[선택] 예약 안내 및 생활 정보 문자 수신 동의", "[선택] 문자 수신 동의"])
def test_TRANSACTION_NOTICE_vague_words_keep_the_existing_grade(title, analyse):  # noqa: F811
    assert found(analyse(screen(title, ITEMS, KEEP)), "C5-02")[0] == "violation"


@pytest.mark.parametrize("sentence", ["광고성 정보는 발송하지 않습니다.", "받은 번호는 마케팅 목적으로 이용하지 않습니다.", "홍보 문자는 보내지 않습니다."])
def test_TRANSACTION_NOTICE_denied_ads_are_not_ad_signs(sentence, analyse):  # noqa: F811
    """광고를 하지 않는다는 문장은 광고 표지가 아니다(묶음 7 B-1 의 부정 처리와 같은 판단)."""
    assert found(analyse(screen("[선택] 공방 예약 확인 문자 수신 동의", ITEMS, KEEP, sentence)), "C5-02")[0] == "needs_review"


@pytest.mark.parametrize("sentence,expected", [("예약하신 강좌의 할인 쿠폰도 보내 드립니다.", "violation"), ("광고는 보내지 않습니다. 다만 신상품 소식은 보내 드립니다.", "deficient")])
def test_TRANSACTION_NOTICE_promotion_in_the_detail_is_an_ad_consent(sentence, expected, analyse):  # noqa: F811
    assert found(analyse(screen("[선택] 공방 예약 확인 문자 수신 동의", ITEMS, KEEP, sentence)), "C5-02")[0] == expected


def test_TRANSACTION_NOTICE_with_ad_in_the_detail_is_deficient(analyse):  # noqa: F811
    """상세에 광고 표지가 있으면 거래 알림뿐인 동의가 아니다(R2-c 기준 1: 상세에만 '광고' → 미흡)."""
    assert found(analyse(screen("[선택] 공방 예약 확인 문자 수신 동의", ITEMS, KEEP, "광고성 정보도 함께 보내 드립니다.")), "C5-02")[0] == "deficient"


# ----- CHILD-WITH-GUARDIAN ----------------------------------------------------------------------
CHILD = "[필수] 어린이 회원 개인정보 수집·이용 동의"
CHILD_FIELDS = ("수집 항목: 이름, 생년월일", "보유 기간: 회원 탈퇴 시까지")


# 안내문 전환 대상(회원 관리)이면 확인필요, 아니면 미흡이다(기존 기준, 2026-11-20 배치 3). 어느 쪽이든 '가입을 받지 않음'(해당없음)이 아니다
@pytest.mark.parametrize("purpose,expected", [("독서 습관 만족도 조사", "deficient"), ("어린이 회원 관리", "needs_review")])
@pytest.mark.parametrize("sentence", ["만 14세 미만 어린이는 보호자와 함께 신청하실 수 있습니다.", "만 14세 미만은 부모님 동행 시 이용하실 수 있습니다.", "만 14세 미만 아동은 보호자 없이 가입할 수 없습니다."])
def test_CHILD_WITH_GUARDIAN_is_not_an_exclusion(sentence, purpose, expected, analyse):  # noqa: F811
    assert found(analyse(screen(CHILD, f"수집 목적: {purpose}", *CHILD_FIELDS, sentence)), "B4-01")[0] == expected


@pytest.mark.parametrize("sentence", ["만 14세 미만은 회원으로 가입하실 수 없습니다.", "만 14세 미만 아동의 가입은 받지 않습니다.", "만 14세 미만 어린이는 신청이 불가합니다."])
def test_CHILD_WITH_GUARDIAN_counterexamples_are_exclusions(sentence, analyse):  # noqa: F811
    assert found(analyse(screen(CHILD, "수집 목적: 독서 습관 만족도 조사", *CHILD_FIELDS, sentence)), "B4-01")[0] == "not_applicable"


# ----- WITHDRAW-FACT ----------------------------------------------------------------------------
AD = "[선택] 공방 광고성 정보 문자 수신 동의"


@pytest.mark.parametrize("sentences", [("수신 동의는 원하실 때 철회하실 수 있습니다.",), ("언제든지 수신을 거부할 수 있습니다.",), ("동의 후에도 언제든지", "철회가 가능합니다."), ("동의는 언제든지 철회할 수 있습니다.", "문의: 02-7080-1234"),
                                       ("이용 장소: 공방 홈페이지", "언제든지 철회하실 수 있습니다."), ("문자로 발송되는 광고는 언제든지 수신을 거부할 수 있습니다.",),
                                       ("앱에서 보내는 소식은 언제라도 수신을 거부하실 수 있습니다.",), ("홈페이지 회원은 언제든지 수신 동의를 철회할 수 있습니다.",)])
def test_WITHDRAW_FACT_is_not_a_method(sentences, analyse):  # noqa: F811
    assert found(analyse(screen(AD, ITEMS, KEEP, *sentences)), "C5-05")[0] == "needs_review"


@pytest.mark.parametrize("sentences", [("공방 앱 설정에서 언제든지 철회하실 수 있습니다.",), ("무료 수신거부 080-000-0000",), ("문자에 적힌 링크를 누르면", "언제든지 수신을 거부할 수 있습니다."), ("수신 동의는 공방 누리집에서", "언제든지 철회하실 수 있습니다."), ("고객센터(02-000-0000)로 연락하시면 동의를 철회할 수 있습니다.",),
                                       ("수신 동의 철회 방법: 공방 앱 > 알림 끄기",), ("공방 누리집에서 철회하실 수 있습니다.",), ("공방 웹사이트에서 언제든지 철회하실 수 있습니다.",), ("받으신 문자로 회신하시면 수신을 거부할 수 있습니다.",)])
def test_WITHDRAW_FACT_counterexamples(sentences, analyse):  # noqa: F811
    assert found(analyse(screen(AD, ITEMS, KEEP, *sentences)), "C5-05")[0] == "conforming"


# ----- NIGHT-ITEMS ------------------------------------------------------------------------------
@pytest.mark.parametrize("items", ["이용 항목: 휴대전화번호, 이메일 주소", "이용 항목: 연락처(휴대전화), 문자 수신 번호", "이용 항목: 전화번호"])
def test_NIGHT_ITEMS_mail_only_consent_with_a_phone_item(items, analyse):  # noqa: F811
    result = analyse(screen("[선택] 공방 광고성 정보 수신 동의", items, KEEP, "광고는 이메일로 보내며 야간에도 발송합니다."))
    assert found(result, "C5-04")[0] == "not_applicable"


@pytest.mark.parametrize("sentence", ["오후 9시 이후에도 광고를 발송합니다.", "야간에도 광고를 보내 드립니다."])
def test_NIGHT_ITEMS_mail_address_item_is_not_a_mail_notice(sentence, analyse):  # noqa: F811
    result = analyse(screen("[선택] 공방 광고성 정보 수신 동의", "이용 항목: 이메일 주소", KEEP, sentence))
    assert found(result, "C5-04")[0] == "violation"


def test_NIGHT_ITEMS_counterexample_text_message_notice(analyse):  # noqa: F811
    result = analyse(screen("[선택] 공방 광고성 정보 수신 동의", "이용 항목: 이메일 주소", KEEP, "광고는 문자로 보내며 야간에도 발송합니다."))
    assert found(result, "C5-04")[0] == "violation"


# ----- SAME-LAW-DECREE --------------------------------------------------------------------------
RRN = ("[필수] 강사료 지급 정보 수집·이용 동의", "수집 목적: 강사료 지급", "수집 항목: 이름, 주민등록번호", "보유 기간: 지급일로부터 5년")


@pytest.mark.parametrize("basis", ["개인정보 보호법 제24조의2, 같은 법 시행령 제19조", "「개인정보 보호법」 제15조 및 동법 시행령 제17조", "개인정보 보호법 제24조의2와 같은 법 시행규칙 제3조", "같은 법 시행령 제19조"])
def test_SAME_LAW_DECREE_of_the_privacy_act_is_not_another_law(basis, analyse):  # noqa: F811
    assert found(analyse(screen(*RRN, f"법적 근거: {basis}")), "A3-02")[0] == "violation"


@pytest.mark.parametrize("basis", ["소득세법 제145조 및 같은 법 시행령 제193조", "개인정보 보호법 제24조의2, 소득세법 제145조, 같은 법 시행령 제193조", "소득세법 시행령 제193조"])
def test_SAME_LAW_DECREE_counterexamples_name_another_law(basis, analyse):  # noqa: F811
    assert found(analyse(screen(*RRN, f"법적 근거: {basis}")), "A3-02")[0] == "needs_review"


# ----- RECIPIENT-TYPES --------------------------------------------------------------------------
def provision(recipient: str):
    return screen("[선택] 개인정보 제3자 제공 동의", f"제공받는 자: {recipient}", "제공 목적: 공동 전시 운영", "제공 항목: 이름, 연락처", "제공받는 자의 보유·이용 기간: 전시 종료일로부터 1개월")


@pytest.mark.parametrize("recipient", ["협력사 및 그룹사", "가맹점, 제휴기관", "당사 계열사·파트너사", "보험사와 카드사", "제휴사(금융기관, 통신사)"])
def test_RECIPIENT_TYPES_only_is_deficient(recipient, analyse):  # noqa: F811
    assert found(analyse(provision(recipient)), "C3-02")[0] == "deficient"


@pytest.mark.parametrize("recipient", ["주식회사 가온미술(02-000-0000), 나래문화(02-000-0001)", "신청하신 전시의 제휴사", "주식회사 협력사랑(02-000-0002)"])
def test_RECIPIENT_TYPES_counterexamples(recipient, analyse):  # noqa: F811
    assert found(analyse(provision(recipient)), "C3-02")[0] == "conforming"


# ----- PROVISION-BASIS --------------------------------------------------------------------------
@pytest.mark.parametrize("basis,expected", [("관계 법령", "needs_review"), ("관련 법령에 따름", "needs_review"), ("법령상 의무", "needs_review"), ("소득세법 제164조", "conforming")])
def test_PROVISION_BASIS_bare_law_is_needs_review(basis, expected, analyse):  # noqa: F811
    s = screen("개인정보 제3자 제공 안내", "제공받는 자: 세무서", "제공 목적: 지급명세서 제출", "제공 항목: 이름, 지급액", "보유 기간: 제출일로부터 5년", f"법적 근거: {basis}", control=False)
    assert found(analyse(s), "A4-02")[0] == expected
