"""R2-b 배치 3: 국외 이전·14세 미만 아동·야간 광고 전송(검수자 확정, 2026-11-20, docs/meetings/decisions.md 배치 3 Q1~Q9).

- Q1 CMN-01-01: B형 국외 이전 블록에 수탁·위탁·보관 문구가 있으면 확인필요 + 수탁자/제3자 질의(미흡을 새로 만들지 않음).
- Q2 B3-02·C6-01: 법 제28조의8제2항 5개 호. 결합 라벨·이전 거부 문장 인정, 실제로 빠진 연락처·거부 방법·절차·효과만 미흡.
- Q3 CMN-01-02: 국외 이전 안내(A형)의 이전 거부 방법·절차·효과 문구는 지적하지 않음(B3-02가 봄). 그 밖의 A형은 그대로.
- Q4 B4-01·C7-01: 아동 가입을 받지 않는다고 밝힌 블록은 해당없음 + 연령 확인 질의.
- Q5 B4-01: 안내문 전환 대상(CMN-01-01 미흡) 블록은 확인필요 + 질의.
- Q6 B4-03·C7-02: 법정대리인 정보 과다는 수집 시점을 알 수 없으면 확인필요 + 질의. '이메일 주소'의 '주소'는 과다 항목이 아님.
- Q7~Q9 C5-04: 전자우편뿐이면 해당없음, 야간 미전송 부정문은 해당없음 + 질의, 야간 의사 + 별도 수단 없음은 미흡 유지. 운영 시간 '오전 8시'는 야간 문구가 아님.
- docs/reviews/R2b_batch3_국외이전_아동_야간.md "엔진 실행 예시"의 각 줄을 회귀로 고정한다(아래 EXAMPLES_*).
"""
from __future__ import annotations

import pytest

from app.services import case_router, html_remediator, rule_engine, slot_detector
from app.services import layout_cluster as layout
from app.services import pipeline
from app.services.ocr_provider import OcrLine
from screens import Screen
from test_rule_and_html import make_block

Q1 = "이전받는 자가 수탁자(위탁·보관)인지 제3자인지(위탁·보관이면 처리방침 공개 또는 서면등의 고지로 대체할 수 있는지)"
Q4 = "연령 확인 절차(생년월일 확인 등)로 아동 가입을 실제로 막는지"
Q5 = "아동 정보를 동의 외 근거로 처리하는지, 그렇다면 법정대리인 관여 절차가 있는지"
Q6 = "이 항목을 법정대리인 동의 확인 전에 아동으로부터 수집하는지"
Q8 = "실제로 야간 전송을 하지 않는지"
FIVE = "제28조의8제2항 각 호(5개 호)"
CONTACT = "제3호 이전받는 자의 연락처(법인인 경우)"
REFUSAL = "제5호 이전을 거부하는 방법·절차·효과"


def finding(findings, rule_id, block_id=None):
    return next(f for f in findings if f["rule_id"] == rule_id and (block_id is None or f["consent_block_id"] == block_id))


def judge(lines, rule_id, checked=False, extra=()):
    block = make_block(lines, checked=checked) if checked is not ... else make_block(lines)
    return block, finding(rule_engine.evaluate([block, *extra]), rule_id, block.id)


# ---- Q2 국외 이전 고지 5개 호 -------------------------------------------------------------------------

LAW_LABELS = [  # 법문 그대로의 결합 라벨(엔진 실행 예시 (가))
    "이전되는 개인정보 항목: 이름, 이메일",
    "이전되는 국가, 시기 및 방법: 미국, 회원가입 시 네트워크를 통한 전송",
    "이전받는 자의 명칭과 연락처: Example Inc. (privacy@example.com)",
    "이전받는 자의 이용목적 및 보유·이용 기간: 데이터 보관, 회원 탈퇴 시까지",
    "이전을 거부하는 방법, 절차 및 거부의 효과: 고객센터로 거부 요청, 거부 시 해외 배송 이용 불가",
]
SPLIT = [  # 항목별 라벨(엔진 실행 예시 (나))
    "이전 항목: 이름, 주소", "이전되는 국가: 미국", "이전 일시 및 방법: 주문 시 네트워크 전송", "이전받는 자: Example Inc.",
    "이용 목적: 해외 배송", "보유 및 이용 기간: 배송 완료 후 1개월",
]
# 입력 변경(2026-12-07, 외부 감사 S3-20 — 2026-12-06 사용자 결정 '제5호 거부 방법·절차와 효과를 모두 요구'): 원래 문장은 효과만 있어 제5호를 충족하지 않게 됐다.
# 이 상수를 쓰는 테스트의 원리(거부 항목은 충족, 다른 항목을 본다)를 지키려고 방법(고객센터 요청)을 더했다.
REFUSAL_SENTENCE = "국외 이전을 거부하실 수 있으며(고객센터로 요청), 거부 시 해외 배송 서비스를 이용할 수 없습니다."


