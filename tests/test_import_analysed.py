"""import_review_sheet.py --analysed(OCR 없음): 판정표에 나온 평가용 캡처에 analysed: true 를 넣고, 개발용에는 거부한다."""
from __future__ import annotations

import csv
import importlib.util
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
HEADER = ["구분", "파일", "capture_state", "블록", "블록 제목", "규칙", "규칙명", "검수 판정", "메모"]  # 블라인드 판정표


def _load():
    spec = importlib.util.spec_from_file_location("import_review_sheet", ROOT / "scripts" / "import_review_sheet.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def importer(tmp_path, monkeypatch):
    module = _load()
    monkeypatch.setattr(module, "REAL", tmp_path)
    monkeypatch.setattr(module, "JUDGMENTS", tmp_path / "judgments.yaml")
    return module


def _sheet(path, names):
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(HEADER)
        for name in names:
            writer.writerow(["판정", name, "unknown", "1", "t", "C5-02", "n", "미흡", ""])


def _captures(tmp_path):
    return yaml.safe_load((tmp_path / "judgments.yaml").read_text(encoding="utf-8"))["captures"]


def _args(sheet, tmp_path, split, *extra):
    return [str(sheet), "--images", str(tmp_path / "none"), "--split", split, "--device", "mobile", "--control", "none", "--layout", "modal", *extra]


def test_analysed_option_marks_holdout_capture(importer, tmp_path):
    sheet = tmp_path / "s.csv"
    _sheet(sheet, ["h.png"])
    importer.main(_args(sheet, tmp_path, "holdout", "--analysed"))
    entry = _captures(tmp_path)["h.png"]
    assert entry["split"] == "holdout" and entry["analysed"] is True
    assert list(entry).index("analysed") < list(entry).index("expect")  # ENTRY_KEYS 순서대로 기록


def test_without_option_analysed_is_not_written(importer, tmp_path):
    sheet = tmp_path / "s.csv"
    _sheet(sheet, ["h.png"])
    importer.main(_args(sheet, tmp_path, "holdout"))
    assert "analysed" not in _captures(tmp_path)["h.png"]


def test_analysed_option_only_touches_captures_in_sheet(importer, tmp_path):
    first, second = tmp_path / "a.csv", tmp_path / "b.csv"
    _sheet(first, ["other.png"])
    importer.main(_args(first, tmp_path, "holdout"))
    _sheet(second, ["h.png"])
    importer.main(_args(second, tmp_path, "holdout", "--analysed"))
    captures = _captures(tmp_path)
    assert captures["h.png"]["analysed"] is True
    assert "analysed" not in captures["other.png"]


def test_analysed_option_rejects_dev_capture(importer, tmp_path):
    sheet = tmp_path / "s.csv"
    _sheet(sheet, ["d.png"])
    with pytest.raises(SystemExit, match="holdout"):
        importer.main(_args(sheet, tmp_path, "dev", "--analysed"))
    assert not (tmp_path / "judgments.yaml").exists()  # 실패하면 기록하지 않는다


def test_reimport_keeps_adjudicated_judgment(importer, tmp_path, capsys):
    sheet = tmp_path / "s.csv"
    _sheet(sheet, ["h.png"])
    importer.main(_args(sheet, tmp_path, "holdout"))
    data = yaml.safe_load((tmp_path / "judgments.yaml").read_text(encoding="utf-8"))
    item = data["captures"]["h.png"]["expect"][0]
    item.update(status="conforming", adjudicated=True, blind_status="deficient")
    (tmp_path / "judgments.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    importer.main(_args(sheet, tmp_path, "holdout"))
    kept = _captures(tmp_path)["h.png"]["expect"][0]
    assert (kept["status"], kept["adjudicated"], kept["blind_status"]) == ("conforming", True, "deficient")
    assert "재검토한 판정은 덮어쓰지 않음" in capsys.readouterr().out
