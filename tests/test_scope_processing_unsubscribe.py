"""광고 수신을 받지 않는 처리 동의의 수신거부 방법은 '점검 안 함'이다(유형 ID SCOPE-UNSUB, 2026-12-27 사용자 지시 시범 적용 C-2).

원리: 수신거부 방법은 광고성 정보를 받겠다는 동의에서 알리는 것이다. 마케팅 목적의 개인정보 수집·이용처럼 광고 수신을 받지 않는 처리 동의에서 방법이 없다는 C5-05 확인필요는 화면과
보고서에서 '점검 안 함'으로 보인다. 저장된 상태와 사유 코드는 그대로다.
반례: 광고 수신 동의, 목적이나 본문에 광고 전송을 적은 처리 동의(수신을 함께 받음), 광고인지 알 수 없는 알림 수신 동의, 방법이 적혀 있으나 로그인이 필요한 동의는 그대로 보인다.
"""
from __future__ import annotations

import pytest

from app.services import review_scope
from pilot_screens import analyse, draw, finding, units
from test_scope_ad_reception_fields import KIND, REFUSAL, judged

ITEMS = ["수집 항목: 이름, 관심 분야", "보유 기간: 동의일로부터 1년", REFUSAL]


@pytest.mark.parametrize("lines", [
    ["[선택] 마케팅 목적의 개인정보 수집·이용 동의", "수집 목적: 맞춤형 광고 및 프로모션 기획에 활용", *ITEMS],
    ["[선택] 개인정보 마케팅 활용 동의", "수집 목적: 성향 분석을 통한 마케팅 활용", *ITEMS],
    ["(선택) 마케팅 활용을 위한 개인정보 처리 동의", "이용 목적: 광고 효과 분석, 마케팅 전략 수립", *ITEMS],
    ["[선택] 개인정보 마케팅 활용 동의", "수집 목적: 성향 분석을 통한 마케팅 활용", *ITEMS, "광고성 정보 수신 동의는 아래에서 따로 받습니다."],
], ids=["marketing_purpose", "use", "analysis", "separate_reception"])
def test_SCOPE_UNSUB_processing_consent_is_not_checked(lines, tmp_path, monkeypatch):
    found = judged(lines, tmp_path, monkeypatch, "C5-05")
    assert (found["status"], found["reason_codes"]) == ("needs_review", ["unsubscribe_missing"])   # 저장되는 상태와 사유 코드는 그대로다
    assert review_scope.not_checked(found) == KIND and not review_scope.unknown_causes(found)


@pytest.mark.parametrize("lines", [
    ["[선택] 광고성 정보 수신 동의", "문자로 새 강연 소식을 보내 드립니다.", REFUSAL],
    ["[선택] 개인정보 마케팅 활용 및 광고성 정보 수신 동의", "수집 목적: 성향 분석을 통한 마케팅 활용", *ITEMS],
    ["[선택] 마케팅 목적의 개인정보 수집·이용 동의", "수집 목적: 새 강연 광고성 정보 전송", *ITEMS],
    ["[선택] 마케팅 목적의 개인정보 수집·이용 동의", "수집 목적: 할인 소식 문자 발송", *ITEMS],
    ["[선택] 개인정보 마케팅 활용 동의", "수집 목적: 성향 분석을 통한 마케팅 활용", *ITEMS, "할인 행사를 이메일로 보내 드립니다."],
    ["[선택] 강연 예약 안내 문자 수신 동의", "강연 전날 예약 확인 문자를 보내 드립니다.", REFUSAL],
], ids=["reception", "both", "purpose_sends", "purpose_texts", "body_sends", "transaction"])
def test_SCOPE_UNSUB_consents_that_may_bring_ads_stay_open(lines, tmp_path, monkeypatch):
    found = judged(lines, tmp_path, monkeypatch, "C5-05")
    assert found["reason_codes"] == ["unsubscribe_missing"] and review_scope.not_checked(found) is None and review_scope.look_at(found), (found["status"], found.get("review_causes"))


def test_SCOPE_UNSUB_list_line_points_to_the_detail_screen(tmp_path, monkeypatch):
    """목록 줄만 보이면 본문이 광고를 보내는지 모른다. 상세 화면에 있는 내용으로 둔다."""
    result = analyse(draw([(title, {"box": "unchecked", "gap": 10}) for title in ("[선택] 개인정보 마케팅 활용 동의 >", "[필수] 회원 정보 수집·이용 동의 >")], step=3.0), tmp_path, monkeypatch)
    assert review_scope.not_checked(finding(result, units(result)[0], "C5-05")) == "detail_screen"


def test_SCOPE_UNSUB_difficult_method_stays_open(tmp_path, monkeypatch):
    lines = ["[선택] 개인정보 마케팅 활용 동의", "수집 목적: 성향 분석을 통한 마케팅 활용", *ITEMS, "동의 철회: 누리집에 로그인한 뒤 마이페이지에서 철회할 수 있습니다."]
    found = judged(lines, tmp_path, monkeypatch, "C5-05")
    assert found["reason_codes"] == ["unsubscribe_ease"] and review_scope.not_checked(found) is None
