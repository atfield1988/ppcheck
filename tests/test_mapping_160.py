"""매핑 1.6.0: 외부 감사 S5-01·S5-02·S5-03(D 묶음, 2026-12-07 사용자 지시·확인). OCR 없음.

S5-01(유형 ID MAP-CMN0503-INFOTYPE): CMN-05-03 은 민감정보·고유식별정보가 일반 동의 안에 섞인 블록도 지적한다. ISMS-P 3.1.4 결함사례
1·2('다른 개인정보 항목에 포함하여 일괄 동의')가 그것이므로 블록 정보 유형이 있으면 3.1.4-1(민감)·3.1.4-2(고유식별)를 더한다. 조건부 매핑은
처음 맞는 줄 하나만 쓰므로 영역(제3자·마케팅) 코드와 조합한 줄을 모두 둔다 — 정보 유형이 있어도 3.3.1-2·3.1.7-1 이 빠지지 않는다.
S5-02(MAP-C5-05): C5-05(쉬운 수신거부 방법, 제50조제4항제2호·별표6)는 3.1.7-4. 거부 후 전송 중단(3.1.7-3)은 화면으로 볼 수 없다.
S5-03(MAP-A8-01): A8-01(제50조제7항 처리결과 통지)에 대응하는 확인사항이 없어 빈 매핑 + unmapped_notes.
"""
from __future__ import annotations

import pytest

from app import config
from test_structure_units import run

UNIQUE = {
    "license": ["[필수] 개인정보 수집·이용 동의", "수집 항목: 이름, 휴대전화번호, 운전면허번호", "수집 목적: 차량 대여 계약", "보유 기간: 계약 종료 후 1년", "□"],
    "passport": ["[필수] 회원 정보 수집 동의", "수집 목적: 해외 배송 통관", "수집 항목: 성명, 주소, 여권번호", "보유 및 이용 기간: 배송 완료 후 3개월", "□"],
    "alien": ["[선택] 개인정보 수집 및 이용 동의", "항목: 이름, 외국인등록번호, 연락처", "목적: 체류 자격 확인 후 숙소 배정", "기간: 퇴소 시까지", "□"],
}
SENSITIVE = ["[필수] 개인정보 수집·이용 동의", "수집 항목: 이름, 연락처, 건강상태(병력)", "수집 목적: 체험 프로그램 안전 관리", "보유 기간: 프로그램 종료 후 1개월", "□"]
THIRD_UNIQUE = ["[필수] 개인정보 제3자 제공 동의", "제공받는 자: 든든손해보험(주)", "제공 목적: 여행자 보험 가입", "제공 항목: 이름, 여권번호", "제공받는 자의 보유·이용 기간: 보험 계약 종료 시까지", "□"]
GENERAL = ["[선택] 강좌 소식 개인정보 수집·이용 동의", "수집 목적: 신규 강좌 안내", "수집 항목: 이름, 휴대전화번호", "보유 기간: 동의 철회 시까지", "□"]
MARKETING = ["[선택] 광고성 정보 수신 동의", "문자로 할인 소식을 보내드립니다.", "수신 동의 철회는 고객센터(080-123-4567, 무료)로 하실 수 있습니다.", "동의를 거부해도 회원가입이 가능합니다.", "□"]


def _codes(lines, rule_id):
    views, findings = run([lines])
    found = [f for f in findings if f["rule_id"] == rule_id and f["consent_block_id"] in (views[0].id, None)]
    assert found, rule_id
    return found[0]["isms_p_controls"]


@pytest.mark.parametrize("variant", sorted(UNIQUE))
def test_MAP_CMN0503_INFOTYPE_unique_id_adds_314_2(variant):
    assert _codes(UNIQUE[variant], "CMN-05-03") == ["3.1.1-2", "3.1.4-2"]


def test_MAP_CMN0503_INFOTYPE_sensitive_adds_314_1():
    assert _codes(SENSITIVE, "CMN-05-03") == ["3.1.1-2", "3.1.4-1"]


def test_MAP_CMN0503_INFOTYPE_keeps_area_codes():
    """정보 유형이 있어도 제3자 제공 영역 코드(3.3.1-2)가 빠지지 않는다(처음 맞는 줄 하나 규칙)."""
    assert _codes(THIRD_UNIQUE, "CMN-05-03") == ["3.1.1-2", "3.1.4-2", "3.3.1-2"]


def test_MAP_CMN0503_INFOTYPE_general_block_unchanged():
    assert _codes(GENERAL, "CMN-05-03") == ["3.1.1-2"]


def test_MAP_C5_05_is_317_4():
    assert _codes(MARKETING, "C5-05") == ["3.1.7-4"]


def test_MAP_A8_01_is_unmapped_with_note():
    catalog = config.catalog()
    rule = next(rule for rule in catalog["rules"] if rule["rule_id"] == "A8-01") if isinstance(catalog.get("rules"), list) else None
    assert _codes(GENERAL, "A8-01") == []
    assert config.MAPPING_VERSION == "1.8.0"   # 기대값 변경(매핑 1.8.0, 2026-12-11 사용자 승인 재감사 R-16 — A8-01 빈 매핑은 그대로)
    assert rule is None or not rule.get("isms_p_controls")
