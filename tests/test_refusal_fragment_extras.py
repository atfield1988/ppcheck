"""맨 아래 동의 버튼 글자는 조각을 따로 판정 단위로 만들지 않는다 — 2026-12-20 세트 5 후속 3단계 지시 B3(s5_20 블록 2).

원인: 거부권 문단 + 보충 문장 + 맨 아래 '동의' 버튼으로 된 조각이 판정 단위(pipeline.is_judgment_unit)가 됐다 — 버튼 글자 '동의'가
동의 문장 표지(markers.agree_statement '^동의$')에 걸려서다. 그래서 위 동의(제목·표)에 합쳐지지 않고 따로 평가됐다(정답과 4행 불일치).
원리(유형 ID ATTACH-REFUSAL-BUTTON): 조각 맨 아래 줄이 단어 하나짜리 동의 버튼('동의'·'동의함'·'동의하기' — fragments.agree_button)이면 그 줄은
그 조각의 동의 수단이 아니라 위 동의의 제출 버튼이다. 판정 단위 여부를 볼 때 이 줄은 빼고 본다(고지 칸·컨트롤·동의 제목이 없으면 위 판정 단위에 합침).
반례: 자기 '…동의' 제목이 있는 블록의 버튼(판정 단위 그대로), 버튼이 맨 아래가 아닌 선택지 줄('동의' / '미동의' 사이에 다른 줄).
문구는 세트 5 캡처와 겹치지 않게 지었다.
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


def consent(s: Screen, title: str) -> None:
    s.checkbox("unchecked", size=24)
    s.text(title, x=80, size=20, bold=True)
    top = s.y
    for x, text in ((60, "수집 항목"), (340, "수집 목적"), (640, "보유 기간")):
        s.y = top
        s.text(text, x=x, size=SIZE, advance=False)
    s.y = top + STEP + 8
    for x, text in ((40, "이름, 연락처"), (320, "교육 과정 운영"), (620, "과정 종료 후 1년")):
        s.text(text, x=x, size=SIZE, advance=False)
    s.y += STEP + 8


def screen(fragment: list[str], button: str | None = None, consents: int = 1) -> Screen:
    s = Screen(width=900, height=520 + 140 * (consents - 1))
    for index in range(consents):
        consent(s, f"[필수] 교육 신청 정보 수집 동의 {index + 1}" if consents > 1 else "[필수] 교육 신청 정보 수집 동의")
        s.separator()
    for line in fragment:
        s.text(line, x=50, size=16)
    if button:
        s.y += 20
        s.text(button, x=780, size=18, bold=True)
    return s


def units(result):
    return [view for view in result["blocks"] if not view.is_master and not view.skip_reason]


VARIANTS = {
    "ATTACH-REFUSAL-BUTTON-right": (["교육 신청 정보 수집에 동의를 거부할 권리가 있습니다.", "다만, 거부하시면 교육 신청이 제한될 수 있습니다.",
                                     "신청서에 적은 내용에 개인정보가 있으면 함께 수집될 수 있습니다."], ("동의", 800)),
    "ATTACH-REFUSAL-BUTTON-centre": (["귀하는 위 정보 수집에 대한 동의를 거부하실 수 있습니다.", "거부하시면 교육 과정에 등록하실 수 없습니다.",
                                      "수강 문의 내용은 상담 기록으로 보관될 수 있습니다."], ("동의함", 420)),
    "ATTACH-REFUSAL-BUTTON-left": (["동의를 거부할 권리가 있으며, 거부 시 신청이 접수되지 않습니다.", "첨부 파일 속 개인정보도 함께 수집될 수 있습니다.",
                                    "자세한 사항은 교육 담당자에게 문의해 주세요."], ("동의", 60)),
}


def screen_with_button(fragment: list[str], button: tuple[str, int]) -> Screen:
    s = screen(fragment)
    s.y += 20
    s.text(button[0], x=button[1], size=18, bold=True)
    return s


@pytest.mark.parametrize("case", sorted(VARIANTS))
def test_ATTACH_REFUSAL_BUTTON_joins_consent(case, tmp_path, monkeypatch):
    fragment, button = VARIANTS[case]
    result = analyse(screen_with_button(fragment, button), tmp_path, monkeypatch)
    found = units(result)
    assert len(found) == 1, (case, [view.header_text for view in found])
    assert "refusal_right" in found[0].slots, (case, found[0].slots)


def test_ATTACH_REFUSAL_BUTTON_neg_own_title(tmp_path, monkeypatch):
    """반례: 자기 '…동의' 제목이 있는 블록은 맨 아래 '동의' 버튼과 관계없이 판정 단위다."""
    s = screen(["[선택] 수강 후기 활용 동의", "수강 후기를 홍보 자료에 활용합니다.", "동의를 거부할 권리가 있습니다."])
    s.y += 20
    s.text("동의", x=800, size=18, bold=True)
    assert len(units(analyse(s, tmp_path, monkeypatch))) == 2


def test_ATTACH_REFUSAL_BUTTON_neg_choice_pair(tmp_path, monkeypatch):
    """반례: '동의' 다음 줄에 '미동의'가 오는 선택지(맨 아래 한 줄짜리 버튼이 아님)는 그대로 동의 수단이다."""
    s = screen(["수강 후기를 홍보 자료에 활용하는 것에 대해", "동의를 거부할 권리가 있습니다.", "동의"])
    s.text("미동의", x=50, size=16)
    assert len(units(analyse(s, tmp_path, monkeypatch))) == 2
