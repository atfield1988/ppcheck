#!/usr/bin/env python3
"""검수자가 채운 판정표(CSV)를 회귀 테스트 기대값(tests/fixtures/real/judgments.yaml)에 넣고 캡처를 real/ 로 옮긴다.

    python scripts/import_review_sheet.py review.csv --images tests/fixtures/candidates

'검수 판정'이 빈 행은 도구 판정을 그대로 기대값으로 삼는다. 적힌 행은 검수 판정을 기대값으로 삼는다.
도구와 다른 판정은 tests/test_judgments.py 를 실패시키므로, 규칙을 보정할 지점이 그대로 드러난다.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
REAL = ROOT / "tests" / "fixtures" / "real"
JUDGMENTS = REAL / "judgments.yaml"
SPLITS = ("dev", "holdout")
KINDS = ("web", "modal", "paper", "list", "mobile", "dark", "toggle")
STATUS = {"위반": "violation", "미흡": "deficient", "확인필요": "needs_review", "적합": "conforming", "해당없음": "not_applicable"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sheet", type=Path)
    parser.add_argument("--images", type=Path, default=ROOT / "tests" / "fixtures" / "candidates")
    parser.add_argument("--split", choices=SPLITS, help="새 캡처의 데이터셋 구분(dev|holdout). 이미 있는 캡처의 값은 바꾸지 않는다")
    parser.add_argument("--kind", choices=KINDS, help="새 캡처의 화면 유형")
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
            entry = captures.get(row["파일"])
            if entry is None:
                if not (args.split and args.kind):
                    raise SystemExit(f"새 캡처 '{row['파일']}' 는 --split 과 --kind 가 필요하다")
                entry = captures[row["파일"]] = {"split": args.split, "kind": args.kind, "expect": []}
            entry["expect"] = [item for item in entry["expect"] if not (item["block"] == int(row["블록"]) and item["rule"] == row["규칙"])]
            item = {"block": int(row["블록"]), "title": row["블록 제목"], "rule": row["규칙"], "status": expected}
            if row.get("메모", "").strip():
                item["note"] = row["메모"].strip()
            if (row.get("OCR 원인") or "").strip() in ("예", "아니오"):  # 선택 열: 검수자가 기입한 경우만
                item["ocr_cause"] = row["OCR 원인"].strip() == "예"
            if verdict and STATUS[verdict] != STATUS[row["도구 판정"]]:
                item["tool_said"] = STATUS[row["도구 판정"]]
            entry["expect"].append(item)
            changed += 1
    for name in captures:
        source = args.images / name
        if source.is_file() and not (REAL / name).is_file():
            shutil.move(str(source), REAL / name)
    for name, entry in captures.items():
        if entry.get("split") == "holdout" and (REAL / name).is_file():
            entry["sha256"] = entry.get("sha256") or hashlib.sha256((REAL / name).read_bytes()).hexdigest()  # holdout 은 이미지 바이트를 고정한다
        captures[name] = {key: entry[key] for key in ("split", "kind", "sha256") if key in entry} | {"expect": entry["expect"]}
    for entry in captures.values():
        entry["expect"].sort(key=lambda item: (item["block"], item["rule"]))
    header = "# 검수자 판정 기록. 블록 번호는 도구가 나눈 동의 블록 순서(1부터)다.\n# 새 판정은 scripts/review_sheet.py → 판정 기입 → scripts/import_review_sheet.py 로 추가한다.\n# 각 캡처: split(dev|holdout), kind(web|modal|paper|list|mobile|dark|toggle). holdout 은 sha256(이미지 바이트)를 함께 적어 고정한다.\n# 선택 필드 ocr_cause(true|false)는 검수자만 적는다(틀린 건의 원인이 OCR 오인식인지).\n"
    JUDGMENTS.write_text(header + yaml.safe_dump({"captures": dict(sorted(captures.items()))}, allow_unicode=True, sort_keys=False, width=200), encoding="utf-8", newline="\n")
    print(f"{changed} judgments -> {JUDGMENTS.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
