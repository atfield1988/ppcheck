"""처리 동의 목적 칸의 광고 전송 — C5-01 보완·C5-02 목적 칸(2026-12-19 사용자 결정, 2026-12-20 세트 5 후속 2단계 지시).

원리(유형 ID PURPOSE-AD-TRANSMIT-*):
  a. C5-01: 처리(수집·이용) 동의의 목적 칸에 광고 전송(광고성 정보 전송·상품 안내 및 권유·마케팅 정보 제공 — phrases.ad_transmission)이
     적혀 있고 같은 화면에 광고 수신 동의가 따로 없으면, 마케팅 처리와 광고 수신을 한 동의로 받는 것이라 미흡(법 제22조제1항제7호,
     정보통신망법 제50조제1항). 처리 동의 = 목적 칸과 항목·보유기간 칸이 있는 동의. '따로' = 다른 블록의 광고 수신 동의, 또는 이 블록 안
     동의 단위가 둘 이상이고 그중 수신 동의 라벨이 있는 것. 배치 4 '본문 설명은 근거로 쓰지 않음'은 '수신 동의는 아래에서 따로 받습니다' 같은
     안내 문장에 한정한다(그런 문장이 있으면 이 점검을 하지 않음).
  b. C5-02: 목적 칸은 상세다. 체크하는 줄·제목에 '광고'가 없고 목적 칸 등 상세에만 있으면 미흡(R2-c 기준 1), 화면 어디에도 없으면
     처리 동의만 있는 화면 미흡 + 질의(위반은 단정하지 않음). C5-01 과 함께 지적한다.
변형: '라벨: 값' 줄, 머리글 행 표, 라벨 열 표, 수신 동의 제목 + 목적 칸(C5-01 만). 반례: 같은 화면의 별도 광고 수신 동의, 안내 문장,
광고 전송이 아닌 목적(맞춤 상품 추천). 문구는 세트 5 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen

SIZE = 17
STEP = SIZE + 9


def analyse(screen: Screen, tmp_path, monkeypatch):
    path = tmp_path / "synthetic.png"
    screen.image.save(path)
    provider = FakeOcrProvider([OcrLine(text, bbox, 0.99) for text, bbox in screen.lines])
    monkeypatch.setattr(offline, "get_provider", lambda: provider)
    return offline.analyse_files([path])


def title(s: Screen, text: str) -> None:
    s.checkbox("unchecked", size=24)
    s.text(text, x=80, size=20, bold=True)


def row(s: Screen, cells: list[tuple[int, list[str]]]) -> None:
    top = s.y
    tallest = max(len(lines) for _, lines in cells)
    for x, lines in cells:
        for index, line in enumerate(lines):
            s.y = top + index * STEP
            s.text(line, x=x, size=SIZE, advance=False)
    s.y = top + tallest * STEP + 16


REFUSAL = "동의를 거부할 수 있으며, 거부해도 회원 서비스는 그대로 이용하실 수 있습니다."


def inline_lines(extra: list[str] | None = None, purpose: str = "신상품 광고성 정보 발송") -> Screen:
    s = Screen(width=860, height=520)
    title(s, "[선택] 쇼핑 혜택 안내용 개인정보 수집·이용 동의")
    for line in ("수집 항목: 이름, 휴대전화번호", f"이용 목적: {purpose}", "보유 기간: 동의 철회 시까지", *(extra or []), REFUSAL):
        s.text(line, x=40, size=SIZE)
    return s


def header_table() -> Screen:
    s = Screen(width=900, height=460)
    title(s, "개인정보 수집 및 이용 동의 (선택)")
    row(s, [(60, ["항목"]), (380, ["이용 목적"]), (700, ["보유 기간"])])
    row(s, [(40, ["이메일 주소"]), (330, ["신상품 할인 소식 안내 및", "구매 권유"]), (660, ["회원 탈퇴 시까지"])])
    s.text(REFUSAL, x=40, size=SIZE)
    return s


def label_table() -> Screen:
    s = Screen(width=860, height=460)
    title(s, "[선택] 고객 정보 활용 동의")
    row(s, [(40, ["수집 항목"]), (240, ["휴대전화번호, 생년월일"])])
    row(s, [(40, ["이용 목적"]), (240, ["이벤트 등 마케팅 정보 전송"])])
    row(s, [(40, ["보유 기간"]), (240, ["동의 철회 시까지"])])
    s.text(REFUSAL, x=40, size=SIZE)
    return s


def reception_title() -> Screen:
    s = Screen(width=860, height=460)
    title(s, "[선택] 혜택 알림 수신 동의")
    for line in ("수집 항목: 휴대전화번호", "이용 목적: 할인 소식 등 마케팅 정보(문자) 제공", "보유 기간: 동의 철회 시까지", REFUSAL):
        s.text(line, x=40, size=SIZE)
    return s


def separate_reception() -> Screen:
    s = inline_lines()
    s.separator()
    title(s, "[선택] 광고성 정보 수신 동의(문자)")
    s.text("새 상품 광고를 문자로 보내 드립니다.", x=40, size=SIZE)
    return s


def block_of(result, header_part: str):
    return next(view for view in result["blocks"] if header_part in view.header_text)


def status(result, view, rule):
    return next((f["status"] for f in result["findings"] if f["rule_id"] == rule and f.get("consent_block_id") == view.id), None)


def reason(result, view, rule):
    return next((f["reason"] for f in result["findings"] if f["rule_id"] == rule and f.get("consent_block_id") == view.id), "")


# (화면, 제목 일부, C5-02 기대 상태, C5-02 사유에 들어갈 말)
VARIANTS = {
    "PURPOSE-AD-TRANSMIT-inline-detail-ad": (lambda: inline_lines(), "쇼핑 혜택", "deficient", "상세에만"),
    "PURPOSE-AD-TRANSMIT-header-table": (header_table, "개인정보 수집 및 이용 동의", "deficient", "광고성 정보 수신 동의가 화면에 없습니다"),
    "PURPOSE-AD-TRANSMIT-label-table": (label_table, "고객 정보 활용", "deficient", "광고성 정보 수신 동의가 화면에 없습니다"),
}


@pytest.mark.parametrize("case", sorted(VARIANTS))
def test_PURPOSE_AD_TRANSMIT_c501_and_c502(case, tmp_path, monkeypatch):
    make, header, c502, words = VARIANTS[case]
    result = analyse(make(), tmp_path, monkeypatch)
    view = block_of(result, header)
    assert {"purpose", "items"} <= set(view.slots), (case, view.slots)
    assert status(result, view, "C5-01") == "deficient", (case, reason(result, view, "C5-01"))
    assert "목적" in reason(result, view, "C5-01"), case
    assert status(result, view, "C5-02") == c502, (case, reason(result, view, "C5-02"))
    assert words in reason(result, view, "C5-02"), (case, reason(result, view, "C5-02"))
    assert not [f["rule_id"] for f in result["findings"] if f["status"] == "violation"], case


def test_PURPOSE_AD_TRANSMIT_reception_title_with_processing_notice(tmp_path, monkeypatch):
    """수신 동의 제목 아래 처리 고지(항목·목적·보유기간)가 있으면 그 하나의 동의로 마케팅 처리와 광고 수신을 함께 받는다(C5-01 미흡)."""
    result = analyse(reception_title(), tmp_path, monkeypatch)
    view = block_of(result, "혜택 알림")
    assert status(result, view, "C5-01") == "deficient", reason(result, view, "C5-01")


NEGATIVES = {
    "PURPOSE-AD-TRANSMIT-neg-separate-reception": (separate_reception, "쇼핑 혜택"),
    "PURPOSE-AD-TRANSMIT-neg-guidance": (lambda: inline_lines(["광고성 정보 수신 동의는 아래에서 따로 받습니다."]), "쇼핑 혜택"),
    "PURPOSE-AD-TRANSMIT-neg-recommendation": (lambda: inline_lines(purpose="회원 맞춤 상품 추천과 이벤트 참여 안내"), "쇼핑 혜택"),
}


@pytest.mark.parametrize("case", sorted(NEGATIVES))
def test_PURPOSE_AD_TRANSMIT_negatives(case, tmp_path, monkeypatch):
    make, header = NEGATIVES[case]
    result = analyse(make(), tmp_path, monkeypatch)
    view = block_of(result, header)
    assert status(result, view, "C5-01") != "deficient", (case, reason(result, view, "C5-01"))
