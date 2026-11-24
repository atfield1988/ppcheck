#!/usr/bin/env python3
"""두 스냅샷 묶음(scripts/snapshot_blocks.py)과 judgments.yaml 을 대조해 Markdown 보고를 낸다(OCR 없음).

    python scripts/diff_snapshots.py --before before --after after [--output docs/metrics/snapshots/diff_before_after.md]

행 키는 (캡처, 정규화한 블록 제목, 규칙)이다. 블록 번호는 구조 변경으로 바뀌므로 제목(accuracy.normalise_title)으로 맞추고,
같은 제목이 여럿이면 판정의 블록 번호와 같은 번호를 먼저 쓴다. 맞음/틀림은 accuracy.classify 와 같은 정의(일치=맞음)다.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Mapping

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.services import accuracy  # noqa: E402

JUDGMENTS = ROOT / "tests" / "fixtures" / "real" / "judgments.yaml"
SNAPSHOTS = ROOT / "docs" / "metrics" / "snapshots"
LABELS = {"violation": "위반", "deficient": "미흡", "needs_review": "확인필요", "conforming": "적합", "not_applicable": "해당없음"}


def load_snapshots(directory: Path) -> dict[str, dict]:
    # 키 = 판정 단위 이름: 1장은 '<파일>.png', 여러 장 묶음(R4-3)은 '<묶음>'. 스냅샷 폴더에는 스냅샷 JSON 만 둔다.
    return {path.name[: -len(".json")]: json.loads(path.read_text(encoding="utf-8")) for path in sorted(directory.glob("*.json"))}


def rename_titles(snapshots: dict[str, dict], mapping: Mapping[str, Mapping[str, str]]) -> dict[str, dict]:
    """before 스냅샷의 블록 제목을 바꿔 읽는다(판정 행 제목을 고친 경우, 예: 상태바 시각이 제목이던 블록 — R3 판독 2026-11-24).
    mapping: {캡처: {옛 제목: 새 제목}}. 블록·finding·강조 행의 제목을 모두 바꾼다."""
    for name, renames in mapping.items():
        snap = snapshots.get(name)
        if snap is None:
            continue
        for block in snap["blocks"]:
            block["header_text"] = renames.get(block["header_text"], block["header_text"])
        for finding in snap["findings"]:
            finding["header_text"] = renames.get(finding.get("header_text", ""), finding.get("header_text", ""))
        for row in snap.get("emphasis", []):
            row["block_title"] = renames.get(row["block_title"], row["block_title"])
    return snapshots


def find_block(snap: Mapping[str, Any] | None, title: str, number: int) -> dict | None:
    """제목(정규화)이 같은 블록. 여럿이면 번호가 같은 것을 먼저, 아니면 첫 번째. 제목이 없는 판정은 번호로 찾는다."""
    if snap is None:
        return None
    blocks = snap["blocks"]
    if not title:
        return next((b for b in blocks if b["index"] == number), None)
    key = accuracy.normalise_title(title)
    same = [b for b in blocks if accuracy.normalise_title(b["header_text"]) == key]
    return next((b for b in same if b["index"] == number), same[0] if same else None)


def tool_status(snap: Mapping[str, Any] | None, block: Mapping[str, Any] | None, rule: str) -> str | None:
    """대응 블록이 없으면 None. 블록은 있는데 finding 이 없으면 not_applicable(accuracy.judged_rows 와 같다)."""
    if snap is None or block is None:
        return None
    status = None
    for finding in snap["findings"]:
        if finding["block_index"] == block["index"] and finding["rule_id"] == rule:
            status = finding["status"]  # judged_rows 의 actual 딕셔너리처럼 마지막 값
    return status or "not_applicable"


def tool_finding(snap: Mapping[str, Any] | None, block: Mapping[str, Any] | None, rule: str) -> dict | None:
    if snap is None or block is None:
        return None
    found = None
    for finding in snap["findings"]:
        if finding["block_index"] == block["index"] and finding["rule_id"] == rule:
            found = finding
    return found


def verdict(expected: str, got: str | None) -> str | None:
    return None if got is None else accuracy.classify(expected, got)


def row_diff(captures: Mapping[str, Any], before: Mapping[str, dict], after: Mapping[str, dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {"improved": [], "worse": [], "still_wrong": [], "unchanged_right": [], "changed_both_wrong": [], "no_block": [], "excluded_default": []}
    for name in sorted(captures):
        for item in captures[name]["expect"]:
            title, number, rule, expected = item.get("title", ""), item["block"], item["rule"], item["status"]
            b_block, a_block = find_block(before.get(name), title, number), find_block(after.get(name), title, number)
            b_got, a_got = tool_status(before.get(name), b_block, rule), tool_status(after.get(name), a_block, rule)
            # 규칙 ID 재분류 행(결정 7): before 에 새 규칙 finding 이 없으면 원래 규칙(reclassified_from)의 판정과 비교한다
            if item.get("reclassified_from") and b_block is not None and tool_finding(before.get(name), b_block, rule) is None:
                b_got = tool_status(before.get(name), b_block, item["reclassified_from"])
            a_finding = tool_finding(after.get(name), a_block, rule)
            if rule in accuracy.JUDGED_DEFAULT_EXCLUDE and a_finding is not None and a_finding.get("default_review"):
                out["excluded_default"].append({"capture": name, "dataset": accuracy.dataset_of(captures[name]), "title": title, "block": number, "rule": rule, "expected": expected, "before": b_got, "after": a_got})
                continue  # 기본 확인필요는 판정표·지표에서 뺀다(분모 변화로 따로 보고)
            row = {"capture": name, "dataset": accuracy.dataset_of(captures[name]), "title": title, "block": number, "rule": rule, "expected": expected, "adjudicated": item.get("adjudicated") is True, "before": b_got, "after": a_got}
            if a_got is None or b_got is None:
                out["no_block"].append({**row, "missing_in": "after" if a_got is None else "before"} if (a_got is None) != (b_got is None) else {**row, "missing_in": "both"})
                continue
            b_ok, a_ok = accuracy.classify(expected, b_got) == "match", accuracy.classify(expected, a_got) == "match"
            if not b_ok and a_ok:
                out["improved"].append(row)
            elif b_ok and not a_ok:
                out["worse"].append(row)
            elif not b_ok and not a_ok:
                (out["still_wrong"] if b_got == a_got else out["changed_both_wrong"]).append(row)
            else:
                out["unchanged_right"].append(row)
    return out


def violation_keys(snap: Mapping[str, Any] | None) -> set[tuple[str, str]]:
    return {(accuracy.normalise_title(f["header_text"]), f["rule_id"]) for f in (snap or {}).get("findings", []) if f["status"] == "violation" and f["block_index"] is not None}


def unlisted_violations(captures: Mapping[str, Any], before: Mapping[str, dict], after: Mapping[str, dict]) -> dict[str, list[dict]]:
    """after 의 violation 중 judgments expect 에 대응 행(제목+규칙, 제목 없으면 번호+규칙)이 없는 것(unlisted), 그리고 before 에 없던 것(new)."""
    unlisted, new = [], []
    for name in sorted(after):
        listed_titles = {(accuracy.normalise_title(i.get("title", "")), i["rule"]) for i in captures.get(name, {}).get("expect", []) if i.get("title")}
        listed_numbers = {(i["block"], i["rule"]) for i in captures.get(name, {}).get("expect", []) if not i.get("title")}
        before_keys = violation_keys(before.get(name))
        for f in after[name]["findings"]:
            if f["status"] != "violation" or f["block_index"] is None:
                continue
            key = (accuracy.normalise_title(f["header_text"]), f["rule_id"])
            row = {"capture": name, "block": f["block_index"], "title": f["header_text"], "rule": f["rule_id"]}
            if key not in listed_titles and (f["block_index"], f["rule_id"]) not in listed_numbers:
                unlisted.append(row)
            if key not in before_keys:
                new.append(row)
    return {"unlisted": unlisted, "new": new}


def emphasis_diff(captures: Mapping[str, Any], before: Mapping[str, dict], after: Mapping[str, dict]) -> list[dict]:
    """강조 여부가 바뀐 행. 키 = (캡처, 정규화 블록 제목, 그룹, 글자 정규화, 같은 키의 n번째)."""
    def keyed(snap: Mapping[str, Any] | None) -> dict[tuple, dict]:
        seen: dict[tuple, int] = {}
        out = {}
        for row in (snap or {}).get("emphasis", []):
            base = (accuracy.normalise_title(row["block_title"]), row["group"], accuracy.normalise_title(row["text"]))
            seen[base] = seen.get(base, 0) + 1
            out[base + (seen[base],)] = row
        return out
    changes = []
    for name in sorted(set(before) & set(after)):
        b, a = keyed(before[name]), keyed(after[name])
        for key in sorted(set(b) | set(a)):
            br, ar = b.get(key), a.get(key)
            if br is None or ar is None:
                changes.append({"capture": name, "dataset": accuracy.dataset_of(captures.get(name, {})), "title": (br or ar)["block_title"], "text": (br or ar)["text"], "before": None if br is None else br["is_emphasized"], "after": None if ar is None else ar["is_emphasized"], "kind": "행 없음"})
            elif br["is_emphasized"] != ar["is_emphasized"]:
                changes.append({"capture": name, "dataset": accuracy.dataset_of(captures.get(name, {})), "title": br["block_title"], "text": br["text"], "before": br["is_emphasized"], "after": ar["is_emphasized"], "kind": "강조 변경",
                                "before_metrics": [br["font_scale_ratio"], br["stroke_density"], br["color_distance"], br["has_underline"]], "after_metrics": [ar["font_scale_ratio"], ar["stroke_density"], ar["color_distance"], ar["has_underline"]]})
    return sorted(changes, key=lambda c: (c["capture"], c["title"], c["text"]))


def block_diff(before: Mapping[str, dict], after: Mapping[str, dict]) -> list[dict]:
    out = []
    for name in sorted(set(before) | set(after)):
        b, a = before.get(name), after.get(name)
        if b is None or a is None:
            out.append({"capture": name, "note": "before 없음" if b is None else "after 없음", "added": [], "removed": [], "moved": []})
            continue
        def sig(block: dict) -> tuple:
            return (accuracy.normalise_title(block["header_text"]), block["type"], block["primary_case"], block["is_fragment"])
        bl, al = list(b["blocks"]), list(a["blocks"])
        moved = []
        bk = {}
        for block in bl:
            bk.setdefault(accuracy.normalise_title(block["header_text"]), []).append(block)
        ak = {}
        for block in al:
            ak.setdefault(accuracy.normalise_title(block["header_text"]), []).append(block)
        removed = [blk["header_text"] for key in sorted(bk) for blk in bk[key][len(ak.get(key, [])):]]
        added = [blk["header_text"] for key in sorted(ak) for blk in ak[key][len(bk.get(key, [])):]]
        for key in sorted(set(bk) & set(ak)):
            for x, y in zip(bk[key], ak[key]):
                if sig(x) != sig(y) or x["vy_range"] != y["vy_range"] or x["index"] != y["index"]:
                    moved.append({"title": x["header_text"], "before": [x["index"], x["type"], x["primary_case"], x["is_fragment"], x["vy_range"]], "after": [y["index"], y["type"], y["primary_case"], y["is_fragment"], y["vy_range"]]})
        if len(bl) != len(al) or added or removed or moved:
            out.append({"capture": name, "note": f"블록 수 {len(bl)} → {len(al)}", "added": added, "removed": removed, "moved": moved})
    return out


def _cell(text: Any) -> str:
    return str(text).replace("|", "/").replace("\n", " ")


def render(before_label: str, after_label: str, captures: Mapping[str, Any], before: Mapping[str, dict], after: Mapping[str, dict]) -> str:
    rows = row_diff(captures, before, after)
    unl = unlisted_violations(captures, before, after)
    emph = emphasis_diff(captures, before, after)
    blocks = block_diff(before, after)
    st = lambda v: "(대응 블록 없음)" if v is None else LABELS[v]
    out = [f"# 스냅샷 비교: {before_label} → {after_label}", "", f"- 캡처 수: before {len(before)}, after {len(after)}"]
    out += [f"- 판정 행: 좋아짐 {len(rows['improved'])}, 나빠짐 {len(rows['worse'])}, 그대로 틀림 {len(rows['still_wrong'])}, 틀린 채 판정만 변경 {len(rows['changed_both_wrong'])}, 그대로 맞음 {len(rows['unchanged_right'])}, 대응 블록 없음 {len(rows['no_block'])}, 기본 확인필요 제외 {len(rows['excluded_default'])}",
            f"- 판정 목록 밖 위반(after): {len(unl['unlisted'])}건, before에 없던 위반: {len(unl['new'])}건", f"- 강조 여부 변경: {len(emph)}건(개발용 {sum(1 for c in emph if c['dataset'] == 'dev')}건)", f"- 블록 구조가 바뀐 캡처: {len(blocks)}장", ""]
    out += ["## 블록 구조 diff", ""]
    if not blocks:
        out.append("변화 없음.")
    for item in blocks:
        out.append(f"- **{item['capture']}**: {item['note']}")
        out += [f"  - 사라진 블록: {_cell(t)}" for t in item["removed"]] + [f"  - 새 블록: {_cell(t)}" for t in item["added"]]
        out += [f"  - 바뀐 블록: {_cell(m['title'])} (번호·유형·Case·조각·vy: {m['before']} → {m['after']})" for m in item["moved"]]
    def table(title: str, items: list[dict], note: str = "") -> None:
        out.extend(["", f"## {title} ({len(items)}건)", ""] + ([note, ""] if note else []))
        if not items:
            out.append("없음.")
            return
        out.extend(["| 캡처 | 구분 | 블록 제목 | 규칙 | 기대 | before | after |", "| --- | --- | --- | --- | --- | --- | --- |"])
        out.extend(f"| {r['capture']} | {accuracy.DATASET_LABELS[r['dataset']]} | {_cell(r['title'])} | {r['rule']} | {LABELS[r['expected']]}{' (재검토 후)' if r['adjudicated'] else ''} | {st(r['before'])} | {st(r['after'])} |" for r in items)
    out += ["", "## 행 단위 판정 diff", "", "기대 판정은 judgments.yaml 의 status(재검토한 행은 재검토 후 값). 맞음 = accuracy.classify 의 match."]
    table("좋아짐 (틀림 → 맞음)", rows["improved"])
    table("나빠짐 (맞음 → 틀림)", rows["worse"])
    table("그대로 틀림", rows["still_wrong"])
    table("틀린 채 도구 판정만 바뀜", rows["changed_both_wrong"])
    table("대응 블록 없음", rows["no_block"], "제목으로 맞는 블록이 before 또는 after 에 없다(블록 번호가 달라진 것과 구분).")
    out += ["", f"## 기본 확인필요 제외 ({len(rows['excluded_default'])}건)", "", "판정이 기록됐지만 after 의 도구 사유가 기본 질의뿐이라 같은 판정 행 비교·지표에서 뺀 행(2026-11-24 결정 7). 분모 변화로 따로 보고한다.", ""]
    out += ["없음."] if not rows["excluded_default"] else ["| 캡처 | 블록 제목 | 규칙 | 기대 | before | after |", "| --- | --- | --- | --- | --- | --- |"] + [
        f"| {r['capture']} | {_cell(r['title'])} | {r['rule']} | {LABELS[r['expected']]} | {st(r['before'])} | {st(r['after'])} |" for r in rows["excluded_default"]]
    out += ["", "## 판정 목록 밖 위반", ""]
    for key, title in (("unlisted", "after 의 위반 중 judgments.yaml 에 대응 행이 없는 것"), ("new", "after 의 위반 중 before 에 없던 것")):
        out += [f"### {title} ({len(unl[key])}건)", ""]
        out += ["없음.", ""] if not unl[key] else ["| 캡처 | 블록 | 블록 제목 | 규칙 |", "| --- | ---: | --- | --- |"] + [f"| {r['capture']} | {r['block']} | {_cell(r['title'])} | {r['rule']} |" for r in unl[key]] + [""]
    out += ["## 강조 스냅샷 diff", "", "강조 판정 대상 행의 is_emphasized 가 바뀐 것. 개발용(dev)의 강조 판정 변경은 사용자 보고 대상이다.", ""]
    if not emph:
        out.append("변화 없음.")
    else:
        out += ["| 캡처 | 구분 | 블록 제목 | 글자 | 종류 | before | after | 크기·획·ΔE·밑줄 before | after |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        out += [f"| {c['capture']} | {accuracy.DATASET_LABELS[c['dataset']]}{' **(사용자 보고)**' if c['dataset'] == 'dev' else ''} | {_cell(c['title'])} | {_cell(c['text'])[:40]} | {c['kind']} | {c['before']} | {c['after']} | {c.get('before_metrics', '-')} | {c.get('after_metrics', '-')} |" for c in emph]
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--before", required=True)
    parser.add_argument("--after", required=True)
    parser.add_argument("--output", type=Path, default=None, help="Markdown 출력 경로(없으면 표준 출력)")
    parser.add_argument("--snapshots-dir", type=Path, default=SNAPSHOTS)
    parser.add_argument("--before-title-map", type=Path, default=None, help="before 블록 제목 바꿔 읽기 YAML {캡처: {옛 제목: 새 제목}}")
    args = parser.parse_args()
    captures = (yaml.safe_load(JUDGMENTS.read_text(encoding="utf-8")) or {}).get("captures", {})
    before = load_snapshots(args.snapshots_dir / args.before)
    if args.before_title_map:
        before = rename_titles(before, yaml.safe_load(args.before_title_map.read_text(encoding="utf-8")) or {})
    text = render(args.before, args.after, captures, before, load_snapshots(args.snapshots_dir / args.after))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8", newline="\n")
        print(f"written: {args.output}")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(text)


if __name__ == "__main__":
    main()
