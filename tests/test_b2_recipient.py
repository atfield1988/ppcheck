"""필수(B형) 제3자 제공의 수령자 특정 — B2-02 partial(2026-11-24 결정 6).

원리(유형 ID):
- b2_recipient_*: B2-02('제공의 불가피성 및 수령자 특정')의 수령자 특정 부분에 C3-02와 같은 점검을 적용한다.
  포괄 표현('제휴사 등')·유형만 적음('당사 계열사')은 미흡, 정보주체 선택형은 양호, 링크·목록 안내는 확인필요, 연락처 없음은 확인필요.
  제공의 불가피성은 화면으로 알 수 없어 계속 확인필요 질의로 남는다(수령자가 특정돼도 B2-02는 확인필요).
  반례: 선택(C형) 제3자 제공은 계속 C3-02가 본다(B2-02 해당없음).

문구는 원래 캡처 문구와 겹치지 않게 지었다(OCR 없음, 영역 좌표를 직접 만든다).
"""
from __future__ import annotations

import pytest

from test_structure_units import block_findings, run, status

NECESSITY = "불가피성"


def b2(recipient: str, header: str = "[필수] 개인정보 제3자 제공 동의"):
    rows = [header, f"제공받는 자: {recipient}", "제공 목적: 주문 상품 설치 일정 안내", "제공 항목: 이름, 휴대전화번호, 설치 주소",
            "제공받는 자의 보유·이용 기간: 설치 완료 후 3개월", "동의를 거부할 권리가 있으나 거부하시면 설치 서비스를 받으실 수 없습니다.",
            [("□", 40.0), ("위 제공에 동의합니다.", 80.0)]]
    views, findings = run([rows])
    return views[0], findings


def b2_findings(findings, view):
    return [f for f in block_findings(findings, view) if f["rule_id"] == "B2-02"]


@pytest.mark.parametrize("recipient", ["협력업체 등", "제휴사 및 기타 협력사", "당사 계열사"])
def test_b2_recipient_vague_or_type_only_is_deficient(recipient):
    view, findings = b2(recipient)
    assert view.type == "B"
    assert status(findings, "B2-02", view) == "deficient", [f["reason"] for f in b2_findings(findings, view)]


@pytest.mark.parametrize("recipient", ["고객님이 선택하신 설치 업체", "주문하신 매장", "회원님이 신청하신 제휴 업체"])
def test_b2_recipient_subject_selected_leaves_necessity_question(recipient):
    view, findings = b2(recipient)
    rows = b2_findings(findings, view)
    assert [f["status"] for f in rows] == ["needs_review"], rows
    assert NECESSITY in rows[0]["reason"], rows[0]["reason"]


def test_b2_recipient_link_is_needs_review():
    view, findings = b2("협력업체(전체 목록은 홈페이지 참조)")
    rows = b2_findings(findings, view)
    assert [f["status"] for f in rows] == ["needs_review"]
    assert any("링크·목록" in q for q in rows[0]["audit_questions"]), rows[0]["audit_questions"]


def test_b2_recipient_no_contact_is_needs_review():
    view, findings = b2("주식회사 바른설치")
    rows = b2_findings(findings, view)
    assert [f["status"] for f in rows] == ["needs_review"]
    assert "연락처" in rows[0]["reason"], rows[0]["reason"]


def test_b2_recipient_counterexample_optional_uses_c3_02():
    view, findings = b2("협력업체 등", header="[선택] 개인정보 제3자 제공 동의")
    assert view.type == "C"
    assert status(findings, "C3-02", view) == "deficient"
    assert not b2_findings(findings, view)
