from __future__ import annotations

import hashlib
import json
import re

import pytest

from app import config
from app.services import case_router, html_remediator, report, rule_engine, slot_detector
from app.services.case_router import BlockView
from app.services.textnorm import compact, phrase


def make_block(lines, checked=..., index=0, features=None, confidence=0.99):
    """lines: 문자열 목록. checked: 체크박스 상태(생략하면 컨트롤 없음)."""
    features = features or {}
    texts = []
    for row, text in enumerate(lines):
        texts.append({
            "id": f"b{index}-t{row}", "asset_id": "asset-0", "page_index": 0, "kind": "text", "text": text, "confidence": confidence,
            "bbox": [80.0, 40.0 + row * 50, 80.0 + len(text) * 24, 70.0 + row * 50], "vy1": 40.0 + row * 50, "vy2": 70.0 + row * 50,
            "visual_features": {"is_emphasized": False, "font_scale_ratio": 1.0, **features.get(row, {})},
        })
    controls = []
    if checked is not ...:
        controls.append({"id": f"b{index}-c0", "asset_id": "asset-0", "page_index": 0, "kind": "control", "text": "", "confidence": 1.0, "bbox": [40.0, 40.0, 70.0, 70.0], "vy1": 40.0, "vy2": 70.0, "visual_features": {"checked": checked, "control_type": "checkbox"}})
    view = BlockView(id=f"block-{index}", index=index, texts=texts, controls=controls, header=texts[0])
    view.slots = slot_detector.merge_manual(slot_detector.detect_slots(texts, 1000), [])
    return case_router.route(view)


def status_of(findings, rule_id, block_id=None):
    matches = [f for f in findings if f["rule_id"] == rule_id and (block_id is None or f["consent_block_id"] == block_id)]
    assert matches, rule_id
    return rule_engine.worst([f["status"] for f in matches])


THIRD_PARTY = ["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 제휴사 등", "제공 목적: 제휴 서비스 안내", "제공 항목: 이름, 휴대전화번호", "제공받는 자의 보유 및 이용 기간: 제공일로부터 1년", "동의를 거부할 권리가 있으며 거부하셔도 서비스 이용이 가능합니다."]


def test_rrn_with_checkbox_is_violation():
    block = make_block(["[필수] 주민등록번호 수집·이용 동의", "수집 항목: 주민등록번호", "수집 목적: 본인 확인"], checked=False)
    assert block.case_ids[0] == "A-3" and block.areas[0] == "rrn"
    findings = rule_engine.evaluate([block])
    finding = next(f for f in findings if f["rule_id"] == "A3-02")
    assert finding["status"] == "violation" and finding["isms_p_controls"] == ["3.1.3-1"]
    assert any(item["quote"].startswith("수집 항목") for item in finding["evidence"])
    assert status_of(findings, "A3-01") == "needs_review"


def test_vague_recipient_is_deficient_with_traceable_evidence():
    block = make_block(THIRD_PARTY, checked=False)
    assert block.type == "C" and block.case_ids == ["C-3"]
    assert block.slots["recipient"]["value"] == "제휴사 등"
    finding = next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == "C3-02")
    assert finding["status"] == "deficient"
    assert finding["evidence"][0] == {"asset_id": "asset-0", "page_index": 0, "bbox": block.texts[1]["bbox"], "quote": "제공받는 자: 제휴사 등", "region_id": "b0-t1", "kind": "region"}
    specific = make_block([line.replace("제휴사 등", "주식회사 가나다페이(02-1234-5678)") for line in THIRD_PARTY], checked=False)
    assert status_of(rule_engine.evaluate([specific]), "C3-02") == "conforming"
    # 배치 4 Q6(2026-11-21): 연락처가 없으면 확인필요
    no_contact = make_block([line.replace("제휴사 등", "주식회사 가나다페이") for line in THIRD_PARTY], checked=False)
    assert status_of(rule_engine.evaluate([no_contact]), "C3-02") == "needs_review"
    assert not phrase("vague_recipient").search(compact("제휴사 등록 절차 안내"))


def test_results_are_deterministic():
    def run():
        blocks = [make_block(THIRD_PARTY, checked=False), make_block(["[필수] 개인정보 수집·이용 동의", "수집 목적: 회원 관리"], checked=True, index=1)]
        findings = rule_engine.evaluate(blocks)
        return json.dumps({"findings": findings, "summary": rule_engine.rollup(findings)}, ensure_ascii=False, sort_keys=True)

    first, second = run(), run()
    assert first == second and hashlib.sha256(first.encode()).hexdigest() == hashlib.sha256(second.encode()).hexdigest()
    html = [html_remediator.render("C-3", {"recipient": "주식회사 가나다"})["html"] for _ in range(2)]
    assert html[0].encode("utf-8") == html[1].encode("utf-8")


@pytest.mark.parametrize("case_id, template, has_checkbox", [("A-1", "type_a_notice.html", False), ("B-2", "type_b_mandatory.html", True), ("C-3", "type_c_optional.html", True), ("A-3", "type_a_notice.html", False), ("C-5", "type_c_optional.html", True)])
def test_generated_html(case_id, template, has_checkbox):
    result = html_remediator.render(case_id, {"retention_period": "회원 탈퇴 시까지", "items": "<script>alert(1)</script>", "purpose": "회원 관리"})
    html = result["html"]
    assert result["template"] == template
    assert not re.search(r"<input[^>]*\bchecked\b", html) and ("type=\"checkbox\"" in html) == has_checkbox
    assert "<script" not in html and "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "검토 후 사용" in html and f"rule {config.RULE_VERSION}" in html and "http" not in html
    if case_id != "A-3" and case_id[0] != "A":
        assert 'class="legal-emphasis"' in html
    for key in result["placeholders"]:
        assert "[입력 필요:" in html
    if case_id == "C-3":
        assert set(result["placeholders"]) == {"recipient", "recipient_contact", "provision_purpose", "refusal_right"}
        assert "[입력 필요: 제공받는 자]" in html


def test_every_rule_is_evaluated_and_manual_rules_never_conform():
    rules = config.catalog_rules()
    specs = config.patterns()["rule_checks"]
    manual = {rule["rule_id"] for rule in rules if rule["automation_level"] == "manual"}
    # 기대값 변경(2026-12-07 사용자 결정 ⑦, 외부 감사 S3-15·S4-14·MD-F03): 점검이 없던 partial 규칙 A9-01·C8-02 를 manual 로 → 21 → 23
    assert len(rules) == 72 and len(manual) == 23  # B2-02 manual → partial(2026-11-24 결정 6)
    assert set(specs) == {rule["rule_id"] for rule in rules} - manual
    assert {check["type"] for spec in specs.values() for check in spec["checks"]} <= set(rule_engine.CHECKS)
    used_phrases = {name for spec in specs.values() for check in spec["checks"] for key in ("patterns", "require", "unless") for name in check.get(key, [])}
    assert used_phrases <= set(config.patterns()["phrases"])

    screens = [
        [make_block(THIRD_PARTY, checked=False)],
        [make_block(["[선택] 마케팅 정보 수신 동의", "문자, 전자우편으로 광고성 정보를 수신합니다."], checked=False)],
        [make_block(["개인정보 처리 위탁 안내", "수탁자: 주식회사 배송", "위탁 업무: 상품 배송"])],
        [make_block(["[필수] 개인정보 국외 이전 동의", "이전되는 국가: 미국"], checked=False)],
        [],
    ]
    for blocks in screens:
        findings = rule_engine.evaluate(blocks)
        assert {f["rule_id"] for f in findings} == {rule["rule_id"] for rule in rules}
        for finding in findings:
            assert finding["status"] in rule_engine.STATUS_PRIORITY and finding["reason"]
            if finding["rule_id"] in manual:
                assert finding["status"] in ("needs_review", "not_applicable")
                if finding["status"] == "needs_review":
                    assert finding["audit_questions"] and finding["evidence_required"]
    assert all(f["status"] == "not_applicable" for f in rule_engine.evaluate([]))


def test_case_matrix_matches_catalog():
    catalog_matrix = {}
    for row in config.catalog()["classification_matrix"]:
        for kind in "ABC":
            catalog_matrix.setdefault(row["area"], {}).setdefault(kind, set()).update(row[kind])
    ours = {}
    areas = config.patterns()["areas"]
    for name, row in config.patterns()["case_matrix"].items():
        for kind in "ABC":
            ours.setdefault(areas[name]["area"], {}).setdefault(kind, set()).update(row[kind])
    assert ours == catalog_matrix
    all_cases = {case["case_id"] for case in config.catalog()["cases"]}
    assert {c for row in config.patterns()["case_matrix"].values() for kind in "ABC" for c in row[kind]} == all_cases
    for case_id in all_cases:
        assert html_remediator.field_plan(case_id)


def test_routing_false_positives_and_multiple_cases():
    healthy = make_block(["[선택] 건강한 서비스 이용을 위한 개인정보 수집·이용 동의", "수집 목적: 건강한 커뮤니티 운영"], checked=False)
    assert "sensitive" not in healthy.areas and healthy.case_ids == ["C-1"]
    real = make_block(["[선택] 민감정보 수집·이용 동의", "수집 항목: 건강정보, 병력"], checked=False)
    assert real.areas[0] == "sensitive" and real.case_ids[0] == "C-2"

    both = make_block(["[선택] 개인정보 제3자 제공 및 국외 이전 동의", "제공받는 자: ABC Inc.", "이전되는 국가: 미국"], checked=False)
    assert both.primary_case == "C-6" and both.case_ids == ["C-6", "C-3"]
    findings = rule_engine.evaluate([both])
    assert status_of(findings, "C6-01") == "deficient" and status_of(findings, "C3-01") == "deficient"
    assert status_of(findings, "CMN-05-03") == "deficient"

    mandatory_general = make_block(["[필수] 개인정보 수집·이용 동의", "수집 목적: 고객 만족도 조사", "수집 항목: 이름", "보유 및 이용 기간: 탈퇴 시까지"], checked=False)
    assert mandatory_general.case_ids == ["A-1"] and mandatory_general.routing_notes
    assert status_of(rule_engine.evaluate([mandatory_general]), "CMN-01-01") == "needs_review"

    notice = make_block(["개인정보 처리 위탁 안내", "수탁자: 주식회사 배송", "위탁 업무: 상품 배송"])
    assert notice.type == "A" and notice.case_ids == ["A-6"]
    assert status_of(rule_engine.evaluate([notice]), "CMN-04-01") == "not_applicable"


CMN_05_02_TABLE = {  # (checked, capture_state) → 상태. 검수자 확정 판정 표(docs/meetings/decisions.md 2026-11-18)
    (True, "initial"): "violation", (True, "unknown"): "needs_review", (True, "after_interaction"): "needs_review",
    (False, "initial"): "conforming", (False, "unknown"): "conforming", (False, "after_interaction"): "needs_review",
    (None, "initial"): "needs_review", (None, "unknown"): "needs_review", (None, "after_interaction"): "needs_review",
}


