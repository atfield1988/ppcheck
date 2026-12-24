"""선이 없는 표의 행 경계(UNRULED-ROWS, 2026-12-24 사용자 결정, 외부 감사 검증 IA-27·IA-133의 남은 부분). OCR 없음.

① 한 열에 보유기간 값이 둘 이상이고, 이어 읽을 때와 줄마다 따로 볼 때의 판정이 다른데 행 경계를 확정할 수 없으면 확인필요다. 사유에 두 값을 적는다.
   줄이 갈린 한 값('동의일로부터' / '2년')은 값이 하나다. 어느 쪽으로 읽어도 미흡이면 미흡 그대로다.
② 일부 행만 비었는지 병합된 칸인지 구분할 수 없으면 판정은 그대로 두고, 사유에 '표 선이 없어 행마다 값이 있는지 확인하지 못함'과 질의를 붙인다.
표 선이 있으면 기존 판정이다(행마다 판정, 빈 칸은 확인필요).
"""
from __future__ import annotations

import pytest

from table_screens import MERGED, consent_table
from test_table_blank_cells import BLANK, FOUR, HEAD, OPTIONAL, PROVISION, PROVISION_HEAD, REFUSAL, THREE, analyse, found  # noqa: F401 (fixture)

UNSURE = "행 경계를 확정할 수 없습니다"
UNSEEN = "표 선이 없어 행마다 값이 있는지 확인하지 못함"
GOOD = "작품 접수일로부터 1년"
NARROW = ([10, 130, 235, 350], 13, 5)


def table(rows, borders="none", narrow=False, title=OPTIONAL, columns=THREE, head=HEAD, **style):
    if narrow:
        columns, size, pad = NARROW
        style = {"size": size, "pad": pad, **style}
    return consent_table(title, columns, [head, *rows], [REFUSAL], borders=borders, **style)


def merged_purpose(*values):
    """목적 하나에 항목과 보유기간이 여러 줄 — 첫 열과 짝이 맞지 않아 행인지 알 수 없다"""
    items = ["이름, 연락처", "작품 사진", "계좌번호"]
    return [["공모전 작품 심사" if index == 0 else MERGED, items[index], value] for index, value in enumerate(values)]


@pytest.mark.parametrize("narrow", [False, True])
@pytest.mark.parametrize("values,bad", [((GOOD, "5년"), "5년"), (("3년간 보관", "회원 탈퇴 시까지"), "3년간 보관"), ((GOOD, "관계 법령에 따른 보존기간"), "관계 법령에 따른 보존기간"), ((GOOD, "영구 보관"), "영구 보관"),
                                        (("회원 탈퇴 시까지", GOOD, "3년"), "3년")])
def test_UNRULED_ROWS_verdict_depends_on_the_boundary(values, bad, narrow, analyse):  # noqa: F811
    if narrow:
        values = tuple(value.replace("일로부터 1년", "일부터\n1년") for value in values)
    result = analyse(table(merged_purpose(*values), narrow=narrow))
    status, reason = found(result, "CMN-03-01")
    if status == "deficient":   # 이어 읽어도 미흡인 값은 행 경계와 관계없이 미흡
        assert UNSURE not in reason and bad in ("영구 보관", "관계 법령에 따른 보존기간", "3년간 보관")
        return
    assert status == "needs_review" and UNSURE in reason, reason
    for value in values:
        assert f"'{value}'".replace("\n", " ") in reason
    asked = next(item for item in result["findings"] if item["rule_id"] == "CMN-03-01")["audit_questions"]
    assert any("보유기간" in question and "행" in question for question in asked)


def test_UNRULED_ROWS_values_without_row_spacing(analyse):  # noqa: F811
    """모든 열의 줄 간격이 같아 어디까지가 한 행인지 알 수 없다"""
    rows = [["작품 심사\n수상 안내", "이름, 작품 사진\n연락처", f"{GOOD}\n5년"]]
    status, reason = found(analyse(table(rows)), "CMN-03-01")
    assert status == "needs_review" and UNSURE in reason and f"'{GOOD}'" in reason and "'5년'" in reason


def test_UNRULED_ROWS_third_party_table(analyse):  # noqa: F811
    rows = [["주식회사 온빛갤러리(02-000-0000)", "작품 전시", "이름", "제공일로부터 1년"], [MERGED, MERGED, "작품 사진", "3년"]]
    status, reason = found(analyse(table(rows, title=PROVISION, columns=FOUR, head=PROVISION_HEAD)), "CMN-03-01")
    assert status == "needs_review" and "'제공일로부터 1년'" in reason and "'3년'" in reason


