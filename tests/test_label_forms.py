"""괄호 라벨과 번호 붙은 라벨(유형 ID LABEL-PAREN·LABEL-NUMBERED, 5단계, 2026-12-13 사용자 지시 — 평가용 세트 4 new_09·10·02).

원리:
- LABEL-PAREN: 줄 앞 괄호 안이 슬롯 라벨이고 뒤가 값인 형식('(제공받는 자의 개인정보 보유·이용 기간) 5년', '(수집·이용 항목) 외국인등록번호').
  괄호 안 전체가 라벨일 때만 라벨이며, 값에 닫는 괄호를 남기지 않는다. 앞부분만 다른 라벨('제공받는 자')에 걸려도 괄호 안 전체 라벨이 먼저다.
- LABEL-NUMBERED: 앞에 번호·가나다('1.'·'2)'·'가.')가 붙은 라벨('2. 수집하는 개인정보 항목 : …', '3. 개인정보의 보유기간 및 이용기간')도 라벨이다.
  번호를 뗀 나머지 줄 전체(또는 '라벨: 값'의 라벨 부분)가 라벨일 때만이다.
- 반례: 목적 칸 안의 번호 목록('1. 제휴 상품 소개…', '2. 보유 기간 만료 알림 발송')은 값이다(번호 뗀 앞부분만 라벨 어휘인 줄은 라벨 아님).
  괄호 안 일반 설명('(단, …)', '(예: …)')은 라벨이 아니다.
문구는 평가용·회귀 세트 캡처와 겹치지 않게 새로 지었다.
"""
from __future__ import annotations

import pytest

from app.services import slot_detector
from test_consent_units import build


def slots(lines):
    view = build(lines, [(0, [40.0], "checkbox")])
    return {name: slot["value"].replace(" ", "") for name, slot in view.slots.items()}


REFUSAL = "동의를 거부할 권리가 있으며, 거부하시면 경품을 받으실 수 없습니다."

PAREN = {
    "third_party_dot_bullets": (
        ["[선택] 이벤트 경품 배송 정보 제3자 제공 동의", "·(제공받는 자) 주식회사 늘봄택배", "·(제공 목적) 경품 배송과 배송 문의 응대",
         "·(제공 항목) 이름, 휴대전화번호, 주소", "·(제공받는 자의 개인정보 보유·이용 기간) 배송 완료 후 3개월", REFUSAL],
        {"recipient": "주식회사늘봄택배", "provision_purpose": "경품배송과배송문의응대", "items": "이름,휴대전화번호,주소", "retention_period": "배송완료후3개월"}),
    "unique_id_dash_bullets": (
        ["[필수] 고유식별정보 수집·이용 동의", "-(수집·이용 목적) 면세품 인도 확인", "-(수집·이용 항목) 여권번호", "-(보유·이용 기간) 인도일로부터 1년", REFUSAL],
        {"purpose": "면세품인도확인", "items": "여권번호", "retention_period": "인도일로부터1년"}),
    "no_space_after_paren": (
        ["[선택] 강좌 안내 정보 수집 동의", "(이용 목적)관심 강좌 개설 안내", "(수집 항목)이름, 이메일", "(보유 기간)회원 탈퇴 시까지", REFUSAL],
        {"purpose": "관심강좌개설안내", "items": "이름,이메일", "retention_period": "회원탈퇴시까지"}),
}


@pytest.mark.parametrize("key", sorted(PAREN))
def test_LABEL_PAREN_label_in_parentheses(key):
    lines, expected = PAREN[key]
    found = slots(lines)
    for name, value in expected.items():
        assert found.get(name) == value, (name, found)


NUMBERED = {
    "digit_dot": (
        ["개인정보 수집 및 이용 동의 (필수)", "1. 개인정보 수집목적 및 이용목적", "도서 대출 관리와 연체 안내", "2. 수집하는 개인정보 항목 : 이름, 생년월일, 연락처",
         "3. 개인정보의 보유기간 및 이용기간", "회원 탈퇴 시 지체 없이 파기합니다.", "동의를 거부할 수 있으나, 거부 시 도서 대출을 할 수 없습니다."],
        {"purpose": "도서대출관리와연체안내", "items": "이름,생년월일,연락처", "retention_period": "회원탈퇴시지체없이파기합니다."}),
    "hangul_dot": (
        ["[필수] 수강 신청 정보 수집 동의", "가. 수집 항목: 이름, 연락처", "나. 이용 목적: 수강 신청 확인과 강의실 안내", "다. 보유 기간: 수강 종료 후 1년",
         "동의를 거부할 수 있으나, 거부 시 수강 신청을 할 수 없습니다."],
        {"items": "이름,연락처", "purpose": "수강신청확인과강의실안내", "retention_period": "수강종료후1년"}),
    "digit_paren": (
        ["[필수] 상담 예약 정보 수집 동의", "1) 수집 목적: 상담 예약 확인", "2) 수집 항목: 이름, 연락처", "3) 보유 기간: 상담 완료 후 6개월",
         "동의를 거부할 수 있으나, 거부 시 상담 예약을 할 수 없습니다."],
        {"purpose": "상담예약확인", "items": "이름,연락처", "retention_period": "상담완료후6개월"}),
}


