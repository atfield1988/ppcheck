"""목록 항목 블록에서 볼 내용이 없어 기본값 적합이 되던 규칙(실사용 점검 의견 24, 2026-11-27 사용자 결정 — "목록 항목의 '찾지 못함'은
확인필요" 원칙의 확장). OCR 없음.

원리(유형 ID):
- LIST-UNSEEN: 목록 항목(상세가 다른 화면, 규칙 맥락 list_item)에서 CMN-03-01(목적·항목·보유기간의 구체성)·C5-03(매체별 선택권)은
  점검할 내용이 화면에 없어 적합이 아니라 확인필요다(질의: 상세 화면에서 확인). 볼 내용이 없어서 생긴 기본 확인필요이므로 판정표·지표에서
  뺀다(사유 코드 list_item_unseen, accuracy.is_default_review).
- LIST-SEPARATE-NOTE: CMN-05-03(별도 동의 분리)은 목록에서 항목별 컨트롤 분리가 보이므로 적합을 유지하고, 사유에 상세 화면 안의
  혼합 여부는 상세 확인이 필요하다고 덧붙인다.
  반례: 상세가 같은 화면에 있는 블록은 그대로(적합 + 덧붙임 없음).

합성 블록 문구는 실사용 캡처(신세계디에프 목록 화면) 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import accuracy
from test_structure_units import run, status

LIST_ITEMS = [
    [[("□", 40.0), ("[선택] 강좌 소식 문자 수신 동의 >", 80.0)]],
    [[("□", 40.0), ("[선택] 체육관 이벤트 알림 수신 동의", 80.0), ("보기", 700.0)]],
    [[("□", 40.0), ("[선택] 도서관 혜택 정보 수신 동의 >", 80.0)]],
]


def _row(findings, rule_id, view):
    rows = [f for f in findings if f["rule_id"] == rule_id and f["consent_block_id"] == view.id]
    assert len(rows) == 1, (rule_id, rows)
    return rows[0]


@pytest.mark.parametrize("lines", LIST_ITEMS)
def test_LIST_UNSEEN_specificity_and_media_choice_need_detail(lines):
    views, findings = run([lines])
    view = views[0]
    assert view.context["list_item"], view.context
    for rule_id in ("CMN-03-01", "C5-03"):
        row = _row(findings, rule_id, view)
        assert row["status"] == "needs_review", (rule_id, row["status"], row["reason"])
        assert "list_item_unseen" in row["reason_codes"] and accuracy.is_default_review(row)
        assert any("상세 화면" in question for question in row["audit_questions"])


@pytest.mark.parametrize("lines", LIST_ITEMS)
def test_LIST_SEPARATE_NOTE_kept_conforming_with_note(lines):
    views, findings = run([lines])
    row = _row(findings, "CMN-05-03", views[0])
    assert row["status"] == "conforming" and "상세 화면 안의 혼합 여부" in row["reason"], row["reason"]


def test_LIST_UNSEEN_not_for_block_with_detail():
    lines = [[("□", 40.0), ("[선택] 강좌 소식 문자 수신 동의 >", 80.0)], "목적: 신규 강좌 안내", "항목: 휴대전화번호", "보유 기간: 동의 철회 시까지"]
    views, findings = run([lines])
    view = views[0]
    assert not view.context["list_item"]
    assert status(findings, "CMN-03-01", view) == "conforming"
    assert "상세 화면 안의 혼합 여부" not in _row(findings, "CMN-05-03", view)["reason"]


def test_LIST_UNSEEN_judged_rows_are_counted():
    # '판정표에서 뺀다'는 정답 행이 없을 때만이다. 정답 행이 있으면 지표에서 빼지 않고 센다(2026-11-28 사용자 결정, decisions.md).
    assert not {"CMN-03-01", "C5-03"} & set(accuracy.JUDGED_DEFAULT_EXCLUDE)
    assert not {"CMN-03-01", "C5-03"} & set(accuracy.DEFAULT_REVIEW_RULES)  # 판정표 가져오기의 빈 판정 검사도 그대로
