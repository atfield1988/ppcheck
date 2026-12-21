"""배경색이 다른 표 라벨·머리글 칸은 강조 기준선 표본이 아니다(유형 ID BASELINE-TINTED-LABEL, 2026-12-21 세트 5 후속 4단계 B1·B2 — s5_18 CMN-04-01).

원인: 표본(본문 문장 행)이 적은 표에서 색칠한 라벨 칸과 흰 본문이 반반이면 배경 기준선(중앙값)이 두 색의 중간이 되어, 흰 바탕의 보통 글씨까지
모든 줄이 '배경이 다른 줄'(색 강조)로 읽혔다 → 강조 없는 중요 내용이 '강조됨', 일반 항목이 '과잉 강조'가 된다.
원리: 라벨·머리글 칸의 바탕색은 표 서식이지 본문의 보통 상태가 아니다. 라벨 칸(layout_cluster.table_label_cells — 머리글 행 표의 머리글 행, 라벨 열 표의
라벨 칸)의 배경이 나머지 표본과 background_contrast_min 이상 다르면 두 기준선(판정 단위 본문 문장 행·블록 본문 중앙값) 표본에서 모두 뺀다.
배경이 같은 머리글 칸은 아직 표본에 둔다 — 빼면 s5_20 에 판정 목록과 다른 미흡이 생겨 사용자 결정 대기(docs/metrics/emphasis_baseline_2026-12-21.md).
"""
from __future__ import annotations

import pytest

from app.services import layout_cluster
from screens import BLUE, Screen
from test_emphasis_baseline import analyse, row, status, unit_of

GRAY = (70, 70, 70)


def tinted(s: Screen, x1: int, x2: int, height: int, tint) -> None:
    s.draw.rectangle([x1, s.y - 10, x2, s.y - 10 + height], fill=tint)


def label_column(tint, rows, strong: bool) -> Screen:
    """색칠한 라벨 열 표. strong 이면 중요한 내용 값을 파란 굵은 글씨로 쓴다."""
    s = Screen(width=1000, height=1100)
    s.text("[선택] 개인정보 제3자 제공 동의", size=26, bold=True)
    s.y += 10
    for label, values, important in rows:
        height = max(60, 34 * len(values) + 24)
        tinted(s, 30, 330, height, tint)
        top = s.y
        s.text(label, x=50, size=20, bold=True, advance=False)
        for value in values:
            s.text(value, x=360, size=20, bold=strong and important, color=BLUE if strong and important else GRAY, advance=False)
            s.y += 34
        s.y = top + height + 2
    if strong:   # 본문 문장 행 4행 이상(baseline_prose_min_rows — 그보다 적으면 강조 줄이 다수인 블록 기준선을 쓰는 기존 한계)
        for line in ("동의는 언제든지 고객센터에서 철회하실 수 있으며", "철회하시면 이후의 제공을 바로 멈춥니다. 이미", "제공된 정보는 위 보유 기간이 끝나면 파기됩니다."):
            s.text(line, x=40, size=20, color=GRAY, advance=False)
            s.y += 32
    return s


def header_row(tint, strong: bool) -> Screen:
    """머리글 행만 진하게 칠한 표."""
    s = Screen(width=1000, height=800)
    s.text("[선택] 개인정보 제3자 제공 동의", size=26, bold=True)
    s.y += 10
    tinted(s, 30, 970, 46, tint)
    for x, label in ((40, "제공받는 자"), (200, "제공받는 자의 이용 목적"), (430, "제공하는 항목"), (580, "제공하는 방법"), (760, "보유 및 이용 기간")):
        s.text(label, x=x, size=19, bold=True, advance=False)
    s.y += 56
    for x, value, important in ((40, "푸른들농원", True), (200, "농산물 꾸러미 배송", True), (430, "이름", False), (580, "전산 연계 전송", False), (760, "배송 완료 시까지", True)):
        s.text(value, x=x, size=19, bold=strong and important, color=BLUE if strong and important else GRAY, advance=False)
    s.y += 70
    s.text("동의를 거부할 권리가 있으며 거부하시면 꾸러미를 받으실 수 없습니다.", size=19, color=GRAY)
    return s


