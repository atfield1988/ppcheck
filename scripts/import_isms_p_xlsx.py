#!/usr/bin/env python3
"""Build a stable rule catalog from the official ISMS-P workbook.

The importer intentionally keeps source columns and does not infer legal meaning.
Column aliases can be adjusted when a workbook revision changes its headers.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

ALIASES = {
    "control_id": ["인증기준", "통제항목", "관리체계", "점검항목", "ISMS-P"],
    "rule_id": ["규칙ID", "Rule ID", "세부점검항목ID", "점검항목ID", "번호"],
    "title": ["세부점검항목", "점검항목", "항목명", "제목"],
    "detail": ["세부내용", "점검내용", "확인사항", "설명"],
}


def normalize(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def choose_column(headers: list[str], candidates: list[str]) -> int | None:
    normalized = [normalize(header).lower() for header in headers]
    for candidate in candidates:
        candidate = candidate.lower()
        for index, header in enumerate(normalized):
            if candidate == header or candidate in header:
                return index
    return None


def build_catalog(source: Path) -> dict[str, Any]:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise SystemExit("openpyxl is required: pip install openpyxl") from exc

    workbook = load_workbook(source, read_only=True, data_only=True)
    rules: list[dict[str, Any]] = []
    sheet_reports: list[dict[str, Any]] = []
    for sheet in workbook.worksheets:
        rows = sheet.iter_rows(values_only=True)
        try:
            headers = [normalize(value) for value in next(rows)]
        except StopIteration:
            continue
        indexes = {key: choose_column(headers, values) for key, values in ALIASES.items()}
        if indexes["rule_id"] is None or indexes["title"] is None:
            sheet_reports.append({"sheet": sheet.title, "status": "skipped", "headers": headers})
            continue
        count = 0
        for row_number, row in enumerate(rows, start=2):
            rule_id = normalize(row[indexes["rule_id"]])
            title = normalize(row[indexes["title"]])
            if not rule_id or not title:
                continue
            control_id = normalize(row[indexes["control_id"]]) if indexes["control_id"] is not None else ""
            detail = normalize(row[indexes["detail"]]) if indexes["detail"] is not None else ""
            rules.append({
                "rule_id": rule_id,
                "title": title,
                "detail": detail,
                "isms_p_control": control_id,
                "source_sheet": sheet.title,
                "source_row": row_number,
                "case_ids": [],
                "required_slots": [],
            })
            count += 1
        sheet_reports.append({"sheet": sheet.title, "status": "imported", "count": count, "headers": headers})
    unique: dict[str, dict[str, Any]] = {}
    duplicates: list[str] = []
    for rule in rules:
        if rule["rule_id"] in unique:
            duplicates.append(rule["rule_id"])
        unique[rule["rule_id"]] = rule
    return {
        "catalog_version": "1.1.0",
        "source_file": source.name,
        "rules": sorted(unique.values(), key=lambda item: item["rule_id"]),
        "import_report": {"source_sheets": sheet_reports, "duplicate_rule_ids": sorted(set(duplicates)), "rule_count": len(unique)},
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, default=Path("backend/data/rule_catalog_v1.1.json"))
    args = parser.parse_args()
    catalog = build_catalog(args.source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report = catalog["import_report"]
    print(f"rules={report['rule_count']} duplicates={len(report['duplicate_rule_ids'])} output={args.output}")
    if report["duplicate_rule_ids"]:
        raise SystemExit("duplicate rule IDs found; resolve before analysis")


if __name__ == "__main__":
    main()
