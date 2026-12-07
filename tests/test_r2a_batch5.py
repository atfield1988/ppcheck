"""R2-a 배치 5: ISMS-P 매핑 1.2.0(검수자 확정, 2026-11-21, docs/meetings/decisions.md 배치 5 Q0~Q7).

- Q0 빈 매핑: 사유(unmapped_notes)가 있을 때만 허용, 카탈로그 `isms_p_unmapped_rules`로 보고서·화면·API 에 "ISMS-P 대응 항목 없음(법령 점검만)".
- Q1-2 A2-02 +3.1.1-8 / Q2 C1-01 3.1.1-3만 / Q3·Q4 C8-01·C8-02·SPAM-OUT-01 빈 매핑 / Q5 A6-02 +3.3.2-2 / Q6 C6-02 3.1.2-3만.
- C3-02 법적 근거에 표준 개인정보 보호지침 제7조제3항 현행 원문("명칭과 연락처").
- 판정표 가져오기: C5-05(판정표 제외 규칙) 행은 비어 있어도 오류 없이 빼고, 적었어도 지표에 넣지 않는다.
"""
from __future__ import annotations

import pytest
import yaml

import import_isms_p_xlsx as importer
from app import config
from app.services import accuracy
from test_accuracy import ATTR_ARGS, BLIND_HEADER, _importer, _sheet
from test_catalog_build import GOOD, write_inputs


def run_build(tmp_path, override, wrapper, runs=1):
    """입력은 한 번만 쓴다(엑셀 파일에 저장 시각이 들어가 다시 쓰면 build_info 의 파일 해시가 바뀔 수 있다)."""
    catalog_path, mapping_path, xlsx_path = write_inputs(tmp_path, override, wrapper=wrapper)
    outputs = []
    for run in range(runs):
        output = tmp_path / ("out.json" if run == 0 else f"out{run}.json")
        importer.main(["--catalog", str(catalog_path), "--mapping", str(mapping_path), "--xlsx", str(xlsx_path), "--output", str(output)])
        outputs.append(output)
    return outputs[0] if runs == 1 else outputs


def test_empty_mapping_with_reason_is_listed_and_reproducible(tmp_path):
    import json

    wrapper = {**GOOD, "unmapped_notes": {"X-1": "대응 확인사항 없음 — 테스트"}}
    first, second = (path.read_bytes() for path in run_build(tmp_path, {"X-1": []}, wrapper, runs=2))
    assert first == second
    catalog = json.loads(first.decode("utf-8"))
    assert catalog["isms_p_unmapped_rules"] == [{"rule_id": "X-1", "title": "", "legal_basis": "", "note": "대응 확인사항 없음 — 테스트"}]
    assert catalog["build_info"]["unmapped_rule_count"] == 1


@pytest.mark.parametrize("override, notes, message", [
    ({"X-1": []}, {}, "X-1: no ISMS-P mapping (an empty mapping needs a reason in unmapped_notes)"),
    ({"X-1": []}, {"X-1": "  "}, "X-1: no ISMS-P mapping"),
    ({}, {"X-1": "매핑이 있는데 사유"}, "X-1: unmapped_notes is only for rules with an empty mapping"),
    ({}, {"NOPE-9": "없는 규칙"}, "unmapped_notes has rule IDs not in the catalog: NOPE-9"),
])
def test_empty_mapping_rules_are_strict(tmp_path, override, notes, message):
    with pytest.raises(SystemExit) as error:
        run_build(tmp_path, override, {**GOOD, "unmapped_notes": notes})
    assert message in str(error.value) and not (tmp_path / "out.json").exists()