@pytest.mark.parametrize(("checked", "state"), sorted(CMN_05_02_TABLE, key=lambda key: (str(key[0]), key[1])))
def test_preselected_checkbox_table(checked, state):
    findings = rule_engine.evaluate([make_block(THIRD_PARTY, checked=checked)], {0: state})
    finding = next(f for f in findings if f["rule_id"] == "CMN-05-02")
    assert finding["status"] == CMN_05_02_TABLE[(checked, state)]
    question = "이 캡처는 사용자가 조작하기 전의 최초 진입 화면입니까?"
    assert (question in finding["audit_questions"]) == (checked is True and state == "unknown")
    if checked is True and state == "after_interaction":
        assert finding["evidence_required"][0] == "브라우저 초기 상태 스크린샷" and "초기 상태를 판단할 수 없습니다" in finding["reason"]
    if checked is False and state == "after_interaction":
        assert "처음 체크돼 있던 것을 해제했을 수 있어" in finding["reason"]
    if checked is None:
        assert "판정할 수 없습니다" in finding["reason"]
    if finding["status"] != "conforming":
        assert finding["evidence"][0]["region_id"] == "b0-c0"
    # 카탈로그 증빙 목록은 줄지 않는다(순서만 앞으로).
    catalog_rule = next(rule for rule in config.catalog_rules() if rule["rule_id"] == "CMN-05-02")
    assert set(finding["evidence_required"]) == set(catalog_rule["evidence_required"]) and len(finding["evidence_required"]) == len(catalog_rule["evidence_required"])
    summary = {entry["control_id"]: entry["status"] for entry in rule_engine.rollup(findings)}
    assert rule_engine.STATUS_PRIORITY.index(summary["3.1.1-2"]) <= rule_engine.STATUS_PRIORITY.index(finding["status"])
    if finding["status"] == "violation":
        assert summary["3.1.1-2"] == "violation"


def test_preselected_checkbox_uses_each_controls_page_and_rolls_up_worst():
    block = make_block(THIRD_PARTY, checked=True)
    second = {**block.controls[0], "id": "b0-c1", "page_index": 1, "visual_features": {"checked": False, "control_type": "checkbox"}}
    block.controls.append(second)
    status = lambda states: next(f for f in rule_engine.evaluate([block], states) if f["rule_id"] == "CMN-05-02")
    assert status({0: "initial", 1: "after_interaction"})["status"] == "violation"  # 위반 > 확인필요
    mixed = status({0: "unknown", 1: "after_interaction"})
    assert mixed["status"] == "needs_review" and [item["region_id"] for item in mixed["evidence"]] == ["b0-c0", "b0-c1"]
    assert status({0: "unknown", 1: "initial"})["status"] == "needs_review"  # 체크된 컨트롤은 표시 없는 캡처에 있다
    assert status({1: "initial"})["status"] == "needs_review"  # 표시가 없는 페이지는 unknown
    assert status({0: "bogus"})["status"] == "needs_review"  # 알 수 없는 값도 unknown 으로 읽는다


def test_capture_states_match_api_enum_and_patterns():
    import typing

    from app.schemas.dto import CaptureState

    assert set(typing.get_args(CaptureState)) == set(rule_engine.CAPTURE_STATES)
    check = next(c for c in config.patterns()["rule_checks"]["CMN-05-02"]["checks"] if c["type"] == "checkbox")
    assert set(check["by_capture_state"]) == set(rule_engine.CAPTURE_STATES)
    catalog_rule = next(rule for rule in config.catalog_rules() if rule["rule_id"] == "CMN-05-02")
    for cells in check["by_capture_state"].values():
        for cell in cells.values():
            assert cell["status"] in rule_engine.STATUS_PRIORITY
            assert set(cell.get("evidence_required", [])) <= set(catalog_rule["evidence_required"])  # 카탈로그에 있는 증빙만


def test_checkbox_emphasis_coercion_marketing_and_low_confidence():
    # 검수자 확정(2026-11-18): 체크됨 × 표시 없음 = 확인필요(사전 선택 의심), 체크됨 × 최초 진입 표시 = 위반.
    checked = make_block(THIRD_PARTY, checked=True)
    finding = next(f for f in rule_engine.evaluate([checked]) if f["rule_id"] == "CMN-05-02")
    assert finding["status"] == "needs_review" and "사전 선택 의심" in finding["reason"]
    assert "이 캡처는 사용자가 조작하기 전의 최초 진입 화면입니까?" in finding["audit_questions"]
    assert finding["evidence"][0]["region_id"] == "b0-c0"
    initial = next(f for f in rule_engine.evaluate([checked], {0: "initial"}) if f["rule_id"] == "CMN-05-02")
    assert initial["status"] == "violation" and "검수자가 최초 진입 상태로 표시함" in initial["reason"]
    assert initial["evidence"][0]["region_id"] == "b0-c0"
    assert status_of(rule_engine.evaluate([make_block(THIRD_PARTY, checked=None)]), "CMN-05-02") == "needs_review"
    assert status_of(rule_engine.evaluate([make_block(THIRD_PARTY, checked=False)]), "CMN-05-02") == "conforming"
    assert status_of(rule_engine.evaluate([make_block(THIRD_PARTY)]), "CMN-05-02") == "not_applicable"

    plain = make_block(THIRD_PARTY, checked=False)
    assert status_of(rule_engine.evaluate([plain]), "CMN-04-01") == "deficient"
    emphasized = make_block(THIRD_PARTY, checked=False, features={1: {"is_emphasized": True}, 2: {"is_emphasized": True}, 4: {"is_emphasized": True}})
    assert status_of(rule_engine.evaluate([emphasized]), "CMN-04-01") == "conforming"
    small = make_block(THIRD_PARTY, checked=False, features={4: {"font_scale_ratio": 0.7}})
    assert status_of(rule_engine.evaluate([small]), "CMN-03-02") == "deficient"

    coerced = make_block(["[선택] 개인정보 수집·이용 동의", "수집 목적: 이벤트", "동의하지 않으면 회원가입이 불가합니다."], checked=False)
    findings = rule_engine.evaluate([coerced])
    # 2026-11-20 사용자 결정 Q5: 같은 블록에 Case 규칙(C1-02)이 있으면 CMN-02-01 은 같은 문구를 다시 세지 않는다(기본 확인필요 + 사유에 C1-02 안내).
    assert status_of(findings, "C1-02") == "violation" and status_of(findings, "CMN-02-01") == "needs_review"
    assert "C1-02 규칙에서 판정" in next(f for f in findings if f["rule_id"] == "CMN-02-01")["reason"]
    assert status_of(findings, "C1-01") == "deficient"

    marketing = make_block(["[필수] 마케팅 활용 및 광고성 정보 수신 동의", "마케팅 활용을 위해 문자, 전자우편으로 광고성 정보를 전송합니다."], checked=False)
    findings = rule_engine.evaluate([marketing])
    assert marketing.case_ids == ["C-5"]
    assert status_of(findings, "C5-08") == "violation" and status_of(findings, "C5-01") == "deficient" and status_of(findings, "C5-03") == "needs_review"
    unlabeled = make_block(["[선택] 혜택 알림 수신 동의", "문자 수신에 동의합니다."], checked=False)
    assert status_of(rule_engine.evaluate([unlabeled]), "C5-02") == "deficient"

    blurry = make_block(THIRD_PARTY, checked=False, confidence=0.4)
    finding = next(f for f in rule_engine.evaluate([blurry]) if f["rule_id"] == "C3-02")
    assert finding["status"] == "needs_review" and "OCR 신뢰도" in finding["reason"]


def test_slots_table_layouts_and_manual_priority():
    def cell(identifier, text, x, y):
        return {"id": identifier, "asset_id": "a", "page_index": 0, "kind": "text", "text": text, "confidence": 0.99, "bbox": [x, y, x + len(text) * 22, y + 30], "vy1": y, "vy2": y + 30, "visual_features": {}}

    header_table = [cell("h1", "수집 목적", 40, 100), cell("h2", "수집 항목", 320, 100), cell("h3", "보유 및 이용 기간", 600, 100),
                    cell("v1", "회원 관리", 40, 150), cell("v2", "이름, 연락처", 320, 150), cell("v3", "탈퇴 시까지", 600, 150)]
    slots = {slot["slot_type"]: slot for slot in slot_detector.detect_slots(header_table, 1000)}
    assert slots["purpose"]["value"] == "회원 관리" and slots["items"]["value"] == "이름, 연락처" and slots["retention_period"]["value"] == "탈퇴 시까지"
    assert slots["retention_period"]["region_ids"] == ["h3", "v3"]

    key_value = [cell("k1", "제공받는 자", 40, 100), cell("w1", "주식회사 가나다", 320, 100), cell("k2", "이전되는 국가", 40, 150), cell("w2", "미국", 320, 150),
                 cell("k3", "보유기간 3년", 40, 200), cell("s1", "귀하는 동의를 거부할 권리가 있습니다.", 40, 250)]
    slots = {slot["slot_type"]: slot for slot in slot_detector.detect_slots(key_value, 1000)}
    assert slots["recipient"]["value"] == "주식회사 가나다" and slots["overseas_country"]["value"] == "미국"
    assert slots["retention_period"]["value"] == "3년" and "refusal_right" in slots
    assert "purpose" not in {slot["slot_type"] for slot in slot_detector.detect_slots([cell("x", "수집 목적 달성 후 지체 없이 파기합니다", 40, 100)], 1000)}

    merged = slot_detector.merge_manual(list(slots.values()), [{"slot_type": "recipient", "value": "주식회사 다라마", "region_ids": ["w1"], "source": "manual"}])
    assert merged["recipient"]["value"] == "주식회사 다라마" and merged["recipient"]["source"] == "manual"


def test_rollup_uses_priority():
    block = make_block(THIRD_PARTY, checked=False)
    findings = rule_engine.evaluate([block])
    summary = {item["control_id"]: item for item in rule_engine.rollup(findings)}
    # 매핑된 코드 37개(배치 6·7 Q2: A3-01 에 3.1.3-3 추가로 36 → 37).
    assert len(summary) == 37 and list(summary) == sorted(summary, key=lambda code: [int(p) for p in code.replace("-", ".").split(".")])
    statuses = {f["status"] for f in findings if "3.3.1-2" in f["isms_p_controls"]}
    assert {"deficient", "conforming"} <= statuses and summary["3.3.1-2"]["status"] == "deficient"
    assert summary["3.3.1-2"]["title"] == "개인정보 제3자 제공" and summary["3.3.1-2"]["check_item"]
    assert summary["3.1.3-1"]["status"] == "not_applicable" and summary["3.1.3-1"]["finding_count"] == 0


def _finding(rule_id, status, block, page=0, codes=("3.3.1-2",)):
    evidence = [{"page_index": page, "bbox": [0, 0, 1, 1], "kind": "region", "region_id": "r"}] if page is not None else []
    return {"rule_id": rule_id, "status": status, "consent_block_id": block, "isms_p_controls": list(codes), "evidence": evidence}


