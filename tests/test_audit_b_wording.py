"""외부 감사 B 묶음(문구·인용·표시, 처리안 04 10절 7단계 중 1.0.69 에 들어가지 않은 것; 2026-12-07 사용자 지시). 판정은 바꾸지 않는다. OCR 없음.
문구는 감사 재현 입력·실제 캡처 문구와 겹치지 않게 지었다.

원리(유형 ID):
- CONTRACT-NEED(S2-15): 계약 이행 근거는 현행 법 제15조제1항제4호 문언대로 '필요한'(2023.3.14 개정 전 '불가피하게 필요한'). 법령상 의무(제2호)는 '불가피한'.
- LAWMISSING-ADVICE(S2-17): 동의 블록의 '법령 언급뿐' 보유기간 사유는 법률명·기간·기산점을 요구하는 검수 기준이라 권고 문체.
- BASIS-COLUMN(S2-18): 보고서 '법적 근거' 칸은 사유 끝 인용이 점검 기준·검수 기준이면 그 원문 전체를 쓴다(조문만 뽑아 법정 근거처럼 보이지 않게).
- OVER-EMPHASIS-ADVICE(S2-19·CMN-F07): 과잉 강조는 법문에 금지 문언이 없는 취지 기준이라 권고 문체.
- DUTY-WORDING(S4-16·C-4-002): 위반·미흡 사유는 의무 문장 + 조문으로 쓰고 '권고합니다'로 끝내지 않는다.
- SMALLTEXT-CITE(S2-21): 작은 글씨(CMN-03-02) 사유의 근거는 B·C형 '법 제22조제2항·고시 제4조 취지(가독성)', A형 '점검 기준(가독성 휴리스틱)'.
- NA-REASON-STAGE(S2-25): 해당없음 사유는 대상 블록을 마지막으로 비운 단계의 것(유형에서 빠졌는데 '제3자 제공 블록에는 적용하지 않음'으로 쓰지 않음).
- GENERAL-ONLY-REFUSAL(S2-26·CMN-F04): C형 일반 수집·이용 블록의 불이익 한정 여부는 범주 어휘로 판별하지 않는다는 사실을 사유에 쓴다(판정 그대로).
- TRANSFER-NOT-CONSIGN(S3-03): 영업양도·합병 통지 블록에는 처리위탁 공개 법리(A6-02)를 쓰지 않는다.
- RRN-CITE(CMN-F02): 주민등록번호만 있는 블록의 법령상 의무 처리 인용은 법 제24조의2제1항제1호(privacy-lawyer 대조 2026-12-07).
"""
from __future__ import annotations

import pytest

from app.services import report, rule_engine
from test_rule_and_html import make_block


def by_rule(lines, checked=..., features=None):
    block = make_block(lines, checked, features=features) if checked is not ... else make_block(lines, features=features)
    findings = rule_engine.evaluate([block])
    return block, {f["rule_id"]: f for f in findings if f["consent_block_id"] in (block.id, None)}


REFUSE = "동의를 거부할 수 있으며 거부 시 서비스 이용이 제한됩니다."


# ---- CONTRACT-NEED (S2-15) ---------------------------------------------------------------------------------
@pytest.mark.parametrize("purpose", ["수강 계약 이행 및 교재 발송", "렌털 계약의 체결을 위한 설치 일정 협의", "회원 가입 의사 확인 및 회원 관리"])
def test_CONTRACT_NEED_contract_split_uses_need(purpose):
    _, rules = by_rule(["[필수] 개인정보 수집·이용 동의", f"수집 목적: {purpose}", "수집 항목: 이름, 연락처", "보유 기간: 계약 종료 후 1년", REFUSE], checked=False)
    reason = rules["CMN-01-01"]["reason"]
    assert rules["CMN-01-01"]["status"] == "deficient" and "계약 이행에 필요하지 않은" in reason and "불가피하지 않은" not in reason, reason