@pytest.mark.parametrize("text, expected", [
    ("이전되는 국가, 시기 및 방법", "overseas_country+overseas_method"),
    ("개인정보가 이전되는 국가, 시기 및 방법", "overseas_country+overseas_method"),
    ("이전 국가 및 이전 방법", "overseas_country+overseas_method"),
    ("이전받는 자의 이용목적 및 보유·이용 기간", "provision_purpose+retention_period"),
    ("개인정보를 이전받는 자의 개인정보 이용목적 및 보유·이용 기간", "provision_purpose+retention_period"),
    ("이용목적 및 보유·이용 기간", "purpose+retention_period"),
    ("이전받는 자의 명칭과 연락처", "recipient"),
    ("이전받는 자의 성명(법인인 경우에는 그 명칭과 연락처를 말한다)", "recipient"),
    ("이전을 거부하는 방법, 절차 및 거부의 효과", "refusal_right"),
    ("이전되는 국가", "overseas_country"),
])
def test_law_text_labels_are_recognised(text, expected):
    assert slot_detector.label_of(text) == expected


def test_combined_label_fills_every_slot_with_the_same_value():
    block = make_block(["[선택] 개인정보 국외 이전 동의", *LAW_LABELS], checked=False)
    for name in ("overseas_country", "overseas_method"):
        assert block.slots[name]["value"] == "미국, 회원가입 시 네트워크를 통한 전송"
    assert block.slots["provision_purpose"]["value"] == block.slots["retention_period"]["value"] == "데이터 보관, 회원 탈퇴 시까지"


@pytest.mark.parametrize("header, rule_id", [("[선택] 개인정보 국외 이전 동의", "C6-01"), ("[필수] 개인정보 국외 이전 동의", "B3-02")])
def test_law_text_labels_satisfy_all_five_items(header, rule_id):
    _, found = judge([header, *LAW_LABELS], rule_id)
    assert found["status"] == "conforming", found["reason"]


@pytest.mark.parametrize("recipient_lines", [
    ["이전받는 자: Example Inc. (privacy@example.com)"],
    ["이전받는 자: Example Inc. (+1-206-555-0100)"],
    ["이전받는 자: Example Inc. 02-1234-5678"],
    ["이전받는 자: Example Inc.", "연락처: privacy@example.com"],
    ["이전받는 자의 명칭 및 연락처: Example Inc., 미국 시애틀 소재"],
])
def test_recipient_contact_satisfies_item_3(recipient_lines):
    lines = ["[선택] 개인정보 국외 이전 동의", *[line for line in SPLIT if not line.startswith("이전받는 자")], *recipient_lines, REFUSAL_SENTENCE]
    _, found = judge(lines, "C6-01")
    assert found["status"] == "conforming", found["reason"]


def test_missing_contact_is_deficient_with_five_items_wording():
    # 엔진 실행 예시 (나): 거부 문장은 인정되고, 수령자 연락처만 빠진 것으로 지적한다.
    _, found = judge(["[선택] 개인정보 국외 이전 동의", *SPLIT, REFUSAL_SENTENCE], "C6-01")
    assert found["status"] == "deficient"
    assert FIVE in found["reason"] and CONTACT in found["reason"] and "제5호" not in found["reason"]
    assert any(item["kind"] == "search_area" for item in found["evidence"])


# 기대값 변경(2026-12-07, 외부 감사 S3-20 — 2026-12-06 사용자 결정): 제5호는 '거부하는 방법, 절차 및 거부의 효과'를 모두 알려야 한다(법 제28조의8제2항제5호).
# 처음 구현(배치 3 Q2 해석)은 방법 또는 효과 하나면 충족으로 봤다. 방법·효과가 모두 있는 문장만 충족, 하나만 있으면 빠진 쪽을 적어 미흡.
@pytest.mark.parametrize("sentence", [
    REFUSAL_SENTENCE,
    "이전을 원하지 않으시면 고객센터로 요청해 주세요. 거부 시 해외 직구 서비스가 제한됩니다.",
])
def test_refusal_with_method_and_effect_satisfies_item_5(sentence):
    lines = ["[선택] 개인정보 국외 이전 동의", *SPLIT[:3], "이전받는 자: Example Inc. (privacy@example.com)", *SPLIT[4:], sentence]
    _, found = judge(lines, "C6-01")
    assert found["status"] == "conforming", found["reason"]


