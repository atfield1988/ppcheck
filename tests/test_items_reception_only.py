"""항목 칸이 광고 수신 동의 자체이면 C5-01 은 확인필요 — 2026-12-20 사용자 결정 A3(s5_07·s5_08).

원리(유형 ID ITEMS-RECEPTION-ONLY): C5-01 보완(PURPOSE-AD-TRANSMIT — 처리 동의 목적 칸의 광고 전송 + 광고 수신 동의를 따로 받지 않음 → 미흡)에서,
처리 동의의 항목 칸이 수신 동의 기록뿐이면('마케팅 정보 수신 동의(이메일)', '문자 수신 동의 여부') 이 표는 광고 수신 동의를 기록하는 고지라
광고 수신 동의를 따로 받는지 캡처로 알 수 없다 → 확인필요 + 질의 "광고 수신 동의를 가입 화면에서 매체별로 따로 받는지".
반례: 항목 칸에 개인정보 항목과 '수신 동의 여부'가 섞이면(s5_17 처럼) 처리 동의 — 미흡 그대로.
문구는 세트 5 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen

SIZE = 17
STEP = SIZE + 9
REFUSAL = "동의를 거부할 수 있으며, 거부해도 회원 서비스는 그대로 이용하실 수 있습니다."


def analyse(screen: Screen, tmp_path, monkeypatch):
    path = tmp_path / "synthetic.png"
    screen.image.save(path)
    provider = FakeOcrProvider([OcrLine(text, bbox, 0.99) for text, bbox in screen.lines])
    monkeypatch.setattr(offline, "get_provider", lambda: provider)
    return offline.analyse_files([path])


def inline(items: str) -> Screen:
    s = Screen(width=860, height=400)
    s.checkbox("unchecked", size=24)
    s.text("[선택] 회원 혜택 정보 수집·이용 동의", x=80, size=20, bold=True)
    for line in (f"수집 항목: {items}", "이용 목적: 할인 행사 등 광고성 정보 전송", "보유 기간: 동의 철회 시까지", REFUSAL):
        s.text(line, size=SIZE)
    return s


def table() -> Screen:
    s = Screen(width=900, height=420)
    s.checkbox("unchecked", size=24)
    s.text("[선택] 회원 혜택 정보 수집·이용 동의", x=80, size=20, bold=True)
    top = s.y
    for x, text in ((60, "수집 항목"), (360, "이용 목적"), (680, "보유 기간")):
        s.y = top
        s.text(text, x=x, size=SIZE, advance=False)
    top += STEP + 8
    for x, lines in ((40, ["(선택)", "앱 푸시 수신 동의"]), (340, ["신상품 광고성 정보 발송"]), (660, ["동의 철회 시까지"])):
        for index, line in enumerate(lines):
            s.y = top + index * STEP
            s.text(line, x=x, size=SIZE, advance=False)
    s.y = top + 2 * STEP + 16
    s.text(REFUSAL, size=SIZE)
    return s


def c5_01(result):
    units = [view for view in result["blocks"] if not view.is_master and not view.skip_reason]
    assert len(units) == 1, [view.header_text for view in units]
    return next(f for f in result["findings"] if f["rule_id"] == "C5-01" and f["consent_block_id"] == units[0].id)


VARIANTS = {
    "ITEMS-RECEPTION-ONLY-inline-media": lambda: inline("광고성 정보 수신 동의(문자)"),
    "ITEMS-RECEPTION-ONLY-inline-two": lambda: inline("이메일 수신 동의 여부, 문자 수신 동의 여부"),
    "ITEMS-RECEPTION-ONLY-table-tag": table,
}


@pytest.mark.parametrize("case", sorted(VARIANTS))
def test_ITEMS_RECEPTION_ONLY_needs_review(case, tmp_path, monkeypatch):
    f = c5_01(analyse(VARIANTS[case](), tmp_path, monkeypatch))
    assert f["status"] == "needs_review", (case, f["reason"])
    assert any("매체별로 따로 받는지" in question for question in f.get("audit_questions", [])), (case, f.get("audit_questions"))


def test_ITEMS_RECEPTION_ONLY_neg_mixed_items(tmp_path, monkeypatch):
    """반례: 개인정보 항목과 '수신 동의 여부'가 섞인 항목 칸은 처리 동의 — 미흡 그대로."""
    f = c5_01(analyse(inline("이름, 휴대전화번호, 문자 수신 동의 여부"), tmp_path, monkeypatch))
    assert f["status"] == "deficient", f["reason"]
