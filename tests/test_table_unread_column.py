"""고지 표에서 한 열의 값이 모두 옆 칸 글자와 한 줄로 읽히면 확인필요다(2026-12-24 사용자 지시 A-2, 묶음 6 b에서 발견). OCR 없음.

원리(UNREAD-COLUMN): 라벨은 있는데 그 열에 배정된 값이 하나도 없으면, 비어 있든 옆 칸 글자에 붙어 읽혔든 도구는 그 값을 읽지 못한 것이다.
'있음'도 '누락'도 아닌 확인필요다. 표 폭과 머리글의 줄 수는 관계없다. 전에는 머리글이 갈린 좁은 표에서만 이렇게 보고, 넓은 표에서는
보유기간을 읽지 못했는데도 적합이었다.
대조: 표 선으로 확인되는 병합된 칸, 옆 칸에 일부 행만 붙은 열.
"""
from __future__ import annotations

import pytest

from table_screens import consent_table
from test_table_blank_cells import REFUSAL, analyse, found  # noqa: F401 (fixture)

GENERAL = ("[선택] 도예 수업 후기 수집·이용 동의", ["수집 목적", "수집 항목", "보유 기간"])
PROVISION = ("[선택] 개인정보 제3자 제공 동의", ["제공받는 자", "제공 목적", "제공 항목", "보유 기간"])
WIDE3, WIDE4 = (40, 420, 760, 1120), (40, 340, 660, 980, 1340)
# (표, 열 경계, 값 행들, 왼쪽 옆 칸에 붙어 읽히는 열, 확인필요가 되는 규칙)
CASES = {
    "retention": (GENERAL, WIDE3, [["수업 후기 분석", "이름, 수강일", "2년 동안 보관 후 파기"]], 2, "CMN-03-01"),
    "retention-rows": (GENERAL, WIDE3, [["수업 후기 분석", "이름, 수강일", "2년 동안 보관 후 파기"], ["수업 일정 조정", "연락처", "3년 동안 보관 후 파기"]], 2, "CMN-03-01"),
    "retention-middle": ((GENERAL[0], ["수집 항목", "보유 기간", "수집 목적"]), WIDE3, [["이름, 수강일", "2년 동안 보관 후 파기", "수업 후기 분석"]], 1, "CMN-03-01"),
    "items": (GENERAL, WIDE3, [["수업 후기 분석", "이름, 수강일", "수강 종료일로부터 2년"]], 1, "C1-01"),
    "provision-retention": (PROVISION, WIDE4, [["가온도예 주식회사", "수업 재료 배송", "이름, 주소", "1년 동안 보관 후 파기"]], 3, "CMN-03-01"),
    "recipient": ((PROVISION[0], ["제공 목적", "제공받는 자", "제공 항목", "보유 기간"]), WIDE4, [["수업 재료 배송", "가온도예 주식회사", "이름, 주소", "제공일로부터 1년"]], 1, "C3-02"),
}


def screen(case: str, borders: str, rows_joined: int | None = None):
    """한 열의 값을 왼쪽 옆 칸 글자와 한 줄로 읽은 화면. rows_joined: 앞에서부터 이 수의 행만."""
    (title, header), columns, rows, lost, _ = CASES[case]
    s = consent_table(title, columns, [header, *rows], [REFUSAL], borders=borders)
    for row in rows[:rows_joined]:
        left, right = (next(line for line in s.lines if line[0] == row[index] and columns[index] <= line[1][0] < columns[index + 1]) for index in (lost - 1, lost))
        s.lines.remove(right)
        s.lines[s.lines.index(left)] = (left[0] + right[0], (*left[1][:2], *right[1][2:]))
    return s


@pytest.mark.parametrize("borders", ["all", "horizontal", "none"])
@pytest.mark.parametrize("case", CASES)
def test_UNREAD_COLUMN_needs_review(case, borders, analyse):  # noqa: F811
    status, reason = found(analyse(screen(case, borders)), CASES[case][-1])
    assert status == "needs_review" and "값을 읽지 못함" in reason


@pytest.mark.parametrize("borders", ["all", "none"])
def test_UNREAD_COLUMN_other_columns_keep_their_verdict(borders, analyse):  # noqa: F811
    """읽지 못한 열이 있어도 다른 열의 미흡은 그대로다(보유기간 '제공일로부터 1년'은 양호, 제공받는 자만 확인필요)."""
    result = analyse(screen("recipient", borders))
    assert found(result, "CMN-03-01")[0] == "conforming" and found(result, "C5-08")[0] != "violation"


def test_UNREAD_COLUMN_one_row_read_is_judged_by_that_row(analyse):  # noqa: F811
    """대조: 일부 행만 옆 칸에 붙었으면 읽은 행의 값으로 본다('3년' — 기산점 없음)."""
    assert found(analyse(screen("retention-rows", "all", rows_joined=1)), "CMN-03-01")[0] == "deficient"


def test_UNREAD_COLUMN_merged_cell_is_a_value(analyse):  # noqa: F811
    """대조: 표 선으로 합쳐진 것이 확인되는 칸의 글자는 두 열의 값이다."""
    s = consent_table(GENERAL[0], (40, 420, 760, 1120), [GENERAL[1], ["수업 후기 분석", "", ""]], [REFUSAL])
    s.draw.rectangle([758, 152, 762, 198], fill=s.bg)
    s.y = 162
    s.text("이름, 수강일 / 수강 종료일로부터 2년", x=560, size=22)
    s.lines = [line for line in s.lines if line[0]]
    assert "값을 읽지 못함" not in found(analyse(s), "CMN-03-01")[1]