def test_rollup_deciding_findings():
    """코드 상태를 결정한 판정만 deciding_findings 에 담고, 목록은 (블록 번호, 규칙 ID) 순이다."""
    blocks = {"b1": {"number": 1, "title": "필수 동의"}, "b2": {"number": 2, "title": "선택 동의"}}
    # 같은 코드에 미흡 블록과 적합 블록이 섞임 → 미흡인 판정만 결정 판정
    mixed = [_finding("B2-01", "conforming", "b1"), _finding("C3-01", "deficient", "b2", page=1), _finding("A6-01", "deficient", "b2", page=1), _finding("A6-02", "needs_review", "b1")]
    item = rule_engine.rollup(mixed, blocks)[0]
    assert item["status"] == "deficient"
    assert item["deciding_findings"] == [
        {"rule_id": "A6-01", "status": "deficient", "block_number": 2, "block_title": "선택 동의", "pages": [2]},
        {"rule_id": "C3-01", "status": "deficient", "block_number": 2, "block_title": "선택 동의", "pages": [2]},
    ]
    assert item["other_rule_ids"] == ["A6-02", "B2-01"] and item["rule_ids"] == ["A6-01", "A6-02", "B2-01", "C3-01"]
    # 위반과 미흡이 섞임 → 위반만
    both = [_finding("CMN-05-02", "deficient", "b1"), _finding("A3-02", "violation", "b2"), _finding("CMN-01-01", "violation", "b1")]
    item = rule_engine.rollup(both, blocks)[0]
    assert item["status"] == "violation" and [(d["block_number"], d["rule_id"]) for d in item["deciding_findings"]] == [(1, "CMN-01-01"), (2, "A3-02")]
    assert item["other_rule_ids"] == ["CMN-05-02"]
    # 적합·해당없음뿐이면 그 상태의 판정이 담긴다. 블록·근거가 없는 판정은 block_number=None, pages=[]
    only_ok = rule_engine.rollup([_finding("X-01", "conforming", "b1"), _finding("X-02", "not_applicable", None, page=None)], blocks)[0]
    assert only_ok["status"] == "conforming" and [d["rule_id"] for d in only_ok["deciding_findings"]] == ["X-01"] and only_ok["other_rule_ids"] == ["X-02"]
    none_only = rule_engine.rollup([_finding("X-02", "not_applicable", None, page=None)], blocks)[0]
    assert none_only["status"] == "not_applicable" and none_only["deciding_findings"] == [{"rule_id": "X-02", "status": "not_applicable", "block_number": None, "block_title": "", "pages": []}]
    # blocks 를 주지 않으면 기존 필드만(result_hash 에 들어가는 요약이 그대로)
    assert "deciding_findings" not in rule_engine.rollup(mixed)[0]


def test_consent_used_where_a_notice_is_required():
    """계약 이행·법령상 의무가 목적이면 동의가 아니라 안내문으로 제공해야 한다(검수 기준)."""
    def basis(lines):
        return status_of(rule_engine.evaluate([make_block(lines, checked=False)]), "CMN-01-01")

    assert basis(["[필수] 개인정보 수집·이용 동의", "수집 목적: 물품구매계약 이행 및 배송", "수집 항목: 이름"]) == "deficient"
    assert basis(["[필수] 개인정보 수집·이용 동의", "수집 목적: 법령상 의무 준수", "수집 항목: 이름"]) == "deficient"
    assert basis(["[필수] 개인정보 수집·이용 동의", "수집 목적: 고객 만족도 조사", "수집 항목: 이름"]) == "needs_review"
    # 검수 기준: 회원가입 단계의 처리(가입 의사 확인·회원 관리·본인 확인)는 계약 이행 → 안내문 대상
    assert basis(["[필수] 개인정보 수집·이용 동의", "수집 목적: 회원 식별 및 회원 관리", "수집 항목: 이름"]) == "deficient"
    assert basis(["[필수] 개인정보 수집·이용 동의", "수집 목적: 회원가입 의사 확인", "수집 항목: 이름"]) == "deficient"
    # 고유식별정보: 법령상 의무가 목적에 있으면(계약 이행과 함께여도) 안내 대상이다. 계약 이행만이면 별도 동의가 필요하다.
    mixed = ["[필수] 고유식별정보 수집·이용 동의", "수집 목적: 물품구매계약 이행 및 관계법령상 의무 준수", "수집 항목: 여권번호", "동의를 거부하실 수 있습니다."]
    finding = next(f for f in rule_engine.evaluate([make_block(mixed, checked=False)]) if f["rule_id"] == "CMN-01-01")
    assert finding["status"] == "deficient" and "계약 이행과 법령상 의무" in finding["reason"]
    assert "'안내'로 바꾸고" in finding["reason"] and "법적 근거 열" in finding["reason"] and "동의 거부권 문구는 삭제" in finding["reason"]
    assert basis(["[필수] 고유식별정보 수집·이용 동의", "수집 목적: 법령상의 이행", "수집 항목: 여권번호"]) == "deficient"
    # 계약 이행 예외는 일반 개인정보에만 적용된다: 고유식별정보·민감정보는 계약 이행 목적이어도 별도 동의가 맞다.
    for title, item in (("고유식별정보", "여권번호"), ("민감정보", "건강정보")):
        finding = next(f for f in rule_engine.evaluate([make_block([f"[필수] {title} 수집·이용 동의", "수집 목적: 물품구매계약 이행", f"수집 항목: {item}"], checked=False)]) if f["rule_id"] == "CMN-01-01")
        assert finding["status"] == "needs_review" and "계약 이행 예외가 적용되지 않습니다" in finding["reason"] and "별도 동의" in finding["reason"]
    # 주민등록번호는 계약 이행으로도, 동의로도 수집할 수 없다.
    rrn = rule_engine.evaluate([make_block(["[필수] 개인정보 수집·이용 동의", "수집 목적: 물품구매계약 이행", "수집 항목: 주민등록번호"], checked=False)])
    assert status_of(rrn, "A3-02") == "violation"
    # 제3자 제공: 법령에 따른 자료제출이면 동의 대상이 아니다. 제휴 목적 제공은 동의 대상이다.
    assert basis(["[필수] 개인정보 제3자 제공 동의", "제공받는 자: 관세청", "제공 목적: 관세청 자료제출 요구 시 제공"]) == "deficient"
    assert basis(THIRD_PARTY) == "needs_review"
    assert basis(["[선택] 마케팅 정보 수신 동의", "수집 목적: 계약 이행 고객 대상 혜택 안내"]) == "needs_review"


def test_recipient_retention_label_and_over_emphasis():
    wrong = [line.replace("제공받는 자의 보유 및 이용 기간", "보유 기간") for line in THIRD_PARTY]
    finding = next(f for f in rule_engine.evaluate([make_block(wrong, checked=False)]) if f["rule_id"] == "C3-01")
    assert finding["status"] == "deficient" and "제공받는 자의 보유·이용 기간" in finding["reason"] and finding["evidence"][0]["quote"].startswith("보유 기간")
    assert status_of(rule_engine.evaluate([make_block(THIRD_PARTY, checked=False)]), "C3-01") == "conforming"
    assert "제공받는 자의 보유 및 이용 기간" in html_remediator.render("C-3", {})["html"]
    assert "제공받는 자의 보유" not in html_remediator.render("C-1", {})["html"]

    lines = ["[선택] 고유식별정보 수집·이용 동의", "수집 목적: 본인 확인", "수집 항목: 여권번호, 주민등록번호", "보유 및 이용 기간: 1년"]
    important_only = make_block(lines, checked=False, features={2: {"is_emphasized": True}, 3: {"is_emphasized": True}})
    assert status_of(rule_engine.evaluate([important_only]), "CMN-04-01") == "conforming"
    with_purpose = make_block(lines, checked=False, features={1: {"is_emphasized": True}, 2: {"is_emphasized": True}, 3: {"is_emphasized": True}})
    finding = next(f for f in rule_engine.evaluate([with_purpose]) if f["rule_id"] == "CMN-04-01")
    assert finding["status"] == "deficient" and "강조 대상이 아닌 내용이 강조 표시되어 있습니다: 수집·이용 목적" in finding["reason"]
    # 주민등록번호 항목도 강조 대상으로 본다.
    rrn_plain = make_block(["[필수] 개인정보 제3자 제공 동의", "제공받는 자: 관세청", "제공 항목: 주민등록번호"], checked=False, features={1: {"is_emphasized": True}})
    assert "민감정보·고유식별정보 항목" in next(f for f in rule_engine.evaluate([rrn_plain]) if f["rule_id"] == "CMN-04-01")["reason"]
    # 제3자 제공의 제공 목적은 중요한 내용이므로 강조해도 된다.
    provision = make_block(THIRD_PARTY, checked=False, features={1: {"is_emphasized": True}, 2: {"is_emphasized": True}, 4: {"is_emphasized": True}})
    assert status_of(rule_engine.evaluate([provision]), "CMN-04-01") == "conforming"


def test_vague_retention_contradiction_and_legal_basis_advice():
    lines = ["고유식별 정보 수집·이용 동의", "목적: 본인 확인", "항목: 여권번호", "보유 기간: 회원탈퇴 시 또는 관계 법령에 따른 보존기간",
             "동의를 거부하실 수 있으나, 동의하지 않을 경우 회원 서비스 이용이 불가능합니다.", "단, 여권번호는 가입 이후 MY페이지에서 추가 입력하실 수 있습니다."]
    findings = rule_engine.evaluate([make_block(lines)])
    assert status_of(findings, "CMN-03-01") == "deficient"
    clash = next(f for f in findings if f["rule_id"] == "CMN-02-02")
    assert clash["status"] == "deficient" and "상충" in clash["reason"] and len(clash["evidence"]) == 2
    # 상충 문장이 없으면: 사실상 필수(B형) + 거부권 + 대상이 구체적인 불이익('회원 서비스 이용이 불가능') → 화면 기준 적합(2026-11-24 결정 8, 이전 기대값은 기본 확인필요)
    assert status_of(rule_engine.evaluate([make_block(lines[:5])]), "CMN-02-02") == "conforming"
    assert status_of(rule_engine.evaluate([make_block([line.replace("회원탈퇴 시 또는 관계 법령에 따른 보존기간", "회원 탈퇴 후 30일") for line in lines])]), "CMN-03-01") == "conforming"

    notice = ["[안내] 개인정보 수집·이용", "항목: 이름", "목적: 계약 이행", "보유 기간: 5년", "법적 근거: 관계 법령"]
    advice = next(f for f in rule_engine.evaluate([make_block(notice)]) if f["rule_id"] == "A1-02")
    assert advice["status"] == "needs_review" and "구체적인 법률명" in advice["reason"]
    named = [line.replace("관계 법령", "전자상거래법 제6조") for line in notice]
    assert status_of(rule_engine.evaluate([make_block(named)]), "A1-02") == "conforming"


def test_notice_html_gets_a_legal_basis_column():
    assert html_remediator.notice_case_for(["sensitive", "general"]) == "A-2" and html_remediator.notice_case_for(["general"]) == "A-1"
    assert html_remediator.notice_case_for(["rrn", "third_party"]) == "A-3" and html_remediator.notice_case_for(["third_party"]) == "A-4"
    detected = {"purpose": "물품구매계약 이행 및 관계법령상 의무 준수", "items": "국적", "retention_period": "거래 종료일로부터 5년"}
    basis = html_remediator.suggest_legal_basis("A-1", detected)
    assert "제15조제1항제4호(계약의 체결 및 이행)" in basis and "제15조제1항제2호(관계 법령상 의무 준수)" in basis and "[입력 필요: 구체적인 법률명·조항]" in basis
    assert html_remediator.suggest_legal_basis("A-1", {"purpose": "고객 만족도 조사"}) == ""
    assert "제15조제1항제4호" in html_remediator.suggest_legal_basis("A-1", {"purpose": "회원 식별"})
    assert "제24조제1항제2호" in html_remediator.suggest_legal_basis("A-2", detected)
    result = html_remediator.render("A-1", {}, {**detected, "legal_basis": basis})
    assert "처리의 법적 근거(조항·구체적 법률명)" in result["html"] and 'type="checkbox"' not in result["html"] and "거부" not in result["html"]
    assert result["placeholders"] == ["legal_basis"]  # 개별 법률명은 지어내지 않고 입력 칸으로 남긴다
    filled = html_remediator.render("A-1", {"legal_basis": "전자상거래법 제6조"}, detected)
    assert filled["placeholders"] == [] and "전자상거래법 제6조" in filled["html"]


