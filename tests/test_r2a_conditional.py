"""R2-a 조건부 매핑(매핑 1.3.0)과 결정론 버전 5종(검수자 확정, 2026-11-21, docs/meetings/decisions.md 조건부 매핑 Q1~Q6).

- Q1: 조건마다 코드 목록 전체, 위에서부터 처음 맞는 줄 하나, 마지막 줄은 조건 없는 기본 코드. 조건은 영역·블록 유형·정보 유형만.
- Q2: 블록이 없는 finding 은 기본 코드.
- Q3~Q5: docs/reviews/R2a_조건부매핑_결정.md 1절의 조건(1·2·3·4·5·6·7·8·10번).
- Q6: mapping_version 을 결정론 버전에 따로 넣는다(rule·pattern·threshold·ocr_model·mapping).
"""
from __future__ import annotations

import json

import pytest

import import_isms_p_xlsx as importer
from app import config
from app.services import rule_engine
from test_api_e2e import VERSIONS, analyse, client, ocr, standard_screen  # noqa: F401 (client·ocr 는 fixture)
from test_catalog_build import GOOD, write_inputs
from test_rule_and_html import make_block

REFUSE = "동의를 거부하셔도 서비스 이용이 가능합니다."


def codes(lines, rule_id, checked=False):
    block = make_block(lines) if checked is ... else make_block(lines, checked=checked)
    finding = next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == rule_id and f["consent_block_id"] == block.id)
    return finding["isms_p_controls"]


# ---- 카탈로그 빌드: 형식과 검사 ----

def build(tmp_path, entry, runs=1):
    """입력은 한 번만 쓴다(엑셀 파일에 저장 시각이 들어가 다시 쓰면 build_info 의 파일 해시가 바뀔 수 있다)."""
    catalog_path, mapping_path, xlsx_path = write_inputs(tmp_path, {"X-1": entry}, wrapper=GOOD)
    outputs = []
    for run in range(runs):
        output = tmp_path / f"out{run}.json"
        importer.main(["--catalog", str(catalog_path), "--mapping", str(mapping_path), "--xlsx", str(xlsx_path), "--output", str(output)])
        outputs.append(output.read_bytes())
    return outputs


def test_conditional_entry_is_built_in_file_order_with_default_last(tmp_path):
    entry = [{"when": {"areas": ["third_party"], "type": ["B"]}, "codes": ["3.1.2-2", "3.1.1-1"]}, {"when": {"info_types": ["unique_id"]}, "codes": ["3.1.1-2"]}, {"codes": ["3.1.1-1"]}]
    first, second = build(tmp_path, entry, runs=2)
    assert first == second
    rule = next(r for r in json.loads(first.decode("utf-8"))["cross_cutting_rules"] if r["rule_id"] == "X-1")
    assert rule["isms_p_controls"] == ["3.1.1-1"]
    assert rule["isms_p_conditions"] == [{"when": {"areas": ["third_party"], "type": ["B"]}, "codes": ["3.1.1-1", "3.1.2-2"]},
                                         {"when": {"info_types": ["unique_id"]}, "codes": ["3.1.1-2"]}]


@pytest.mark.parametrize("entry, message", [
    ([{"codes": ["3.1.1-1"]}, {"when": {"areas": ["third_party"]}, "codes": ["3.1.1-2"]}], "only the last line may omit 'when'"),
    ([{"when": {"areas": ["third_party"]}, "codes": ["3.1.1-2"]}, {"when": {"type": ["A"]}, "codes": ["3.1.1-1"]}], "the last line must be the default codes without 'when'"),
    ([{"when": {"reason": ["x"]}, "codes": ["3.1.1-2"]}, {"codes": ["3.1.1-1"]}], "condition key 'reason' is not allowed"),
    ([{"when": {"areas": ["nowhere"]}, "codes": ["3.1.1-2"]}, {"codes": ["3.1.1-1"]}], "condition areas has invalid values: nowhere"),
    ([{"when": {"type": ["D"]}, "codes": ["3.1.1-2"]}, {"codes": ["3.1.1-1"]}], "condition type has invalid values: D"),
    ([{"when": {"info_types": ["finance"]}, "codes": ["3.1.1-2"]}, {"codes": ["3.1.1-1"]}], "condition info_types has invalid values: finance"),
    ([{"when": {"type": ["A"]}, "codes": ["3.1.1-2"]}, {"when": {"type": ["A"]}, "codes": ["3.1.1-1"]}, {"codes": ["3.1.1-1"]}], "duplicate condition"),
    ([{"when": {"type": ["A"]}, "codes": ["9.9.9-9"]}, {"codes": ["3.1.1-1"]}], "codes not in the workbook: 9.9.9-9"),
    ([{"when": {"type": ["A"]}, "codes": []}, {"codes": ["3.1.1-1"]}], "has no codes"),
    (["3.1.1-1", {"codes": ["3.1.1-2"]}], "not both"),
])
def test_conditional_entry_rejects_bad_lines(tmp_path, entry, message):
    with pytest.raises(SystemExit) as error:
        build(tmp_path, entry)
    assert message in str(error.value)