def test_CONTRACT_NEED_counterexample_legal_duty_keeps_unavoidable():
    _, rules = by_rule(["[필수] 개인정보 수집·이용 동의", "수집 목적: 관계 법령에 따른 영수증 발급 의무 이행", "수집 항목: 이름, 연락처", "보유 기간: 발급일로부터 5년", REFUSE], checked=False)
    assert "법령상 의무 이행에 불가피하지 않은" in rules["CMN-01-01"]["reason"]


# ---- LAWMISSING-ADVICE (S2-17) -----------------------------------------------------------------------------
@pytest.mark.parametrize("retention", ["보유 기간: 관계 법령에 따라 보관", "보유 기간: 법령에서 정한 기간 동안 보관", "보유 기간: 관련 법령에 따른 보존기간"])
def test_LAWMISSING_ADVICE_consent_block_is_advice(retention):
    _, rules = by_rule(["[선택] 사은품 배송 개인정보 수집·이용 동의", "수집 목적: 사은품 배송", "수집 항목: 이름, 주소", retention, REFUSE], checked=False)
    reason = rules["CMN-03-01"]["reason"]
    assert rules["CMN-03-01"]["status"] == "deficient" and "기산점을 함께 적을 것을 권고합니다" in reason and "기산점을 적어야 합니다" not in reason, reason


# ---- BASIS-COLUMN (S2-18) ----------------------------------------------------------------------------------
@pytest.mark.parametrize("reason, expected", [
    ("보유기간이 불명확합니다 — 기간만 적혀 있습니다. (근거: 점검 기준(권고) — 법 제22조제3항은 항목과 처리의 법적 근거만 요구하며, 보유 기간은 개인정보 처리방침 기재 사항(법 제30조제1항제2호))",
     "점검 기준(권고) — 법 제22조제3항은 항목과 처리의 법적 근거만 요구하며, 보유 기간은 개인정보 처리방침 기재 사항(법 제30조제1항제2호)"),
    ("보유기간이 불명확합니다 — 기간만 있습니다. (근거: 법 제15조제2항제3호·시행령 제17조제1항제2호(동의 내용은 구체적·명확해야 함), 보유·이용 기간은 시행령 제17조제3항의 중요한 내용, 검수 기준)",
     "법 제15조제2항제3호·시행령 제17조제1항제2호(동의 내용은 구체적·명확해야 함), 보유·이용 기간은 시행령 제17조제3항의 중요한 내용, 검수 기준"),
    ("보유기간 글씨가 작습니다. (근거: 점검 기준(가독성 휴리스틱))", "점검 기준(가독성 휴리스틱)"),
])
def test_BASIS_COLUMN_keeps_inspection_standard_tail(reason, expected):
    assert report.judgment_basis({"status": "deficient", "reason": reason, "legal_basis": "카탈로그"}) == expected


def test_BASIS_COLUMN_counterexample_plain_law_cite():
    found = report.judgment_basis({"status": "deficient", "reason": "제공받는 자가 없습니다. (근거: 법 제17조제2항제1호)", "legal_basis": "카탈로그"})
    assert found == "법 제17조제2항제1호"


# ---- OVER-EMPHASIS-ADVICE (S2-19·CMN-F07) ------------------------------------------------------------------
@pytest.mark.parametrize("rows", [{1: {"is_emphasized": True}, 3: {"is_emphasized": True}}, {2: {"is_emphasized": True}, 3: {"is_emphasized": True}},
                                  {1: {"is_emphasized": True}, 2: {"is_emphasized": True}, 3: {"is_emphasized": True}}], ids=["purpose", "items", "both"])
def test_OVER_EMPHASIS_ADVICE(rows):
    lines = ["[선택] 공방 체험 정보 수집·이용 동의", "수집 목적: 체험 일정 안내", "수집 항목: 이름, 연락처", "보유 및 이용 기간: 체험일로부터 3개월", REFUSE]
    block = make_block(lines, checked=False, features=rows)
    row = next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == "CMN-04-01")
    assert "강조 대상이 아닌" in row["reason"] and "권고합니다" in row["reason"] and "강조해야 합니다" not in row["reason"], row["reason"]


