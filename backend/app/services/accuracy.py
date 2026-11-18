"""검수 판정 대비 도구 정확도 지표(R1). 순수 계산 모듈 — OCR·파일 접근 없음.

단위는 (캡처, 블록, 규칙). 판정 목록(judgments.yaml)에 기대 상태가 있는 쌍만 오류를 센다.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

DEFINITE_BAD = ("violation", "deficient")
GOOD = ("conforming", "not_applicable")
CATEGORIES = ("match", "false_positive", "over_severity", "false_negative", "deferred", "other")
ERROR_CATEGORIES = ("false_positive", "over_severity", "false_negative", "other")
STATUS_ORDER = ("violation", "deficient", "needs_review", "conforming", "not_applicable")
SMALL_SAMPLE_MAX = 3
# 판정표 제외 기준(scripts/review_sheet.py 와 공유): 수동 확인 규칙·구체적 지적 없는 기본 확인필요
GENERIC_REASONS = ("화면 캡처만으로 판단할 수 없는 규칙", "화면에서 문제 문구는 발견되지 않았으나")


def is_default_review(status: str, reason: str) -> bool:
    return status == "needs_review" and any(text in (reason or "") for text in GENERIC_REASONS)


def classify(expected: str, got: str) -> str:
    """검수 상태(expected)와 도구 상태(got)의 조합을 분류한다."""
    if expected == got:
        return "match"
    if expected in GOOD and got in DEFINITE_BAD:
        return "false_positive"
    if expected == "deficient" and got == "violation":
        return "over_severity"
    if expected in DEFINITE_BAD and got in GOOD:
        return "false_negative"
    if expected != "needs_review" and got == "needs_review":
        return "deferred"
    return "other"


def is_wrong_violation(expected: str, got: str) -> bool:
    """잘못된 위반 = 오탐 중 도구 violation + 과대 판정."""
    category = classify(expected, got)
    return category == "over_severity" or (category == "false_positive" and got == "violation")


def ocr_signal(finding: Mapping[str, Any] | None, regions_by_id: Mapping[str, Mapping[str, Any]], low_threshold: float) -> dict[str, Any]:
    """OCR 의심 신호(확정 원인이 아님): 근거 영역 중 신뢰도가 임계값 미만인 것이 있는지, 최저 신뢰도, 근거 quote."""
    confidences, quotes = [], []
    for item in (finding or {}).get("evidence", []):
        if item.get("kind") != "region":
            continue
        region = regions_by_id.get(item.get("region_id"))
        if region is None:
            continue
        confidences.append(round(float(region.get("confidence", 1.0)), 4))
        quotes.append(str(item.get("quote", "")))
    lowest = min(confidences) if confidences else None
    return {"suspect": bool(confidences) and lowest < low_threshold, "min_confidence": lowest, "quotes": quotes, "has_evidence": bool(confidences)}


def _zero() -> dict[str, int]:
    return {"total": 0, **{category: 0 for category in CATEGORIES}, "wrong_violation": 0}


def _rate(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 4) if denominator else 0.0


def summarise(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    counts = _zero()
    states = {status: {"expected": 0, "tool": 0} for status in STATUS_ORDER}
    for row in rows:
        counts["total"] += 1
        counts[row["category"]] += 1
        counts["wrong_violation"] += int(row["wrong_violation"])
        states[row["expected"]]["expected"] += 1
        states[row["got"]]["tool"] += 1
    counts["deferred_rate"] = _rate(counts["deferred"], counts["total"])
    counts["match_rate"] = _rate(counts["match"], counts["total"])
    counts["small_sample"] = 0 < counts["total"] <= SMALL_SAMPLE_MAX
    counts["states"] = states
    return counts


def judged_rows(captures: Mapping[str, Mapping[str, Any]], analyses: Mapping[str, Mapping[str, Any]], low_threshold: float) -> list[dict[str, Any]]:
    """captures: judgments.yaml 의 captures. analyses[이름]: {'order': {block_id: 번호}, 'findings': [...], 'regions': [...]}."""
    rows: list[dict[str, Any]] = []
    for name in sorted(captures):
        analysis = analyses[name]
        regions_by_id = {region["id"]: region for region in analysis["regions"]}
        actual = {(analysis["order"].get(finding.get("consent_block_id")), finding["rule_id"]): finding for finding in analysis["findings"]}
        for item in captures[name]["expect"]:
            finding = actual.get((item["block"], item["rule"]))
            got = finding["status"] if finding else "not_applicable"
            category = classify(item["status"], got)
            row = {
                "capture": name, "split": captures[name].get("split", ""), "kind": captures[name].get("kind", ""), "block": item["block"], "title": item.get("title", ""),
                "rule": item["rule"], "expected": item["status"], "got": got, "category": category, "wrong_violation": is_wrong_violation(item["status"], got),
                "reason": (finding or {}).get("reason", ""),
            }
            if category in ERROR_CATEGORIES:
                row["ocr_suspect"] = ocr_signal(finding, regions_by_id, low_threshold)
                if "ocr_cause" in item:
                    row["ocr_cause"] = item["ocr_cause"]
            rows.append(row)
    return sorted(rows, key=lambda row: (row["capture"], row["block"], row["rule"]))


def unlisted_findings(captures: Mapping[str, Mapping[str, Any]], analyses: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    """판정 목록 밖 지적. 판정표 제외 기준(수동 확인 규칙·기본 확인필요)은 뺀다. 블록이 없는 finding 도 판정표에 없으므로 뺀다."""
    out: list[dict[str, Any]] = []
    for name in sorted(analyses):
        analysis = analyses[name]
        listed = {(item["block"], item["rule"]) for item in captures.get(name, {}).get("expect", [])}
        for finding in analysis["findings"]:
            block = analysis["order"].get(finding.get("consent_block_id"))
            if block is None or (block, finding["rule_id"]) in listed or is_default_review(finding["status"], finding.get("reason", "")):
                continue
            out.append({"capture": name, "block": block, "rule": finding["rule_id"], "title": finding.get("title", ""), "status": finding["status"], "reason": finding.get("reason", "")})
    return sorted(out, key=lambda row: (row["capture"], row["block"], row["rule"]))


def build_metrics(rows: Sequence[Mapping[str, Any]], unlisted: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    def group(key: str) -> dict[str, Any]:
        return {value: summarise([row for row in rows if row[key] == value]) for value in sorted({row[key] for row in rows})}

    unlisted_counts = {status: sum(1 for row in unlisted if row["status"] == status) for status in STATUS_ORDER}
    return {
        "overall": summarise(rows), "by_split": group("split"), "by_kind": group("kind"), "by_rule": group("rule"), "by_capture": group("capture"),
        "wrong_violations": [row for row in rows if row["wrong_violation"]],
        "errors": [row for row in rows if row["category"] in ERROR_CATEGORIES],
        "unlisted": {"counts": unlisted_counts, "items": list(unlisted)},
    }
