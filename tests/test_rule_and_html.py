from __future__ import annotations

import hashlib
import json
import re

import pytest

from app import config
from app.services import case_router, html_remediator, rule_engine, slot_detector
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
    specific = make_block([line.replace("제휴사 등", "주식회사 가나다페이") for line in THIRD_PARTY], checked=False)
    assert status_of(rule_engine.evaluate([specific]), "C3-02") == "conforming"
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
        assert set(result["placeholders"]) == {"recipient", "provision_purpose", "refusal_right"}
        assert "[입력 필요: 제공받는 자]" in html


def test_every_rule_is_evaluated_and_manual_rules_never_conform():
    rules = config.catalog_rules()
    specs = config.patterns()["rule_checks"]
    manual = {rule["rule_id"] for rule in rules if rule["automation_level"] == "manual"}
    assert len(rules) == 72 and len(manual) == 22
    assert set(specs) == {rule["rule_id"] for rule in rules} - manual
    assert {check["type"] for spec in specs.values() for check in spec["checks"]} <= set(rule_engine.CHECKS)
    used_phrases = {name for spec in specs.values() for check in spec["checks"] for key in ("patterns", "require") for name in check.get(key, [])}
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
    assert status_of(findings, "C1-02") == "violation" and status_of(findings, "CMN-02-01") == "violation"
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
    assert len(summary) == 36 and list(summary) == sorted(summary, key=lambda code: [int(p) for p in code.replace("-", ".").split(".")])
    statuses = {f["status"] for f in findings if "3.3.1-2" in f["isms_p_controls"]}
    assert {"deficient", "conforming"} <= statuses and summary["3.3.1-2"]["status"] == "deficient"
    assert summary["3.3.1-2"]["title"] == "개인정보 제3자 제공" and summary["3.3.1-2"]["check_item"]
    assert summary["3.1.3-1"]["status"] == "not_applicable" and summary["3.1.3-1"]["finding_count"] == 0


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
    assert status_of(rule_engine.evaluate([make_block(lines[:5])]), "CMN-02-02") == "needs_review"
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
        assert "법률명·기간·기산점을 적어야 합니다" in finding["reason"]
        assert "보유·이용 기간은 시행령 제17조제3항의 중요한 내용, 표준 개인정보 보호지침 제11조제2항 취지, 검수 기준" in finding["reason"]
        assert "(표준 개인정보 보호지침 제11조제2항)" not in finding["reason"]
    if expected != "needs_review":
        assert "이용 목적이 달성되는 시점(파기 시점)이 특정되는지" not in finding["audit_questions"]


PURPOSE_ACHIEVED_QUESTION = "이용 목적이 달성되는 시점(파기 시점)이 특정되는지"


@pytest.mark.parametrize("retention, expected, gaps", [
    # 목적 달성을 파기 시점으로 삼는 문구 단독 → 확인필요(2026-11-19 사용자 결정, 통합 안내서 2025.7. 고지 양식 예시 문구)
    ("이용 목적이 달성된 경우 지체 없이 파기", "needs_review", []),
    ("서비스 개선 건의 의견수렴 및 회신 등 이용 목적이 달성된 경우에는 지체없이 파기", "needs_review", []),
    ("수집·이용 목적 달성 시까지", "needs_review", []),
    ("목적 달성 후 지체 없이 파기", "needs_review", []),
    ("이용 목적이 달성되면 지체 없이 파기", "needs_review", []),
    # '또는'으로 양호 부분과 섞이면 확인필요
    ("회원 탈퇴 시까지 또는 이용 목적이 달성된 경우 지체 없이 파기", "needs_review", []),
    # '또는'으로 미흡 부분과 섞이면 미흡이 이기고 질의는 남는다
    ("이용 목적이 달성된 경우 지체 없이 파기 또는 2년", "deficient", ["기산점"]),
    ("이용 목적 달성 시까지 또는 법령에 따른 보존기간", "deficient", ["법률명", "기간", "기산점"]),
])
def test_retention_purpose_achieved_needs_review(retention, expected, gaps):
    block = make_block(["[선택] 개인정보 수집·이용 동의", "수집 목적: 이벤트 안내", "수집 항목: 이름", f"보유 및 이용 기간: {retention}"], checked=False)
    assert rule_engine.retention_gaps(retention) == gaps
    assert rule_engine.purpose_achieved_parts(retention)
    finding = next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == "CMN-03-01")
    assert finding["status"] == expected, (retention, finding["reason"])
    assert PURPOSE_ACHIEVED_QUESTION in finding["audit_questions"]
    assert "통합 안내서」(2025.7.)의 고지 양식 예시" in finding["reason"] and "글자만으로 특정되는지 알 수 없어" in finding["reason"]
    assert finding["evidence"][-1]["quote"].endswith(retention)
    if gaps:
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
    "서비스 개선 건의 의견수렴 및 회신 등 이용 목적이 달성된 경우에는 지체없이 파기",
    "처리 목적 종료 등 이용 목적이 달성된 경우 지체 없이 파기",
    # 이벤트가 '목적 달성' 뒤에 있으면 같은 부분의 앞이 아니므로 B가 아니다
    "이용 목적이 달성된 경우 지체 없이 파기(경품 발송 완료)",
    # C: 대등 나열 → 확인필요(미흡 아님)
    "목적 달성 시 또는 회원 탈퇴 시까지",
])
def test_retention_purpose_achieved_without_event_stays_needs_review(retention):
    assert [kind for _, kind in rule_engine.purpose_achieved_kinds(retention)] == ["undetermined"]
    finding = _retention_finding(retention)
    assert finding["status"] == "needs_review", (retention, finding["reason"])
    assert PURPOSE_ACHIEVED_QUESTION in finding["audit_questions"] and EXTRA_PERIOD_QUESTION not in finding["audit_questions"]
    assert "통합 안내서」(2025.7.)의 고지 양식 예시" in finding["reason"] and "글자만으로 특정되는지 알 수 없어" in finding["reason"]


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
