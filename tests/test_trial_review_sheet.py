"""실사용 점검 산출물의 review_sheet.csv 는 전체 판정표다(2차 의견 추가, 2026-12-01 사용자 결정). OCR 없음.

원리(유형 ID TRIAL-SHEET-ALL): scripts/trial_analysis.py 의 판정표는 review_sheet.py --all 과 같은 열·행 — 블록이 있는 모든 finding(위반·미흡·확인필요·적합·해당없음)을
싣고 '검수 판정'·'메모' 칸은 비운다. 블록이 없는 finding(규칙 전체 해당없음)은 싣지 않는다. 1장 화면과 여러 장 화면 모두.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import review_sheet  # noqa: E402
import trial_analysis  # noqa: E402

STATUSES = ["violation", "deficient", "needs_review", "conforming", "not_applicable"]


def fake_analyse(paths, capture_states=None):
    blocks = [SimpleNamespace(id="b1", index=0, header_text="[선택] 강좌 소식 동의"), SimpleNamespace(id="b2", index=1, header_text="[필수] 수강 정보 동의")]
    findings = [{"rule_id": f"R-{i}", "title": f"규칙 {i}", "status": status, "reason": f"사유 {i}", "reason_codes": ["x"], "consent_block_id": "b1" if i % 2 else "b2"}
                for i, status in enumerate(STATUSES)]
    findings.append({"rule_id": "R-none", "title": "블록 없음", "status": "not_applicable", "reason": "", "reason_codes": ["not_selected"], "consent_block_id": None})
    return {"blocks": blocks, "findings": findings}


@pytest.mark.parametrize("images", [["one.png"], ["first.png", "second.png"], ["a.png", "b.png", "c.png"]])
def test_TRIAL_SHEET_ALL_every_status_blank_verdict(tmp_path, monkeypatch, images):
    monkeypatch.setattr(review_sheet, "analyse_files", fake_analyse)
    out = tmp_path / "review_sheet.csv"
    trial_analysis.write_review_sheet(out, "screen", [tmp_path / name for name in images])
    with out.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert list(rows[0].keys()) == review_sheet.COLUMNS
    assert sorted(row["규칙"] for row in rows) == sorted(f"R-{i}" for i in range(len(STATUSES)))
    assert {row["도구 판정"] for row in rows} == set(review_sheet.LABELS.values())
    assert all(row["검수 판정"] == "" and row["메모"] == "" for row in rows)
    assert {row["파일"] for row in rows} == {images[0] if len(images) == 1 else "screen"}
