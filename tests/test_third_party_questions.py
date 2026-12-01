"""제3자 제공 블록의 질의를 영역·유형에 맞게 쓴다(실사용 점검 2차 의견 13, 2026-12-01 사용자 승인). OCR 없음.

원리(유형 ID):
- TP-ITEMS-QUESTION: 제3자 제공 블록의 항목은 '수집 항목'이 아니라 '제공 항목'이고 물을 것은 제공 목적에 필요한 최소한인지다.
  수동 규칙 CMN-01-03 의 블록별 질의는 제3자 블록에서 '제공 항목 … 제공 목적에 필요한 최소한인지'로 쓴다. 같은 블록을 B2-02(필수 제3자 제공)가
  보면 B2-02 질의('제공 항목이 제공 목적에 필요한 최소한인가')와 겹치므로 B2-02 에 항목 원문을 붙여 합치고 CMN-01-03 에는 쓰지 않는다.
- TP-REFUSAL-SCOPE: 필수(B형) 제3자 제공 블록의 CMN-02-01 질의는 "자유롭게 결정할 수 있는 구조인가" 대신 "동의하지 않으면 거부되는 서비스의 범위"다.
  선택(C형) 블록은 그대로다(반례). 판정은 모두 그대로다.

합성 문구는 실사용 캡처(캐세이) 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from test_structure_units import run

ITEMS = "이름, 배송지 주소, 휴대전화번호"


def _label_value(kind):
    return [f"[{kind}] 개인정보 제3자 제공 동의", "제공받는 자: 한빛운송 주식회사", "제공 목적: 강의 교재 배송", f"제공 항목: {ITEMS}", "보유 및 이용 기간: 배송 완료 후 3개월", "□"]


def _header_row(kind):
    return [f"[{kind}] 개인정보 제3자 제공 동의", [("제공받는 자", 80.0), ("제공 목적", 280.0), ("제공 항목", 480.0), ("보유 및 이용 기간", 680.0)],
            [("한빛운송 주식회사", 80.0), ("강의 교재 배송", 280.0), (ITEMS, 480.0), ("배송 완료 후 3개월", 680.0)], "□"]


def _bullet(kind):
    return [f"[{kind}] 개인정보 제3자 제공 동의", "· 제공받는 자 : 한빛운송 주식회사", "· 제공 목적 : 강의 교재 배송", f"· 제공 항목 : {ITEMS}", "· 보유 및 이용 기간 : 배송 완료 후 3개월", "□"]


LAYOUTS = {"label_value": _label_value, "header_row": _header_row, "bullet": _bullet}


def _rows(findings, rule_id):
    return [f for f in findings if f["rule_id"] == rule_id]


@pytest.mark.parametrize("layout", sorted(LAYOUTS))
def test_TP_ITEMS_QUESTION_optional_block_asks_provided_items(layout):
    views, findings = run([LAYOUTS[layout]("선택")])
    assert "third_party" in views[0].areas and views[0].type == "C", (views[0].areas, views[0].type)
    questions = _rows(findings, "CMN-01-03")[0]["audit_questions"]
    extra = [q for q in questions if ITEMS in q]
    assert len(extra) == 1 and "제공 항목" in extra[0] and "제공 목적에 필요한 최소한" in extra[0] and "수집 항목" not in extra[0], questions


@pytest.mark.parametrize("layout", sorted(LAYOUTS))
def test_TP_ITEMS_QUESTION_mandatory_block_merged_into_B2_02(layout):
    views, findings = run([LAYOUTS[layout]("필수")])
    assert views[0].type == "B" and "B-2" in views[0].case_ids
    assert not any(ITEMS in q for q in _rows(findings, "CMN-01-03")[0]["audit_questions"])
    (b202,) = [f for f in _rows(findings, "B2-02") if f["consent_block_id"] == views[0].id]
    merged = [q for q in b202["audit_questions"] if ITEMS in q]
    assert len(merged) == 1 and "제공 목적에 필요한 최소한" in merged[0], b202["audit_questions"]


@pytest.mark.parametrize("layout", sorted(LAYOUTS))
def test_TP_REFUSAL_SCOPE_mandatory_block(layout):
    views, findings = run([LAYOUTS[layout]("필수")])
    (row,) = [f for f in _rows(findings, "CMN-02-01") if f["consent_block_id"] == views[0].id]
    joined = " ".join(row["audit_questions"])
    assert "거부되는 서비스" in joined and "자유롭게 결정할 수 있는 구조인가" not in joined, row["audit_questions"]


def test_TP_REFUSAL_SCOPE_optional_block_unchanged():
    views, findings = run([_label_value("선택")])
    rows = [f for f in _rows(findings, "CMN-02-01") if f["consent_block_id"] == views[0].id]
    assert rows and "자유롭게 결정할 수 있는 구조인가" in " ".join(rows[0]["audit_questions"])


def test_TP_ITEMS_QUESTION_general_block_unchanged():
    views, findings = run([["[필수] 수강생 정보 수집·이용 동의", "수집 목적: 수강 후기 분석", f"수집 항목: {ITEMS}", "보유 기간: 수강 종료일로부터 1년", "□"]])
    questions = _rows(findings, "CMN-01-03")[0]["audit_questions"]
    assert any("수집 항목" in q and ITEMS in q for q in questions)
