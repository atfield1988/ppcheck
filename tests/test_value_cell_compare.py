"""표 값 칸끼리 비교한 과잉 강조(유형 ID VALUE-CELL-COMPARE, 2026-12-22 세트 5 마무리 B3 — s5_20 CMN-04-01).

원인: 값이 한두 줄뿐인 표는 본문 문장 표본이 적어 굵은 칸·머리글이 기준선(중앙값)을 차지한다. 그러면 굵은 목적 칸이 '기준선과 같은 굵기'로 읽힌다.
원리: 같은 표의 값 칸은 같은 서식이 보통이므로, 항목 칸이 보통 글씨인데 일반 목적 칸의 모든 줄이 항목 칸보다 굵기 임계(stroke_density_ratio_min)만큼 굵으면
일반 목적을 강조한 것이다(강조 대상은 시행령 제17조제3항의 중요한 내용뿐). 글자 크기가 다르면 획 비율을 견줄 수 없어 보지 않는다.
반례: 모든 칸이 보통 글씨, 모든 칸이 같은 굵기, 목적 강조가 허용되는 마케팅 목적.
"""
from __future__ import annotations

import pytest

from screens import Screen
from test_emphasis_baseline import analyse, status, unit_of

DARK = (25, 25, 35)
OVER = "강조 대상이 아닌 내용"


def header_table(title, cells, tail, size=20, bold=("purpose", "retention")):
    """머리글 행 표. cells: [(머리글, 종류, [값 줄])], 머리글은 모두 굵다."""
    s = Screen(width=1100, height=560)
    s.text(title, size=24, bold=True)
    s.y += 16
    xs = [40 + 350 * index for index in range(len(cells))]
    for x, (label, _, _) in zip(xs, cells):
        s.text(label, x=x, size=size, bold=True, color=DARK, advance=False)
    s.y += int(size * 2.4)
    top = s.y
    for x, (_, kind, lines) in zip(xs, cells):
        s.y = top
        for line in lines:
            s.text(line, x=x, size=size, bold=kind in bold, color=DARK, advance=False)
            s.y += int(size * 1.35)
    s.y = top + int(size * 1.35) * 2 + 40
    s.text(tail, size=size - 2, color=(70, 70, 75))
    return s


def label_table(title, rows, size=21, bold=("purpose", "retention")):
    s = Screen(width=1000, height=620)
    s.text(title, size=25, bold=True)
    s.y += 14
    for label, kind, value in rows:
        s.text(label, x=50, size=size, bold=True, color=DARK, advance=False)
        s.text(value, x=360, size=size, bold=kind in bold, color=DARK, advance=False)
        s.y += int(size * 2.2)
    return s


TAIL = "동의를 거부할 권리가 있으며, 거부하시면 견학 신청이 접수되지 않습니다."
CELLS = [("수집 항목", "items", ["보호자 이름, 연락처, 학교명"]), ("수집 및 이용 목적", "purpose", ["견학 일정 조율, 참가 확인"]), ("보유 및 이용 기간", "retention", ["견학 종료일로부터", "3개월 보관 후 파기"])]
ORDER = [CELLS[1], CELLS[0], CELLS[2]]
ROWS = [("수집 목적", "purpose", "공방 수업 참가자 확인"), ("수집 항목", "items", "수강생 이름, 비상 연락처"), ("보유 기간", "retention", "수업 종료일로부터 1개월"),
        ("동의 거부 권리", "refusal", "거부할 권리가 있으며 거부하시면 수업 신청이 제한됩니다.")]
VARIANTS = {
    "header_row_items_first": (lambda bold: header_table("[필수] 견학 신청 개인정보 수집·이용 동의", CELLS, TAIL, bold=bold), "학교명"),
    "header_row_purpose_first": (lambda bold: header_table("[필수] 견학 신청 개인정보 수집·이용 동의", ORDER, TAIL, size=24, bold=bold), "학교명"),
    "label_column": (lambda bold: label_table("[필수] 공방 수업 개인정보 수집·이용 동의", ROWS, bold=bold), "비상 연락처"),
}


def over(result, view) -> bool:
    return any(OVER in f["reason"] for f in result["findings"] if f["rule_id"] == "CMN-04-01" and f["consent_block_id"] == view.id)


@pytest.mark.parametrize("name", sorted(VARIANTS))
def test_VALUE_CELL_COMPARE_bold_general_purpose_is_over_emphasis(name, tmp_path, monkeypatch):
    build, needle = VARIANTS[name]
    result = analyse(build(("purpose", "retention")), tmp_path, monkeypatch)
    view = unit_of(result, needle)
    assert over(result, view) and status(result, view, "CMN-04-01") == "deficient", [f["reason"] for f in result["findings"] if f["rule_id"] == "CMN-04-01"]


@pytest.mark.parametrize("bold", [(), ("retention",), ("purpose", "retention", "items")])
@pytest.mark.parametrize("name", sorted(VARIANTS))
def test_VALUE_CELL_COMPARE_counterexamples(name, bold, tmp_path, monkeypatch):
    build, needle = VARIANTS[name]
    result = analyse(build(bold), tmp_path, monkeypatch)
    view = unit_of(result, needle)
    reasons = " ".join(f["reason"] for f in result["findings"] if f["rule_id"] == "CMN-04-01" and f["consent_block_id"] == view.id)
    assert "값 칸과 비교" not in reasons, reasons   # 새 비교가 만드는 지적이 없다


def test_VALUE_CELL_COMPARE_counterexample_marketing_purpose(tmp_path, monkeypatch):
    cells = [CELLS[0], ("수집 및 이용 목적", "purpose", ["할인 행사 등 마케팅 활용"]), CELLS[2]]
    result = analyse(header_table("[선택] 개인정보 마케팅 활용 동의", cells, TAIL), tmp_path, monkeypatch)
    assert not over(result, unit_of(result, "학교명"))
