"""다른 동의를 가리키는 문구 속 정보 유형은 이 블록의 항목이 아니다 — 4(e)(2026-11-25 사용자 결정 A, decisions.md).

원리(유형 ID OTHER-CONSENT-REF): '(…고유식별정보 수집 동의 후 여권번호 입력 시)'처럼 다른 동의를 거친 뒤에 입력하는 정보를 가리키는 구절은
이 블록이 그 정보를 받는다는 뜻이 아니다. 그 구절(괄호 안, 또는 ':'·'.'로 끊기지 않은 한 구절의 '…동의 후 … 입력/등록/제출 시')을 지운 뒤
영역(민감·고유식별)과 정보 유형을 판정한다. 패턴 phrases.other_consent_reference.
실측(개발용 mobile_kakao_signup 표 4): 항목 칸의 '(마이페이지 내 고유식별정보 수집·이용 동의 후 여권번호 입력 시)' 때문에 B-1(고유식별)로
라우팅돼 CMN-01-01 이 확인필요(계약 이행 예외 없음)였다. 보고서 슬라이드 6 ⓐ·확정 정답은 미흡(안내문 전환 대상).
반례: 이 블록에서 여권번호를 직접 받으면(항목 칸에 여권번호) 고유식별 유지.

문구는 원래 캡처 문구와 겹치지 않게 지었다(OCR 없음, 영역 좌표를 직접 만든다).
"""
from __future__ import annotations

import pytest

from test_structure_units import run, status

CHECK = [("□", 40.0), ("위 내용에 동의합니다", 80.0)]


def block(item_lines: list[str]) -> list:
    return ["[필수] 개인정보 수집·이용 동의", "수집 목적: 주문 확인 및 배송 처리", *item_lines, "보유 기간: 회원 탈퇴 시까지",
            "동의를 거부할 권리가 있으나 거부하시면 주문이 불가합니다.", CHECK]


@pytest.mark.parametrize("item_lines", [
    ["수집 항목: 국적, 영문 이름, 출국일", "(출국 정보 메뉴에서 고유식별정보 처리 동의 후 여권번호 등록 시)"],      # 괄호, 한 줄
    ["수집 항목: 영문 이름, 탑승 편명", "(별도의 고유식별정보 수집 동의를", "받은 후 운전면허번호 입력 시)"],           # 괄호, 두 줄에 걸침
    ["수집 항목: 이름, 생년월일", "※ 외국인등록번호는 고유식별정보 처리 동의 후 입력하는 경우에만 수집"],               # 괄호 없는 한 구절
])
def test_other_consent_reference_not_unique_id_block(item_lines):
    views, findings = run([block(item_lines)])
    view = views[0]
    assert "sensitive" not in view.areas, view.areas
    assert status(findings, "CMN-01-01", view) == "deficient"   # 일반 개인정보의 계약 이행 → 안내문 전환 대상
    assert status(findings, "B1-02", view) == "not_applicable"
    # 안내문 전환 대상의 강조·동의 수단 예외도 같은 원리로 적용된다(구절 속 여권번호 등은 '고유식별 항목'이 아님)
    assert status(findings, "CMN-04-01", view) == "not_applicable"
    assert status(findings, "CMN-05-01", view) == "not_applicable"


def test_other_consent_reference_counter_direct_collection():
    """반례: 이 블록에서 여권번호를 직접 받으면(항목 칸) 다른 동의 구절이 함께 있어도 고유식별 블록이다."""
    views, findings = run([block(["수집 항목: 여권번호, 영문 이름", "(출국 정보 메뉴에서 고유식별정보 처리 동의 후 여권번호 등록 시)"])])
    view = views[0]
    assert "sensitive" in view.areas
    assert status(findings, "CMN-01-01", view) == "needs_review"   # 계약 이행만 적힌 고유식별 → 확인필요 유지


def test_other_consent_reference_counter_label_value_not_swallowed():
    """반례: ':'·'.'로 끊긴 앞 구절(항목 값)까지 지우지 않는다."""
    views, _ = run([block(["수집 항목: 이름, 여권번호. 회원정보 수정 동의 후 입력 시 갱신됩니다"])])
    assert "sensitive" in views[0].areas