@pytest.mark.parametrize("sentence, lacking", [
    ("이전을 원하지 않으시면 고객센터로 요청해 주세요.", "거부의 효과"),
    ("국외 이전에 대한 동의를 거부하실 수 있으며, 거부 시 해외 직구 서비스가 제한됩니다.", "거부 방법·절차"),
    ("동의를 거부할 권리가 있으며, 거부하실 경우 해외 배송을 이용하실 수 없습니다.", "거부 방법·절차"),
])
def test_refusal_with_only_method_or_effect_is_deficient(sentence, lacking):
    lines = ["[선택] 개인정보 국외 이전 동의", *SPLIT[:3], "이전받는 자: Example Inc. (privacy@example.com)", *SPLIT[4:], sentence]
    _, found = judge(lines, "C6-01")
    assert found["status"] == "deficient" and REFUSAL in found["reason"] and lacking in found["reason"], found["reason"]


@pytest.mark.parametrize("sentence, detail", [
    (None, False),
    ("국외 이전을 거부하실 수 있습니다.", True),
    ("동의를 거부할 권리가 있습니다.", True),
])
def test_refusal_without_method_or_effect_is_deficient(sentence, detail):
    lines = ["[선택] 개인정보 국외 이전 동의", *SPLIT[:3], "이전받는 자: Example Inc. (privacy@example.com)", *SPLIT[4:], *([sentence] if sentence else [])]
    _, found = judge(lines, "C6-01")
    assert found["status"] == "deficient" and REFUSAL in found["reason"] and CONTACT not in found["reason"]
    # 기대 문구 변경(2026-12-07, S3-20): 빠진 쪽을 모두 적는다
    assert ("다음이 없습니다: 거부 방법·절차(요청 경로 등), 거부의 효과(거부 시 …)" in found["reason"]) is detail


def test_each_missing_item_is_named_by_its_number():
    _, found = judge(["[필수] 개인정보 국외 이전 동의", "이전되는 국가: 미국", "이전받는 자: Example Inc."], "B3-02")
    assert found["status"] == "deficient"
    for label in ("제1호 이전되는 개인정보 항목", "제2호 이전 시기 및 방법", CONTACT, "제4호 이전받는 자의 이용목적", "제4호 이전받는 자의 보유·이용 기간", REFUSAL):
        assert label in found["reason"], label
    assert "제2호 이전되는 국가" not in found["reason"] and "제3호 이전받는 자의 성명" not in found["reason"]


def test_overseas_refusal_sentence_counts_as_refusal_right_for_cmn_02_02():
    block, found = judge(["[선택] 개인정보 국외 이전 동의", *SPLIT, REFUSAL_SENTENCE], "CMN-02-02")
    assert "refusal_right" in block.slots and found["status"] != "deficient", found["reason"]


# ---- Q1 필수 국외 이전 + 위탁·보관 --------------------------------------------------------------------

@pytest.mark.parametrize("purpose", ["이용 목적: 클라우드 데이터 보관", "이용 목적: 고객 데이터 처리 위탁", "이용 목적: 해외 수탁사의 상담 업무 처리"])
def test_mandatory_overseas_consignment_is_needs_review_with_question(purpose):
    _, found = judge(["[필수] 개인정보 국외 이전 동의", "이전 항목: 이름", "이전되는 국가: 미국", "이전받는 자: AWS", purpose], "CMN-01-01")
    assert found["status"] == "needs_review" and Q1 in found["audit_questions"]
    assert "제28조의8제1항제3호" in found["reason"]


def test_overseas_without_consignment_words_has_no_q1_question():
    _, found = judge(["[필수] 개인정보 국외 이전 동의", "이전 항목: 이름", "이전되는 국가: 미국", "이용 목적: 해외 배송", "보유 및 이용 기간: 배송 완료 후 1개월 보관"], "CMN-01-01")
    assert found["status"] == "needs_review" and Q1 not in found["audit_questions"]  # 보유기간 칸의 '보관'은 신호가 아님


def test_optional_overseas_consignment_is_not_checked_by_q1():
    _, found = judge(["[선택] 개인정보 국외 이전 동의", "이전 항목: 이름", "이전되는 국가: 미국", "이용 목적: 클라우드 데이터 보관"], "CMN-01-01")
    assert Q1 not in found["audit_questions"]


