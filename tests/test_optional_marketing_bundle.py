"""선택 동의 속 마케팅 묶음(유형 ID OPT-MKT-BUNDLE, 7단계, 2026-12-13 사용자 결정 — 평가용 세트 4 new_06·07·12).

원리: 선택(C형) 동의 하나에 홍보·판매 권유(마케팅) 목적과 그 밖의 처리 목적(서비스 개선·개발, 통계, 만족도 조사, 요청 응대·계약 이행, 사람 추천 기능 등)이
함께 있으면 CMN-05-03 미흡이다(법 제22조제1항 후단 제7호 — 홍보·판매 권유 목적의 처리는 다른 동의 사항과 구분해 동의받는다).
반례: 마케팅 목적만 있는 동의, 마케팅 활용 + 광고 수신 묶음(C5-01 이 지적 — 중복 지적 안 함), 마케팅을 위한 분석·통계·설문(수단),
마케팅이 없는 선택 동의, 목적마다 그 목적만 가리키는 동의 수단이 따로 있는 동의.
문구는 평가용·회귀 세트 캡처와 겹치지 않게 새로 지었다.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_consent_units import build

TAIL = ["수집 항목: 휴대전화번호, 이용 기록", "보유 기간: 동의 철회 시까지", "동의를 거부할 권리가 있습니다."]


def findings(header, purpose, label="수집 목적", tail=TAIL):
    lines = [header, f"{label}: {purpose}", *tail, "위 내용에 동의합니다"]
    view = build(lines, [(len(lines) - 1, [40.0], "checkbox")])
    return view, {f["rule_id"]: f for f in rule_engine.evaluate([view]) if f["consent_block_id"] == view.id}


BUNDLED = {
    "survey": ("[선택] 개인정보 수집·이용 동의", "신상품 홍보 문자 발송, 이용 만족도 조사", "만족도조사"),
    "numbered-development": ("[선택] 개인정보 추가 이용 동의", "1. 신규 예약 서비스 개발 2. 제휴 상품 광고 안내", "서비스개발"),
    "title-only-marketing": ("[선택] 맞춤형 광고 제공을 위한 앱 사용 기록 수집 동의", "화면 오류 점검과 기능 개선, 사용 통계 작성", "기능개선"),
    "people-recommendation": ("[선택] 관심사 정보 수집 동의", "동네 이웃 추천, 할인 행사 홍보 및 마케팅 활용", "이웃추천"),
    "contract": ("[선택] 체험단 정보 수집 동의", "경품 배송 및 마케팅 활용", "경품배송"),
    "joined-without-comma": ("[선택] 이용 기록 활용 동의", "마케팅 활용 및 서비스 품질 개선", "품질개선"),
}


@pytest.mark.parametrize("key", sorted(BUNDLED))
def test_OPT_MKT_BUNDLE_marketing_with_other_purpose_is_deficient(key):
    header, purpose, other = BUNDLED[key]
    view, found = findings(header, purpose)
    assert view.type == "C"
    finding = found["CMN-05-03"]
    assert finding["status"] == "deficient", finding["reason"]
    assert "제22조제1항" in finding["reason"] and other in finding["reason"].replace(" ", ""), finding["reason"]


def test_OPT_MKT_BUNDLE_third_party_purpose():
    """제3자 제공 동의의 제공 목적도 같다."""
    tail = ["제공받는 자: 주식회사 다라마(02-555-0101)", "제공 항목: 이름", "제공받는 자의 보유·이용 기간: 제공일부터 1년", "동의를 거부할 권리가 있습니다."]
    _, found = findings("[선택] 개인정보 제3자 제공 동의", "상담 신청 접수·처리, 보험 상품 홍보 및 마케팅 활용", "제공 목적", tail)
    assert found["CMN-05-03"]["status"] == "deficient", found["CMN-05-03"]["reason"]


SINGLE = {
    "marketing-only": ("[선택] 개인정보 마케팅 활용 동의", "신상품 홍보, 할인 행사 안내 및 마케팅 활용"),
    "analysis-for-marketing": ("[선택] 개인정보 마케팅 활용 동의", "구매 이력 분석을 통한 맞춤형 광고 제공, 마케팅 효과 분석 및 통계"),
    "survey-as-means": ("[선택] 개인정보 마케팅 활용 동의", "설문조사 결과를 활용한 맞춤형 광고 안내"),
    "no-marketing": ("[선택] 개인정보 수집·이용 동의", "이용 만족도 조사, 신규 서비스 개발"),
    "event-operation": ("[선택] 개인정보 수집·이용 동의", "이벤트 안내 및 경품 배송"),
    "demographic-segment": ("[선택] 개인정보 마케팅 활용 동의", "인구통계학적 분류와 거주 지역별 맞춤형 광고 안내"),
    "demographic-attribute": ("[선택] 개인정보 마케팅 활용 동의", "인구 통계 특성에 맞춘 신상품 홍보 및 마케팅 활용"),
    "research-center-name": ("[선택] 개인정보 마케팅 활용 동의", "피부연구소 신상품 홍보 및 마케팅 활용"),
    "personalized-is-not-marketing": ("[선택] 개인정보 수집·이용 동의", "맞춤형 콘텐츠 추천, 서비스 개선"),
}


@pytest.mark.parametrize("key", sorted(SINGLE))
def test_OPT_MKT_BUNDLE_counterexample_single_purpose(key):
    _, found = findings(*SINGLE[key])
    assert found["CMN-05-03"]["status"] == "conforming", found["CMN-05-03"]["reason"]


def test_OPT_MKT_BUNDLE_counterexample_processing_and_reception_stays_in_c5_01():
    """마케팅 활용 + 광고 수신 묶음은 C5-01 이 지적하고 CMN-05-03 은 중복 지적하지 않는다."""
    _, found = findings("[선택] 마케팅 활용 및 광고성 정보 수신 동의", "할인 행사 홍보 및 광고 문자 발송")
    assert found["C5-01"]["status"] == "deficient"
    assert found["CMN-05-03"]["status"] == "conforming", found["CMN-05-03"]["reason"]


def test_OPT_MKT_BUNDLE_counterexample_own_control_per_purpose():
    """목적마다 그 목적만 가리키는 동의 수단이 따로 있으면 묶음이 아니다."""
    lines = ["[선택] 이용 기록 수집·이용 동의", "수집 목적: 사용 통계 작성, 마케팅 활용", *TAIL, "사용 통계 작성에 동의합니다", "마케팅 활용에 동의합니다"]
    view = build(lines, [(5, [40.0], "checkbox"), (6, [40.0], "checkbox")])
    found = {f["rule_id"]: f for f in rule_engine.evaluate([view]) if f["consent_block_id"] == view.id}
    assert found["CMN-05-03"]["status"] == "conforming", found["CMN-05-03"]["reason"]


def test_OPT_MKT_BUNDLE_mandatory_consent_keeps_its_own_reason():
    """필수(B형) 동의의 마케팅 섞임은 기존 점검(mandatory_marketing)만 지적한다."""
    _, found = findings("[필수] 개인정보 수집·이용 동의", "이용 만족도 조사, 신상품 홍보 및 마케팅 활용")
    assert "선택 동의 하나에" not in found["CMN-05-03"]["reason"]
