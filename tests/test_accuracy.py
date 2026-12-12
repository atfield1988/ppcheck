"""정확도 지표(R1): 분류·속성·블록 불일치·블라인드 import 단위 테스트(OCR 없음), 잘못된 위반 0건 게이트·블록 불일치 0건(실제 OCR)."""
from __future__ import annotations

import csv
import hashlib
import importlib.util
from pathlib import Path

import pytest
import yaml

from app import config
from app.services import accuracy
from app.services.offline import analyse_files

ROOT = Path(__file__).resolve().parent.parent
REAL = Path(__file__).resolve().parent / "fixtures" / "real"
JUDGMENTS = REAL / "judgments.yaml"
CAPTURES = (yaml.safe_load(JUDGMENTS.read_text(encoding="utf-8")) or {}).get("captures", {})
ATTRS_OK = {"split": "dev", "device": "web", "control": "none", "layout": "page"}


@pytest.mark.parametrize(
    ("expected", "got", "category", "wrong"),
    [
        ("conforming", "violation", "false_positive", True),
        ("not_applicable", "violation", "false_positive", True),
        ("conforming", "deficient", "false_positive", False),
        ("not_applicable", "deficient", "false_positive", False),
        ("deficient", "violation", "over_severity", True),
        ("needs_review", "violation", "review_to_violation", True),  # 검수 확인필요 / 도구 위반 = 잘못된 위반
        ("violation", "conforming", "false_negative", False),
        ("deficient", "not_applicable", "false_negative", False),
        ("violation", "needs_review", "deferred", False),
        ("conforming", "needs_review", "deferred", False),
        ("deficient", "deficient", "match", False),
        ("needs_review", "needs_review", "match", False),
        ("violation", "deficient", "other", False),  # 정의에 없는 조합은 오탐·미탐으로 섞지 않는다
        ("needs_review", "deficient", "other", False),
        ("needs_review", "conforming", "other", False),
        ("conforming", "not_applicable", "other", False),
    ],
)
def test_classify(expected, got, category, wrong):
    assert accuracy.classify(expected, got) == category
    assert accuracy.is_wrong_violation(expected, got) is wrong


def test_summary_counts_and_small_sample():
    rows = [{"category": c, "wrong_violation": w, "expected": e, "got": g} for c, w, e, g in [
        ("match", False, "deficient", "deficient"), ("false_positive", True, "conforming", "violation"), ("deferred", False, "violation", "needs_review"),
    ]]
    summary = accuracy.summarise(rows)
    assert (summary["total"], summary["match"], summary["false_positive"], summary["deferred"], summary["wrong_violation"]) == (3, 1, 1, 1, 1)
    assert summary["deferred_rate"] == 0.3333 and summary["small_sample"] is True
    assert accuracy.summarise([])["small_sample"] is False


def _analysis(findings, regions):
    return {"order": {"b0": 1}, "titles": {1: "[필수] 개인정보 수집·이용"}, "findings": findings, "regions": regions}


def test_judged_rows_unlisted_and_ocr_signal():
    finding = {"rule_id": "R-1", "status": "violation", "consent_block_id": "b0", "reason": "문제 문구", "title": "t",
               "evidence": [{"kind": "region", "region_id": "r0", "quote": "흐린글"}, {"kind": "search_area", "region_id": None, "quote": ""}]}
    other = {"rule_id": "R-2", "status": "deficient", "consent_block_id": "b0", "reason": "x", "title": "t2", "evidence": []}
    generic = {"rule_id": "R-3", "status": "needs_review", "consent_block_id": "b0", "reason": "화면 캡처만으로 판단할 수 없는 규칙", "reason_codes": ["manual"], "title": "t3", "evidence": []}
    analyses = {"a.png": _analysis([finding, other, generic], [{"id": "r0", "confidence": 0.4}])}
    captures = {"a.png": {**ATTRS_OK, "expect": [
        {"block": 1, "rule": "R-1", "status": "conforming"}, {"block": 1, "rule": "R-9", "status": "violation", "ocr_cause": True}]}}
    rows = accuracy.judged_rows(captures, analyses, 0.55)
    assert [(row["rule"], row["category"]) for row in rows] == [("R-1", "false_positive"), ("R-9", "false_negative")]
    assert rows[0]["ocr_suspect"] == {"suspect": True, "min_confidence": 0.4, "quotes": ["흐린글"], "has_evidence": True}
    assert rows[1]["ocr_suspect"]["has_evidence"] is False and rows[1]["ocr_cause"] is True
    unlisted = accuracy.unlisted_findings(captures, analyses)
    assert [(row["rule"], row["status"]) for row in unlisted] == [("R-2", "deficient")]  # 판정 목록 안·기본 확인필요는 제외
    metrics = accuracy.build_metrics(rows, unlisted)
    assert metrics["unlisted"]["counts"]["deficient"] == 1 and len(metrics["wrong_violations"]) == 1


