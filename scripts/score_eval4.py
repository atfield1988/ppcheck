#!/usr/bin/env python3
"""평가용 세트 4(12장) 채점 — 첫 측정의 판정 행(옛 블록 번호)을 지금 엔진의 블록에 대응해 채점한다(실제 OCR 사용).

    python scripts/score_eval4.py <작업 사본 폴더> [--json 출력.json]

작업 사본 폴더(저장소 밖)에는 images/new_NN.png(캡처, sha256 은 docs/metrics/eval4/judgments.yaml)와 analysis/new_NN.json
(첫 측정 때 동결 엔진의 분석 결과)이 있어야 한다. 캡처는 저장소에 넣지 않는다.

대응: 옛 블록의 글자 영역 → 지금 분석에서 그 영역들이 가장 많이 속한 레이아웃 블록 → 그 블록이 합쳐진 판정 단위.
OCR·컨트롤 탐지는 같으므로 영역 id 가 두 분석에서 같은 영역을 가리킨다(글자로 확인한다).

채점 방식 보정(2026-12-14 사용자 지시): 옛 블록 둘 이상이 지금 블록 하나에 대응하면 같은 사실을 두 번 세게 된다(new_02 옛 블록 1·2).
(캡처, 대응한 지금 블록, 규칙, 정답)이 같은 행은 한 묶음으로 한 번만 센다. 묶음의 도구 판정은 구성 행이 모두 맞을 때만 맞음이고,
아니면 가장 나쁜 범주(잘못된 위반 > 오탐 > 확인필요→위반 > 과대 > 미탐 > 기타 > 보류)의 행으로 센다. 정답이 다른 행은 합치지 않는다.
같은 묶음을 첫 측정의 동결 판정(first_measurement.json)에도 적용해 첫 측정·지금 수치를 같은 기준으로 낸다. 첫 측정 고정 기록은 고치지 않는다.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.services import accuracy  # noqa: E402
from app.services.offline import analyse_files  # noqa: E402

EVAL4 = ROOT / "docs" / "metrics" / "eval4"
KAKAO = {"new_07.png", "new_08.png"}   # 같은 회사 참고 집계(2026-12-12 사용자 결정)
LISTED = {"violation", "deficient", "needs_review", "conforming"}
SEVERITY = ["wrong_violation", "false_positive", "review_to_violation", "over_severity", "false_negative", "other", "deferred", "match"]
KEYS = ("total", "match", "substantive_match", "wrong_violation", "false_positive", "over_severity", "review_to_violation", "false_negative", "other", "deferred")


def block_mapping(old: dict, result: dict) -> dict[int, int | None]:
    """옛 블록 번호(1부터) → 지금 판정 단위 번호(1부터)."""
    new_regions = {region["id"]: region for region in result["regions"]}
    for region in old["regions"]:
        if new_regions[region["id"]]["text"] != region["text"]:
            raise SystemExit(f"영역 글자가 다름 — OCR 이 첫 측정과 다르다: {region['id']}")
    views = {view.id: view for view in result["blocks"]}
    unit_of = {vid: (view.merged_into or vid) for vid, view in views.items()}
    number = {view.id: view.index + 1 for view in result["blocks"]}
    mapping = {}
    for index in range(len(old["blocks"])):
        members = [r["id"] for r in old["regions"] if r.get("consent_block_id") == f"b{index}" and r["kind"] == "text"]
        votes = Counter(new_regions[rid].get("consent_block_id") for rid in members)
        layout_block = votes.most_common(1)[0][0] if votes else None
        mapping[index + 1] = number.get(unit_of.get(layout_block)) if layout_block else None
    return mapping


def score(expected: str, got: str) -> dict:
    return {"expected": expected, "got": got, "category": accuracy.classify(expected, got), "wrong_violation": accuracy.is_wrong_violation(expected, got)}


def collapse(scored: list[dict]) -> dict:
    """한 묶음의 행들 → 한 행. 하나라도 틀리면 가장 나쁜 행."""
    return min(scored, key=lambda s: SEVERITY.index("wrong_violation" if s["wrong_violation"] else s["category"]))


def summary(items: list[dict]) -> dict:
    s = accuracy.summarise(items)
    return {**{key: s[key] for key in KEYS}, "tool_needs_review": sum(1 for item in items if item["got"] == "needs_review")}


def parts(items: list[dict]) -> dict:
    return {"all12": summary(items), "ref10": summary([i for i in items if i["capture"] not in KAKAO]),
            "kakao2": summary([i for i in items if i["capture"] in KAKAO])}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("workdir", type=Path)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    truth = yaml.safe_load((EVAL4 / "judgments.yaml").read_text(encoding="utf-8"))["captures"]
    first = json.loads((EVAL4 / "first_measurement.json").read_text(encoding="utf-8"))
    first_got = {(r["capture"], r["block"], r["rule"]): r["got"] for r in first["rows"]}
    rows, outside, mappings = [], [], {}
    for name in sorted(truth):
        old = json.loads((args.workdir / "analysis" / (Path(name).stem + ".json")).read_text(encoding="utf-8"))
        result = analyse_files([args.workdir / "images" / name], capture_states=["unknown"])
        mapping = mappings[name] = block_mapping(old, result)
        number = {view.id: view.index + 1 for view in result["blocks"]}
        found = {(number[f["consent_block_id"]], f["rule_id"]): f for f in result["findings"] if f.get("consent_block_id") in number}
        keys = {(mapping.get(item["block"]), item["rule"]) for item in [*truth[name].get("expect", []), *truth[name].get("missed", [])]}
        for item in truth[name].get("expect", []):
            block = mapping.get(item["block"])
            f = found.get((block, item["rule"]))
            rows.append({"capture": name, "old_block": item["block"], "block": block, "rule": item["rule"], "expected": item["status"],
                         "now": (f["status"] if f else None) or "not_applicable", "first": first_got[(name, item["block"], item["rule"])]})
        outside += [{"capture": name, "block": block, "rule": rule, "status": f["status"]} for (block, rule), f in sorted(found.items())
                    if (block, rule) not in keys and f["status"] in LISTED and not accuracy.is_default_review(f)]
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        groups[(row["capture"], row["block"], row["rule"], row["expected"])].append(row)
    out: dict = {"mappings": {n: {str(k): v for k, v in m.items()} for n, m in mappings.items()}, "outside": outside,
                 "duplicate_groups": [{"capture": k[0], "block": k[1], "rule": k[2], "expected": k[3], "old_blocks": [m["old_block"] for m in g],
                                       "first": [m["first"] for m in g], "now": [m["now"] for m in g]} for k, g in sorted(groups.items(), key=str) if len(g) > 1]}
    for which in ("first", "now"):
        raw = [{**score(r["expected"], r[which]), "capture": r["capture"]} for r in rows]
        dedup = [{**collapse([score(m["expected"], m[which]) for m in g]), "capture": k[0]} for k, g in sorted(groups.items(), key=str)]
        out[which] = {"raw": parts(raw), "dedup": parts(dedup)}
    text = json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True)
    if args.json:
        args.json.write_text(text + "\n", encoding="utf-8")
    for which in ("first", "now"):
        for label in ("raw", "dedup"):
            for part, s in out[which][label].items():
                print(which, label, part, json.dumps(s, ensure_ascii=False, sort_keys=True))
    print("duplicate_groups", json.dumps(out["duplicate_groups"], ensure_ascii=False))
    print("outside", json.dumps(outside, ensure_ascii=False))


if __name__ == "__main__":
    main()