def test_q1_does_not_soften_the_nonconsent_basis_deficiency():
    _, found = judge(["[필수] 개인정보 국외 이전 동의", "이전 항목: 이름", "이전되는 국가: 미국", "이용 목적: 법령에 따른 자료제출 요구 이행 및 보관 위탁"], "CMN-01-01")
    assert found["status"] == "deficient" and Q1 in found["audit_questions"]


# ---- Q3 국외 이전 안내(A형)의 거부 방법 문구 ------------------------------------------------------------

NOTICE = ["[안내] 개인정보 국외 이전 안내", "이전 항목: 이름, 주소", "이전되는 국가: 미국", "이전 일시 및 방법: 주문 시 네트워크 전송",
          "이전받는 자: Example Inc. (privacy@example.com)", "이용 목적: 클라우드 보관", "보유 및 이용 기간: 회원 탈퇴 시까지"]
OPT_OUT = "이전을 원하지 않으시면 고객센터로 요청해 주세요. 거부하실 경우 서비스 이용이 어려울 수 있습니다."


def test_overseas_notice_refusal_method_is_not_cmn_01_02_and_satisfies_b3_02():
    block = make_block([*NOTICE, OPT_OUT])
    findings = rule_engine.evaluate([block])
    assert block.type == "A" and "B-3" in block.case_ids
    common = finding(findings, "CMN-01-02")
    assert common["status"] == "needs_review" and "제28조의8제2항제5호" in common["reason"]
    assert finding(findings, "B3-02")["status"] == "conforming", finding(findings, "B3-02")["reason"]


def test_overseas_notice_without_refusal_method_is_b3_02_deficient_only():
    block = make_block(NOTICE)
    findings = rule_engine.evaluate([block])
    assert finding(findings, "B3-02")["status"] == "deficient" and REFUSAL in finding(findings, "B3-02")["reason"]
    assert finding(findings, "CMN-01-02")["status"] == "needs_review"


def test_consent_refusal_wording_in_overseas_notice_is_still_cmn_01_02():
    block = make_block([*NOTICE, "동의를 거부할 수 있으며, 거부 시 서비스 이용이 제한됩니다."])
    assert finding(rule_engine.evaluate([block]), "CMN-01-02")["status"] == "deficient"


def test_other_notice_refusal_wording_is_still_cmn_01_02():
    block = make_block(["[안내] 개인정보 수집·이용 안내", "수집 항목: 이름", "수집 목적: 상품 배송", "보유 기간: 거래 종료일로부터 5년",
                        "제공을 거부하실 경우 서비스 이용이 어려울 수 있습니다."])
    found = finding(rule_engine.evaluate([block]), "CMN-01-02")
    assert found["status"] == "deficient" and "제28조의8" not in found["reason"]


# ---- Q4·Q5 아동 -----------------------------------------------------------------------------------

EXCLUSIONS = [
    "본 서비스는 만 14세 미만 아동의 회원가입을 받지 않습니다.",
    "만 14세 미만은 가입할 수 없습니다.",
    "만 14세 미만 아동은 서비스를 이용할 수 없습니다.",
    "만14세 미만의 개인정보는 수집하지 않습니다.",
]


@pytest.mark.parametrize("sentence", EXCLUSIONS)
@pytest.mark.parametrize("header, rule_id", [("[필수] 개인정보 수집·이용 동의", "B4-01"), ("[선택] 개인정보 수집·이용 동의", "C7-01")])
def test_child_exclusion_is_not_applicable_with_age_check_question(sentence, header, rule_id):
    block, found = judge([header, "수집 목적: 고객 선호도 분석", "수집 항목: 이름", sentence], rule_id)
    assert found["status"] == "not_applicable", found["reason"]
    assert Q4 in found["audit_questions"] and Q4 in found["reason"]


@pytest.mark.parametrize("header, rule_id", [("[필수] 아동 개인정보 수집·이용 동의", "B4-01"), ("[선택] 아동 개인정보 수집·이용 동의", "C7-01")])
def test_guardian_wording_is_not_an_exclusion(header, rule_id):
    _, found = judge([header, "수집 목적: 고객 선호도 분석", "만 14세 미만 아동은 법정대리인 동의 없이 가입할 수 없습니다."], rule_id)
    assert found["status"] == "needs_review" and Q4 not in found["audit_questions"]


