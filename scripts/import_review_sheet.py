#!/usr/bin/env python3
"""검수자가 채운 판정표(CSV)를 회귀 테스트 기대값(tests/fixtures/real/judgments.yaml)에 넣고 캡처를 real/ 로 옮긴다.

    python scripts/import_review_sheet.py review.csv --images tests/fixtures/candidates \
        --split dev|holdout --device web|mobile|paper --control checkbox|toggle|radio|none --layout page|modal|list

capture_state: 판정표의 'capture_state' 칸 값(unknown|initial|after_interaction)을 judgments.yaml 에 넣는다. 허용 밖이면 행 번호와 함께 실패하고,
같은 캡처의 행끼리 값이 다르면 실패한다. --capture-state 를 주면 판정표 값보다 우선하며(다르면 경고), 기존 값과 달라지면 덮어쓰고 그 사실을 출력한다.
칸이 비었고 옵션도 없으면 건드리지 않는다(새 캡처는 적지 않고 unknown으로 본다).
여러 장 판정 단위(R4-3): --bundle 이름=첫장.png,둘째장.png 로 새 묶음의 장 순서를 정한다(판정표 '파일' 칸은 묶음 이름).
묶음의 capture_state 칸은 장 순서대로 '/'로 이어 적는다(예: unknown/initial, 장 수와 같아야 한다). 기존 항목의 pages 는 그대로 둔다.
--analysed: 판정표에 나온 캡처에 analysed: true 를 넣는다(평가용이 판정 기준·원인 분석에 쓰였다는 표시, holdout 에만 허용 — 개발용이면 실패).
새 캡처는 --split --device --control --layout 이 모두 필요하다(이미 있는 캡처의 값은 바꾸지 않는다). 값 집합은 accuracy 모듈 상수다.
일반 판정표: '검수 판정'이 빈 행은 도구 판정을 그대로 기대값으로 삼는다. 적힌 행은 검수 판정을 기대값으로 삼는다.
블라인드 판정표(review_sheet.py --blind, '도구 판정' 열 없음): '검수 판정'이 빈 행이 있으면 행 번호와 함께 실패한다(전부 채워야 한다).
C5-05 행은 비어 있으면 오류 없이 빼고 판정을 적었으면 넣는다(R2-c 기준 2, 2026-11-22; 이전에는 적어도 넣지 않았다 — 지표 제외, 2026-11-21).
'구분'이 '추가'인 행은 "도구 목록에 없는 문제"다. 블록·판정(필수)과 규칙·메모(선택)를 judgments.yaml 캡처별 `missed` 목록으로 저장한다(미탐 후보, 일치율 분모 아님).
재검토한 판정(adjudicated: true + blind_status)은 다시 가져와도 덮어쓰지 않는다.
원자성: 모든 검사(항목·묶음·파일 중복)를 끝낸 뒤에만 이미지를 real/ 로 옮기고 judgments.yaml 을 쓴다. 옮기기·쓰기 중 실패하면 옮긴 이미지와 judgments.yaml 을 되돌린다.
도구와 다른 판정은 tests/test_judgments.py 를 실패시키므로, 규칙을 보정할 지점이 그대로 드러난다.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import shutil
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.services import accuracy  # noqa: E402

REAL = ROOT / "tests" / "fixtures" / "real"
JUDGMENTS = REAL / "judgments.yaml"
STATUS = {"위반": "violation", "미흡": "deficient", "확인필요": "needs_review", "적합": "conforming", "해당없음": "not_applicable"}
ENTRY_KEYS = ("split", "device", "control", "layout", "pages", "capture_state", "sha256", "analysed")
HEADER = (
    "# 검수자 판정 기록. 블록 번호는 도구가 나눈 동의 블록 순서(1부터)다.\n"
    "# 새 판정은 scripts/review_sheet.py → 판정 기입 → scripts/import_review_sheet.py 로 추가한다.\n"
    "# 각 캡처: split(dev|holdout), device(web|mobile|paper), control(checkbox|toggle|radio|none), layout(page|modal|list). holdout 은 sha256(이미지 바이트)를 함께 적어 고정한다.\n"
    "# 선택 필드 capture_state(unknown|initial|after_interaction)는 검수자만 적는다(캡처가 최초 진입 상태인지, 조작 후인지). 없으면 unknown.\n"
    "# 선택 필드 analysed: true 는 평가용(holdout) 캡처가 도구 오류 원인 분석에 쓰였다는 표시다(holdout 에만 허용, 사람이 적는다).\n"
    "# 선택 필드 ocr_cause(true|false)는 검수자만 적는다(틀린 건의 원인이 OCR 오인식인지).\n"
    "# 선택 필드 adjudicated: true + blind_status 는 첫 측정 뒤 검수자가 재검토로 바꾼 판정이다(blind_status = 처음 블라인드 판정). 지표는 재검토 전·후를 함께 낸다.\n"
    "# 여러 장 판정 단위: 키는 묶음 이름, pages: [{file, sha256, capture_state}] (장 순서대로 이어 분석, sha256·capture_state 는 장마다).\n"
    "# 선택 목록 missed: 검수자가 '도구 목록에 없는 문제'로 적은 것(미탐 후보, 일치율 분모에 넣지 않는다).\n"
)


def fail(row_number: int, message: str) -> None:
    raise SystemExit(f"판정표 {row_number}행: {message}")


def commit(moves: dict[Path, Path], text: str) -> None:
    """이미지를 real/ 로 옮기고 judgments.yaml 을 쓴다. 중간에 실패하면 옮긴 이미지를 되돌리고 judgments.yaml 을 처음 바이트로 되돌린 뒤 다시 던진다."""
    original = JUDGMENTS.read_bytes() if JUDGMENTS.is_file() else None
    done: list[tuple[Path, Path]] = []
    try:
        for target, source in sorted(moves.items()):
            shutil.move(str(source), target)
            done.append((source, target))
        JUDGMENTS.write_text(text, encoding="utf-8", newline="\n")
    except BaseException:
        for source, target in reversed(done):
            shutil.move(str(target), source)
        if original is None:
            JUDGMENTS.unlink(missing_ok=True)
        else:
            JUDGMENTS.write_bytes(original)
        raise


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sheet", type=Path)
    parser.add_argument("--images", type=Path, default=ROOT / "tests" / "fixtures" / "candidates")
    parser.add_argument("--split", choices=accuracy.SPLITS, help="새 캡처의 데이터셋 구분(dev 개발용|holdout 평가용)")
    parser.add_argument("--device", choices=accuracy.DEVICES, help="새 캡처의 기기")
    parser.add_argument("--control", choices=accuracy.CONTROLS, help="새 캡처의 판정 대상 블록 주된 컨트롤")
    parser.add_argument("--layout", choices=accuracy.LAYOUTS, help="새 캡처의 화면 형태")
    parser.add_argument("--capture-state", choices=accuracy.CAPTURE_STATES, help="capture_state. 판정표 값보다 우선한다(다르면 경고)")
    parser.add_argument("--bundle", action="append", default=[], metavar="이름=파일1,파일2", help="새 여러 장 판정 단위의 장 순서(R4-3)")
    parser.add_argument("--analysed", action="store_true", help="판정표에 나온 평가용 캡처에 analysed: true 를 넣는다(holdout 에만 허용)")
    args = parser.parse_args(argv)
    data = yaml.safe_load(JUDGMENTS.read_text(encoding="utf-8")) if JUDGMENTS.is_file() else {"captures": {}}
    captures = data.setdefault("captures", {}) or {}
    bundles: dict[str, list[str]] = {}
    for spec in args.bundle:
        bundle_name, _, files = spec.partition("=")
        if not bundle_name or len([item for item in files.split(",") if item.strip()]) < 2:
            raise SystemExit(f"--bundle '{spec}' 은 '이름=파일1,파일2' 형식이어야 한다(2장 이상)")
        bundles[bundle_name.strip()] = [item.strip() for item in files.split(",") if item.strip()]
    changed = added = dropped = 0
    sheet_states: dict[str, tuple[str, int]] = {}  # 캡처 → (판정표 capture_state, 처음 나온 행 번호)
    sheet_names: set[str] = set()  # 판정표에 나온 캡처(--analysed 대상)
    with args.sheet.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        blind = "도구 판정" not in (reader.fieldnames or [])
        for row in reader:
            number = reader.line_num
            kind = (row.get("구분") or "판정").strip()
            name = (row.get("파일") or "").strip()
            verdict = (row.get("검수 판정") or "").strip()
            state = (row.get("capture_state") or "").strip()
            if state:
                if any(part not in accuracy.CAPTURE_STATES for part in state.split("/")):
                    fail(number, f"capture_state '{state}' 는 허용되지 않는다({name}). 사용할 수 있는 값: {', '.join(accuracy.CAPTURE_STATES)}")
                if name in sheet_states and sheet_states[name][0] != state:
                    fail(number, f"{name} 의 capture_state 가 행마다 다르다('{sheet_states[name][0]}'(판정표 {sheet_states[name][1]}행) ≠ '{state}')")
                sheet_states.setdefault(name, (state, number))
            if kind == "추가" and not any((row.get(key) or "").strip() for key in ("블록", "규칙", "검수 판정", "메모")):
                continue  # 비어 있는 추가 행은 무시
            if kind == "판정" and (row.get("규칙") or "").strip() in accuracy.DEFAULT_REVIEW_RULES and not verdict:
                dropped += 1
                continue  # C5-05: 비어 있으면 오류 없이 뺀다. 판정을 적었으면 넣는다(R2-c 기준 2, 2026-11-22: 복잡한 절차 사유는 판정표·지표에 남김)
            if verdict and verdict not in STATUS:
                fail(number, f"알 수 없는 판정 '{verdict}' ({name} 블록 {row.get('블록')} {row.get('규칙')}). 사용할 수 있는 값: {', '.join(STATUS)}")
            if kind == "판정" and blind and not verdict:
                fail(number, f"블라인드 판정표는 '검수 판정'을 모두 채워야 한다 ({name} 블록 {row.get('블록')} {row.get('규칙')})")
            try:
                block = int(row["블록"])
            except (TypeError, ValueError):
                fail(number, f"블록 번호가 숫자가 아니다 ({row.get('블록')!r})")
            sheet_names.add(name)
            entry = captures.get(name)
            if entry is None:
                if not all((args.split, args.device, args.control, args.layout)):
                    raise SystemExit(f"새 캡처 '{name}' 는 --split --device --control --layout 이 모두 필요하다")
                entry = captures[name] = {"split": args.split, "device": args.device, "control": args.control, "layout": args.layout, "expect": []}
                if name in bundles:
                    entry["pages"] = [{"file": file} for file in bundles[name]]
            if kind == "추가":
                if not verdict or STATUS[verdict] not in accuracy.MISSED_STATUSES:
                    fail(number, f"'도구 목록에 없는 문제' 행의 판정은 {', '.join(k for k, v in STATUS.items() if v in accuracy.MISSED_STATUSES)} 중 하나여야 한다")
                item = {"block": block, "status": STATUS[verdict]}
                if (row.get("규칙") or "").strip():
                    item["rule"] = row["규칙"].strip()
                if (row.get("메모") or "").strip():
                    item["note"] = row["메모"].strip()
                missed = entry.setdefault("missed", [])
                if item not in missed:
                    missed.append(item)
                added += 1
                continue
            expected = STATUS[verdict] if verdict else STATUS[row["도구 판정"]]
            if any(item["block"] == block and item["rule"] == row["규칙"] and item.get("adjudicated") for item in entry["expect"]):
                print(f"재검토한 판정은 덮어쓰지 않음: {name} 블록 {block} {row['규칙']}")  # adjudicated 판정은 judgments.yaml 에서 직접 고친다
                continue
            previous = next((item for item in entry["expect"] if item["block"] == block and item["rule"] == row["규칙"]), None)
            if previous is not None and previous.get("reclassified_from") and previous["status"] != expected:
                # 재분류 행의 판정이 바뀌면 재검토다(2026-11-25 결정 7 수정: adjudicated + blind_status, reclassified_status = 재검토 후 상태) — judgments.yaml 에서 직접 고친다
                print(f"재분류 행의 판정 변경은 덮어쓰지 않음(재검토로 고침): {name} 블록 {block} {row['규칙']} {previous['status']} → {expected}")
                continue
            entry["expect"] = [item for item in entry["expect"] if not (item["block"] == block and item["rule"] == row["규칙"])]
            item = {"block": block, "title": row["블록 제목"], "rule": row["규칙"], "status": expected}
            if previous is not None and previous.get("reclassified_from"):  # 재분류 기록은 다시 가져와도 지킨다
                item.update(reclassified_from=previous["reclassified_from"], reclassified_status=expected)
            if (row.get("메모") or "").strip():
                item["note"] = row["메모"].strip()
            if (row.get("OCR 원인") or "").strip() in ("예", "아니오"):  # 선택 열: 검수자가 기입한 경우만
                item["ocr_cause"] = row["OCR 원인"].strip() == "예"
            if not blind and verdict and STATUS[verdict] != STATUS[row["도구 판정"]]:
                item["tool_said"] = STATUS[row["도구 판정"]]
            entry["expect"].append(item)
            changed += 1
    for name, (sheet_value, _) in sorted(sheet_states.items()):
        value = args.capture_state or sheet_value
        if args.capture_state and args.capture_state != sheet_value:
            print(f"경고: {name} 의 --capture-state {args.capture_state} 가 판정표 값 {sheet_value} 보다 우선한다")
        if name not in captures:
            continue
        entry = captures[name]
        if "pages" in entry:  # 여러 장 판정 단위: 장마다 적는다
            parts = value.split("/")
            if len(parts) != len(entry["pages"]):
                raise SystemExit(f"{name}: capture_state '{value}' 의 장 수({len(parts)})가 pages 장 수({len(entry['pages'])})와 다르다")
            for page, part in zip(entry["pages"], parts):
                if page.get("capture_state", "unknown") != part:
                    if "capture_state" in page:
                        print(f"capture_state 덮어씀: {name} {page['file']} {page['capture_state']} -> {part}")
                    if "capture_state" in page or part != "unknown":
                        page["capture_state"] = part
            continue
        if "/" in value:
            raise SystemExit(f"{name}: 1장 항목의 capture_state 에 '/'를 쓸 수 없다('{value}')")
        old = entry.get("capture_state")
        if old is not None and old != value:
            print(f"capture_state 덮어씀: {name} {old} -> {value}")
        if old is not None or value != "unknown":
            entry["capture_state"] = value  # 새 캡처의 unknown 은 적지 않는다(없으면 unknown)
    if args.analysed:
        for name in sorted(sheet_names & captures.keys()):
            if captures[name].get("split") != "holdout":
                raise SystemExit(f"{name}: --analysed 는 split: holdout 캡처에만 쓸 수 있다(현재 split {captures[name].get('split')})")  # 이미지를 옮기기 전에 멈춘다
            captures[name]["analysed"] = True

    def located(file: str) -> Path | None:
        """검사·sha256 에 쓸 이미지 위치. 이미 real/ 에 있으면 그것, 아니면 --images 의 원본(아직 옮기지 않는다)."""
        return next((path for path in (REAL / file, args.images / file) if path.is_file()), None)

    for name, entry in captures.items():
        # holdout 은 이미지 바이트를 고정한다. 검사(평가용 묶음은 장마다 sha256 필요) 전에 채운다. 옮기기는 모든 검사가 끝난 뒤(원자성).
        if entry.get("split") == "holdout":
            for page in entry.get("pages", []):  # 여러 장 판정 단위는 장마다 고정한다
                if (path := located(page["file"])) is not None:
                    page["sha256"] = page.get("sha256") or hashlib.sha256(path.read_bytes()).hexdigest()
            if "pages" not in entry and (path := located(name)) is not None:
                entry["sha256"] = entry.get("sha256") or hashlib.sha256(path.read_bytes()).hexdigest()
        try:
            accuracy.validate_capture_entry(name, entry)
        except ValueError as error:
            raise SystemExit(str(error)) from error
        out = {key: entry[key] for key in ENTRY_KEYS if key in entry} | {"expect": entry["expect"]}
        if entry.get("missed"):
            out["missed"] = entry["missed"]
        captures[name] = out
    try:
        accuracy.validate_unique_files(captures)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    for entry in captures.values():
        entry["expect"].sort(key=lambda item: (item["block"], item["rule"]))
        if "missed" in entry:
            entry["missed"].sort(key=lambda item: (item["block"], item.get("rule", ""), item["status"], item.get("note", "")))
    text = HEADER + yaml.safe_dump({"captures": dict(sorted(captures.items()))}, allow_unicode=True, sort_keys=False, width=200)
    moves: dict[Path, Path] = {}  # 옮길 이미지(받는 곳 → 원본). 검사가 모두 끝난 뒤에만 정한다
    for name, entry in captures.items():
        for page in accuracy.page_files(name, entry):
            source, target = args.images / page["file"], REAL / page["file"]
            if source.is_file() and not target.is_file():
                moves.setdefault(target, source)
    commit(moves, text)
    shown = JUDGMENTS.relative_to(ROOT) if JUDGMENTS.is_relative_to(ROOT) else JUDGMENTS
    print(f"{changed} judgments, {added} missed, {dropped} dropped (판정표 제외 규칙) -> {shown}")


if __name__ == "__main__":
    main()
