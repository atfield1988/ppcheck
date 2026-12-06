"""미흡·위반 사유에 조문 인용이 없으면 확정된 조문을 붙인다(실사용 점검 2차 의견 20, 2026-12-01 사용자 승인, privacy-lawyer 대조). OCR 없음.

원리(유형 ID REASON-CITE): 보고서 '법적 근거' 칸은 사유에 인용된 조문을 보이고, 인용이 없으면 카탈로그 전체 근거로 돌아가 판정 근거가 흐려진다.
CLAUDE.md·decisions.md·카탈로그에 확정된 조문이 있는 사유 유형은 사유 끝에 "(근거: …)"를 붙인다. 처리 형태(수집·이용 / 제3자 제공)와
정보 유형(민감정보 / 고유식별정보)에 따라 조문이 다르다. '취지'로만 확정된 근거는 '취지'까지 적고 보고서 칸에도 남긴다.
반례: 확인필요에는 붙이지 않는다. 이미 조문을 인용한 사유는 그대로다. 확정 근거가 없는 유형(A형 보유기간 구체성, 주민등록번호만 중복)은 붙이지 않는다.

합성 문구는 실사용 캡처 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import report
from test_structure_units import run

CHECK = [("□", 40.0), ("위 내용에 동의합니다", 80.0)]

CASES = {
    # (2026-12-06 외부 감사 S3-08: 안내문의 항목·법적 근거 누락은 미흡이 아니라 확인필요가 되어 이 표(미흡·위반의 확정 조문)에서 뺐다.
    #  확인필요 사유의 법 제22조제3항·제30조제2항 인용은 tests/test_notice_policy_disclosure.py 가 본다.)
    # 수집·이용 동의의 거부권 누락 → 법 제15조제2항제4호
    "CMN-02-02_refusal_collect": ([["[필수] 강좌 추천 정보 수집·이용 동의", "수집 목적: 강좌 추천 통계 분석", "수집 항목: 수강 이력", "보유 기간: 회원 탈퇴 시까지", CHECK]], "CMN-02-02", 1, "법 제15조제2항제4호"),
    # 제3자 제공 동의의 거부권 누락 → 법 제17조제2항제5호
    "CMN-02-02_refusal_provide": ([["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 한빛운송 주식회사", "제공 목적: 교재 배송", "제공 항목: 이름, 주소",
                                    "보유 및 이용 기간: 배송 완료 후 3개월", CHECK]], "CMN-02-02", 1, "법 제17조제2항제5호"),
    # 보유기간 기간만(B형) → 시행령 제17조제3항
    "CMN-03-01_period_only": ([["[선택] 강좌 후기 정보 수집·이용 동의", "수집 목적: 수강 후기 게시", "수집 항목: 이름, 후기", "보유 기간: 3년", "동의를 거부할 수 있으며 거부 시 후기 게시가 제한됩니다.", CHECK]], "CMN-03-01", 1, "시행령 제17조제3항"),
    # 영구 보관 → 법 제21조
    "CMN-03-01_permanent": ([["[선택] 강좌 후기 정보 수집·이용 동의", "수집 목적: 수강 후기 게시", "수집 항목: 이름, 후기", "보유 기간: 영구 보관", "동의를 거부할 수 있으며 거부 시 후기 게시가 제한됩니다.", CHECK]], "CMN-03-01", 1, "법 제21조"),
    # 수령자를 유형으로만 → 법 제17조제2항제1호, 표준지침 제7조제3항
    "C3-02_type_only": ([["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 제휴사", "제공 목적: 강좌 할인 쿠폰 제공", "제공 항목: 이름, 휴대전화번호",
                          "제공받는 자의 보유 및 이용 기간: 제공 목적 달성 시까지", "동의를 거부할 수 있으며 거부 시 쿠폰을 받을 수 없습니다.", CHECK]], "C3-02", 1, "법 제17조제2항제1호"),
    # 안내문에 동의 요구 → 법 제22조제3항 취지
    "CMN-01-02_consent_demand": ([["[안내] 강좌 운영 정보 처리 안내", "처리 항목: 이름, 연락처", "처리 근거: 수강 계약 이행(개인정보 보호법 제15조제1항제4호)",
                                   "본 내용에 동의하셔야 강좌 이용이 가능합니다."]], "CMN-01-02", 1, "법 제22조제3항 취지"),
}


def _row(findings, views, rule_id, block):
    view = views[block - 1]
    rows = [f for f in findings if f["rule_id"] == rule_id and f["consent_block_id"] == view.id]
    assert len(rows) == 1, (rule_id, [(f["rule_id"], f["status"]) for f in findings if f["consent_block_id"] == view.id])
    return rows[0]


@pytest.mark.parametrize("case", sorted(CASES))
def test_REASON_CITE_confirmed_article_attached(case):
    blocks, rule_id, block, cite = CASES[case]
    views, findings = run(blocks)
    row = _row(findings, views, rule_id, block)
    assert row["status"] in ("deficient", "violation"), (row["status"], row["reason"])
    assert cite in row["reason"], row["reason"]
    assert cite in report.judgment_basis(row), report.judgment_basis(row)


def test_REASON_CITE_identifier_duplicate_by_info_type():
    """고유식별정보(여권·운전면허·외국인등록번호) 중복 → 법 제24조제1항제1호. 주민등록번호만이면 확정 근거가 없어 붙이지 않는다."""
    def screen(item):
        return [["[필수] 개인정보 수집·이용 동의", "수집 목적: 강좌 수강 신청 접수", f"수집 항목: 이름, {item}", "보유 기간: 회원 탈퇴 시까지", CHECK],
                ["[필수] 고유식별정보 수집·이용 동의", "수집 목적: 해외 연수 항공권 발권", f"수집 항목: {item}", "보유 기간: 연수 종료 시까지", CHECK]]
    views, findings = run(screen("여권번호"))
    row = _row(findings, views, "B1-01", 1)
    assert row["status"] == "deficient" and "법 제24조제1항제1호" in row["reason"], row["reason"]
    views, findings = run(screen("주민등록번호"))
    rows = [f for f in findings if f["rule_id"] == "B1-01" and f["consent_block_id"] == views[0].id and f["status"] == "deficient"]
    assert all("(근거:" not in f["reason"] for f in rows)


def test_REASON_CITE_notice_retention_basis_and_not_for_review():
    """A형 안내문의 보유기간 구체성은 시행령 제17조제3항(동의 서면의 중요한 내용)이 아니라 점검 기준(권고)으로 인용한다(2026-12-02 사용자 결정 —
    이전에는 확정 근거가 없어 붙이지 않았음, tests/test_reason_citations_scope.py). 확인필요에는 붙이지 않는다."""
    views, findings = run([["[안내] 강좌 운영 정보 처리 안내", "처리 항목: 이름, 연락처", "처리 근거: 수강 계약 이행(개인정보 보호법 제15조제1항제4호)", "보유 기간: 3년"]])
    row = _row(findings, views, "CMN-03-01", 1)
    assert row["reason"].endswith("(근거: 점검 기준(권고) — 법 제22조제3항은 항목과 처리의 법적 근거만 요구하며, 보유 기간은 개인정보 처리방침 기재 사항(법 제30조제1항제2호))"), row["reason"]
    assert "시행령 제17조제3항" not in row["reason"]
    assert all("(근거:" not in f["reason"] for f in findings if f["status"] == "needs_review")
