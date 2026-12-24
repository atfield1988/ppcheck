"""값이 빈 고지 칸은 '있음'도 '누락'도 아니고 확인필요다(2026-12-23 사용자 결정 Q4, 2026-12-24 지시 묶음 3-2, 외부 감사 검증 IA-27). OCR 없음.

원리(BLANK-CELL): 머리글 행 표에서 라벨(머리글)이 있고 그 열의 값이 비면 '칸은 있으나 값을 읽지 못함 — 실제로 비어 있는지 원본 확인'이다.
전에는 머리글만 있으면 고지한 것으로 보아 적합이었다. 일부 행만 비어도 같고, 어느 행인지 적는다. 칸 자체가 없으면 기존대로 누락(미흡)이다.
- 일부 행이 비었는지는 표 선으로 칸을 확실히 나눌 수 있을 때만 본다(선이 없으면 병합된 칸과 구분할 수 없다).
- 변형: 열(목적·항목·보유기간·제공받는 자·제공 목적), 유형(선택·필수·안내문·제3자 제공·국외 이전), 표 선(전체·가로줄만·연한 선·바탕색만), 빈 행의 위치, 한 블록의 두 번째 표.
대조(빈 칸이 아님): 병합된 칸(목적은 여러 행, 보유기간은 하나), 칸 안에서 줄이 바뀐 값, '-'를 적은 칸, 옆 칸과 한 줄로 읽힌 칸, 라벨 열 표(그대로).
"""
from __future__ import annotations

import pytest

from app.services import offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen
from table_screens import MERGED, consent_table, draw_table
from test_api_e2e import all_pages, analyse as analyse_api, client, ocr  # noqa: F401 (client·ocr 는 fixture)

REFUSAL = "동의를 거부할 권리가 있으며, 거부하셔도 불이익이 없습니다."
BLANK = "칸은 있으나 값을 읽지 못함"
ASK = "실제로 비어 있는지 원본 확인"
THREE = (40, 340, 620, 940)
HEAD = ["수집 목적", "수집 항목", "보유 기간"]
FIRST = ["전시 관람 후기 분석", "이름, 관람일", "후기 등록일로부터 1년"]
SECOND = ["전시 만족도 통계", "연령대, 거주 지역", "후기 등록일로부터 6개월"]
THIRD = ["전시 추천 목록 작성", "관심 분야", "후기 등록일로부터 3개월"]


@pytest.fixture()
def analyse(tmp_path, monkeypatch):
    def run(screen: Screen):
        path = tmp_path / "synthetic.png"
        screen.image.save(path)
        monkeypatch.setattr(offline, "get_provider", lambda: FakeOcrProvider([OcrLine(text, bbox, 0.99) for text, bbox in screen.lines]))
        return offline.analyse_files([path])
    return run


def found(result, rule: str) -> tuple[str, str]:
    """그 규칙의 가장 나쁜 판정과 사유."""
    order = ("violation", "deficient", "needs_review", "conforming", "not_applicable")
    finding = min((item for item in result["findings"] if item["rule_id"] == rule), key=lambda item: order.index(item["status"]))
    return finding["status"], finding["reason"]


def without(row: list[str], *columns: int) -> list[str]:
    return ["" if index in columns else value for index, value in enumerate(row)]


OPTIONAL = "[선택] 전시 관람 후기 정보 수집·이용 동의"
MANDATORY = "[필수] 전시 관람 후기 정보 수집·이용 동의"
PROVISION = "[선택] 개인정보 제3자 제공 동의"
FOUR = (40, 420, 660, 880, 1180)
PROVISION_HEAD = ["제공받는 자", "제공 목적", "제공 항목", "제공받는 자의 보유 기간"]
PROVISION_ROW = ["주식회사 가람미술(02-000-0000)", "공동 전시 운영", "이름, 연락처", "제공일로부터 1년"]

