"""양호 HTML 의 셀 안 줄바꿈 이음 확인 표시(실사용 점검 의견 2, 2026-11-27 사용자 결정). OCR 없음.

원리(유형 ID):
- HTML-JOIN-CHECK: 셀 안 줄바꿈은 공백으로 잇는다(슬롯 값 그대로). 윗줄이 셀(같은 왼쪽 끝을 가진 열) 오른쪽 끝까지 차 있으면
  글자 단위로 줄이 바뀌었을 수도 있어 붙일지 띄울지 위치로 정할 수 없다 → 그 이음에만 "줄바꿈 이음 확인"을 붙인다.
  윗줄이 셀 끝보다 한 글자 이상 짧게 끝나면 낱말 경계에서 줄이 바뀐 것이라 표시하지 않는다(반례). 모든 이음에 붙이지 않는다.
  근거: 같은 화면의 반례 — 붙여야 하는 이음과 띄워야 하는 이음이 둘 다 셀 끝까지 찬 줄이었다(decisions.md 2026-11-27).

합성 좌표·문구는 실사용 캡처(카카오 회원가입) 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import html_remediator

H = 30.0  # 글자 높이(px)


def region(rid, text, x1, y1, x2):
    return {"id": rid, "text": text, "bbox": [x1, y1, x2, y1 + H], "kind": "text"}


def cell(lines, x1=300.0, right=900.0, label=None):
    """lines: (글자, 오른쪽 끝 x2). 같은 칸의 줄은 왼쪽 끝이 같다. right: 같은 열의 가장 긴 줄(다른 행) 오른쪽 끝."""
    regions = [region(f"v{index}", text, x1, 100.0 + index * (H + 8), x2) for index, (text, x2) in enumerate(lines)]
    column = [region("other-row", "다른 행의 가장 긴 값 줄", x1, 400.0, right)]
    head = [region("label", label, 40.0, 100.0, 200.0)] if label else []
    return head + regions, head + regions + column


FILLED = {
    # 표(라벨 열) 값 칸: 윗줄이 열 끝(900)까지 참
    "label_column": (["수강 신청 내역 확인 및 강의실 배정 안내와 출결 관", "리를 위한 연락"], "label"),
    # 머리글 행 표 칸: 두 번 이음, 둘 다 찬 줄
    "header_table": (["캠핑장 예약자 본인 확인과 이용 요금 정산 및 환", "불 처리와 분실물 보관 연락을 위한 최소한의 정", "보 이용"], None),
    # '라벨: 값' 한 줄 + 이어진 줄
    "inline": (["목적: 도서 대출 연체 안내와 반납 예정일 알림 발", "송"], None),
}


@pytest.mark.parametrize("variant", sorted(FILLED))
def test_HTML_JOIN_CHECK_filled_line_is_marked(variant):
    lines, label = FILLED[variant]
    slot, block = cell([(text, 900.0 - index % 2) if index < len(lines) - 1 else (text, 520.0) for index, text in enumerate(lines)], label=label and "이용 목적")
    checks = html_remediator.line_join_checks({"purpose": slot}, block)
    assert len(checks["purpose"]) == len(lines) - 1, checks
    assert all("줄바꿈 이음 확인" in mark for mark in checks["purpose"])
    # 이음 위치(윗줄 끝·아랫줄 앞)를 보여 준다
    assert lines[0][-2:] in checks["purpose"][0] and lines[1][:2] in checks["purpose"][0]


SHORT = {
    "label_column": ["수강 신청 내역 확인 및", "강의실 배정 안내"],
    "header_table": ["캠핑장 예약자 본인 확인", "이용 요금 정산", "분실물 보관 연락"],
    "inline": ["목적: 도서 대출 연체 안내와", "반납 예정일 알림 발송"],
}


@pytest.mark.parametrize("variant", sorted(SHORT))
def test_HTML_JOIN_CHECK_short_line_is_not_marked(variant):
    lines = SHORT[variant]
    # 윗줄이 열 끝(900)보다 글자 두 개 이상 짧게 끝난다 → 낱말 경계에서 바뀐 줄
    slot, block = cell([(text, 900.0 - H * 2.5 - index) for index, text in enumerate(lines)])
    assert html_remediator.line_join_checks({"purpose": slot}, block) == {}


def test_HTML_JOIN_CHECK_mixed_marks_only_filled_join():
    # 첫 이음은 짧은 줄(표시 없음), 둘째 이음은 찬 줄(표시)
    slot, block = cell([("보유 기간은 행사 종료일로부터", 700.0), ("6개월이며 이후 지체 없이 파기하되 관계 법령", 899.0), ("에 따라 보관", 500.0)])
    checks = html_remediator.line_join_checks({"retention_period": slot}, block)
    assert len(checks["retention_period"]) == 1 and "법령" in checks["retention_period"][0] and "에 따" in checks["retention_period"][0]


def test_HTML_JOIN_CHECK_single_line_and_render():
    slot, block = cell([("회원 탈퇴 시까지", 600.0)])
    assert html_remediator.line_join_checks({"retention_period": slot}, block) == {}
    lines = ["사은품 발송과 배송 조회 및 반품 회수를 위한 연", "락"]
    slot, block = cell([(lines[0], 900.0), (lines[1], 330.0)])
    checks = html_remediator.line_join_checks({"purpose": slot}, block)
    result = html_remediator.render("C-1", {}, {"purpose": " ".join(lines)}, checks=checks)
    html = result["html"]
    assert "사은품 발송과 배송 조회 및 반품 회수를 위한 연 락" in html  # 값은 공백으로 이은 그대로(원문을 고치지 않음)
    assert html.count("줄바꿈 이음 확인") == 1
    # 사용자가 입력한 값에는 표시하지 않는다
    assert "줄바꿈 이음 확인" not in html_remediator.render("C-1", {"purpose": "사은품 발송 연락"}, {"purpose": " ".join(lines)}, checks=checks)["html"]