@pytest.mark.parametrize("key", sorted(NUMBERED))
def test_LABEL_NUMBERED_label_with_enumerator(key):
    lines, expected = NUMBERED[key]
    found = slots(lines)
    for name, value in expected.items():
        assert found.get(name) == value, (name, found)


# ---- 반례 -------------------------------------------------------------------------------------------------------

def test_LABEL_NUMBERED_counterexample_numbered_values_in_purpose_cell():
    """목적 칸 안 번호 목록은 값 — '2. 보유 기간 만료 알림 발송'처럼 번호 뒤 앞부분이 라벨 어휘여도 라벨이 아니다."""
    found = slots(["[선택] 맞춤 혜택 안내 동의", "수집 목적", "1. 제휴 상품 소개와 할인 안내", "2. 보유 기간 만료 알림 발송", "3. 신규 서비스 개발",
                   "수집 항목: 이름, 휴대전화번호", "보유 기간: 동의 철회 시까지", "동의를 거부할 권리가 있으며, 거부해도 회원 서비스는 이용할 수 있습니다."])
    assert found.get("purpose") == "1.제휴상품소개와할인안내2.보유기간만료알림발송3.신규서비스개발", found
    assert found.get("retention_period") == "동의철회시까지", found


@pytest.mark.parametrize("text", ["(단, 관계 법령에 따라 보존이 필요한 경우 그 기간까지 보관)", "(예: 이름, 연락처) 등 기본 정보", "(단, 보유 기간) 동안 보관",
                                  "1. 제휴 상품 소개와 할인 안내", "2. 보유 기간 만료 알림 발송"])
def test_LABEL_FORMS_counterexample_not_labels(text):
    assert slot_detector.label_of(text) is None
    assert slot_detector._split_inline(text) is None or slot_detector._split_inline(text)[0] != "retention_period", slot_detector._split_inline(text)


# ---- 괄호 라벨·'라벨: 값' 줄의 값 강조: 값 끝 괄호 설명은 계측 범위가 아니다(CMN-04-01 주 문장, 2026-12-13 사용자 결정) -----------

def _rendered_retention(line_text: str, value_from: str, tmp_path, monkeypatch):
    from app.services import offline
    from app.services.ocr_provider import FakeOcrProvider, OcrLine
    from screens import Screen

    s = Screen(height=420)
    s.checkbox("unchecked", size=24)
    s.text("[선택] 사은품 배송 정보 제3자 제공 동의", x=80, size=20, bold=True)
    for text in ("·(제공받는 자) 주식회사 늘봄택배", "·(제공 목적) 사은품 배송"):
        label, value = text.split(") ", 1)
        x = s.text(label + ")", size=18, bold=True, advance=False)[2]
        s.text(value, x=int(x) + 8, size=18, bold=True, underline=True)
    head, rest = line_text.split(value_from, 1)
    main, note = rest.split("(", 1)
    x = s.text(head, size=18, bold=True, advance=False)[2]
    x = s.text(value_from + main, x=int(x) + 6, size=18, bold=True, underline=True, advance=False)[2]
    s.text("(" + note, x=int(x) + 2, size=18)
    s.text("동의를 거부할 수 있으며, 거부하시면 사은품을 받으실 수 없습니다.", size=18)
    path = tmp_path / "synthetic.png"
    s.image.save(path)
    merged = []
    for text, bbox in s.lines:   # 같은 줄에 따로 그린 조각을 OCR 한 줄로 합친다
        if merged and abs(merged[-1][1][1] - bbox[1]) < 4:
            prev_text, prev_box = merged[-1]
            merged[-1] = (prev_text + ("" if prev_text.endswith(("(", ")")) and text.startswith("(") else " ") + text,
                          (prev_box[0], min(prev_box[1], bbox[1]), bbox[2], max(prev_box[3], bbox[3])))
        else:
            merged.append((text, bbox))
    provider = FakeOcrProvider([OcrLine(text, bbox, 0.99) for text, bbox in merged])
    monkeypatch.setattr(offline, "get_provider", lambda: provider)
    result = offline.analyse_files([path])
    unit = next(view for view in result["blocks"] if not view.is_master and not view.skip_reason)
    return next(f for f in result["findings"] if f["rule_id"] == "CMN-04-01" and f["consent_block_id"] == unit.id), unit


@pytest.mark.parametrize("line_text,value_from", [
    ("·(제공받는 자의 보유·이용 기간) 1년(구매 기록 보관 목적)", "1년"),
    ("제공받는 자의 보유·이용 기간: 2년(배송 분쟁 대응 목적)", "2년"),
], ids=["paren_label", "colon_label"])
def test_LABEL_PAREN_value_emphasis_ignores_trailing_note(line_text, value_from, tmp_path, monkeypatch):
    finding, unit = _rendered_retention(line_text, value_from, tmp_path, monkeypatch)
    assert "retention_period" in unit.slots, sorted(unit.slots)
    assert finding["status"] == "conforming", finding["reason"]