COLUMNS = {
    "optional-purpose": (OPTIONAL, THREE, HEAD, FIRST, 0, "C1-01", "수집·이용 목적"),
    "optional-items": (OPTIONAL, THREE, HEAD, FIRST, 1, "C1-01", "개인정보 항목"),
    "optional-retention": (OPTIONAL, THREE, HEAD, FIRST, 2, "C1-01", "보유 및 이용 기간"),
    "mandatory-items": (MANDATORY, THREE, HEAD, FIRST, 1, "CMN-03-01", "개인정보 항목"),
    "mandatory-retention": (MANDATORY, THREE, HEAD, FIRST, 2, "CMN-03-01", "보유 및 이용 기간"),
    "provision-recipient": (PROVISION, FOUR, PROVISION_HEAD, PROVISION_ROW, 0, "C3-01", "제공받는 자"),
    "provision-purpose": (PROVISION, FOUR, PROVISION_HEAD, PROVISION_ROW, 1, "C3-01", "제공받는 자의 이용 목적"),
    "provision-retention": (PROVISION, FOUR, PROVISION_HEAD, PROVISION_ROW, 3, "C3-01", "보유 및 이용 기간"),
}


@pytest.mark.parametrize("borders", ["all", "horizontal", "none"])
@pytest.mark.parametrize("case", sorted(COLUMNS))
def test_BLANK_CELL_whole_column_needs_review(case, borders, analyse):
    """머리글은 있고 값이 하나도 없는 열. 열 자체가 비었으므로 표 선이 없어도 안다."""
    title, columns, head, row, blank, rule, label = COLUMNS[case]
    status, reason = found(analyse(consent_table(title, columns, [head, without(row, blank)], [REFUSAL], borders=borders)), rule)
    assert status == "needs_review", (status, reason)
    assert f"{label} {BLANK}" in reason and ASK in reason
    assert "찾지 못했습니다" not in reason


@pytest.mark.parametrize("case", sorted(COLUMNS))
def test_BLANK_CELL_missing_column_stays_deficient(case, analyse):
    """대조: 칸 자체가 없으면 기존대로 누락이다."""
    title, columns, head, row, blank, rule, _ = COLUMNS[case]
    keep = [index for index in range(len(head)) if index != blank]
    edges = [columns[0], *(columns[index + 1] for index in keep)]
    status, reason = found(analyse(consent_table(title, edges, [[head[i] for i in keep], [row[i] for i in keep]], [REFUSAL])), rule)
    assert status == "deficient" and BLANK not in reason


def test_BLANK_CELL_specific_rules_do_not_pass_on_a_blank_value(analyse):
    """값을 보고 판단하는 규칙도 빈 값으로 적합을 내지 않는다(보유기간의 구체성, 제공받는 자 특정)."""
    result = analyse(consent_table(OPTIONAL, THREE, [HEAD, without(FIRST, 2)], [REFUSAL]))
    status, reason = found(result, "CMN-03-01")
    assert status == "needs_review" and BLANK in reason and reason.count(BLANK) == 1
    status, reason = found(analyse(consent_table(PROVISION, FOUR, [PROVISION_HEAD, without(PROVISION_ROW, 0)], [REFUSAL])), "C3-02")
    assert status == "needs_review" and BLANK in reason


def test_BLANK_CELL_mandatory_consent_reports_the_blank_once(analyse):
    status, reason = found(analyse(consent_table(MANDATORY, THREE, [HEAD, without(FIRST, 2)], [REFUSAL])), "CMN-03-01")
    assert status == "needs_review" and reason.count(BLANK) == 1


def test_BLANK_CELL_notice_document(analyse):
    head, row = ["수집 항목", "법적 근거", "보유 기간"], ["이름, 연락처", "", "전시 예약 종료일로부터 1년"]
    status, reason = found(analyse(consent_table("전시 예약 개인정보 처리 안내", THREE, [head, row], control=False)), "A1-02")
    assert status == "needs_review" and BLANK in reason
    assert "적혀 있습니다" not in reason   # 빈 칸을 '관계 법령 수준으로만 적혀 있다'고 쓰지 않는다


