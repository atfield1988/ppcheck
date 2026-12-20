"""중요한 내용이 각주·참고 문단에만 있으면 그 각주가 주 문장이다 — CMN-04-01(2026-12-19 사용자 결정, 2026-12-20 세트 5 후속 2단계 지시).

원리(유형 ID FOOTNOTE-MAIN-*): 2026-12-13 결정(각주·참고는 판정에 넣지 않음)은 본문에 그 종류의 주 문장이 따로 있을 때다. 중요한 내용 한 종류
(여기서는 ① 홍보·판매 권유 목적의 연락)가 각주('※'·'*'·'①' 각주 문단)에만 적혀 있으면 그 각주가 주 문장이고 강조해야 한다(시행령 제17조제3항).
변형: '※' 참고 줄, '*' 각주, 값 끝 '1)' 표시의 각주 문단 — 모두 보통 글씨면 미흡. 반례: 각주가 굵게·밑줄이면 충족, 본문에 강조된 주 문장이
따로 있으면 보통 글씨 각주는 판정에 넣지 않음(2026-12-13 결정 그대로). 문구는 세트 5 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen

SIZE = 18


def analyse(screen: Screen, tmp_path, monkeypatch):
    path = tmp_path / "synthetic.png"
    screen.image.save(path)
    provider = FakeOcrProvider([OcrLine(text, bbox, 0.99) for text, bbox in screen.lines])
    monkeypatch.setattr(offline, "get_provider", lambda: provider)
    return offline.analyse_files([path])


def cmn_04_01(result):
    units = [view for view in result["blocks"] if not view.is_master and not view.skip_reason]
    assert len(units) == 1, [view.header_text for view in units]
    return next(f for f in result["findings"] if f["rule_id"] == "CMN-04-01" and f["consent_block_id"] == units[0].id)


def screen(note: str, note_strong: bool = False, body: str | None = None, body_strong: bool = False, purpose: str = "경품 추첨과 당첨 안내") -> Screen:
    s = Screen(height=560)
    s.checkbox("unchecked", size=24)
    s.text("[선택] 봄맞이 행사 응모 정보 수집 동의", x=80, size=20, bold=True)
    s.text("수집 항목: 이름, 휴대전화번호", size=SIZE)
    s.text(f"이용 목적: {purpose}", size=SIZE)
    s.text("보유 기간: 경품 발송 완료 후 1개월", size=SIZE, bold=True, underline=True)
    if body:
        s.text(body, size=SIZE, bold=body_strong, underline=body_strong)
    s.text("동의를 거부할 수 있으며, 거부하시면 행사에 응모하실 수 없습니다.", size=SIZE)
    s.text(note, size=SIZE, bold=note_strong, underline=note_strong)
    return s


VARIANTS = {
    "FOOTNOTE-MAIN-reference-mark": lambda: screen("※ 응모 고객에게 마케팅 목적으로 문자를 발송할 수 있습니다."),
    "FOOTNOTE-MAIN-asterisk": lambda: screen("* 신상품 홍보를 위해 전화로 연락드릴 수 있습니다."),
    "FOOTNOTE-MAIN-numbered": lambda: screen("1) 판매권유 목적의 안내 문자를 보낼 수 있습니다.", purpose="경품 추첨과 당첨 안내1)"),
}


@pytest.mark.parametrize("case", sorted(VARIANTS))
def test_FOOTNOTE_MAIN_plain_footnote_only_is_deficient(case, tmp_path, monkeypatch):
    finding = cmn_04_01(analyse(VARIANTS[case](), tmp_path, monkeypatch))
    assert finding["status"] == "deficient", (case, finding["reason"])
    assert "홍보·판매 권유 목적의 연락" in finding["reason"], (case, finding["reason"])


def test_FOOTNOTE_MAIN_emphasized_footnote_is_conforming(tmp_path, monkeypatch):
    finding = cmn_04_01(analyse(screen("※ 응모 고객에게 마케팅 목적으로 문자를 발송할 수 있습니다.", note_strong=True), tmp_path, monkeypatch))
    assert finding["status"] == "conforming", finding["reason"]


def test_FOOTNOTE_MAIN_body_sentence_still_decides(tmp_path, monkeypatch):
    """반례: 본문에 강조된 주 문장이 따로 있으면 보통 글씨 각주는 판정에 넣지 않는다(2026-12-13 결정). 이 화면의 본문 문장은 보유기간 칸 값의
    이어짐으로 묶여 '홍보 연락' 묶음에 들어가지 않는다 — 그래도 본문에 있으니 각주를 주 문장으로 삼지 않는다."""
    s = screen("※ 마케팅 목적의 문자는 월 2회 이내로 발송합니다.", body="회사는 마케팅 목적으로 문자를 발송하여 연락할 수 있습니다.", body_strong=True)
    finding = cmn_04_01(analyse(s, tmp_path, monkeypatch))
    assert finding["status"] == "conforming", finding["reason"]