def test_dataset_fields_and_holdout_frozen():
    """모든 캡처에 split·device·control·layout 이 허용된 값으로 있고, holdout 은 이미지 SHA-256이 기록된 값과 같아야 한다(고정)."""
    for name, entry in CAPTURES.items():
        accuracy.validate_capture_entry(name, entry)
        for item in entry.get("missed", []) or []:
            assert item["status"] in accuracy.MISSED_STATUSES and isinstance(item["block"], int), f"{name}: missed 항목 형식"
        if entry["split"] == "holdout":
            for page in accuracy.page_files(name, entry):  # 여러 장 판정 단위(R4-3)는 장마다
                digest = hashlib.sha256((REAL / page["file"]).read_bytes()).hexdigest()
                assert page["sha256"] == digest, f"{name}: holdout 캡처 {page['file']} 가 바뀌었거나 sha256이 없다(판정 후 고정)"
    accuracy.validate_unique_files(CAPTURES)


def test_attribute_value_sets_and_validation():
    assert (accuracy.DEVICES, accuracy.CONTROLS, accuracy.LAYOUTS) == (("web", "mobile", "paper"), ("checkbox", "toggle", "radio", "none"), ("page", "modal", "list"))
    good = {"split": "dev", "device": "mobile", "control": "toggle", "layout": "list"}
    accuracy.validate_capture_entry("a.png", good)
    for key, bad in [("device", "tablet"), ("control", "switch"), ("layout", "popup"), ("split", "test")]:
        with pytest.raises(ValueError):
            accuracy.validate_capture_entry("a.png", {**good, key: bad})  # 허용되지 않은 값은 실패
    for state in accuracy.CAPTURE_STATES:
        accuracy.validate_capture_entry("a.png", {**good, "capture_state": state})  # 선택 필드, 허용 값
    with pytest.raises(ValueError):
        accuracy.validate_capture_entry("a.png", {**good, "capture_state": "first"})
    assert accuracy.capture_state_of(good) == "unknown"
    with pytest.raises(ValueError):
        accuracy.validate_capture_entry("a.png", {**good, "kind": "web"})  # 옛 kind 키는 실패
    with pytest.raises(ValueError):
        accuracy.validate_capture_entry("a.png", {"split": "dev", "device": "web", "control": "none"})  # layout 누락


def test_analysed_field_holdout_only_and_dataset_split():
    holdout = {**ATTRS_OK, "split": "holdout"}
    accuracy.validate_capture_entry("a.png", {**holdout, "analysed": True})
    for bad in (False, "yes", None):
        with pytest.raises(ValueError):
            accuracy.validate_capture_entry("a.png", {**holdout, "analysed": bad})
    with pytest.raises(ValueError):
        accuracy.validate_capture_entry("a.png", {**ATTRS_OK, "analysed": True})  # dev 에는 쓸 수 없다
    assert [accuracy.dataset_of(e) for e in (ATTRS_OK, holdout, {**holdout, "analysed": True})] == ["dev", "holdout_unused", "holdout_analysed"]
    rows = [{"capture": "a", "split": "holdout", "dataset": "holdout_analysed", "category": "match", "wrong_violation": False, "expected": "deficient", "got": "deficient", "device": "paper", "control": "none", "layout": "page", "rule": "R", "block": 1}]
    by_dataset = accuracy.build_metrics(rows, [], holdout_captures=1)["by_dataset"]
    assert list(by_dataset) == ["dev", "holdout_analysed", "holdout_unused"]
    assert (by_dataset["holdout_analysed"]["total"], by_dataset["holdout_unused"]["total"], by_dataset["dev"]["total"]) == (1, 0, 0)


