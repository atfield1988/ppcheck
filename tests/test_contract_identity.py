"""회원가입 단계의 본인 확인·이용자 식별, 회원제 서비스(멤버십) 가입 = 계약 이행 — 4(a)(2026-11-25 사용자 승인).

원리(유형 ID CONTRACT-IDENTITY): 확정 기준 "회원가입 단계 = 계약 이행"(회원가입 의사 확인·회원 관리·회원제 서비스 제공·본인 확인)에 따라
처리 목적이 본인(여부) 확인·이용자 식별이거나 멤버십 가입이면 일반 개인정보의 필수 동의는 안내문 대상(CMN-01-01 미흡)이다.
`contract_basis` 패턴에 '본인(여부) 확인'·'이용자 식별'·'멤버십 가입'을 더한다(목적 칸에만 적용).
반례: 고유식별·민감정보 블록은 계약 이행 예외가 없어 확인필요 유지, 마케팅 블록의 본인인증 문구·멤버십 혜택 안내 발송·광고는 대상 아님.

실측 근거: 개발용 mobile_kakao_signup 표 1(목적 '이용자 식별 및 본인여부 확인' → 도구 확인필요, 보고서 슬라이드 6 ⓐ 미흡),
web_wedding_member_01(목적 '웨딩 멤버십 가입 대상 확인 및 혜택 제공' → 도구 확인필요, 보고서 76 ⓐ 미흡).
문구는 원래 캡처 문구와 겹치지 않게 지었다(OCR 없음, 영역 좌표를 직접 만든다).
"""
from __future__ import annotations

import pytest

from test_structure_units import run, status

CHECK = [("□", 40.0), ("위 내용에 동의합니다", 80.0)]


def block(purpose: str, items: str = "이름, 휴대전화번호", header: str = "[필수] 개인정보 수집·이용 동의") -> list:
    return [header, f"수집 목적: {purpose}", f"수집 항목: {items}", "보유 기간: 회원 탈퇴 시까지",
            "동의를 거부할 권리가 있으나 거부하시면 가입이 제한됩니다.", CHECK]


@pytest.mark.parametrize("purpose", [
    "로그인 시 본인 여부 확인",          # 본인(여부) 확인
    "회원 본인 확인 및 중복 가입 방지",    # 본인 확인
    "서비스 이용자 식별",                # 이용자 식별
    "골프 멤버십 가입 심사",             # 멤버십 가입
    "프리미엄 멤버십 가입 자격 확인",      # 멤버십 가입
])
def test_contract_identity_general_block_is_notice_target(purpose):
    views, findings = run([block(purpose)])
    assert status(findings, "CMN-01-01", views[0]) == "deficient", purpose


def test_contract_identity_counter_unique_id_keeps_review():
    """반례: 여권번호를 직접 받는 블록(고유식별)은 계약 이행 예외가 없어 확인필요 유지."""
    views, findings = run([block("출국 고객 본인 여부 확인", items="여권번호, 영문 이름")])
    assert status(findings, "CMN-01-01", views[0]) == "needs_review"


@pytest.mark.parametrize("header, purpose", [
    ("[선택] 마케팅 정보 수신 동의", "본인 확인을 거친 회원에게 할인 쿠폰 등 광고성 정보 발송"),   # 마케팅 블록의 본인 확인 문구
    ("[선택] 멤버십 혜택 안내 수신 동의", "멤버십 가입 회원 대상 혜택 안내 문자 발송"),            # 멤버십 혜택 안내 발송
    ("[선택] 광고성 정보 수신 동의", "멤버십 가입 고객 맞춤 광고 전송"),                         # 광고
])
def test_contract_identity_counter_marketing_not_notice_target(header, purpose):
    views, findings = run([block(purpose, header=header)])
    assert status(findings, "CMN-01-01", views[0]) != "deficient", purpose
