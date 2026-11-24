"""검수자 판정 회귀 테스트. tests/fixtures/real/judgments.yaml 의 판정을 실제 OCR 분석 결과와 대조한다.

판정은 scripts/review_sheet.py → (검수자 기입) → scripts/import_review_sheet.py 로 쌓인다.
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from app.services import accuracy
from app.services.offline import analyse_files

REAL = Path(__file__).resolve().parent / "fixtures" / "real"
JUDGMENTS = REAL / "judgments.yaml"
ALL_CAPTURES = (yaml.safe_load(JUDGMENTS.read_text(encoding="utf-8")) or {}).get("captures", {}) if JUDGMENTS.is_file() else {}
# 개발용(split: dev)만 기대 판정과 대조한다. 평가용(holdout)은 "판정과 다르면 규칙을 고친다"는 압력이 튜닝 신호가 되어 평가용 점수를 오염시키므로
# skip 으로 남기지 않고 파라미터 목록에서 아예 뺀다. 평가용 점검은 지표 보고서(scripts/measure_accuracy.py)와, 평가용을 포함하는
# tests/test_accuracy.py 의 잘못된 위반 0건·블록 불일치 0건 게이트가 맡는다.
CASES = {name: entry for name, entry in ALL_CAPTURES.items() if entry.get("split") == "dev"}
LABELS = {"violation": "위반", "deficient": "미흡", "needs_review": "확인필요", "conforming": "적합", "not_applicable": "해당없음"}


@pytest.mark.ocr
@pytest.mark.parametrize("name", sorted(CASES))
def test_reviewer_judgments(name):
    pages = accuracy.page_files(name, CASES[name])  # 여러 장 판정 단위(R4-3)
    result = analyse_files([REAL / page["file"] for page in pages], capture_states=[page["capture_state"] for page in pages])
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
