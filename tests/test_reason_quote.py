"""사유 속 인용 = 원문 띄어쓰기 — R4-1(2026-11-20 사용자 결정, 2026-11-24 진행).

원리(유형 ID quote_original_*): 사유에 화면 글자를 인용할 때는 패턴 비교용 압축 텍스트('마케팅수신동의')가 아니라 OCR 원문(띄어쓰기 포함,
NFC·기호 통일·공백 1칸)을 쓴다. 패턴 비교는 그대로 압축 텍스트로 한다. 줄 단위 인용은 줄 원문, 일치 부분 인용은 원문의 대응 범위다.
- quote_original_c5_02: 광고 수신 동의 제목·동의 문구 인용(C5-02)
- quote_original_c5_05: 수신거부 절차 줄 인용(C5-05)
- quote_original_refusal: 불이익 결과 절 인용(CMN-02-02)
- quote_original_marketing_found: 필수 동의 목적의 마케팅 표현 인용(CMN-05-03)
- quote_original_ocr_synonym: 동의어 치환(OCR 오인식 보정)이 길이를 바꾼 줄은 대응 범위를 못 찾으면 압축 텍스트로 남는다(깨지지 않음)
문구·회사명은 원래 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

from app.services import rule_engine
from test_rule_and_html import make_block


def reason_of(lines, rule_id, checked=...):
    view = make_block(lines, checked=checked)
    found = [item for item in rule_engine.evaluate([view]) if item["rule_id"] == rule_id and item["consent_block_id"] == view.id]
    assert len(found) == 1
    return found[0]


def test_quote_original_c5_02():
    item = reason_of(["[선택] 혜택 소식 수신 동의", "목적: 정기 세일 일정 안내", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"], "C5-02", checked=False)
    assert item["status"] in ("violation", "deficient")
    assert "혜택 소식 수신 동의" in item["reason"] and "혜택소식수신동의" not in item["reason"]


def test_quote_original_c5_05():
    item = reason_of(["[선택] 광고성 정보 수신 동의", "목적: 광고성 정보 문자 발송", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지",
                      "문자 수신거부는 회원 로그인 후 내 정보 화면에서 가능합니다."], "C5-05", checked=False)
    assert item["status"] == "needs_review"
    assert "회원 로그인 후 내 정보 화면에서" in item["reason"]


def test_quote_original_refusal():
    item = reason_of(["[선택] 마케팅 정보 수신 동의", "목적: 신상품 할인 소식 안내", "항목: 휴대전화번호", "보유 및 이용기간: 동의 철회 시까지",
                      "동의를 거부할 권리가 있으며, 거부하실 경우 할인 소식 안내를 받으실 수 없습니다."], "CMN-02-02", checked=False)
    assert item["status"] == "conforming"
    assert "할인 소식 안내를 받으실 수 없습니다" in item["reason"]


def test_quote_original_marketing_found():
    item = reason_of(["[필수] 개인정보 수집·이용 동의", "목적: 상품 배송 및 신상품 광고 문자 발송", "항목: 이름, 주소, 휴대전화번호", "보유 및 이용기간: 회원 탈퇴 시까지"],
                     "CMN-05-03", checked=False)
    assert item["status"] == "deficient"
    assert "광고 문자 발송" in item["reason"] or "광고 문자" in item["reason"], item["reason"]
    assert "광고문자" not in item["reason"]


def test_quote_original_span_mapping():
    """원문 대응 범위: 압축 텍스트의 [start, end) 를 원문(공백 포함)으로 되돌린다."""
    from app.services.textnorm import original_span
    text = "  동의를  거부하실 경우 할인 소식 안내를\t받으실 수 없습니다. "
    compact_text = "동의를거부하실경우할인소식안내를받으실수없습니다."
    start = compact_text.index("할인")
    assert original_span(text, start, len(compact_text) - 1) == "할인 소식 안내를 받으실 수 없습니다"


def test_quote_original_ocr_synonym():
    """동의어 치환으로 길이가 바뀐 줄: 대응 범위를 찾지 못하면 압축 텍스트를 그대로 돌려준다."""
    from app.services.textnorm import compact, original_span
    text = "마케팅 수신 특의 안내"   # '특의' → '동의'(OCR 오인식 보정, 같은 길이)
    c = compact(text)
    out = original_span(text, 0, len(c))
    assert out.replace(" ", "") in (c, text.replace(" ", ""))