@pytest.mark.parametrize("value", ["작품 접수일로부터\n1년", "전자상거래법에 따라\n거래 종료일로부터 5년", "회원 탈퇴 시까지\n보관", "작품 접수일로부터 1년\n이내 보관 후 파기", "회원 탈퇴 시까지\n(단, 분쟁이 있으면 해결 시까지)",
                                   "회원 탈퇴 시 또는\n작품 접수일로부터 1년", "공모전 종료 후 지체 없이\n파기"])
def test_UNRULED_ROWS_counterexample_one_value_on_two_lines(value, analyse):  # noqa: F811
    rows = [["공모전 작품 심사", "이름, 연락처", value], [MERGED, "작품 사진", MERGED]]
    status, reason = found(analyse(table(rows)), "CMN-03-01")
    assert status == "conforming" and UNSURE not in reason, reason


@pytest.mark.parametrize("values", [(GOOD, "회원 탈퇴 시까지"), ("동의 철회 시까지", GOOD)])
def test_UNRULED_ROWS_counterexample_all_values_are_clear(values, analyse):  # noqa: F811
    status, reason = found(analyse(table(merged_purpose(*values))), "CMN-03-01")
    assert status == "conforming" and UNSURE not in reason


def test_UNRULED_ROWS_counterexample_paired_rows_are_judged_row_by_row(analyse):  # noqa: F811
    status, reason = found(analyse(table([["작품 심사", "이름", GOOD], ["수상 안내", "연락처", "5년"]])), "CMN-03-01")
    assert status == "deficient" and "2번째 행" in reason and UNSURE not in reason


@pytest.mark.parametrize("borders", ["all", "horizontal"])
def test_UNRULED_ROWS_counterexample_ruled_table(borders, analyse):  # noqa: F811
    status, reason = found(analyse(table(merged_purpose(GOOD, "5년"), borders=borders)), "CMN-03-01")
    assert status == "deficient" and "2번째 행" in reason and UNSURE not in reason


# ----- ② 빈 칸인지 병합인지 모르는 행 -----------------------------------------------------------------
PARTIAL = {
    "retention-last": ([["작품 심사", "이름, 연락처", GOOD], ["수상 안내", "연락처", MERGED]], "보유 및 이용 기간"),
    "retention-first": ([["작품 심사", "이름, 연락처", ""], ["수상 안내", "연락처", GOOD]], "보유 및 이용 기간"),
    "items-middle": ([["작품 심사", "이름, 연락처", GOOD], ["수상 안내", "", "회원 탈퇴 시까지"], ["전시 도록 제작", "작품 사진", "동의 철회 시까지"]], "개인정보 항목"),
    "purpose-last": ([["작품 심사", "이름, 연락처", GOOD], ["", "계좌번호", "회원 탈퇴 시까지"]], "수집·이용 목적"),
}


@pytest.mark.parametrize("narrow", [False, True])
@pytest.mark.parametrize("case", sorted(PARTIAL))
def test_UNRULED_ROWS_blank_or_merged_is_written_without_changing_the_verdict(case, narrow, analyse):  # noqa: F811
    rows, label = PARTIAL[case]
    result = analyse(table(rows, narrow=narrow))
    status, reason = found(result, "CMN-03-01")
    assert status == "conforming" and UNSEEN in reason and label in reason, reason
    asked = next(item for item in result["findings"] if item["rule_id"] == "CMN-03-01")["audit_questions"]
    assert any(label in question and "합" in question for question in asked), asked


def test_UNRULED_ROWS_note_keeps_a_deficiency(analyse):  # noqa: F811
    status, reason = found(analyse(table([["작품 심사", "이름, 연락처", "5년"], ["수상 안내", "연락처", MERGED]])), "CMN-03-01")
    assert status == "deficient" and UNSEEN in reason


@pytest.mark.parametrize("rows", [[["작품 심사", "이름, 연락처", GOOD], ["수상 안내", "계좌번호", "회원 탈퇴 시까지"]], [["작품 심사", "이름, 연락처,\n계좌번호", GOOD]], [["작품 심사 및\n수상 안내", "이름", GOOD], ["전시 도록 제작", "작품 사진,\n작가 소개", "동의 철회 시까지"]]])
def test_UNRULED_ROWS_counterexample_every_row_has_a_value(rows, analyse):  # noqa: F811
    assert all(UNSEEN not in item["reason"] for item in analyse(table(rows))["findings"])


@pytest.mark.parametrize("borders", ["all", "horizontal"])
@pytest.mark.parametrize("cell,blank", [("", True), (MERGED, False)])
def test_UNRULED_ROWS_counterexample_ruled_table_tells_blank_from_merged(borders, cell, blank, analyse):  # noqa: F811
    result = analyse(table([["작품 심사", "이름, 연락처", GOOD], ["수상 안내", "연락처", cell]], borders=borders))
    assert all(UNSEEN not in item["reason"] for item in result["findings"])
    assert any(BLANK in item["reason"] for item in result["findings"]) is blank
