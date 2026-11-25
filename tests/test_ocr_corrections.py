"""OCR 오독 보정(regex_patterns.yaml normalize.ocr_corrections) 원리 테스트 — 2026-11-25.

원리(유형 ID OCR-MISREAD-FIX): 실제 OCR이 도메인 용어를 '실제로 없는 말'로 잘못 읽는 경우가 이미지로 확인되면, 그 오독만 압축 텍스트에서
되돌린다. 넣는 조건(decisions.md 2026-11-25): (1) 오독된 말이 실제로 없는 말(실제 단어와 겹치면 문맥으로 좁힘),
(2) 되돌릴 말이 도메인 용어 또는 판정 패턴이 기대는 말(예: 거부권·불이익 문장의 '경우'), (3) 오독을 확인한 이미지 근거를 항목에 기록.

- ocr_mieum_to_ieung: 'ㅁ' 초성이 'ㅇ'으로 읽힌다 — 목적 칸 '멤버십' → '엠버십'(실측 개발용 web_wedding_member_01). '멤버십 가입'이
  contract_basis(회원제 서비스 = 계약 이행)에 걸리지 않아 CMN-01-01 이 확인필요로 남았다.
  반례: 실제 단어 '엠버'(호박색)와 뒤에 오는 '십자…'가 이어진 '엠버 십자수'는 바꾸지 않는다. 보정 뒤에도 '멤버십 혜택 안내 발송'(마케팅)은 안내문 대상이 아니다.

문구는 원래 캡처 문구('웨딩 멤버십 가입 대상 확인 및 혜택 제공')와 겹치지 않게 지었다(OCR 없음, 영역 좌표를 직접 만든다).
고치기 전 실패 기록: docs/metrics/history.md 2026-11-25 OCR 오독 보정 절.
"""
from __future__ import annotations

import pytest

from app import config
from app.services.textnorm import compact
from test_structure_units import run, status

CHECK = [("□", 40.0), ("위 내용에 동의합니다", 80.0)]


def block(purpose: str, header: str = "[필수] 개인정보 수집·이용 동의") -> list:
    return [header, f"수집 목적: {purpose}", "수집 항목: 이름, 휴대전화번호", "보유 기간: 회원 탈퇴 시까지",
            "동의를 거부할 권리가 있으나 거부하시면 가입이 제한됩니다.", CHECK]


# ---- 보정 목록의 형식(조건 (3) 근거 기록) -------------------------------------------------------------------------
def test_ocr_corrections_section_records_evidence():
    entries = config.patterns()["normalize"]["ocr_corrections"]
    assert len(entries) >= 4
    for entry in entries:
        assert set(entry) >= {"from", "to", "evidence"}, entry
        assert entry["from"] and entry["to"] and entry["evidence"].strip(), entry


def test_ocr_corrections_not_duplicated_in_synonyms():
    """오독 보정과 동의어(표기 통일)는 다른 절이다 — 같은 원본이 두 절에 있으면 안 된다."""
    normalize = config.patterns()["normalize"]
    sources = {entry["from"] for entry in normalize["ocr_corrections"]}
    assert not sources & {src for src, _ in normalize["synonyms"]}


# ---- ocr_mieum_to_ieung ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("text, expected", [
    ("패밀리 엠버십 가입 대상 확인", "패밀리멤버십가입대상확인"),
    ("VIP 엠버십 가입 자격 심사", "VIP멤버십가입자격심사"),
    ("엠버십 회원 등급 관리", "멤버십회원등급관리"),
])
def test_ocr_mieum_to_ieung_restored(text, expected):
    assert compact(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("엠버 컬러 립스틱 증정", "엠버컬러립스틱증정"),   # 실제 단어 '엠버'(호박색)
    ("엠버 십자수 키트 증정", "엠버십자수키트증정"),   # '엠버' + '십자수' — 압축하면 '엠버십자수'
    ("멤버십 가입 대상 확인", "멤버십가입대상확인"),   # 이미 맞는 말
])
def test_ocr_mieum_to_ieung_real_words_untouched(text, expected):
    assert compact(text) == expected


@pytest.mark.parametrize("purpose", [
    "패밀리 엠버십 가입 대상 확인",
    "VIP 엠버십 가입 자격 심사",
    "커플 엠버십 가입 신청 처리",
])
def test_ocr_mieum_to_ieung_membership_signup_is_notice_target(purpose):
    views, findings = run([block(purpose)])
    assert status(findings, "CMN-01-01", views[0]) == "deficient", purpose


def test_ocr_mieum_to_ieung_counter_marketing_not_notice_target():
    """반례: 보정 뒤에도 멤버십 혜택 안내 발송(마케팅)은 안내문 대상이 아니다."""
    views, findings = run([block("엠버십 가입 회원 대상 혜택 안내 문자 발송", header="[선택] 엠버십 혜택 안내 수신 동의")])
    assert status(findings, "CMN-01-01", views[0]) != "deficient"
