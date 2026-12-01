"""한 블록 안에 표가 여럿이면 판정·사유·질의가 모든 표의 목적·항목·보유기간을 본다(실사용 점검 2차 의견 1, 2026-12-01 사용자 승인). OCR 없음.

원리(유형 ID):
- BLOCK-TABLES-PURPOSE: CMN-01-01(안내문 전환)은 블록 안 모든 표의 처리 목적으로 판단하고 모든 목적을 인용한다. 뒤 표의 목적에만
  법령상 의무가 있어도 근거에 법 제15조제1항제2호가 함께 나온다.
- BLOCK-TABLES-RETENTION: CMN-03-01(보유기간 명확성)은 표마다 본다. 첫 표의 보유기간이 양호해도 뒤 표의 보유기간이 불명확하면 미흡이고,
  사유에 그 표 번호와 보유기간 원문을 적는다. 모든 표의 결과가 같으면 사유를 한 번만 쓴다.
- BLOCK-TABLES-ITEMS: 수동 규칙 CMN-01-03 질의는 블록 안 모든 표의 수집 항목을 인용한다.
반례: 표가 하나인 블록은 그대로이고, 모든 표의 목적이 일반 목적이면 안내문 전환을 새로 만들지 않는다.

표 나누기는 이미 나온 라벨이 다시 나오면 새 표로 본다(html_remediator 의 양호 HTML 합치기와 같은 기준, 의견 8).
합성 문구는 실사용 캡처(카카오 회원가입) 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from test_structure_units import run

TITLE = "[필수] 강좌 수강 정보 수집·이용 동의"
FIRST = ("수강 계약 이행 및 강의 일정 안내", "이름, 휴대전화번호", "수강 종료일로부터 1년")
SECOND = ("교습비 영수증 발급 등 관계 법령에 따른 의무 이행", "주소, 결제 수단", "5년")


def _label_value(tables):
    return [TITLE, *(line for purpose, items, retention in tables for line in (f"수집 목적: {purpose}", f"수집 항목: {items}", f"보유 기간: {retention}")), "□"]


def _header_row(tables):
    rows = []
    for purpose, items, retention in tables:
        rows.append([("수집 목적", 80.0), ("수집 항목", 320.0), ("보유 기간", 560.0)])
        rows.append([(purpose, 80.0), (items, 320.0), (retention, 560.0)])
    return [TITLE, *rows, "□"]


def _bullet(tables):
    return [TITLE, *(line for purpose, items, retention in tables for line in (f"· 목적 : {purpose}", f"· 항목 : {items}", f"· 보유기간 : {retention}")), "□"]


LAYOUTS = {"label_value": _label_value, "header_row": _header_row, "bullet": _bullet}


def _finding(findings, rule_id, view=None):
    rows = [f for f in findings if f["rule_id"] == rule_id and (view is None or f["consent_block_id"] == view.id)]
    assert len(rows) == 1, rows
    return rows[0]


@pytest.mark.parametrize("layout", sorted(LAYOUTS))
def test_BLOCK_TABLES_PURPOSE_all_tables_judged_and_quoted(layout):
    views, findings = run([LAYOUTS[layout]([FIRST, SECOND])])
    row = _finding(findings, "CMN-01-01", views[0])
    assert row["status"] == "deficient", row
    assert FIRST[0] in row["reason"] and SECOND[0] in row["reason"], row["reason"]
    assert "법 제15조제1항제4호" in row["reason"] and "법 제15조제1항제2호" in row["reason"], row["reason"]


@pytest.mark.parametrize("layout", sorted(LAYOUTS))
def test_BLOCK_TABLES_RETENTION_later_table_is_checked(layout):
    views, findings = run([LAYOUTS[layout]([FIRST, SECOND])])
    row = _finding(findings, "CMN-03-01", views[0])
    assert row["status"] == "deficient", row
    assert "표 2" in row["reason"] and f"'{SECOND[2]}'" in row["reason"], row["reason"]


@pytest.mark.parametrize("layout", sorted(LAYOUTS))
def test_BLOCK_TABLES_ITEMS_manual_question_quotes_every_table(layout):
    views, findings = run([LAYOUTS[layout]([FIRST, SECOND])])
    questions = " ".join(_finding(findings, "CMN-01-03")["audit_questions"])
    assert FIRST[1] in questions and SECOND[1] in questions, questions


def test_BLOCK_TABLES_same_result_in_every_table_is_written_once():
    vague = ("수강 계약 이행 및 강의 일정 안내", "이름", "5년")
    other = ("교재 배송 계약 이행", "주소", "5년")
    views, findings = run([_label_value([vague, other])])
    reason = _finding(findings, "CMN-03-01", views[0])["reason"]
    assert reason.count("기산점이 없어") == 1 and "표 2" not in reason, reason


def test_BLOCK_TABLES_general_purposes_do_not_create_notice_conversion():
    general = [("강좌 추천 서비스 개발을 위한 통계 분석", "수강 이력", "수강 종료일로부터 1년"), ("만족도 조사 결과 분석", "설문 응답", "조사 종료일로부터 6개월")]
    views, findings = run([_label_value(general)])
    assert _finding(findings, "CMN-01-01", views[0])["status"] != "deficient"


def test_BLOCK_TABLES_single_table_block_unchanged():
    views, findings = run([_label_value([FIRST])])
    row = _finding(findings, "CMN-01-01", views[0])
    assert row["reason"].startswith(f"처리 목적('{FIRST[0]}')이 계약 이행입니다(법 제15조제1항제4호)."), row["reason"]
    assert _finding(findings, "CMN-03-01", views[0])["status"] == "conforming"