# ---- DUTY-WORDING (S4-16·C-4-002) --------------------------------------------------------------------------
DUTY = {
    "C5-08": (["[필수] 마케팅 정보 수신 동의", "할인 소식을 문자로 보내드립니다.", "보유 기간: 회원 탈퇴 시까지"], "법 제22조제5항"),
    "C7-01": (["[선택] 어린이 체험단 개인정보 수집·이용 동의", "만 14세 미만 아동도 신청할 수 있습니다.", "수집 항목: 아동 이름, 생년월일", "수집 목적: 체험단 선정", "보유 기간: 체험 종료 후 1개월"], "법 제22조의2제1항"),
    "C8-01": (["[선택] 광고 프로그램 설치 동의", "할인 알림 프로그램을 설치합니다.", "수집 항목: 기기 식별 정보", "수집 목적: 할인 알림 표시", "보유 기간: 프로그램 삭제 시까지"], "정보통신망법 제50조의5"),
    "C5-01": (["[선택] 마케팅 정보 활용 및 광고성 정보 수신 동의", "신상품 안내를 위해 이름과 연락처를 활용하고 문자로 광고를 보내드립니다.", "보유 기간: 동의 철회 시까지"], "Q&A 02-07"),
    "C5-04": (["[선택] 광고성 정보 수신 동의", "할인 소식을 문자로 보내드리며, 오후 9시 이후 야간에도 발송될 수 있습니다.", "보유 기간: 동의 철회 시까지"], "정보통신망법 제50조제3항"),
}


@pytest.mark.parametrize("rule_id", sorted(DUTY))
def test_DUTY_WORDING_violation_or_deficient_is_duty(rule_id):
    lines, cite = DUTY[rule_id]
    _, rules = by_rule(lines, checked=False)
    finding = rules[rule_id]
    assert finding["status"] in ("violation", "deficient"), (rule_id, finding["status"], finding["reason"])
    assert cite in finding["reason"] and not finding["reason"].rstrip().endswith("권고합니다."), finding["reason"]


# ---- SMALLTEXT-CITE (S2-21) --------------------------------------------------------------------------------
@pytest.mark.parametrize("lines, cite", [
    (["[안내] 개인정보 수집·이용 안내", "수집 목적: 물품 배송", "수집 항목: 이름, 주소", "보유 및 이용 기간: 거래 종료일로부터 5년", "법적 근거: 법 제15조제1항제4호"], "점검 기준(가독성 휴리스틱)"),
    (["[선택] 공방 체험 정보 수집·이용 동의", "수집 목적: 체험 일정 안내", "수집 항목: 이름, 연락처", "보유 및 이용 기간: 체험일로부터 3개월", REFUSE], "법 제22조제2항"),
    (["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 숲길여행 주식회사(02-555-0000)", "제공 목적: 숙소 예약", "제공 항목: 이름, 연락처", "제공받는 자의 보유·이용 기간: 예약 종료 후 1개월", REFUSE], "법 제22조제2항"),
], ids=["notice", "consent", "third_party"])
def test_SMALLTEXT_CITE(lines, cite):
    row = 3 if "보유 및 이용 기간" in lines[3] else 4
    checked = ... if lines[0].startswith("[안내]") else False
    block = make_block(lines, checked, features={row: {"font_scale_ratio": 0.7}}) if checked is not ... else make_block(lines, features={row: {"font_scale_ratio": 0.7}})
    finding = next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == "CMN-03-02")
    assert finding["status"] == "deficient" and cite in finding["reason"], finding["reason"]


# ---- NA-REASON-STAGE (S2-25) -------------------------------------------------------------------------------
@pytest.mark.parametrize("title", ["[선택] 이벤트 소식 개인정보 수집·이용 동의", "[선택] 설문 경품 배송 정보 수집 동의", "[선택] 강좌 추천 개인정보 수집·이용 동의"])
def test_NA_REASON_STAGE_type_filter_reason(title):
    _, rules = by_rule([title, "수집 목적: 안내", "수집 항목: 이름", "보유 기간: 동의 철회 시까지", REFUSE], checked=False)
    finding = rules["CMN-01-02"]
    assert finding["status"] == "not_applicable" and "제3자 제공 블록에는 적용하지 않음" not in finding["reason"] and "A/B형" in finding["reason"], finding["reason"]


