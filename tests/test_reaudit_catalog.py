"""재감사 5단계 — 카탈로그·기록(유형 ID CATALOG-TEXT-SYNC, 재감사 NEW-04·NEW-05·S3-17·S5-07·S2-22, 2026-12-08 사용자 지시).

원리: 판정 기준을 고친 뒤에는 카탈로그의 제목·통과 조건·위반 조건 문구도 같은 기준이어야 한다(엔진만 고치고 문구가 남으면 보고서 '권고' 칸과
색인이 옛 기준을 말한다 — 1차 S3-19·S4-15·S3-17 의 남은 부분).
- NEW-04(S3-19·S4-13): B3-02·C6-01 은 법 제28조의8제2항 5개 호 — 제목·통과 조건에 '7대'·'7개 항목'이 없다.
- NEW-05(S4-15): C2-02 대체수단 마련은 권고 — 제목·통과 조건이 대체수단을 충족 요건으로 쓰지 않는다(법 제22조제5항, 법정 대체수단 의무는 법 제24조의2제3항뿐).
- S3-17: B1-01 의 '(권고)' 항목은 위반 조건(violation_conditions) 배열 밖에 있다.
- S5-07: 사유가 인용하는 'ISMS-P 인증기준 안내서'가 기준 문서 목록(legal_baseline)에 있다.
- S2-22: CMN-03-02 가독성 임계값(readability.small_text_ratio_max)이 CLAUDE.md §3 휴리스틱 목록에 값과 함께 적혀 있다.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
SEED = ROOT / "seed_data" / "privacy_compliance_rule_catalog_v1.0.json"
BUILT = ROOT / "backend" / "data" / "privacy_compliance_rule_catalog_v1.1.json"


def rules(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    return data, {rule["rule_id"]: rule for key in ("common_rules", "case_rules", "cross_cutting_rules") for rule in data[key]}


@pytest.mark.parametrize("path", [SEED, BUILT], ids=["seed", "built"])
@pytest.mark.parametrize("rule_id", ["B3-02", "C6-01"])
def test_CATALOG_TEXT_SYNC_overseas_five_items(path, rule_id):
    rule = rules(path)[1][rule_id]
    for field in ("title", "pass_conditions"):
        assert "7대" not in rule[field] and "7개" not in rule[field] and "5개 호" in rule[field], (field, rule[field])


@pytest.mark.parametrize("path", [SEED, BUILT], ids=["seed", "built"])
def test_CATALOG_TEXT_SYNC_alternative_means_is_advice(path):
    rule = rules(path)[1]["C2-02"]
    assert "권고" in rule["title"] and "대체수단 제공" not in rule["title"], rule["title"]
    assert "대체수단이 이용 가능" not in rule["pass_conditions"] and "권고" in rule["pass_conditions"], rule["pass_conditions"]


@pytest.mark.parametrize("path", [SEED, BUILT], ids=["seed", "built"])
def test_CATALOG_TEXT_SYNC_advice_outside_violation_conditions(path):
    rule = rules(path)[1]["B1-01"]
    assert not any("권고" in item for item in rule["violation_conditions"]), rule["violation_conditions"]
    assert any(item.startswith("(권고)") for item in rule["uncertain_conditions"]), rule["uncertain_conditions"]


@pytest.mark.parametrize("path", [SEED, BUILT], ids=["seed", "built"])
def test_CATALOG_TEXT_SYNC_isms_guide_in_baseline(path):
    names = [item["name"] for item in rules(path)[0]["legal_baseline"]]
    assert "ISMS-P 인증기준 안내서" in names


def test_CATALOG_TEXT_SYNC_small_text_ratio_in_claude_md():
    value = yaml.safe_load((ROOT / "backend" / "data" / "thresholds.yaml").read_text(encoding="utf-8"))["readability"]["small_text_ratio_max"]
    text = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert f"`readability.small_text_ratio_max` = {value:.2f}" in text