CHILD_ITEMS = "수집 항목: 이름, 생년월일(만 14세 미만 아동 포함)"
# 안내문 전환 대상이 아닌 목적의 예. 2026-11-22 사용자 결정(이벤트·경품 응모의 경품 지급 = 계약 이행)으로 '이벤트 경품 발송'은 안내문 전환 대상이 되어 '고객 선호도 분석'으로 바꿨다.


def test_child_block_without_guardian_is_deficient():
    _, found = judge(["[필수] 개인정보 수집·이용 동의", "수집 목적: 고객 선호도 분석", CHILD_ITEMS], "B4-01")
    assert found["status"] == "deficient" and Q5 not in found["audit_questions"]


def test_notice_bound_child_block_is_needs_review_with_question():
    block, found = judge(["[필수] 개인정보 수집·이용 동의", "수집 목적: 회원 관리", CHILD_ITEMS, "보유 및 이용 기간: 회원 탈퇴 시까지"], "B4-01")
    assert rule_engine.should_be_notice(block)
    assert found["status"] == "needs_review" and Q5 in found["audit_questions"]


def test_c7_01_has_no_notice_exception():
    _, found = judge(["[선택] 개인정보 수집·이용 동의", "수집 목적: 회원 관리", CHILD_ITEMS], "C7-01")
    assert found["status"] == "deficient" and Q5 not in found["audit_questions"]


# ---- Q6 법정대리인 정보 과다 ---------------------------------------------------------------------------

@pytest.mark.parametrize("line", ["법정대리인 정보: 성명, 휴대전화번호, 주소", "법정대리인 성명, 주민등록번호", "법정대리인 성명, 직업, 직장명"])
@pytest.mark.parametrize("header, rule_id", [("[필수] 법정대리인 동의", "B4-03"), ("[선택] 법정대리인 동의", "C7-02")])
def test_guardian_excess_is_needs_review_with_timing_question(line, header, rule_id):
    _, found = judge([header, line], rule_id)
    assert found["status"] == "needs_review" and Q6 in found["audit_questions"]
    assert "수집 시점" in found["reason"]


@pytest.mark.parametrize("line", ["법정대리인 성명, 이메일 주소를 수집합니다", "법정대리인 성명, 전자우편 주소", "법정대리인 성명, 메일 주소", "법정대리인 성명, E-mail 주소"])
def test_email_address_is_contact_not_excess(line):
    _, found = judge(["[선택] 법정대리인 동의", line], "C7-02")
    assert found["status"] == "needs_review" and Q6 not in found["audit_questions"]


FULL = ["항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"]  # 상세가 보이는 동의(목록 항목이 아님) — R2-c 게이트는 목록 항목에서 위반을 내지 않는다

# ---- Q7·Q8·Q9 야간 광고 전송 ---------------------------------------------------------------------------

NIGHT = "야간(21시~08시)에도 발송될 수 있습니다."


@pytest.mark.parametrize("header, body", [
    ("[선택] 광고성 정보 수신 동의(전자우편)", "광고성 정보를 전자우편으로 발송합니다."),
    ("[선택] 광고성 정보 수신 동의", "이벤트 소식을 이메일로 보내 드립니다."),
])
def test_email_only_night_wording_is_not_applicable(header, body):
    _, found = judge([header, body, NIGHT], "C5-04")
    assert found["status"] == "not_applicable" and "시행령 제61조제2항" in found["reason"] and "제50조제3항 단서" in found["reason"]


@pytest.mark.parametrize("body", ["광고성 정보를 문자로 발송합니다.", "광고성 정보를 전자우편, SMS로 발송합니다.", "광고성 정보를 이메일 및 앱 푸시로 발송합니다.",
                                  "광고성 정보를 메일과 카카오톡 알림톡으로 보냅니다."])
def test_night_intent_without_separate_means_is_violation(body):
    # R2-c Q6(2026-11-22): 화면에 적힌 대로 야간 전송한다고 가정 → 별도 동의 수단이 없으면 위반(배치 3 Q9 '미흡 유지'를 바꿈)
    _, found = judge(["[선택] 광고성 정보 수신 동의", body, *FULL, NIGHT], "C5-04")
    assert found["status"] == "violation"


@pytest.mark.parametrize("sentence", ["회사는 야간(21시~익일 08시)에는 광고성 정보를 발송하지 않습니다.", "오후 9시부터 다음 날 오전 8시까지는 광고를 전송하지 않습니다.",
                                      "야간에는 광고성 정보를 보내지 않습니다."])