# ---- GENERAL-ONLY-REFUSAL (S2-26·CMN-F04) ------------------------------------------------------------------
@pytest.mark.parametrize("refusal", ["동의를 거부할 권리가 있으며 거부 시 만족도 조사 참여가 제한됩니다.", "동의를 거부하실 수 있으며 거부하시면 맞춤 강좌 추천을 받으실 수 없습니다.",
                                     "동의를 거부할 수 있으나 거부 시 사은품 발송이 어렵습니다."])
def test_GENERAL_ONLY_REFUSAL_states_not_judged(refusal):
    _, rules = by_rule(["[선택] 개인정보 수집·이용 동의", "수집 목적: 고객 의견 조사", "수집 항목: 이름", "보유 및 이용 기간: 수집일로부터 1년", refusal], checked=False)
    finding = rules["CMN-02-02"]
    assert finding["status"] == "needs_review" and "판별하지 않습니다" in finding["reason"], finding["reason"]


# ---- TRANSFER-NOT-CONSIGN (S3-03) --------------------------------------------------------------------------
@pytest.mark.parametrize("lines", [
    ["영업양도에 따른 개인정보 이전 안내", "회사는 쇼핑몰 사업 부문을 양도함에 따라 회원 개인정보를 이전합니다.", "양수인: 주식회사 새벽마켓", "이전을 원하지 않으시면 회원탈퇴를 해 주시기 바랍니다."],
    ["합병에 따른 개인정보 이전 안내", "회사는 1월 1일자로 합병되어 회원 정보가 존속법인으로 이전됩니다.", "이전받는 자: 한결헬스 주식회사", "이전을 원치 않으시면 처리정지를 요청해 주세요."],
    ["[안내] 사업 양도에 따른 회원정보 이전", "회사는 영업양도에 따라 교육 사업의 회원 정보를 마루에듀(주)로 이전합니다.", "이전을 원하지 않으시는 회원님은 회원탈퇴를 하실 수 있습니다.", "감사합니다."],
], ids=["label", "merger", "sentence"])
def test_TRANSFER_NOT_CONSIGN(lines):
    _, rules = by_rule(lines)
    finding = rules["A6-02"]
    assert finding["status"] == "not_applicable" and "A6-04" in finding["reason"] and "법 제26조제2항, 영 제28조제2항" not in finding["reason"], finding["reason"]


def test_TRANSFER_NOT_CONSIGN_counterexample_consignment_notice():
    _, rules = by_rule(["개인정보 처리업무 위탁 안내", "회사는 원활한 출고를 위해 개인정보 처리업무를 위탁합니다.", "출고 대행 업체에 맡깁니다.", "문의는 고객센터로 해 주세요."])
    assert "A6-04" not in rules["A6-02"]["reason"]


# ---- RRN-CITE (CMN-F02) ------------------------------------------------------------------------------------
@pytest.mark.parametrize("purpose", ["소득세법에 따른 원천징수 등 법령상 의무 이행", "관계 법령에 따른 지급명세서 제출 의무 이행", "법령에 따른 의료기록 보존 의무 이행"])
def test_RRN_CITE_rrn_only_block(purpose):
    _, rules = by_rule(["[필수] 주민등록번호 수집·이용 동의", "수집 항목: 주민등록번호", f"수집 목적: {purpose}", "보유 기간: 지급 완료 후 5년", REFUSE], checked=False)
    reason = rules["CMN-01-01"]["reason"]
    assert rules["CMN-01-01"]["status"] == "deficient" and "제24조의2제1항제1호" in reason and "제23조제1항제2호" not in reason and "주민등록번호 처리" in reason, reason


def test_RRN_CITE_counterexample_mixed_types():
    _, rules = by_rule(["[필수] 고유식별정보 수집·이용 동의", "수집 항목: 여권번호, 주민등록번호", "수집 목적: 관계 법령에 따른 출입국 신고 의무 이행", "보유 기간: 신고 완료 후 1년", REFUSE], checked=False)
    reason = rules["CMN-01-01"]["reason"]
    assert "제24조제1항제2호" in reason and "제24조의2제1항제1호" in reason, reason