@pytest.mark.parametrize("retention, expected, gaps", [
    # 기간만 단독 기재 → 취약
    ("2년", "deficient", ["기산점"]),
    ("5년간 보유 후 파기", "deficient", ["기산점"]),
    # 법령명 + 기간만 → 취약(보완 필요)
    ("관세법에 따라 2년 보관", "deficient", ["기산점"]),
    ("전자상거래법에 따라 계약 기록 5년", "deficient", ["기산점"]),
    # 법령 보존인데 법률명·기간이 없음
    ("법령에 따른 보존기간", "deficient", ["법률명", "기간", "기산점"]),
    ("관계 법령에서 정한 기간까지", "deficient", ["법률명", "기간", "기산점"]),
    ("전자상거래법에 따른 보존기간", "deficient", ["기간", "기산점"]),
    ("관계 법령에 따라 거래 종료일로부터 5년", "deficient", ["법률명"]),
    ("회원탈퇴 시(5일 이내 삭제) 또는 법령에 따른 보존기간", "deficient", ["법률명", "기간", "기산점"]),
    # 기산점 + 기간 → 양호
    ("수집·이용 동의일로부터 2년", "conforming", []),
    ("물품 인도일로부터 2년", "conforming", []),
    ("거래 종료일로부터 5년", "conforming", []),
    ("회원 탈퇴 후 30일", "conforming", []),
    ("회원탈퇴 시(5일 이내 삭제) 또는 「전자상거래 등에서의 소비자보호에 관한 법률」 제6조에 따라 거래 종료일로부터 5년", "conforming", []),
    ("관세법에 따라 수입신고 수리일부터 5년", "conforming", []),
    # 사유 종료 시점 → 양호
    ("회원 탈퇴 시까지", "conforming", []),
    ("동의 철회 시까지", "conforming", []),
])
def test_retention_needs_start_point_and_statute(retention, expected, gaps):
    block = make_block(["[선택] 개인정보 수집·이용 동의", "수집 목적: 이벤트 안내", "수집 항목: 이름", f"보유 및 이용 기간: {retention}"], checked=False)
    assert rule_engine.retention_gaps(retention) == gaps
    finding = next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == "CMN-03-01")
    assert finding["status"] == expected, (retention, finding["reason"])
    if gaps:
        assert finding["reason"].startswith("보유기간이 불명확합니다") and finding["evidence"][-1]["quote"].endswith(retention)
    if gaps == ["기산점"] and "법" not in retention:
        assert "기간만 적혀 있고 기산점이 없어" in finding["reason"]
    if gaps == ["기산점"] and "법" in retention:
        assert "보완 필요" in finding["reason"]
    if "법률명" in gaps:
        # 근거 표기(2026-11-19 사용자 결정): 시행령 제17조제3항 + 표준지침 제11조제2항 '취지' + 검수 기준. 지침이 기간·기산점을 직접 요구하는 것처럼 쓰지 않는다.
        # 기대 문구 변경(2026-12-07, 외부 감사 S2-17): 동의 블록의 법률명·기간·기산점 요구는 검수 기준이라 권고 문체
        assert "법률명·기간·기산점을 함께 적을 것을 권고합니다" in finding["reason"]
        assert "보유·이용 기간은 시행령 제17조제3항의 중요한 내용, 표준 개인정보 보호지침 제11조제2항 취지, 검수 기준" in finding["reason"]
        assert "(표준 개인정보 보호지침 제11조제2항)" not in finding["reason"]
    if expected != "needs_review":
        assert "이용 목적이 달성되는 시점(파기 시점)이 특정되는지" not in finding["audit_questions"]


PURPOSE_ACHIEVED_QUESTION = "이용 목적이 달성되는 시점(파기 시점)이 특정되는지"


# 2026-12-13 기대값 변경(근거: 2026-12-12 사용자 결정 — '목적 달성 시 파기'·목적 달성과 만료 이벤트 대등 나열은 양호, 패턴 1.0.84,
# docs/meetings/decisions.md). 2026-11-19 결정의 '확인필요'(needs_review + 질의)였던 8건을 적합(질의 없음)으로 바꿨다. 미흡 부분과 섞인 2건은 미흡 그대로이고 목적 달성 질의만 빠진다.
@pytest.mark.parametrize("retention, expected, gaps", [
    # 목적 달성을 파기 시점으로 삼는 문구 단독 → 적합(2026-12-12 사용자 결정, 통합 안내서 2025.7. 고지 양식 예시 문구. 2026-11-19 결정은 확인필요)
    ("이용 목적이 달성된 경우 지체 없이 파기", "conforming", []),
    # '의견수렴 및 회신 등'은 B 확장으로 양호가 됐다(2026-11-19 사용자 결정, test_retention_concrete_event_with_purpose_achieved_is_conforming). 업무 행위가 없는 같은 꼴은 A 유지
    ("서비스 개선 등 이용 목적이 달성된 경우에는 지체없이 파기", "conforming", []),
    ("수집·이용 목적 달성 시까지", "conforming", []),
    ("목적 달성 후 지체 없이 파기", "conforming", []),
    ("이용 목적이 달성되면 지체 없이 파기", "conforming", []),
    # '또는'으로 양호 부분과 섞여도 두 부분 모두 양호 → 적합(2026-12-12, 대등 나열)
    ("회원 탈퇴 시까지 또는 이용 목적이 달성된 경우 지체 없이 파기", "conforming", []),
    # '또는'으로 미흡 부분과 섞이면 미흡(목적 달성 질의는 2026-12-12부터 없음)
    ("이용 목적이 달성된 경우 지체 없이 파기 또는 2년", "deficient", ["기산점"]),
    ("이용 목적 달성 시까지 또는 법령에 따른 보존기간", "deficient", ["법률명", "기간", "기산점"]),
])
def test_retention_purpose_achieved_needs_review(retention, expected, gaps):
    # 함수 이름은 이력 추적을 위해 그대로 둔다(2026-12-13: 기대값은 적합/미흡, 2026-12-12 사용자 결정)
    block = make_block(["[선택] 개인정보 수집·이용 동의", "수집 목적: 이벤트 안내", "수집 항목: 이름", f"보유 및 이용 기간: {retention}"], checked=False)
    assert rule_engine.retention_gaps(retention) == gaps
    assert rule_engine.purpose_achieved_parts(retention)
    finding = next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == "CMN-03-01")
    assert finding["status"] == expected, (retention, finding["reason"])
    assert PURPOSE_ACHIEVED_QUESTION not in finding["audit_questions"]
    assert "글자만으로 특정되는지 알 수 없어" not in finding["reason"]
    if gaps:
        assert finding["evidence"][-1]["quote"].endswith(retention)
        assert finding["reason"].startswith("보유기간이 불명확합니다")


@pytest.mark.parametrize("retention", ["회원 탈퇴 시까지", "동의 철회 시까지", "회원탈퇴 시(5일 이내 삭제)", "거래 종료일로부터 5년", "2년", "목적에 따라 다름"])
def test_retention_purpose_achieved_pattern_is_narrow(retention):
    assert rule_engine.purpose_achieved_parts(retention) == []



EXTRA_PERIOD_QUESTION = "목적 달성 후 추가 보유 기간의 사유가 수집·이용 목적 등에서 확인되는지, 목적 달성 시점(기산점)이 특정되는지"


def _retention_finding(retention):
    block = make_block(["[선택] 개인정보 수집·이용 동의", "수집 목적: 이벤트 안내", "수집 항목: 이름", f"보유 및 이용 기간: {retention}"], checked=False)
    return next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == "CMN-03-01")


@pytest.mark.parametrize("retention", [
    # B: 구체적 만료·완료 이벤트가 함께 적힌 목적 달성 문구 → 양호(2026-11-19 사용자 결정)
    "경품 발송 완료 후 지체 없이 파기",
    "문의 답변 회신 완료 후 지체 없이 파기",
    "회원 탈퇴 등 이용 목적 달성 시 지체 없이 파기",
    "경품 발송 완료 등 이용 목적이 달성된 경우 지체 없이 파기",
    "문의 답변 회신 완료 등 목적 달성 시 지체 없이 파기",
    "멤버십 해지 등 이용 목적 달성 시까지",
    "동의 철회 등 수집·이용 목적이 달성된 경우 지체 없이 파기",
    # B 확장: 구체적 업무 행위 + 등 + 이용 목적 달성 → 양호(2026-11-19 사용자 결정, 결정문 예시 원문)
    "서비스 개선 건의 의견수렴 및 회신 등 이용 목적이 달성된 경우에는 지체없이 파기",
    "의견수렴 및 회신 등 이용 목적이 달성된 경우 지체없이 파기",
    "경품 발송 등 이용 목적이 달성된 경우 지체 없이 파기",
    "문의 답변 등 목적 달성 시 지체 없이 파기",
    "당첨금 지급 등 수집·이용 목적이 달성된 경우 지체 없이 파기",
    "상품 배송 등의 이용 목적이 달성된 경우 지체 없이 파기",
    "경품 추첨 등 목적이 달성된 경우 파기",
    "대금 정산 및 환불 등 이용 목적이 달성된 경우 지체 없이 파기",
    "민원 처리 등 이용 목적이 달성된 경우 지체 없이 파기",
    # E: 기산점 + 기간 → 양호(보유 사유·길이 적정성은 룰로 보지 않음)
    "이벤트 종료일로부터 3개월",
])
def test_retention_concrete_event_with_purpose_achieved_is_conforming(retention):
    assert rule_engine.purpose_achieved_parts(retention) == []
    finding = _retention_finding(retention)
    assert finding["status"] == "conforming", (retention, finding["reason"])
    assert PURPOSE_ACHIEVED_QUESTION not in finding["audit_questions"] and EXTRA_PERIOD_QUESTION not in finding["audit_questions"]


