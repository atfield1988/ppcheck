"""여러 블록에 나오는 같은 규칙의 사유를 원문 인용으로 구분한다(실사용 점검 의견 5·19, 2026-11-27 사용자 승인). OCR 없음.

원리(유형 ID):
- REASON-PURPOSE-QUOTE(의견 5): CMN-01-01 안내문 전환 사유는 판정에 쓴 목적 원문을 인용한다("처리 목적('…')이 계약 이행입니다").
  같은 화면의 두 블록이 모두 계약 이행이어도 사유가 목적으로 구분된다.
- REASON-BLOCK-QUOTE(의견 19): 같은 화면에서 같은 규칙이 두 블록 이상에 같은 문장(위반·미흡·확인필요)으로 나오면 블록 제목(항목명)을
  사유 앞에 인용해 구분한다. 한 블록에만 나오는 사유, 기본 운영 확인 문장(지적이 없는 확인필요)은 그대로 둔다(반례).

합성 문구는 실사용 캡처(카카오·목록 화면) 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from test_structure_units import run

CONTRACT = {
    "member": ("회원 가입 의사 확인 및 회원 관리", "이용자 식별 및 본인 확인"),
    "service": ("회원제 서비스 제공", "서비스 이용 계약 이행"),
    "lesson": ("강좌 수강 계약의 이행", "회원 가입 의사 확인"),
}


def _block(title, purpose):
    return [title, f"수집 목적: {purpose}", "수집 항목: 이름, 휴대전화번호", "보유 기간: 회원 탈퇴 시까지", "□"]


def _reasons(findings, rule_id, views):
    return [next(f["reason"] for f in findings if f["rule_id"] == rule_id and f["consent_block_id"] == view.id) for view in views]


@pytest.mark.parametrize("variant", sorted(CONTRACT))
def test_REASON_PURPOSE_QUOTE_contract_blocks_are_distinguished(variant):
    first, second = CONTRACT[variant]
    views, findings = run([_block("[필수] 개인정보 수집·이용 동의", first), _block("[필수] 거래 정보 수집·이용 동의", second)])
    a, b = _reasons(findings, "CMN-01-01", views)
    assert f"'{first}'" in a and f"'{second}'" in b and a != b, (a, b)


LIST_PAIRS = [
    ("[선택] 강좌 소식 문자 수신 동의 >", "[선택] 주말 강좌 소식 문자 수신 동의 >"),  # 둘째는 야간 전용 제목이었으나 2차 의견 16(야간 전용 C5-01 해당없음)으로 전제가 바뀌어 교체
    ("[선택] 체육관 혜택 정보 수신 동의 >", "[선택] 체육관 이벤트 정보 수신 동의 >"),
    ("[선택] 도서관 혜택 정보 수신 동의 >", "[선택] 도서관 할인 소식 수신 동의 >"),
]


@pytest.mark.parametrize("titles", LIST_PAIRS)
def test_REASON_BLOCK_QUOTE_same_reason_in_two_blocks_is_distinguished(titles):
    views, findings = run([[[("□", 40.0), (title, 80.0)]] for title in titles])
    for rule_id in ("C5-01", "CMN-03-01"):
        a, b = _reasons(findings, rule_id, views)
        assert a != b and titles[0].rstrip(" >") in a and titles[1].rstrip(" >") in b, (rule_id, a, b)


def test_REASON_BLOCK_QUOTE_single_block_and_default_rows_unchanged():
    views, findings = run([[[("□", 40.0), ("[선택] 강좌 소식 문자 수신 동의 >", 80.0)]]])
    (reason,) = _reasons(findings, "CMN-03-01", views)
    assert not reason.startswith("'")  # 한 블록뿐이면 인용을 붙이지 않는다
    views, findings = run([[[("□", 40.0), (title, 80.0)]] for title in LIST_PAIRS[0]])
    default = [f["reason"] for f in findings if "pass_default" in f["reason_codes"]]
    assert default and all(reason.startswith("화면에서 문제 문구는 발견되지 않았으나") for reason in default)
