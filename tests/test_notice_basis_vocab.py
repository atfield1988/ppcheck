"""평가용 2차 남은 오탐(web_vendor_*) 원리 테스트 — 2026-11-24.

원리(유형 ID):
- refusal_object_sentence: '…(수집·이용·제공 등)을 거부할 수 있(습니다|으나|으며)'처럼 처리 행위를 목적어로 둔 거부 문장은 동의 거부권 고지다.
  지금까지는 '동의를 거부할 수'·'거부할 권리'만 거부권으로 읽어 이 문장이 있어도 '동의 거부권 없음'(CMN-02-02 미흡)으로 판정했다.
  반례: 광고 '수신을 거부할 수'(수신거부 안내)·권리 행사 '요구를 거부할 수'(회사가 거절)는 거부권이 아니다.
- basis_contract_negotiation: 정보주체가 제안·신청한 거래(입점·제휴·납품·공급·입찰 등)의 협의·상담·검토는 계약을 체결하는 과정에서
  정보주체의 요청에 따른 조치(법 제15조제1항제4호 후단)다 → 안내문 전환 대상(CMN-01-01 미흡). 거래 명사 없이 '상담'만 있으면 아님.
- basis_legal_vocab: '법규'는 '법령'과 같고, 고시(행정규칙)에 따른 처리도 법령상 의무다('관계 법규상 의무 준수', '○○ 고시에 따른').
- ocr_underline_jongseong: 밑줄이 글자 바로 아래 붙으면 받침 없는 '시'가 '식'으로 읽힌다(실측: 밑줄 친 '고시' → '고식'). 법령 문맥
  ('고식에 따른·의한·근거')에서만 '고시'로 되돌린다. '방식에 따른'·'형식에 따른'은 그대로.

문구는 원래 캡처 문구와 겹치지 않게 지었다(OCR 없음, 영역 좌표를 직접 만든다). 고치기 전 실패 기록: docs/metrics/history.md 2026-11-24 남은 오탐 절.
"""
from __future__ import annotations

import pytest

from app.services.textnorm import compact
from test_structure_units import block_findings, run, status

REFUSAL_MISSING = "동의 거부권"


def _refusal_missing(findings, view) -> bool:
    return any(f["rule_id"] == "CMN-02-02" and f["status"] == "deficient" and REFUSAL_MISSING in f["reason"] for f in block_findings(findings, view))


# ---- refusal_object_sentence ----------------------------------------------------------------------------------
REFUSAL_SENTENCES = [
    "회원님은 위 개인정보의 수집·이용을 거부할 수 있습니다. 다만 거부 시 맞춤 추천을 받을 수 없습니다.",
    "고객은 위치정보 제공을 거부하실 수 있으며, 거부하시면 주변 매장 안내가 제한됩니다.",
    "이용자는 개인정보 처리를 거부할 수 있고 거부해도 기본 서비스는 이용할 수 있습니다.",
    "상기 정보의 활용을 거부할 권리가 있으나 거부 시 이벤트 응모가 어렵습니다.",
]


@pytest.mark.parametrize("sentence", REFUSAL_SENTENCES)
def test_refusal_object_sentence_is_refusal_right(sentence):
    views, findings = run([["[선택] 맞춤 추천 정보 수집·이용 동의", "수집 목적: 구매 성향 분석 및 맞춤 상품 추천", "수집 항목: 구매 이력, 관심 분야",
                            "보유 기간: 동의 철회 시까지", sentence]])
    view = views[0]
    assert "refusal_right" in view.slots, view.slots
    assert not _refusal_missing(findings, view)


@pytest.mark.parametrize("sentence", [
    "광고성 정보는 앱 설정에서 언제든지 수신을 거부할 수 있습니다.",
    "회사는 법령에 따라 열람 요구를 거부할 수 있습니다.",
])
def test_refusal_object_sentence_counterexamples(sentence):
    views, findings = run([["[선택] 맞춤 추천 정보 수집·이용 동의", "수집 목적: 구매 성향 분석 및 맞춤 상품 추천", "수집 항목: 구매 이력",
                            "보유 기간: 동의 철회 시까지", sentence]])
    view = views[0]
    assert "refusal_right" not in view.slots, view.slots
    assert _refusal_missing(findings, view)