def test_night_negation_is_not_applicable_without_question(sentence):
    # R2-c Q6: 적힌 대로 믿으므로 질의 "실제로 야간 전송을 하지 않는지"는 삭제
    _, found = judge(["[선택] 광고성 정보 수신 동의", "광고성 정보를 문자로 발송합니다.", sentence], "C5-04")
    assert found["status"] == "not_applicable" and Q8 not in found["audit_questions"]


def test_negation_with_another_night_intent_is_violation():
    _, found = judge(["[선택] 광고성 정보 수신 동의", "광고성 정보를 문자로 발송합니다.", *FULL, "야간에는 광고성 정보를 발송하지 않습니다.", "다만 긴급 혜택은 야간(21시~08시)에도 발송될 수 있습니다."], "C5-04")
    assert found["status"] == "violation"


@pytest.mark.parametrize("line", ["고객센터 운영: 평일 오전 8시~오후 6시", "상담 시간: 오전 8시 ~ 오후 9시", "콜센터 1588-0000 (오전 8시~오후 9시)"])
def test_operating_hours_are_not_night_wording(line):
    _, found = judge(["[선택] 광고성 정보 수신 동의", "광고성 정보를 문자로 발송합니다.", line], "C5-04")
    assert found["status"] == "not_applicable" and "야간(21시~익일 8시) 광고 전송 문구가 없습니다" in found["reason"]  # R2-c Q6: 야간 문구 없음 → 해당없음


def test_night_wording_with_customer_center_and_ad_words_is_still_checked():
    _, found = judge(["[선택] 광고성 정보 수신 동의", "광고성 정보를 문자로 발송합니다.", *FULL, "야간(21시~08시)에도 광고를 발송하며 수신 거부는 고객센터로 요청하세요."], "C5-04")
    assert found["status"] == "violation"


def test_dedicated_night_consent_block_satisfies_c5_04():
    night = make_block(["[선택] 야간 광고성 정보 수신 동의", "21시~익일 8시 광고 수신에 동의합니다."], checked=False, index=1)
    _, found = judge(["[선택] 광고성 정보 수신 동의", "광고성 정보를 문자로 발송합니다.", NIGHT], "C5-04", extra=[night])
    assert found["status"] == "conforming"  # R2-c Q6: 야간 별도 동의 있음 → 적합


# ---- 엔진 실행 예시 회귀(docs/reviews/R2b_batch3_국외이전_아동_야간.md) ------------------------------------

def test_example_overseas():
    # (가) 결합 라벨 표: 미흡(과대) → 적합
    assert judge(["[선택] 개인정보 국외 이전 동의", *LAW_LABELS], "C6-01")[1]["status"] == "conforming"
    # (나) 이전 거부 문장: '동의 거부권' 누락 미흡 → 거부 문장 인정(연락처만 빠짐)
    reason = judge(["[선택] 개인정보 국외 이전 동의", *SPLIT, REFUSAL_SENTENCE], "C6-01")[1]["reason"]
    assert "동의 거부권" not in reason and REFUSAL not in reason
    # (다) A형 위탁·보관 안내, 거부 문장 없음 → B3-02 미흡(제5호)
    findings = rule_engine.evaluate([make_block(NOTICE)])
    assert finding(findings, "B3-02")["status"] == "deficient" and REFUSAL in finding(findings, "B3-02")["reason"]
    # (라) 같은 안내 + 거부 방법·효과 → B3-02 적합, CMN-01-02 미흡 아님(모순 해소)
    findings = rule_engine.evaluate([make_block([*NOTICE, OPT_OUT])])
    assert finding(findings, "B3-02")["status"] == "conforming" and finding(findings, "CMN-01-02")["status"] == "needs_review"