@pytest.mark.parametrize("retention", [
    # 이벤트 패턴이 좁은지: 목적 달성만 있는 문장, '목적 달성 완료', 완료 명사 없는 '회신 등'은 B로 빠지지 않는다(A 유지)
    "이용 목적이 달성된 경우 지체 없이 파기",
    "목적 달성 시까지",
    "이용 목적 달성 완료 시 지체 없이 파기",
    "처리 목적 종료 등 이용 목적이 달성된 경우 지체 없이 파기",
    # B 확장의 경계: 업무 행위가 아닌 말 뒤의 '등'은 B로 넘기지 않는다(A 유지)
    "수집 등 이용 목적이 달성된 경우 지체 없이 파기",
    "서비스 제공 등 이용 목적이 달성된 경우 지체 없이 파기",
    "수집 목적 등이 달성된 경우 지체 없이 파기",
    "이용 목적 등이 달성된 경우 지체 없이 파기",
    "회원 관리 등 이용 목적이 달성된 경우 지체 없이 파기",
    "개인정보 처리 등 이용 목적이 달성된 경우 지체 없이 파기",
    "업무 처리 등 이용 목적이 달성된 경우 지체 없이 파기",
    "본인 확인 등 이용 목적이 달성된 경우 지체 없이 파기",
    # 계속되는 처리(광고 발송)나, 업무 행위가 '등' 바로 앞이 아닌 경우도 A 유지
    "광고 발송 등 이용 목적이 달성된 경우 지체 없이 파기",
    "혜택 안내 발송 등 이용 목적이 달성된 경우 지체 없이 파기",
    "회신 및 서비스 제공 등 이용 목적이 달성된 경우 지체 없이 파기",
    "회신 후 이용 목적이 달성된 경우 지체 없이 파기",
    # 이벤트가 '목적 달성' 뒤에 있으면 같은 부분의 앞이 아니므로 B가 아니다
    "이용 목적이 달성된 경우 지체 없이 파기(경품 발송 완료)",
    # C: 대등 나열(2026-12-12부터 적합)
    "목적 달성 시 또는 회원 탈퇴 시까지",
])
def test_retention_purpose_achieved_without_event_stays_needs_review(retention):
    # 2026-12-13 기대값 변경(근거: 2026-12-12 사용자 결정, 패턴 1.0.84): 분류('undetermined')는 그대로이고 판정은 확인필요 → 적합(질의 없음).
    # 18건 모두. 함수 이름은 이력 추적을 위해 그대로 둔다. 추가 기간이 붙은 'extra_period'는 아래 테스트대로 확인필요 유지.
    assert [kind for _, kind in rule_engine.purpose_achieved_kinds(retention)] == ["undetermined"]
    finding = _retention_finding(retention)
    assert finding["status"] == "conforming", (retention, finding["reason"])
    assert PURPOSE_ACHIEVED_QUESTION not in finding["audit_questions"] and EXTRA_PERIOD_QUESTION not in finding["audit_questions"]


@pytest.mark.parametrize("retention", ["목적 달성 후 1년", "이용 목적 달성 후 6개월간 보관 후 파기", "수집·이용 목적이 달성된 날로부터 30일"])
def test_retention_purpose_achieved_plus_period_needs_review_with_own_reason(retention):
    # D: 추상적 기산점(목적 달성) + 추가 기간 → 확인필요, A와 다른 사유·질의(2026-11-19 사용자 결정)
    assert rule_engine.retention_gaps(retention) == []
    assert [kind for _, kind in rule_engine.purpose_achieved_kinds(retention)] == ["extra_period"]
    finding = _retention_finding(retention)
    assert finding["status"] == "needs_review", (retention, finding["reason"])
    assert "구체적 만료 이벤트(기산점)가 추상적이며, 목적 달성 후 추가 보유 기간에 대한 사유가 수집·이용 목적 등 문맥상 확인되는지 검토" in finding["reason"]
    assert "통합 안내서」(2025.7.)의 고지 양식 예시" not in finding["reason"]
    assert EXTRA_PERIOD_QUESTION in finding["audit_questions"] and PURPOSE_ACHIEVED_QUESTION not in finding["audit_questions"]

def test_html_flags_unclear_retention():
    vague = html_remediator.render("A-1", {"retention_period": "회원 탈퇴 시 또는 법령에 따른 보존기간"})
    assert "[입력 필요: 구체적인 법률명, 보존 기간, 기산점(언제부터인지)]" in vague["html"] and "retention_period" in vague["placeholders"]
    period_only = html_remediator.render("A-1", {"retention_period": "2년"})
    assert "[입력 필요: 기산점(언제부터인지)]" in period_only["html"]
    clear = html_remediator.render("A-1", {"retention_period": "회원 탈퇴 시 또는 전자상거래법에 따라 거래 종료일로부터 5년"})
    assert "[입력 필요:" not in clear["html"].split("보유 및 이용 기간")[1].split("</tr>")[0] and "retention_period" not in clear["placeholders"]
    # 목적 달성 문구는 빠진 요소(법률명·기간·기산점)가 아니라 확인필요이므로 생성기는 새 보완 칸을 만들지 않는다. '또는'의 기간 부분만 기존대로 보완한다.
    achieved = html_remediator.render("A-1", {"retention_period": "이용 목적이 달성된 경우 지체 없이 파기"})
    assert "[입력 필요:" not in achieved["html"].split("보유 및 이용 기간")[1].split("</tr>")[0] and "retention_period" not in achieved["placeholders"]
    mixed = html_remediator.render("A-1", {"retention_period": "이용 목적이 달성된 경우 지체 없이 파기 또는 2년"})
    assert "[입력 필요: 기산점(언제부터인지)]" in mixed["html"]


def test_unmeasurable_emphasis_and_search_area_evidence():
    lines = ["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 주식회사 가나다", "제공 목적: 배송", "제공 항목: 이름", "제공받는 자의 보유 및 이용 기간: 제공일로부터 1년", "동의를 거부할 권리가 있습니다."]
    tiny = make_block(lines, checked=False, features={1: {"is_emphasized": True}, 2: {"is_emphasized": True}, 4: {"font_height_px": 9.0}})
    tiny.texts[4]["bbox"] = [80.0, 240.0, 105.0, 252.0]  # '1년' 크기의 작은 값 셀
    tiny.slots = slot_detector.merge_manual(slot_detector.detect_slots(tiny.texts, 1000), [])
    tiny.slots["retention_period"]["region_ids"] = [tiny.texts[4]["id"]]
    finding = next(f for f in rule_engine.evaluate([tiny]) if f["rule_id"] == "CMN-04-01")
    assert finding["status"] == "needs_review" and "판정할 수 없습니다" in finding["reason"]
    tiny.texts[4]["corrected"] = True  # 검수자가 확인한 영역은 판정 가능으로 본다
    assert status_of(rule_engine.evaluate([tiny]), "CMN-04-01") == "deficient"

    missing = next(f for f in rule_engine.evaluate([make_block(["[선택] 개인정보 수집·이용 동의", "수집 목적: 이벤트"], checked=False)]) if f["rule_id"] == "C1-01")
    area = [item for item in missing["evidence"] if item["kind"] == "search_area"]
    assert missing["status"] == "deficient" and len(area) == 1 and area[0]["region_id"] is None
    assert area[0]["bbox"] == [40.0, 40.0, 80.0 + len("[선택] 개인정보 수집·이용 동의") * 24, 120.0]
    vague = next(f for f in rule_engine.evaluate([make_block(THIRD_PARTY, checked=False)]) if f["rule_id"] == "C3-02")
    assert all(item["kind"] == "region" for item in vague["evidence"])


@pytest.mark.parametrize("refusal, expected", [
    ("동의를 거부할 경우 마케팅/홍보 안내를 받을 수 없습니다.", ("C", "inferred")),
    ("동의를 거부하시는 경우에도 서비스는 이용하실 수 있습니다.", ("C", "inferred")),
    ("동의하지 않으면 회원가입이 불가합니다.", ("B", "inferred")),
    ("동의합니다", ("B", "assumed")),
])
def test_type_inferred_from_refusal_wording(refusal, expected):
    block = make_block(["개인정보 마케팅 활용을 위한 동의", "목적: 행사 안내", refusal])
    assert (block.type, block.type_source) == expected


@pytest.mark.parametrize("purpose, retention, expected", [
    ("멤버십 서비스 제공, 프로모션 참여 이력 관리", "회원 탈퇴 시까지", "needs_review"),          # 이력 관리 + 프로모션과 무관한 보유 → 확인필요
    ("멤버십 서비스 제공, 프로모션 참여 이력 관리", "프로모션 종료 시까지", "conforming"),        # 운영 범위·종료 시 파기
    ("프로모션 참여 접수, 당첨자 추첨 및 경품 지급", "경품 지급 완료 시까지", "conforming"),
    ("프로모션 참여 이력 분석을 통한 맞춤형 광고 발송", "회원 탈퇴 시까지", "deficient"),       # 마케팅 활용 → 선택 동의로 분리
    ("회원 관리", "회원 탈퇴 시까지", "conforming"),
])
def test_promotion_purposes_in_mandatory_consent(purpose, retention, expected):
    block = make_block(["[필수] 개인정보 수집·이용 동의", f"수집 목적: {purpose}", "수집 항목: 이름", f"보유 및 이용 기간: {retention}"], checked=False)
    assert "marketing" not in block.areas or "광고" in purpose
    finding = next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == "CMN-05-03")
    assert finding["status"] == expected, finding["reason"]
    if expected == "needs_review":
        assert any("다른 프로모션 기획" in question for question in finding["audit_questions"])


def test_unique_ids_in_general_consent_are_deficient_even_with_separate_consent():
    general = make_block(["[필수] 개인정보 수집·이용 동의", "수집 항목: 이름, 여권번호", "수집 목적: 회원 관리"], checked=False)
    separate = make_block(["[필수] 고유식별정보 수집·이용 동의", "수집 항목: 여권번호", "수집 목적: 본인 확인"], checked=False, index=1)
    finding = next(f for f in rule_engine.evaluate([general, separate]) if f["rule_id"] == "CMN-05-03" and f["consent_block_id"] == general.id)
    assert finding["status"] == "deficient" and "별도로 분리" in finding["reason"]


def test_item_tagged_detail_table_is_a_consent():
    block = make_block(["개인정보의 수집항목, 처리목적, 보유 및 이용기간", "[필수]", "이름, 아이디", "[필수]", "이메일", "처리목적", "본인확인, 회원관리"])
    assert (block.type, block.type_source) == ("B", "item_tags")


def test_notice_bound_blocks_do_not_require_a_refusal_clause():
    membership = make_block(["개인정보 수집 및 이용 동의 (필수)", "수집 목적: 회원가입 의사 확인, 회원 관리", "수집 항목: 이름, 이메일", "보유 및 이용 기간: 회원 탈퇴 시까지"], checked=False)
    findings = rule_engine.evaluate([membership])
    assert status_of(findings, "CMN-01-01") == "deficient" and status_of(findings, "CMN-02-02") != "deficient"
    survey = make_block(["[필수] 개인정보 수집·이용 동의", "수집 목적: 고객 만족도 조사", "수집 항목: 이름"], checked=False)
    assert status_of(rule_engine.evaluate([survey]), "CMN-02-02") == "deficient"


