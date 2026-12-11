#!/usr/bin/env python3
"""CMN-2-001 내부 실측(2026-12-11 사용자 결정 ⑤): 중요한 내용 줄과 본문 줄의 명도 대비·글자 높이 비율 분포. 실제 OCR 사용, 임계값·규칙은 바꾸지 않는다.

    python scripts/measure_contrast.py [--output docs/metrics/cmn_2_001_contrast_2026-12-12.md] [--json 경로]

- 대상: judgments.yaml 의 판정 단위 전부(여러 장 묶음은 이어 분석, scripts/snapshot_blocks.py 와 같은 방식).
- 중요한 내용 줄 = CMN-03-02 가 보는 줄(rule_engine.important_regions). 본문 줄 = 강조 기준선 표본(pipeline.baseline_prose).
- 명도: 행 계측(image_features.measure_line)의 글자색·배경색 CIE L*. 대비비 = (Y밝은+0.05)/(Y어두운+0.05), Y 는 L* 에서 환산(CIE).
  웹 접근성 지침(WCAG 2.x)의 대비비 계산식과 같은 꼴이지만 sRGB 감마가 아니라 L* 에서 환산한 근사다. 법정 기준이 아니다.
- 글자 높이 비율 = visual_features.font_scale_ratio(블록 기준선 대비, CMN-03-02 small_text_ratio_max 0.80 과 같은 값).
- 출력에는 OCR 원문을 넣지 않는다(캡처 이름·블록 번호·항목 라벨·수치만).
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app import config  # noqa: E402
from app.services import accuracy, pipeline, rule_engine  # noqa: E402
from app.services import layout_cluster as layout  # noqa: E402
from app.services.ocr_provider import get_provider  # noqa: E402

REAL = ROOT / "tests" / "fixtures" / "real"
JUDGMENTS = REAL / "judgments.yaml"


def r4(value: float) -> float:
    return round(float(value), 4)


def luminance(l_star: float) -> float:
    return ((l_star + 16) / 116) ** 3 if l_star > 8 else l_star / 903.3


def contrast(text_l: float, background_l: float) -> float:
    a, b = luminance(text_l), luminance(background_l)
    return r4((max(a, b) + 0.05) / (min(a, b) + 0.05))


def analyse_with_metrics(paths: list[Path], states: list[str]) -> tuple[list, dict[str, object]]:
    """offline.analyse_files 와 같은 단계. 행 계측(_metrics)을 영역 id 로 남긴다."""
    provider = get_provider()
    images = [pipeline.load_image(path) for path in paths]
    pages, separators, raw_lines = [], [], []
    for index, (path, image) in enumerate(zip(paths, images)):
        page_lines: list = []
        regions, seps = layout.extract_page(image, provider.recognize(image), Path(path).name, index, page_lines)
        pages.append(regions)
        separators.append(seps)
        raw_lines.append(page_lines)
    stitched = layout.stitch_pages(images, pages)
    offsets, bottoms = [(offset, cut) for offset, cut, _ in stitched], [bottom for _, _, bottom in stitched]
    regions = layout.apply_virtual_coordinates(pages, offsets, bottoms)
    total = max((offset + image.shape[0] for image, (offset, _) in zip(images, offsets)), default=0.0)
    if len(images) > 1:
        seps = layout.stitched_separators(raw_lines, stitched, regions, [image.shape[1] for image in images], total)
    else:
        seps = [value + offset for values, (offset, overlap), bottom in zip(separators, offsets, bottoms) for value in values if overlap < value < bottom]
    blocks = layout.build_blocks(regions, seps, total)
    layout.apply_emphasis(regions, blocks)
    for index, region in enumerate(regions):
        region["id"] = f"r{index}"
    definitions = []
    for block in blocks:
        for region in block["regions"]:
            region["consent_block_id"] = f"b{block['index']}"
        definitions.append({"id": f"b{block['index']}", "index": block["index"], "header_region_id": block["header"]["id"], "is_master": block["is_master"]})
    project = {"document_type": "auto"}
    pipeline.refine_emphasis(regions, definitions, project, total)
    metrics = {region["id"]: region.get("_metrics") for region in regions}
    clean = [{key: value for key, value in region.items() if not key.startswith("_")} for region in regions]
    for region in clean:
        region.setdefault("consent_block_id", None)
        region.setdefault("corrected", False)
    views, _, findings = pipeline.assess(clean, definitions, [], project, total, dict(enumerate(states)))
    return views, {"metrics": metrics, "findings": findings}


def unit_rows(name: str, entry: dict) -> list[dict]:
    pages = accuracy.page_files(name, entry)
    views, extra = analyse_with_metrics([REAL / page["file"] for page in pages], [page["capture_state"] for page in pages])
    metrics = extra["metrics"]
    status = {(f.get("consent_block_id"), f["rule_id"]): f["status"] for f in extra["findings"]}
    rows = []
    for view in views:
        if view.is_master or view.skip_reason or getattr(view, "merged_into", None):
            continue
        body = [region for region in pipeline.baseline_prose(view) if metrics.get(region["id"]) is not None and metrics[region["id"]].font_height_px > 0]
        body_contrast = statistics.median(contrast(metrics[r["id"]].text_lab[0], metrics[r["id"]].background_lab[0]) for r in body) if body else None
        body_text_l = statistics.median(metrics[r["id"]].text_lab[0] for r in body) if body else None
        for label, regions in rule_engine.important_regions(view):
            for region in regions:
                m = metrics.get(region["id"])
                if m is None or m.font_height_px <= 0:
                    continue
                c = contrast(m.text_lab[0], m.background_lab[0])
                rows.append({
                    "capture": name, "block": view.index + 1, "label": label, "dataset": accuracy.dataset_of(entry),
                    "text_l": r4(m.text_lab[0]), "background_l": r4(m.background_lab[0]), "contrast": c,
                    "body_rows": len(body), "body_contrast": r4(body_contrast) if body_contrast else None,
                    "relative_contrast": r4(c / body_contrast) if body_contrast else None,
                    "delta_text_l": r4(m.text_lab[0] - body_text_l) if body_text_l is not None else None,
                    "font_scale_ratio": r4(region.get("visual_features", {}).get("font_scale_ratio", 0.0)),
                    "cmn_03_02": status.get((view.id, "CMN-03-02"), "-"),
                })
    return rows


def quantiles(values: list[float]) -> str:
    values = sorted(values)
    if not values:
        return "-"
    pick = lambda q: values[min(len(values) - 1, int(q * (len(values) - 1) + 0.5))]  # noqa: E731
    return f"최소 {values[0]:.2f} · 5% {pick(0.05):.2f} · 25% {pick(0.25):.2f} · 중앙 {pick(0.5):.2f} · 75% {pick(0.75):.2f} · 최대 {values[-1]:.2f}"


def report(rows: list[dict], units: int) -> str:
    contrasts = [row["contrast"] for row in rows]
    relative = [row["relative_contrast"] for row in rows if row["relative_contrast"] is not None]
    delta = [row["delta_text_l"] for row in rows if row["delta_text_l"] is not None]
    scale = [row["font_scale_ratio"] for row in rows if row["font_scale_ratio"] > 0]
    lines = [
        "# CMN-2-001 내부 실측: 중요한 내용 줄의 명도 대비·글자 높이 비율 (2026-12-12)",
        "",
        f"- 2026-12-11 사용자 결정 ⑤: CMN-2-001 은 내부 실측만 하고 감사 판단 자료로 첨부한다. **임계값·규칙은 바꾸지 않았다.** 다시 만들기: `python scripts/measure_contrast.py`.",
        f"- 버전: rule {config.RULE_VERSION} · pattern {config.PATTERN_VERSION} · threshold {config.THRESHOLD_VERSION} · mapping {config.MAPPING_VERSION} · engine {config.ENGINE_VERSION}. 실제 OCR.",
        f"- 대상: judgments.yaml 판정 단위 {units}개, 중요한 내용 줄(CMN-03-02 가 보는 줄) {len(rows)}줄. 본문 기준이 있는 줄 {len(relative)}줄.",
        "- 대비비는 L* 에서 환산한 상대 휘도로 계산한 근사다(WCAG 2.x 식의 꼴, 법정 기준 아님). 상대 대비 = 그 줄 대비비 / 같은 판정 단위 본문 줄 대비비 중앙값. ΔL*(글자) = 그 줄 글자 L* − 본문 글자 L* 중앙값(양수 = 더 옅은 글씨).",
        "- 정답 라벨(어느 줄이 '대비가 낮아 문제'인지)은 붙이지 않았다 — 분포와 경계 사례만이다. 임계값은 사용자 결정 사항이다.",
        "",
        "## 분포",
        "",
        "| 측정값 | 분포 |",
        "| --- | --- |",
        f"| 대비비(중요 줄) | {quantiles(contrasts)} |",
        f"| 상대 대비(중요 줄 / 본문) | {quantiles(relative)} |",
        f"| ΔL*(글자, 중요 줄 − 본문) | {quantiles(delta)} |",
        f"| 글자 높이 비율(font_scale_ratio) | {quantiles(scale)} |",
        "",
        "| 기준(참고) | 해당 줄 수 |",
        "| --- | --- |",
        f"| 대비비 < 4.5 (WCAG 2.x 본문 AA 참고값) | {sum(1 for c in contrasts if c < 4.5)} |",
        f"| 대비비 < 3.0 (WCAG 2.x 큰 글씨 AA 참고값) | {sum(1 for c in contrasts if c < 3.0)} |",
        f"| 상대 대비 < 0.8 | {sum(1 for c in relative if c < 0.8)} |",
        f"| 상대 대비 < 0.6 | {sum(1 for c in relative if c < 0.6)} |",
        f"| ΔL* > 10 (본문보다 옅음) | {sum(1 for d in delta if d > 10)} |",
        f"| ΔL* > 20 | {sum(1 for d in delta if d > 20)} |",
        f"| 글자 높이 비율 < 0.80 (현행 small_text_ratio_max) | {sum(1 for s in scale if s < 0.80)} |",
        f"| 글자 높이 비율 < 0.85 | {sum(1 for s in scale if s < 0.85)} |",
        f"| 글자 높이 비율 < 0.90 | {sum(1 for s in scale if s < 0.90)} |",
        f"| 글자 높이 비율 < 0.95 | {sum(1 for s in scale if s < 0.95)} |",
        "",
        "## 대비가 가장 낮은 중요 줄 12개(상대 대비 순)",
        "",
        "| 캡처 | 블록 | 항목 | 구분 | 글자 L* | 배경 L* | 대비비 | 본문 대비비 | 상대 대비 | ΔL* | 글자 높이 비율 | CMN-03-02 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    ranked = sorted((row for row in rows if row["relative_contrast"] is not None), key=lambda row: (row["relative_contrast"], row["capture"], row["block"], row["label"]))
    for row in ranked[:12]:
        lines.append(f"| {row['capture']} | {row['block']} | {row['label']} | {accuracy.DATASET_LABELS[row['dataset']]} | {row['text_l']:.1f} | {row['background_l']:.1f} | {row['contrast']:.2f} | "
                     f"{row['body_contrast']:.2f} | {row['relative_contrast']:.2f} | {row['delta_text_l']:+.1f} | {row['font_scale_ratio']:.2f} | {row['cmn_03_02']} |")
    lines += ["", "## 글자 높이 비율이 가장 작은 중요 줄 12개", "",
              "| 캡처 | 블록 | 항목 | 구분 | 글자 높이 비율 | 대비비 | 상대 대비 | CMN-03-02 |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for row in sorted((row for row in rows if row["font_scale_ratio"] > 0), key=lambda row: (row["font_scale_ratio"], row["capture"], row["block"], row["label"]))[:12]:
        rel = f"{row['relative_contrast']:.2f}" if row["relative_contrast"] is not None else "-"
        lines.append(f"| {row['capture']} | {row['block']} | {row['label']} | {accuracy.DATASET_LABELS[row['dataset']]} | {row['font_scale_ratio']:.2f} | {row['contrast']:.2f} | {rel} | {row['cmn_03_02']} |")
    lines += ["", "## 읽는 법·한계", "",
              "- 계측은 행 bbox 안의 배경 최빈색과 전경 중앙값이다(`image_features.measure_line`). 색 배경 위 글씨·표 칸 배경색은 그 칸의 최빈색이 배경이 된다.",
              "- 실제 캡처는 모두 라이트 테마다(다크 모드는 지원 범위 밖).",
              "- 회귀 세트(오류를 본 평가용)·개발용이 섞여 있어 일반화 지표가 아니다. 구분 열로 나눠 볼 수 있다.",
              "- 배치(중요 내용이 스크롤 아래·접힌 상세에 있는지)는 재지 않았다 — 캡처 한 장으로는 알 수 없고 CMN-2-001 의 '배치' 부분은 판단 자료 없음.", ""]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=ROOT / "docs" / "metrics" / "cmn_2_001_contrast_2026-12-12.md")
    parser.add_argument("--json", type=Path, default=None, help="줄 단위 수치(JSON, 원문 없음)")
    args = parser.parse_args()
    captures = (yaml.safe_load(JUDGMENTS.read_text(encoding="utf-8")) or {}).get("captures", {})
    rows = [row for name in sorted(captures) for row in unit_rows(name, captures[name])]
    args.output.write_text(report(rows, len(captures)), encoding="utf-8", newline="\n")
    if args.json:
        args.json.write_text(json.dumps(rows, ensure_ascii=False, sort_keys=True, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"rows {len(rows)} units {len(captures)} -> {args.output}")


if __name__ == "__main__":
    main()