FIVE = [("제공받는 자", ["주식회사 새참배달"], True), ("제공받는 자의 이용 목적", ["식단 배송과 배송 문의 응대"], True), ("제공하는 항목", ["이름, 배송지 주소"], False),
        ("제공받는 자의 보유 기간", ["배송 완료 후 1개월"], True), ("동의 거부 권리", ["거부할 권리가 있으며 거부하시면 배송이 제한됩니다."], False)]
SHUFFLED = [("제공하는 항목", ["보호자 이름, 비상 연락처"], False), ("동의 거부 권리 및 불이익", ["거부할 권리가 있으며 거부하시면 숙소 배정이 제한됩니다."], False),
            ("제공받는 자", ["솔바람수련원"], True), ("제공 목적", ["캠프 숙소 배정"], True), ("제공받는 자의 보유 기간", ["캠프 종료일까지"], True)]
SCREENS = {
    "blue_label_column": (lambda strong: label_column((80, 176, 208), FIVE, strong), "주식회사 새참배달", "이름, 배송지 주소"),
    "green_label_column_shuffled": (lambda strong: label_column((150, 200, 120), SHUFFLED, strong), "솔바람수련원", "보호자 이름, 비상 연락처"),
    "orange_header_row": (lambda strong: header_row((244, 176, 100), strong), "푸른들농원", "전산 연계 전송"),
}


@pytest.mark.parametrize("name", sorted(SCREENS))
def test_BASELINE_TINTED_LABEL_plain_cells_are_not_emphasized(name, tmp_path, monkeypatch):
    build, recipient, items = SCREENS[name]
    result = analyse(build(False), tmp_path, monkeypatch)
    view = unit_of(result, recipient)
    for needle in (recipient, items):
        assert not row(view, needle)["visual_features"]["is_emphasized"], (needle, row(view, needle)["visual_features"])
    reasons = " ".join(f["reason"] for f in result["findings"] if f["rule_id"] == "CMN-04-01" and f["consent_block_id"] == view.id)
    assert status(result, view, "CMN-04-01") == "deficient" and "제공받는 자" in reasons and "강조 대상이 아닌 내용" not in reasons, reasons


@pytest.mark.parametrize("name", sorted(SCREENS))
def test_BASELINE_TINTED_LABEL_counterexample_real_emphasis_stays(name, tmp_path, monkeypatch):
    """반례: 중요한 내용 값이 실제로 파랗고 굵으면 강조로 읽는다."""
    build, recipient, items = SCREENS[name]
    result = analyse(build(True), tmp_path, monkeypatch)
    view = unit_of(result, recipient)
    assert row(view, recipient)["visual_features"]["is_emphasized"] and not row(view, items)["visual_features"]["is_emphasized"]
    assert status(result, view, "CMN-04-01") == "conforming", [f["reason"] for f in result["findings"] if f["rule_id"] == "CMN-04-01"]


def test_table_label_cells_header_row_and_label_column():
    """라벨 칸 = 머리글 행 표의 머리글 행(라벨 아닌 짧은 칸 포함), 라벨 열 표의 라벨 열(사이의 라벨 아닌 칸·갈린 조각 포함). 값·문장은 아니다."""
    def cell(text, x, y):
        return {"id": f"{x}-{y}", "kind": "text", "text": text, "bbox": [x, y, x + len(text) * 16.0, y + 24.0], "vy1": y, "vy2": y + 24.0}
    header = [cell("구분", 40, 40), cell("수집 항목", 200, 40), cell("이용 목적", 420, 40), cell("보유 기간", 640, 40), cell("신규", 40, 90), cell("이름", 200, 90), cell("출입증 발급", 420, 90), cell("퇴사 시까지", 640, 90)]
    column = [cell("제공하는 자", 60, 40), cell("가람상사", 300, 40), cell("제공받는 자", 60, 90), cell("나루상사", 300, 90), cell("제공받는 자의", 50, 140), cell("보유 기간", 70, 166), cell("계약 종료 시까지", 300, 152),
              cell("제공 항목", 65, 220), cell("이름", 300, 220), cell("위 내용을 확인했습니다", 60, 300)]
    names = lambda cells: {item["text"] for item in cells if id(item) in layout_cluster.table_label_cells(cells)}  # noqa: E731
    assert names(header) == {"구분", "수집 항목", "이용 목적", "보유 기간"}
    assert names(column) == {"제공받는 자", "제공받는 자의", "보유 기간", "제공 항목"}