def test_notice_bound_cmn_02_02_skip_leaves_reason():
    """2026-11-19 사용자 결정: CMN-02-02 도 안내문 대상이라 거부권 점검을 건너뛸 때 B1-02 와 같은 사유를 남긴다(다른 문제가 없으면 해당없음)."""
    membership = make_block(["개인정보 수집 및 이용 동의 (필수)", "수집 목적: 회원가입 의사 확인, 회원 관리", "수집 항목: 이름, 이메일", "보유 및 이용 기간: 회원 탈퇴 시까지"], checked=False)
    findings = rule_engine.evaluate([membership])
    assert status_of(findings, "CMN-01-01") == "deficient"
    finding = next(f for f in findings if f["rule_id"] == "CMN-02-02")
    assert finding["status"] == "not_applicable" and finding["reason"] == NOTICE_SKIPPED_REFUSAL and finding["recommendation"] == ""
    assert finding["consent_block_id"] == membership.id and finding["evidence"]
    assert report.is_explained_not_applicable(finding)  # 보고서·CSV·판정표·화면에 사유와 함께 보인다
    # 거부권 문구가 있어도 안내문 대상이면 점검하지 않으므로 같은 사유다.
    with_refusal = make_block([*membership_lines(), "동의를 거부할 권리가 있으며 거부 시 회원가입이 제한됩니다."], checked=False)
    assert next(f for f in rule_engine.evaluate([with_refusal]) if f["rule_id"] == "CMN-02-02")["reason"] == NOTICE_SKIPPED_REFUSAL
    # 다른 점검(필수 동의 요구와 추후 입력 안내의 상충)에서 문제가 나오면 그 판정이 앞서고 건너뛴 사유는 뒤에 붙는다.
    clash = make_block([*membership_lines(), "동의하지 않으면 회원가입이 불가합니다.", "이메일은 가입 이후에도 입력할 수 있습니다."], checked=False)
    clash_findings = rule_engine.evaluate([clash])
    clash_finding = next(f for f in clash_findings if f["rule_id"] == "CMN-02-02")
    assert status_of(clash_findings, "CMN-01-01") == "deficient"
    assert clash_finding["status"] == "deficient" and "상충" in clash_finding["reason"] and clash_finding["reason"].endswith(NOTICE_SKIPPED_REFUSAL)
    # 안내문 대상이 아닌 필수 동의는 거부권 누락이 그대로 미흡이고 건너뛴 사유가 없다.
    survey = make_block(["[필수] 개인정보 수집·이용 동의", "수집 목적: 고객 만족도 조사", "수집 항목: 이름"], checked=False)
    survey_finding = next(f for f in rule_engine.evaluate([survey]) if f["rule_id"] == "CMN-02-02")
    assert survey_finding["status"] == "deficient" and NOTICE_SKIPPED_REFUSAL not in survey_finding["reason"]


def membership_lines() -> list[str]:
    return ["개인정보 수집 및 이용 동의 (필수)", "수집 목적: 회원가입 의사 확인, 회원 관리", "수집 항목: 이름, 이메일", "보유 및 이용 기간: 회원 탈퇴 시까지"]


# 2026-11-19 사용자 결정: 고지(A형 안내)에는 강조 의무가 없다(법 제22조제2항은 동의를 서면으로 받을 때의 의무).
NOTICE_A = ["개인정보 수집·이용 안내", "수집 목적: 물품 배송", "수집 항목: 이름, 여권번호", "보유 및 이용 기간: 거래 종료일로부터 5년", "법적 근거: 전자상거래법 제6조"]
EMPHASIS_RULES = ("CMN-04-01", "B1-02")


def test_notice_type_a_has_no_emphasis_duty():
    notice = make_block(NOTICE_A, index=0)
    assert notice.type == "A" and "sensitive" in notice.areas
    assert rule_engine.important_regions(notice)  # 보유기간·고유식별정보 행이 있고 강조는 없다
    alone = rule_engine.evaluate([notice])
    for rule_id in EMPHASIS_RULES:
        assert status_of(alone, rule_id) == "not_applicable"
    assert "강조(크기·색·굵기·밑줄)" not in " ".join(f["reason"] for f in alone)
    # B·C형 블록과 함께 있어도 A형 블록에는 강조 판정이 없고, B·C형의 강조 판정은 그대로다.
    optional = make_block(THIRD_PARTY, checked=False, index=1)
    mixed = rule_engine.evaluate([notice, optional])
    assert not [f for f in mixed if f["rule_id"] in EMPHASIS_RULES and f["consent_block_id"] == notice.id]
    assert status_of(mixed, "CMN-04-01", optional.id) == "deficient"
    sensitive_b = make_block(["[필수] 고유식별정보 수집·이용 동의", "수집 목적: 해외 배송 통관", "수집 항목: 여권번호", "보유 및 이용 기간: 수집일로부터 1년", "동의를 거부할 권리가 있으며 거부 시 해외 배송이 제한됩니다."], checked=False, index=2)
    assert "B-1" in sensitive_b.case_ids
    both = rule_engine.evaluate([notice, sensitive_b])
    assert status_of(both, "B1-02", sensitive_b.id) == "deficient" and status_of(both, "CMN-04-01", sensitive_b.id) == "deficient"


NOTICE_SKIPPED_EMPHASIS = "안내문 전환 대상이라 강조를 점검하지 않음. 동의를 유지한다면 강조 필요."
NOTICE_SKIPPED_REFUSAL = "안내문 전환 대상이라 동의 거부권 고지를 점검하지 않음(안내문으로 바꾸면 삭제 대상). 동의를 유지한다면 거부권 고지 필요."
NOTICE_IDENTIFIER_EMPHASIS = "법령상 근거로 안내문으로 전환하면 해당없음. 별도 동의를 유지한다면 이 항목은 강조해야 함: {labels} (근거: 시행령 제17조제3항제2호, 주민등록번호는 검수 기준)"   # 2차 의견 20: 확정 조문
NOTICE_IDENTIFIER_EMPHASIS_OK = "민감정보·고유식별정보 항목의 강조는 확인함. 그 밖의 항목은 안내문 전환 대상이라 강조를 점검하지 않음. 동의를 유지한다면 강조 필요."


def test_notice_bound_reasons_live_in_patterns():
    notice = config.patterns()["notice_bound"]
    assert notice["emphasis_skipped"] == NOTICE_SKIPPED_EMPHASIS and notice["skipped_slots"]["refusal_right"] == NOTICE_SKIPPED_REFUSAL
    assert notice["identifier_emphasis"] == NOTICE_IDENTIFIER_EMPHASIS and notice["identifier_emphasis_ok"] == NOTICE_IDENTIFIER_EMPHASIS_OK


def test_notice_bound_blocks_do_not_require_emphasis():
    """2026-11-19 사용자 결정: 안내문으로 바꿔야 하는 블록(CMN-01-01 미흡)에서는 거부권과 마찬가지로 강조 누락도 지적하지 않는다."""
    membership = make_block(["개인정보 수집 및 이용 동의 (필수)", "수집 목적: 회원가입 의사 확인, 회원 관리", "수집 항목: 이름, 이메일", "보유 및 이용 기간: 회원 탈퇴 시까지"], checked=False)
    findings = rule_engine.evaluate([membership])
    assert status_of(findings, "CMN-01-01") == "deficient"
    emphasis = next(f for f in findings if f["rule_id"] == "CMN-04-01")
    # 2026-11-19 사용자 결정: 건너뛴 강조 점검은 해당없음으로 두고 사유를 남긴다.
    assert emphasis["status"] == "not_applicable" and emphasis["reason"] == NOTICE_SKIPPED_EMPHASIS
    assert "강조(크기·색·굵기·밑줄)" not in emphasis["reason"] and "찾지 못했습니다" not in emphasis["reason"]
    assert emphasis["evidence"] and emphasis["consent_block_id"] == membership.id
    cmn0202 = next(f for f in findings if f["rule_id"] == "CMN-02-02")  # 거부권 점검도 건너뛰고 사유를 남긴다(2026-11-19 사용자 결정)
    assert cmn0202["status"] == "not_applicable" and cmn0202["reason"] == NOTICE_SKIPPED_REFUSAL
    # 고유식별정보 + 법령상 의무(안내문 대상): 여권번호 항목의 강조 누락은 예외로 계속 지적한다(2026-11-19 사용자 결정).
    legal_lines = ["[필수] 고유식별정보 수집·이용 동의", "수집 목적: 관계법령상 의무 준수", "수집 항목: 여권번호", "보유 및 이용 기간: 수집일로부터 1년", "동의를 거부할 권리가 있습니다."]
    legal_findings = rule_engine.evaluate([make_block(legal_lines, checked=False)])
    assert status_of(legal_findings, "CMN-01-01") == "deficient"
    for rule_id in ("CMN-04-01", "B1-02"):
        finding = next(f for f in legal_findings if f["rule_id"] == rule_id)
        assert finding["status"] == "deficient" and NOTICE_IDENTIFIER_EMPHASIS.format(labels="민감정보·고유식별정보 항목") in finding["reason"], finding["reason"]
        assert "강조(크기·색·굵기·밑줄)" not in finding["reason"] and NOTICE_SKIPPED_EMPHASIS not in finding["reason"]
        assert "여권번호" in " ".join(item["quote"] for item in finding["evidence"])
    # 여권번호 항목을 강조하면 점검한 부분은 적합이고, 남는 강조 점검(보유기간 등 일반 항목)은 건너뛴 사유만 남긴다.
    emphasised = rule_engine.evaluate([make_block(legal_lines, checked=False, features={2: {"is_emphasized": True}})])
    finding = next(f for f in emphasised if f["rule_id"] == "CMN-04-01")
    assert finding["status"] == "conforming" and finding["reason"] == NOTICE_IDENTIFIER_EMPHASIS_OK, finding["reason"]
    b102 = next(f for f in emphasised if f["rule_id"] == "B1-02")
    assert b102["status"] == "conforming" and b102["reason"] == NOTICE_SKIPPED_REFUSAL + " " + NOTICE_IDENTIFIER_EMPHASIS_OK
    # 민감·고유식별 항목 문구가 없는 안내문 대상 B-1 블록: 거부권 점검도 강조 점검도 건너뛰어 해당없음 + 두 사유.
    # 입력 변경(2026-12-24, 사용자 지시 A-4 SENSITIVE-VOCABULARY): 항목이 '장애 여부'였는데 이제 강조 대상 어휘에도 민감정보라 이 원리의 예가 아니다. '장애 여부'의 판정은 바로 아래에서 본다.
    disability = make_block(["[필수] 민감정보 수집·이용 동의", "수집 목적: 관계법령상 의무 준수", "수집 항목: 신체 특이사항", "보유 및 이용 기간: 수집일로부터 1년"], checked=False)
    assert "B-1" in disability.case_ids
    skipped = next(f for f in rule_engine.evaluate([disability]) if f["rule_id"] == "B1-02")
    assert skipped["status"] == "not_applicable" and skipped["reason"] == NOTICE_SKIPPED_REFUSAL + " " + NOTICE_SKIPPED_EMPHASIS and skipped["recommendation"] == ""
    assert skipped["consent_block_id"] == disability.id and skipped["evidence"]
    named = make_block(["[필수] 민감정보 수집·이용 동의", "수집 목적: 관계법령상 의무 준수", "수집 항목: 장애 여부", "보유 및 이용 기간: 수집일로부터 1년"], checked=False)
    named_finding = next(f for f in rule_engine.evaluate([named]) if f["rule_id"] == "B1-02")
    assert named_finding["status"] == "deficient" and NOTICE_IDENTIFIER_EMPHASIS.format(labels="민감정보·고유식별정보 항목") in named_finding["reason"], named_finding["reason"]
    # 안내문 대상이 아닌 필수 동의의 강조 누락은 그대로 미흡이다.
    survey = make_block(["[필수] 개인정보 수집·이용 동의", "수집 목적: 고객 만족도 조사", "수집 항목: 이름", "보유 및 이용 기간: 수집일로부터 1년"], checked=False)
    assert status_of(rule_engine.evaluate([survey]), "CMN-04-01") == "deficient"
    # 강조 과다(일반 목적·항목 강조)는 이 결정에 들어 있지 않아 안내문 대상 블록에서도 그대로 본다.
    over = make_block(["개인정보 수집 및 이용 동의 (필수)", "수집 목적: 회원가입 의사 확인, 회원 관리", "수집 항목: 이름, 이메일", "보유 및 이용 기간: 회원 탈퇴 시까지"], checked=False, features={1: {"is_emphasized": True}})
    over_finding = next(f for f in rule_engine.evaluate([over]) if f["rule_id"] == "CMN-04-01")
    assert over_finding["status"] == "deficient" and "강조 대상이 아닌 내용이 강조 표시되어 있습니다: 수집·이용 목적" in over_finding["reason"]


