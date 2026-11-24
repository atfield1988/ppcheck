"""여러 장 판정 단위(R4-3, 2026-11-24 사용자 지시 · system-architect 검토).

원리(유형 ID bundle_*): 동의 블록 하나가 여러 장에 나뉜 화면은 judgments.yaml 항목 하나에 `pages: [{file, sha256, capture_state}, …]`로
적고(키는 묶음 이름, 이미지 확장자 아님), 판정 도구는 장 목록(accuracy.page_files)을 yaml 순서대로 이어 분석한다(offline.analyse_files —
API 의 stitch_images 와 같은 뜻, 목록·상세처럼 서로 다른 화면은 묶지 않는다). 기존 1장 항목은 그대로다(pages 없음 = 키 파일 1장).
- bundle_validate_*: pages 는 2장 이상, 키는 이미지 확장자가 아님, pages 가 있으면 최상위 sha256·capture_state 금지, 평가용은 장마다 sha256,
  한 파일은 한 항목에만(개발용·평가용 누수 방지)
- bundle_coords_*: 두 장에 걸친 블록이 한 블록이고, 둘째 장 근거가 page_index=1·둘째 장 파일·원본 좌표(장 높이 안)로 역추적되며
  vy = 원본 y + virtual_offset
- bundle_capture_state_*: 장마다 capture_state 가 다르면 체크된 컨트롤이 있는 장의 값이 CMN-05-02 에 쓰인다
- bundle_determinism: 같은 입력은 같은 해시, 장 순서를 바꾸면 다른 해시
- bundle_tools_*: 판정표 가져오기가 pages 를 지우지 않고, 스냅샷 비교가 묶음 스냅샷(<묶음>.json)을 읽는다
문구·회사명은 원래 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
import yaml

from app.services import accuracy, offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen

ROOT = Path(__file__).resolve().parent.parent


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---- bundle_validate --------------------------------------------------------------------------------------------
BASE = {"split": "dev", "device": "mobile", "control": "none", "layout": "modal", "expect": []}
PAGES = [{"file": "x_1.png"}, {"file": "x_2.png", "capture_state": "initial"}]


def test_bundle_page_files_and_states():
    assert accuracy.page_files("a.png", {**BASE, "capture_state": "initial"}) == [{"file": "a.png", "sha256": None, "capture_state": "initial"}]
    bundle = {**BASE, "pages": PAGES}
    assert [page["file"] for page in accuracy.page_files("x_bundle", bundle)] == ["x_1.png", "x_2.png"]  # yaml 순서 그대로
    assert accuracy.capture_states_of("x_bundle", bundle) == ["unknown", "initial"]
    accuracy.validate_capture_entry("x_bundle", bundle)


@pytest.mark.parametrize("name, entry, message", [
    ("x_bundle", {**BASE, "pages": PAGES[:1]}, "2장"),
    ("x_bundle.png", {**BASE, "pages": PAGES}, "확장자"),
    ("x_bundle", {**BASE, "pages": PAGES, "sha256": "0" * 64}, "최상위"),
    ("x_bundle", {**BASE, "pages": PAGES, "capture_state": "initial"}, "최상위"),
    ("x_bundle", {**BASE, "split": "holdout", "pages": PAGES}, "sha256"),
    ("x_bundle", {**BASE, "pages": [{"file": "x_1.png"}, {"file": "x_2.png", "capture_state": "later"}]}, "capture_state"),
    ("x_bundle", {**BASE, "pages": [{"file": "x_1.png"}, {"file": "x_1.png"}]}, "같은 파일"),
])
def test_bundle_validate_rejects(name, entry, message):
    with pytest.raises(ValueError, match=message):
        accuracy.validate_capture_entry(name, entry)


def test_bundle_validate_unique_files_across_entries():
    captures = {"x_1.png": {**BASE}, "x_bundle": {**BASE, "pages": PAGES}}
    with pytest.raises(ValueError, match="x_1.png"):
        accuracy.validate_unique_files(captures)
    accuracy.validate_unique_files({"y.png": {**BASE}, "x_bundle": {**BASE, "pages": PAGES}})


# ---- 합성 두 장 ---------------------------------------------------------------------------------------------------
def two_pages() -> tuple[Screen, Screen]:
    first = Screen(height=520)
    first.text("[선택] 개인정보 제3자 제공 동의", size=30, bold=True)
    first.text("제공받는 자: 새솔여행 주식회사(02-555-0101)")
    first.text("제공 목적: 패키지 여행 예약 확인")
    first.text("제공 항목: 성명, 휴대전화번호")
    second = Screen(height=520)
    second.y = 30
    second.text("제공받는 자의 보유·이용 기간: 여행 종료 후 6개월")
    second.text("동의를 거부할 권리가 있으며, 거부하시면 여행 예약 안내를 받으실 수 없습니다.")
    second.labelled_checkbox("checked", "위 제3자 제공에 동의합니다")
    return first, second


class ByImage(FakeOcrProvider):
    def __init__(self, screens) -> None:
        known = {hashlib.sha256(screen.array().tobytes()).hexdigest(): [OcrLine(text, bbox, 0.99) for text, bbox in screen.lines] for screen in screens}
        super().__init__(lambda image: known[hashlib.sha256(np.ascontiguousarray(image[:, :, ::-1]).tobytes()).hexdigest()])


def run(tmp_path, monkeypatch, screens, names, states=None):
    paths = []
    for screen, name in zip(screens, names):
        path = tmp_path / name
        screen.image.save(path)
        paths.append(path)
    monkeypatch.setattr(offline, "get_provider", lambda: ByImage(screens))
    return offline.analyse_files(paths, capture_states=states)


def test_bundle_coords_second_page_traceable(tmp_path, monkeypatch):
    first, second = two_pages()
    result = run(tmp_path, monkeypatch, [first, second], ["bundle_1.png", "bundle_2.png"])
    units = [view for view in result["blocks"] if not view.merged_into and not view.skip_reason]
    assert len(units) == 1  # 두 장에 걸친 동의 블록 하나
    second_rows = [region for region in result["regions"] if region["page_index"] == 1]
    assert second_rows and all(region["asset_id"] == "bundle_2.png" for region in second_rows)
    height = second.image.height
    offset = first.image.height
    for region in second_rows:
        assert 0 <= region["bbox"][1] < height  # 원본(둘째 장) 좌표
        assert region["vy1"] == pytest.approx(region["bbox"][1] + offset, abs=0.11)
    retention = next(region for region in second_rows if region["text"].startswith("제공받는 자의 보유"))
    evidence = [item for finding in result["findings"] for item in finding.get("evidence", []) if item.get("region_id") == retention["id"]]
    assert evidence and all(item["page_index"] == 1 and item["asset_id"] == "bundle_2.png" and item["bbox"] == retention["bbox"] for item in evidence)


def test_bundle_capture_state_per_page(tmp_path, monkeypatch):
    first, second = two_pages()
    statuses = []
    for states in (["initial", "unknown"], ["unknown", "initial"]):
        result = run(tmp_path, monkeypatch, [first, second], ["bundle_1.png", "bundle_2.png"], states)
        statuses.append(sorted({finding["status"] for finding in result["findings"] if finding["rule_id"] == "CMN-05-02"}))
    # 체크된 컨트롤은 둘째 장에 있다: 둘째 장이 최초 진입일 때만 위반
    assert statuses[0] == ["needs_review"] and statuses[1] == ["violation"], statuses


def test_bundle_determinism(tmp_path, monkeypatch):
    measure = _load("measure_accuracy")
    first, second = two_pages()
    a = run(tmp_path, monkeypatch, [first, second], ["bundle_1.png", "bundle_2.png"])
    b = run(tmp_path, monkeypatch, [first, second], ["bundle_1.png", "bundle_2.png"])
    c = run(tmp_path, monkeypatch, [second, first], ["bundle_2.png", "bundle_1.png"])
    states = ["unknown", "unknown"]
    assert measure.result_hash(a, ["v"], states) == measure.result_hash(b, ["v"], states)
    assert measure.result_hash(a, ["v"], states) != measure.result_hash(c, ["v"], states)
    assert measure.result_hash(a, ["v"], "unknown") != measure.result_hash(a, ["v"], states)  # 1장 항목은 문자열(기존 해시 유지), 묶음은 목록


# ---- bundle_tools ---------------------------------------------------------------------------------------------------
def test_bundle_tools_import_keeps_pages(tmp_path, monkeypatch):
    importer = _load("import_review_sheet")
    judgments = tmp_path / "judgments.yaml"
    judgments.write_text(yaml.safe_dump({"captures": {"x_bundle": {**BASE, "pages": PAGES, "expect": []}}}, allow_unicode=True), encoding="utf-8")
    monkeypatch.setattr(importer, "JUDGMENTS", judgments)
    monkeypatch.setattr(importer, "REAL", tmp_path)
    sheet = tmp_path / "sheet.csv"
    sheet.write_text("구분,파일,capture_state,블록,블록 제목,규칙,규칙명,검수 판정,메모\n판정,x_bundle,unknown/initial,1,[선택] 제공 동의,C3-01,t,적합,\n", encoding="utf-8-sig")
    importer.main([str(sheet), "--images", str(tmp_path)])
    entry = yaml.safe_load(judgments.read_text(encoding="utf-8"))["captures"]["x_bundle"]
    assert [page["file"] for page in entry["pages"]] == ["x_1.png", "x_2.png"]
    assert accuracy.capture_states_of("x_bundle", entry) == ["unknown", "initial"]
    assert entry["expect"] == [{"block": 1, "title": "[선택] 제공 동의", "rule": "C3-01", "status": "conforming"}]


def test_bundle_tools_diff_reads_bundle_snapshot(tmp_path):
    differ = _load("diff_snapshots")
    (tmp_path / "x_bundle.json").write_text(json.dumps({"blocks": [], "findings": []}), encoding="utf-8")
    (tmp_path / "a.png.json").write_text(json.dumps({"blocks": [], "findings": []}), encoding="utf-8")
    assert sorted(differ.load_snapshots(tmp_path)) == ["a.png", "x_bundle"]


def test_bundle_tools_blind_sheet(tmp_path, monkeypatch):
    """review_sheet --blind --bundle: 장들을 이어 한 판정 단위로 행을 만들고 '파일' 칸에 묶음 이름, capture_state 칸에 장별 값을 '/'로 적는다."""
    import csv
    sheet_module = _load("review_sheet")
    first, second = two_pages()
    paths = []
    for screen, name in ((first, "bundle_1.png"), (second, "bundle_2.png")):
        screen.image.save(tmp_path / name)
        paths.append(tmp_path / name)
    monkeypatch.setattr(offline, "get_provider", lambda: ByImage([first, second]))
    monkeypatch.setattr(sheet_module, "JUDGMENTS", tmp_path / "none.yaml")
    out = tmp_path / "blind.csv"
    sheet_module.write_blind(paths, out, None, ["x_bundle=bundle_1.png,bundle_2.png"])
    rows = list(csv.DictReader(out.open(encoding="utf-8-sig")))
    judged = [row for row in rows if row["구분"] == "판정"]
    assert judged and {row["파일"] for row in rows} == {"x_bundle"} and {row["capture_state"] for row in rows} == {"unknown/unknown"}
    assert {row["블록"] for row in judged} == {"1"}  # 두 장에 걸친 블록 하나
    assert "검수 판정" in rows[0] and "도구 판정" not in rows[0]


def test_bundle_tools_import_new_holdout_bundle(tmp_path, monkeypatch):
    """새 평가용 묶음 가져오기: 장마다 sha256 을 채운 뒤 검사한다(채우기 전에 검사하면 '장마다 sha256 필요'로 실패하던 순서 버그, 2026-11-24 실측)."""
    importer = _load("import_review_sheet")
    real, images = tmp_path / "real", tmp_path / "images"
    real.mkdir()
    images.mkdir()
    first, second = two_pages()
    first.image.save(images / "x_1.png")
    second.image.save(images / "x_2.png")
    judgments = real / "judgments.yaml"
    judgments.write_text(yaml.safe_dump({"captures": {}}), encoding="utf-8")
    monkeypatch.setattr(importer, "JUDGMENTS", judgments)
    monkeypatch.setattr(importer, "REAL", real)
    sheet = tmp_path / "sheet.csv"
    sheet.write_text("구분,파일,capture_state,블록,블록 제목,규칙,규칙명,검수 판정,메모\n판정,x_bundle,unknown/unknown,1,[선택] 제공 동의,C3-01,t,적합,\n"
                     "추가,x_bundle,unknown/unknown,1,,,,확인필요,캡처 밖\n", encoding="utf-8-sig")
    importer.main([str(sheet), "--images", str(images), "--split", "holdout", "--device", "mobile", "--control", "none", "--layout", "modal",
                   "--bundle", "x_bundle=x_1.png,x_2.png"])
    entry = yaml.safe_load(judgments.read_text(encoding="utf-8"))["captures"]["x_bundle"]
    assert [page["file"] for page in entry["pages"]] == ["x_1.png", "x_2.png"]
    assert all(page["sha256"] == hashlib.sha256((real / page["file"]).read_bytes()).hexdigest() for page in entry["pages"])
    assert "sha256" not in entry and "capture_state" not in entry and entry["missed"] == [{"block": 1, "status": "needs_review", "note": "캡처 밖"}]
