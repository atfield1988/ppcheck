"""외부 감사 S2-02(2026-12-07 사용자 결정 ①): CMN-05-03 묶음 판정은 제목 영역만이 아니라 본문의 고지 칸 구조도 본다. OCR 없음.

원리(유형 ID BUNDLE-BODY-SLOTS): 따로 동의받아야 하는 처리 행위는 제목뿐 아니라 본문의 고지 칸으로도 드러난다. 제3자 제공은 '제공받는 자'·
'제공 목적' 칸(recipient·provision_purpose 슬롯, 블록 맥락 third_party 와 같은 신호), 국외 이전은 '이전되는 국가'·'이전 방법' 칸
(overseas_country·overseas_method 슬롯)이다. 제목이 수집·이용인데 본문에 그런 칸이 있고 동의 단위가 하나면 묶인 것이다.
본문의 '제3자에게 제공하지 않습니다' 같은 문장(칸 아님)은 세지 않는다. 문구는 감사 재현 입력·실제 캡처 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from test_structure_units import run, status

BUNDLED = {
    "recipient_and_purpose": [
        "[필수] 회원 정보 수집·이용 동의", "수집 목적: 회원 식별 및 주문 처리", "수집 항목: 성명, 휴대전화번호, 배송지",
        "보유 및 이용 기간: 회원 탈퇴 시까지", "제공받는 자: 한빛택배 주식회사", "제공 목적: 상품 배송", "□",
    ],
    "agency_label": [
        "[선택] 체험단 신청 개인정보 수집 및 이용 동의", "수집 항목: 이름, 연락처", "수집 목적: 체험단 선정 안내",
        "보유 기간: 체험단 활동 종료 후 3개월", "제공받는 기관: 마루리서치", "제공받는 자의 이용 목적: 체험 후기 설문 분석", "□",
    ],
    "recipient_only": [
        "[필수] 수강 신청 개인정보 수집·이용 동의", "수집 목적: 수강 등록과 출결 관리", "수집 항목: 이름, 소속, 이메일",
        "개인정보를 제공받는 자: 늘봄교육재단", "보유 기간: 과정 종료일로부터 1년", "□",
    ],
    "overseas_country": [
        "[필수] 개인정보 수집·이용 동의", "수집 목적: 해외 직구 상품 주문 처리", "수집 항목: 이름, 주소, 개인통관고유부호",
        "보유 기간: 주문 완료일로부터 5년", "이전되는 국가: 싱가포르", "이전 방법: 주문 시 네트워크를 통한 전송", "□",
    ],
}

NOT_BUNDLED = {
    # 본문 문장(칸 아님)은 세지 않는다
    "no_provision_sentence": [
        "[필수] 회원 정보 수집·이용 동의", "수집 목적: 회원 식별 및 주문 처리", "수집 항목: 성명, 휴대전화번호",
        "보유 기간: 회원 탈퇴 시까지", "수집한 개인정보는 정보주체의 동의 없이 제3자에게 제공하지 않습니다.", "□",
    ],
    # 제목이 제3자 제공 하나 — 본문 제공 칸은 같은 동의 사항
    "third_party_only": [
        "[선택] 개인정보 제3자 제공 동의", "제공받는 자: 한빛택배 주식회사", "제공 목적: 상품 배송", "제공 항목: 성명, 배송지",
        "제공받는 자의 보유·이용 기간: 배송 완료 후 3개월", "□",
    ],
    # 수집·이용 하나 — 제공 칸 없음
    "general_only": [
        "[필수] 상담 신청 개인정보 수집·이용 동의", "수집 목적: 상담 일정 안내", "수집 항목: 이름, 휴대전화번호", "보유 기간: 상담 완료 후 6개월", "□",
    ],
}


@pytest.mark.parametrize("variant", sorted(BUNDLED))
def test_BUNDLE_BODY_SLOTS_body_notice_slots_count_as_separate_matter(variant):
    views, findings = run([BUNDLED[variant]])
    assert status(findings, "CMN-05-03", views[0]) == "deficient"
    reason = next(f["reason"] for f in findings if f["rule_id"] == "CMN-05-03" and f["consent_block_id"] == views[0].id)
    assert "수집·이용" in reason and ("제3자 제공" in reason or "국외 이전" in reason)
    assert "본문" in reason   # 제목이 아니라 본문 칸에서 찾았다는 사실을 사유에 적는다


@pytest.mark.parametrize("variant", sorted(NOT_BUNDLED))
def test_BUNDLE_BODY_SLOTS_counterexamples_stay_conforming(variant):
    views, findings = run([NOT_BUNDLED[variant]])
    assert status(findings, "CMN-05-03", views[0]) == "conforming"
