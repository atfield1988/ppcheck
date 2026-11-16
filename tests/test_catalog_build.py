from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from openpyxl import Workbook

import import_isms_p_xlsx as importer


def write_inputs(tmp_path: Path, mapping_override: dict | None = None) -> tuple[Path, Path, Path]:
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
    paths[1].write_text(yaml.safe_dump(mapping, allow_unicode=True), encoding="utf-8")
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
