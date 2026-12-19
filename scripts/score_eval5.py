#!/usr/bin/env python3
"""평가용 세트 5(20장) 채점 — 2차 일반화 측정(동결 태그 eval-freeze-2026-12b 엔진의 분석 결과를 정답과 대조).

    python scripts/score_eval5.py <작업 사본 폴더> [--json 출력.json] [--reanalyse]

작업 사본 폴더(저장소 밖)에는 images/s5_NN.png(캡처, sha256 은 docs/metrics/eval5/judgments.yaml)와 analysis/s5_NN.json
(동결 태그 엔진의 분석 결과, results5/run_blind.py 가 만든 것)이 있어야 한다. 캡처는 저장소에 넣지 않는다.

판정표가 도구 블록으로 만들어졌으므로 (캡처, 블록 번호, 규칙)으로 바로 대조한다(블록 대응 불필요). 도구 finding 이 없으면 해당없음.
--reanalyse: 지금 저장소 엔진으로 다시 분석해 저장된 분석과 (블록, 규칙, 상태)가 같은지 확인한다(다르면 실패).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.services import accuracy  # noqa: E402

EVAL5 = ROOT / "docs" / "metrics" / "eval5"
LISTED = {"violation", "deficient", "needs_review", "conforming"}
KEYS = ("total", "match", "substantive_match", "wrong_violation", "false_positive", "over_severity", "review_to_violation", "false_negative", "other", "deferred")


def findings_by_key(analysis: dict) -> dict[tuple[int, str], dict]:
    number = {f"b{index}": block["block"] for index, block in enumerate(analysis["blocks"])}
    assert [b["block"] for b in analysis["blocks"]] == list(range(1, len(analysis["blocks"]) + 1))
    out = {}
    for finding in analysis["findings"]:
        bid = finding.get("consent_block_id")
        if bid is None:
            continue
        key = (number[bid], finding["rule_id"])
        assert key not in out, key
        out[key] = finding
    return out


def summary(items: list[dict]) -> dict:
    s = accuracy.summarise(items)
    return {**{key: s[key] for key in KEYS}, "match_rate": s["match_rate"], "substantive_match_rate": s["substantive_match_rate"],
            "tool_needs_review": sum(1 for i in items if i["got"] == "needs_review"),
            "expected_needs_review": sum(1 for i in items if i["expected"] == "needs_review")}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("workdir", type=Path)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--reanalyse", action="store_true")
    args = parser.parse_args()
    truth = yaml.safe_load((EVAL5 / "judgments.yaml").read_text(encoding="utf-8"))
    sha = {i["file"]: i["sha256"] for i in truth["meta"]["images"]}
    rows, extras, blocks, reanalysis = [], [], [], {}
    for name, cap in truth["captures"].items():
        image = args.workdir / "images" / name
        if hashlib.sha256(image.read_bytes()).hexdigest() != sha[name]:
            raise SystemExit(f"캡처 sha256 다름: {name}")
        analysis = json.loads((args.workdir / "analysis" / (Path(name).stem + ".json")).read_text(encoding="utf-8"))
        found = findings_by_key(analysis)
        if args.reanalyse:
            from app.services.offline import analyse_files
            result = analyse_files([image], capture_states=["unknown"])
            number = {view.id: view.index + 1 for view in result["blocks"]}
            now = {(number[f["consent_block_id"]], f["rule_id"]): f["status"] for f in result["findings"] if f.get("consent_block_id") in number}
            saved = {k: f["status"] for k, f in found.items()}
            reanalysis[name] = now == saved
            if now != saved:
                raise SystemExit(f"다시 분석한 판정이 저장된 분석과 다름: {name}")
        judged_keys = {(i["block"], i["rule"]) for i in cap["expect"]}
        for item in cap["expect"]:
            f = found.get((item["block"], item["rule"]))
            got = (f["status"] if f else None) or "not_applicable"
            rows.append({"capture": name, "company": cap["company_group"], "block": item["block"], "rule": item["rule"], "expected": item["status"], "got": got,
                         "category": accuracy.classify(item["status"], got), "wrong_violation": accuracy.is_wrong_violation(item["status"], got),
                         "substantive": accuracy.is_substantive_match(item["status"], got), "draft_agreement": item["draft_agreement"], "basis": item["basis"],
                         "reason": (f or {}).get("reason", ""), "reason_codes": (f or {}).get("reason_codes", [])})
        for item in cap["missed"]:
            f = found.get((item["block"], item["rule"]))
            got = (f["status"] if f else None) or "not_evaluated"
            in_sheet = (item["block"], item["rule"]) in judged_keys
            listed = bool(f) and f["status"] in LISTED and not accuracy.is_default_review(f)
            caught = got == item["status"] and listed
            extras.append({"capture": name, "block": item["block"], "rule": item["rule"], "expected": item["status"], "got": got,
                           "default_review": bool(f) and accuracy.is_default_review(f), "already_judged_row": in_sheet, "caught": caught,
                           "reason": (f or {}).get("reason", ""), "basis": item["basis"]})
        for b in cap["blocks"]:
            blocks.append({"capture": name, "block": b["block"], "split_issue": bool(b.get("split_issue"))})
    split_keys = {(b["capture"], b["block"]) for b in blocks if b["split_issue"]}
    companies = defaultdict(list)
    for r in rows:
        companies[r["company"]].append(r)
    by_company = {c: summary(items) for c, items in sorted(companies.items())}
    out = {
        "main": summary(rows),
        "agree3": summary([r for r in rows if r["draft_agreement"] == 3]),
        "decided": summary([r for r in rows if r["basis"] == "검수 결정"]),
        "by_company": by_company,
        "company_mean": {"companies": len(by_company),
                         "match_rate": round(sum(s["match_rate"] for s in by_company.values()) / len(by_company), 4),
                         "substantive_match_rate": round(sum(s["substantive_match_rate"] for s in by_company.values()) / len(by_company), 4)},
        "by_capture": {n: summary([r for r in rows if r["capture"] == n]) for n in truth["captures"]},
        "blocks": {"total": len(blocks), "split_issue": len(split_keys), "captures": sorted({c for c, _ in split_keys}),
                   "judged_rows_in_split_blocks": sum(1 for r in rows if (r["capture"], r["block"]) in split_keys)},
        "extras": extras, "rows": rows, "reanalysis_same": reanalysis,
    }
    text = json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True)
    if args.json:
        args.json.write_text(text + "\n", encoding="utf-8")
    for key in ("main", "agree3", "decided", "company_mean", "blocks"):
        print(key, json.dumps(out[key], ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
