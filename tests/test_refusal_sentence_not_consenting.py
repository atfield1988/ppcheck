"""'동의하지 않거나 … 거부할 수 있습니다'도 거부권 문장이다 — 2026-12-20 세트 5 후속 3단계 지시 B4(s5_07·s5_08).

원인: 거부권 문장 표지(slots.refusal_right.sentence)가 '동의를 거부할 수'·'거부할 권리'처럼 '동의'와 '거부'가 붙은 꼴만 보아,
'…에 대해 동의하지 않거나 개인정보를 기재하지 않음으로써 거부할 수 있습니다'를 거부권 문장으로 읽지 못했다. 그래서 체크박스 없는
수집·이용 표가 동의 표현 없는 안내문(A형, A-7)이 됐다 — CLAUDE.md '체크박스가 없어도 거부권 문장이 있으면 동의 문서'와 어긋난다.
원리(유형 ID REFUSAL-NOT-CONSENTING): 한 문장 안에서 '동의하지 않'(거부 조건) 뒤에 '거부할 수 있'·'거부하실 수 있'이 오면 거부권 문장이다.
그런 블록은 동의 문서이고, 표 칸의 '(선택)' 항목 표지·'동의하지 않아도 … 이용하실 수 있습니다'로 선택(C형) 동의의 상세가 된다.
원리 2(유형 ID ITEM-TAG-SINGLE-OPTIONAL): 동의 수단 없는 상세 표에서 항목 표지가 '선택' 하나뿐이어도(표지 2개 이상 규칙에 못 미침) 거부권 문장이
있으면 선택(C형) 동의의 상세다 — 이용 가능 문장의 꼴('동의하지 아니한 경우에도 …')에 기대지 않는다.
반례: 제목이 '…안내'인 블록(2026-11-19 결정대로 A형), 회사가 요청을 거부할 수 있다는 문장(정보주체의 거부권 아님).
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


def screen(refusal: str, title: str = "2. 수집 항목과 이용 목적", available: str = "동의하지 않아도 기본 서비스는 그대로 이용하실 수 있습니다.") -> Screen:
    s = Screen(width=920, height=420)
    s.text(title, size=19, bold=True)
    top = s.y
    for x, text in ((60, "수집 항목"), (360, "이용 목적"), (700, "보유 기간")):
        s.y = top
        s.text(text, x=x, size=SIZE, advance=False)
    s.y = top + STEP + 8
    top = s.y
    for x, lines in ((40, ["(선택)", "생년월일, 관심 분야"]), (340, ["관심 분야별 강좌 추천"]), (680, ["회원 탈퇴 시까지"])):
        for index, line in enumerate(lines):
            s.y = top + index * STEP
            s.text(line, x=x, size=SIZE, advance=False)
    s.y = top + 2 * STEP + 20
    s.text(refusal, size=16)
    if available:
        s.text(available, size=16)
    return s


def unit(result):
    units = [view for view in result["blocks"] if not view.is_master and not view.skip_reason]
    assert len(units) == 1, [view.header_text for view in units]
    return units[0]


VARIANTS = {
    "REFUSAL-NOT-CONSENTING-or-not-entering": "회원님은 위 개인정보 수집에 동의하지 않거나 정보를 입력하지 않는 방법으로 거부할 수 있습니다.",
    "REFUSAL-NOT-CONSENTING-by-way": "위 정보의 수집에 동의하지 않으시거나 서류를 내지 않는 방식으로 거부하실 수 있습니다.",
    "REFUSAL-NOT-CONSENTING-thereby": "회원님은 해당 칸을 비워 두어 동의하지 않는 것으로 언제든 거부할 수 있습니다.",
}


@pytest.mark.parametrize("case", sorted(VARIANTS))
def test_REFUSAL_NOT_CONSENTING_is_optional_consent(case, tmp_path, monkeypatch):
    view = unit(analyse(screen(VARIANTS[case]), tmp_path, monkeypatch))
    assert "refusal_right" in view.slots, (case, view.slots)
    assert view.type == "C", (case, view.type, view.type_source)


def test_REFUSAL_NOT_CONSENTING_neg_notice_title(tmp_path, monkeypatch):
    """반례: 제목이 '…안내'이고 동의 수단이 없으면 거부권 문장이 있어도 A형(2026-11-19 결정)."""
    view = unit(analyse(screen(VARIANTS["REFUSAL-NOT-CONSENTING-or-not-entering"], title="강좌 추천 서비스 개인정보 처리 안내"), tmp_path, monkeypatch))
    assert view.type == "A", (view.type, view.type_source)


def test_REFUSAL_NOT_CONSENTING_neg_company_refusal(tmp_path, monkeypatch):
    """반례: 회사가 요청을 거부할 수 있다는 문장은 정보주체의 거부권이 아니다."""
    s = Screen(width=920, height=300)
    s.text("2. 개인정보 열람 요구 처리", size=19, bold=True)
    s.text("회사는 법령에 정한 사유가 있으면 열람 요구에 동의하지 않고 이를 거부할 수 있습니다.", size=16)
    s.text("처리 결과는 10일 이내에 알려 드립니다.", size=16)
    view = [v for v in analyse(s, tmp_path, monkeypatch)["blocks"] if not v.is_master][0]
    assert "refusal_right" not in view.slots, view.slots


@pytest.mark.parametrize("available", [None, "다만, 동의하지 아니한 경우에도 회원 서비스는 이용하실 수 있습니다.", "자세한 내용은 개인정보 처리방침을 참고해 주세요."],
                         ids=["ITEM-TAG-SINGLE-OPTIONAL-no-sentence", "ITEM-TAG-SINGLE-OPTIONAL-formal-negation", "ITEM-TAG-SINGLE-OPTIONAL-other-sentence"])
def test_ITEM_TAG_SINGLE_OPTIONAL_is_optional(available, tmp_path, monkeypatch):
    view = unit(analyse(screen(VARIANTS["REFUSAL-NOT-CONSENTING-or-not-entering"], available=available), tmp_path, monkeypatch))
    assert view.type == "C", (available, view.type, view.type_source)
