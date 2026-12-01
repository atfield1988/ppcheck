"""안내문 전환 대상 블록의 '법령 언급뿐' 보유기간 사유에 법 제21조제1항 단서·제3항(분리 보관)을 함께 적는다(실사용 점검 2차 의견 10,
2026-12-01 사용자 승인 — 양호 HTML 의 보유기간 보완 문구와 일치). OCR 없음.

원리(유형 ID):
- NOTICE-RETENTION-ART21: 안내문으로 바꿀 블록(CMN-01-01 안내문 전환 대상)에서 보유기간의 '또는' 부분 중 법령을 언급하면서 보존 기간이 없는
  부분이 있으면, CMN-03-01 사유에 "법령에 따른 보존은 수집 근거가 아니라 파기 예외(법 제21조제1항 단서·제3항 분리 보관)"를 덧붙인다.
  판정(미흡)은 그대로이고, 보고서 '법적 근거' 칸(사유에 인용된 조문)에 그 조문이 나온다.
반례: 동의를 유지하는 블록(안내문 전환 대상 아님), 법령 언급이 없는 보유기간, 법령 보존이 예외 단서로만 붙은 보유기간에는 붙이지 않는다.

합성 문구는 실사용 캡처(카카오 회원가입) 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import report
from test_structure_units import run

LAW_ONLY = {
    "related_law": "강좌 탈퇴 시 또는 관계 법령에 따른 보존 기간까지",
    "named_law": "수강 해지 시 또는 전자상거래법에 따른 보존기간까지",
    "law_alone": "법령에서 정한 보존 기간 동안 보관",
}


def _convert(retention):
    return ["[필수] 수강생 정보 수집·이용 동의", "수집 목적: 수강 계약 이행 및 수강생 관리", "수집 항목: 이름, 휴대전화번호", f"보유 기간: {retention}", "□"]


def _consent(retention):
    return ["[선택] 수강 후기 이벤트 정보 수집·이용 동의", "수집 목적: 수강 후기 이벤트 홍보 콘텐츠 제작", "수집 항목: 이름, 후기 사진", f"보유 기간: {retention}", "□"]


def _row(findings, view):
    rows = [f for f in findings if f["rule_id"] == "CMN-03-01" and f["consent_block_id"] == view.id]
    assert len(rows) == 1, rows
    return rows[0]


@pytest.mark.parametrize("variant", sorted(LAW_ONLY))
def test_NOTICE_RETENTION_ART21_cited_for_notice_conversion_block(variant):
    views, findings = run([_convert(LAW_ONLY[variant])])
    assert any(f["rule_id"] == "CMN-01-01" and f["status"] == "deficient" for f in findings)
    row = _row(findings, views[0])
    assert row["status"] == "deficient", row
    assert "법 제21조제1항 단서·제3항" in row["reason"], row["reason"]
    assert "법 제21조제1항 단서·제3항" in report.judgment_basis(row)


@pytest.mark.parametrize("variant", sorted(LAW_ONLY))
def test_NOTICE_RETENTION_ART21_not_for_consent_block(variant):
    views, findings = run([_consent(LAW_ONLY[variant])])
    assert "제21조" not in _row(findings, views[0])["reason"]


@pytest.mark.parametrize("retention", ["수강 종료일로부터 1년", "강좌 탈퇴 시까지(단, 관계 법령에 따라 보존할 필요가 있는 경우 그 기간 동안 보관)"])
def test_NOTICE_RETENTION_ART21_not_without_law_only_part(retention):
    views, findings = run([_convert(retention)])
    assert "제21조" not in _row(findings, views[0])["reason"]
