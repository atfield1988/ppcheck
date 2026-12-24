"""양호 HTML: 보유기간이 여러 행인 표(HTML-RETENTION-ROWS, 2026-12-24 사용자 지시 묶음 4-4). OCR 없음.

원리: 표의 행마다 다른 목적·항목·보유기간을 한 줄로 이어 붙이면 어느 목적의 기간인지 알 수 없다. 행을 나눌 수 있으면 문서도 목적별 행으로 나누고, 행 경계가 확실하지 않으면
보유기간을 [입력 필요] 로 두고 원래 문구를 '검토 사항'에 보인다. 위아래로 합쳐진 칸의 값은 걸친 행마다 적는다. 칸 안 줄바꿈은 행이 아니다.
"""
from __future__ import annotations

import pytest

from html_maker import consent, maker  # noqa: F401 (fixture)
from table_screens import MERGED, consent_table
from test_api_e2e import client, ocr  # noqa: F401 (fixture)

TITLE = "[선택] 목공 교실 의견 정보 수집·이용 동의"
HEAD = ["수집 목적", "수집 항목", "보유 기간"]
CONTEST = ["후기 공모전 심사", "이름, 작품 사진", "공모전 종료일로부터 1개월"]
SURVEY = ["재료 선호도 조사", "닉네임", "조사 종료일로부터 2개월"]
TALK = ["공방 이야기 연재", "필명, 원고", "연재 종료 시까지"]
AFTER = ("동의를 거부하실 수 있으며, 거부하시면 의견 모집에 참여하실 수 없습니다.",)
WIDE, NARROW = [40, 420, 740, 1140], [10, 130, 240, 380]


@pytest.mark.parametrize("columns,style", [(WIDE, {}), (WIDE, {"borders": "horizontal"}), (WIDE, {"borders": "none", "pad": 16}), (NARROW, {"size": 13, "pad": 6}), (NARROW, {"size": 13, "pad": 12, "borders": "none"})])
@pytest.mark.parametrize("rows", [[CONTEST, SURVEY], [SURVEY, TALK, CONTEST]])
def test_HTML_RETENTION_ROWS_one_row_per_purpose(rows, columns, style, maker):  # noqa: F811
    wrap = (lambda row: [cell.replace("일로부터 ", "일로부터\n").replace(", ", ",\n") for cell in row]) if columns is NARROW else (lambda row: row)
    maker.start(consent_table(TITLE, columns, [HEAD, *map(wrap, rows)], AFTER, **style))
    for document in (maker.make(), maker.make_from_form()):
        assert document.rows == rows, document.rows
        assert "2개월 " + rows[-1][2] not in document.body and "의견 모집에 참여하실 수 없습니다" in document.body
    assert maker.made["placeholders"] == []


def test_HTML_RETENTION_ROWS_column_order_and_other_columns(maker):  # noqa: F811
    """열의 순서가 달라도, 슬롯이 아닌 열이 있어도 그 행의 값끼리 묶인다"""
    head = ["구분", "보유 기간", "수집 항목", "수집 목적"]
    maker.start(consent_table(TITLE, [40, 200, 560, 820, 1180], [head, ["모집", CONTEST[2], CONTEST[1], CONTEST[0]], ["조사", SURVEY[2], SURVEY[1], SURVEY[0]]], AFTER))
    assert maker.make().rows == [CONTEST, SURVEY]


def test_HTML_RETENTION_ROWS_merged_cell_is_repeated(maker):  # noqa: F811
    maker.start(consent_table(TITLE, WIDE, [HEAD, CONTEST, [SURVEY[0], MERGED, SURVEY[2]]], AFTER))
    assert maker.make().rows == [CONTEST, [SURVEY[0], CONTEST[1], SURVEY[2]]]


def test_HTML_RETENTION_ROWS_blank_cell_stays_blank(maker):  # noqa: F811
    """빈 칸에 윗 행의 값을 넣지 않는다"""
    maker.start(consent_table(TITLE, WIDE, [HEAD, CONTEST, [SURVEY[0], "", SURVEY[2]]], AFTER))
    document = maker.make()
    assert document.rows[0] == CONTEST and document.rows[1][0] == SURVEY[0] and document.rows[1][1].startswith("[입력 필요: ") and "items#2" in maker.made["placeholders"], document.rows


@pytest.mark.parametrize("rows", [[CONTEST, [*SURVEY[:2], ""]], [[*CONTEST[:2], ""], SURVEY], [CONTEST, [*TALK[:2], ""], SURVEY]])
def test_HTML_RETENTION_ROWS_blank_period_is_not_covered_by_another_row(rows, maker):  # noqa: F811
    """한 행의 보유기간만 비었을 때 다른 행의 기간을 모든 목적에 붙이지 않는다"""
    maker.start(consent_table(TITLE, WIDE, [HEAD, *rows], AFTER))
    document = maker.make()
    blank = next(index for index, row in enumerate(rows) if not row[2])
    assert [row[:2] for row in document.rows] == [row[:2] for row in rows] and document.rows[blank][2].startswith("[입력 필요: 보유 및 이용 기간]"), document.rows
    assert maker.made["placeholders"] == [f"retention_period#{blank + 1}"] and "값을 읽지 못함" in document.box


