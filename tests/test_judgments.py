"""검수자 판정 회귀 테스트. tests/fixtures/real/judgments.yaml 의 판정을 실제 OCR 분석 결과와 대조한다.

판정은 scripts/review_sheet.py → (검수자 기입) → scripts/import_review_sheet.py 로 쌓인다.
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from app.services.offline import analyse_files

REAL = Path(__file__).resolve().parent / "fixtures" / "real"
JUDGMENTS = REAL / "judgments.yaml"
CASES = (yaml.safe_load(JUDGMENTS.read_text(encoding="utf-8")) or {}).get("captures", {}) if JUDGMENTS.is_file() else {}
LABELS = {"violation": "위반", "deficient": "미흡", "needs_review": "확인필요", "conforming": "적합", "not_applicable": "해당없음"}


@pytest.mark.ocr
@pytest.mark.parametrize("name", sorted(CASES))
def test_reviewer_judgments(name):
    result = analyse_files([REAL / name], capture_states=[CASES[name].get("capture_state", "unknown")])
    order = {view.id: view.index + 1 for view in result["blocks"]}
    actual = {(order.get(finding.get("consent_block_id")), finding["rule_id"]): finding for finding in result["findings"]}
    mismatches = []
    for item in CASES[name]["expect"]:
        finding = actual.get((item["block"], item["rule"]))
        got = finding["status"] if finding else "not_applicable"
        if got != item["status"]:
            note = f" — 검수 메모: {item['note']}" if item.get("note") else ""
            mismatches.append(f"블록 {item['block']} '{item.get('title', '')}' {item['rule']}: 검수 {LABELS[item['status']]} / 도구 {LABELS[got]}{note}")
    assert not mismatches, f"{name}: 검수 판정과 다른 {len(mismatches)}건\n" + "\n".join(mismatches)