def test_real_mapping_conditional_rules():
    """조건부 13개 규칙(1.3.0) + B3-01(1.4.0, 배치 6·7 Q6) + CMN-02-02(1.5.0, 2차 의견 19 — CMN-02-01 은 제외). 버전·상태 값은 tests/test_r2a_batch6_7.py 가 고정한다."""
    catalog = config.catalog()
    assert catalog["isms_p_mapping"]["version"] == config.MAPPING_VERSION
    assert "인증심사원 검토 전" in catalog["isms_p_mapping"]["status_label"]
    conditional = sorted(rule["rule_id"] for rule in config.catalog_rules() if rule.get("isms_p_conditions"))
    assert conditional == sorted(["A2-01", "A2-02", "B1-01", "B1-02", "B3-01", "B3-02", "C2-01", "CMN-01-01", "CMN-02-02", "CMN-03-01", "CMN-03-02", "CMN-04-01", "CMN-05-01", "CMN-05-02", "CMN-05-03"])
    for rule in config.catalog_rules():
        for condition in rule.get("isms_p_conditions", []):
            assert set(condition["when"]) <= set(importer.CONDITION_KEYS)


# ---- 엔진: 블록 속성으로 코드 결정 ----

PASSPORT = ["[필수] 고유식별정보 수집·이용 동의", "수집 목적: 면세품 구매", "수집 항목: 여권번호", "보유 기간: 출국일로부터 5년", "동의를 거부할 권리가 있으며 거부 시 구매가 제한됩니다."]
HEALTH = ["[필수] 민감정보 수집·이용 동의", "수집 목적: 맞춤 운동 처방", "수집 항목: 건강정보(병력)", "보유 기간: 회원 탈퇴 시까지", "동의를 거부할 권리가 있으며 거부 시 처방이 제한됩니다."]
GENERAL = ["[필수] 개인정보 수집·이용 동의", "수집 목적: 물품구매계약 이행 및 배송", "수집 항목: 이름, 주소", "보유 기간: 5년", "동의를 거부할 권리가 있으며 거부 시 구매가 제한됩니다."]
THIRD = ["[필수] 개인정보 제3자 제공 동의", "제공받는 자: 관세청", "제공 목적: 관세청 자료제출 요구 시 제공", "제공 항목: 이름", "제공받는 자의 보유 및 이용 기간: 5년", "동의를 거부할 권리가 있으며 거부 시 구매가 제한됩니다."]


def test_info_types_split_special_category_codes():
    """조건부 후보 1순위: 고유식별정보만 있는 블록은 3.1.4-1(민감정보)에 올라가지 않는다."""
    assert make_block(PASSPORT, checked=False).info_types == ["unique_id"]
    assert codes(PASSPORT, "B1-01") == ["3.1.4-2"]
    assert codes(HEALTH, "B1-01") == ["3.1.4-1"]
    both = [*PASSPORT[:2], "수집 항목: 여권번호, 건강정보", *PASSPORT[3:]]
    assert codes(both, "B1-01") == ["3.1.4-1", "3.1.4-2"]
    assert make_block(["[필수] 건강한 서비스 이용 동의", "수집 항목: 이름"], checked=False).info_types == []  # 제외어('건강한')