# ---- basis_contract_negotiation -------------------------------------------------------------------------------
@pytest.mark.parametrize("purpose", [
    "온라인몰 입점 신청 검토 및 협의",
    "제휴 제안 관련 상담 업무",
    "납품 거래 상담 및 조건 협의",
    "공급 제안서 접수 후 검토",
])
def test_basis_contract_negotiation_is_notice(purpose):
    views, findings = run([["[필수] 파트너 신청 정보 수집·이용 동의", f"수집 목적: {purpose}", "수집 항목: 담당자 이름, 연락처, 사업자등록번호",
                            "보유 기간: 협의 종료일로부터 1년", "위 정보 수집·이용에 동의하지 않을 수 있으나 미동의 시 신청이 어렵습니다."]])
    view = views[0]
    assert view.context["notice_kind"] == "convert", purpose
    assert status(findings, "CMN-01-01", view) == "deficient"
    assert status(findings, "CMN-02-02", view) == "not_applicable"
    assert status(findings, "CMN-04-01", view) == "not_applicable"


@pytest.mark.parametrize("purpose", [
    "제휴사 이벤트 소식 안내",          # 거래 명사 뒤에 협의·상담·검토가 없음
    "협력사 신제품 출시 안내",          # 같음
    "거래 내역 분석을 통한 상품 추천",  # 거래 내역 분석(회사 주도)
])
def test_basis_contract_negotiation_counterexamples(purpose):
    views, findings = run([["[선택] 안내 정보 수집·이용 동의", f"수집 목적: {purpose}", "수집 항목: 이름, 연락처",
                            "보유 기간: 동의 철회 시까지", "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다."]])
    assert views[0].context["notice_kind"] == "consent", purpose


# ---- basis_legal_vocab ----------------------------------------------------------------------------------------
@pytest.mark.parametrize("purpose", [
    "관련 법규상 의무 준수(전자금융거래법)",
    "관계 법규에 따른 거래 기록 보존",
    "의료기기 유통 관리에 관한 고시에 따른 공급 내역 보고",
])
def test_basis_legal_vocab_is_notice(purpose):
    views, findings = run([["[필수] 거래 정보 수집·이용 동의", f"수집 목적: {purpose}", "수집 항목: 이름, 연락처",
                            "보유 기간: 거래 종료일로부터 5년"]])
    view = views[0]
    assert view.context["notice_kind"] == "convert", purpose
    assert status(findings, "CMN-01-01", view) == "deficient"


@pytest.mark.parametrize("provision_purpose", [
    "관계 법규상 의무 이행(감독기관 자료 제출)",
    "OO 운영에 관한 고시에 따른 정기 보고",
    "판매 관리 고시에 의한 실적 신고",
])
def test_basis_legal_vocab_third_party_is_notice(provision_purpose):
    views, findings = run([["[필수] 개인정보 제3자 제공 동의", "제공받는 자: 지방자치단체 담당 부서", f"제공 목적: {provision_purpose}",
                            "제공 항목: 이름, 생년월일", "제공받는 자의 보유·이용 기간: 보고일로부터 3년",
                            "개인정보 제공을 거부할 수 있으나 거부 시 신청 접수가 어렵습니다."]])
    view = views[0]
    assert view.context["notice_kind"] == "convert", provision_purpose
    assert status(findings, "CMN-01-01", view) == "deficient"
    assert status(findings, "CMN-02-02", view) == "not_applicable"


# ---- ocr_underline_jongseong ----------------------------------------------------------------------------------
@pytest.mark.parametrize("text, expected", [
    ("물류센터 운영에 관한 고식에 따른 출입 교육", "물류센터운영에관한고시에따른출입교육"),
    ("관리 고식에 의한 보고", "관리고시에의한보고"),
    ("위생 관리 고식 에 근거한 점검", "위생관리고시에근거한점검"),
])
def test_ocr_underline_jongseong_restored_in_legal_context(text, expected):
    assert compact(text) == expected


@pytest.mark.parametrize("text", ["결제 방식에 따른 수수료", "신청 형식에 따른 처리", "인식에 따른 차이"])
def test_ocr_underline_jongseong_other_words_untouched(text):
    assert "고시" not in compact(text)



# basis_contract_negotiation 반례(2026-11-24 사용자 확정 기준): 회사가 먼저 연락하는 영업·제휴 권유는 정보주체의 요청에 따른 조치가 아니다.
@pytest.mark.parametrize("purpose", [
    "신규 거래처 발굴을 위한 제휴 협의 연락",
    "당사가 먼저 제안하는 입점 상담 안내",
    "영업 담당자의 납품 상담 연락",
    "B2B 영업을 위한 거래 상담 권유",
])
def test_basis_contract_negotiation_company_solicitation_is_not_notice(purpose):
    views, _ = run([["[필수] 파트너 정보 수집·이용 동의", f"수집 목적: {purpose}", "수집 항목: 담당자 이름, 연락처",
                     "보유 기간: 동의 철회 시까지"]])
    assert views[0].context["notice_kind"] == "consent", purpose
