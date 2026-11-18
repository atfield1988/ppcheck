"""정확도 지표(R1): 분류 단위 테스트(OCR 없음), 데이터셋 구분 검증, 잘못된 위반 0건 게이트(실제 OCR)."""
from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
import yaml

from app import config
from app.services import accuracy
from app.services.offline import analyse_files

REAL = Path(__file__).resolve().parent / "fixtures" / "real"
JUDGMENTS = REAL / "judgments.yaml"
CAPTURES = (yaml.safe_load(JUDGMENTS.read_text(encoding="utf-8")) or {}).get("captures", {})
SPLITS = {"dev", "holdout"}
KINDS = {"web", "modal", "paper", "list", "mobile", "dark", "toggle"}


@pytest.mark.parametrize(
    ("expected", "got", "category", "wrong"),
    [
        ("conforming", "violation", "false_positive", True),
        ("not_applicable", "violation", "false_positive", True),
        ("conforming", "deficient", "false_positive", False),
        ("not_applicable", "deficient", "false_positive", False),
        ("deficient", "violation", "over_severity", True),
        ("violation", "conforming", "false_negative", False),
        ("deficient", "not_applicable", "false_negative", False),
        ("violation", "needs_review", "deferred", False),
        ("conforming", "needs_review", "deferred", False),
        ("deficient", "deficient", "match", False),
        ("needs_review", "needs_review", "match", False),
        ("violation", "deficient", "other", False),  # 정의에 없는 조합은 오탐·미탐으로 섞지 않는다
        ("needs_review", "violation", "other", False),
        ("needs_review", "conforming", "other", False),
        ("conforming", "not_applicable", "other", False),
    ],
)
def test_classify(expected, got, category, wrong):
    assert accuracy.classify(expected, got) == category
    assert accuracy.is_wrong_violation(expected, got) is wrong


def test_summary_counts_and_small_sample():
    rows = [{"category": c, "wrong_violation": w, "expected": e, "got": g} for c, w, e, g in [
        ("match", False, "deficient", "deficient"), ("false_positive", True, "conforming", "violation"), ("deferred", False, "violation", "needs_review"),
    ]]
    summary = accuracy.summarise(rows)
    assert (summary["total"], summary["match"], summary["false_positive"], summary["deferred"], summary["wrong_violation"]) == (3, 1, 1, 1, 1)
    assert summary["deferred_rate"] == 0.3333 and summary["small_sample"] is True
    assert accuracy.summarise([])["small_sample"] is False


def _analysis(findings, regions):
    return {"order": {"b0": 1}, "findings": findings, "regions": regions}


def test_judged_rows_unlisted_and_ocr_signal():
    finding = {"rule_id": "R-1", "status": "violation", "consent_block_id": "b0", "reason": "문제 문구", "title": "t",
               "evidence": [{"kind": "region", "region_id": "r0", "quote": "흐린글"}, {"kind": "search_area", "region_id": None, "quote": ""}]}
    other = {"rule_id": "R-2", "status": "deficient", "consent_block_id": "b0", "reason": "x", "title": "t2", "evidence": []}
    generic = {"rule_id": "R-3", "status": "needs_review", "consent_block_id": "b0", "reason": "화면 캡처만으로 판단할 수 없는 규칙", "title": "t3", "evidence": []}
    analyses = {"a.png": _analysis([finding, other, generic], [{"id": "r0", "confidence": 0.4}])}
    captures = {"a.png": {"split": "dev", "kind": "web", "expect": [
        {"block": 1, "rule": "R-1", "status": "conforming"}, {"block": 1, "rule": "R-9", "status": "violation", "ocr_cause": True}]}}
    rows = accuracy.judged_rows(captures, analyses, 0.55)
    assert [(row["rule"], row["category"]) for row in rows] == [("R-1", "false_positive"), ("R-9", "false_negative")]
    assert rows[0]["ocr_suspect"] == {"suspect": True, "min_confidence": 0.4, "quotes": ["흐린글"], "has_evidence": True}
    assert rows[1]["ocr_suspect"]["has_evidence"] is False and rows[1]["ocr_cause"] is True
    unlisted = accuracy.unlisted_findings(captures, analyses)
    assert [(row["rule"], row["status"]) for row in unlisted] == [("R-2", "deficient")]  # 판정 목록 안·기본 확인필요는 제외
    metrics = accuracy.build_metrics(rows, unlisted)
    assert metrics["unlisted"]["counts"]["deficient"] == 1 and len(metrics["wrong_violations"]) == 1


def test_dataset_fields_and_holdout_frozen():
    """모든 캡처에 split·kind가 있고, holdout 은 이미지 SHA-256이 기록된 값과 같아야 한다(고정)."""
    for name, entry in CAPTURES.items():
        assert entry.get("split") in SPLITS, f"{name}: split 은 dev|holdout"
        assert entry.get("kind") in KINDS, f"{name}: kind 는 {sorted(KINDS)} 중 하나"
        if entry["split"] == "holdout":
            digest = hashlib.sha256((REAL / name).read_bytes()).hexdigest()
            assert entry.get("sha256") == digest, f"{name}: holdout 캡처가 바뀌었거나 sha256이 없다(판정 후 고정)"


@pytest.mark.ocr
def test_no_wrong_violations_in_judged_list():
    """게이트: 판정 목록 안의 잘못된 위반(오탐 중 도구 위반 + 과대 판정)은 0건이어야 한다. 목록 밖 지적은 실패 조건이 아니다."""
    analyses = {}
    for name in sorted(CAPTURES):
        result = analyse_files([REAL / name])
        analyses[name] = {"order": {view.id: view.index + 1 for view in result["blocks"]}, "findings": result["findings"], "regions": result["regions"]}
    rows = accuracy.judged_rows(CAPTURES, analyses, config.thresholds()["ocr"]["minimum_confidence_for_auto_pattern"])
    wrong = [f"{row['capture']} 블록 {row['block']} {row['rule']}: 검수 {row['expected']} / 도구 {row['got']}" for row in rows if row["wrong_violation"]]
    assert not wrong, f"잘못된 위반 {len(wrong)}건\n" + "\n".join(wrong)
