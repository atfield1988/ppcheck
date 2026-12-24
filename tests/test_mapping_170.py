"""매핑 1.7.0: 외부 감사 MD-F04·S5-04(2026-12-07 사용자 승인). OCR 없음.

MAP-CMN0101-OVERSEAS(MD-F04): CMN-01-01(국외 이전 블록의 적법 요건 — 동의/안내문)은 ISMS-P 3.3.4-1(국외 이전 시 별도 동의 또는 인증·인정 등
적법 요건 준수)에도 연결한다. 제3자 제공과 함께면 3.3.1-1 도. 제3자 제공 단독·일반 블록은 그대로.
UNCHECKED-NOTES-INTERNAL(S5-04): 도구가 점검하지 않는 3장 확인사항(3.1.4-3·3.2.3-1~3)의 사유는 내부 보고서(HTML·CSV)에만 나오고,
고객 제출용 보고서(audience=client)에는 나오지 않는다(제출용은 범위 문장 한 줄).
"""
from __future__ import annotations

import pytest

from app import config
from app.services import rule_engine
from test_rule_and_html import make_block

OVERSEAS = {
    "overseas_only": ["[필수] 개인정보 국외 이전 동의", "이전 항목: 이름, 주소", "이전되는 국가: 미국", "이전받는 자: Example Inc. (privacy@example.com)",
                      "이용 목적: 관계 법령에 따른 세관 신고 의무 이행", "보유 및 이용 기간: 신고 완료 후 1년"],
    "third_and_overseas": ["[필수] 개인정보 국외 제3자 제공 동의", "제공받는 자: Example Inc. (privacy@example.com)", "이전되는 국가: 미국",
                           "제공 목적: 관계 법령에 따른 자료제출 의무 이행", "제공 항목: 이름", "제공받는 자의 보유·이용 기간: 1년"],
    "overseas_contract": ["[필수] 해외 직구 개인정보 국외 이전 동의", "이전 항목: 이름, 통관부호", "이전되는 국가: 싱가포르", "이전받는 자: Blue Cargo Pte. Ltd. (cs@bluecargo.example)",
                          "이용 목적: 해외 직구 상품 배송 계약 이행", "보유 및 이용 기간: 배송 완료 후 3개월"],
}


def codes(lines):
    block = make_block(lines, checked=False)
    return next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == "CMN-01-01")["isms_p_controls"]


@pytest.mark.parametrize("variant", sorted(OVERSEAS))
def test_MAP_CMN0101_OVERSEAS_adds_334_1(variant):
    found = codes(OVERSEAS[variant])
    assert "3.3.4-1" in found and "3.1.1-1" in found, found
    assert ("3.3.1-1" in found) is (variant == "third_and_overseas"), found


def test_MAP_CMN0101_OVERSEAS_counterexamples():
    assert codes(["[필수] 개인정보 제3자 제공 동의", "제공받는 자: 관할 세무서", "제공 목적: 관계 법령에 따른 자료제출 의무 이행", "제공 항목: 이름",
                  "제공받는 자의 보유·이용 기간: 1년"]) == ["3.1.1-1", "3.3.1-1"]
    assert codes(["[필수] 개인정보 수집·이용 동의", "수집 목적: 회원 관리", "수집 항목: 이름", "보유 기간: 회원 탈퇴 시까지"]) == ["3.1.1-1"]


NOTES = ("3.1.4-3", "3.2.3-1", "3.2.3-2", "3.2.3-3")


def test_UNCHECKED_NOTES_INTERNAL_catalog_has_reasons():
    items = {item["code"]: item for item in config.catalog()["isms_p_unchecked"]}
    assert all(items[code]["note"] for code in NOTES)
    assert config.catalog()["isms_p_mapping"]["version"] == "1.8.0"   # 기대값 변경(매핑 1.8.0, 2026-12-11 사용자 승인 재감사 R-16 — CMN-01-01 국외 연결은 그대로)


def test_UNCHECKED_NOTES_INTERNAL_only_in_internal_report():
    from fastapi.testclient import TestClient

    from app import main
    from app.services import ocr_provider
    from screens import standard_screen
    from test_api_e2e import ScreenOcr, analyse

    marker = "앱 접근권한 안내 화면의 사항"
    provider = ScreenOcr()
    ocr_provider.set_provider(provider)
    try:
        with TestClient(main.app, base_url="http://127.0.0.1", raise_server_exceptions=False) as client:
            _, analysis_id = analyse(client, provider, [standard_screen()])
            base = f"/api/v1/analyses/{analysis_id}/report"
            internal_html, internal_csv = client.get(base).text, client.get(base, params={"format": "csv"}).content.decode("utf-8-sig")
            client_html = client.get(base, params={"audience": "client"}).text
            client_csv = client.get(base, params={"format": "csv", "audience": "client"}).content.decode("utf-8-sig")
            assert marker in internal_html and marker in internal_csv
            assert marker not in client_html and marker not in client_csv
            assert all(code not in client_csv for code in NOTES)
    finally:
        ocr_provider.set_provider(None)