def test_dev_only_notice_and_wrong_violation_in_metrics():
    rows = [{"capture": "a", "split": "dev", "device": "web", "control": "none", "layout": "page", "block": 1, "rule": "R", "title": "", "expected": e, "got": g,
             "category": accuracy.classify(e, g), "wrong_violation": accuracy.is_wrong_violation(e, g), "reason": ""}
            for e, g in [("needs_review", "violation"), ("deficient", "violation"), ("conforming", "deficient"), ("needs_review", "needs_review")]]
    dev_only = accuracy.build_metrics(rows, [], holdout_captures=0)
    assert dev_only["notice"] == accuracy.DEV_ONLY_NOTICE and "평가용 측정 전" in dev_only["notice"]
    assert dev_only["overall"]["wrong_violation"] == 2 and dev_only["overall"]["review_to_violation"] == 1 and dev_only["overall"]["other"] == 0
    assert accuracy.build_metrics(rows, [], holdout_captures=1)["notice"] == ""
    assert set(dev_only) >= {"by_device", "by_control", "by_layout"} and "by_kind" not in dev_only


def test_normalise_title_reuses_header_normalisation():
    same = [("[필수] 개인정보의 수집·이용에 관한 사항", "필수기인정보의수집·이용에관한사항"),
            ("개인정보의 수집항목·처리목적·보유 및 이용기간", "개인정보의수집항목,처리목적,보유및 이용기간"),
            ("수집ㆍ이용 특의", "수집·이용 동의"), ("개인정보 수집、이용", "개인정보 수집‧이용")]
    for a, b in same:
        assert accuracy.normalise_title(a) == accuracy.normalise_title(b), (a, b)
    assert accuracy.normalise_title("개인정보의 수집·이용") != accuracy.normalise_title("개인정보의 제3자 제공")


def test_block_mismatch_is_separate_from_classification():
    assert accuracy.normalise_title("[필수] 개인정보의 수집·이용") == accuracy.normalise_title("［필수］개인정보의수집·이용")
    assert accuracy.normalise_title("(선택)  마케팅") == accuracy.normalise_title("선택 마케팅")
    assert accuracy.normalise_title("개인정보 수집") != accuracy.normalise_title("개인정보 제공")
    finding = {"rule_id": "R-1", "status": "violation", "consent_block_id": "b0", "reason": "", "title": "t", "evidence": []}
    analyses = {"a.png": {"order": {"b0": 1}, "titles": {1: "[필수] 마케팅 활용"}, "findings": [finding], "regions": []}}
    captures = {"a.png": {**ATTRS_OK, "expect": [
        {"block": 1, "title": "[필수] 개인정보 수집·이용", "rule": "R-1", "status": "conforming"},  # 제목이 다름 -> 분류에서 제외
        {"block": 1, "title": "필수 마케팅활용", "rule": "R-2", "status": "conforming"},  # 정규화 후 같음 -> 분류
        {"block": 2, "title": "없는 블록", "rule": "R-1", "status": "conforming"}]}}
    assert [(row["block"], row["rule"]) for row in accuracy.judged_rows(captures, analyses, 0.55)] == [(1, "R-2")]
    mismatches = accuracy.block_mismatches(captures, analyses)
    assert [(row["block"], row["rule"], row["tool_title"]) for row in mismatches] == [(1, "R-1", "[필수] 마케팅 활용"), (2, "R-1", None)]


