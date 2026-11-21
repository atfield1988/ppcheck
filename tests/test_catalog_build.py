from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from openpyxl import Workbook

import import_isms_p_xlsx as importer


def write_inputs(tmp_path: Path, mapping_override: dict | None = None, wrapper: dict | None = None) -> tuple[Path, Path, Path]:
    """wrapper: 주면 매핑 파일을 `{**wrapper, "rules": 매핑}` 정식 형식으로 쓴다(status·status_label·unchecked_notes 검사용)."""
    rule_ids = [f"CMN-{i:02d}" for i in range(12)] + [f"X-{i}" for i in range(3)]
    catalog = {
        "catalog_version": "1.0.0",
        "common_rules": [{"rule_id": rule_id, "title": "t"} for rule_id in rule_ids[:12]],
        "case_rules": {"A-1": {"case_name": "고지", "rules": [{"rule_id": f"A1-{i:02d}", "anti_patterns": [{"id": "ap"}]} for i in range(57)]}},
        "cross_cutting_rules": [{"rule_id": rule_id} for rule_id in rule_ids[12:]],
    }
    mapping = {rule_id: ["3.1.1-1"] for rule_id in rule_ids}
    mapping.update({f"A1-{i:02d}": ["3.1.2-2", "3.1.1-2"] for i in range(57)})
    mapping.update(mapping_override or {})

    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["ISMS-P 인증기준 세부점검항목 (2023.10.31)"])
    sheet.append([])
    sheet.append(["분야", "항목", "인증기준", "세부점검항목"])
    sheet.append(["3.1. 개인정보 수집 시 보호조치", "3.1.1 개인정보 수집·이용", "기준 본문 3.1.1 참조", "개인정보를 수집하는 경우\n적법 요건을 준수하는가?"])
    sheet.append([None, None, None, "동의를 받는 경우 필수 사항을 알리고 있는가?"])
    sheet.append([None, "3.1.2", "개인정보 수집 제한", "- 최소한의 정보만 수집하는가?\n- 선택 항목 미동의로 서비스 제공을\n  거부하지 않는가?"])
    sheet.merge_cells("A4:A6")
    sheet.merge_cells("B4:B5")
    sheet.merge_cells("C4:C5")
    paths = (tmp_path / "catalog.json", tmp_path / "mapping.yaml", tmp_path / "isms.xlsx")
    paths[0].write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")
    paths[1].write_text(yaml.safe_dump({**wrapper, "rules": mapping} if wrapper is not None else mapping, allow_unicode=True), encoding="utf-8")
    workbook.save(paths[2])
    return paths


def test_build_merges_and_is_reproducible(tmp_path):
    catalog_path, mapping_path, xlsx_path = write_inputs(tmp_path)
    outputs = []
    for name in ("a.json", "b.json"):
        importer.main(["--catalog", str(catalog_path), "--mapping", str(mapping_path), "--xlsx", str(xlsx_path), "--output", str(tmp_path / name)])
        outputs.append((tmp_path / name).read_bytes())
    assert outputs[0] == outputs[1]
    catalog = json.loads(outputs[0].decode("utf-8"))
    rules = list(importer.iter_rules([catalog[section] for section in importer.RULE_SECTIONS]))
    assert len(rules) == 72 and all(rule["isms_p_controls"] for rule in rules)
    assert catalog["case_rules"]["A-1"]["rules"][0]["isms_p_controls"] == ["3.1.1-2", "3.1.2-2"]
    definitions = catalog["isms_p_definitions"]
    assert definitions["3.1.1-1"] == {"control_id": "3.1.1", "title": "개인정보 수집·이용", "check_item": "개인정보를 수집하는 경우 적법 요건을 준수하는가?"}
    assert definitions["3.1.1-2"]["check_item"] == "동의를 받는 경우 필수 사항을 알리고 있는가?"
    assert definitions["3.1.2-2"] == {"control_id": "3.1.2", "title": "개인정보 수집 제한", "check_item": "선택 항목 미동의로 서비스 제공을 거부하지 않는가?"}
    assert all(item["title"] and item["check_item"] for item in definitions.values())