def test_HTML_RETENTION_ROWS_provision_table(maker):  # noqa: F811
    head = ["제공받는 자", "제공 목적", "제공 항목", "제공받는 자의 보유 기간"]
    rows = [["주식회사 솔향목재(02-000-0000)", "원목 견본 배송", "이름, 주소", "배송 완료일로부터 1개월"], ["주식회사 결나무(02-000-0001)", "도구 대여 안내", "연락처", "대여 종료일로부터 2개월"]]
    maker.start(consent_table("[선택] 개인정보 제3자 제공 동의", [40, 420, 660, 880, 1240], [head, *rows], AFTER))
    document = maker.make()
    assert document.rows == rows and "제공받는 자의 연락처" not in document.cells, (document.rows, document.cells)


@pytest.mark.parametrize("second,words", [("3년", "3년 [입력 필요: 기산점"), ("영구 보관", "[입력 필요: 보유 및 이용 기간]")])
def test_HTML_RETENTION_ROWS_only_the_flagged_row_is_left_open(second, words, maker):  # noqa: F811
    maker.start(consent_table(TITLE, WIDE, [HEAD, CONTEST, [*SURVEY[:2], second]], AFTER))
    assert "deficient" in maker.findings("CMN-03-01")
    document = maker.make()
    assert document.rows[0] == CONTEST and document.rows[1][:2] == SURVEY[:2] and document.rows[1][2].startswith(words), document.rows
    assert f"'{second}'" in document.box and "2행 보유 및 이용 기간" in document.box and CONTEST[2] not in document.box.split("원래 문구")[1][:20]
    assert maker.made["placeholders"] == ["retention_period#2"]


def test_HTML_RETENTION_ROWS_form_edits_one_row(maker):  # noqa: F811
    maker.start(consent_table(TITLE, WIDE, [HEAD, CONTEST, SURVEY], AFTER))
    plan = maker.plan()
    assert [field["key"] for field in plan["fields"]] == ["purpose#1", "items#1", "retention_period#1", "purpose#2", "items#2", "retention_period#2", "refusal_right"]
    assert plan["fields"][4]["label"] == "2행 개인정보 항목" and plan["fields"][4]["value"] == SURVEY[1]
    document = maker.make_from_form({"items#2": "", "purpose#1": "수강 후기집 발간"})
    assert document.rows[0] == ["수강 후기집 발간", *CONTEST[1:]] and document.rows[1][1] == "[입력 필요: 개인정보 항목]" and SURVEY[1] not in document.body


UNSURE = [["후기 공모전 심사,\n재료 선호도 조사,\n공방 이야기 연재", "이름, 연락처", "모집 종료일로부터 1개월\n조사 종료일로부터 2년"],
          ["의견 모집", "이름\n연락처\n사진", "모집 종료 시까지\n모집 종료일로부터 3개월"],
          ["모집 안내,\n결과 발표", "이름, 연락처", "발표 완료일로부터 1개월\n조사 종료 시까지\n모집 종료일로부터 2개월"]]


@pytest.mark.parametrize("row", UNSURE)
def test_HTML_RETENTION_ROWS_unsure_boundary_is_left_open(row, maker):  # noqa: F811
    maker.start(consent_table(TITLE, WIDE, [HEAD, row], AFTER, borders="none"))
    for document in (maker.make(), maker.make_from_form()):
        cell = document.cells["보유 및 이용 기간"]
        assert document.rows == [] and cell.startswith("[입력 필요: 보유 및 이용 기간]") and "retention_period" in maker.made["placeholders"], document.cells
        assert all(line in document.box and line not in document.body for line in row[2].split("\n")) and "행" in document.box, document.box


# ----- 나누지 않는 것 ------------------------------------------------------------------------------
@pytest.mark.parametrize("style", [{}, {"borders": "horizontal"}, {"borders": "none"}])
def test_HTML_RETENTION_ROWS_counterexample_wrapped_cell(style, maker):  # noqa: F811
    maker.start(consent_table(TITLE, WIDE, [HEAD, ["후기 공모전 심사", "이름,\n작품 사진", "공모전 종료일로부터\n1개월"]], AFTER, **style))
    document = maker.make()
    assert document.rows == [] and document.cells["보유 및 이용 기간"].startswith("공모전 종료일로부터 1개월"), document.cells


def test_HTML_RETENTION_ROWS_counterexample_one_period_for_all(maker):  # noqa: F811
    maker.start(consent_table(TITLE, WIDE, [HEAD, [*CONTEST[:2], "모집 종료일로부터 1개월"], [*SURVEY[:2], MERGED]], AFTER))
    document = maker.make()
    assert document.rows == [] and document.cells["보유 및 이용 기간"].startswith("모집 종료일로부터 1개월")


def test_HTML_RETENTION_ROWS_counterexample_label_lines(maker):  # noqa: F811
    maker.start(consent(TITLE, f"수집 목적: {CONTEST[0]}", f"수집 항목: {CONTEST[1]}", f"보유 기간: {CONTEST[2]}", *AFTER))
    assert maker.make().rows == []