def _load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sheet(path, header, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


BLIND_HEADER = ["구분", "파일", "블록", "블록 제목", "규칙", "규칙명", "검수 판정", "메모"]
ATTR_ARGS = ["--split", "holdout", "--device", "mobile", "--control", "toggle", "--layout", "page"]


def _importer(tmp_path, monkeypatch):
    importer = _load_script("import_review_sheet")
    monkeypatch.setattr(importer, "REAL", tmp_path)
    monkeypatch.setattr(importer, "JUDGMENTS", tmp_path / "judgments.yaml")
    return importer


def test_blind_import_rejects_blank_and_stores_missed(tmp_path, monkeypatch):
    importer = _importer(tmp_path, monkeypatch)
    judgments = tmp_path / "judgments.yaml"
    blank = tmp_path / "blank.csv"
    _sheet(blank, BLIND_HEADER, [["판정", "n.png", "1", "[필수] 수집", "CMN-01-01", "x", "미흡", ""], ["판정", "n.png", "1", "[필수] 수집", "CMN-03-01", "y", "", ""]])
    with pytest.raises(SystemExit) as error:
        importer.main([str(blank), *ATTR_ARGS])
    assert "3행" in str(error.value) and "CMN-03-01" in str(error.value)  # 빈 판정 행 번호(머리글이 1행)
    assert not judgments.exists()
    sheet = tmp_path / "ok.csv"
    _sheet(sheet, BLIND_HEADER, [
        ["판정", "n.png", "1", "[필수] 수집", "CMN-01-01", "x", "미흡", "메모1"], ["판정", "n.png", "1", "[필수] 수집", "CMN-03-01", "y", "적합", ""],
        ["추가", "n.png", "", "", "", "", "", ""],  # 빈 추가 행은 무시
        ["추가", "n.png", "2", "", "CMN-05-03", "", "위반", "도구가 못 본 마케팅"], ["추가", "n.png", "1", "", "", "", "확인필요", "규칙 모름"]])
    importer.main([str(sheet), *ATTR_ARGS])
    entry = yaml.safe_load(judgments.read_text(encoding="utf-8"))["captures"]["n.png"]
    assert (entry["split"], entry["device"], entry["control"], entry["layout"]) == ("holdout", "mobile", "toggle", "page")
    assert [(item["rule"], item["status"]) for item in entry["expect"]] == [("CMN-01-01", "deficient"), ("CMN-03-01", "conforming")]
    assert "tool_said" not in entry["expect"][0]
    assert entry["missed"] == [{"block": 1, "status": "needs_review", "note": "규칙 모름"}, {"block": 2, "status": "violation", "rule": "CMN-05-03", "note": "도구가 못 본 마케팅"}]
    rows = accuracy.missed_candidates({"n.png": entry})
    assert len(rows) == 2 and accuracy.build_metrics([], [], missed=rows)["missed_candidates"] == rows
    assert accuracy.build_metrics([], [], missed=rows)["overall"]["total"] == 0  # 미탐 후보는 일치율 분모에 들어가지 않는다
    other = tmp_path / "new.csv"
    _sheet(other, BLIND_HEADER, [["판정", "other.png", "1", "t", "R", "r", "적합", ""]])
    with pytest.raises(SystemExit):
        importer.main([str(other), "--split", "dev"])  # 새 캡처인데 device·control·layout 이 없으면 실패


def test_import_preserves_existing_attributes_and_rejects_bad_values(tmp_path, monkeypatch):
    importer = _importer(tmp_path, monkeypatch)
    judgments = tmp_path / "judgments.yaml"
    judgments.write_text(yaml.safe_dump({"captures": {"a.png": {**ATTRS_OK, "layout": "modal", "expect": []}}}), encoding="utf-8")
    sheet = tmp_path / "s.csv"
    _sheet(sheet, ["파일", "블록", "블록 제목", "규칙", "규칙명", "도구 판정", "사유", "검수 판정", "메모"], [["a.png", "1", "t", "R-1", "n", "위반", "", "", ""]])
    importer.main([str(sheet), "--split", "holdout", "--device", "paper", "--control", "radio", "--layout", "list"])  # 기존 캡처의 속성은 바꾸지 않는다
    entry = yaml.safe_load(judgments.read_text(encoding="utf-8"))["captures"]["a.png"]
    assert (entry["split"], entry["device"], entry["control"], entry["layout"]) == ("dev", "web", "none", "modal") and entry["expect"][0]["status"] == "violation"
    with pytest.raises(SystemExit):
        importer.main([str(sheet), "--device", "tablet"])  # 허용되지 않은 값(argparse)
    judgments.write_text(yaml.safe_dump({"captures": {"a.png": {"split": "dev", "kind": "web", "expect": []}}}), encoding="utf-8")
    with pytest.raises(SystemExit):
        importer.main([str(sheet)])  # 옛 kind 키가 남은 판정 파일은 가져오기가 실패한다


def _analyse_all():
    analyses = {}
    for name in sorted(CAPTURES):
        pages = accuracy.page_files(name, CAPTURES[name])
        result = analyse_files([REAL / page["file"] for page in pages], capture_states=[page["capture_state"] for page in pages])
        analyses[name] = {"order": {view.id: view.index + 1 for view in result["blocks"]}, "titles": {view.index + 1: view.header_text for view in result["blocks"]},
                          "findings": result["findings"], "regions": result["regions"]}
    return analyses


@pytest.mark.ocr
def test_no_wrong_violations_in_judged_list():
    """게이트: 판정 목록 안의 잘못된 위반(오탐 중 도구 위반 + 과대 판정 + 확인필요→위반)은 0건이어야 한다. 목록 밖 지적은 실패 조건이 아니다."""
    rows = accuracy.judged_rows(CAPTURES, _analyse_all(), config.thresholds()["ocr"]["minimum_confidence_for_auto_pattern"])
    wrong = [f"{row['capture']} 블록 {row['block']} {row['rule']}: 검수 {row['expected']} / 도구 {row['got']}" for row in rows if row["wrong_violation"]]
    assert not wrong, f"잘못된 위반 {len(wrong)}건\n" + "\n".join(wrong)


@pytest.mark.ocr
def test_no_block_title_mismatch():
    """판정의 블록 제목과 도구 블록 제목이 다르면(블록 번호가 어긋난 것) 실패한다. 판정을 고치지 말고 원인을 보고한다."""
    bad = [f"{row['capture']} 블록 {row['block']} {row['rule']}: 판정 제목 '{row['judgment_title']}' / 도구 제목 '{row['tool_title']}'"
           for row in accuracy.block_mismatches(CAPTURES, _analyse_all())]
    assert not bad, f"블록 불일치 {len(bad)}건\n" + "\n".join(bad)


def _adjudication_rows():
    base = {"capture": "h.png", "split": "holdout", "dataset": "holdout_unused", "device": "web", "control": "none", "layout": "page", "block": 1, "title": "", "reason": ""}
    rows = [
        {**base, "rule": "R-1", "expected": "deficient", "got": "deficient", "adjudicated": True, "blind_expected": "conforming"},  # 재검토로 일치가 됨
        {**base, "rule": "R-2", "expected": "conforming", "got": "conforming", "adjudicated": False},
        {**base, "rule": "R-3", "expected": "conforming", "got": "violation", "adjudicated": True, "blind_expected": "violation"},  # 재검토로 잘못된 위반이 생김
    ]
    for row in rows:
        row["category"] = accuracy.classify(row["expected"], row["got"])
        row["wrong_violation"] = accuracy.is_wrong_violation(row["expected"], row["got"])
    return rows


def test_before_adjudication_reclassifies_only_adjudicated_rows():
    before = {row["rule"]: row for row in accuracy.before_adjudication(_adjudication_rows())}
    assert before["R-1"]["expected"] == "conforming" and before["R-1"]["category"] == "false_positive"
    assert before["R-2"]["category"] == "match"
    assert before["R-3"]["category"] == "match" and not before["R-3"]["wrong_violation"]


def test_metrics_keep_before_and_after_adjudication():
    metrics = accuracy.build_metrics(_adjudication_rows(), [], holdout_captures=1)
    after, before = metrics["by_dataset"]["holdout_unused"], metrics["before_adjudication"]["by_dataset"]["holdout_unused"]
    assert (after["match"], after["wrong_violation"]) == (2, 1) and (before["match"], before["wrong_violation"]) == (2, 0)
    assert [(r["rule"], r["blind_status"], r["status"]) for r in metrics["before_adjudication"]["adjudicated"]] == [("R-1", "conforming", "deficient"), ("R-3", "violation", "conforming")]
    unit = metrics["before_adjudication"]["by_capture"]["h.png"]  # 판정 단위별 전·후(예: 6/7 → 7/7)
    assert (unit["dataset"], unit["before"]["match"], unit["after"]["match"], unit["after"]["total"]) == ("holdout_unused", 2, 2, 3)


@pytest.mark.parametrize("item, message", [
    ({"block": 1, "rule": "R", "status": "deficient", "adjudicated": True}, "blind_status"),
    ({"block": 1, "rule": "R", "status": "deficient", "adjudicated": True, "blind_status": "deficient"}, "같다"),
    ({"block": 1, "rule": "R", "status": "deficient", "adjudicated": "yes", "blind_status": "conforming"}, "true 만"),
    ({"block": 1, "rule": "R", "status": "deficient", "blind_status": "conforming"}, "함께만"),
])
def test_adjudication_validation(item, message):
    entry = {"split": "holdout", "device": "web", "control": "none", "layout": "page", "expect": [item]}
    with pytest.raises(ValueError, match=message):
        accuracy.validate_capture_entry("h.png", entry)
    accuracy.validate_capture_entry("ok.png", {**entry, "expect": [{"block": 1, "rule": "R", "status": "deficient", "adjudicated": True, "blind_status": "conforming"}]})


def test_history_rows_split_before_and_after_adjudication():
    spec = importlib.util.spec_from_file_location("measure_accuracy", ROOT / "scripts" / "measure_accuracy.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    report = {"versions": {"rule_version": "r", "pattern_version": "p", "threshold_version": "t", "ocr_model_version": "a/b/c", "mapping_version": "m"},
              "metrics": accuracy.build_metrics(_adjudication_rows(), [], holdout_captures=1)}
    rows = module.history_rows(report, "2026-01-01")
    assert len(rows) == 2 and "미사용(재검토 전)" in rows[0] and "미사용(재검토 후)" in rows[1]
    section = "\n".join(module._adjudication_section(report["metrics"]))
    assert "## 재검토 전·후" in section and "| h.png | 평가용(미사용) | 2/3 | 2/3 |" in section


# SUBSTANTIVE-MATCH(2026-12-12 사용자 결정 C): 정답·도구 출력은 그대로 두고, 적합과 해당없음을 같은 '문제 없음'으로 보는 실질 일치를
# 엄격 일치와 나란히 낸다. 엄격 일치·분류(classify)는 바꾸지 않는다. 확인필요·미흡·위반은 실질 일치에서도 서로 다르다.
@pytest.mark.parametrize(("expected", "got", "strict", "substantive"), [
    ("conforming", "not_applicable", False, True),
    ("not_applicable", "conforming", False, True),
    ("conforming", "conforming", True, True),
    ("deficient", "deficient", True, True),
    ("needs_review", "conforming", False, False),
    ("not_applicable", "needs_review", False, False),
    ("violation", "deficient", False, False),
    ("conforming", "deficient", False, False),
])
def test_SUBSTANTIVE_MATCH_counts_good_pair_as_match(expected, got, strict, substantive):
    rows = [{"category": accuracy.classify(expected, got), "wrong_violation": accuracy.is_wrong_violation(expected, got), "expected": expected, "got": got}]
    summary = accuracy.summarise(rows)
    assert summary["match"] == int(strict)
    assert summary["substantive_match"] == int(substantive)
    assert summary["substantive_match_rate"] == float(substantive)


def test_SUBSTANTIVE_MATCH_shown_beside_strict_in_report_and_history():
    spec = importlib.util.spec_from_file_location("measure_accuracy", ROOT / "scripts" / "measure_accuracy.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows = [{"capture": "h.png", "split": "holdout", "dataset": "holdout_unused", "device": "web", "control": "none", "layout": "page", "block": 1, "rule": rule,
             "expected": expected, "got": got, "category": accuracy.classify(expected, got), "wrong_violation": False, "adjudicated": False}
            for rule, expected, got in [("R1", "conforming", "not_applicable"), ("R2", "deficient", "deficient"), ("R3", "needs_review", "conforming")]]
    metrics = accuracy.build_metrics(rows, [], holdout_captures=1)
    assert (metrics["overall"]["match"], metrics["overall"]["substantive_match"]) == (1, 2)
    table = "\n".join(module._table({"전체": metrics["overall"]}, "구분"))
    assert "| 일치 | 실질 일치 |" in table and "| 3 | 1 | 2 |" in table
    report = {"versions": {"rule_version": "r", "pattern_version": "p", "threshold_version": "t", "ocr_model_version": "a/b/c", "mapping_version": "m"}, "metrics": metrics}
    assert "실질 일치 2/3(0.6667)" in module.history_rows(report, "2026-01-01")[0]