@pytest.mark.parametrize("override, message", [({"CMN-00": []}, "CMN-00: no ISMS-P mapping"), ({"CMN-01": ["9.9.9-1"]}, "codes not in the workbook: 9.9.9-1"), ({"NOPE-1": ["3.1.1-1"]}, "not in the catalog: NOPE-1")])
def test_build_fails_loudly(tmp_path, override, message):
    catalog_path, mapping_path, xlsx_path = write_inputs(tmp_path, override)
    output = tmp_path / "out.json"
    with pytest.raises(SystemExit) as error:
        importer.main(["--catalog", str(catalog_path), "--mapping", str(mapping_path), "--xlsx", str(xlsx_path), "--output", str(output)])
    assert message in str(error.value) and not output.exists()


GOOD = {"version": "9.9.9", "status": "user_review_in_progress", "status_label": "사용자 검토 중(인증심사원 검토 전)"}


def build(tmp_path: Path, wrapper: dict, name: str = "out.json") -> dict:
    catalog_path, mapping_path, xlsx_path = write_inputs(tmp_path, wrapper=wrapper)
    importer.main(["--catalog", str(catalog_path), "--mapping", str(mapping_path), "--xlsx", str(xlsx_path), "--output", str(tmp_path / name)])
    return json.loads((tmp_path / name).read_text(encoding="utf-8"))


def test_unchecked_list_is_chapter_3_items_without_rule_and_reproducible(tmp_path):
    # 합성 엑셀: 3.1.1-1·3.1.1-2·3.1.2-2 만 규칙에 연결된다 -> 3.1.2-1 이 미점검. 3장이 아닌 코드는 목록에 없다.
    catalog = build(tmp_path, {**GOOD, "unchecked_notes": {"3.1.2-1": "매핑된 규칙 없음 — 테스트 사유"}})
    unchecked = catalog["isms_p_unchecked"]
    assert [item["code"] for item in unchecked] == ["3.1.2-1"]
    assert unchecked[0] == {"code": "3.1.2-1", "control_id": "3.1.2", "title": "개인정보 수집 제한", "check_item": "최소한의 정보만 수집하는가?", "note": "매핑된 규칙 없음 — 테스트 사유"}
    assert not {item["code"] for item in unchecked} & set(catalog["isms_p_definitions"])
    assert catalog["build_info"]["unchecked_code_count"] == 1
    assert catalog["isms_p_mapping"] == GOOD | {} and set(catalog["isms_p_mapping"]) == {"version", "status", "status_label"}
    # 같은 입력으로 다시 빌드한다(입력을 다시 쓰지 않음: 엑셀 파일에 저장 시각이 들어가 다시 쓰면 build_info 의 파일 해시가 초 단위로 바뀔 수 있다).
    importer.main(["--catalog", str(tmp_path / "catalog.json"), "--mapping", str(tmp_path / "mapping.yaml"), "--xlsx", str(tmp_path / "isms.xlsx"), "--output", str(tmp_path / "again.json")])
    assert (tmp_path / "out.json").read_bytes() == (tmp_path / "again.json").read_bytes()


@pytest.mark.parametrize("status", ["draft_needs_auditor_review", "user_review_in_progress", "user_reviewed_pending_auditor"])
def test_allowed_mapping_statuses(tmp_path, status):
    assert build(tmp_path, {**GOOD, "status": status})["isms_p_mapping"]["status"] == status


