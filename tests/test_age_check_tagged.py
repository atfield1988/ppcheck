"""항목 표지가 앞에 붙은 연령 확인 줄도 연령 확인이다 — 2026-12-20 세트 5 후속 3단계 지시 B2(s5_12 블록 3).

원리(유형 ID AGE-CHECK-TAGGED): '만 14세 이상입니다' 같은 연령 확인 진술·컨트롤은 개인정보 처리 동의 블록이 아니다(규칙 평가에서 뺌 —
skip_code age_check, R4-1). 앞에 '[필수]'·'(필수)'·'<필수>' 항목 표지가 붙어도 같다. 고치기 전에는 표지(markers.age_check)가 줄 맨 앞의
'만 14세'만 보아 '[필수]만 14세 이상입니다'를 동의 블록으로 평가했다(정답 해당없음 8행).
반례: '만 14세 미만 아동의 개인정보 수집 동의'(법정대리인 동의 대상 — 아동 동의 블록), 연령과 무관한 '[필수]' 동의.
문구는 세트 5 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen


def analyse(screen: Screen, tmp_path, monkeypatch):
    path = tmp_path / "synthetic.png"
    screen.image.save(path)
    provider = FakeOcrProvider([OcrLine(text, bbox, 0.99) for text, bbox in screen.lines])
    monkeypatch.setattr(offline, "get_provider", lambda: provider)
    return offline.analyse_files([path])


def screen(age_line: str) -> Screen:
    s = Screen(width=820, height=380)
    s.y = 30
    for label in ("[필수] 서비스 이용약관 동의", age_line, "[선택] 이벤트 소식 받기 동의"):
        top = s.y
        s.checkbox("unchecked", x=40, size=22)
        s.text(label, x=78, size=19, advance=False)
        s.y = top + 52
    return s


def block_of(result, part):
    return next(view for view in result["blocks"] if part in view.header_text.replace(" ", ""))


VARIANTS = {
    "AGE-CHECK-TAGGED-square": "[필수] 만 14세 이상입니다",
    "AGE-CHECK-TAGGED-round": "(필수) 만14세 이상임을 확인합니다",
    "AGE-CHECK-TAGGED-angle": "<필수> 만 14세 이상 확인",
}


@pytest.mark.parametrize("case", sorted(VARIANTS))
def test_AGE_CHECK_TAGGED_is_not_consent_block(case, tmp_path, monkeypatch):
    result = analyse(screen(VARIANTS[case]), tmp_path, monkeypatch)
    view = block_of(result, "14세")
    assert view.skip_code == "age_check", (case, view.header_text, view.skip_code)
    assert not [f["rule_id"] for f in result["findings"] if f.get("consent_block_id") == view.id and f["status"] != "not_applicable"], case


NEGATIVES = {
    "AGE-CHECK-TAGGED-neg-child-consent": "[필수] 만 14세 미만 아동의 개인정보 수집 동의",
    "AGE-CHECK-TAGGED-neg-plain-consent": "[필수] 개인정보 수집 및 이용 동의",
}


@pytest.mark.parametrize("case", sorted(NEGATIVES))
def test_AGE_CHECK_TAGGED_negatives(case, tmp_path, monkeypatch):
    result = analyse(screen(NEGATIVES[case]), tmp_path, monkeypatch)
    view = block_of(result, "필수]" + NEGATIVES[case].split("] ", 1)[1].replace(" ", "")[:6])
    assert view.skip_code != "age_check", (case, view.header_text)
