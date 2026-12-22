"""전송매체가 하나도 없는 광고 수신 동의 → C5-03 확인필요(유형 ID MEDIA-NONE-RECEPTION, 2026-12-21 사용자 결정 A3 ⑤ — s5_11).

원리: 광고 수신 동의(수신 동의 제목·문구, 또는 목적 칸의 광고 전송)에 전송매체가 하나도 없으면 매체별 선택을 볼 수 없으므로 C5-03 도 확인필요(권고 문체)이고
질의는 C5-02 기준 5와 같다. 항목 칸의 '이메일 주소'·'휴대전화번호'는 수집 항목이지 전송매체 고지가 아니다.
반례: 광고 전송·수신을 말하지 않는 마케팅 활용(처리) 동의는 매체를 볼 대상이 아니라 2026-12-11 결정 ②대로 적합 + 사실 사유(확정 판정 mobile_beauty_trial_marketing_01 C5-03 적합).
항목 칸이라도 '문자 수신 동의 여부'처럼 수신 동의를 적은 것은 매체 고지다.
"""
from __future__ import annotations

import pytest

from test_consent_units import build, finding

QUESTION = "어떤 전송매체(문자·이메일·앱 푸시 등)로 광고를 보내는지"
END = ["보유 기간: 동의 철회 시까지", "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다."]
VARIANTS = {
    "reception_title": ["[선택] 광고성 정보 수신 동의", "신상품 할인 소식을 보내드립니다.", *END],
    "contact_items": ["[선택] 광고성 정보 수신 동의", "이용 목적: 신상품 소식 안내", "수집 항목: 이름, 이메일 주소, 휴대전화번호", *END],
    "purpose_transmission": ["[선택] 개인정보 수집·이용 동의", "이용 목적: 할인 행사 광고성 정보 전송", "수집 항목: 이름, 전자우편 주소", *END],
}


@pytest.mark.parametrize("name", sorted(VARIANTS))
def test_MEDIA_NONE_RECEPTION_needs_review_with_same_question(name):
    view = build(VARIANTS[name], [(0, [40.0], "checkbox")])
    result = finding(view, "C5-03")
    assert result["status"] == "needs_review" and result["reason_codes"] == ["media_none"], result
    assert any(QUESTION in question for question in result["audit_questions"]) and "권고" in result["reason"]
    if name != "purpose_transmission":   # 목적 칸에만 광고 전송이 있는 처리 동의는 C5-02 가 '광고' 표시 누락(미흡)으로 본다
        assert "media_missing" in finding(view, "C5-02")["reason_codes"]


@pytest.mark.parametrize("purpose", ["이용 목적: 마케팅 활용 및 이용 통계 분석", "이용 목적: 회원 성향 분석을 통한 마케팅 활용", "이용 목적: 마케팅 활용을 위한 상품 기획"])
def test_MEDIA_NONE_RECEPTION_counterexample_processing_only(purpose):
    result = finding(build(["[선택] 개인정보 마케팅 활용 동의", purpose, "수집 항목: 이름, 나이대", *END], [(0, [40.0], "checkbox")]), "C5-03")
    assert result["status"] == "conforming" and result["reason_codes"] == ["media_none"], result


@pytest.mark.parametrize("line", ["신상품 광고를 이메일로 보내드립니다.", "수집 항목: 문자 수신 동의 여부", "이용 목적: 앱 푸시를 통한 할인 광고 전송"])
def test_MEDIA_NONE_RECEPTION_counterexample_one_medium(line):
    assert finding(build(["[선택] 광고성 정보 수신 동의", line, *END], [(0, [40.0], "checkbox")]), "C5-03")["status"] == "conforming"


@pytest.mark.parametrize("line", ["신상품 광고를 이메일로 보내드립니다.", "할인 소식을 앱 푸시로 보내드립니다."])
def test_MEDIA_NONE_RECEPTION_does_not_loosen_bundled_media(line):
    """매체가 하나라도 적혀 있으면 묶음 판단은 기존대로다 — 항목 칸의 연락처를 뺀다고 여러 매체 묶음(확인필요)이 적합으로 바뀌지 않는다."""
    result = finding(build(["[선택] 광고성 정보 수신 동의", line, "수집 항목: 이름, 휴대전화번호", *END], [(0, [40.0], "checkbox")]), "C5-03")
    assert result["status"] == "needs_review" and result["reason_codes"] == ["multi_media"], result


# ---- MEDIA-ITEMS-NOT-NOTICE(2026-12-22 사용자 결정 A3): C5-02 기준 5도 C5-03 과 같은 매체 판단을 쓴다 ----------------------------------------
@pytest.mark.parametrize("items", ["수집 항목: 이름, 이메일 주소", "수집 항목: 휴대폰 번호, 생년월일", "수집 항목: 전자우편 주소, 전화번호, 관심 분야"])
def test_MEDIA_ITEMS_NOT_NOTICE_contact_items_are_not_media(items):
    view = build(["[선택] 광고성 정보 수신 동의", "이용 목적: 계절 상품 소식 안내", items, *END], [(0, [40.0], "checkbox")])
    result = finding(view, "C5-02")
    assert result["status"] == "needs_review" and result["reason_codes"] == ["media_missing"], result
    assert any(QUESTION in question for question in result["audit_questions"])
    assert finding(view, "C5-03")["status"] == "needs_review"


@pytest.mark.parametrize("lines", [["이용 목적: 계절 상품 소식을 문자로 안내", "수집 항목: 휴대전화번호"], ["이용 목적: 계절 상품 소식 안내", "수집 항목: 이메일 주소, 이메일 수신 동의 여부"],
                                   ["이용 목적: 계절 상품 소식 안내", "수집 항목: 이름", "소식은 앱 푸시로 보내드립니다."]])
def test_MEDIA_ITEMS_NOT_NOTICE_counterexample_media_told(lines):
    view = build(["[선택] 광고성 정보 수신 동의", *lines, *END], [(0, [40.0], "checkbox")])
    assert finding(view, "C5-02")["status"] == "conforming", finding(view, "C5-02")
