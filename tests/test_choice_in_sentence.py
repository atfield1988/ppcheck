"""동의 문장 끝에 이어 쓴 글자 선택지 쌍도 동의 수단이다(유형 ID GLYPH-CHOICE-SENTENCE, 2026-12-21 세트 5 후속 4단계 B2 — s5_18 CMN-05-01).

원리: 2026-11-19 사용자 결정(글자 선택지 쌍 = 동의 수단)은 줄 전체가 선택지일 때만 적용됐다. 서면·한글 문서의 '…에 □ 동의합니다. □ 동의하지 않습니다.'처럼
동의 문장과 긍정·부정 선택지가 한 줄에 이어지면, 같은 줄에서 긍정 선택지 바로 뒤에 부정 선택지가 와서 줄이 끝나는 것이 선택지 쌍이라는 구조 신호다.
상태는 글자로 알 수 없으므로 null. 한쪽만 있거나 부정 표현이 문장 속(조건·설명)이면 선택지가 아니다.
"""
from __future__ import annotations

import pytest

from app.services import layout_cluster, rule_engine
from test_structure_units import screen, status
from app.services import pipeline

BODY = ["개인정보 제3자 제공 동의", "제공받는 자: 새봄여행사(02-555-0134)", "제공 목적: 단체 여행 숙소 배정", "제공 항목: 이름, 연락처", "제공받는 자의 보유 기간: 여행 종료일까지",
        "동의를 거부할 권리가 있으며, 거부하시면 숙소 배정을 받으실 수 없습니다."]
PAIRS = {
    "two_cells": [("보호자는 위 개인정보 제공에 □ 동의합니다.", 80.0), ("□ 동의하지 않습니다.", 700.0)],
    "one_cell": [("본인은 위 제공 내용에 □동의함 □동의하지 않음", 80.0)],
    "three_cells": [("참가자는 위 내용을 확인하고", 80.0), ("○ 동의합니다", 620.0), ("○ 동의하지 않습니다", 860.0)],
    "no_box_read": [("신청자는 위 정보의 제3자 제공에 동의합니다. 동의하지 않습니다.", 80.0)],
}
NOT_PAIRS = {
    "agree_only": [("본인은 위 개인정보 제공에 동의합니다.", 80.0)],
    "negative_condition": [("위 내용에 동의합니다. 동의하지 않으시면 숙소를 배정할 수 없습니다.", 80.0)],
    "negative_only": [("제3자 제공에 동의하지 않습니다.", 80.0)],
}


def assess(row):
    regions, defs, height = screen([[*BODY, row]])
    layout_cluster.mark_glyph_choices(regions, height)
    views, _, findings = pipeline.assess(regions, defs, [], {"document_type": "auto"}, height)
    return views[0], findings


@pytest.mark.parametrize("name", sorted(PAIRS))
def test_GLYPH_CHOICE_SENTENCE_is_consent_means(name):
    view, findings = assess(PAIRS[name])
    marked = [control for control in view.controls if control["visual_features"].get("control_type") == "glyph_choice"]
    assert len(marked) == 1 and marked[0]["visual_features"]["checked"] is None, view.controls
    assert status(findings, "CMN-05-01", view) == "conforming", [f["reason"] for f in findings if f["rule_id"] == "CMN-05-01"]


@pytest.mark.parametrize("name", sorted(NOT_PAIRS))
def test_GLYPH_CHOICE_SENTENCE_counterexamples(name):
    view, _ = assess(NOT_PAIRS[name])
    assert not [control for control in view.controls if control["visual_features"].get("control_type") == "glyph_choice"], name
    assert rule_engine is not None
