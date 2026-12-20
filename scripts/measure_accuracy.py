#!/usr/bin/env python3
"""검수 판정 대비 도구 정확도를 측정해 docs/metrics/ 에 JSON·Markdown 보고서를 쓴다(실제 OCR 사용).

    python scripts/measure_accuracy.py [--output-dir docs/metrics] [--history-row [--date YYYY-MM-DD]]

--history-row: 평가용 구분별(원인 분석에 사용됨/미사용, 판정이 있는 것만) docs/metrics/history.md 표 한 줄을 표준 출력으로 낸다. 파일에는 쓰지 않는다.

입력은 tests/fixtures/real/judgments.yaml 과 그 캡처. 시각·난수·절대경로는 출력하지 않는다(같은 PC·같은 버전이면 바이트 단위로 같다).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app import config  # noqa: E402
from app.services import accuracy  # noqa: E402
from app.services.ocr_provider import get_provider  # noqa: E402
from app.services.offline import analyse_files  # noqa: E402
from app.services.pipeline import canonical_hash  # noqa: E402

REAL = ROOT / "tests" / "fixtures" / "real"
JUDGMENTS = REAL / "judgments.yaml"
LABELS = {"violation": "위반", "deficient": "미흡", "needs_review": "확인필요", "conforming": "적합", "not_applicable": "해당없음"}
CATEGORY_LABELS = {"false_positive": "오탐", "over_severity": "과대 판정", "review_to_violation": "확인필요→위반", "false_negative": "미탐", "other": "기타 불일치"}
# 새 회사 미사용 평가용의 첫 측정(일반화 지표)은 이 보고서(judgments.yaml 집계)에 합치지 않고 고정 기록 파일로 둔다. 덮어쓰지 않는다.
GENERALIZATION_FIRST = (
    ("평가용 세트 4(새 동의문 12장, 2026-12-13, 동결 태그 eval-freeze-2026-12)", "docs/metrics/eval4/first_measurement.md",
     "엄격 63/101(0.6238) · 실질 67/101(0.6634) · 잘못된 위반 3 · 블록 분할 이상 9/18블록"),
    # 채점 방식 보정(2026-12-14 사용자 지시): 한 블록에 대응한 중복 행(new_02 옛 블록 1·2)은 한 번만 센다. 위 고정 기록은 그대로 두고 따로 적는다.
    ("평가용 세트 4 채점 방식 보정(2026-12-14, 한 블록에 대응한 중복 행 1회 — scripts/score_eval4.py)", "docs/metrics/history.md",
     "첫 측정 엄격 62/96(0.6458) · 실질 66/96(0.6875) · 잘못된 위반 3"),
    ("평가용 세트 5(추가 동의문2 20장, 2026-12-19, 동결 태그 eval-freeze-2026-12b — 2차 측정, 미사용 평가용)", "docs/metrics/eval5/measurement.md",
     "엄격 102/150(0.6800) · 실질 109/150(0.7267) · 잘못된 위반 2 · 블록 분할 이상 13/32블록"),
    # 정답 보정(2026-12-19 사용자 결정, 세트 5 확인 항목 4): s5_11 블록 1 분할 이상 제외. 위 고정 기록은 그대로 두고 따로 적는다.
    ("평가용 세트 5 정답 보정(2026-12-19 결정 — s5_11 블록 1 분할 이상 제외, scripts/score_eval5.py --adjudicated)", "docs/metrics/eval5/measurement.md",
     "첫 측정 엄격 102/150 · 실질 109/150 · 잘못된 위반 2 · 블록 분할 이상 12/32블록(보정 전 13)"),
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def result_hash(result: dict, versions: list[str], capture_state: str | list[str] = "unknown") -> str:
    """분석 결과의 정규화 해시(영역·블록·판정). ID 는 등장 순서 번호로 바꿔 비교한다.
    capture_state: 1장 항목은 문자열(기존 해시 유지), 여러 장 묶음(R4-3)은 장 순서대로의 목록."""
    ids = [region["id"] for region in result["regions"]] + [view.id for view in result["blocks"]]
    blocks = [{"id": view.id, "index": view.index, "header": view.header_text} for view in result["blocks"]]
    return canonical_hash({"versions": versions, "capture_state": capture_state, "regions": result["regions"], "blocks": blocks, "findings": result["findings"]}, ids)


def versions() -> dict[str, str]:
    return {
        "rule_version": config.RULE_VERSION, "pattern_version": config.PATTERN_VERSION, "threshold_version": config.THRESHOLD_VERSION,
        "ocr_model_version": get_provider().version, "mapping_version": config.MAPPING_VERSION, "onnxruntime": importlib.metadata.version("onnxruntime"),
    }


def measure() -> dict:
    captures = (yaml.safe_load(JUDGMENTS.read_text(encoding="utf-8")) or {}).get("captures", {})
    for name, entry in captures.items():
        accuracy.validate_capture_entry(name, entry)  # 허용되지 않은 속성 값이면 여기서 실패한다
    accuracy.validate_unique_files(captures)
    low = config.thresholds()["ocr"]["minimum_confidence_for_auto_pattern"]
    info = versions()
    analyses, inputs = {}, []
    for name in sorted(captures):
        pages = accuracy.page_files(name, captures[name])  # 여러 장 판정 단위(R4-3)
        paths, states = [REAL / page["file"] for page in pages], [page["capture_state"] for page in pages]
        state = states if "pages" in captures[name] else states[0]
        first, second = analyse_files(paths, capture_states=states), analyse_files(paths, capture_states=states)
        hashes = [result_hash(first, list(info.values()), state), result_hash(second, list(info.values()), state)]
        analyses[name] = {"order": {view.id: view.index + 1 for view in first["blocks"]}, "titles": {view.index + 1: view.header_text for view in first["blocks"]}, "findings": first["findings"], "regions": first["regions"]}
        inputs.append({"capture": name, "sha256": "/".join(sha256(path) for path in paths), **({"pages": [page["file"] for page in pages]} if "pages" in captures[name] else {}), "split": captures[name]["split"], "dataset": accuracy.dataset_of(captures[name]), "device": captures[name]["device"],
                       "control": captures[name]["control"], "layout": captures[name]["layout"], "capture_state": state, "result_hash": hashes[0], "deterministic": hashes[0] == hashes[1]})
    rows = accuracy.judged_rows(captures, analyses, low)
    unlisted = accuracy.unlisted_findings(captures, analyses)
    mismatches = accuracy.block_mismatches(captures, analyses)
    missed = accuracy.missed_candidates(captures)
    holdout = sum(1 for entry in captures.values() if entry["split"] == "holdout")
    metrics = accuracy.build_metrics(rows, unlisted, mismatches, missed, holdout)
    # 규칙 ID 재분류 행(재검토 행과 따로)과, 판정이 기록됐지만 기본 확인필요라 지표에서 뺀 행(2026-11-24 결정 7)
    metrics["reclassified"] = accuracy.reclassified_rows(captures)
    metrics["default_review_excluded"] = accuracy.default_review_rows(captures, analyses)
    return {
        "definition_version": 1, "low_confidence_threshold": low, "versions": info,
        "inputs": {"judgments_yaml_sha256": sha256(JUDGMENTS), "captures": inputs},
        "determinism": {"checked": len(inputs), "identical": sum(1 for item in inputs if item["deterministic"])},
        "title_normalisation": accuracy.normalise_title.__doc__, "metrics": metrics,
    }


def _table(groups: dict, title: str, labels: dict | None = None, dev_note: bool = False) -> list[str]:
    lines = [f"| {title} | 판정 수 | 일치 | 실질 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |"]
    for key, c in groups.items():
        note = " ".join(part for part in ("표본 부족" if c["small_sample"] else "", accuracy.DEV_NOTE if dev_note and key == "dev" else "") if part)
        lines.append(f"| {(labels or {}).get(key, key)} | {c['total']} | {c['match']} | {c['substantive_match']} | {c['false_positive']} | {c['over_severity']} | {c['review_to_violation']} | {c['false_negative']} | {c['other']} | {c['deferred']} | {c['wrong_violation']} | {c['deferred_rate']:.4f} | {note} |")
    return lines


def render(report: dict) -> str:
    m, v = report["metrics"], report["versions"]
    out = ["# 정확도 지표 보고서 (R1)", ""]
    if m["notice"]:
        out += [f"> **{m['notice']}**", ""]
    out += ["판정 목록 안의 (캡처, 블록, 규칙) 쌍만 센다. 기대 판정은 검수 책임자가 정한 값이다. 도구 판정에 맞춰 고치지 않는다.", "",
           "## 버전", "", *(f"- {key}: {value}" for key, value in v.items()), f"- OCR 저신뢰 임계값(thresholds.yaml): {report['low_confidence_threshold']}", "",
           "## 입력", "", f"- judgments.yaml SHA-256: {report['inputs']['judgments_yaml_sha256']}", "",
           "| 캡처 | split | 구분 | device | control | layout | capture_state | 이미지 SHA-256 | result_hash | 재분석 동일 |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    out += [f"| {c['capture']} | {c['split']} | {accuracy.DATASET_LABELS[c['dataset']]} | {c['device']} | {c['control']} | {c['layout']} | {c['capture_state']} | {c['sha256']} | {c['result_hash']} | {'예' if c['deterministic'] else '아니오'} |" for c in report["inputs"]["captures"]]
    d = report["determinism"]
    out += ["", f"결정론 확인: 같은 캡처를 두 번 분석해 result_hash가 같은 것 {d['identical']}/{d['checked']}장.", "", "## 전체", ""]
    o = m["overall"]
    out += _table({"전체": o}, "구분")
    out += ["", f"- 잘못된 위반(오탐 중 도구 위반 + 과대 판정 + 확인필요→위반): {o['wrong_violation']}건", f"- 보류율(보류/판정 수): {o['deferred_rate']:.4f}", f"- 일치율(엄격): {o['match_rate']:.4f}",
            f"- 실질 일치율(적합과 해당없음을 같은 '문제 없음'으로 봄): {o['substantive_match_rate']:.4f} — 정답·도구 판정은 그대로이고 엄격 일치와 나란히 낸다(2026-12-12 사용자 결정 C)", "",
            "### 판정 상태 분포", "", "| 상태 | 검수 판정 | 도구 판정 |", "| --- | ---: | ---: |"]
    out += [f"| {LABELS[s]} | {o['states'][s]['expected']} | {o['states'][s]['tool']} |" for s in accuracy.STATUS_ORDER]
    out += _adjudication_section(m)
    out += _reclassified_section(m)
    out += ["", "## 일반화 지표(첫 측정, 고정 기록)", "", "새 회사 미사용 평가용을 아무것도 바꾸지 않은 엔진으로 처음 잰 값이다. 이 보고서의 회귀 세트 수치(일반화 지표 아님)와 합치지 않고 따로 고정 기록한다(덮어쓰지 않음).", "",
            *(f"- {name}: {summary} — `{path}`" for name, path, summary in GENERALIZATION_FIRST)]
    out += ["", "## split별", "", "평가용은 도구 오류 원인 분석·재검토·수정에 쓰였는지에 따라 둘로 나눈다(judgments.yaml 의 `analysed`). 쓰인 것은 회귀 세트이고 일반화 점수가 아니다. 미사용이 0건이면 0으로 둔다.", "", *_table(m["by_dataset"], "split", accuracy.DATASET_LABELS, dev_note=True), "", "## device별", "", *_table(m["by_device"], "device"), "", "## control별", "", *_table(m["by_control"], "control"), "", "## layout별", "", *_table(m["by_layout"], "layout"), "", "## 규칙별", "", *_table(m["by_rule"], "규칙"), "", "## 캡처별", "", *_table(m["by_capture"], "캡처"), "",
            "## 틀린 건 상세 (오탐·과대·확인필요→위반·미탐·기타 불일치)", ""]
    if not m["errors"]:
        out.append("틀린 건이 0건이라 표가 비어 있다.")
    else:
        out += ["OCR 의심 신호는 근거 영역 중 신뢰도가 저신뢰 임계값 미만인 것이 있는지를 뜻하며 확정 원인이 아니다. 확정은 검수자가 judgments.yaml 의 `ocr_cause` 로 기입한다.", "",
                "| 캡처 | 블록 | 규칙 | 검수 | 도구 | 분류 | OCR 의심 | 최저 신뢰도 | 근거 quote | ocr_cause(검수자) |", "| --- | ---: | --- | --- | --- | --- | --- | ---: | --- | --- |"]
        for r in m["errors"]:
            s = r["ocr_suspect"]
            quote = " / ".join(s["quotes"])[:80].replace("|", "\\|")
            flag = "예" if s["suspect"] else ("근거 없음" if not s["has_evidence"] else "아니오")
            lowest = s["min_confidence"] if s["min_confidence"] is not None else "-"
            out.append(f"| {r['capture']} | {r['block']} | {r['rule']} | {LABELS[r['expected']]} | {LABELS[r['got']]} | {CATEGORY_LABELS[r['category']]} | {flag} | {lowest} | {quote} | {r.get('ocr_cause', '미기입')} |")
    out += ["", "## 블록 불일치", "", "판정의 `title` 과 도구 블록 제목이 정규화 후 다르면 (캡처, 블록, 규칙)을 일치·오탐 등 분류에서 빼고 여기에 센다. 정규화 규칙: " + " ".join(report["title_normalisation"].split()), "",
            f"블록 불일치: {len(m['block_mismatches'])}건"]
    if m["block_mismatches"]:
        out += ["", "| 캡처 | 블록 | 규칙 | 판정의 제목 | 도구 블록 제목 |", "| --- | ---: | --- | --- | --- |"]
        out += [f"| {r['capture']} | {r['block']} | {r['rule']} | {r['judgment_title']} | {r['tool_title'] if r['tool_title'] is not None else '(도구에 이 블록 없음)'} |" for r in m["block_mismatches"]]
    out += ["", "## 미탐 후보 (검수자가 추가로 적은 '도구 목록에 없는 문제')", "", "일치율 분모에 넣지 않는다. 도구 목록 밖이라 확정 미탐이 아니라 후보로만 센다.", "", f"미탐 후보: {len(m['missed_candidates'])}건"]
    if m["missed_candidates"]:
        out += ["", "| 캡처 | split | 블록 | 규칙 | 검수 판정 | 메모 |", "| --- | --- | ---: | --- | --- | --- |"]
        out += [f"| {r['capture']} | {r['split']} | {r['block']} | {r['rule'] or '-'} | {LABELS[r['status']]} | {r['note'].replace('|', '/')} |" for r in m["missed_candidates"]]
    u = m["unlisted"]
    out += ["", "## 판정 목록 밖 지적", "", "도구가 낸 finding 중 judgments.yaml에 없는 (캡처, 블록, 규칙). 오탐으로 단정하지 않고 상태별 건수만 센다. 수동 확인 규칙·기본 확인필요는 판정표와 같은 기준으로 뺐다.", "",
            "| 상태 | 건수 |", "| --- | ---: |", *(f"| {LABELS[s]} | {u['counts'][s]} |" for s in accuracy.STATUS_ORDER), "",
            "| 캡처 | 블록 | 규칙 | 도구 판정 | 사유 |", "| --- | ---: | --- | --- | --- |"]
    out += [f"| {r['capture']} | {r['block']} | {r['rule']} | {LABELS[r['status']]} | {r['reason'].replace('|', '/').replace(chr(10), ' ')[:100]} |" for r in u["items"] if r["status"] in ("violation", "deficient", "needs_review")]
    return "\n".join(out) + "\n"


def _adjudication_section(m: dict) -> list[str]:
    """재검토 전·후 비교. 재검토(adjudicated: true)한 판정이 없으면 한 줄만 낸다."""
    b = m["before_adjudication"]
    out = ["", "## 재검토 전·후", "", "재검토 전은 처음 블라인드 판정(judgments.yaml 의 `blind_status`), 재검토 후는 첫 측정 뒤 검수자가 바꾼 판정(`adjudicated: true`)을 기대값으로 센 것이다.", "",
           f"재검토한 판정: {len(b['adjudicated'])}건"]
    if not b["adjudicated"]:
        return out
    out += ["", "| 구분 | 재검토 전 일치 | 재검토 전 잘못된 위반 | 재검토 전 일치율 | 재검토 후 일치 | 재검토 후 잘못된 위반 | 재검토 후 일치율 | 판정 수 |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for key in accuracy.DATASETS:
        before, after = b["by_dataset"][key], m["by_dataset"][key]
        if after["total"]:
            out.append(f"| {accuracy.DATASET_LABELS[key]} | {before['match']} | {before['wrong_violation']} | {before['match_rate']:.4f} | {after['match']} | {after['wrong_violation']} | {after['match_rate']:.4f} | {after['total']} |")
    out += ["", "판정 단위별(재검토한 판정이 있는 것만, 일치/판정 수):", "", "| 판정 단위 | 구분 | 재검토 전 | 재검토 후 |", "| --- | --- | ---: | ---: |"]
    out += [f"| {name} | {accuracy.DATASET_LABELS[c['dataset']]} | {c['before']['match']}/{c['before']['total']} | {c['after']['match']}/{c['after']['total']} |"
            for name, c in b.get("by_capture", {}).items()]
    out += ["", "| 캡처 | 블록 | 규칙 | 재검토 전 | 재검토 후 | 도구 |", "| --- | ---: | --- | --- | --- | --- |"]
    out += [f"| {r['capture']} | {r['block']} | {r['rule']} | {LABELS[r['blind_status']]} | {LABELS[r['status']]} | {LABELS[r['got']]} |" for r in b["adjudicated"]]
    return out


def _reclassified_section(m: dict) -> list[str]:
    """규칙 ID 재분류 행과 기본 확인필요 제외 행(2026-11-24 결정 7). 재검토(adjudicated) 행과 따로 센다."""
    reclassified, excluded = m.get("reclassified", []), m.get("default_review_excluded", [])
    out = ["", "## 규칙 ID 재분류·기본 확인필요 제외", "",
           "재분류는 규칙 ID가 바뀐 행이다(`reclassified_from`). 재분류만이면 재검토 건수에 넣지 않고, 재검토 후 재분류(2026-11-25 결정 7 수정)는 재검토 표와 이 표 양쪽에 나온다('재검토' 열). 제외는 판정이 기록됐지만 도구 사유가 기본 질의뿐이라 일치율 분모에서 뺀 행이다.", "",
           f"재분류 행: {len(reclassified)}건 · 기본 확인필요 제외 행: {len(excluded)}건"]
    if reclassified:
        out += ["", "| 캡처 | 블록 | 규칙 | 원래 규칙 | 판정 | 재검토 |", "| --- | ---: | --- | --- | --- | --- |"]
        out += [f"| {r['capture']} | {r['block']} | {r['rule']} | {r['reclassified_from']} | {LABELS[r['status']]} | "
                f"{(LABELS[r['blind_status']] + ' → ' + LABELS[r['status']]) if r.get('blind_status') else '-'} |" for r in reclassified]
    if excluded:
        out += ["", "| 캡처 | 블록 | 규칙 | 정답 | 제외 사유 |", "| --- | ---: | --- | --- | --- |"]
        out += [f"| {r['capture']} | {r['block']} | {r['rule']} | {LABELS[r['expected']]} | 도구 사유가 기본 질의(제공의 불가피성)뿐 |" for r in excluded]
    return out


def history_rows(report: dict, date: str) -> list[str]:
    """docs/metrics/history.md 형식의 표 줄. 판정이 있는 평가용 구분마다 한 줄. 재검토한 판정이 있는 구분은 재검토 전·후 두 줄."""
    v = report["versions"]
    short_ocr = "/".join(v["ocr_model_version"].split("/")[-2:])
    metrics = report["metrics"]
    adjudicated = {row["dataset"] for row in metrics.get("before_adjudication", {}).get("adjudicated", [])}
    out = []
    for key in ("holdout_analysed", "holdout_unused"):
        label = "회귀 세트(재검토·수정에 사용)" if key == "holdout_analysed" else "미사용"
        variants = [(metrics["before_adjudication"]["by_dataset"][key], f"{label}(재검토 전)"), (metrics["by_dataset"][key], f"{label}(재검토 후)")] if key in adjudicated else [(metrics["by_dataset"][key], label)]
        for c, name in variants:
            if not c["total"] and key != "holdout_unused":
                continue  # 미사용 평가용은 0장이어도 한 줄을 남긴다(새 평가용 수집 전까지 0)
            out.append(f"| {date} | {v['rule_version']} | {v['pattern_version']} | {v['threshold_version']} | {short_ocr} | {v['mapping_version']} | {name} | {c['total']} | {c['match']} | {c['false_positive']} | {c['over_severity']} | "
                       f"{c['review_to_violation']} | {c['false_negative']} | {c['other']} | {c['deferred']} | {c['wrong_violation']} | {c['match_rate']:.4f} | 실질 일치 {c['substantive_match']}/{c['total']}({c['substantive_match_rate']:.4f}) |")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", type=Path, default=ROOT / "docs" / "metrics")
    parser.add_argument("--history-row", action="store_true", help="평가용 history.md 표 줄을 출력한다(파일에는 쓰지 않음)")
    parser.add_argument("--date", default=None, help="--history-row 의 측정일(기본: 오늘). 보고서 파일에는 들어가지 않는다")
    args = parser.parse_args()
    report = measure()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "accuracy_report.json").write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n")
    (args.output_dir / "accuracy_report.md").write_text(render(report), encoding="utf-8", newline="\n")
    print(f"written: {args.output_dir.name}")
    if args.history_row:
        from datetime import date as _date
        print(chr(10).join(history_rows(report, args.date or _date.today().isoformat())))


if __name__ == "__main__":
    main()