def test_example_child():
    # (가) [필수] 회원 관리 동의 + 아동 가입 불가 → B4-01 해당없음 + 질의, CMN-01-01 미흡은 그대로
    block = make_block(["[필수] 개인정보 수집·이용 동의", "수집 목적: 회원 관리", "수집 항목: 이름", "보유 및 이용 기간: 회원 탈퇴 시까지", EXCLUSIONS[0]], checked=False)
    findings = rule_engine.evaluate([block])
    assert finding(findings, "B4-01")["status"] == "not_applicable" and Q4 in finding(findings, "B4-01")["audit_questions"]
    assert finding(findings, "CMN-01-01")["status"] == "deficient"
    # (나) 프로젝트 age_group=includes_under_14: 법정대리인 언급이 없는 B·C형 블록은 미흡(정의상, 변경 없음)
    mandatory = case_router.route(make_block(["[필수] 개인정보 수집·이용 동의", "수집 목적: 고객 선호도 분석"], checked=False), {"age_group": "includes_under_14"})
    optional = case_router.route(make_block(["[선택] 개인정보 수집·이용 동의", "수집 목적: 고객 선호도 분석"], checked=False, index=1), {"age_group": "includes_under_14"})
    findings = rule_engine.evaluate([mandatory, optional])
    assert finding(findings, "B4-01", mandatory.id)["status"] == "deficient" and finding(findings, "C7-01", optional.id)["status"] == "deficient"
    # (다) 제목 '만 14세 이상입니다'는 평가에서 빠짐
    age = make_block(["만 14세 이상입니다"], checked=False)
    assert age.skip_reason and finding(rule_engine.evaluate([age]), "B4-01")["status"] == "not_applicable"


def test_example_guardian_excess():
    for line in ("법정대리인 정보: 성명, 휴대전화번호, 주소", "법정대리인 동의를 받은 후 아동의 배송지 주소를 수집합니다"):  # (가)(나) 미흡 → 확인필요
        found = judge(["[선택] 법정대리인 동의", line], "C7-02")[1]
        assert found["status"] == "needs_review" and Q6 in found["audit_questions"], line
    found = judge(["[선택] 법정대리인 동의", "법정대리인 성명, 이메일 주소를 수집합니다"], "C7-02")[1]  # (다) 패턴 오탐 제거
    assert Q6 not in found["audit_questions"]


def test_example_night():
    sms = ["[선택] 광고성 정보 수신 동의(SMS)", "광고성 정보를 문자로 발송합니다."]
    assert judge([*sms, *FULL, NIGHT], "C5-04")[1]["status"] == "violation"  # (가) R2-c Q6: 위반
    assert judge([*sms, NIGHT], "C5-04")[1]["status"] == "needs_review"  # 제목과 한두 줄뿐(목록 항목): 상세를 볼 수 없어 위반을 내지 않음(R2-c 게이트)
    assert judge(["[선택] 광고성 정보 수신 동의(전자우편)", "광고성 정보를 전자우편으로 발송합니다.", NIGHT], "C5-04")[1]["status"] == "not_applicable"  # (나)
    assert judge([*sms, "회사는 야간(21시~익일 08시)에는 광고성 정보를 발송하지 않습니다."], "C5-04")[1]["status"] == "not_applicable"  # (다)
    assert judge([*sms, "고객센터 운영: 평일 오전 8시~오후 6시"], "C5-04")[1]["status"] == "not_applicable"  # (라) R2-c Q6
    # (마) 체크박스 2개(야간 라벨 없음) + 야간 문구 → 위반. 2026-12-06 사용자 결정: 배치 3 Q9 통과 조건 (a) → (c) — 컨트롤 개수가 아니라
    # 야간 라벨이 붙은 컨트롤 또는 야간 전용 동의 블록이 있어야 별도 동의다. 근거: R2-c Q6(2026-11-22) 등급 상향(미흡 → 위반)으로 잘못된 통과의 대가가
    # 커짐, 정보통신망법 제50조제3항(야간 전송 별도의 사전 동의), 외부 감사 ENG-F03. 적합 유지 반례는 tests/test_consent_units.py(CONSENT-UNITS 야간).
    # 위반은 R2-c 게이트를 따른다: 제목과 한두 줄뿐인 목록 항목은 확인필요 상한, 상세가 보이는 동의는 위반.
    for lines, expected in (([*sms[:1], "광고성 정보를 문자, 전자우편으로 발송합니다.", NIGHT], "needs_review"),
                            ([*sms[:1], "광고성 정보를 문자, 전자우편으로 발송합니다.", *FULL, NIGHT], "violation")):
        block = make_block(lines, checked=False)
        block.controls.append({**block.controls[0], "id": "b0-c1", "bbox": [40.0, 90.0, 70.0, 120.0], "vy1": 90.0, "vy2": 120.0})
        assert finding(rule_engine.evaluate([block]), "C5-04")["status"] == expected  # 야간 라벨 컨트롤·전용 블록 없음(2개 컨트롤이어도)


