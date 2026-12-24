"""양호 HTML: 어느 분석으로 만들었는지(HTML-SOURCE, 묶음 4-6, IA-89)와 점검한 동의가 없는 화면(HTML-NOTHING-ASSESSED, 묶음 4-7). 2026-12-24 사용자 지시. OCR 없음."""
from __future__ import annotations

import re

import pytest

from html_maker import consent, maker  # noqa: F401 (fixture)
from screens import Screen
from test_api_e2e import client, ocr  # noqa: F401 (fixture)

ONE = consent("[선택] 텃밭 분양 의견 정보 수집·이용 동의", "수집 목적: 분양 만족도 조사", "수집 항목: 이름", "보유 기간: 조사 종료일로부터 1개월", "동의를 거부하실 수 있습니다.")
NOTICE = consent("[안내] 텃밭 이용 개인정보 처리 안내", "처리 목적: 텃밭 이용료 정산", "처리 항목: 이름, 계좌번호", "보유 기간: 정산 완료일로부터 1개월", "법적 근거: 개인정보 보호법 제15조제1항제4호", control=False)
SHARE = consent("[선택] 개인정보 제3자 제공 동의", "제공받는 자: 주식회사 흙내음(02-000-0000)", "제공 목적: 모종 배송", "제공 항목: 이름, 주소", "제공받는 자의 보유 기간: 배송 완료일로부터 1개월")


@pytest.mark.parametrize("image", [ONE, NOTICE, SHARE])
def test_HTML_SOURCE_footer_has_the_result_hash(image, maker):  # noqa: F811
    maker.start(image)
    digest = maker.client.get(maker.base).json()["result_hash"]
    first, second = maker.make(), maker.make()
    assert f"분석 결과 {digest[:12]}" in first.footer and digest not in first.html and first.html == second.html
    assert not re.search(r"20\d\d[-./]\d", first.footer)   # 생성 시각은 넣지 않는다


def test_HTML_SOURCE_hash_follows_the_analysis(maker):  # noqa: F811
    """글자를 고쳐 결과가 달라지면 바닥글도 달라진다"""
    maker.start(ONE)
    before = maker.make().footer
    region = next(item for item in maker.client.get(f"{maker.base}/regions", params={"limit": 500}).json()["data"] if "만족도" in item["text"])
    assert maker.client.post(f"{maker.base}/corrections", json={"region_id": region["id"], "patch": {"text": "수집 목적: 분양 의견 청취"}, "rerun_rules": True}).status_code == 202
    after = maker.make()
    assert after.footer != before and maker.client.get(maker.base).json()["result_hash"][:12] in after.footer


def nothing() -> dict[str, Screen]:
    empty = Screen(width=800, height=500)
    shop = Screen(width=800, height=500)
    for value in ("오늘의 텃밭 소식", "상추 모종이 들어왔습니다.", "주말 개장 시간은 10시입니다."):
        shop.text(value)
    terms = consent("[필수] 텃밭 이용약관 동의", "제1조 (목적) 이 약관은 텃밭 이용 조건을 정합니다.")
    return {"no-text": empty, "no-consent": shop, "terms-only": terms}


@pytest.mark.parametrize("name", ["no-text", "no-consent", "terms-only"])
@pytest.mark.parametrize("case_id", [None, "C-1", "A-1"])
def test_HTML_NOTHING_ASSESSED_is_refused_with_the_reason(name, case_id, maker):  # noqa: F811
    maker.start(nothing()[name])
    assert "no_assessed_block" in [notice["code"] for notice in maker.client.get(maker.base).json()["notices"]]
    target = {"target_case_id": case_id} if case_id else {}
    for response in (maker.post(**target), maker.client.get(f"{maker.base}/html-fields", params=target)):
        body = response.json()
        assert response.status_code == 409 and body["title"] == "no_assessed_block" and "점검한 동의" in body["detail"], body


def test_HTML_NOTHING_ASSESSED_counterexample_one_consent_is_enough(maker):  # noqa: F811
    s = consent("[필수] 텃밭 이용약관 동의", "제1조 (목적) 이 약관은 텃밭 이용 조건을 정합니다.")
    s.separator()
    s.checkbox("unchecked", size=24)
    s.text("[선택] 텃밭 분양 의견 정보 수집·이용 동의", x=86, size=24)
    for value in ("수집 목적: 분양 만족도 조사", "수집 항목: 이름", "보유 기간: 조사 종료일로부터 1개월"):
        s.text(value, size=22)
    maker.start(s)
    assert "분양 만족도 조사" in maker.make().body