@pytest.mark.parametrize("blank, label", [(0, "제공받는 자"), (1, "이전되는 국가")])
def test_BLANK_CELL_overseas_blank_is_neither_missing_nor_vague(blank, label, analyse):
    head = ["이전받는 자", "이전되는 국가", "이전 항목", "보유 기간"]
    row = ["가람클라우드(help@example.com)", "일본", "이름, 연락처", "이전일로부터 1년"]
    result = analyse(consent_table("[선택] 개인정보 국외 이전 동의", FOUR, [head, without(row, blank)], [REFUSAL]))
    _, reason = found(result, "C6-01")
    assert f"{label} {BLANK}" in reason
    for claim in ("제3호", "포괄적으로", "국가명이 보이지", "법인인지"):
        assert claim not in reason.replace("국가, 시기", ""), reason


def test_BLANK_CELL_overseas_transfer(analyse):
    head = ["이전받는 자", "이전되는 국가", "이전 항목", "보유 기간"]
    row = ["가람클라우드(help@example.com)", "일본", "", "이전일로부터 1년"]
    screen = consent_table("[선택] 개인정보 국외 이전 동의", FOUR, [head, row], [REFUSAL])
    status, reason = found(analyse(screen), "C6-01")
    assert BLANK in reason and "항목" in reason.split(BLANK)[0]


ROWS = {
    "second-of-two": ([FIRST, without(SECOND, 2)], "2번째 행", "전시 만족도 통계"),
    "first-of-two": ([without(FIRST, 2), SECOND], "1번째 행", "전시 관람 후기 분석"),
    "middle-of-three": ([FIRST, without(SECOND, 2), THIRD], "2번째 행", "전시 만족도 통계"),
    "wrapped-neighbour": ([FIRST, ["전시 만족도\n통계", "연령대,\n거주 지역", ""]], "2번째 행", "전시 만족도 통계"),
}


@pytest.mark.parametrize("style", [{}, {"borders": "horizontal"}, {"line": (225, 225, 225)}, {"tint": (228, 236, 250)}], ids=["ruled", "horizontal-only", "light-line", "tinted-head"])
@pytest.mark.parametrize("case", sorted(ROWS))
def test_BLANK_CELL_one_row_needs_review_and_is_named(case, style, analyse):
    rows, number, label = ROWS[case]
    for rule in ("C1-01", "CMN-03-01"):
        status, reason = found(analyse(consent_table(OPTIONAL, THREE, [HEAD, *rows], [REFUSAL], **style)), rule)
        assert status == "needs_review", (rule, status, reason)
        assert BLANK in reason and number in reason and label in reason and ASK in reason


def test_BLANK_CELL_first_column_row_is_named_by_the_next_column(analyse):
    status, reason = found(analyse(consent_table(OPTIONAL, THREE, [HEAD, FIRST, without(SECOND, 0)], [REFUSAL])), "C1-01")
    assert status == "needs_review" and "2번째 행" in reason and "연령대, 거주 지역" in reason


def test_BLANK_CELL_second_table_of_the_block(analyse):
    """한 블록에 표가 둘이면 둘째 표의 빈 열을 첫 표의 값으로 채워 넘어가지 않는다."""
    s = consent_table(OPTIONAL, THREE, [HEAD, FIRST])
    s.y += 10
    draw_table(s, THREE, [HEAD, without(SECOND, 2)])
    s.text(REFUSAL, size=22)
    status, reason = found(analyse(s), "CMN-03-01")
    assert status == "needs_review" and BLANK in reason and "표 2" in reason


NOT_BLANK = {
    "merged-retention-top": ([FIRST, [*SECOND[:2], MERGED], [*THIRD[:2], MERGED]], {}),
    "merged-retention-middle": ([FIRST, [*SECOND[:2], MERGED], [*THIRD[:2], MERGED]], {"valign": "middle"}),
    "merged-purpose": ([FIRST, [MERGED, *SECOND[1:]]], {"valign": "middle"}),
    "wrapped-cell": ([["전시 관람\n후기 분석", "이름,\n관람일", "후기 등록일로부터\n1년"], SECOND], {}),
    "short-cell-beside-long-cell": ([["전시 관람 후기를\n모아 다음 전시의\n운영 방식을 분석", "이름", "후기 등록일로부터 1년"], SECOND], {}),
    "dash-cell": ([FIRST, [*SECOND[:2], "-"]], {}),
}


