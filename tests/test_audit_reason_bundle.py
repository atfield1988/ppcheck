"""외부 감사 사유 문구 묶음(2026-12-07 사용자 지시, 결정 2026-12-06 — 판단 자료 05·처리안 04 8절). 판정 상태는 바꾸지 않는 것이 원칙이고,
상태가 바뀌는 것은 S2-10(A형 포괄 목적·포괄 보유기간 → 확인필요)·S2-06(필수+마케팅의 '정당한 고지' 적합 → 기본 확인필요)·S2-12(C-5 가 보는 블록의
CMN-05-03 마케팅 섞임 → 메모)·S3-21/S4-13(법인 여부 불명 → 연락처 확인필요)뿐이다.

- S2-05 PASS-SINGLE-UNIT: CMN-05-03 적합인데 구분할 처리 행위가 하나이고 민감·고유식별 항목이 없으면 사유 '구분해 받아야 할 동의 사항이 하나라 묶음 문제 없음'.
- S2-04 PASS-SIZE-ONLY: CMN-03-02 적합 사유는 비교한 것만 말한다 — 중요 내용이 없으면 '비교할 중요 내용이 없어 글자 크기 비교를 하지 않음', 있으면
  '중요 내용 글자 크기만 확인'. 둘 다 '대비·배치는 점검하지 않음'.
- S2-11 REFUSAL-DUP-MEMO: 거부권 누락을 Case 규칙(C1-01·B2-01 등)도 지적하면 CMN-02-02 사유에 그 사실을 메모(상태 그대로).
- S2-10 NOTICE-VAGUE-REVIEW: A형 안내문의 포괄 목적·포괄 보유기간은 확인필요(권고), 근거 '검수 기준(파기 시점 특정)'. 기간만 등은 미흡 그대로(수용한 한계).
- S2-06 B-OK-MARKETING: 필수 동의에 마케팅 영역·마케팅 목적이 있으면 '거부 시 이용 불가 = 정당한 고지' 적합을 내지 않는다(메모 + 기본 확인필요).
- S2-12 MM-C5-MEMO: 같은 블록을 C-5 Case 가 보면 CMN-05-03 의 필수 동의 속 마케팅은 메모 'C5-08에서 판정'. C-5 가 없으면 미흡 + 법 제22조제1항제7호.
- S3-21·S4-13 CONTACT-CORP-ONLY: 국외 이전 제3호 연락처는 이전받는 자가 법인일 때만 요구한다(법 제28조의8제2항제3호 괄호). 법인 표지가 없으면 확인필요.
- S3-18 LABEL-CLARITY: B2-01·C3-01 라벨 미흡은 유지하되 사유를 '명확성 권고(검수 기준)'로(제17조제2항제4호는 라벨 문구를 정하지 않음).
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_rule_and_html import make_block

REFUSAL_C = "동의를 거부할 권리가 있으며 거부해도 회원가입이 가능합니다."


def _find(lines, rule_id, controls=True):
    block = make_block(lines, checked=False) if controls else make_block(lines)
    found = [f for f in rule_engine.evaluate([block]) if f["rule_id"] == rule_id and f["consent_block_id"] == block.id]
    assert found, (rule_id, block.type, block.case_ids)
    return found[0]


# S2-05 -----------------------------------------------------------------------------------------------------------
SINGLE = {
    "general_c": ["[선택] 개인정보 수집·이용 동의", "수집 목적: 신규 강좌 안내", "수집 항목: 이름, 휴대전화번호", "보유 기간: 동의 철회 시까지", REFUSAL_C],
    "third_c": ["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 하늘항공 주식회사(02-123-4567)", "제공 목적: 마일리지 적립", "제공 항목: 이름, 회원번호", "제공받는 자의 보유·이용 기간: 제공일로부터 1년", REFUSAL_C],
    "marketing_c": ["[선택] 광고성 정보 수신 동의", "문자로 할인 소식을 보내드립니다.", "수신 동의 철회는 080-123-4567(무료)로 하실 수 있습니다.", REFUSAL_C],
}


@pytest.mark.parametrize("variant", sorted(SINGLE))
def test_PASS_SINGLE_UNIT_cmn_05_03_reason(variant):
    f = _find(SINGLE[variant], "CMN-05-03")
    assert f["status"] == "conforming" and "구분해 받아야 할 동의 사항이 하나" in f["reason"], f["reason"]


def test_PASS_SINGLE_UNIT_counterexample_sensitive_title_keeps_default():
    f = _find(["[필수] 민감정보 수집·이용 동의", "수집 목적: 체험 프로그램 안전 관리", "수집 항목: 건강상태(병력)", "보유 기간: 프로그램 종료 후 1개월", "동의를 거부할 권리가 있으며, 거부 시 프로그램 참여가 제한됩니다."], "CMN-05-03")
    assert "구분해 받아야 할 동의 사항이 하나" not in f["reason"], f["reason"]


# S2-04 -----------------------------------------------------------------------------------------------------------
NO_IMPORTANT = {
    "purpose_items": ["[선택] 개인정보 수집·이용 동의", "수집 목적: 신규 강좌 안내", "수집 항목: 이름, 휴대전화번호", REFUSAL_C],
    "notice": ["개인정보 수집·이용 안내", "수집 목적: 주문 상품 배송", "수집 항목: 이름, 주소", "법적 근거: 개인정보 보호법 제15조제1항제4호"],
    "survey": ["[선택] 설문 참여 개인정보 수집 동의", "목적: 만족도 설문 결과 분석", "항목: 연령대, 성별", REFUSAL_C],
}


@pytest.mark.parametrize("variant", sorted(NO_IMPORTANT))
def test_PASS_SIZE_ONLY_nothing_to_compare(variant):
    f = _find(NO_IMPORTANT[variant], "CMN-03-02", controls=variant != "notice")
    assert f["status"] == "conforming" and "비교할 중요 내용" in f["reason"] and "대비·배치" in f["reason"], f["reason"]


WITH_IMPORTANT = {
    "retention": SINGLE["general_c"],
    "recipient": SINGLE["third_c"],
    "marketing_retention": ["[선택] 광고성 정보 수신 동의", "문자로 할인 소식을 보내드립니다.", "보유 기간: 동의 철회 시까지", "수신 동의 철회는 080-123-4567(무료)로 하실 수 있습니다.", REFUSAL_C],
}


@pytest.mark.parametrize("variant", sorted(WITH_IMPORTANT))
def test_PASS_SIZE_ONLY_size_compared(variant):
    f = _find(WITH_IMPORTANT[variant], "CMN-03-02")
    assert f["status"] == "conforming" and "글자 크기만 확인" in f["reason"] and "대비·배치" in f["reason"], f["reason"]


# S2-11 -----------------------------------------------------------------------------------------------------------
NO_REFUSAL = {
    "general_c": (["[선택] 개인정보 수집·이용 동의", "수집 목적: 신규 강좌 안내", "수집 항목: 이름, 휴대전화번호", "보유 기간: 동의 철회 시까지"], "C1-01"),
    "third_b": (["[필수] 개인정보 제3자 제공 동의", "제공받는 자: 든든손해보험(주)", "제공 목적: 여행자 보험 가입", "제공 항목: 이름, 생년월일", "제공받는 자의 보유·이용 기간: 보험 계약 종료 시까지"], "B2-01"),
    "third_c": (["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 바다호텔(051-123-4567)", "제공 목적: 객실 예약 확인", "제공 항목: 이름, 연락처", "제공받는 자의 보유·이용 기간: 숙박 종료 후 3개월"], "C3-01"),
}


@pytest.mark.parametrize("variant", sorted(NO_REFUSAL))
def test_REFUSAL_DUP_MEMO_case_rule_named(variant):
    lines, case_rule = NO_REFUSAL[variant]
    f = _find(lines, "CMN-02-02")
    assert f["status"] == "deficient" and "같은 누락" in f["reason"] and case_rule in f["reason"], f["reason"]


# S2-10 -----------------------------------------------------------------------------------------------------------
NOTICE = ["개인정보 수집·이용 안내", "수집 목적: 주문 상품 배송", "수집 항목: 이름, 연락처", "보유 기간: 회원 탈퇴 시까지", "법적 근거: 개인정보 보호법 제15조제1항제4호"]
VAGUE_A = {
    "purpose_etc": (1, "수집 목적: 회원 관리, 서비스 제공 등"),
    "retention_company": (3, "보유 기간: 회사가 정한 기간"),
    "retention_needed": (3, "보유 및 이용 기간: 필요한 기간까지 보관"),
}


@pytest.mark.parametrize("variant", sorted(VAGUE_A))
def test_NOTICE_VAGUE_REVIEW_type_a_vague_is_needs_review(variant):
    index, text = VAGUE_A[variant]
    lines = list(NOTICE)
    lines[index] = text
    f = _find(lines, "CMN-03-01", controls=False)
    assert f["status"] == "needs_review", (f["status"], f["reason"])
    assert "제17조제3항" not in f["reason"] and "검수 기준" in f["reason"], f["reason"]


def test_NOTICE_VAGUE_REVIEW_counterexample_consent_block_stays_deficient():
    f = _find(["[선택] 개인정보 수집·이용 동의", "수집 목적: 신규 강좌 안내", "수집 항목: 이름", "보유 기간: 회사가 정한 기간", REFUSAL_C], "CMN-03-01")
    assert f["status"] == "deficient", f["reason"]


def test_NOTICE_VAGUE_REVIEW_counterexample_period_only_stays_deficient():
    lines = list(NOTICE)
    lines[3] = "보유 기간: 3년"
    assert _find(lines, "CMN-03-01", controls=False)["status"] == "deficient"


# S2-06 -----------------------------------------------------------------------------------------------------------
MANDATORY_MARKETING = {
    "promotion": ["[필수] 개인정보 수집·이용 동의", "수집 목적: 회원 관리 및 신상품 홍보", "수집 항목: 이름, 휴대전화번호", "보유 기간: 회원 탈퇴 시까지", "동의를 거부할 권리가 있으며, 거부 시 회원가입이 제한됩니다."],
    "ad_send": ["[필수] 회원 정보 수집 동의", "이용 목적: 주문 처리 및 광고성 정보 발송", "항목: 이름, 이메일", "보유 기간: 회원 탈퇴 시까지", "위 동의를 거부할 수 있으나, 거부 시 상품 구매가 제한됩니다."],
    "marketing_word": ["[필수] 개인정보 수집 및 이용 동의", "목적: 멤버십 운영 및 마케팅 활용", "항목: 이름, 생년월일", "기간: 멤버십 해지 시까지", "동의를 거부할 권리가 있으나 거부하시면 멤버십 가입이 불가합니다."],
}


@pytest.mark.parametrize("variant", sorted(MANDATORY_MARKETING))
def test_B_OK_MARKETING_no_legitimate_notice_conforming(variant):
    f = _find(MANDATORY_MARKETING[variant], "CMN-02-02")
    assert f["status"] == "needs_review" and "정당한 고지" in f["reason"] and "마케팅" in f["reason"], (f["status"], f["reason"])


def test_B_OK_MARKETING_counterexample_plain_mandatory_conforming():
    f = _find(["[필수] 개인정보 수집·이용 동의", "수집 목적: 서비스 이용 통계 작성", "수집 항목: 이름, 휴대전화번호", "보유 기간: 수집일로부터 3개월", "동의를 거부할 권리가 있으며, 거부 시 상품 주문이 제한됩니다."], "CMN-02-02")
    assert f["status"] == "conforming", f["reason"]


# S2-12 -----------------------------------------------------------------------------------------------------------
C5_BLOCKS = {
    "ad_send": MANDATORY_MARKETING["ad_send"],
    "marketing_word": MANDATORY_MARKETING["marketing_word"],
    "promo_sms": ["[필수] 서비스 이용 동의", "수집 목적: 예약 확인 및 할인 이벤트 홍보 문자 발송", "수집 항목: 이름, 휴대전화번호", "보유 기간: 회원 탈퇴 시까지", "동의를 거부할 권리가 있으며, 거부 시 예약이 제한됩니다."],
}


@pytest.mark.parametrize("variant", sorted(C5_BLOCKS))
def test_MM_C5_MEMO_cmn_05_03_defers_to_c5_08(variant):
    block = make_block(C5_BLOCKS[variant], checked=False)
    assert "C-5" in block.case_ids, block.case_ids
    f = _find(C5_BLOCKS[variant], "CMN-05-03")
    assert f["status"] != "deficient" or "C5-08" not in f["reason"], f["reason"]
    assert "C5-08에서 판정" in f["reason"], (f["status"], f["reason"])


def test_MM_C5_MEMO_without_c5_cites_law():
    f = _find(["[필수] 개인정보 수집·이용 동의", "수집 목적: 주문 처리 및 맞춤형 광고 제공", "수집 항목: 이름, 휴대전화번호", "보유 기간: 회원 탈퇴 시까지", "동의를 거부할 권리가 있으며, 거부 시 상품 주문이 제한됩니다."], "CMN-05-03")
    assert f["status"] == "deficient" and "법 제22조제1항제7호" in f["reason"], f["reason"]


# S3-21·S4-13 -----------------------------------------------------------------------------------------------------
OVERSEAS = ["[선택] 개인정보 국외 이전 동의", "이전되는 개인정보 항목: 이름, 이메일", "이전되는 국가: 미국", "이전 시기 및 방법: 가입 시 네트워크 전송", None,
            "이전받는 자의 이용목적: 고객 상담", "이전받는 자의 보유·이용 기간: 회원 탈퇴 시까지", "국외 이전을 거부하실 수 있으며, 거부 시 해외 상담 서비스 이용이 제한됩니다. 거부하시려면 고객센터로 요청하세요."]
NO_CORP_MARK = {"plain_name": "이전받는 자: 하늘상담센터", "english_name": "이전받는 자: Sky Support", "person": "이전받는 자: 홍길동(현지 상담원)"}
CORP_MARK = {"jusik": "이전받는 자: 하늘상담 주식회사", "inc": "이전받는 자: Sky Support Inc.", "ltd": "이전받는 자: Blue Ocean Ltd"}


def _overseas(recipient):
    lines = list(OVERSEAS)
    lines[4] = recipient
    return _find(lines, "C6-01")


@pytest.mark.parametrize("variant", sorted(NO_CORP_MARK))
def test_CONTACT_CORP_ONLY_unknown_corp_is_needs_review(variant):
    f = _overseas(NO_CORP_MARK[variant])
    assert f["status"] == "needs_review" and "법인" in f["reason"], (f["status"], f["reason"])


@pytest.mark.parametrize("variant", sorted(CORP_MARK))
def test_CONTACT_CORP_ONLY_corporation_without_contact_is_deficient(variant):
    f = _overseas(CORP_MARK[variant])
    assert f["status"] == "deficient" and "연락처" in f["reason"], (f["status"], f["reason"])


# S3-18 -----------------------------------------------------------------------------------------------------------
LABELS = {
    "c_retention": ("[선택] 개인정보 제3자 제공 동의", "보유 및 이용 기간: 제공일로부터 1년", "C3-01"),
    "b_retention": ("[필수] 개인정보 제3자 제공 동의", "보유 기간: 보험 계약 종료 시까지", "B2-01"),
    "c_period": ("[선택] 제휴사 개인정보 제공 동의", "이용 기간: 제휴 종료 시까지", "C3-01"),
}


@pytest.mark.parametrize("variant", sorted(LABELS))
def test_LABEL_CLARITY_reason_is_recommendation(variant):
    title, retention, rule_id = LABELS[variant]
    f = _find([title, "제공받는 자: 하늘항공 주식회사(02-123-4567)", "제공 목적: 마일리지 적립", "제공 항목: 이름, 회원번호", retention, REFUSAL_C], rule_id)
    assert f["status"] == "deficient" and "명확성 권고(검수 기준)" in f["reason"], f["reason"]
