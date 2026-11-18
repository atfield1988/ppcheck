#!/usr/bin/env python3
"""검수 판정표(CSV)를 만든다. 검수자는 '검수 판정' 열만 채운다.

    python scripts/review_sheet.py tests/fixtures/candidates/*.png --output review.csv

'검수 판정' 열: 비우면 도구 판정에 동의, 다르면 위반/미흡/확인필요/적합/해당없음 중 하나를 적는다.
'메모'에는 판단 근거를 적는다(규칙 보정 때 그대로 참고한다).
--unjudged violation | violation,deficient: 판정 목록(judgments.yaml)에 아직 없는 (캡처, 블록, 규칙)만, 지정한 도구 판정만 뽑는다.
  (R1 결정: 도구가 낸 위반은 전부, 미흡은 새 캡처분만 검수자가 맞음/틀림을 판정한다.)
--blind: 평가용(holdout)용 블라인드 판정표. '도구 판정'·'사유'(도구 근거) 열을 빼고 (블록, 규칙) 순으로 정렬한다. 판정 칸을 모두 채워야 가져오기가 된다.
  표 끝에 캡처마다 "도구 목록에 없는 문제" 추가 행(구분=추가)을 둔다: 블록·판정(위반/미흡/확인필요)·규칙(선택)·메모를 적는다. 안 쓰면 비워 둔다.
채운 표는 scripts/import_review_sheet.py 로 회귀 테스트 기대값(tests/fixtures/real/judgments.yaml)에 넣는다.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.services.accuracy import is_default_review  # noqa: E402
from app.services.offline import analyse_files  # noqa: E402

LABELS = {"violation": "위반", "deficient": "미흡", "needs_review": "확인필요", "conforming": "적합", "not_applicable": "해당없음"}
JUDGMENTS = ROOT / "tests" / "fixtures" / "real" / "judgments.yaml"
COLUMNS = ["파일", "블록", "블록 제목", "규칙", "규칙명", "도구 판정", "사유", "검수 판정", "메모"]
BLIND_COLUMNS = ["구분", "파일", "블록", "블록 제목", "규칙", "규칙명", "검수 판정", "메모"]
ADD_ROWS_PER_CAPTURE = 3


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


def write_blind(images: list[Path], output: Path) -> None:
    """도구 판정·사유는 쓰지 않는다. 행 집합은 지표와 같은 기준(적합 포함, 해당없음·수동 확인·기본 확인필요 제외)이고 (블록, 규칙) 순이다."""
    include = {"violation", "deficient", "needs_review", "conforming"}
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(BLIND_COLUMNS)
        for path in images:
            found = [row for row in rows_for(path, include) if not (row[5] == "확인필요" and is_default_review("needs_review", row[6]))]
            for row in sorted(found, key=lambda row: (int(row[1]), row[3])):
                writer.writerow(["판정", row[0], row[1], row[2], row[3], row[4], "", ""])
            for _ in range(ADD_ROWS_PER_CAPTURE):
                writer.writerow(["추가", path.name, "", "", "", "도구 목록에 없는 문제(블록·판정 필수)", "", ""])
    print(f"written: {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("images", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, default=Path("review_sheet.csv"))
    parser.add_argument("--unjudged", choices=["violation", "violation,deficient"], help="판정 목록에 없는 지적 중 지정한 도구 판정만 뽑는다")
    parser.add_argument("--blind", action="store_true", help="블라인드 판정표(평가용): 도구 판정·근거 열을 숨기고 추가 행을 둔다")
    parser.add_argument("--all", action="store_true", help="적합·확인필요도 포함(기본: 위반·미흡·확인필요 중 자동 점검 규칙만)")
    args = parser.parse_args()
    if args.blind and (args.unjudged or args.all):
        parser.error("--blind 는 --unjudged·--all 과 함께 쓰지 않는다")
    include = set(LABELS) - {"not_applicable"} if args.all else {"violation", "deficient", "needs_review"}
    judged: set[tuple[str, int, str]] = set()
    if args.unjudged:
        include = set(args.unjudged.split(","))
        captures = (yaml.safe_load(JUDGMENTS.read_text(encoding="utf-8")) or {}).get("captures", {}) if JUDGMENTS.is_file() else {}
        judged = {(name, item["block"], item["rule"]) for name, entry in captures.items() for item in entry["expect"]}
    if args.blind:
        write_blind(args.images, args.output)
        return
    with args.output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(COLUMNS)
        for path in args.images:
            for row in rows_for(path, include):
                if (row[0], int(row[1]), row[3]) in judged:
                    continue
                if not args.all and row[5] == "확인필요" and is_default_review("needs_review", row[6]):
                    continue  # 수동 확인 규칙·기본 확인필요(구체적 지적 없음)는 판정표에서 뺀다
                writer.writerow(row)
    print(f"written: {args.output}")


if __name__ == "__main__":
    main()
