"""판정표 capture_state 칸(OCR 없음): 판정표·블라인드 판정표에 칸이 있고, import 가 그 값을 judgments.yaml 에 넣으며, 잘못된 값·불일치는 실패한다."""
from __future__ import annotations

import csv
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from app.services.rule_engine import CAPTURE_STATES

ROOT = Path(__file__).resolve().parent.parent
ATTR_ARGS = ["--split", "dev", "--device", "web", "--control", "none", "--layout", "page"]
HEADER = ["파일", "capture_state", "블록", "블록 제목", "규칙", "규칙명", "도구 판정", "사유", "검수 판정", "메모"]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sheet(path, rows, header=HEADER):
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def _row(name="a.png", state="initial", rule="R-1", number="1"):
    return [name, state, number, "t", rule, "n", "미흡", "", "", ""]


@pytest.fixture
def importer(tmp_path, monkeypatch):
    module = _load("import_review_sheet")
    monkeypatch.setattr(module, "REAL", tmp_path)
    monkeypatch.setattr(module, "JUDGMENTS", tmp_path / "judgments.yaml")
    return module


def _entry(tmp_path, name="a.png"):
    return yaml.safe_load((tmp_path / "judgments.yaml").read_text(encoding="utf-8"))["captures"][name]


@pytest.fixture
def sheet_script(monkeypatch, tmp_path):
    module = _load("review_sheet")
    calls = []

    def fake_analyse(paths, project=None, capture_states=None):
        calls.append(list(capture_states))
        finding = {"consent_block_id": "b0", "status": "deficient", "rule_id": "CMN-01-01", "title": "규칙", "reason": "근거"}
        return {"blocks": [SimpleNamespace(id="b0", index=0, header_text="[필수] 수집")], "findings": [finding]}

    monkeypatch.setattr(module, "analyse_files", fake_analyse)
    monkeypatch.setattr(module, "JUDGMENTS", tmp_path / "judgments.yaml")
    module.calls = calls
    return module


