"""동의서 안에서만 판정한다(2026-12-26 사용자 지시 D, 결정). OCR 없음.

원리(DOCUMENT-ONLY): 확인필요는 동의서에 적힌 내용으로 확인할 수 있는 것만이다. 수동 규칙, 문제 문구를 찾지 못한 기본 확인필요, 내용이 상세 화면에 있는 목록 항목,
동의서 밖의 사실만 묻는 것은 '점검 안 함'으로 나눠 보이고 건수에서 뺀다. 저장된 판정의 상태는 바꾸지 않는다.
구분은 사유 문구가 아니라 엔진이 남긴 원인 코드(finding.review_causes)로 한다(services/review_scope, data/review_scope.yaml).
"""
from __future__ import annotations

import re

import pytest

from app import config
from app.services import review_scope
from pilot_screens import analyse, draw, finding, units
from test_agree_button import BODY, THIRD
from test_consent_input import CONTRACT, NEWS, NOTICE, SURVEY

LIST = ["[필수] 개인정보 수집·이용 동의 >", "[선택] 광고성 정보 수신 동의 >", "[필수] 개인정보 제3자 제공 동의 >"]


def listed(*titles):
    """상세가 다른 화면에 있는 목록 화면."""
    return draw([(title, {"box": "unchecked", "gap": 10}) for title in titles], step=3.0)


def one(lines, box="unchecked"):
    return draw([(lines[0], {"box": box} if box else {}), *lines[1:]])


def swapped(lines, old, new):
    assert any(old in line for line in lines)
    return [line.replace(old, new) for line in lines]


CHILD = ["[필수] 만 14세 미만 아동 개인정보 수집·이용 동의", "수집 목적: 어린이 독서 모임 만족도 조사", "수집 항목: 아동 이름, 법정대리인 이름, 법정대리인 직업", "보유 기간: 모임 종료일로부터 1개월",
         "법정대리인의 동의를 받아 처리하며 휴대전화 인증으로 확인합니다.", "동의를 거부할 권리가 있으며, 거부하시면 모임에 참여하실 수 없습니다."]
# (이름, 화면, 동의 순번, 규칙, 점검 안 함의 종류 또는 None)
CASES = [
    # 남는 것: 적힌 문구가 모호함
    ("제한되는 서비스가 불분명", one(swapped(BODY, "산책 통계를 받아보실 수 없습니다", "일부 서비스 이용이 제한될 수 있습니다")), 0, "C1-02", None),
    ("파기 시점을 알 수 없는 값", one(swapped(BODY, "동의일로부터 1년", "회사 정책에 따라 보관")), 0, "CMN-03-01", None),
    ("필수 동의의 목적", one(SURVEY), 0, "CMN-01-01", None),
    # 남는 것: 동의 수단 입력이 모름인데 화면에 없음, 처음 상태를 모름
    ("동의 수단이 없음", one(BODY, None), 0, "CMN-05-01", None),
    ("선택된 체크박스", one(BODY, "checked"), 0, "CMN-05-02", None),
    # 남는 것: 화면에 빠진 것(2026-12-26 사용자 결정 (가))
    ("수신거부 방법이 없음", one(NEWS), 0, "C5-05", None),
    ("제공받는 자의 연락처가 없음", one(swapped(THIRD, "(02-555-0177)", "")), 0, "B2-02", None),
    ("안내문의 법적 근거가 없음", one(NOTICE[:-1], None), 0, "A1-02", None),
    ("전송매체가 없음", one(swapped(NEWS, "문자와 이메일로 ", "")), 0, "C5-02", None),
    # 빼는 것
    ("수동 규칙", one(NEWS), None, "C5-06", "manual"),
    ("문제 문구를 찾지 못함", one(NEWS), 0, "C5-08", "no_problem_found"),
    ("목록 항목의 고지사항", listed(*LIST), 0, "CMN-03-01", "detail_screen"),
    ("목록 항목의 거부권", listed(*LIST), 1, "CMN-02-02", "detail_screen"),
    ("목록 항목의 강조", listed(*LIST), 1, "CMN-04-01", "detail_screen"),
    ("목록 항목의 전송매체", listed(*LIST), 1, "C5-03", "detail_screen"),
    ("목록 항목의 수신거부 방법", listed(*LIST), 1, "C5-05", "detail_screen"),
    ("목록 항목의 제공받는 자", listed(*LIST), 2, "B2-02", "detail_screen"),
    ("마케팅 동의를 다른 곳에서 받는지", one(NEWS), 0, "C5-01", "outside_document"),
    ("제공이 꼭 필요한지", one(THIRD), 0, "B2-02", "outside_document"),
    ("법정대리인 정보를 언제 받는지", one(CHILD), 0, "B4-03", "outside_document"),
]


