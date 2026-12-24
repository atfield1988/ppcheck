"""표에 행이 여럿이면 보유기간을 행마다 판정하고 가장 나쁜 결과를 쓴다(2026-12-24 사용자 지시 묶음 3-3, 외부 감사 검증 IA-133). OCR 없음.

원리(RETENTION-ROWS): 머리글 행 표의 보유기간 열을 행으로 나눠 행마다 검수자 보유기간 표로 판정한다. 전에는 모든 행을 이어 붙인 한 문장으로 보아
'동의일로부터 2년' 아래 '5년'이 있으면 앞 행의 기산점이 뒤 행까지 채워 적합이었다. 사유에는 문제가 된 행의 값을 적는다.
- 행 경계는 표 선으로 나뉜 칸, 선이 없으면 첫 열 값과 보유기간 값이 하나씩 짝을 이루고 줄 간격과 분명히 다를 때만 안다. 확실하지 않으면 나누지 않는다.
- 변형: 문제 행의 위치(앞·뒤·가운데), 유형(기간만·법령 언급뿐·추상 기간·영구 보관), 표 선(전체·가로줄만·없음), 동의 유형(선택·필수·제3자 제공·안내문), 둘째 표.
대조(나누지 않음): 칸 안에서 줄이 바뀐 값, 여러 행에 걸쳐 합쳐진 보유기간 칸, 행이 모두 양호한 표, 단서가 다음 줄에 온 값, 라벨 열 표, 첫 열과 짝이 맞지 않는 선 없는 표.
"""
from __future__ import annotations

import pytest

from table_screens import MERGED, consent_table, draw_table
from test_api_e2e import client, ocr  # noqa: F401 (fixture)
from test_table_blank_cells import FOUR, HEAD, MANDATORY, OPTIONAL, PROVISION, PROVISION_HEAD, REFUSAL, THREE, analyse, found  # noqa: F401

GOOD = ["후기 등록일로부터 1년", "회원 탈퇴 시까지", "행사 종료일로부터 3개월"]
PURPOSES = [["전시 관람 후기 분석", "이름, 관람일"], ["전시 만족도 통계", "연령대, 거주 지역"], ["전시 추천 목록 작성", "관심 분야"]]
STYLES = ["all", "horizontal", "none"]


def table_of(*retentions: str | None) -> list[list[str | None]]:
    return [[*PURPOSES[index], value] for index, value in enumerate(retentions)]


BAD = {
    "period-only-second": ([GOOD[0], "5년"], "2번째 행", "5년", "기산점"),
    "period-only-first": (["5년", GOOD[0]], "1번째 행", "5년", "기산점"),
    "period-only-middle": ([GOOD[0], "3년간 보관", GOOD[1]], "2번째 행", "3년간 보관", "기산점"),
    "law-only": ([GOOD[2], "관계 법령에 따른 보존기간"], "2번째 행", "관계 법령에 따른 보존기간", "법령"),
    "law-without-start": ([GOOD[0], "관세법에 따라 2년 보관"], "2번째 행", "관세법에 따라 2년 보관", "기산점"),
    "abstract": ([GOOD[1], "서비스 이용 기간 동안"], "2번째 행", "서비스 이용 기간 동안", "불명확"),
    "permanent": ([GOOD[0], "영구 보관"], "2번째 행", "영구 보관", "구체적이지"),
    "wrapped-neighbour": ([GOOD[0].replace("로부터 ", "로부터\n"), "5년"], "2번째 행", "5년", "기산점"),
}


@pytest.mark.parametrize("borders", STYLES)
@pytest.mark.parametrize("case", sorted(BAD))
def test_RETENTION_ROWS_worst_row_decides_and_is_quoted(case, borders, analyse):  # noqa: F811
    values, number, quoted, why = BAD[case]
    status, reason = found(analyse(consent_table(OPTIONAL, THREE, [HEAD, *table_of(*values)], [REFUSAL], borders=borders)), "CMN-03-01")
    assert status == "deficient", reason
    assert number in reason and f"'{quoted}'" in reason and why in reason
    for other in values:
        if other != quoted:
            assert f"('{other}')".replace("\n", " ") not in reason   # 문제없는 행은 적지 않는다


@pytest.mark.parametrize("borders", STYLES)
@pytest.mark.parametrize("title", [OPTIONAL, MANDATORY])
def test_RETENTION_ROWS_all_good_rows_conform(title, borders, analyse):  # noqa: F811
    status, _ = found(analyse(consent_table(title, THREE, [HEAD, *table_of(*GOOD)], [REFUSAL], borders=borders)), "CMN-03-01")
    assert status == "conforming"


def test_RETENTION_ROWS_same_problem_in_two_rows_is_written_once(analyse):  # noqa: F811
    status, reason = found(analyse(consent_table(OPTIONAL, THREE, [HEAD, *table_of("5년", GOOD[1], "3년")], [REFUSAL])), "CMN-03-01")
    assert status == "deficient"
    assert "1번째 행" in reason and "3번째 행" in reason and "'5년'" in reason and "'3년'" in reason and "2번째 행" not in reason
    assert reason.count("기산점이 없어") == 1


