#!/usr/bin/env python3
"""judgments.yaml 의 모든 캡처를 분석해 블록 구조·강조 측정값·finding 목록 스냅샷을 만든다(구조 개선 전후 비교 기준, 실제 OCR 사용).

    python scripts/snapshot_blocks.py --label before

출력: docs/metrics/snapshots/<label>/<캡처명>.json (키 정렬, ensure_ascii=False, indent=2). 시각·난수·절대경로는 넣지 않는다.
비교는 scripts/diff_snapshots.py. 규칙·패턴·임계값·분할 코드는 읽기만 한다.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app import config  # noqa: E402
from app.services import accuracy  # noqa: E402
from app.services.offline import analyse_files  # noqa: E402
from app.services.rule_engine import _important_groups  # noqa: E402

REAL = ROOT / "tests" / "fixtures" / "real"
JUDGMENTS = REAL / "judgments.yaml"
SNAPSHOTS = ROOT / "docs" / "metrics" / "snapshots"
SCHEMA_VERSION = 1


def r4(value: float) -> float:
    return round(float(value), 4)


def unlabeled_controls(view) -> list:
    """라벨 없는 픽셀 컨트롤(스크롤바 화살표 등). 구조 개선 2단계부터 규칙 평가 단계가 view.unlabeled_controls 로 따로 둔다(동의 수단·유형 판정에 쓰지 않음)."""
    return list(getattr(view, "unlabeled_controls", []))


def block_snapshot(view) -> dict:
    pixel = [c for c in view.controls if c.get("kind") == "control"] + unlabeled_controls(view)
    members = list(view.texts) + pixel
    return {
        "index": view.index + 1, "header_text": view.header_text, "type": view.type, "primary_case": view.primary_case,
        "vy_range": [r4(min(m["vy1"] for m in members)), r4(max(m["vy2"] for m in members))],
        "area_count": len(view.areas), "areas": sorted(view.areas), "text_count": len(view.texts),
        "control_count": len(pixel), "unlabeled_control_count": len(unlabeled_controls(view)),   # control_count 는 라벨 유무와 관계없는 픽셀 컨트롤 수(before 와 비교 가능)
        "is_master": view.is_master, "is_fragment": bool(view.skip_reason), "skip_reason": view.skip_reason or "",
    }


def emphasis_rows(view, cfg: dict) -> list[dict]:
    """강조 판정 대상 슬롯 행(rule_engine 의 _important_groups = 시행령 제17조제3항 중요 내용). 마진 = 측정값 - 임계값(양수면 임계 이상)."""
    rows = []
    for key, label, regions in _important_groups(view):
        for region in sorted(regions, key=lambda item: (item["vy1"], item["bbox"][0])):
            f = region.get("visual_features", {})
            rows.append({
                "block_index": view.index + 1, "block_title": view.header_text, "group": key, "label": label, "text": region["text"], "vy1": r4(region["vy1"]),
                "font_height_px": r4(f.get("font_height_px", 0.0)), "font_scale_ratio": r4(f.get("font_scale_ratio", 0.0)), "stroke_density": r4(f.get("stroke_density", 0.0)),
                "color_distance": r4(f.get("color_distance", 0.0)), "has_underline": bool(f.get("has_underline")), "is_larger": bool(f.get("is_larger")),
                "is_bold": bool(f.get("is_bold")), "color_highlight": bool(f.get("color_highlight")), "combined_emphasis": bool(f.get("combined_emphasis")),
                "is_emphasized": bool(f.get("is_emphasized")),
                "margin": {"font_scale": r4(f.get("font_scale_ratio", 0.0) - cfg["font_scale_ratio_min"]), "stroke": r4(f.get("stroke_density", 0.0) - cfg["stroke_density_ratio_min"]),
                           "color": r4(f.get("color_distance", 0.0) - cfg["color_distance_min"])},
            })
    return rows


def snapshot(name: str, entry: dict) -> dict:
    pages = accuracy.page_files(name, entry)  # 여러 장 판정 단위(R4-3)는 yaml 순서대로 이어 분석한다
    states = [page["capture_state"] for page in pages]
    state = states[0] if "pages" not in entry else states
    result = analyse_files([REAL / page["file"] for page in pages], capture_states=states)
    cfg = config.thresholds()["emphasis"]
    index_of = {view.id: view.index + 1 for view in result["blocks"]}
    title_of = {view.id: view.header_text for view in result["blocks"]}
    # default_review: 판정표·지표에서 빼는 기본 확인필요(accuracy.is_default_review, 2026-11-24 결정 7에서 추가 — 옛 스냅샷에는 없다)
    findings = [{"block_index": index_of.get(f.get("consent_block_id")), "header_text": title_of.get(f.get("consent_block_id"), ""), "rule_id": f["rule_id"], "status": f["status"],
                 "default_review": accuracy.is_default_review(f)} for f in result["findings"]]
    findings.sort(key=lambda f: (f["block_index"] if f["block_index"] is not None else 0, f["rule_id"], f["status"]))
    emphasis = [row for view in result["blocks"] if not view.is_master for row in emphasis_rows(view, cfg)]
    return {
        "schema_version": SCHEMA_VERSION, "capture": name, "capture_state": state, "dataset": accuracy.dataset_of(entry),
        "versions": {"rule_version": config.RULE_VERSION, "pattern_version": config.PATTERN_VERSION, "threshold_version": config.THRESHOLD_VERSION},
        "thresholds": {"font_scale_ratio_min": cfg["font_scale_ratio_min"], "stroke_density_ratio_min": cfg["stroke_density_ratio_min"], "color_distance_min": cfg["color_distance_min"]},
        "block_count": len(result["blocks"]), "blocks": sorted((block_snapshot(v) for v in result["blocks"]), key=lambda b: b["index"]),
        "emphasis": sorted(emphasis, key=lambda r: (r["block_index"], r["vy1"], r["group"], r["text"])), "findings": findings,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--label", required=True, help="스냅샷 묶음 이름(예: before, after)")
    parser.add_argument("--output-dir", type=Path, default=SNAPSHOTS)
    args = parser.parse_args()
    captures = (yaml.safe_load(JUDGMENTS.read_text(encoding="utf-8")) or {}).get("captures", {})
    out = args.output_dir / args.label
    out.mkdir(parents=True, exist_ok=True)
    for name in sorted(captures):
        data = snapshot(name, captures[name])
        (out / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"written: {len(captures)} snapshots -> {out.name}")


if __name__ == "__main__":
    main()
