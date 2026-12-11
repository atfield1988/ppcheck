"""외부 감사 C' 묶음 중 카탈로그·데이터 항목(처리안 04 10절 8단계; 2026-12-07 사용자 결정 ③⑦과 처리안). OCR 없음.

원리(유형 ID):
- CAT-N2N4(S4-04·S4-07, 결정 ③): 8차 안내서 신설 사항은 질의로만 — SPAM-OUT-03(철회 때 구분하지 않았던 유형을 따로 고르게 하지 않음, 22쪽·Q&A 04-05),
  A8-02(일괄 동의면 매체별 확인·일괄 유지·철회, 28쪽).
- CAT-IMPL-MATCH(CMN-F08): 카탈로그 automation_level·조건 문구는 실제 구현(캡처 픽셀 + capture_state)과 맞아야 한다 — 'dom'·'checked/defaultChecked' 아님.
- CAT-LAW-WORDING(CS-F07·S3-19·S3-17·S4-15): 질의·조건 문구는 법문 범위대로 — 제50조의5 '용도와 삭제방법', 제28조의8제2항 5개 호, 대체수단은 권고(법정 의무는
  주민등록번호뿐, 법 제24조의2제3항).
- CAT-CLASS(S3-14·S3-09): rule_class 는 근거 성격과 맞게 — A7-04 는 안내서 기준(법령 근거 확인 전) guidance, A4-02 는 법 제22조제3항 + 내부 강화 공개기준.
- CAT-MANUAL(S3-15·S4-14·MD-F03, 결정 ⑦): 점검이 없는 partial 규칙(A9-01·C8-02)은 manual. manual 규칙은 rule_checks 에 정의하지 않는다.
- CAT-BASELINE(S5-07): legal_baseline 에 표준 개인정보 보호지침·「개인정보 처리 방법에 관한 고시」·ISMS-P 인증기준 판을 적는다.
"""
from __future__ import annotations

from app import config


def rule(rule_id):
    return next(item for item in config.catalog_rules() if item["rule_id"] == rule_id)


def text(value):
    return " ".join(value) if isinstance(value, list) else str(value or "")


def test_CAT_N2N4_questions():
    assert "Q&A 04-05" in text(rule("SPAM-OUT-03")["audit_questions"]) and "개별적으로 선택" in text(rule("SPAM-OUT-03")["audit_questions"])
    assert "일괄" in text(rule("A8-02")["audit_questions"]) and "28쪽" in text(rule("A8-02")["audit_questions"])


def test_CAT_IMPL_MATCH_cmn_05_02():
    found = rule("CMN-05-02")
    assert found["automation_level"] == "partial"
    joined = text(found["pass_conditions"]) + text(found["violation_conditions"])
    assert "DOM" not in joined and "defaultChecked" not in joined and "capture_state" in joined


def test_CAT_LAW_WORDING():
    assert "주요 기능" not in text(rule("C8-01")["audit_questions"]) and "용도와 삭제 방법" in text(rule("C8-01")["audit_questions"])
    assert "7개" not in text(rule("B3-02")["violation_conditions"]) and "5개 호" in text(rule("B3-02")["violation_conditions"])
    assert "7대" not in text(rule("B3-02")["audit_questions"]) and "①" in text(rule("B3-02")["audit_questions"])
    # 기대값 변경(2026-12-11, 재감사 S3-17 ② — 2026-12-08 결정 ①): B1-01 의 '(권고)' 대체수단 항목은 위반 조건 배열 밖(확인필요 조건)으로 옮겼다(tests/test_reaudit_catalog.py).
    assert "제24조의2제3항" in text(rule("B1-01")["uncertain_conditions"]) and "제24조의2제3항" in text(rule("C2-02")["audit_questions"])


def test_CAT_CLASS():
    assert rule("A7-04")["rule_class"] == "guidance"
    assert rule("A4-02")["rule_class"] == "guidance_and_legal_obligation"


def test_CAT_MANUAL_a9_c8():
    assert rule("A9-01")["automation_level"] == "manual" and rule("C8-02")["automation_level"] == "manual"
    checks = config.patterns()["rule_checks"]
    assert "A9-01" not in checks and "C8-02" not in checks
    manual = [item for item in config.catalog_rules() if item["automation_level"] == "manual"]
    assert all(item["rule_id"] not in checks for item in manual)


def test_CAT_BASELINE():
    names = " ".join(item["name"] for item in config.catalog()["legal_baseline"])
    assert "표준 개인정보 보호지침" in names and "개인정보 처리 방법에 관한 고시" in names and "ISMS-P" in names