@pytest.mark.parametrize("lines", [
    ["[필수] 개인정보 수집·이용 동의", "수집 목적: 관계법령상 의무 준수", "수집 항목: 이름, 주민등록번호", "보유 및 이용 기간: 수집일로부터 1년"],
    ["[필수] 민감정보 수집·이용 동의", "수집 목적: 관계법령상 의무 준수", "수집 항목: 건강정보", "보유 및 이용 기간: 수집일로부터 1년"],
    ["[필수] 고유식별정보 수집·이용 동의", "수집 목적: 계약 이행 및 관계법령상 의무 준수", "수집 항목: 운전면허번호, 외국인등록번호", "보유 및 이용 기간: 수집일로부터 1년"],
])
def test_notice_bound_identifier_items_still_need_emphasis(lines):
    """2026-11-19 사용자 결정: 안내문 대상 블록이어도 민감정보·고유식별정보·주민등록번호 항목의 강조 누락은 미흡(일반 항목은 지적하지 않음)."""
    findings = rule_engine.evaluate([make_block(lines, checked=False)])
    assert status_of(findings, "CMN-01-01") == "deficient"
    finding = next(f for f in findings if f["rule_id"] == "CMN-04-01")
    assert finding["status"] == "deficient" and finding["reason"].startswith(NOTICE_IDENTIFIER_EMPHASIS.split("{labels}")[0]), finding["reason"]
    assert "보유 및 이용 기간" not in finding["reason"]  # 일반 항목(보유기간)의 강조 누락은 지적하지 않는다
    assert [item["quote"] for item in finding["evidence"]] == [lines[2]]


def test_notice_bound_b1_02_keeps_other_required_slots():
    """B1-02: 안내문 대상이면 거부권 누락만 건너뛰고 목적·항목·보유기간 누락은 그대로 미흡이다."""
    block = make_block(["[필수] 고유식별정보 수집·이용 동의", "수집 목적: 관계법령상 의무 준수", "수집 항목: 여권번호"], checked=False, features={2: {"is_emphasized": True}})
    assert "B-1" in block.case_ids
    findings = rule_engine.evaluate([block])
    assert status_of(findings, "CMN-01-01") == "deficient"
    b102 = next(f for f in findings if f["rule_id"] == "B1-02")
    assert b102["status"] == "deficient", b102["reason"]
    assert b102["reason"] == "필수 고지사항을 화면에서 찾지 못했습니다: 보유 및 이용 기간. 빠진 사항을 함께 적을 것을 권고합니다. (근거: 법 제15조제2항) " + NOTICE_SKIPPED_REFUSAL + " " + NOTICE_IDENTIFIER_EMPHASIS_OK
    # 안내문 대상이 아닌 필수 동의는 거부권 누락도 미흡이다.
    consent = make_block(["[필수] 고유식별정보 수집·이용 동의", "수집 목적: 해외 배송 통관", "수집 항목: 여권번호", "보유 및 이용 기간: 수집일로부터 1년"], checked=False, features={2: {"is_emphasized": True}, 3: {"is_emphasized": True}})
    consent_b102 = next(f for f in rule_engine.evaluate([consent]) if f["rule_id"] == "B1-02")
    assert consent_b102["status"] == "deficient" and consent_b102["reason"] == "필수 고지사항을 화면에서 찾지 못했습니다: 동의 거부권. 빠진 사항을 함께 적을 것을 권고합니다. (근거: 법 제15조제2항)"


# 2026-11-19 사용자 결정: 안내문(A형) 속 거부권·제공 선택·불이익 문구는 CMN-01-02 미흡.
@pytest.mark.parametrize("text", [
    "동의를 거부할 권리가 있습니다.",
    "동의를 거부하실 수 있으며, 거부 시 상담이 제한됩니다.",
    "귀하는 동의하지 않을 수 있습니다.",
    "동의하지 않으실 수 있으나 서비스 이용이 제한됩니다.",
    "정보주체는 개인정보를 기재하지 않을 수 있으며, 이 경우 상담이 어려울 수 있음",
    "연락처는 제공하지 않으실 수 있습니다.",
    "개인정보 제공을 거부할 수 있는 권리가 있습니다.",
    "제공을 거부하는 경우 서비스 이용이 제한될 수 있습니다.",
    "전화번호를 입력하지 않으시면 회신이 어려울 수 있습니다.",
    "미제공 시 이벤트 참여가 어려울 수 있습니다.",
    "필수 항목입니다. 거부 시 처리가 불가합니다.",
])
def test_notice_refusal_pattern_hits(text):
    assert phrase("notice_refusal").search(compact(text)), text


@pytest.mark.parametrize("text", [
    "회신이 늦어질 수 있습니다.",
    "법령에 따라 보관합니다.",
    "문의는 고객센터로 연락 주십시오.",
    "어려운 점이 있으면 연락 주십시오.",
    "본인 확인이 되지 않으면 처리가 어려울 수 있습니다.",
    "시스템 점검 시간에는 접속이 어려울 수 있습니다.",
    "광고성 정보 수신 거부 시 080-000-0000으로 연락 주십시오.",
    "수신을 거부하는 경우 무료 수신거부 번호를 이용하십시오.",
    "수신동의를 거부하시려면 설정에서 변경하십시오.",
    "회사는 정당한 사유가 있으면 열람 요구를 거부할 수 있습니다.",
    "처리정지 요구를 거부할 경우 그 사유를 알려드립니다.",
    "회사는 이용자의 동의 없이 개인정보를 제3자에게 제공하지 않습니다.",
    "관계 법령에 따라 보존할 필요가 있으면 파기하지 않을 수 있습니다.",
    "법 제15조제1항제4호에 따라 정보주체의 동의 없이 처리합니다.",
    "정보주체는 열람·정정·삭제·처리정지를 요구할 수 있습니다.",
])
def test_notice_refusal_pattern_ignores_ordinary_notice_sentences(text):
    assert not phrase("notice_refusal").search(compact(text)), text


NOTICE_BODY = ["수집 목적: 상담 회신", "수집 항목: 이름, 전화번호", "보유 및 이용 기간: 상담 종료일로부터 1년", "법적 근거: 개인정보 보호법 제15조제1항제4호"]
NOTICE_REFUSAL_REASON = "동의 대상과 구분되지 않아 동의 기반 처리로 오인될 수 있습니다(법 제22조제3항 취지, 검수 기준)"


@pytest.mark.parametrize("refusal", [
    "정보주체는 개인정보를 기재하지 않을 수 있으며, 이 경우 상담이 어려울 수 있음",
    "동의를 거부할 권리가 있으며 거부 시 상담이 제한됩니다.",
    "동의를 거부하실 수 있습니다.",
])
def test_notice_titled_document_with_refusal_wording_is_type_a_and_deficient(refusal):
    """(가) 제목이 '…안내'이고 제목에 '동의'가 없으며 동의 컨트롤이 없으면, 거부권·불이익 문장이 있어도 A형이고 CMN-01-02 미흡."""
    block = make_block(["개인정보 수집·이용 안내", *NOTICE_BODY, refusal])
    assert (block.type, block.type_source) == ("A", "notice_title")
    finding = next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == "CMN-01-02")
    assert finding["status"] == "deficient" and NOTICE_REFUSAL_REASON in finding["reason"]
    assert refusal in [item["quote"] for item in finding["evidence"]]
    # 같은 안내문에 거부권·불이익 문장이 없으면 지적하지 않는다.
    clean = make_block(["개인정보 수집·이용 안내", *NOTICE_BODY])
    assert clean.type == "A" and status_of(rule_engine.evaluate([clean]), "CMN-01-02") != "deficient"


@pytest.mark.parametrize("lines, checked", [
    (["개인정보 수집·이용 동의 안내", *NOTICE_BODY, "동의를 거부할 권리가 있습니다.", "□ 예 □ 아니오"], ...),
    (["개인정보 수집·이용 동의 안내", *NOTICE_BODY, "동의를 거부할 권리가 있습니다.", "□ 예", "□ 아니오"], ...),
    (["개인정보 수집·이용 동의 안내", *NOTICE_BODY, "동의를 거부할 권리가 있습니다.", "위 내용에 동의합니다"], False),
    # 제목이 '…안내'여도 동의 컨트롤이나 '…동의' 소제목이 있으면 동의 문서다(기존 확정 기준).
    (["개인정보 수집·이용 안내", *NOTICE_BODY, "동의를 거부할 권리가 있습니다."], False),
    (["개인정보 수집·이용 안내", "개인정보 제3자 제공 동의", *NOTICE_BODY, "동의를 거부할 권리가 있습니다."], ...),
])
def test_consent_titled_or_controlled_document_is_not_type_a(lines, checked):
    """(나) 제목에 '동의'와 '안내'가 함께 있고 □ 예 □ 아니오·동의 체크가 있는 문서는 A형이 아니라 동의 문서다."""
    block = make_block(lines, checked=checked)
    assert block.type in ("B", "C") and block.type_source != "notice_title", (block.type, block.type_source)
    assert "안내문에 동의 거부권" not in next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == "CMN-01-02")["reason"]


def test_small_text_applies_to_type_a_notice():
    """2026-11-19 사용자 결정: CMN-03-02(작은 글씨)는 A형에도 그대로 적용한다."""
    notice = make_block(NOTICE_A, features={3: {"font_scale_ratio": 0.7}})
    assert notice.type == "A"
    finding = next(f for f in rule_engine.evaluate([notice]) if f["rule_id"] == "CMN-03-02")
    assert finding["status"] == "deficient" and "작은 글씨로 표시되어 있습니다: 보유 및 이용 기간." in finding["reason"], finding["reason"]
    assert finding["consent_block_id"] == notice.id
    plain = next(f for f in rule_engine.evaluate([make_block(NOTICE_A)]) if f["rule_id"] == "CMN-03-02")
    assert plain["status"] == "conforming"


