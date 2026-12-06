"""정보통신망법 통지의 종류를 가린다(유형 ID A8-NOTICE-KINDS, 외부 감사 S3-04·S3-06, 2026-12-06 사용자 승인).

원리: 수신동의·거부·철회 처리결과 통지(법 제50조제7항, 시행령 제62조의2 — 전송자 명칭·사실과 날짜·처리 결과)와 수신동의 여부 확인 안내
(법 제50조제8항, 시행령 제62조의3제2항 — 전송자 명칭·수신동의 사실과 날짜·유지·철회 방법)는 서로 다른 통지다. A8-01 은 처리결과 표지가
있는 통지에만, A8-02 는 확인 안내 표지가 있는 안내에만 적용한다. '수신 동의 여부는 마이페이지에서 변경' 같은 일반 마케팅 안내는 A-8 이
아니다('동의 여부'·'전송자' 단독은 표지가 아님). 컨트롤·동의 문장 없이 제목이 '수신동의(여부) 확인'인 블록은 동의를 받는 문서가 아니라
확인 안내(A형)다 — 동의 거부권(CMN-02-02)을 묻지 않고 A8-02 로 본다. 변형: 문장형·'라벨: 값'형·제목 표기.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_rule_and_html import make_block

RESULT = [
    ["광고성 정보 수신거부 처리결과 안내", "귀하의 할인 소식 수신거부가 2026년 3월 2일 정상적으로 처리되었습니다.", "전송자: 주식회사 다라마몰", "문의: 고객센터 1588-1234"],
    ["광고성 정보 수신동의 철회 처리 안내", "전송자: 가나다마트", "철회 일자: 2026.04.11", "처리결과: 수신동의 철회가 완료되었습니다."],
    ["[알림] 광고 수신동의 처리결과", "주식회사 바사여행의 광고성 정보 수신동의가 2026-05-20에 처리 완료되었습니다.", "고객센터 02-123-4567"],
]
RECONFIRM = [
    ["광고성 정보 수신동의 여부 확인 안내", "전송자: 주식회사 다라마몰", "수신동의일: 2024년 3월 2일", "수신동의를 유지하시려면 별도 조치가 필요 없으며, 철회하시려면 080-111-2222로 연락하세요."],
    ["[광고성 정보 수신동의 확인] 정기 안내", "가나다마트 광고성 정보 수신에 2024.04.11 동의하셨습니다.", "철회 방법: 앱 설정 > 알림에서 해제"],
    ["수신동의 여부 확인 알림", "전송자: 바사여행(주)", "동의 일자: 2024-05-20", "수신 거부를 원하시면 080-333-4444(무료)로 연락하세요."],
]
# S3-06: 제목에 '안내'가 없고 '동의'가 있는 확인 안내(대괄호·꺾쇠·재확인 표기). 컨트롤·동의 문장이 없으면 A형이다.
RECONFIRM_TITLE = [
    ["[광고성 정보 수신동의여부 확인]", "전송자: 주식회사 마바쇼핑", "수신동의일: 2024년 12월 1일", "수신동의를 철회하시려면 080-555-6666으로 연락하세요."],
    ["<광고 수신동의 확인>", "아자차몰은 2년마다 광고 수신동의 여부를 확인합니다.", "귀하는 2024.06.03 문자 수신에 동의하셨습니다.", "유지하려면 별도 조치가 필요 없습니다. 철회 방법: 마이페이지 > 알림 설정"],
    ["광고성 정보 수신동의 재확인", "타파하카드(주)", "동의 날짜: 2024-08-15", "수신거부하시려면 앱 설정 > 마케팅 알림을 끄세요."],
]
GENERAL = [
    ["마케팅 정보 수신 안내", "회사는 신상품 소식을 문자로 안내합니다.", "광고성 정보 수신 동의 여부는 마이페이지에서 변경하실 수 있습니다.", "문의: 고객센터 1588-1234"],
    ["혜택 소식 안내", "전송자: 주식회사 다라마몰", "이벤트 혜택을 이메일로 보내드립니다."],
    ["앱 알림 안내", "할인 쿠폰 소식을 앱 푸시로 알려드립니다.", "알림 수신 동의 여부는 설정에서 바꿀 수 있습니다."],
]


def _by_rule(lines, controls=False):
    block = make_block(lines, checked=False) if controls else make_block(lines)
    findings = rule_engine.evaluate([block])
    return block, {f["rule_id"]: f for f in findings if f["consent_block_id"] in (block.id, None)}


@pytest.mark.parametrize("lines", RESULT, ids=["sentence", "label", "title"])
def test_A8_NOTICE_KINDS_result_notice_is_not_reconfirm(lines):
    block, by_rule = _by_rule(lines)
    assert "A-8" in block.case_ids, block.case_ids
    assert by_rule["A8-02"]["status"] == "not_applicable" and by_rule["A8-01"]["status"] != "not_applicable"


@pytest.mark.parametrize("lines", RECONFIRM, ids=["label", "sentence", "title"])
def test_A8_NOTICE_KINDS_reconfirm_notice_is_not_result(lines):
    block, by_rule = _by_rule(lines)
    assert block.type == "A" and "A-8" in block.case_ids, (block.type, block.case_ids)
    assert by_rule["A8-01"]["status"] == "not_applicable" and by_rule["A8-02"]["status"] != "not_applicable"
    assert by_rule.get("CMN-02-02", {"status": "not_applicable"})["status"] == "not_applicable"   # 동의를 받는 문서가 아니다(S3-06)


@pytest.mark.parametrize("lines", RECONFIRM_TITLE, ids=["bracket", "angle", "reconfirm"])
def test_A8_NOTICE_KINDS_reconfirm_title_with_consent_word_is_type_a(lines):
    block, by_rule = _by_rule(lines)
    assert block.type == "A" and "A-8" in block.case_ids, (block.type, block.type_source, block.case_ids)
    assert by_rule["A8-02"]["status"] != "not_applicable" and by_rule["A8-01"]["status"] == "not_applicable"
    assert by_rule.get("CMN-02-02", {"status": "not_applicable"})["status"] == "not_applicable"


@pytest.mark.parametrize("lines", GENERAL, ids=["consent_status_menu", "sender_only", "push_settings"])
def test_A8_NOTICE_KINDS_general_marketing_notice_is_not_a8(lines):
    block, by_rule = _by_rule(lines)
    assert "A-8" not in block.case_ids, block.case_ids
    assert by_rule["A8-01"]["status"] == "not_applicable" and by_rule["A8-02"]["status"] == "not_applicable"


def test_A8_NOTICE_KINDS_counterexample_consent_with_control_stays_consent():
    """컨트롤이 있는 '수신동의 확인' 제목 블록은 동의 문서다(확인 안내가 아님)."""
    block, _ = _by_rule(["[선택] 광고성 정보 수신동의 확인", "신상품 소식을 문자로 보내드립니다.", "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다."], controls=True)
    assert block.type == "C", block.type