def _read(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def test_sheet_has_capture_state_column_and_priority(sheet_script, tmp_path, monkeypatch):
    (tmp_path / "judgments.yaml").write_text(yaml.safe_dump({"captures": {"known.png": {"capture_state": "initial", "expect": []}}}), encoding="utf-8")
    out = tmp_path / "s.csv"
    monkeypatch.setattr("sys.argv", ["review_sheet.py", str(tmp_path / "known.png"), str(tmp_path / "new.png"), "--output", str(out), "--capture-state", "after_interaction"])
    sheet_script.main()
    rows = _read(out)
    assert {row["파일"]: row["capture_state"] for row in rows} == {"known.png": "initial", "new.png": "after_interaction"}  # yaml > 옵션
    assert sheet_script.calls == [["initial"], ["after_interaction"]]  # 분석에도 같은 값을 넘긴다
    monkeypatch.setattr("sys.argv", ["review_sheet.py", str(tmp_path / "new.png"), "--output", str(out)])
    sheet_script.main()
    assert _read(out)[0]["capture_state"] == "unknown"  # 모두 없으면 unknown


def test_blind_sheet_has_capture_state_column(sheet_script, tmp_path, monkeypatch):
    out = tmp_path / "b.csv"
    monkeypatch.setattr("sys.argv", ["review_sheet.py", str(tmp_path / "n.png"), "--output", str(out), "--blind", "--capture-state", "initial"])
    sheet_script.main()
    rows = _read(out)
    assert "capture_state" in rows[0] and "도구 판정" not in rows[0]
    assert {row["capture_state"] for row in rows} == {"initial"} and {row["구분"] for row in rows} == {"판정", "추가"}  # 추가 행도 같은 값


def test_import_uses_sheet_value_without_option(importer, tmp_path):
    sheet = tmp_path / "s.csv"
    _sheet(sheet, [_row(rule="R-1"), _row(rule="R-2")])
    importer.main([str(sheet), *ATTR_ARGS])
    assert _entry(tmp_path)["capture_state"] == "initial"


def test_import_unknown_is_not_written_for_new_capture(importer, tmp_path):
    sheet = tmp_path / "s.csv"
    _sheet(sheet, [_row(state="unknown")])
    importer.main([str(sheet), *ATTR_ARGS])
    assert "capture_state" not in _entry(tmp_path)


@pytest.mark.parametrize("states", [["sometimes"], ["initial", "after_interaction"]])
def test_import_rejects_bad_or_inconsistent_values(importer, tmp_path, states):
    sheet = tmp_path / "s.csv"
    _sheet(sheet, [_row(state=state, rule=f"R-{i}") for i, state in enumerate(states)])
    with pytest.raises(SystemExit) as error:
        importer.main([str(sheet), *ATTR_ARGS])
    message = str(error.value)
    assert ("2행" in message) if len(states) == 1 else ("3행" in message and "2행" in message)
    assert not (tmp_path / "judgments.yaml").exists()


def test_import_option_overrides_sheet_with_warning_and_overwrite_notice(importer, tmp_path, capsys):
    (tmp_path / "judgments.yaml").write_text(yaml.safe_dump({"captures": {"a.png": {**dict(zip(("split", "device", "control", "layout"), ("dev", "web", "none", "page"))), "capture_state": "unknown", "expect": []}}}), encoding="utf-8")
    sheet = tmp_path / "s.csv"
    _sheet(sheet, [_row(state="initial")])
    importer.main([str(sheet), "--capture-state", "after_interaction"])
    output = capsys.readouterr().out
    assert "경고" in output and "덮어씀" in output and "unknown -> after_interaction" in output
    assert _entry(tmp_path)["capture_state"] == "after_interaction"
    importer.main([str(sheet)])  # 옵션 없음: 판정표 값이 기존 값을 덮어쓴다
    assert "after_interaction -> initial" in capsys.readouterr().out
    assert _entry(tmp_path)["capture_state"] == "initial"


def test_allowed_values_are_rule_engine_constants():
    assert set(CAPTURE_STATES) == {"unknown", "initial", "after_interaction"}


def test_sheet_lists_explained_not_applicable_rows_but_blind_does_not(monkeypatch, tmp_path):
    """2026-11-19 사용자 결정: 안내문 전환 대상이라 건너뛴 점검(블록에 붙은 해당없음 + 사유)은 일반 판정표에 싣는다. 블라인드 판정표는 도구 판정·사유 열이 없으므로 그대로 둔다."""
    module = _load("review_sheet")
    findings = [
        {"consent_block_id": "b0", "status": "not_applicable", "rule_id": "CMN-04-01", "title": "강조", "reason": "안내문 전환 대상이라 강조를 점검하지 않음. 동의를 유지한다면 강조 필요."},
        {"consent_block_id": None, "status": "not_applicable", "rule_id": "B2-01", "title": "제3자", "reason": "B-2 Case 에 해당하는 동의·고지 블록이 화면에 없습니다."},
        {"consent_block_id": "b0", "status": "deficient", "rule_id": "CMN-01-01", "title": "규칙", "reason": "근거"},
    ]
    monkeypatch.setattr(module, "analyse_files", lambda paths, project=None, capture_states=None: {"blocks": [SimpleNamespace(id="b0", index=0, header_text="[필수] 수집")], "findings": findings})
    monkeypatch.setattr(module, "JUDGMENTS", tmp_path / "judgments.yaml")
    out = tmp_path / "s.csv"
    for extra in ([], ["--all"]):
        monkeypatch.setattr("sys.argv", ["review_sheet.py", str(tmp_path / "a.png"), "--output", str(out), *extra])
        module.main()
        rows = _read(out)
        assert [(row["규칙"], row["도구 판정"]) for row in rows] == [("CMN-01-01", "미흡"), ("CMN-04-01", "해당없음")]
        assert rows[1]["사유"] == findings[0]["reason"]
    monkeypatch.setattr("sys.argv", ["review_sheet.py", str(tmp_path / "a.png"), "--output", str(out), "--blind"])
    module.main()
    assert [row["규칙"] for row in _read(out) if row["구분"] == "판정"] == ["CMN-01-01"]
