"""업로드 화면과 안내서(README)는 원본 PNG 캡처를 그대로 올리라고 안내한다(CAPTURE-GUIDANCE, 2026-12-24 사용자 지시 묶음 5-5)."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SENTENCE = "원본 PNG 캡처를 그대로 올리세요. 메신저로 받은 이미지, JPG로 다시 저장하거나 크기를 줄인 이미지는 판정이 달라질 수 있습니다."


@pytest.mark.parametrize("path", ["frontend/src/components/project/ProjectPanel.tsx", "README.md"])
def test_CAPTURE_GUIDANCE_is_shown_once(path):
    assert (ROOT / path).read_text(encoding="utf-8").count(SENTENCE) == 1
