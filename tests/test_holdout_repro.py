"""첫 미사용 평가용 측정(2026-11-22)에서 나온 도구 오류를 합성 화면으로 재현해 고정한다(OCR 없음).

평가용 이미지·문구를 쓰지 않고 같은 실패 유형을 새 문장으로 만든다(평가용으로 튜닝하지 않음, CLAUDE.md 검수 판정 회귀 루프).
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_rule_and_html import make_block, status_of


def _findings(lines, **kwargs):
    block = make_block(lines, **kwargs)
    return block, rule_engine.evaluate([block])


# 1. 잘못된 위반(C5-08): 이벤트 응모 안내의 '안내 문자 … 문자 수신 후'를 광고 수신으로 보고 마케팅 필수 동의로 라우팅했다.
EVENT_NOTICE = [
    "필수 개인정보 수집·이용에 동의한 것으로 봅니다. 동의하지 않으면 응모를 취소할 수 있습니다.",
    "당첨자에게는 등록하신 연락처로 경품 발송 안내 문자를 보내드립니다.",
    "문자 수신 후 7일 이내 배송지를 입력하지 않으면 당첨이 취소됩니다.",
]


def test_event_notice_sms_after_receipt_is_not_marketing():
    block, findings = _findings(EVENT_NOTICE)
    assert "marketing" not in block.areas
    assert not [f for f in findings if f["status"] == "violation"]
    assert not [f for f in findings if f["rule_id"].startswith("C5-") and f["status"] != "not_applicable"]


@pytest.mark.parametrize("line", [
    "[선택] SMS 수신 동의",
    "문자 수신에 동의합니다.",
    "이메일·문자 등을 통한 광고 수신 동의",
    "앱푸시 수신 동의(선택)",
])
def test_real_reception_consent_still_marketing(line):
    block = make_block([line, "목적: 이벤트 및 혜택 안내"], checked=False)
    assert "marketing" in block.areas


# ⚠5 기준(2026-11-22): 이벤트·경품 응모의 접수·추첨·당첨 안내·경품 지급 = 계약 이행(안내문 대상, CMN-01-01 미흡). 광고·타깃팅 활용은 제외.
@pytest.mark.parametrize("purpose", [
    "이벤트 당첨자 추첨 및 경품 발송",
    "경품 지급을 위한 당첨자 안내",
    "체험단 응모 접수 및 당첨자 선정",
])
def test_event_giveaway_purpose_is_contract(purpose):
    lines = ["[필수] 이벤트 응모 개인정보 수집·이용 동의", f"수집 목적: {purpose}", "수집 항목: 이름, 휴대전화번호", "보유 기간: 경품 발송 완료 후 지체 없이 파기"]
    _, findings = _findings(lines, checked=False)
    assert status_of(findings, "CMN-01-01") == "deficient"


def test_event_purpose_used_for_ads_is_not_contract():
    lines = ["[선택] 이벤트 정보 및 광고성 정보 수신 동의", "수집 목적: 이벤트 응모 이력을 활용한 맞춤 광고 발송", "수집 항목: 이름, 휴대전화번호",
             "보유 기간: 동의 철회 시까지", "동의를 거부할 권리가 있으며, 거부 시 이벤트 안내를 받을 수 없습니다."]
    _, findings = _findings(lines, checked=False)
    assert status_of(findings, "CMN-01-01") != "deficient"  # 광고·타깃팅 활용은 별도 동의(선택) 대상


# 2. 안내문 전환 예외 미적용: 신청 서비스(입고 알림)·구매 연락 목적이 계약 이행으로 인식되지 않아 CMN-01-01 이 확인필요에 머물고,
#    그래서 거부권·강조 누락(CMN-02-02·CMN-04-01)을 미흡으로 냈다.
@pytest.mark.parametrize("purpose", ["입고 알림 서비스 제공", "예약 상품 구매를 위한 연락", "주문 접수 및 배송 안내", "가격 변동 알림 발송"])
def test_requested_service_purpose_is_notice_bound(purpose):
    lines = ["[필수] 개인정보 수집·이용 동의", "항목: 휴대폰 번호", f"목적: {purpose}", "보유 기간: 신청일로부터 60일 보관 후 파기"]
    block, findings = _findings(lines, checked=False)
    assert rule_engine.should_be_notice(block)
    assert status_of(findings, "CMN-01-01") == "deficient"
    assert status_of(findings, "CMN-02-02") == "not_applicable" and status_of(findings, "CMN-04-01") == "not_applicable"


@pytest.mark.parametrize("lines", [
    ["[선택] 신상품 알림 및 광고성 정보 수신 동의", "목적: 신상품·이벤트 혜택 알림 발송", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"],
    ["[필수] 개인정보 수집·이용 동의", "목적: 고객 구매 성향 분석", "항목: 구매 이력", "보유 기간: 회원 탈퇴 시까지"],
])
def test_marketing_or_analysis_purpose_is_not_notice_bound(lines):
    block, _ = _findings(lines, checked=False)
    assert not rule_engine.should_be_notice(block)


# 3. 조각 블록: 앞 동의의 거부 안내 문단·입력란·페이지 제목·유의사항이 별도 블록이 되어 '필수 고지사항을 찾지 못함' 미흡을 냈다.
#    (5번 판독 문제도 같은 원인: 표 아래 거부권 문장이 다음 블록으로 떨어져 앞 블록에서 거부권을 찾지 못함)
from app.services import pipeline  # noqa: E402

MARKETING_TABLE = ["마케팅 정보 수신 동의", "목적: 신상품 및 행사 안내", "항목: 이메일, 휴대폰 번호", "보유 기간: 동의 철회 시까지"]


def _views(*blocks):
    return [make_block(lines, index=i, **kw) for i, (lines, kw) in enumerate(blocks)]


def test_refusal_paragraph_fragment_is_merged_into_previous_block():
    views = _views((MARKETING_TABLE, {}), (["고객님은 동의를 거부할 권리가 있으며, 거부 시 행사 안내를 받으실 수 없습니다.", "이용약관 | 개인정보처리방침"], {}))
    pipeline.mark_fragments(views)
    first, fragment = views
    assert fragment.skip_reason and "조각" in fragment.skip_reason
    assert rule_engine.has_slot(first, "refusal_right")
    findings = rule_engine.evaluate(views)
    assert not [f for f in findings if f["consent_block_id"] == fragment.id and f["status"] in ("violation", "deficient")]
    assert status_of(findings, "CMN-02-02", first.id) != "deficient"


def test_deemed_consent_fragment_is_merged():
    notice = ["개인정보 수집 및 이용 안내", "목적: 체험단 운영 및 당첨자 연락", "항목: 이름, 전화번호", "기간: 응모 후 3개월 보관 후 파기"]
    views = _views((notice, {}), (["응모하시면 필수 개인정보 수집 및 이용에 동의한 것으로 봅니다. 동의하지 않으면 응모를 취소할 수 있습니다."], {}))
    pipeline.mark_fragments(views)
    assert views[1].skip_reason


def test_input_prompt_block_is_excluded():
    views = _views((MARKETING_TABLE, {"checked": False}), (["추천인 코드를 입력해 주세요.(선택)", "코드 입력"], {}))
    pipeline.mark_fragments(views)
    assert views[1].skip_reason and "입력" in views[1].skip_reason


def test_notice_block_without_privacy_wording_is_excluded():
    views = _views((["회원가입", "이메일", "예) name@example.com"], {}), (MARKETING_TABLE, {"checked": False}), (["유의사항", "신청 내역은 마이페이지에서 확인하실 수 있습니다."], {}))
    pipeline.mark_fragments(views)
    assert views[0].skip_reason and views[2].skip_reason and not views[1].skip_reason


@pytest.mark.parametrize("lines", [
    ["[선택] 광고성 정보 수신 동의", "고객님은 동의를 거부할 권리가 있으며 거부해도 서비스 이용이 가능합니다."],   # 제목·컨트롤이 있는 독립 동의
    ["개인정보 수집·이용 안내", "목적: 상담 회신", "항목: 이름", "보유 기간: 상담 종료 후 1년"],              # 개인정보 안내문
])
def test_real_blocks_are_not_fragments(lines):
    views = _views((MARKETING_TABLE, {}), (lines, {"checked": False} if "동의" in lines[0] else {}))
    pipeline.mark_fragments(views)
    assert not views[1].skip_reason


def test_shared_refusal_at_bottom_still_applies_to_all_blocks():
    views = _views((MARKETING_TABLE, {"checked": False}), (["[선택] 제3자 제공 동의", "제공받는 자: 가나다 주식회사", "목적: 제휴 서비스"], {"checked": False}),
                   (["위 동의를 거부하실 수 있으나, 거부 시 해당 서비스를 이용하실 수 없습니다."], {}))
    pipeline.mark_fragments(views)
    assert rule_engine.has_slot(views[0], "refusal_right") and rule_engine.has_slot(views[1], "refusal_right")


# 4. 잘못된 라우팅: 수신 동의 상세 팝업의 제목 줄이 따로 블록이 되면 A형 마케팅(A-7·A-8, 처리결과 통지 등)으로 평가되고,
#    표 블록은 제목('야간 … 수신')을 잃어 야간 전용 동의인데도 '별도 동의 수단 없음'(C5-04 미흡)이 났다.
NIGHT_TITLE = ["야간 광고성 문자 수신"]
NIGHT_TABLE = ["목적: 신상품·행사 안내 및 마케팅 활동", "항목: 휴대폰 번호", "보유 기간: 선택 동의 철회 시까지", "발송 채널: 문자", "발송 시간: 21시~08시",
               "고객님은 동의를 거부할 권리가 있으며, 거부 시 야간 행사 안내를 받을 수 없습니다."]


def test_popup_title_block_is_excluded_and_passed_as_context():
    views = _views((NIGHT_TITLE, {}), (NIGHT_TABLE, {}))
    pipeline.mark_fragments(views)
    title, table = views
    assert title.skip_reason
    assert title.header_text in table.context_titles
    findings = rule_engine.evaluate(views)
    assert not [f for f in findings if f["consent_block_id"] == title.id and f["status"] in ("violation", "deficient")]
    assert status_of(findings, "C5-04", table.id) != "deficient"  # 야간 전용 동의의 상세 화면


def test_night_mention_without_dedicated_consent_still_deficient():
    views = _views((["[선택] 마케팅 정보 수신 동의", "목적: 신상품 안내", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지", "야간(21시~08시)에도 문자로 발송될 수 있습니다."], {"checked": False}),)
    pipeline.mark_fragments(views)
    assert status_of(rule_engine.evaluate(views), "C5-04") == "violation"  # R2-c Q6(2026-11-22): 배치 3 Q9 '미흡' → 위반


# 5. 유형 오분류: 체크박스 없는 제3자 제공 상세 팝업(제목이 '…제3자 이용…'으로 잘림)을 안내문(A형, 일반 수집·이용)으로 분류했다.
#    제3자 제공은 동의가 원칙이고(법 제17조제1항제1호) 법적 근거 문구가 없으면 동의 문서로 본다.
THIRD_POPUP = ["가나페이 개인정보 제3자 이용…", "제공 업체(제휴사): 주식회사 가나다", "제공 이용 목적: 가나페이 서비스 이용을 위한 회원 연동",
               "제공 항목: 회원번호, 연계정보(CI)", "제공 기간: 가나페이 서비스 해지 시까지"]


def test_third_party_popup_without_control_is_consent_of_unknown_type():
    # 2026-11-22 사용자 결정 4-2: 필수·선택 표시가 없으면 필수로 가정하지 않고 '유형 미상'. 공통 규칙은 평가한다.
    block = make_block(THIRD_POPUP)
    assert "third_party" in block.areas and block.type_source == "unknown_type"
    assert {"recipient", "provision_purpose", "retention_period"} <= set(block.slots)
    findings = rule_engine.evaluate([block])
    assert not [f for f in findings if f["rule_id"] == "A1-02" and f["status"] in ("violation", "deficient")]
    assert status_of(findings, "C3-01") == "deficient"  # '제공기간' 라벨(제공받는 자의 보유·이용 기간이 아님)·거부권 없음 — 필수·선택 공통


def test_unknown_type_defers_type_dependent_rules():
    block = make_block([*THIRD_POPUP, "동의하지 않으시면 가나페이 회원가입을 하실 수 없습니다."])
    findings = rule_engine.evaluate([block])
    coercion = [f for f in findings if f["rule_id"] == "C3-03"][0]
    assert coercion["status"] == "needs_review" and "유형 미상" in coercion["reason"]
    assert any("필수 동의인지 선택 동의인지" in q for q in coercion["audit_questions"])


def test_marked_third_party_consent_keeps_its_type():
    block = make_block(["[선택] 개인정보 제3자 제공 동의", *THIRD_POPUP[1:], "동의하지 않으시면 가나페이 회원가입을 하실 수 없습니다."], checked=False)
    assert block.type == "C" and block.type_source != "unknown_type"
    assert status_of(rule_engine.evaluate([block]), "C3-03") == "violation"


def test_legal_third_party_notice_stays_notice():
    lines = ["개인정보 제3자 제공 안내", "제공받는 자: 관할 세무서", "제공 목적: 국세기본법에 따른 자료 제출", "제공 항목: 이름, 거래 내역", "법적 근거: 국세기본법 제85조"]
    assert make_block(lines).type == "A"


def test_consignment_vendor_label_is_not_third_party():
    lines = ["개인정보 처리 위탁 안내", "수탁 업체: 주식회사 배송", "위탁 업무: 상품 배송", "서비스 제공 업체 변경 시 홈페이지에 공지합니다"]
    assert "third_party" not in make_block(lines).areas


# 보유기간의 법령 보존 단서(R2-c 기준 중 2026-11-22 확정분). 개발용 web_aladin_table_required 기대 판정 변경(기준 변경)에 맞춰 먼저 구현한다.
@pytest.mark.parametrize("value, gaps", [
    ("정보제공 동의일로부터 회원탈퇴 및 동의 철회 시(단, 다른 관계법령에 특별한 규정이 있을 경우 관련 법령에 따라 보관)", []),
    ("동의 후 3개월 보관 후 파기(단, 관계법령에 특별한 규정이 있을 경우 관련 법령에 따라 보관)", []),
    ("회원 탈퇴 시까지(단 관계 법령에 따름)", []),
    ("회원탈퇴시까지 (단, 관계 법령에 따름) 회원탈퇴시까지 (단, 관계법령에 따름)", []),   # 표의 여러 행마다 단서
    ("회원탈퇴 시 또는 관계 법령에 따른 보존기간", ["법률명", "기간", "기산점"]),   # '또는' 대등 나열은 미흡 유지
    ("관련 법령에 따라 보관", ["법률명", "기간", "기산점"]),                       # 법령 보존이 전부
])
def test_law_retention_proviso(value, gaps):
    assert rule_engine.retention_gaps(value) == gaps


def test_proviso_does_not_hide_purpose_achieved_main_clause():
    value = "이용 목적 달성 시(단, 관계 법령에 따라 보관)"
    # 주 문장 기준으로 목적 달성 부분을 찾는다. 판정은 2026-12-12 사용자 결정부터 적합(이전 확인필요) — 2026-12-13 주석 변경, 단언은 그대로
    assert rule_engine.retention_gaps(value) == [] and rule_engine.purpose_achieved_parts(value)


# ---- 2026-11-22 2차: 회귀 세트(analysed) 실제 화면 원인 분석 결과를 합성으로 재현 ----
def _with_far_control(view, y=900.0):
    """화면 아래쪽의 버튼(맨 위로 가기 ↑ 등)이 원형 컨트롤로 잡힌 경우."""
    view.controls.append({"id": f"{view.id}-far", "asset_id": "asset-0", "page_index": 0, "kind": "control", "text": "", "confidence": 1.0,
                          "bbox": [800.0, y, 840.0, y + 40], "vy1": y, "vy2": y + 40, "visual_features": {"checked": None, "control_type": "round"}})
    return view


def test_deemed_sentence_split_across_lines_is_continuation():
    # 원인 A: '…동의하신 것으로' / '간주됩니다' 처럼 간주 문장이 줄바꿈되면 제목 줄만 보고는 이어지는 문단인지 몰랐다.
    notice = ["개인정보 수집 및 이용 안내", "목적: 체험단 운영 및 당첨자 연락", "항목: 이름, 전화번호", "기간: 응모 후 3개월 보관 후 파기"]
    views = _views((notice, {}), (["필수 개인정보 수집 및 이용에 동의하신 것으로", "간주됩니다. 동의하지 않으실 경우 응모를 취소할 수 있습니다."], {}))
    pipeline.mark_fragments(views)
    assert views[1].skip_reason


def test_refusal_paragraph_with_far_scroll_button_is_continuation():
    # 원인 B: 거부 문단 블록 아래쪽의 '맨 위로' 버튼이 원형 컨트롤로 잡혀 동의 블록으로 보였다.
    views = _views((MARKETING_TABLE, {}), (["고객님은 동의를 거부할 권리가 있으며, 거부 시 행사 안내를 받을 수 없습니다.", "이용약관 | 개인정보처리방침"], {}))
    _with_far_control(views[1])
    pipeline.mark_fragments(views)
    assert views[1].skip_reason and rule_engine.has_slot(views[0], "refusal_right")


def test_control_next_to_title_keeps_block():
    views = _views((MARKETING_TABLE, {}), (["고객님은 동의를 거부할 권리가 있으며, 거부해도 서비스를 이용할 수 있습니다."], {"checked": False}))
    pipeline.mark_fragments(views)
    assert not views[1].skip_reason  # 제목 줄 옆 체크박스는 동의 수단


def test_marked_refusal_sentence_is_continuation():
    # 원인 C-3: '(선택)-문자에 동의하지 않으실 경우 …' 처럼 표시가 앞에 붙은 거부 안내 문단
    views = _views((NIGHT_TITLE + NIGHT_TABLE, {}), (["(선택)-문자에 동의하지 않으실 경우 야간 문자 발송이 제한될 수 있습니다."], {}))
    pipeline.mark_fragments(views)
    assert views[1].skip_reason


def test_split_table_continuation_gets_previous_title_as_context():
    # 원인 C-2: 표가 행 중간에서 나뉘어 둘째 블록 제목이 '선택 동의 철회 시까지'(앞 행의 값)가 되고 야간 제목을 잃었다.
    first = ["야간 광고성 문자 수신", "목적: 행사 안내 및 마케팅 활동", "항목: 휴대전화번호", "보유 기간: 회원 탈퇴 시 또는"]
    second = ["선택 동의 철회 시까지", "발송 채널: 문자", "발송 시간: 21시~08시", "고객님은 동의를 거부할 권리가 있으며, 거부 시 야간 행사 안내를 받을 수 없습니다."]
    views = _views((first, {}), (second, {}))
    pipeline.mark_fragments(views)
    assert "야간 광고성 문자 수신" in views[1].context_titles
    findings = rule_engine.evaluate(views)
    assert not [f for f in findings if f["rule_id"] == "C5-04" and f["status"] == "deficient"]


def test_marketing_consent_detail_is_not_result_notice():
    # 원인 C-1: 체크박스 없는 수신 동의 상세(목적·항목·보유기간 표)가 A형 마케팅으로 분류돼 처리결과 통지(A-8) 규칙이 적용됐다.
    block = make_block(["마케팅 정보 수신", "목적: 행사 안내 및 마케팅 활동", "항목: 휴대전화번호", "보유 기간: 동의 철회 시까지"])
    assert "A-8" not in block.case_ids
    notice = make_block(["광고성 정보 수신거부 처리결과 안내", "전송자: 가나다몰", "처리 일자: 2026-01-01", "처리 결과: 수신거부 완료"])
    assert "A-8" in notice.case_ids


# 원인 D(23번): 표의 일반 값(제공 항목)이 라벨보다 '연한 회색'인데, 색 차이(ΔE 20 이상)와 약간 두꺼운 획(1.05배)이 합쳐져
# 약한 강조 두 가지(combined)로 강조 표시로 판정됐다. 연한 색은 강조가 아니다(진하거나 채도가 높아야 강조).
from app.services.image_features import LineMetrics, emphasis_features  # noqa: E402
from app import config as app_config  # noqa: E402

BASE = {"font_height": 10.6, "stroke_ratio": 0.2, "text_lab": (25.0, 0.0, 0.0), "background_lab": (100.0, 0.0, 0.0)}


def _soft(text_lab, stroke=0.2112):
    return emphasis_features(LineMetrics(font_height_px=10.3, stroke_ratio=stroke, text_lab=text_lab), BASE, app_config.thresholds()["emphasis"])


def test_lighter_grey_value_is_not_combined_emphasis():
    features = _soft((47.0, 0.0, 0.0))  # 라벨(L 25)보다 연한 회색, ΔE 22
    assert not features["combined_emphasis"] and not features["is_emphasized"]


@pytest.mark.parametrize("text_lab", [(3.0, 0.0, 0.0), (30.0, 12.0, -20.0)])  # 더 진한 글자, 채도 있는 글자(파랑 계열)
def test_darker_or_coloured_value_can_be_combined_emphasis(text_lab):
    assert _soft(text_lab)["combined_emphasis"]