def test_RETENTION_ROWS_third_party_provision(analyse):  # noqa: F811
    rows = [["주식회사 가람미술(02-000-0000)", "공동 전시 운영", "이름, 연락처", "제공일로부터 1년"], ["주식회사 나래문화(02-000-0001)", "관람권 발송", "주소", "5년"]]
    status, reason = found(analyse(consent_table(PROVISION, FOUR, [PROVISION_HEAD, *rows], [REFUSAL])), "CMN-03-01")
    assert status == "deficient" and "2번째 행" in reason and "'5년'" in reason


def test_RETENTION_ROWS_notice_document(analyse):  # noqa: F811
    rows = [["이름, 연락처", "전시 예약 계약의 이행", "예약 종료일로부터 1년"], ["결제 기록", "전시 예약 계약의 이행", "5년"]]
    status, reason = found(analyse(consent_table("전시 예약 개인정보 처리 안내", THREE, [["수집 항목", "처리 목적", "보유 기간"], *rows], control=False)), "CMN-03-01")
    assert status == "deficient" and "2번째 행" in reason and "'5년'" in reason


def test_RETENTION_ROWS_second_table_names_table_and_row(analyse):  # noqa: F811
    s = consent_table(OPTIONAL, THREE, [HEAD, *table_of(GOOD[0])])
    s.y += 10
    draw_table(s, THREE, [HEAD, *table_of(GOOD[1], "5년")])
    s.text(REFUSAL, size=22)
    status, reason = found(analyse(s), "CMN-03-01")
    assert status == "deficient" and "표 2" in reason and "2번째 행" in reason and "'5년'" in reason


KEEP = {
    "wrapped-one-row": (table_of("후기 등록일로부터\n1년"), {}),
    "wrapped-start-below": (table_of("1년\n(후기 등록일로부터)", GOOD[1]), {}),
    "merged-retention": (table_of("후기 등록일로부터\n1년", MERGED, MERGED), {"valign": "middle"}),
    "merged-retention-top": (table_of("후기 등록일로부터\n1년", MERGED, MERGED), {"valign": "top"}),
    "proviso-below": (table_of("회원 탈퇴 시까지\n(단, 분쟁이 있으면 해결 시까지)", GOOD[0]), {}),
}


@pytest.mark.parametrize("borders", STYLES)
@pytest.mark.parametrize("case", sorted(KEEP))
def test_RETENTION_ROWS_counterexamples_are_not_split(case, borders, analyse):  # noqa: F811
    rows, style = KEEP[case]
    status, reason = found(analyse(consent_table(OPTIONAL, (40, 340, 620, 1080), [HEAD, *rows], [REFUSAL], borders=borders, **style)), "CMN-03-01")
    assert status == "conforming", reason


def test_RETENTION_ROWS_uncertain_boundary_is_needs_review(analyse):  # noqa: F811
    """선이 없고 첫 열(목적 하나)과 보유기간(두 덩이)이 짝을 이루지 않으면 행인지 알 수 없다. 전에는 이어서 보았으나 2026-12-24 사용자 결정으로 확인필요다(UNRULED-ROWS)."""
    rows = [[*PURPOSES[0], GOOD[0]], [MERGED, "연령대", "5년"]]
    status, reason = found(analyse(consent_table(OPTIONAL, THREE, [HEAD, *rows], [REFUSAL], borders="none")), "CMN-03-01")
    assert status == "needs_review" and "번째 행" not in reason and f"'{GOOD[0]}'" in reason and "'5년'" in reason


def test_RETENTION_ROWS_unruled_proviso_is_not_a_new_row(analyse):  # noqa: F811
    """선이 없는 표에서 떨어져 적힌 '(단, …)'은 앞 값에 딸린 단서일 수 있어 새 행으로 보지 않는다."""
    status, reason = found(analyse(consent_table(OPTIONAL, THREE, [HEAD, *table_of("회원 탈퇴 시까지", "(단, 부정 이용 기록은 1년)")], [REFUSAL], borders="none")), "CMN-03-01")
    assert status == "deficient" and "번째 행" not in reason   # 이어서 읽은 판정 그대로(단서의 '1년'에 기산점이 없음)


def test_RETENTION_ROWS_merged_purpose_with_lines_is_split(analyse):  # noqa: F811
    """같은 표라도 표 선이 있으면 보유기간 칸이 둘임을 안다."""
    rows = [[*PURPOSES[0], GOOD[0]], [MERGED, "연령대", "5년"]]
    status, reason = found(analyse(consent_table(OPTIONAL, THREE, [HEAD, *rows], [REFUSAL])), "CMN-03-01")
    assert status == "deficient" and "2번째 행" in reason and "'5년'" in reason


def test_RETENTION_ROWS_label_column_table_is_unchanged(analyse):  # noqa: F811
    s = consent_table(OPTIONAL, (40, 300, 900), [["수집 목적", PURPOSES[0][0]], ["수집 항목", PURPOSES[0][1]], ["보유 기간", GOOD[0]]], [REFUSAL], tint=None)
    status, reason = found(analyse(s), "CMN-03-01")
    assert status == "conforming" and "번째 행" not in reason
