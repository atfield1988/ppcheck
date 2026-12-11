#!/usr/bin/env python3
"""감사용 숫자 계측표(2026-12-11 사용자 결정 ③): 실제 캡처의 강조 판정 대상 줄·컨트롤 계측값을 숫자와 가명 ID만으로.

    python scripts/build_measurement_table.py [--output docs/architecture/measurements.csv] [--key <저장소 밖 키 파일>] [--id-map <저장소 밖 경로>]

- 글자 원문·파일명·서비스명·좌표·이미지 크기·평가 구분은 넣지 않는다(사용자 지시 2026-12-12).
- 가명 ID(U01…)는 저장소 밖에만 두는 비밀 키로 만든 HMAC 순서다. 키 없이는 이름에서 계산할 수 없다(2026-12-12 security-engineer 점검 —
  처음 판은 이름의 SHA-256 순서라 묶음 안의 이름 목록으로 47개 전부 복원됐다). 키가 없으면 새로 만든다. 키와 가명 → 이름 대응표(--id-map)는
  감사자에게 보내지 않는다. 같은 키면 같은 표가 나온다.
- 줄(kind=line): CMN-03-02·CMN-04-01 이 보는 중요한 내용 줄(rule_engine._important_groups). 항목 코드(group)는 도구의 분류 코드다(화면 글자 아님).
- 컨트롤(kind=control): 픽셀로 찾은 체크박스·원형·토글의 종류·체크 상태·채움 밀도·채도(글자로 읽은 선택지는 뺀다).
- 대비 열은 scripts/measure_contrast.py 와 같은 계산(L* 환산 근사, 법정 기준 아님). 실제 OCR 사용. 임계값·규칙은 바꾸지 않는다.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
import io
import secrets
import statistics
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "scripts")]

from app import config  # noqa: E402
from app.services import accuracy, pipeline, rule_engine  # noqa: E402
from measure_contrast import REAL, analyse_with_metrics, contrast, r4  # noqa: E402

JUDGMENTS = REAL / "judgments.yaml"
# block(블록 번호) 열은 넣지 않는다 — judgments.yaml 의 블록 구성과 맞춰 가명 6개가 이름으로 정해졌다(2026-12-12 4차 보안 점검, 사용자 지시). seq 는 단위 안 순서.
COLUMNS = ["unit", "kind", "seq", "group", "font_height_px", "font_scale_ratio", "stroke_density", "color_distance", "has_underline",
           "is_larger", "is_bold", "color_highlight", "combined_emphasis", "is_emphasized", "margin_font_scale", "margin_stroke", "margin_color",
           "text_l", "background_l", "contrast", "relative_contrast", "control_type", "checked", "fill_density", "saturation"]


DEFAULT_KEY = Path.home() / "ppcheck_audit" / "measurement_pseudonym.key"


def outside_repo(path: Path) -> Path:
    resolved = path.resolve()
    if resolved == ROOT or ROOT in resolved.parents:
        raise SystemExit("가명 키·대응표는 저장소 밖에만 둔다")
    return resolved


def load_key(path: Path) -> bytes:
    path = outside_repo(path)
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(secrets.token_hex(32) + "\n", encoding="utf-8", newline="\n")
    return bytes.fromhex(path.read_text(encoding="utf-8").strip())


def pseudonyms(names: list[str], key: bytes) -> dict[str, str]:
    """비밀 키 HMAC-SHA256 순서로 U01… 을 붙인다(키 없이는 이름 → 가명을 계산할 수 없다)."""
    ordered = sorted(names, key=lambda name: hmac.new(key, name.encode("utf-8"), hashlib.sha256).hexdigest())
    return {name: f"U{index:02d}" for index, name in enumerate(ordered, start=1)}


def flag(value) -> str:
    return "" if value is None else ("1" if value else "0")


def unit_rows(unit: str, name: str, entry: dict) -> list[dict]:
    pages = accuracy.page_files(name, entry)
    views, extra = analyse_with_metrics([REAL / page["file"] for page in pages], [page["capture_state"] for page in pages])
    metrics = extra["metrics"]
    cfg = config.thresholds()["emphasis"]
    rows = []
    for view in views:
        if view.is_master or view.skip_reason or getattr(view, "merged_into", None):
            continue
        body = [region for region in pipeline.baseline_prose(view) if metrics.get(region["id"]) is not None and metrics[region["id"]].font_height_px > 0]
        body_contrast = statistics.median(contrast(metrics[r["id"]].text_lab[0], metrics[r["id"]].background_lab[0]) for r in body) if body else None
        lines = [(key, region) for key, _, regions in rule_engine._important_groups(view) for region in regions]
        for key, region in sorted(lines, key=lambda item: (item[1]["vy1"], item[1]["bbox"][0], item[0])):
            f, m = region.get("visual_features", {}), metrics.get(region["id"])
            c = contrast(m.text_lab[0], m.background_lab[0]) if m is not None and m.font_height_px > 0 else None
            rows.append({"unit": unit, "_order": (view.index, region["vy1"]), "kind": "line", "group": key,
                         "font_height_px": r4(f.get("font_height_px", 0.0)), "font_scale_ratio": r4(f.get("font_scale_ratio", 0.0)), "stroke_density": r4(f.get("stroke_density", 0.0)),
                         "color_distance": r4(f.get("color_distance", 0.0)), "has_underline": flag(f.get("has_underline")), "is_larger": flag(f.get("is_larger")), "is_bold": flag(f.get("is_bold")),
                         "color_highlight": flag(f.get("color_highlight")), "combined_emphasis": flag(f.get("combined_emphasis")), "is_emphasized": flag(f.get("is_emphasized")),
                         "margin_font_scale": r4(f.get("font_scale_ratio", 0.0) - cfg["font_scale_ratio_min"]), "margin_stroke": r4(f.get("stroke_density", 0.0) - cfg["stroke_density_ratio_min"]),
                         "margin_color": r4(f.get("color_distance", 0.0) - cfg["color_distance_min"]),
                         "text_l": r4(m.text_lab[0]) if c is not None else "", "background_l": r4(m.background_lab[0]) if c is not None else "",
                         "contrast": c if c is not None else "", "relative_contrast": r4(c / body_contrast) if c is not None and body_contrast else ""})
        controls = [control for control in view.controls if control.get("kind") == "control"]
        for control in sorted(controls, key=lambda item: (item["vy1"], item["bbox"][0])):
            f = control.get("visual_features", {})
            rows.append({"unit": unit, "_order": (view.index, control["vy1"]), "kind": "control", "control_type": f.get("control_type", ""), "checked": flag(f.get("checked")),
                         "fill_density": r4(f.get("fill_density", 0.0)), "saturation": r4(f.get("saturation", 0.0))})
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=ROOT / "docs" / "architecture" / "measurements.csv")
    parser.add_argument("--key", type=Path, default=DEFAULT_KEY, help="가명 HMAC 비밀 키(저장소 밖, 없으면 만든다)")
    parser.add_argument("--id-map", type=Path, default=None, help="가명 → 판정 단위 이름(저장소 밖에만)")
    args = parser.parse_args()
    captures = (yaml.safe_load(JUDGMENTS.read_text(encoding="utf-8")) or {}).get("captures", {})
    ids = pseudonyms(list(captures), load_key(args.key))
    rows = [row for name in sorted(captures, key=ids.get) for row in unit_rows(ids[name], name, captures[name])]
    rows.sort(key=lambda row: (row["unit"], row["kind"], row["_order"]))
    for unit_kind in sorted({(row["unit"], row["kind"]) for row in rows}):
        for seq, row in enumerate((row for row in rows if (row["unit"], row["kind"]) == unit_kind), start=1):
            row["seq"] = seq
    for row in rows:
        del row["_order"]
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, lineterminator="\n", restval="")
    writer.writeheader()
    writer.writerows(rows)
    args.output.write_text(buffer.getvalue(), encoding="utf-8", newline="\n")
    if args.id_map:
        outside_repo(args.id_map).write_text("unit,name\n" + "".join(f"{ids[name]},{name}\n" for name in sorted(captures, key=ids.get)), encoding="utf-8", newline="\n")
    print(f"rows {len(rows)} units {len(captures)} -> {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