# ---- 양호 HTML ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("case_id", ["B-3", "C-6"])
def test_overseas_html_has_contact_and_refusal_fields_as_placeholders(case_id):
    keys = [field["key"] for field in html_remediator.field_plan(case_id)]
    assert "overseas_contact" in keys and "overseas_refusal" in keys
    result = html_remediator.render(case_id, {}, {"recipient": "Example Inc.", "overseas_country": "미국"})
    assert "[입력 필요: 이전받는 자의 연락처(법인인 경우)]" in result["html"]
    assert "[입력 필요: 이전을 거부하는 방법, 절차 및 거부의 효과]" in result["html"]
    assert {"overseas_contact", "overseas_refusal"} <= set(result["placeholders"])
    filled = html_remediator.render(case_id, {"overseas_contact": "privacy@example.com", "overseas_refusal": "고객센터로 요청"}, {})
    assert "privacy@example.com" in filled["html"] and "overseas_contact" not in filled["placeholders"]


# ---- 합성 화면(나눔고딕) → 레이아웃 → 파이프라인 ---------------------------------------------------------

def _screen_findings(rows, checkbox=True, size=20):
    """rows: 문자열(한 줄) 또는 (라벨, 값) 쌍(라벨 열 표)."""
    s = Screen(height=1200)
    for index, row in enumerate(rows):
        if isinstance(row, tuple):
            s.text(row[0], size=size, advance=False)
            s.text(row[1], x=430, size=size)
        else:
            s.text(row, size=size, bold=index == 0)
    if checkbox:
        s.labelled_checkbox("unchecked", "위 내용에 동의합니다.", size=size)
    image = s.array()
    regions, separators = layout.extract_page(image, [OcrLine(text, bbox, 0.99) for text, bbox in s.lines], "asset-0", 0)
    regions = layout.apply_virtual_coordinates([regions], [(0.0, 0.0)])
    blocks = layout.build_blocks(regions, separators, image.shape[0])
    layout.apply_emphasis(regions, blocks)
    for index, region in enumerate(regions):
        region["id"] = f"r{index}"
    definitions = []
    for block in blocks:
        for region in block["regions"]:
            region["consent_block_id"] = f"b{block['index']}"
        definitions.append({"id": f"b{block['index']}", "index": block["index"], "header_region_id": block["header"]["id"], "is_master": block["is_master"]})
    clean = [{key: value for key, value in region.items() if not key.startswith("_")} for region in regions]
    for region in clean:
        region.setdefault("consent_block_id", None)
        region.setdefault("corrected", False)
    _, _, findings = pipeline.assess(clean, definitions, [], {"document_type": "auto"}, image.shape[0])
    assert len(definitions) == 1, [d["header_region_id"] for d in definitions]
    return {f["rule_id"]: f for f in findings if f["consent_block_id"] == "b0"}


LAW_TABLE = [
    "[선택] 개인정보 국외 이전 동의",
    ("이전되는 개인정보 항목", "이름, 이메일"),
    ("이전되는 국가, 시기 및 방법", "미국, 가입 시 네트워크 전송"),
    ("이전받는 자의 명칭과 연락처", "Example Inc."),
    ("이전받는 자의 이용목적 및 보유·이용 기간", "데이터 보관, 탈퇴 시까지"),
    ("이전을 거부하는 방법, 절차 및 거부의 효과", "고객센터로 요청, 거부 시 해외 배송 불가"),
]


def test_synthetic_screen_overseas_law_label_table_end_to_end():
    findings = _screen_findings(LAW_TABLE)
    assert findings["C6-01"]["status"] == "conforming", findings["C6-01"]["reason"]
    missing = _screen_findings([*LAW_TABLE[:5], ("거부 시 불이익", "없음")])
    assert missing["C6-01"]["status"] == "deficient" and REFUSAL in missing["C6-01"]["reason"]


def test_synthetic_screen_night_and_child_end_to_end():
    ad = ["[선택] 광고성 정보 수신 동의", "광고성 정보를 문자로 발송합니다.", "만 14세 미만은 가입할 수 없습니다."]
    findings = _screen_findings([*ad, "야간(21시~08시)에도 발송될 수 있습니다."])
    assert findings["C5-04"]["status"] in ("violation", "needs_review")  # R2-c Q6: 위반(상세가 보이면) — 합성 화면은 제목과 몇 줄이라 목록 항목 상한이 걸릴 수 있음
    negated = _screen_findings([*ad, "야간에는 광고성 정보를 발송하지 않습니다.", "고객센터 운영: 평일 오전 8시~오후 6시"])
    assert negated["C5-04"]["status"] == "not_applicable" and Q8 not in negated["C5-04"]["audit_questions"]
    assert negated["C7-01"]["status"] == "not_applicable" and Q4 in negated["C7-01"]["audit_questions"]
