"""R2-a 배치 6·7: 수동 확인(manual) 규칙의 질의·증빙·매핑(검수자 확정, 2026-11-21, docs/meetings/decisions.md 배치 6·7 Q1~Q7).

- Q1 (a): AI 특례 질의는 지금 넣고 "(2027.3.9. 시행)"을 표기한다. 대상은 C4-02·C4-03·B3-03 세 개뿐이다.
  날짜로 질의를 켜고 끄지 않는다(결정론 계약) — 질의 문구는 실행 날짜와 무관하게 늘 같다.
- Q2 (a): A3-01 에 회원가입 단계 대체가입수단 질의(법 제24조의2제3항) + 3.1.3-3 매핑 + 증빙.
- Q3 (a) C4-02 질의, Q4 (a) B2-02 제공 항목 최소성, Q5 (b) SPAM-OUT-03 질의만(3.1.7-4 추가 안 함),
  Q6 (a) B3-01 A형 3.3.4-2, Q7 (a) 나머지 질의·증빙 일괄.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

import import_isms_p_xlsx as importer
from app import config
from app.services import rule_engine

AI_MARK = "(제28조의15, 2027.3.9. 시행)"


def rules() -> dict[str, dict]:
    catalog = config.catalog()  # 규칙 구역 셋만 본다(isms_p_unmapped_rules 목록 항목도 rule_id 를 가진다)
    return {importer.rule_id_of(rule): rule for key in ("common_rules", "case_rules", "cross_cutting_rules") for rule in importer.iter_rules(catalog[key])}


def questions(rule_id: str) -> list[str]:
    return rule_engine.as_list(rules()[rule_id]["audit_questions"])


def test_ai_exception_question_only_on_three_rules_with_effective_date():
    with_ai = sorted(rule_id for rule_id, rule in rules().items() if any("제28조의12" in q for q in rule_engine.as_list(rule.get("audit_questions"))))
    assert with_ai == ["B3-03", "C4-02", "C4-03"]
    for rule_id, article in (("C4-02", "제18조"), ("C4-03", "제19조"), ("B3-03", "제28조의8(국외로 처리위탁하는 경우에 한정)")):
        ai = [q for q in questions(rule_id) if "제28조의12" in q]
        assert len(ai) == 1 and AI_MARK in ai[0] and f"의결 범위에서 {article} 적용이 제외되는지" in ai[0]


def test_a3_01_alternative_signup_question_mapping_and_evidence():
    rule = rules()["A3-01"]
    assert rule["isms_p_controls"] == ["3.1.3-1", "3.1.3-2", "3.1.3-3"]
    assert "회원가입 단계가 있다면 주민등록번호 없이 가입하는 방법을 제공하는가(법 제24조의2제3항)?" in questions("A3-01")
    assert any("보호위원회가 고시로 정하는 경우" in q for q in questions("A3-01"))  # ③ 제1항제3호 원문대로
    assert "주민등록번호 없이 가입하는 경로의 화면" in rule["evidence_required"]
    assert "3.1.3-3" not in {item["code"] for item in config.catalog()["isms_p_unchecked"]}


def test_c4_02_question_covers_private_exception_scope_and_safeguards():
    first = questions("C4-02")[0]
    for text in ("제10호(공중위생 등 긴급)", "공공기관이면 제5호~제9호", "부당하게 침해할 우려", "(제5항)"):
        assert text in first, text


def test_b2_02_minimum_items_question_keeps_3_3_1_4():
    rule = rules()["B2-02"]
    assert rule["isms_p_controls"] == ["3.3.1-1", "3.3.1-4"]
    assert "제공 항목이 제공 목적에 필요한 최소한인가?" in questions("B2-02") and "제공 항목(필드) 목록" in rule["evidence_required"]


def test_spam_out_03_question_follows_article_50_5_without_3_1_7_4():
    rule = rules()["SPAM-OUT-03"]
    assert rule["isms_p_controls"] == ["3.1.7-3"]
    (only,) = questions("SPAM-OUT-03")
    assert all(mark in only for mark in "①②③④⑤") and "(원링 등은 예시)" in only and "제6항" in only
    assert "수신거부 수단이 무료임을 확인하는 자료" in rule["evidence_required"]


@pytest.mark.parametrize("block_type, expected", [("A", ["3.3.4-2"]), ("B", ["3.3.4-1"]), ("C", ["3.3.4-1"])])
def test_b3_01_type_a_notice_maps_to_3_3_4_2(block_type, expected):
    view = SimpleNamespace(areas=["overseas"], type=block_type, info_types=[])
    assert rule_engine.controls_for(rules()["B3-01"], view) == expected
    assert rule_engine.controls_for(rules()["B3-01"], None) == ["3.3.4-1"]  # 블록 없는 finding 은 기본 코드


def test_batch_7_wording_fixes():
    assert questions("CMN-01-03") == ["수집 항목이 처리 목적에 필요한 최소한인가(법 제16조제1항)?", "동의 없이 처리하는 항목은 그 근거를 입증할 자료가 있는가(법 제22조제3항 후단 입증책임)?"]
    assert "비동의 처리 근거 검토서" in rules()["CMN-01-03"]["evidence_required"] and "법적 검토서" not in rules()["CMN-01-03"]["evidence_required"]
    a6_03 = " ".join(questions("A6-03"))
    assert "30일 이상 게재" in a6_03 and "시행령 제28조제5항" in a6_03 and "법 제26조제3항 후단" in a6_03 and "고지 문안" in rules()["A6-03"]["evidence_required"]
    a7_03 = " ".join(questions("A7-03"))
    assert "실시간 상담원" not in a7_03 and "광고 안내 전" not in a7_03 and "방문판매법 제42조제2항" in a7_03 and "개별 동의" in a7_03
    a7_04 = questions("A7-04")[0]
    assert a7_04.startswith("(안내서 기준 한시 특례, 법령 근거 확인 전)") and "사전 동의 원칙(3.1.7-2)으로 판단" in a7_04
    assert questions("SPAM-OUT-01")[0] == "위탁하는 전송이 전기통신사업법 제2조제14호나목 역무를 이용하는가?"


def test_r2a_complete_every_rule_has_mapping_or_reason():
    """R2-a 완료 기준: 72개 규칙 모두 코드가 있거나 빈 매핑 사유가 있다. 상태는 사용자 검토 완료(인증심사원 검토 전)."""
    catalog = config.catalog()
    unmapped = {entry["rule_id"] for entry in catalog["isms_p_unmapped_rules"]}
    all_rules = rules()
    assert len(all_rules) == 72
    assert all(rule["isms_p_controls"] or rule_id in unmapped for rule_id, rule in all_rules.items())
    # 기대값 변경(매핑 1.7.0, 2026-12-07 사용자 승인 — 외부 감사 MD-F04·S5-04)
    # 기대값 변경(매핑 1.8.0, 2026-12-11 사용자 승인 재감사 R-16)
    assert catalog["isms_p_mapping"] == {"version": "1.8.0", "status": "user_reviewed_pending_auditor", "status_label": "사용자 검토 완료(인증심사원 검토 전)"}
