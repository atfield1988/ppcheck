#!/usr/bin/env python3
"""검수 판정표(CSV)를 만든다. 검수자는 '검수 판정' 열만 채운다.

    python scripts/review_sheet.py tests/fixtures/candidates/*.png --output review.csv

'검수 판정' 열: 비우면 도구 판정에 동의, 다르면 위반/미흡/확인필요/적합/해당없음 중 하나를 적는다.
'메모'에는 판단 근거를 적는다(규칙 보정 때 그대로 참고한다).
채운 표는 scripts/import_review_sheet.py 로 회귀 테스트 기대값(tests/fixtures/real/judgments.yaml)에 넣는다.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.services.offline import analyse_files  # noqa: E402

LABELS = {"violation": "위반", "deficient": "미흡", "needs_review": "확인필요", "conforming": "적합", "not_applicable": "해당없음"}
COLUMNS = ["파일", "블록", "블록 제목", "규칙", "규칙명", "도구 판정", "사유", "검수 판정", "메모"]


def rows_for(path: Path, include: set[str]) -> list[list[str]]:
    result = analyse_files([path])
    titles = {view.id: (view.index, view.header_text) for view in result["blocks"]}
    rows = []
    for finding in result["findings"]:
        block = titles.get(finding.get("consent_block_id"))
        if finding["status"] not in include or block is None:
            continue
        rows.append([path.name, str(block[0] + 1), block[1], finding["rule_id"], finding["title"], LABELS[finding["status"]], finding["reason"], "", ""])
    return sorted(rows, key=lambda row: (int(row[1]), list(LABELS.values()).index(row[5]), row[3]))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("images", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, default=Path("review_sheet.csv"))
    parser.add_argument("--all", action="store_true", help="적합·확인필요도 포함(기본: 위반·미흡·확인필요 중 자동 점검 규칙만)")
    args = parser.parse_args()
    include = set(LABELS) - {"not_applicable"} if args.all else {"violation", "deficient", "needs_review"}
    with args.output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(COLUMNS)
        for path in args.images:
            for row in rows_for(path, include):
                generic = ("화면 캡처만으로 판단할 수 없는 규칙", "화면에서 문제 문구는 발견되지 않았으나")
                if not args.all and row[5] == "확인필요" and any(text in row[6] for text in generic):
                    continue  # 수동 확인 규칙·기본 확인필요(구체적 지적 없음)는 판정표에서 뺀다
                writer.writerow(row)
    print(f"written: {args.output}")


if __name__ == "__main__":
    main()