def test_third_party_area_conditions():
    assert codes(GENERAL, "CMN-03-01") == ["3.1.1-3"]
    assert codes(THIRD, "CMN-03-01") == ["3.1.1-3", "3.3.1-3"]
    assert codes(THIRD, "CMN-01-01") == ["3.1.1-1", "3.3.1-1"] and codes(GENERAL, "CMN-01-01") == ["3.1.1-1"]
    assert codes(GENERAL, "CMN-05-03") == ["3.1.1-2"]
    unique_third = ["[필수] 고유식별정보 제3자 제공 동의", "제공받는 자: 관세청", "제공 목적: 통관", "제공 항목: 여권번호", "제공받는 자의 보유 및 이용 기간: 5년", "동의를 거부할 권리가 있으며 거부 시 구매가 제한됩니다."]
    assert codes(unique_third, "B1-02") == ["3.1.1-3", "3.1.4-2", "3.3.1-3"]
    assert codes(THIRD, "CMN-05-01", checked=...) == ["3.1.1-2", "3.3.1-2"]  # 동의 수단 없음 → 제3자 블록이면 3.3.1-2 도


def test_marketing_area_and_block_type_conditions():
    marketing = ["[선택] 광고성 정보 수신 동의", "SMS로 광고성 정보를 수신합니다.", REFUSE]
    assert codes(marketing, "CMN-05-02", checked=True) == ["3.1.1-2", "3.1.7-2"]
    assert codes(GENERAL, "CMN-05-02", checked=True) == ["3.1.1-2"]
    notice = ["[안내] 개인정보 국외 이전 안내", "이전되는 국가: 미국", "이전받는 자: Example Inc.", "이전 항목: 이름"]
    assert codes(notice, "B3-02", checked=...) == ["3.3.4-2"]
    overseas = ["[필수] 개인정보 국외 이전 동의", "이전되는 국가: 미국", "이전받는 자: Example Inc.", "이전 항목: 이름", REFUSE]
    assert codes(overseas, "B3-02") == ["3.3.4-1"]
    small = make_block(["[안내] 개인정보 수집·이용 안내", "처리 항목: 이름", "법적 근거: 개인정보 보호법 제15조제1항제4호"], features={1: {"font_scale_ratio": 0.7}})
    finding = next(f for f in rule_engine.evaluate([small]) if f["rule_id"] == "CMN-03-02" and f["consent_block_id"] == small.id)
    assert finding["isms_p_controls"] == ["3.1.1-8"]


def test_blockless_findings_use_default_codes_and_results_are_deterministic():
    findings = rule_engine.evaluate([make_block(GENERAL, checked=False)])
    blockless = next(f for f in findings if f["rule_id"] == "B3-02")
    assert blockless["consent_block_id"] is None and blockless["isms_p_controls"] == ["3.3.4-1"]
    again = rule_engine.evaluate([make_block(GENERAL, checked=False)])
    assert [f["isms_p_controls"] for f in findings] == [f["isms_p_controls"] for f in again]


# ---- 결정론 버전 5종 ----

def test_mapping_version_is_recorded_validated_and_hashed(client, ocr):
    meta = client.get("/api/v1/meta").json()
    assert meta["mapping_version"] == config.MAPPING_VERSION == meta["isms_p_mapping"]["version"]
    project_id, analysis_id = analyse(client, ocr, [standard_screen()])
    analysis = client.get(f"/api/v1/analyses/{analysis_id}").json()
    assert analysis["mapping_version"] == config.MAPPING_VERSION
    response = client.post(f"/api/v1/projects/{project_id}/analyses", json={**VERSIONS, "mapping_version": "0.0.0"})
    assert response.status_code == 400 and "mapping_version=" in response.json()["title"]
    report = client.get(f"/api/v1/analyses/{analysis_id}/report").text
    assert f"mapping {config.MAPPING_VERSION}" in report


def test_result_hash_changes_with_mapping_version_only(client, ocr, monkeypatch):
    """같은 화면·같은 rule/pattern/threshold/ocr 버전이어도 매핑 버전이 다르면 result_hash 가 다르다(배치 5에서 버전 없이 해시가 바뀐 일 방지)."""
    _, first = analyse(client, ocr, [standard_screen()])
    _, same = analyse(client, ocr, [standard_screen()])
    monkeypatch.setattr(config, "MAPPING_VERSION", "9.9.9")
    _, other = analyse(client, ocr, [standard_screen()])
    hashes = [client.get(f"/api/v1/analyses/{analysis_id}").json() for analysis_id in (first, same, other)]
    assert hashes[0]["result_hash"] == hashes[1]["result_hash"] != hashes[2]["result_hash"]
    assert hashes[2]["mapping_version"] == "9.9.9" and hashes[0]["rule_version"] == hashes[2]["rule_version"]
