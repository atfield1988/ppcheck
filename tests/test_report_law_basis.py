"""보고서 '법적 근거' 칸: 판정에 쓰인 조문만(실사용 점검 의견 22, 2026-11-27 설계 승인). OCR 없음.

원리(유형 ID):
- REPORT-LAW-BASIS: 카탈로그의 규칙 전체 근거(예: CMN-05-01 의 법정대리인 조항 시행령 제17조의2)는 그 화면의 판정과 무관할 수 있다.
  위반·미흡·확인필요 판정은 사유에 인용된 조문(확정 기준 문구에 이미 적힌 것 — 새 조문 배정 없음)을 판정 근거 조문으로 보이고,
  인용이 없거나 적합·해당없음이면 카탈로그 근거를 그대로 쓴다. 카탈로그 전체 근거는 내부용 열로 따로 남긴다.
  '법'·'영'은 앞 글자가 한글이 아닐 때만(소득세법 제5조 같은 다른 법률을 개인정보 보호법으로 읽지 않음), 안내서 쪽수는 조문이 아니다(반례).

문구는 합성이다.
"""
from __future__ import annotations

import pytest

from app.services import report

CATALOG = "개인정보 보호법 제22조제1항·제2항; 시행령 제17조; 시행령 제17조의2"


@pytest.mark.parametrize("reason,expected", [
    ("제3자 제공은 계약 이행 예외가 없어 정보주체의 동의가 필요한데(법 제17조제1항), 명시적인 동의 수단이 없습니다.", ["법 제17조제1항"]),
    ("전자우편은 야간 별도 동의 예외(정보통신망법 제50조제3항 단서, 시행령 제61조제2항)입니다.", ["정보통신망법 제50조제3항 단서", "시행령 제61조제2항"]),
    ("[입력 필요] 동안 분리하여 보관(「개인정보 보호법」 제21조제1항 단서·제3항). 표준 개인정보 보호지침 제7조제3항 기준", ["「개인정보 보호법」 제21조제1항 단서·제3항", "표준 개인정보 보호지침 제7조제3항"]),
])
def test_REPORT_LAW_BASIS_cited_articles_for_findings(reason, expected):
    finding = {"status": "deficient", "reason": reason, "legal_basis": CATALOG}
    assert report.judgment_basis(finding) == " / ".join(expected)


@pytest.mark.parametrize("finding", [
    {"status": "conforming", "reason": "화면 기준 판정(법 제22조제1항)", "legal_basis": CATALOG},                        # 적합은 카탈로그
    {"status": "needs_review", "reason": "수신거부·동의 철회 방법이 화면에 없습니다.", "legal_basis": CATALOG},            # 인용 없음
    {"status": "deficient", "reason": "소득세법 제5조에 따른 보관이며 통합 안내서 121쪽을 참고합니다.", "legal_basis": CATALOG},  # 다른 법률·안내서 쪽수
])
def test_REPORT_LAW_BASIS_falls_back_to_catalog(finding):
    assert report.judgment_basis(finding) == CATALOG


def test_REPORT_LAW_BASIS_csv_has_internal_catalog_column():
    assert "법적 근거(카탈로그 전체·내부용)" in report.CSV_COLUMNS
    assert report.CSV_COLUMNS.index("법적 근거") < report.CSV_COLUMNS.index("법적 근거(카탈로그 전체·내부용)")


# CMN-01-01 안내문 전환 사유에 확정 근거 조항(CLAUDE.md '안내문으로 바꿀 때' — 계약 이행 제15조제1항제4호, 법령상 의무 제2호)을 인용한다.
@pytest.mark.parametrize("purpose,articles", [
    ("회원 가입 의사 확인 및 회원 관리", ["법 제15조제1항제4호"]),
    ("서비스 이용 계약 이행 및 관계 법령상 의무 준수", ["법 제15조제1항제4호", "법 제15조제1항제2호"]),
    ("관계 법령상 의무 준수", ["법 제15조제1항제2호"]),
])
def test_REPORT_LAW_BASIS_notice_conversion_cites_article(purpose, articles):
    from test_structure_units import run

    views, findings = run([["[필수] 회원 정보 수집·이용 동의", f"수집 목적: {purpose}", "수집 항목: 이름", "보유 기간: 회원 탈퇴 시까지", "□"]])
    finding = next(f for f in findings if f["rule_id"] == "CMN-01-01" and f["consent_block_id"] == views[0].id)
    assert finding["status"] == "deficient"
    assert report.judgment_basis(finding) == " / ".join(articles), finding["reason"]
