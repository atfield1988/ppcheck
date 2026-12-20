"""거부권 문장 + '거부해도 불이익이 없다' 고지 = CMN-02-02 적합(2026-12-19 사용자 결정, 2026-12-20 세트 5 후속 2단계 지시).

원리(유형 ID NO-DISADVANTAGE-*): 법 제15조제2항제4호는 동의 거부권과 거부에 따른 불이익이 있는 경우 그 내용을 알리라고 한다. 거부권 문장이 있고
거부 조건 뒤에 '불이익이 없다'(부정)만 오고 그 뒤에 다른 불이익이 없으면, 알릴 불이익이 없다는 사실을 알린 것이라 적합(+ 실제성 질의).
거부권 문장이 없으면 결정 8대로 적합이 아니다. '거부 시 불이익:' 같은 라벨 속 '거부 시'는 불이익 문장이 아니다(대상이 빈 결과 절).
변형: 한 문장('동의하지 않으셔도 별도의 불이익은 없습니다'), 두 문장('거부하시더라도 어떠한 불이익도 없습니다'), 라벨 붙은 한 줄('동의 거부권 및
거부 시 불이익: … 미동의 시에도 불이익은 없습니다'). 반례: 거부권 문장 없음, 불이익 없음 뒤에 다른 불이익, 앞에 구체적 불이익.
문구는 세트 5 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen

SIZE = 17


def analyse(screen: Screen, tmp_path, monkeypatch):
    path = tmp_path / "synthetic.png"
    screen.image.save(path)
    provider = FakeOcrProvider([OcrLine(text, bbox, 0.99) for text, bbox in screen.lines])
    monkeypatch.setattr(offline, "get_provider", lambda: provider)
    return offline.analyse_files([path])


def screen(refusal: list[str], mark: str = "[선택]") -> Screen:
    s = Screen(width=900, height=420)
    s.checkbox("unchecked", size=24)
    s.text(f"{mark} 고객 설문 참여 정보 수집 동의", x=80, size=20, bold=True)
    for line in ("수집 항목: 이름, 이메일 주소", "이용 목적: 서비스 품질 설문 진행", "보유 기간: 설문 종료 후 3개월", *refusal):
        s.text(line, size=SIZE)
    return s


def finding(result, rule="CMN-02-02"):
    units = [view for view in result["blocks"] if not view.is_master and not view.skip_reason]
    assert len(units) == 1, [view.header_text for view in units]
    return next(f for f in result["findings"] if f["rule_id"] == rule and f["consent_block_id"] == units[0].id)


VARIANTS = {
    "NO-DISADVANTAGE-one-sentence": ["동의를 거부할 권리가 있으며, 동의하지 않으셔도 별도의 불이익은 없습니다."],
    "NO-DISADVANTAGE-two-sentences": ["귀하는 동의를 거부하실 수 있습니다. 거부하시더라도 어떠한 불이익도 없습니다."],
    "NO-DISADVANTAGE-labelled-line": ["동의 거부권 및 거부 시 불이익: 동의를 거부할 수 있으며, 미동의 시에도 불이익은 없습니다."],
}


@pytest.mark.parametrize("mark", ["[선택]", "[필수]"])
@pytest.mark.parametrize("case", sorted(VARIANTS))
def test_NO_DISADVANTAGE_notice_is_conforming(case, mark, tmp_path, monkeypatch):
    f = finding(analyse(screen(VARIANTS[case], mark), tmp_path, monkeypatch))
    assert f["status"] == "conforming", (case, mark, f["reason"])
    assert "불이익이 없다" in f["reason"], (case, f["reason"])


NEGATIVES = {
    "NO-DISADVANTAGE-neg-no-refusal-right": ["설문에 참여하지 않으셔도 불이익은 없습니다."],
    "NO-DISADVANTAGE-neg-later-disadvantage": ["동의를 거부할 수 있으며, 거부하셔도 불이익은 없으나 설문 사은품은 받으실 수 없습니다."],
    "NO-DISADVANTAGE-neg-earlier-disadvantage": ["동의를 거부할 수 있습니다. 거부하시면 설문 사은품을 받으실 수 없으며, 그 밖의 불이익은 없습니다."],
}


@pytest.mark.parametrize("case", sorted(NEGATIVES))
def test_NO_DISADVANTAGE_negatives(case, tmp_path, monkeypatch):
    f = finding(analyse(screen(NEGATIVES[case]), tmp_path, monkeypatch))
    assert "불이익이 없다" not in f["reason"], (case, f["status"], f["reason"])
