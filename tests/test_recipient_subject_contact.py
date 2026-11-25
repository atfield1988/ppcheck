"""정보주체가 수령자를 정하는 제3자 제공에는 연락처 요건(표준 개인정보 보호지침 제7조제3항)을 적용하지 않는다.

동작 고정(red 없음): 2026-11-25 사용자 결정(2026-11-22 '정보주체 선택형 수령자' 결정의 연장)을 테스트로 고정한다.
`rule_engine._check_recipient_specificity`는 이미 정보주체 선택형이면 연락처 검사 전에 끝나므로 고치기 전에도 통과한다.

원리(유형 ID RECIPIENT-SUBJECT-CONTACT): 수령자가 정보주체 쪽에서 정해지면(문의한 브랜드, 신청한 제휴사, 근무자 소속 회사 등)
제공하는 회사가 수령자의 연락처를 미리 적을 수 없으므로, 연락처가 없어도 '연락처 없음' 확인필요를 내지 않는다.
반례: 회사가 정한 특정 수령자(법인명)는 연락처가 없으면 계속 확인필요(결정 6).

문구는 실제 캡처 문구와 겹치지 않게 지었다(OCR 없음, 영역 좌표를 직접 만든다).
"""
from __future__ import annotations

import pytest

from test_structure_units import block_findings, run, status

SUBJECT_SELECTED = ["상담을 요청하신 가구 업체", "고객님이 선택하신 렌털 업체", "신청자가 소속된 협력사"]


def _rows(header: str, recipient: str, control: bool) -> list:
    rows = [header, f"제공받는 자: {recipient}", "제공 목적: 방문 상담 일정 조율", "제공 항목: 이름, 휴대전화번호",
            "제공받는 자의 보유·이용 기간: 상담 완료 후 1개월", "동의를 거부할 권리가 있으나 거부하시면 방문 상담을 받으실 수 없습니다."]
    if control:
        rows.append([("□", 40.0), ("위 제공에 동의합니다.", 80.0)])
    return rows


def _contact_rows(findings, view, rule):
    return [f for f in block_findings(findings, view) if f["rule_id"] == rule and "연락처" in f.get("reason", "")]


@pytest.mark.parametrize("recipient", SUBJECT_SELECTED)
def test_recipient_subject_contact_optional_c3_02_conforming(recipient):
    """C형 선택 제3자 제공: 정보주체 선택형 수령자 + 연락처 없음 → C3-02 적합, 연락처 사유 없음."""
    views, findings = run([_rows("[선택] 개인정보 제3자 제공 동의", recipient, control=True)])
    view = views[0]
    assert view.type == "C"
    assert status(findings, "C3-02", view) == "conforming"
    assert not _contact_rows(findings, view, "C3-02")


@pytest.mark.parametrize("recipient", SUBJECT_SELECTED)
def test_recipient_subject_contact_mandatory_b2_02_no_contact_reason(recipient):
    """B형 필수 제3자 제공: 정보주체 선택형이면 B2-02 에 연락처 사유가 없다(제공의 불가피성 질의만 남음, 결정 6)."""
    views, findings = run([_rows("[필수] 개인정보 제3자 제공 동의", recipient, control=True)])
    view = views[0]
    assert view.type == "B"
    assert not _contact_rows(findings, view, "B2-02")


def test_recipient_subject_contact_counterexample_named_company_without_contact():
    """반례: 회사가 정한 특정 수령자(법인명)에 연락처가 없으면 계속 확인필요(결정 6)."""
    views, findings = run([_rows("[선택] 개인정보 제3자 제공 동의", "주식회사 한빛가구", control=True)])
    view = views[0]
    assert status(findings, "C3-02", view) == "needs_review"
    assert _contact_rows(findings, view, "C3-02")
