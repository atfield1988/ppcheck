"""scripts/diff_snapshots.py 단위 테스트(OCR 없음): 가짜 스냅샷으로 좋아짐/나빠짐/대응 블록 없음/목록 밖 위반/강조 변경을 가른다."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load():
    spec = importlib.util.spec_from_file_location("diff_snapshots", ROOT / "scripts" / "diff_snapshots.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


diff = _load()


def block(index, title, vy=(0.0, 100.0)):
    return {"index": index, "header_text": title, "type": "B", "primary_case": "B-1", "vy_range": list(vy), "area_count": 1, "areas": ["general"], "text_count": 3,
            "control_count": 1, "unlabeled_control_count": 0, "is_master": False, "is_fragment": False, "skip_reason": ""}


def finding(index, title, rule, status):
    return {"block_index": index, "header_text": title, "rule_id": rule, "status": status}


def emph(index, title, text, flag):
    return {"block_index": index, "block_title": title, "group": "retention", "label": "보유", "text": text, "vy1": 1.0, "font_height_px": 10.0, "font_scale_ratio": 1.0, "stroke_density": 1.0,
            "color_distance": 0.0, "has_underline": flag, "is_larger": False, "is_bold": False, "color_highlight": False, "combined_emphasis": False, "is_emphasized": flag,
            "margin": {"font_scale": 0.0, "stroke": 0.0, "color": 0.0}}


def snap(blocks, findings, emphasis=()):
    return {"capture": "x.png", "blocks": blocks, "findings": findings, "emphasis": list(emphasis)}


def captures():
    expect = [
        {"block": 1, "title": "[필수] 수집·이용 동의", "rule": "R-IMPROVE", "status": "deficient"},
        {"block": 1, "title": "[필수] 수집·이용 동의", "rule": "R-WORSE", "status": "conforming"},
        {"block": 1, "title": "[필수] 수집·이용 동의", "rule": "R-STILL", "status": "deficient"},
        {"block": 2, "title": "제3자 제공 동의", "rule": "R-KEEP", "status": "conforming"},
        {"block": 3, "title": "사라질 블록", "rule": "R-GONE", "status": "deficient", "adjudicated": True, "blind_status": "conforming"},
    ]
    return {"x.png": {"split": "dev", "expect": expect}}


def test_row_classification_uses_titles_not_block_numbers():
    before = snap([block(1, "[필수] 수집·이용 동의"), block(2, "제3자 제공 동의"), block(3, "사라질 블록")],
                  [finding(1, "[필수] 수집·이용 동의", "R-IMPROVE", "conforming"), finding(1, "[필수] 수집·이용 동의", "R-WORSE", "conforming"),
                   finding(1, "[필수] 수집·이용 동의", "R-STILL", "conforming"), finding(2, "제3자 제공 동의", "R-KEEP", "conforming"), finding(3, "사라질 블록", "R-GONE", "deficient")])
    # after: 블록이 하나 늘어 번호가 밀리고(제목은 같음), 3번 블록은 사라졌다. 제목 정규화로 기호·가운뎃점 차이는 같은 블록.
    after = snap([block(1, "머리말"), block(2, "[필수] 수집, 이용 동의"), block(3, "제3자 제공 동의")],
                 [finding(2, "[필수] 수집, 이용 동의", "R-IMPROVE", "deficient"), finding(2, "[필수] 수집, 이용 동의", "R-WORSE", "violation"),
                  finding(2, "[필수] 수집, 이용 동의", "R-STILL", "conforming"), finding(3, "제3자 제공 동의", "R-KEEP", "conforming")])
    rows = diff.row_diff(captures(), {"x.png": before}, {"x.png": after})
    assert [r["rule"] for r in rows["improved"]] == ["R-IMPROVE"]
    assert [r["rule"] for r in rows["worse"]] == ["R-WORSE"]
    assert [r["rule"] for r in rows["still_wrong"]] == ["R-STILL"]
    assert [r["rule"] for r in rows["unchanged_right"]] == ["R-KEEP"]
    assert [(r["rule"], r["missing_in"]) for r in rows["no_block"]] == [("R-GONE", "after")]


def test_unlisted_and_new_violations():
    before = snap([block(1, "[필수] 수집·이용 동의")], [finding(1, "[필수] 수집·이용 동의", "R-OLD", "violation")])
    after = snap([block(1, "[필수] 수집·이용 동의"), block(2, "새 블록")],
                 [finding(1, "[필수] 수집·이용 동의", "R-OLD", "violation"), finding(1, "[필수] 수집·이용 동의", "R-IMPROVE", "violation"), finding(2, "새 블록", "R-NEW", "violation"), finding(2, "새 블록", "R-X", "deficient")])
    result = diff.unlisted_violations(captures(), {"x.png": before}, {"x.png": after})
    assert sorted(r["rule"] for r in result["unlisted"]) == ["R-NEW", "R-OLD"]  # R-IMPROVE 는 판정 목록 안
    assert sorted(r["rule"] for r in result["new"]) == ["R-IMPROVE", "R-NEW"]  # R-OLD 는 before 에도 있었다


def test_emphasis_and_block_diff():
    before = snap([block(1, "A 동의")], [], [emph(1, "A 동의", "5년", False), emph(1, "A 동의", "제공받는 자", True)])
    after = snap([block(1, "A 동의", (0.0, 90.0))], [], [emph(1, "A 동의", "5년", True), emph(1, "A 동의", "제공받는 자", True)])
    changes = diff.emphasis_diff({"x.png": {"split": "dev"}}, {"x.png": before}, {"x.png": after})
    assert [(c["text"], c["before"], c["after"]) for c in changes] == [("5년", False, True)]
    moved = diff.block_diff({"x.png": before}, {"x.png": after})
    assert len(moved) == 1 and moved[0]["moved"][0]["after"][4] == [0.0, 90.0]


def test_same_snapshots_have_no_change_and_render_is_deterministic(tmp_path):
    a = snap([block(1, "[필수] 수집·이용 동의"), block(2, "제3자 제공 동의")], [finding(1, "[필수] 수집·이용 동의", "R-STILL", "conforming")], [emph(1, "[필수] 수집·이용 동의", "5년", False)])
    caps = captures()
    rows = diff.row_diff(caps, {"x.png": a}, {"x.png": a})
    assert not rows["improved"] and not rows["worse"] and not rows["changed_both_wrong"]
    assert diff.block_diff({"x.png": a}, {"x.png": a}) == [] and diff.emphasis_diff(caps, {"x.png": a}, {"x.png": a}) == []
    assert diff.unlisted_violations(caps, {"x.png": a}, {"x.png": a})["new"] == []
    assert diff.render("a", "a", caps, {"x.png": a}, {"x.png": a}) == diff.render("a", "a", caps, {"x.png": a}, {"x.png": a})


def test_cli_loads_snapshot_directories(tmp_path):
    for label in ("one", "two"):
        directory = tmp_path / label
        directory.mkdir()
        (directory / "x.png.json").write_text(json.dumps(snap([block(1, "머리말")], [])), encoding="utf-8")
    loaded = diff.load_snapshots(tmp_path / "one")
    assert list(loaded) == ["x.png"]
    result = subprocess.run([sys.executable, str(ROOT / "scripts" / "diff_snapshots.py"), "--before", "one", "--after", "two", "--snapshots-dir", str(tmp_path), "--output", str(tmp_path / "out.md")], capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "out.md").read_text(encoding="utf-8").startswith("# 스냅샷 비교: one → two")
