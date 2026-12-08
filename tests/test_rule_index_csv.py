"""색인 CSV(seed_data/privacy_compliance_rule_index_v1.0.csv)가 카탈로그 원본과 같은 문구인지(실사용 점검 2차 의견 3, 2026-12-01 사용자 결정).

원리(유형 ID RULE-INDEX-SYNC): 색인 CSV 는 사람이 보는 요약표이고 카탈로그 빌드 입력이 아니다. 규칙마다 같은 열(parent_id·title·rule_class·
legal_basis·automation_level·applicability)이 카탈로그 원본(seed_data/privacy_compliance_rule_catalog_v1.0.json)과 같아야 한다. 규칙 집합도 같아야 한다.
2026-12-01 결정 범위는 SPAM-OUT-01(71행)이었고, 나머지 11행(법적 근거 10·B2-02 자동화 수준 1)은 외부 감사 확인용으로 감사가 끝날 때까지 남겼다.
2026-12-07 사용자 결정 ⑩(외부 감사 S5-05·S5-06·MD-F01·F02·D-5-001·002): 재감사 전에 카탈로그 기준으로 고치고 72개 전체를 대조한다(SYNCED = 전체).
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SYNCED = None   # 전체(2026-12-07 결정 ⑩)
COLUMNS = ["parent_id", "title", "rule_class", "legal_basis", "automation_level", "applicability"]


def _catalog() -> dict[str, dict]:
    data = json.loads((ROOT / "seed_data" / "privacy_compliance_rule_catalog_v1.0.json").read_text(encoding="utf-8"))
    return {rule["rule_id"]: rule for key in ("common_rules", "case_rules", "cross_cutting_rules") for rule in data[key]}


def _index() -> dict[str, dict]:
    with (ROOT / "seed_data" / "privacy_compliance_rule_index_v1.0.csv").open(encoding="utf-8-sig", newline="") as handle:
        return {row["rule_id"]: row for row in csv.DictReader(handle)}


def test_RULE_INDEX_SYNC_same_rules():
    assert sorted(_index()) == sorted(_catalog())


def test_RULE_INDEX_SYNC_same_text():
    catalog = _catalog()
    diffs = [(rule_id, column, row[column], str(catalog[rule_id].get(column, "")))
             for rule_id, row in sorted(_index().items()) if SYNCED is None or rule_id in SYNCED for column in COLUMNS if row[column] != str(catalog[rule_id].get(column, ""))]
    assert not diffs, diffs


def test_RULE_INDEX_SYNC_covers_all_72_rules():
    assert SYNCED is None and len(_index()) == len(_catalog()) == 72