@pytest.mark.parametrize("borders", ["all", "horizontal", "none"])
@pytest.mark.parametrize("case", sorted(NOT_BLANK))
def test_BLANK_CELL_counterexamples_are_not_blank(case, borders, analyse):
    rows, style = NOT_BLANK[case]
    result = analyse(consent_table(OPTIONAL, THREE, [HEAD, *rows], [REFUSAL], borders=borders, **style))
    assert not [item["rule_id"] for item in result["findings"] if BLANK in item["reason"]]


def test_BLANK_CELL_unruled_partial_blank_is_left_as_before(analyse):
    """표 선이 없으면 일부 행이 빈 것과 병합된 칸을 구분할 수 없어 기존대로 둔다."""
    result = analyse(consent_table(OPTIONAL, THREE, [HEAD, FIRST, without(SECOND, 2)], [REFUSAL], borders="none"))
    assert not [item["rule_id"] for item in result["findings"] if BLANK in item["reason"]]


def test_BLANK_CELL_cells_read_as_one_line_are_not_blank(analyse):
    """OCR 이 옆 칸까지 한 줄로 읽은 값은 두 칸에 걸쳐 있다 — 빈 칸이 아니다."""
    s = consent_table(OPTIONAL, THREE, [HEAD, FIRST, SECOND], [REFUSAL])
    left, right = (next(line for line in s.lines if line[0] == value) for value in SECOND[1:])
    s.lines = [line for line in s.lines if line not in (left, right)] + [(f"{left[0]} {right[0]}", (left[1][0], left[1][1], right[1][2], right[1][3]))]
    result = analyse(s)
    assert not [item["rule_id"] for item in result["findings"] if BLANK in item["reason"]]


def test_BLANK_CELL_label_column_table_is_unchanged(analyse):
    """대조: 라벨 열 표에서 값이 빈 라벨은 기존대로 '찾지 못함'이다."""
    s = consent_table(OPTIONAL, (40, 300, 900), [["수집 목적", FIRST[0]], ["수집 항목", FIRST[1]], ["보유 기간", ""]], [REFUSAL], tint=None)
    status, reason = found(analyse(s), "C1-01")
    assert status == "deficient" and BLANK not in reason


def test_BLANK_CELL_survives_a_rules_only_rerun(client, ocr):  # noqa: F811
    """글자를 고친 뒤 규칙만 다시 돌려도(이미지를 다시 보지 않음) 빈 행을 그대로 안다."""
    _, analysis_id = analyse_api(client, ocr, [consent_table(OPTIONAL, THREE, [HEAD, FIRST, without(SECOND, 2)], [REFUSAL])])
    base = f"/api/v1/analyses/{analysis_id}"

    def reason() -> str:
        return next(item["reason"] for item in all_pages(client, f"{base}/findings") if item["rule_id"] == "C1-01")
    before = reason()
    assert BLANK in before and "2번째 행" in before
    region = next(item for item in all_pages(client, f"{base}/regions") if item["text"] == FIRST[1])
    response = client.post(f"{base}/corrections", json={"region_id": region["id"], "patch": {"text": "이름, 관람 날짜"}, "rerun_rules": True})
    assert response.status_code == 202, response.text
    assert reason() == before


@pytest.mark.parametrize("case", ["optional-retention", "mandatory-retention", "provision-recipient"])
def test_BLANK_CELL_emphasis_is_not_judged_on_the_label(case, analyse):
    """강조할 값이 없는 칸을 라벨 글자로 대신 판단하지 않는다(라벨이 보통 글씨여도 미흡이 아니고, 굵어도 적합이 아니다)."""
    title, columns, head, row, blank, _, label = COLUMNS[case]
    result = analyse(consent_table(title, columns, [head, without(row, blank)], [REFUSAL]))
    for item in result["findings"]:
        if item["rule_id"] == "CMN-04-01":
            assert item["status"] != "conforming"
            assert label not in item["reason"].split("구분되도록")[-1].split("이 내용을")[0] or BLANK in item["reason"]
