"""다른 동의를 가리키는 구절 속 정보 유형을 이 블록의 항목에서 뺐다는 사실을 CMN-01-01 사유에 적는다(실사용 점검 2차 의견 12,
2026-12-01 사용자 승인 — 2026-11-25 결정 A 를 사유로 드러냄). OCR 없음.

원리(유형 ID OTHER-CONSENT-NOTE): '(…동의 후 여권번호 입력 시)'처럼 다른 동의를 거친 뒤 입력하는 정보는 이 블록의 항목이 아니라서(결정 A)
블록이 일반 개인정보로 판정되고 안내문 전환 대상이 된다. 검토자가 "여권번호가 있는데 왜 고유식별이 아닌가"를 묻지 않도록, CMN-01-01 사유에
그 정보 유형 이름과 "별도 동의에서 받는다고 기재되어 이 블록의 항목이 아님(결정 A)"을 적는다. 판정은 그대로다.
반례: 다른 동의 구절이 없으면 붙이지 않는다. 이 블록에서 직접 받으면(고유식별 블록) 붙이지 않는다.

문구는 tests/test_other_consent_reference.py 의 합성 변형을 다시 쓴다(원래 캡처 문구와 겹치지 않음).
"""
from __future__ import annotations

import pytest

from test_other_consent_reference import block
from test_structure_units import run

VARIANTS = {
    "paren_one_line": (["수집 항목: 국적, 영문 이름, 출국일", "(출국 정보 메뉴에서 고유식별정보 처리 동의 후 여권번호 등록 시)"], "여권번호"),
    "paren_two_lines": (["수집 항목: 영문 이름, 탑승 편명", "(별도의 고유식별정보 수집 동의를", "받은 후 운전면허번호 입력 시)"], "운전면허번호"),
    "phrase": (["수집 항목: 이름, 생년월일", "※ 외국인등록번호는 고유식별정보 처리 동의 후 입력하는 경우에만 수집"], "외국인등록번호"),
}


def _row(findings, view):
    (row,) = [f for f in findings if f["rule_id"] == "CMN-01-01" and f["consent_block_id"] == view.id]
    return row


@pytest.mark.parametrize("variant", sorted(VARIANTS))
def test_OTHER_CONSENT_NOTE_written_in_reason(variant):
    lines, name = VARIANTS[variant]
    views, findings = run([block(lines)])
    row = _row(findings, views[0])
    assert row["status"] == "deficient"
    assert f"'{name}'" in row["reason"] and "이 블록의 항목이 아님" in row["reason"] and "결정 A" in row["reason"], row["reason"]


def test_OTHER_CONSENT_NOTE_absent_without_reference():
    views, findings = run([block(["수집 항목: 이름, 휴대전화번호"])])
    assert "이 블록의 항목이 아님" not in _row(findings, views[0])["reason"]


def test_OTHER_CONSENT_NOTE_absent_for_direct_collection():
    views, findings = run([block(["수집 항목: 여권번호, 영문 이름", "(출국 정보 메뉴에서 고유식별정보 처리 동의 후 여권번호 등록 시)"])])
    assert "이 블록의 항목이 아님" not in _row(findings, views[0])["reason"]
