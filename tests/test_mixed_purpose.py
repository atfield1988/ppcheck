"""요청 응대·계약 이행과 회사 주도 처리(만족도 조사·설문)가 섞인 목적(2026-11-19 사용자 결정).

"문의 답변 및 만족도 조사"처럼 섞여 있으면 CMN-01-01 미흡을 유지하고, 회신 등 요청 응대는 안내문으로,
만족도 조사·설문은 별도 동의로 분리하라고 권고한다. 법령상 의무가 계약 이행과 함께 적혀 있어도 미흡인 기존 기준과 같은 논리다.
"""
from __future__ import annotations

import pytest

from app.services import layout_cluster as layout
from app.services import pipeline
from app.services.ocr_provider import OcrLine
from screens import Screen

SPLIT = "만족도 조사·설문은 별도 동의(선택)로 분리"


def _screen_findings(purpose: str) -> dict[str, dict]:
    """합성 화면(나눔고딕으로 그린 필수 동의서)을 고정 OCR 결과로 레이아웃·슬롯·규칙까지 돌린다(offline.analyse_files 와 같은 단계)."""
    s = Screen()
    s.text("[필수] 고객센터 개인정보 수집·이용 동의", bold=True)
    s.text(f"수집 목적: {purpose}")
    s.text("수집 항목: 이름, 연락처, 이메일")
    s.text("보유 및 이용 기간: 수집일로부터 1년")
    s.text("동의를 거부할 권리가 있으며, 거부 시 문의 접수가 제한됩니다.")
    s.labelled_checkbox("unchecked", "위 내용에 동의합니다.")
    image = s.array()
    regions, separators = layout.extract_page(image, [OcrLine(text, bbox, 0.99) for text, bbox in s.lines], "asset-0", 0)
    regions = layout.apply_virtual_coordinates([regions], [(0.0, 0.0)])
    blocks = layout.build_blocks(regions, separators, image.shape[0])
    layout.apply_emphasis(regions, blocks)
    for index, region in enumerate(regions):
        region["id"] = f"r{index}"
    definitions = []
    for block in blocks:
        for region in block["regions"]:
            region["consent_block_id"] = f"b{block['index']}"
        definitions.append({"id": f"b{block['index']}", "index": block["index"], "header_region_id": block["header"]["id"], "is_master": block["is_master"]})
    clean = [{key: value for key, value in region.items() if not key.startswith("_")} for region in regions]
    for region in clean:
        region.setdefault("consent_block_id", None)
        region.setdefault("corrected", False)
    _, _, findings = pipeline.assess(clean, definitions, [], {"document_type": "auto"}, image.shape[0])
    assert len(definitions) == 1
    return {f["rule_id"]: f for f in findings if f["consent_block_id"] == "b0"}


def test_synthetic_screen_mixed_purpose_end_to_end():
    findings = _screen_findings("고객 문의 답변 및 만족도 조사")
    assert findings["CMN-01-01"]["status"] == "deficient" and SPLIT in findings["CMN-01-01"]["reason"]
    pure = _screen_findings("고객 문의 접수 및 답변")
    assert pure["CMN-01-01"]["status"] == "deficient" and SPLIT not in pure["CMN-01-01"]["reason"]
    survey = _screen_findings("고객 만족도 조사")
    assert survey["CMN-01-01"]["status"] == "needs_review"


@pytest.mark.parametrize("purpose", ["고객 문의 답변 및 만족도 조사", "A/S 접수·처리 및 고객 만족도 평가", "민원 처리 결과 회신 및 설문 조사"])
def test_request_response_mixed_with_survey_is_deficient_with_split_advice(purpose):
    from test_rule_and_html import make_block, status_of
    from app.services import rule_engine

    findings = rule_engine.evaluate([make_block(["[필수] 개인정보 수집·이용 동의", f"수집 목적: {purpose}", "수집 항목: 이름, 연락처", "보유 및 이용 기간: 수집일로부터 1년"], checked=False)])
    finding = next(f for f in findings if f["rule_id"] == "CMN-01-01")
    assert finding["status"] == "deficient"
    assert "제15조제1항제4호 후단" in finding["reason"] and "안내문" in finding["reason"] and SPLIT in finding["reason"]


def test_contract_mixed_with_survey_gets_the_same_split_advice():
    from test_rule_and_html import make_block
    from app.services import rule_engine

    findings = rule_engine.evaluate([make_block(["[필수] 개인정보 수집·이용 동의", "수집 목적: 회원 관리 및 만족도 조사", "수집 항목: 이름"], checked=False)])
    finding = next(f for f in findings if f["rule_id"] == "CMN-01-01")
    assert finding["status"] == "deficient" and SPLIT in finding["reason"] and "만족도 조사" in finding["reason"]  # 인용은 원문 띄어쓰기(R4-1, 이전 기대값은 압축 텍스트 "만족도조사")


@pytest.mark.parametrize("purpose", ["고객 문의 접수 및 답변", "회원 관리"])
def test_pure_request_or_contract_purpose_has_no_split_advice(purpose):
    from test_rule_and_html import make_block
    from app.services import rule_engine

    findings = rule_engine.evaluate([make_block(["[필수] 개인정보 수집·이용 동의", f"수집 목적: {purpose}", "수집 항목: 이름"], checked=False)])
    finding = next(f for f in findings if f["rule_id"] == "CMN-01-01")
    assert finding["status"] == "deficient" and SPLIT not in finding["reason"]


def test_survey_only_purpose_stays_needs_review():
    from test_rule_and_html import make_block, status_of
    from app.services import rule_engine

    findings = rule_engine.evaluate([make_block(["[필수] 개인정보 수집·이용 동의", "수집 목적: 고객 만족도 조사", "수집 항목: 이름"], checked=False)])
    assert status_of(findings, "CMN-01-01") == "needs_review"
