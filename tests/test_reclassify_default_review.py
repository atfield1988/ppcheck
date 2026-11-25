"""규칙 ID 재분류(reclassified_from)와 B2-02 불가피성 기본 질의의 사유 단위 판정표 제외 — 2026-11-24 결정 7.

원리(유형 ID):
- b2_default_review_*: B2-02 사유가 '제공의 불가피성' 기본 질의(rule_checks.B2-02.pass_reason)뿐이면 '구체적 지적이 없는 기본 확인필요'로
  판정표·지표 행에서 뺀다. 규칙 단위가 아니라 사유 단위다(C5-05 방식) — 포괄 수령자 미흡, 링크·목록·연락처 확인필요는 남는다.
  판정이 기록된 행이라도 도구 사유가 기본 질의뿐이면 지표에서 빼고 제외 행으로 따로 센다.
- reclassified_*: 판정이 아니라 규칙 ID만 바뀐 행(유형 재분류)은 adjudicated 가 아니라 reclassified_from(원래 규칙)·reclassified_status(원래 상태)로
  적는다. 원래 규칙 ID가 카탈로그에 있어야 하고, 지금 규칙과 달라야 하며, 같은 블록에 원래 규칙 행이 남아 있으면 안 되고,
  상태가 원래와 같아야 한다(다르면 판정이 바뀐 것이므로 adjudicated). adjudicated 와 함께 쓰지 않는다.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from app.services import accuracy
from test_b2_recipient import b2, b2_findings


# ---- b2_default_review ----------------------------------------------------------------------------------------
@pytest.mark.parametrize("recipient, excluded", [
    ("고객님이 선택하신 설치 업체", True),          # 정보주체 선택형 → 불가피성 기본 질의뿐 → 제외
    ("협력업체 등", False),                        # 포괄 수령자 미흡 → 남음
    ("주식회사 바른설치", False),                  # 연락처 없음 확인필요 → 남음
    ("협력업체(전체 목록은 홈페이지 참조)", False),  # 링크·목록 확인필요 → 남음
])
def test_b2_default_review_reason_unit(recipient, excluded):
    view, findings = b2(recipient)
    (finding,) = b2_findings(findings, view)
    assert accuracy.is_default_review(finding) is excluded, (finding["status"], finding["reason"], finding["reason_codes"])


def _analysis(status: str, reason: str, codes: list[str]) -> dict:
    return {"order": {"b0": 1}, "titles": {1: "[필수] 개인정보 제3자 제공 동의"}, "regions": [],
            "findings": [{"rule_id": "B2-02", "consent_block_id": "b0", "status": status, "reason": reason, "reason_codes": codes, "evidence": []}]}


def _captures(rule: str = "B2-02", status: str = "conforming") -> dict:
    return {"x.png": {"split": "holdout", "analysed": True, "device": "web", "control": "none", "layout": "page",
                      "expect": [{"block": 1, "title": "[필수] 개인정보 제3자 제공 동의", "rule": rule, "status": status}]}}


def test_b2_default_review_judged_row_excluded_from_metrics():
    from app import config
    reason = config.patterns()["rule_checks"]["B2-02"]["pass_reason"]
    rows = accuracy.judged_rows(_captures(), {"x.png": _analysis("needs_review", reason, ["pass_reason"])}, 0.5)
    assert rows == []
    excluded = accuracy.default_review_rows(_captures(), {"x.png": _analysis("needs_review", reason, ["pass_reason"])})
    assert [(row["capture"], row["block"], row["rule"]) for row in excluded] == [("x.png", 1, "B2-02")]


def test_b2_default_review_specific_reason_stays_in_metrics():
    reason = "제공받는 자의 연락처가 표시되지 않았습니다."
    rows = accuracy.judged_rows(_captures(), {"x.png": _analysis("needs_review", reason, ["recipient_specificity"])}, 0.5)
    assert [(row["rule"], row["got"]) for row in rows] == [("B2-02", "needs_review")]
    assert accuracy.default_review_rows(_captures(), {"x.png": _analysis("needs_review", reason, ["recipient_specificity"])}) == []


# ---- reclassified -----------------------------------------------------------------------------------------------
def _entry(*items):
    return {"split": "holdout", "analysed": True, "device": "web", "control": "none", "layout": "page", "expect": list(items)}


GOOD = {"block": 2, "title": "제공받는자", "rule": "B2-01", "status": "deficient", "reclassified_from": "C3-01", "reclassified_status": "deficient",
        "note": "유형 재분류(사실상 필수, 판정 내용 동일)"}


def test_reclassified_valid_row_passes():
    accuracy.validate_capture_entry("x.png", _entry(GOOD))


@pytest.mark.parametrize("change, message", [
    ({"reclassified_status": "conforming"}, "상태"),            # 상태가 원래와 다름 → 판정이 바뀐 것
    ({"reclassified_from": "Z9-99"}, "카탈로그"),               # 원래 규칙 ID가 없음
    ({"reclassified_from": "B2-01"}, "같다"),                   # 지금 규칙과 같음
    ({"reclassified_status": None}, "reclassified_status"),     # 원래 상태를 적지 않음
    ({"adjudicated": True, "blind_status": "deficient"}, "같다"),  # 재검토+재분류인데 처음 판정이 지금과 같음(재검토가 아님)
])
def test_reclassified_invalid_rows_raise(change, message):
    item = {key: value for key, value in {**GOOD, **change}.items() if value is not None}
    with pytest.raises(ValueError, match=message):
        accuracy.validate_capture_entry("x.png", _entry(item))


def test_reclassified_with_adjudication_passes():
    """2026-11-25 결정 7 수정: 재검토 후 재분류 허용 — 두 기록 모두(reclassified_status = 재검토 후 상태 = status)."""
    item = {**GOOD, "rule": "B2-02", "reclassified_from": "C3-02", "status": "needs_review", "reclassified_status": "needs_review",
            "adjudicated": True, "blind_status": "conforming"}
    accuracy.validate_capture_entry("x.png", _entry(item))
    with pytest.raises(ValueError, match="상태"):  # reclassified_status 는 재검토 전(blind) 상태가 아니라 재검토 후 상태
        accuracy.validate_capture_entry("x.png", _entry({**item, "reclassified_status": "conforming"}))


def test_reclassified_adjudicated_rows_listed_in_both():
    both = {**GOOD, "rule": "B2-02", "reclassified_from": "C3-02", "status": "needs_review", "reclassified_status": "needs_review",
            "adjudicated": True, "blind_status": "conforming"}
    rows = accuracy.reclassified_rows({"x.png": _entry(GOOD, both)})
    assert [(row["rule"], row.get("blind_status")) for row in rows] == [("B2-01", None), ("B2-02", "conforming")]


def test_reclassified_original_rule_row_must_be_gone():
    original = {"block": 2, "title": "제공받는자", "rule": "C3-01", "status": "deficient"}
    with pytest.raises(ValueError, match="남아"):
        accuracy.validate_capture_entry("x.png", _entry(GOOD, original))


def test_reclassified_rows_counted_apart_from_adjudicated():
    captures = {"x.png": _entry(GOOD, {"block": 1, "rule": "CMN-03-01", "status": "deficient", "adjudicated": True, "blind_status": "conforming"})}
    assert [(row["capture"], row["rule"], row["reclassified_from"]) for row in accuracy.reclassified_rows(captures)] == [("x.png", "B2-01", "C3-01")]


def test_snapshot_row_diff_reclassified_and_excluded():
    """같은 판정 행 비교: 재분류 행은 before 에서 원래 규칙의 판정과 비교하고(같으면 '그대로 맞음'), 기본 확인필요 행은 제외로 따로 센다."""
    import diff_snapshots
    block = {"index": 2, "header_text": "제공받는자"}
    before = {"x.png": {"blocks": [block], "findings": [{"block_index": 2, "rule_id": "C3-01", "status": "deficient"}, {"block_index": 2, "rule_id": "C3-02", "status": "conforming"}]}}
    after = {"x.png": {"blocks": [block], "findings": [{"block_index": 2, "rule_id": "B2-01", "status": "deficient", "default_review": False},
                                                         {"block_index": 2, "rule_id": "B2-02", "status": "needs_review", "default_review": True}]}}
    captures = {"x.png": _entry(GOOD, {"block": 2, "title": "제공받는자", "rule": "B2-02", "status": "conforming", "reclassified_from": "C3-02", "reclassified_status": "conforming"})}
    out = diff_snapshots.row_diff(captures, before, after)
    assert [(r["rule"], r["before"], r["after"]) for r in out["unchanged_right"]] == [("B2-01", "deficient", "deficient")]
    assert [(r["rule"], r["before"], r["after"]) for r in out["excluded_default"]] == [("B2-02", "conforming", "needs_review")]
    assert not out["worse"]


# ---- 가져오기(import_review_sheet)가 재분류 기록을 지키는지(2026-11-25 결정 7 수정) -------------------------------------------
def _importer(tmp_path, monkeypatch, entry):
    import importlib.util
    import yaml as _yaml
    spec = importlib.util.spec_from_file_location("import_review_sheet", Path(__file__).resolve().parent.parent / "scripts" / "import_review_sheet.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    judgments = tmp_path / "judgments.yaml"
    judgments.write_text(_yaml.safe_dump({"captures": {"x.png": entry}}, allow_unicode=True), encoding="utf-8")
    monkeypatch.setattr(module, "JUDGMENTS", judgments)
    monkeypatch.setattr(module, "REAL", tmp_path)
    return module, judgments


@pytest.mark.parametrize("verdict, expect_status", [("미흡", "deficient"), ("적합", "deficient")])
def test_import_keeps_reclassification_record(tmp_path, monkeypatch, verdict, expect_status):
    """재분류 행을 다시 가져와도 reclassified_from·reclassified_status 를 지킨다. 판정이 다르면 덮어쓰지 않는다(재검토로 judgments.yaml 에서 고친다)."""
    import yaml as _yaml
    module, judgments = _importer(tmp_path, monkeypatch, _entry(GOOD))
    sheet = tmp_path / "s.csv"
    sheet.write_text("파일,capture_state,블록,블록 제목,규칙,규칙명,도구 판정,사유,검수 판정,메모\n"
                     f"x.png,unknown,2,제공받는자,B2-01,t,미흡,r,{verdict},메모\n", encoding="utf-8-sig")
    module.main([str(sheet), "--images", str(tmp_path)])
    item = _yaml.safe_load(judgments.read_text(encoding="utf-8"))["captures"]["x.png"]["expect"][0]
    assert (item["status"], item.get("reclassified_from"), item.get("reclassified_status")) == (expect_status, "C3-01", expect_status)
