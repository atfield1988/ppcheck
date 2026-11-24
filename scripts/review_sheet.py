#!/usr/bin/env python3
"""검수 판정표(CSV)를 만든다. 검수자는 '검수 판정' 열만 채운다.

    python scripts/review_sheet.py tests/fixtures/candidates/*.png --output review.csv

'검수 판정' 열: 비우면 도구 판정에 동의, 다르면 위반/미흡/확인필요/적합/해당없음 중 하나를 적는다.
'메모'에는 판단 근거를 적는다(규칙 보정 때 그대로 참고한다).
--unjudged violation | violation,deficient: 판정 목록(judgments.yaml)에 아직 없는 (캡처, 블록, 규칙)만, 지정한 도구 판정만 뽑는다.
  (R1 결정: 도구가 낸 위반은 전부, 미흡은 새 캡처분만 검수자가 맞음/틀림을 판정한다.)
capture_state 칸: 캡처가 최초 진입 상태(initial)인지 조작 후(after_interaction)인지. judgments.yaml 값 > --capture-state > unknown 순으로 채우고,
  같은 값으로 분석한다. 검수자가 고칠 수 있는 칸이며 import_review_sheet.py 가 그 값을 judgments.yaml 에 넣는다(같은 캡처의 행끼리 값이 같아야 한다).
--blind: 평가용(holdout)용 블라인드 판정표. '도구 판정'·'사유'(도구 근거) 열을 빼고 (블록, 규칙) 순으로 정렬한다. 판정 칸을 모두 채워야 가져오기가 된다.
  표 끝에 캡처마다 "도구 목록에 없는 문제" 추가 행(구분=추가)을 둔다: 블록·판정(위반/미흡/확인필요)·규칙(선택)·메모를 적는다. 안 쓰면 비워 둔다.
--bundle 이름=첫장.png,둘째장.png: 여러 장 판정 단위(R4-3). 그 장들을 순서대로 이어 한 판정 단위로 분석하고 '파일' 칸에 묶음 이름,
  capture_state 칸에 장 순서대로 '/'로 이은 값을 적는다. 묶음에 쓴 파일은 위치 인자에 다시 적지 않아도 된다(적으면 묶음으로만 쓴다).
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
from app.services.rule_engine import CAPTURE_STATES  # noqa: E402
from app.services.offline import analyse_files  # noqa: E402

LABELS = {"violation": "위반", "deficient": "미흡", "needs_review": "확인필요", "conforming": "적합", "not_applicable": "해당없음"}
JUDGMENTS = ROOT / "tests" / "fixtures" / "real" / "judgments.yaml"
COLUMNS = ["파일", "capture_state", "블록", "블록 제목", "규칙", "규칙명", "도구 판정", "사유", "검수 판정", "메모"]
BLIND_COLUMNS = ["구분", "파일", "capture_state", "블록", "블록 제목", "규칙", "규칙명", "검수 판정", "메모"]
ADD_ROWS_PER_CAPTURE = 3


def load_captures() -> dict:
    if not JUDGMENTS.is_file():
        return {}
    return (yaml.safe_load(JUDGMENTS.read_text(encoding="utf-8")) or {}).get("captures", {}) or {}


def capture_state_for(name: str, option: str | None, captures: dict, pages: int = 1) -> str:
    """judgments.yaml 의 값 > 옵션 > unknown. 여러 장 판정 단위는 장 순서대로 '/'로 잇는다."""
    entry = captures.get(name) or {}
    if "pages" in entry:
        return "/".join(page.get("capture_state", "unknown") for page in entry["pages"])
    recorded = entry.get("capture_state")
    return "/".join([recorded or option or "unknown"] * pages)


def units(images: list[Path], bundles: list[str]) -> list[tuple[str, list[Path]]]:
    """(판정 단위 이름, 장 경로들). --bundle 로 묶은 파일은 묶음으로만 쓴다."""
    grouped, used = [], set()
    for spec in bundles:
        name, _, files = spec.partition("=")
        names = [item.strip() for item in files.split(",") if item.strip()]
        if not name or len(names) < 2:
            raise SystemExit(f"--bundle '{spec}' 은 '이름=파일1,파일2' 형식이어야 한다(2장 이상)")
        folder = images[0].parent if images else Path(".")
        paths = [next((image for image in images if image.name == item), folder / item) for item in names]
        grouped.append((name.strip(), paths))
        used.update(names)
    return grouped + [(image.name, [image]) for image in images if image.name not in used]


def rows_for(path: Path | tuple[str, list[Path]], include: set[str], state: str = "unknown", defaults: set[tuple[str, str]] | None = None) -> list[list[str]]:
    """path: 이미지 1장 또는 (판정 단위 이름, 장 경로들). state 는 장 순서대로 '/'로 이은 값.
    defaults 를 주면 기본 확인필요(accuracy.is_default_review — 사유 코드 기준, R4-1)인 행의 (블록 번호, 규칙)을 담는다."""
    name, paths = (path.name, [path]) if isinstance(path, Path) else path
    states = state.split("/") if "/" in state else [state] * len(paths)
    result = analyse_files(paths, capture_states=states)
    titles = {view.id: (view.index, view.header_text) for view in result["blocks"]}
    rows = []
    for finding in result["findings"]:
        block = titles.get(finding.get("consent_block_id"))
        if finding["status"] not in include or block is None:
            continue
        rows.append([name, state, str(block[0] + 1), block[1], finding["rule_id"], finding["title"], LABELS[finding["status"]], finding["reason"], "", ""])
        if defaults is not None and is_default_review(finding):
            defaults.add((str(block[0] + 1), finding["rule_id"]))
    return sorted(rows, key=lambda row: (int(row[2]), list(LABELS.values()).index(row[6]), row[4]))


def write_blind(images: list[Path], output: Path, option: str | None = None, bundles: list[str] | None = None) -> None:
    """도구 판정·사유는 쓰지 않는다. 행 집합은 지표와 같은 기준(적합 포함, 해당없음·수동 확인·기본 확인필요 제외)이고 (블록, 규칙) 순이다."""
    include = {"violation", "deficient", "needs_review", "conforming"}
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(BLIND_COLUMNS)
        captures = load_captures()
        for name, paths in units(images, bundles or []):
            state = capture_state_for(name, option, captures, len(paths))
            defaults: set[tuple[str, str]] = set()
            found = [row for row in rows_for((name, paths), include, state, defaults) if (row[2], row[4]) not in defaults]
            for row in sorted(found, key=lambda row: (int(row[2]), row[4])):
                writer.writerow(["판정", row[0], row[1], row[2], row[3], row[4], row[5], "", ""])
            for _ in range(ADD_ROWS_PER_CAPTURE):
                writer.writerow(["추가", name, state, "", "", "", "도구 목록에 없는 문제(블록·판정 필수)", "", ""])
    print(f"written: {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("images", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, default=Path("review_sheet.csv"))
    parser.add_argument("--unjudged", choices=["violation", "violation,deficient"], help="판정 목록에 없는 지적 중 지정한 도구 판정만 뽑는다")
    parser.add_argument("--blind", action="store_true", help="블라인드 판정표(평가용): 도구 판정·근거 열을 숨기고 추가 행을 둔다")
    parser.add_argument("--capture-state", choices=CAPTURE_STATES, help="judgments.yaml 에 값이 없는 캡처의 capture_state(기본 unknown)")
    parser.add_argument("--bundle", action="append", default=[], metavar="이름=파일1,파일2", help="여러 장 판정 단위(R4-3): 장 순서대로 이어 분석")
    parser.add_argument("--all", action="store_true", help="적합·확인필요도 포함(기본: 위반·미흡·확인필요 중 자동 점검 규칙 + 사유 있는 블록 해당없음)")
    args = parser.parse_args()
    if args.blind and (args.unjudged or args.all):
        parser.error("--blind 는 --unjudged·--all 과 함께 쓰지 않는다")
    # 블록에 붙은 해당없음(안내문 전환 대상이라 건너뛴 점검, 사유 있음)도 싣는다. 규칙 전체 해당없음은 블록이 없어 rows_for 가 뺀다.
    include = set(LABELS) if args.all else {"violation", "deficient", "needs_review", "not_applicable"}
    judged: set[tuple[str, int, str]] = set()
    if args.unjudged:
        include = set(args.unjudged.split(","))
        captures = load_captures()
        judged = {(name, item["block"], item["rule"]) for name, entry in captures.items() for item in entry["expect"]}
    if args.blind:
        write_blind(args.images, args.output, args.capture_state, args.bundle)
        return
    with args.output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(COLUMNS)
        known = load_captures()
        for name, paths in units(args.images, args.bundle):
            defaults: set[tuple[str, str]] = set()
            for row in rows_for((name, paths), include, capture_state_for(name, args.capture_state, known, len(paths)), defaults):
                if (row[0], int(row[2]), row[4]) in judged:
                    continue
                if not args.all and (row[2], row[4]) in defaults:
                    continue  # 수동 확인 규칙·기본 확인필요(구체적 지적 없음)는 판정표에서 뺀다
                writer.writerow(row)
    print(f"written: {args.output}")


if __name__ == "__main__":
    main()
