#!/usr/bin/env python3
"""72개 규칙 카탈로그(v1.0)에 ISMS-P 세부점검항목을 결합해 v1.1 카탈로그를 만든다.

입력
  - seed_data/privacy_compliance_rule_catalog_v1.0.json  (common/case/cross_cutting 규칙)
  - seed_data/rule_isms_p_mapping.yaml                   (규칙 ID -> ISMS-P 세부점검항목 코드 목록)
  - seed_data/ISMS-P_인증기준_세부점검항목(2023.10.31).xlsx  (제목·확인사항 원문)

법적 의미를 추정하지 않는다. 매핑이 없는 규칙, 엑셀에 없는 코드가 있으면 파일을 쓰지 않고 실패한다.
같은 입력으로 다시 실행하면 출력 파일은 바이트 단위로 동일하다.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterator

import yaml

ROOT = Path(__file__).resolve().parent.parent
SEED = ROOT / "seed_data"
RULE_SECTIONS = {"common_rules": 12, "case_rules": 57, "cross_cutting_rules": 3}
CONTROL_RE = re.compile(r"^(\d\.\d{1,2}\.\d{1,2})(?!\d|-|\.)\s*(.*)$", re.S)
ITEM_CODE_RE = re.compile(r"^(\d\.\d{1,2}\.\d{1,2})-(\d{1,2})$")
BULLET_RE = re.compile(r"^\s*(?:[-•·ㆍ○▪■□*]|\d{1,2}[.)]|[①-⑳])\s*")
CHECK_HEADERS = ("세부점검항목", "주요확인사항", "확인사항", "점검항목", "점검내용")
HEADER_SCAN_ROWS = 20
# 매핑 파일 status 허용 값. 인증심사원 검토 완료 값은 두지 않는다(심사원이 검토하기 전에는 만들 수 없는 상태).
MAPPING_STATUSES = ("draft_needs_auditor_review", "user_review_in_progress", "user_reviewed_pending_auditor")
CATALOG_VERSION = "1.3.3"  # seed 카탈로그 내용이 바뀌면 올리고 seed_data/catalog_version_ledger.yaml 에 해시를 적는다(2026-11-22)
LEDGER = ROOT / "seed_data" / "catalog_version_ledger.yaml"
PATTERNS = ROOT / "backend" / "data" / "regex_patterns.yaml"  # 조건부 매핑의 조건 값(영역·정보 유형 이름) 검사용
CONDITION_KEYS = ("areas", "type", "info_types")  # 조건부 매핑 조건은 이 세 가지만(2026-11-21 사용자 결정)
BLOCK_TYPES = ("A", "B", "C")
SCOPE_CHAPTER = "3."  # 도구 범위: 3장 개인정보 처리단계별 요구사항(1·2장은 화면 점검 도구 범위 밖)


def normalize(value: Any) -> str:
    return re.sub(r"[ \t ]+", " ", str(value if value is not None else "")).strip()


def one_line(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def sheet_rows(sheet: Any) -> list[list[str]]:
    """병합 셀을 병합 영역의 왼쪽 위 값으로 채운 행 목록."""
    grid = [[normalize(cell) for cell in row] for row in sheet.iter_rows(values_only=True)]
    for merged in sheet.merged_cells.ranges:
        value = grid[merged.min_row - 1][merged.min_col - 1]
        for row in range(merged.min_row, merged.max_row + 1):
            for col in range(merged.min_col, merged.max_col + 1):
                grid[row - 1][col - 1] = value
    return grid


def find_check_column(rows: list[list[str]]) -> tuple[int, int] | None:
    """(헤더 행 번호, 확인사항 열 번호). 더 구체적인 헤더 이름을 먼저 찾는다."""
    for wanted in CHECK_HEADERS:
        for row_index, row in enumerate(rows[:HEADER_SCAN_ROWS]):
            for col_index, cell in enumerate(row):
                if cell.replace(" ", "") == wanted:
                    return row_index, col_index
    for wanted in CHECK_HEADERS:
        for row_index, row in enumerate(rows[:HEADER_SCAN_ROWS]):
            for col_index, cell in enumerate(row):
                if wanted in cell.replace(" ", "") and not CONTROL_RE.match(cell):
                    return row_index, col_index
    return None


def split_items(cell: str) -> list[str]:
    lines = [line for line in cell.splitlines() if line.strip()]
    if sum(1 for line in lines if BULLET_RE.match(line)) < 2:
        return [one_line(BULLET_RE.sub("", cell, count=1))] if cell.strip() else []
    items: list[str] = []
    for line in lines:
        if BULLET_RE.match(line) or not items:
            items.append(one_line(BULLET_RE.sub("", line, count=1)))
        else:
            items[-1] = f"{items[-1]} {one_line(line)}"
    return items


def parse_workbook(source: Path) -> dict[str, dict[str, str]]:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise SystemExit("openpyxl is required: pip install openpyxl") from exc

    definitions: dict[str, dict[str, str]] = {}
    workbook = load_workbook(source, data_only=True)
    for sheet in workbook.worksheets:
        rows = sheet_rows(sheet)
        header = find_check_column(rows)
        if header is None:
            continue
        header_row, check_col = header
        counters: dict[str, int] = {}
        seen_cells: set[tuple[str, str]] = set()
        last_control = last_title = ""
        for row_number, row in enumerate(rows[header_row + 1:], start=header_row + 2):
            control_id = title = ""
            explicit_code = ""
            for col_index, cell in enumerate(row):
                if col_index == check_col:
                    continue
                item_match = ITEM_CODE_RE.match(cell)
                if item_match:
                    explicit_code, control_id = cell, control_id or item_match.group(1)
                    continue
                match = CONTROL_RE.match(cell)
                if match and not title:
                    control_id = match.group(1)
                    title = one_line(match.group(2))
                    if not title:
                        title = next((one_line(other) for other in row[col_index + 1:check_col] if other and not CONTROL_RE.match(other) and not ITEM_CODE_RE.match(other)), "")
            # 공식 엑셀은 인증기준 번호를 첫 확인사항 행에만 적고 아래 행은 비워 둔다(병합 아님).
            if control_id:
                last_control, last_title = control_id, title or (last_title if control_id == last_control else "")
            control_id, title = last_control, last_title
            check_cell = row[check_col] if check_col < len(row) else ""
            if not control_id or not check_cell or (control_id, check_cell) in seen_cells:
                continue
            seen_cells.add((control_id, check_cell))
            items = [check_cell and one_line(check_cell)] if explicit_code else split_items(check_cell)
            for item in items:
                if explicit_code:
                    code = explicit_code
                else:
                    counters[control_id] = counters.get(control_id, 0) + 1
                    code = f"{control_id}-{counters[control_id]}"
                if code in definitions:
                    raise SystemExit(f"duplicate ISMS-P code {code} at {sheet.title}!{row_number}")
                definitions[code] = {"control_id": control_id, "title": title, "check_item": item, "source_sheet": sheet.title, "source_row": str(row_number)}
    if not definitions:
        raise SystemExit(f"no ISMS-P check items found in {source.name}; check the header names {CHECK_HEADERS}")
    untitled = sorted(code for code, item in definitions.items() if not item["title"])
    if untitled:
        raise SystemExit(f"ISMS-P title not found for: {', '.join(untitled[:10])}")
    return definitions


def rule_id_of(rule: dict[str, Any]) -> str | None:
    value = rule.get("rule_id", rule.get("id"))
    return value if isinstance(value, str) and value else None


def walk_rules(node: Any, key: str) -> Iterator[dict[str, Any]]:
    if isinstance(node, list):
        for item in node:
            yield from walk_rules(item, key)
    elif isinstance(node, dict):
        if isinstance(node.get(key), str) and node[key]:
            yield node  # 규칙 안쪽(anti_patterns 등)의 id는 규칙으로 보지 않는다.
        else:
            for value in node.values():
                yield from walk_rules(value, key)


def iter_rules(node: Any) -> list[dict[str, Any]]:
    """섹션 안의 규칙 객체. `rule_id` 키를 가진 가장 바깥 dict, 하나도 없으면 `id` 키 기준."""
    return list(walk_rules(node, "rule_id")) or list(walk_rules(node, "id"))


def code_sort_key(code: str) -> list[int]:
    return [int(part) for part in re.split(r"[.-]", code)]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_conditional(rule_id: str, entries: list[Any], allowed: dict[str, set[str]], errors: list[str]) -> tuple[list[str], list[dict[str, Any]]]:
    """조건부 매핑(줄 목록)을 (기본 코드, 조건 목록)으로. 위에서부터 처음 맞는 줄 하나만 쓰고, 마지막 줄은 조건 없는 기본 코드다."""
    conditions: list[dict[str, Any]] = []
    default: list[str] = []
    seen: list[dict[str, list[str]]] = []
    for position, entry in enumerate(entries):
        last = position == len(entries) - 1
        if not isinstance(entry, dict) or set(entry) - {"when", "codes"} or "codes" not in entry:
            errors.append(f"{rule_id}: conditional line {position + 1} must be {{when, codes}}")
            continue
        codes = [str(code).strip() for code in entry.get("codes") or []]
        if not codes:
            errors.append(f"{rule_id}: conditional line {position + 1} has no codes")
        when = entry.get("when")
        if last:
            if when:
                errors.append(f"{rule_id}: the last line must be the default codes without 'when'")
            default = codes
            continue
        if not isinstance(when, dict) or not when:
            errors.append(f"{rule_id}: only the last line may omit 'when' (line {position + 1})")
            continue
        clean: dict[str, list[str]] = {}
        for key, values in when.items():
            if key not in CONDITION_KEYS:
                errors.append(f"{rule_id}: condition key '{key}' is not allowed (use {', '.join(CONDITION_KEYS)})")
                continue
            values = [str(value) for value in (values or [])]
            bad = [value for value in values if value not in allowed[key]]
            if not values or bad:
                errors.append(f"{rule_id}: condition {key} has invalid values: {', '.join(bad) or '(empty)'}")
            clean[key] = sorted(set(values))
        if clean in seen:
            errors.append(f"{rule_id}: duplicate condition {clean}")
        seen.append(clean)
        conditions.append({"when": {key: clean[key] for key in sorted(clean)}, "codes": codes})
    return default, conditions


def check_catalog_version(seed_sha256: str, ledger_path: Path | None, version: str | None = None) -> None:
    """장부(ledger)에 적힌 이 버전의 seed 카탈로그 해시와 지금 내용이 같아야 한다. 다르면 '내용이 바뀌었는데 버전 그대로'라 실패한다."""
    if ledger_path is None:
        return
    version = version or CATALOG_VERSION
    ledger = (yaml.safe_load(ledger_path.read_text(encoding="utf-8")) or {}).get("versions", {}) if ledger_path.is_file() else {}
    recorded = ledger.get(version)
    if recorded is None:
        raise SystemExit(f"catalog build failed: catalog_version {version} 이 {ledger_path.name} 에 없습니다. seed 카탈로그 SHA-256 {seed_sha256} 을 적으세요")
    if recorded != seed_sha256:
        raise SystemExit(f"catalog build failed: seed 카탈로그 내용이 바뀌었는데 catalog_version 이 {version} 그대로입니다"
                         f"(장부 {recorded[:12]}…, 현재 {seed_sha256[:12]}…). CATALOG_VERSION 을 올리고 장부에 새 줄을 추가하세요")


def build_catalog(catalog_path: Path, mapping_path: Path, xlsx_path: Path, patterns_path: Path = PATTERNS, ledger_path: Path | None = None) -> dict[str, Any]:
    import yaml

    areas = (yaml.safe_load(patterns_path.read_text(encoding="utf-8")) or {}).get("areas", {})
    allowed = {"areas": set(areas), "type": set(BLOCK_TYPES), "info_types": set((areas.get("sensitive") or {}).get("info_types") or {})}

    catalog = copy.deepcopy(json.loads(catalog_path.read_text(encoding="utf-8")))
    mapping = yaml.safe_load(mapping_path.read_text(encoding="utf-8")) or {}
    mapping_meta = {key: mapping[key] for key in ("version", "status", "status_label") if key in mapping}
    unchecked_notes = mapping.get("unchecked_notes") or {}
    unmapped_notes = mapping.get("unmapped_notes") or {}  # 빈 매핑 규칙의 사유(배치 5 Q0)
    errors: list[str] = []
    if "rules" in mapping:  # 평면 형식(규칙 ID만 나열)이 아닌 정식 매핑 파일은 상태 표기를 요구한다.
        if mapping.get("status") not in MAPPING_STATUSES:
            errors.append(f"mapping status must be one of {', '.join(MAPPING_STATUSES)}: {mapping.get('status')!r}")
        if not isinstance(mapping.get("status_label"), str) or not mapping["status_label"].strip():
            errors.append("mapping status_label is required")
        if not isinstance(unchecked_notes, dict):
            errors.append("unchecked_notes must be a mapping of code -> reason")
            unchecked_notes = {}
        if not isinstance(unmapped_notes, dict):
            errors.append("unmapped_notes must be a mapping of rule ID -> reason")
            unmapped_notes = {}
    mapping = mapping.get("rules", mapping)
    definitions = parse_workbook(xlsx_path)

    rules: list[dict[str, Any]] = []
    for section, expected in RULE_SECTIONS.items():
        found = list(iter_rules(catalog.get(section, [])))
        if len(found) != expected:
            errors.append(f"{section}: expected {expected} rules, found {len(found)}")
        rules.extend(found)
    ids = [rule_id_of(rule) for rule in rules]
    duplicates = sorted({rule_id for rule_id in ids if ids.count(rule_id) > 1})
    if duplicates:
        errors.append(f"duplicate rule IDs: {', '.join(duplicates)}")
    unknown_rules = sorted(set(mapping) - set(ids))
    if unknown_rules:
        errors.append(f"mapping has rule IDs not in the catalog: {', '.join(unknown_rules)}")

    used: set[str] = set()
    unmapped: list[dict[str, str]] = []
    stray_unmapped = sorted(str(rule_id) for rule_id in unmapped_notes if str(rule_id) not in ids)
    if stray_unmapped:
        errors.append(f"unmapped_notes has rule IDs not in the catalog: {', '.join(stray_unmapped)}")
    for rule in rules:
        rule_id = rule_id_of(rule)
        entry = mapping.get(rule_id) or []
        conditions: list[dict[str, Any]] = []
        if entry and all(isinstance(item, dict) for item in entry):
            entry, conditions = parse_conditional(rule_id, entry, allowed, errors)
        elif any(isinstance(item, dict) for item in entry):
            errors.append(f"{rule_id}: mapping must be a list of codes or a list of {{when, codes}} lines, not both")
            entry = [item for item in entry if not isinstance(item, dict)]
        codes = sorted({str(code).strip() for code in [*(rule.get("isms_p_controls") or []), *entry]}, key=lambda code: (not ITEM_CODE_RE.match(code), code))
        note = str(unmapped_notes.get(rule_id) or "").strip()
        if not codes:
            # 빈 매핑은 사유가 있을 때만 허용한다(대응하는 ISMS-P 확인사항이 없는 규칙, 배치 5 Q0).
            if not note:
                errors.append(f"{rule_id}: no ISMS-P mapping (an empty mapping needs a reason in unmapped_notes)")
            unmapped.append({"rule_id": rule_id, "title": str(rule.get("title", "")), "legal_basis": str(rule.get("legal_basis", "")), "note": note})
        elif rule_id in unmapped_notes:
            errors.append(f"{rule_id}: unmapped_notes is only for rules with an empty mapping")
        missing = [code for code in codes if code not in definitions]
        if missing:
            errors.append(f"{rule_id}: codes not in the workbook: {', '.join(missing)}")
        else:
            codes.sort(key=code_sort_key)
        rule["isms_p_controls"] = codes
        used.update(code for code in codes if code in definitions)
        if conditions:
            for condition in conditions:
                bad = [code for code in condition["codes"] if code not in definitions]
                if bad:
                    errors.append(f"{rule_id}: codes not in the workbook: {', '.join(bad)}")
                condition["codes"] = sorted(set(condition["codes"]), key=lambda code: (not ITEM_CODE_RE.match(code), code_sort_key(code) if ITEM_CODE_RE.match(code) else [0]))
                used.update(code for code in condition["codes"] if code in definitions)
            rule["isms_p_conditions"] = conditions  # 매핑 파일 순서(위에서부터 처음 맞는 것 하나)
        else:
            rule.pop("isms_p_conditions", None)
    unchecked = [code for code in sorted(definitions, key=code_sort_key) if code.startswith(SCOPE_CHAPTER) and code not in used]
    stray = sorted(str(code) for code in unchecked_notes if str(code) not in unchecked)
    if stray:
        errors.append(f"unchecked_notes codes are not unchecked chapter-3 items: {', '.join(stray)}")
    if errors:
        raise SystemExit("catalog build failed:\n  - " + "\n  - ".join(errors))

    check_catalog_version(sha256(catalog_path), ledger_path)
    catalog["catalog_version"] = CATALOG_VERSION
    catalog["isms_p_mapping"] = mapping_meta
    catalog["isms_p_definitions"] = {code: {key: definitions[code][key] for key in ("control_id", "title", "check_item")} for code in sorted(used, key=code_sort_key)}
    catalog["isms_p_unmapped_rules"] = unmapped  # 카탈로그 규칙 순서
    catalog["isms_p_unchecked"] = [
        {"code": code, **{key: definitions[code][key] for key in ("control_id", "title", "check_item")}, "note": str(unchecked_notes.get(code, "")).strip()} for code in unchecked
    ]
    catalog["build_info"] = {
        "sources": {path.name: sha256(path) for path in (catalog_path, mapping_path, xlsx_path)},
        "rule_count": len(rules),
        "mapped_code_count": len(used),
        "unchecked_code_count": len(unchecked),
        "unmapped_rule_count": len(unmapped),
        "conditional_rule_count": sum(1 for rule in rules if rule.get("isms_p_conditions")),
        "workbook_check_item_count": len(definitions),
        "workbook_control_count": len({item["control_id"] for item in definitions.values()}),
    }
    return catalog


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--catalog", type=Path, default=SEED / "privacy_compliance_rule_catalog_v1.0.json")
    parser.add_argument("--mapping", type=Path, default=SEED / "rule_isms_p_mapping.yaml")
    parser.add_argument("--xlsx", type=Path, default=SEED / "ISMS-P_인증기준_세부점검항목(2023.10.31).xlsx")
    parser.add_argument("--patterns", type=Path, default=PATTERNS, help="조건부 매핑 조건 값 검사용 regex_patterns.yaml")
    parser.add_argument("--output", type=Path, default=ROOT / "backend" / "data" / "privacy_compliance_rule_catalog_v1.1.json")
    args = parser.parse_args(argv)
    missing = [str(path) for path in (args.catalog, args.mapping, args.xlsx) if not path.is_file()]
    if missing:
        raise SystemExit("missing input files:\n  - " + "\n  - ".join(missing))
    real_seed = args.catalog.resolve() == (SEED / "privacy_compliance_rule_catalog_v1.0.json").resolve()
    catalog = build_catalog(args.catalog, args.mapping, args.xlsx, args.patterns, LEDGER if real_seed else None)  # 장부 검사는 실제 seed 카탈로그에만
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(catalog, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    info = catalog["build_info"]
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"rules={info['rule_count']} mapped_codes={info['mapped_code_count']} workbook_controls={info['workbook_control_count']} workbook_check_items={info['workbook_check_item_count']} output={args.output}")


if __name__ == "__main__":
    main()