@pytest.mark.parametrize("wrapper, message", [
    ({**GOOD, "status": "auditor_reviewed"}, "mapping status must be one of"),
    ({**GOOD, "status": "user_reviewed"}, "mapping status must be one of"),
    ({k: v for k, v in GOOD.items() if k != "status"}, "mapping status must be one of"),
    ({k: v for k, v in GOOD.items() if k != "status_label"}, "status_label is required"),
    ({**GOOD, "unchecked_notes": {"3.1.1-1": "이미 매핑된 코드"}}, "unchecked_notes codes are not unchecked chapter-3 items: 3.1.1-1"),
    ({**GOOD, "unchecked_notes": {"9.9.9-9": "없는 코드"}}, "unchecked_notes codes are not unchecked chapter-3 items: 9.9.9-9"),
])
def test_build_rejects_bad_status_and_notes(tmp_path, wrapper, message):
    catalog_path, mapping_path, xlsx_path = write_inputs(tmp_path, wrapper=wrapper)
    output = tmp_path / "out.json"
    with pytest.raises(SystemExit) as error:
        importer.main(["--catalog", str(catalog_path), "--mapping", str(mapping_path), "--xlsx", str(xlsx_path), "--output", str(output)])
    assert message in str(error.value) and not output.exists()


def test_real_seed_mapping_has_status_label_and_chapter_3_unchecked_list():
    """저장소의 실제 매핑 파일·엑셀: 허용 상태, 사람이 읽는 라벨, 1·2장 코드 없음, 3.1.3-3 은 A3-01 에 매핑(배치 6·7 Q2)."""
    from app import config

    catalog = config.catalog()
    mapping = catalog["isms_p_mapping"]
    assert mapping["status"] in importer.MAPPING_STATUSES and "인증심사원 검토 전" in mapping["status_label"] and "인증심사원 검토 완료" not in mapping["status_label"]
    unchecked = catalog["isms_p_unchecked"]
    codes = [item["code"] for item in unchecked]
    assert codes == sorted(codes, key=importer.code_sort_key) and all(code.startswith("3.") for code in codes)
    assert not set(codes) & set(catalog["isms_p_definitions"])
    # 2026-11-21 사용자 결정(배치 6·7 Q2): 3.1.3-3(주민등록번호 대체가입수단)은 A3-01 질의·매핑으로 옮겨 미점검 목록에 없다.
    assert "3.1.3-3" not in codes and "3.1.3-3" in catalog["isms_p_definitions"]
    a3_01 = next(rule for rule in importer.iter_rules(catalog["case_rules"]) if importer.rule_id_of(rule) == "A3-01")
    assert "3.1.3-3" in a3_01["isms_p_controls"] and any("제24조의2제3항" in question for question in a3_01["audit_questions"])
    # R2-a 완료(배치 6·7): 사용자 검토 완료 상태, 인증심사원 검토 전.
    assert mapping["status"] == "user_reviewed_pending_auditor" and mapping["status_label"] == "사용자 검토 완료(인증심사원 검토 전)"
    assert all(item["check_item"] for item in unchecked)


# 카탈로그 버전 장부(2026-11-22): seed 카탈로그 내용이 바뀌었는데 catalog_version(rule_version)이 그대로면 실패한다.
def test_built_catalog_version_matches_ledger_and_seed_content():
    built = json.loads((importer.ROOT / "backend" / "data" / "privacy_compliance_rule_catalog_v1.1.json").read_text(encoding="utf-8"))
    ledger = yaml.safe_load(importer.LEDGER.read_text(encoding="utf-8"))["versions"]
    seed = importer.SEED / "privacy_compliance_rule_catalog_v1.0.json"
    assert built["catalog_version"] == importer.CATALOG_VERSION
    assert ledger[importer.CATALOG_VERSION] == importer.sha256(seed), "seed 카탈로그 내용이 바뀌었는데 CATALOG_VERSION 이 그대로다 — 버전을 올리고 장부에 적는다"
    assert built["build_info"]["sources"][seed.name] == importer.sha256(seed), "카탈로그를 다시 빌드하지 않았다(python scripts/import_isms_p_xlsx.py)"


def test_version_check_fails_when_content_changed_but_version_same(tmp_path):
    ledger = tmp_path / "ledger.yaml"
    ledger.write_text("versions:\n  \"9.9.9\": " + "a" * 64 + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="버전.*그대로|그대로"):
        importer.check_catalog_version("b" * 64, ledger, "9.9.9")
    with pytest.raises(SystemExit, match="없습니다"):
        importer.check_catalog_version("b" * 64, ledger, "9.9.8")
    importer.check_catalog_version("a" * 64, ledger, "9.9.9")  # 같으면 통과