@pytest.mark.parametrize("name, screen, index, rule, kind", CASES, ids=[case[0] for case in CASES])
def test_DOCUMENT_ONLY_keeps_what_the_document_can_answer(name, screen, index, rule, kind, tmp_path, monkeypatch):
    result = analyse(screen, tmp_path, monkeypatch)
    found = next(item for item in result["findings"] if item["rule_id"] == rule and item["status"] != "not_applicable") if index is None else finding(result, units(result)[index], rule)
    assert found["status"] == "needs_review", (found["status"], found["reason"])   # 저장되는 상태는 그대로다
    assert review_scope.not_checked(found) == kind, (found["review_causes"], found["reason"])
    if kind is None:
        looks = review_scope.look_at(found)
        assert looks and not re.search(r"증빙|실제로|운영", " ".join(looks)), looks   # 동의서에서 볼 내용만
    else:
        assert review_scope.kind_name(kind) and review_scope.kind_reason(kind)


@pytest.mark.parametrize("name, screen, index, rule, kind", CASES, ids=[case[0] for case in CASES])
def test_DOCUMENT_ONLY_every_open_question_has_a_known_cause(name, screen, index, rule, kind, tmp_path, monkeypatch):
    """확인필요에는 원인 코드가 있고 다른 판정에는 없다. 남는 확인필요의 원인마다 동의서에서 볼 내용이 정해져 있다."""
    for item in analyse(screen, tmp_path, monkeypatch)["findings"]:
        assert ("review_causes" in item) == (item["status"] == "needs_review"), item["rule_id"]
        if item["status"] == "needs_review":
            assert item["review_causes"] and not review_scope.unknown_causes(item), (item["rule_id"], item["review_causes"])


def test_DOCUMENT_ONLY_does_not_read_the_reason(tmp_path, monkeypatch):
    """사유 문구를 바꿔도 구분은 같다."""
    for item in analyse(listed(*LIST), tmp_path, monkeypatch)["findings"]:
        if item["status"] == "needs_review":
            assert review_scope.not_checked({**item, "reason": "", "audit_questions": []}) == review_scope.not_checked(item)


def test_DOCUMENT_ONLY_one_visible_question_keeps_the_finding():
    """한 판정에 동의서로 볼 것과 상세 화면에 있는 것이 함께 있으면 남는다."""
    item = {"rule_id": "C5-02", "status": "needs_review", "reason_codes": ["media_missing", "transaction_notice"], "review_causes": ["detail_screen", "transaction_notice"]}
    assert review_scope.not_checked(item) is None and len(review_scope.look_at(item)) == 1
    assert review_scope.not_checked({**item, "review_causes": ["detail_screen"]}) == "detail_screen"


@pytest.mark.parametrize("status", ["violation", "deficient", "conforming", "not_applicable"])
def test_DOCUMENT_ONLY_other_verdicts_are_always_checked(status):
    assert review_scope.not_checked({"rule_id": "B2-02", "status": status, "reason_codes": ["manual"], "review_causes": ["manual"]}) is None


@pytest.mark.parametrize("codes, kind", [(["manual"], "manual"), (["pass_default"], "no_problem_found"), (["list_item_unseen"], "detail_screen"), (["pass_reason"], "outside_document"), (["require_slots"], None), ([], None)])
def test_DOCUMENT_ONLY_old_analyses_use_the_reason_codes(codes, kind):
    """원인 코드가 생기기 전의 분석은 사유 코드로 나누고, 알 수 없는 것은 확인필요로 남긴다."""
    assert review_scope.not_checked({"rule_id": "B2-02", "status": "needs_review", "reason_codes": codes}) == kind


def causes_in_the_source() -> set[tuple[str, str]]:
    """규칙 설정에서 확인필요를 낼 수 있는 점검의 (규칙, 원인)."""
    def open_status(node) -> bool:
        if isinstance(node, dict):
            return any((key in ("status", "none_status", "unknown_status") and value == "needs_review") or open_status(value) for key, value in node.items())
        return isinstance(node, list) and any(open_status(value) for value in node)

    return {(rule, check.get("cause") or check.get("code") or check["type"]) for rule, spec in config.patterns()["rule_checks"].items() for check in spec.get("checks", []) if open_status(check)}


def test_DOCUMENT_ONLY_every_configured_check_has_a_place():
    for rule, cause in sorted(causes_in_the_source()):
        assert not review_scope.unknown_causes({"rule_id": rule, "status": "needs_review", "review_causes": [cause]}), (rule, cause)


def test_DOCUMENT_ONLY_words_name_no_evidence_and_no_operation():
    """남는 확인필요에 적는 말은 동의서에서 볼 내용이다. 증빙이나 실제 운영을 묻지 않는다."""
    words = review_scope.all_look_at()
    assert len(words) > 30 and not [word for word in words if re.search(r"증빙|실제로|운영|처리방침 등에 공개|다른 화면|이전 화면", word)]
