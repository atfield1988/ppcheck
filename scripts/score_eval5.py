#!/usr/bin/env python3
"""평가용 세트 5(20장) 채점 — 2차 일반화 측정(동결 태그 eval-freeze-2026-12b 엔진의 분석 결과를 정답과 대조).

    python scripts/score_eval5.py <작업 사본 폴더> [--json 출력.json] [--reanalyse] [--adjudicated] [--current]

작업 사본 폴더(저장소 밖)에는 images/s5_NN.png(캡처, sha256 은 docs/metrics/eval5/judgments.yaml)와 analysis/s5_NN.json
(동결 태그 엔진의 분석 결과, results5/run_blind.py 가 만든 것)이 있어야 한다. 캡처는 저장소에 넣지 않는다.

판정표가 도구 블록으로 만들어졌으므로 (캡처, 블록 번호, 규칙)으로 바로 대조한다(블록 대응 불필요). 도구 finding 이 없으면 해당없음.
--reanalyse: 지금 저장소 엔진으로 다시 분석해 저장된 분석과 (블록, 규칙, 상태)가 같은지 확인한다(다르면 실패). 첫 측정 재현용.
--adjudicated: 첫 측정 뒤 검수자가 바꾼 정답(adjudicated: true — 판정은 status, 블록 분할은 split_issue)으로 센다. 없으면 처음 정답
  (blind_status·blind_split_issue)으로 센다 — 기본값은 첫 측정 고정 기록(measurement.*)을 그대로 재현한다.
--current: 저장된(동결) 분석 대신 지금 엔진으로 다시 분석한 판정으로 센다(회귀 세트 성격, 일반화 지표 아님 — 2026-12-20 세트 5 analysed).
  레이아웃 블록(번호·첫 줄·제목)이 동결 분석과 같아야 한다(다르면 실패 — 행 대응이 필요해짐). 단 정답이 분할 이상(split_issue)으로 표시한 블록이
  바로 앞 블록에 합쳐진 것은 그 앞 블록에 대응시키고 structure_changes 에 absorbed 로 적는다(2026-12-22, s5_12 블록 7 → 6). 제외 코드·판정 단위 병합이 바뀐 블록은
  structure_changes 로 나열하고, 다른 판정 단위에 합쳐진 블록의 행은 그 판정 단위의 판정으로 센다. 그러면 같은 사실이 두 번 셀 수 있어
  (캡처, 판정 단위, 규칙, 정답)이 같은 행은 한 번만 센다(세트 4 채점 방식 보정과 같음, 2026-12-14 사용자 지시). 동결 판정 대비 바뀐 행과
  판정 목록 밖 새 위반을 함께 낸다.
보정 정답에 추가한 행(missed 의 added: true, 첫 측정에 없던 행)은 --adjudicated 에서만 센다.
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

from app import database  # noqa: E402,F401  (저장 폴더를 정하지 않았으면 여기서 멈춘다)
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


def current_analysis(image: Path) -> dict:
    """지금 엔진의 분석을 저장된 분석과 같은 모양({blocks, findings})으로(run_blind.py 와 같은 블록 정보)."""
    from app.services.offline import analyse_files
    result = analyse_files([image], capture_states=["unknown"])
    blocks = []
    for view in result["blocks"]:
        members = [*view.texts, *view.controls]
        first = min(view.texts, key=lambda r: (r["bbox"][1], r["bbox"][0]))["text"] if view.texts else ""
        y = f"{round(min(r['bbox'][1] for r in members))}~{round(max(r['bbox'][3] for r in members))}" if members else "~"
        blocks.append({"block": view.index + 1, "first_line": first, "y": y, "header": view.header_text, "skip_code": view.skip_code,
                       "unit": next((other.index + 1 for other in result["blocks"] if other.id == view.merged_into), view.index + 1)})
    rename = {view.id: f"b{view.index}" for view in result["blocks"]}
    findings = [{**finding, "consent_block_id": rename.get(finding.get("consent_block_id"))} for finding in result["findings"]]
    return {"blocks": blocks, "findings": findings}


def signature(analysis: dict) -> list[tuple]:
    """레이아웃 블록 대조 키(번호·첫 줄·제목). 위치(y)는 판정 단위에 합친 조각 글자까지 넣어 잰 값이라 병합이 바뀌면 달라져 쓰지 않는다."""
    return [(b["block"], b["first_line"], b["header"]) for b in analysis["blocks"]]


def match_blocks(frozen: dict, analysis: dict, split_blocks: set[int]) -> dict[int, int] | None:
    """동결 블록 번호 → 지금 블록 번호. 지금 없는 동결 블록은 정답이 분할 이상으로 표시한 것일 때만 바로 앞 블록에 대응시킨다. 그 밖의 차이는 None."""
    now = [(b["first_line"], b["header"]) for b in analysis["blocks"]]
    mapping: dict[int, int] = {}
    position = 0
    for block in frozen["blocks"]:
        if position < len(now) and (block["first_line"], block["header"]) == now[position]:
            position += 1
        elif position == 0 or block["block"] not in split_blocks:
            return None
        mapping[block["block"]] = position
    return mapping if position == len(now) else None


def summary(items: list[dict]) -> dict:
    s = accuracy.summarise(items)
    return {**{key: s[key] for key in KEYS}, "match_rate": s["match_rate"], "substantive_match_rate": s["substantive_match_rate"],
            "tool_needs_review": sum(1 for i in items if i["got"] == "needs_review"),
            "expected_needs_review": sum(1 for i in items if i["expected"] == "needs_review")}


def truth_status(item: dict, adjudicated: bool) -> str:
    return item["status"] if adjudicated or not item.get("adjudicated") else item["blind_status"]


def truth_split(block: dict, adjudicated: bool) -> bool:
    return bool(block.get("split_issue") if adjudicated or not block.get("adjudicated") else block.get("blind_split_issue"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("workdir", type=Path)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--reanalyse", action="store_true")
    parser.add_argument("--adjudicated", action="store_true")
    parser.add_argument("--current", action="store_true")
    args = parser.parse_args()
    truth = yaml.safe_load((EVAL5 / "judgments.yaml").read_text(encoding="utf-8"))
    sha = {i["file"]: i["sha256"] for i in truth["meta"]["images"]}
    rows, extras, blocks, reanalysis, changed, new_violations, structure, duplicates = [], [], [], {}, [], [], [], []
    for name, cap in truth["captures"].items():
        image = args.workdir / "images" / name
        if hashlib.sha256(image.read_bytes()).hexdigest() != sha[name]:
            raise SystemExit(f"캡처 sha256 다름: {name}")
        frozen = json.loads((args.workdir / "analysis" / (Path(name).stem + ".json")).read_text(encoding="utf-8"))
        saved = findings_by_key(frozen)
        found = saved
        if args.reanalyse:
            from app.services.offline import analyse_files
            result = analyse_files([image], capture_states=["unknown"])
            number = {view.id: view.index + 1 for view in result["blocks"]}
            now = {(number[f["consent_block_id"]], f["rule_id"]): f["status"] for f in result["findings"] if f.get("consent_block_id") in number}
            reanalysis[name] = now == {k: f["status"] for k, f in saved.items()}
            if not reanalysis[name]:
                raise SystemExit(f"다시 분석한 판정이 저장된 분석과 다름: {name}")
        if args.current:
            analysis = current_analysis(image)
            same = match_blocks(frozen, analysis, {b["block"] for b in cap["blocks"] if truth_split(b, args.adjudicated)})
            if same is None:
                raise SystemExit(f"블록 구조가 동결 분석과 다름(행 대응 필요): {name}\n{signature(frozen)}\n{signature(analysis)}")
            current = {b["block"]: b for b in analysis["blocks"]}
            unit = {old: current[new]["unit"] for old, new in same.items()}
            absorbed = [old for old, new in same.items() if old - 1 in same and same[old - 1] == new]
            structure += [{"capture": name, "block": old, "absorbed_into": same[old]} for old in absorbed]
            origin = {new: old for old, new in same.items() if old not in absorbed}
            for old, new in ((b, current[same[b["block"]]]) for b in frozen["blocks"] if b["block"] not in absorbed):
                if old["skip_code"] != new["skip_code"] or new["unit"] != new["block"]:
                    structure.append({"capture": name, "block": new["block"], "header": new["header"], "before_skip": old["skip_code"], "after_skip": new["skip_code"], "unit": new["unit"]})
            found = findings_by_key(analysis)
        else:
            unit = {}
        judged_keys = {(unit.get(i["block"], i["block"]), i["rule"]) for i in cap["expect"]}
        seen = set()
        for item in cap["expect"]:
            expected = truth_status(item, args.adjudicated)
            target = unit.get(item["block"], item["block"])
            group = (name, target, item["rule"], expected)
            if group in seen:
                duplicates.append({"capture": name, "block": item["block"], "unit": target, "rule": item["rule"], "expected": expected})
                continue
            seen.add(group)
            f = found.get((target, item["rule"]))
            got = (f["status"] if f else None) or "not_applicable"
            rows.append({"capture": name, "company": cap["company_group"], "block": item["block"], "rule": item["rule"], "expected": expected, "got": got,
                         "category": accuracy.classify(expected, got), "wrong_violation": accuracy.is_wrong_violation(expected, got),
                         "substantive": accuracy.is_substantive_match(expected, got), "draft_agreement": item["draft_agreement"], "basis": item["basis"],
                         "reason": (f or {}).get("reason", ""), "reason_codes": (f or {}).get("reason_codes", [])})
            if args.adjudicated or args.current:
                rows[-1]["adjudicated"] = bool(item.get("adjudicated"))
            if args.current:
                before = (saved.get((item["block"], item["rule"])) or {}).get("status") or "not_applicable"
                if before != got or (saved.get((item["block"], item["rule"])) or {}).get("reason", "") != (f or {}).get("reason", ""):
                    changed.append({"capture": name, "block": item["block"], "rule": item["rule"], "expected": expected, "before": before, "after": got,
                                    "before_match": before == expected, "after_match": got == expected, "status_changed": before != got,
                                    "after_reason": (f or {}).get("reason", "")})
        if args.current:
            for key, f in sorted(found.items()):
                was = (saved.get((origin[key[0]], key[1])) or {}).get("status")
                if f["status"] == "violation" and was != "violation" and key not in judged_keys:
                    new_violations.append({"capture": name, "block": key[0], "rule": key[1], "before": was or "not_applicable", "reason": f.get("reason", "")})
        for item in cap["missed"]:
            if item.get("added") and not args.adjudicated:
                continue   # 보정 정답에 추가한 행은 첫 측정 재현에서 세지 않는다
            f = found.get((unit.get(item["block"], item["block"]), item["rule"]))
            got = (f["status"] if f else None) or "not_evaluated"
            in_sheet = (unit.get(item["block"], item["block"]), item["rule"]) in judged_keys
            listed = bool(f) and f["status"] in LISTED and not accuracy.is_default_review(f)
            caught = got == item["status"] and listed
            extras.append({"capture": name, "block": item["block"], "rule": item["rule"], "expected": item["status"], "got": got,
                           "default_review": bool(f) and accuracy.is_default_review(f), "already_judged_row": in_sheet, "caught": caught,
                           "reason": (f or {}).get("reason", ""), "basis": item["basis"]})
        for b in cap["blocks"]:
            blocks.append({"capture": name, "block": b["block"], "split_issue": truth_split(b, args.adjudicated)})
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
    if args.adjudicated or args.current:   # 첫 측정 재현(기본값)의 출력 모양은 그대로 둔다
        out["truth"] = "adjudicated" if args.adjudicated else "blind"
        out["engine"] = "current" if args.current else "frozen"
    if args.current:
        out["changed_rows"] = changed
        out["structure_changes"] = structure
        out["duplicate_rows"] = duplicates
        out["new_violations_outside_sheet"] = new_violations
        out["extras_caught"] = sum(1 for e in extras if e["caught"])
    text = json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True)
    if args.json:
        args.json.write_text(text + "\n", encoding="utf-8", newline="\n")
    for key in ("main", "agree3", "decided", "company_mean", "blocks"):
        print(key, json.dumps(out[key], ensure_ascii=False, sort_keys=True))
    if args.current:
        for item in structure:
            print(" STRUCTURE", json.dumps(item, ensure_ascii=False, sort_keys=True))
        print("duplicate_rows", len(duplicates))
        print("changed_rows", len(changed), "worsened", sum(1 for c in changed if c["before_match"] and not c["after_match"]),
              "improved", sum(1 for c in changed if not c["before_match"] and c["after_match"]), "new_violations_outside_sheet", len(new_violations))
        for c in changed:
            print(" ", json.dumps(c, ensure_ascii=False, sort_keys=True))
        for v in new_violations:
            print(" NEW-VIOLATION", json.dumps(v, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