def test_real_mapping_batch5_default_codes():
    """배치 5에서 정한 기본 코드(조건부 매핑 1.3.0 이후에도 마지막 줄 = 기본 코드로 유지)."""
    catalog = config.catalog()
    # 배치 6·7(매핑 1.4.0)에서 status_label 이 "사용자 검토 완료(인증심사원 검토 전)"로 바뀌었다(tests/test_r2a_batch6_7.py 가 고정).
    assert "인증심사원 검토 전" in catalog["isms_p_mapping"]["status_label"]
    rules = {rule["rule_id"]: rule for rule in config.catalog_rules()}
    assert rules["A2-02"]["isms_p_controls"] == ["3.1.1-8", "3.1.4-1", "3.1.4-2"]
    assert rules["C1-01"]["isms_p_controls"] == ["3.1.1-3"]
    assert rules["A6-02"]["isms_p_controls"] == ["3.3.2-1", "3.3.2-2"]
    assert rules["C6-02"]["isms_p_controls"] == ["3.1.2-3"]
    unmapped = {item["rule_id"]: item for item in catalog["isms_p_unmapped_rules"]}
    # 기대값 변경(매핑 1.6.0, 2026-12-07 사용자 확인 — 외부 감사 S5-03): A8-01(제50조제7항 처리결과 통지)도 대응 확인사항이 없어 빈 매핑
    assert list(unmapped) == ["A8-01", "C8-01", "C8-02", "SPAM-OUT-01"]
    assert "제50조제7항" in unmapped["A8-01"]["note"]
    assert all(not rules[rule_id]["isms_p_controls"] for rule_id in unmapped)
    assert "제50조의5" in unmapped["C8-01"]["note"] and "제50조의7" in unmapped["C8-02"]["note"] and "제50조의3제1항" in unmapped["SPAM-OUT-01"]["note"]
    assert "표준 개인정보 보호지침 제7조제3항" in rules["C3-02"]["legal_basis"] and "명칭)과 연락처를 함께 알려야 한다" in rules["C3-02"]["legal_basis"]


def test_unmapped_rule_findings_do_not_enter_the_isms_summary():
    from app.services import rule_engine

    finding = {"rule_id": "C8-01", "status": "deficient", "isms_p_controls": [], "consent_block_id": "b0", "evidence": []}
    assert rule_engine.rollup([finding]) == []


# ---- 판정표 가져오기: C5-05 ----

def test_blind_import_drops_blank_c5_05_rows_and_keeps_filled(tmp_path, monkeypatch, capsys):
    # R2-c 기준 2(2026-11-22): C5-05 는 사유 단위로 판정표에서 뺀다. 빈 행은 그대로 빼고, 판정을 적은 행(로그인 등 복잡한 절차 사유)은 넣는다.
    importer_module = _importer(tmp_path, monkeypatch)
    sheet = tmp_path / "blind.csv"
    _sheet(sheet, BLIND_HEADER, [
        ["판정", "n.png", "1", "[선택] 광고 수신", "C5-01", "x", "적합", ""],
        ["판정", "n.png", "1", "[선택] 광고 수신", "C5-05", "y", "", ""],      # 비어 있어도 오류 없음
        ["판정", "n.png", "2", "[선택] 광고 수신 2", "C5-05", "y", "확인필요", ""],  # 적었으면 넣는다
    ])
    importer_module.main([str(sheet), *ATTR_ARGS])
    entry = yaml.safe_load((tmp_path / "judgments.yaml").read_text(encoding="utf-8"))["captures"]["n.png"]
    assert [(item["block"], item["rule"]) for item in entry["expect"]] == [(1, "C5-01"), (2, "C5-05")]
    assert "1 dropped" in capsys.readouterr().out


def test_metrics_keep_recorded_c5_05_judgments():
    # R2-c 기준 2: 기록된 C5-05 판정(복잡한 절차 사유)은 지표에 넣는다(이전: 규칙 단위로 뺌)
    captures = {"n.png": {"split": "dev", "expect": [{"block": 1, "title": "t", "rule": "C5-05", "status": "deficient"},
                                                       {"block": 1, "title": "t", "rule": "C5-01", "status": "conforming"}]}}
    analyses = {"n.png": {"order": {"b0": 1}, "titles": {1: "t"}, "regions": [],
                          "findings": [{"rule_id": "C5-05", "consent_block_id": "b0", "status": "needs_review", "reason": ""},
                                       {"rule_id": "C5-01", "consent_block_id": "b0", "status": "conforming", "reason": ""}]}}
    rows = accuracy.judged_rows(captures, analyses, 0.7)
    assert [row["rule"] for row in rows] == ["C5-01", "C5-05"]
    assert accuracy.block_mismatches(captures, analyses) == []
