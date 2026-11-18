#!/usr/bin/env python3
"""검수자가 채운 판정표(CSV)를 회귀 테스트 기대값(tests/fixtures/real/judgments.yaml)에 넣고 캡처를 real/ 로 옮긴다.

    python scripts/import_review_sheet.py review.csv --images tests/fixtures/candidates

'검수 판정'이 빈 행은 도구 판정을 그대로 기대값으로 삼는다. 적힌 행은 검수 판정을 기대값으로 삼는다.
도구와 다른 판정은 tests/test_judgments.py 를 실패시키므로, 규칙을 보정할 지점이 그대로 드러난다.
"""
from __future__ import annotations

import argparse
import csv
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
REAL = ROOT / "tests" / "fixtures" / "real"
JUDGMENTS = REAL / "judgments.yaml"
STATUS = {"위반": "violation", "미흡": "deficient", "확인필요": "needs_review", "적합": "conforming", "해당없음": "not_applicable"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sheet", type=Path)
    parser.add_argument("--images", type=Path, default=ROOT / "tests" / "fixtures" / "candidates")
    args = parser.parse_args()
    data = yaml.safe_load(JUDGMENTS.read_text(encoding="utf-8")) if JUDGMENTS.is_file() else {"captures": {}}
    captures = data.setdefault("captures", {}) or {}
    changed = 0
    with args.sheet.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            verdict = (row.get("검수 판정") or "").strip()
            if verdict and verdict not in STATUS:
                raise SystemExit(f"알 수 없는 판정 '{verdict}' ({row['파일']} 블록 {row['블록']} {row['규칙']}). 사용할 수 있는 값: {', '.join(STATUS)}")
            expected = STATUS[verdict] if verdict else STATUS[row["도구 판정"]]
            entry = captures.setdefault(row["파일"], {"expect": []})
            entry["expect"] = [item for item in entry["expect"] if not (item["block"] == int(row["블록"]) and item["rule"] == row["규칙"])]
            item = {"block": int(row["블록"]), "title": row["블록 제목"], "rule": row["규칙"], "status": expected}
            if row.get("메모", "").strip():
                item["note"] = row["메모"].strip()
            if verdict and STATUS[verdict] != STATUS[row["도구 판정"]]:
                item["tool_said"] = STATUS[row["도구 판정"]]
            entry["expect"].append(item)
            changed += 1
    for name in captures:
        source = args.images / name
        if source.is_file() and not (REAL / name).is_file():
            shutil.move(str(source), REAL / name)
    for entry in captures.values():
        entry["expect"].sort(key=lambda item: (item["block"], item["rule"]))
    header = "# 검수자 판정 기록. 블록 번호는 도구가 나눈 동의 블록 순서(1부터)다.\n# 새 판정은 scripts/review_sheet.py → 판정 기입 → scripts/import_review_sheet.py 로 추가한다.\n"
    JUDGMENTS.write_text(header + yaml.safe_dump({"captures": dict(sorted(captures.items()))}, allow_unicode=True, sort_keys=False, width=200), encoding="utf-8", newline="\n")
    print(f"{changed} judgments -> {JUDGMENTS.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