# 오류 1(평가용 첫 측정 원인, 개발용 합성 문구로 재현): 표·라벨 없는 문장형 안내문에서 목적·항목·보유기간을 뽑는다.
# 문장이 여러 줄로 줄바꿈되고 낱말이 줄 경계에서 잘린다('「개인정보' / '보호법」', '제품 모' / '델명').
SENTENCE_NOTICES = [
    (["고객 문의 접수 안내",
      "▸ 가나다몰은 고객 문의 접수 및 답변을 목적으로 기재해 주신 성명, 휴대전화번호, 문의 내용을 「개인정보",
      "보호법」 제15조제1항제4호에 따라 정보주체의 요청에 따른 조치를 위해 수집·이용합니다.",
      "▸ 해당 개인정보는 답변 회신 완료 후 지체 없이 파기할 예정입니다."],
     {"purpose": "고객 문의 접수 및 답변", "items": "성명, 휴대전화번호, 문의 내용", "retention_period": "답변 회신 완료 후 지체 없이 파기"}),
    (["A/S 접수 처리 안내",
      "· 라마전자 서비스센터는 제품 A/S 접수·처리 및 결과 안내를 목적으로 입력하신 이름, 연락처, 주소, 제품 모",
      "델명을 「개인정보 보호법」 제15조제1항제4호에 따라 수집·이용합니다.",
      "· 수집한 정보는 수리 완료일로부터 1년간 보관 후 파기합니다."],
     {"purpose": "제품 A/S 접수·처리 및 결과 안내", "items": "이름, 연락처, 주소, 제품 모델명", "retention_period": "수리 완료일로부터 1년간 보관 후 파기"}),
    (["상담 신청 처리 안내",
      "1. 마바사보험은 보험 상담 신청 접수 및 회신을 목적으로 개인정보를 수집합니다. 수집하는 개인정보 항목은 성명, 연",
      "락처, 상담 희망 시간입니다.",
      "2. 보유 기간은 상담 회신 완료 시까지입니다.",
      "3. 이 정보는 「개인정보 보호법」 제15조제1항제4호에 따라 처리합니다."],
     {"purpose": "보험 상담 신청 접수 및 회신", "items": "성명, 연락처, 상담 희망 시간", "retention_period": "상담 회신 완료 시까지"}),
]


@pytest.mark.parametrize("lines, expected", SENTENCE_NOTICES)
def test_sentence_notice_slots(lines, expected):
    block = make_block(lines)
    assert block.type == "A"
    for name, value in expected.items():
        assert compact(block.slots[name]["value"]) == compact(value), (name, block.slots.get(name))
        assert block.slots[name]["region_ids"]  # 원본 줄로 역추적된다
    assert "legal_basis" in block.slots
    findings = rule_engine.evaluate([block])
    assert status_of(findings, "A1-02") == "conforming"
    assert status_of(findings, "CMN-03-01") == "conforming"
    # 문장 절의 값은 라벨 칸이 없다. 줄을 넘는 값('제품 모' / '델명')은 걸친 줄을 모두 근거로 남긴다.
    for name in expected:
        assert rule_engine._slot_value_regions(block, name) == rule_engine._slot_regions(block, name)
    if "델명" in " ".join(lines):
        assert len(block.slots["items"]["region_ids"]) == 2


def test_sentence_notice_missing_retention_is_still_reported():
    lines = ["고객 문의 접수 안내", "▸ 가나다몰은 고객 문의 접수 및 답변을 목적으로 기재해 주신 성명, 연락처를 「개인정보 보호법」 제15조제1항제4호에 따라 수집·이용합니다."]
    block = make_block(lines)
    assert {"purpose", "items", "legal_basis"} <= set(block.slots) and "retention_period" not in block.slots
    finding = next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == "A1-02")
    # 배치 4 Q3(2026-11-21): 안내문의 보유기간 누락은 법정 필수(항목·법적 근거)가 아니라 권고 → 확인필요로 계속 보고한다.
    assert finding["status"] == "needs_review" and "보유 및 이용 기간" in finding["reason"] and "(권고)" in finding["reason"]


@pytest.mark.parametrize("line", [
    "회사는 고객의 개인정보를 소중히 여기며 관련 법령을 준수합니다.",
    "수집하는 개인정보를 안전하게 관리하기 위해 암호화하여 시스템에 보관합니다.",
    "회사는 개인정보를 안전하게 보관합니다.",
    "본 서비스는 다양한 목적으로 활용될 수 있습니다.",
    "개인정보는 다음의 목적으로 이용합니다.",
    "회원님이 입력하신 내용을 바탕으로 맞춤 서비스를 제공합니다.",
    "제공하신 정보를 확인한 뒤 연락드립니다.",
])
def test_sentence_clauses_ignore_general_description(line):
    block = make_block(["개인정보 보호 안내", line, "자세한 내용은 개인정보 처리방침을 참고하세요."])
    assert not {"purpose", "items", "retention_period"} & set(block.slots), block.slots


def test_sentence_clauses_do_not_override_table_slots():
    lines = ["[필수] 개인정보 수집·이용 동의", "회사는 상품 배송을 목적으로 기재해 주신 주소를 이용하며, 해당 개인정보는 배송 완료 후 3개월 보관 후 파기합니다.",
             "수집 목적: 회원 관리", "수집 항목: 이름, 연락처", "보유 및 이용 기간: 회원 탈퇴 시까지"]
    block = make_block(lines, checked=False)
    assert block.slots["purpose"]["value"] == "회원 관리" and block.slots["items"]["value"] == "이름, 연락처"
    assert block.slots["retention_period"]["value"] == "회원 탈퇴 시까지" and "layout" not in block.slots["retention_period"]


# 오류 2: 표 머리글·라벨 앞뒤의 장식 기호는 라벨 판정에서 떼어 낸다.
@pytest.mark.parametrize("text, expected", [
    ("→수집항목", "items"), ("➡ 수집 항목", "items"), ("▶ 수집항목", "items"), ("■ 이용 목적", "purpose"), ("□ 보유 및 이용 기간", "retention_period"),
    ("※ 보유기간", "retention_period"), ("· 수집 목적", "purpose"), ("- 수집 항목 -", "items"), ("* 제공받는 자", "recipient"), ("▷ 수집 항목 :", "items"),
])
def test_decorated_labels(text, expected):
    assert slot_detector.label_of(text) == expected


def test_decorated_labels_do_not_create_labels_from_symbols_or_sentences():
    for text in ("→", "■", "※", "▶ 회원 관리", "※ 동의를 거부할 수 있습니다", "▶ 수집 항목을 확인하세요"):
        assert slot_detector.label_of(text) is None, text
    # 장식 기호 뒤 '라벨 값' 한 줄
    assert slot_detector._split_inline("▶ 수집 목적 상품 배송") == ("purpose", "상품 배송")
    assert slot_detector._split_inline("■ 수집 항목: 이름, 연락처") == ("items", "이름, 연락처")


def test_decorated_header_table_fills_every_column():
    def cell(identifier, text, x, y):
        return {"id": identifier, "asset_id": "a", "page_index": 0, "kind": "text", "text": text, "confidence": 0.99, "bbox": [x, y, x + len(text) * 22, y + 30], "vy1": y, "vy2": y + 30, "visual_features": {}}

    table = [cell("h1", "▶ 수집항목", 40, 100), cell("h2", "■ 이용 목적", 320, 100), cell("h3", "※ 보유 및 이용 기간", 600, 100),
             cell("v1", "성명, 연락처", 40, 150), cell("v2", "상품 배송", 320, 150), cell("v3", "배송 완료 후 3개월", 600, 150)]
    slots = {slot["slot_type"]: slot for slot in slot_detector.detect_slots(table, 1000)}
    assert slots["items"]["value"] == "성명, 연락처" and slots["items"]["region_ids"] == ["h1", "v1"]
    assert slots["purpose"]["value"] == "상품 배송" and slots["retention_period"]["value"] == "배송 완료 후 3개월"
    # 머리글 정규화는 글자 체크 기호 판정('■ 동의')과 압축 텍스트의 □ 제거를 바꾸지 않는다.
    assert re.search(config.patterns()["markers"]["glyph_checked"], "■ 동의") and compact("□ 동의") == "동의"


# 오류 3: 정보주체가 먼저 요청한 문의·건의·민원·상담·A/S 의 접수·처리·회신은 계약 이행(법 제15조제1항제4호 후단) → 안내문 대상(2026-11-19 사용자 결정).
def _purpose_block(purpose, checked=False):
    return make_block(["[필수] 개인정보 수집·이용 동의", f"수집 목적: {purpose}", "수집 항목: 이름, 연락처", "보유 및 이용 기간: 수집일로부터 1년"], checked=checked)


@pytest.mark.parametrize("purpose", ["고객 문의 접수 및 답변", "A/S 접수·처리", "민원 처리 및 결과 회신", "건의 사항 접수 및 회신", "상담 신청 접수 및 처리", "불만 사항 처리 결과 안내"])
def test_request_response_purpose_is_notice_bound(purpose):
    findings = rule_engine.evaluate([_purpose_block(purpose)])
    finding = next(f for f in findings if f["rule_id"] == "CMN-01-01")
    assert finding["status"] == "deficient" and "제15조제1항제4호 후단" in finding["reason"] and "안내문" in finding["reason"]
    assert config.patterns()["nonconsent_basis"]["request"] in finding["reason"]  # 근거 문구는 yaml 에 있다
    # 연쇄: 안내문 대상이면 일반 항목의 강조 누락은 해당없음 + 사유(2026-11-19 사용자 결정)
    emphasis = next(f for f in findings if f["rule_id"] == "CMN-04-01")
    assert emphasis["status"] == "not_applicable" and emphasis["reason"] == NOTICE_SKIPPED_EMPHASIS
    assert next(f for f in findings if f["rule_id"] == "CMN-02-02")["reason"] == NOTICE_SKIPPED_REFUSAL
    assert "제15조제1항제4호 후단" in html_remediator.suggest_legal_basis("A-1", {"purpose": purpose})


@pytest.mark.parametrize("purpose", ["고객 만족도 조사", "설문 조사", "서비스 이용 행태 분석을 통한 서비스 개선", "신규 서비스 개발", "서비스 개선", "고객 요구 분석"])
def test_company_driven_purpose_is_not_request_response(purpose):
    assert not phrase("request_basis").search(compact(purpose))
    findings = rule_engine.evaluate([_purpose_block(purpose)])
    finding = next(f for f in findings if f["rule_id"] == "CMN-01-01")
    assert finding["status"] == "needs_review" and "후단" not in finding["reason"]  # 기존 판정(일반 개인정보 필수 동의 확인필요) 유지
    assert status_of(findings, "CMN-04-01") == "deficient"  # 안내문 대상이 아니므로 보유기간 강조 누락을 지적한다
    assert "후단" not in html_remediator.suggest_legal_basis("A-1", {"purpose": purpose})


def test_request_response_with_membership_keeps_both_bases():
    finding = next(f for f in rule_engine.evaluate([_purpose_block("회원 관리, 고객 문의 접수 및 답변")]) if f["rule_id"] == "CMN-01-01")
    assert finding["status"] == "deficient" and finding["reason"].startswith("처리 목적('회원 관리, 고객 문의 접수 및 답변')이 계약 이행(") and "후단" in finding["reason"]
    # 민감·고유식별정보에는 계약 이행 예외가 적용되지 않는다: 요청 응대 목적이어도 기존처럼 확인필요(별도 동의 필요).
    sensitive = make_block(["[필수] 고유식별정보 수집·이용 동의", "수집 목적: A/S 접수 및 처리", "수집 항목: 외국인등록번호"], checked=False)
    assert status_of(rule_engine.evaluate([sensitive]), "CMN-01-01") == "needs_review"
