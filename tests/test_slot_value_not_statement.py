"""고지 칸 값 속 '동의' 표현은 동의 문구가 아니다 — 2026-12-20 사용자 지시(평가용 세트 5 s5_17 C5-02 잘못된 위반).

원리(유형 ID SLOT-VALUE-NOT-STATEMENT-*): 항목·목적·보유기간·제공받는 자·제공 목적 칸(고지 슬롯)의 값 줄에 있는 '동의' 표현
('…수신 동의 여부', '…수신 동의')은 처리하는 정보·목적의 설명이지, 체크하는 줄·제목(동의 문구)이 아니다. 그 줄을 동의 문구로 읽으면
마케팅 활용(처리) 동의만 있는 화면이 '광고 표시가 없는 광고 수신 동의'(C5-02 기준 1 위반)가 된다. 동의 문구 줄(rule_engine._statement_lines)은
제목과, 고지 칸 값이 아닌 동의 문장 줄이다(C5-01·C5-02 가 같은 줄을 본다).
변형: '라벨: 값' 항목 줄, 머리글 행 표의 항목 칸, 라벨 열 표의 값 칸(끝이 '…수신 동의'). 반례: 고지 칸 밖의 동의 문장 줄·제목의 수신 동의는
그대로 동의 문구(광고 수신 동의 블록 — 기준 1 위반 그대로).
합성 문구는 s5_17 캡처 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen

SIZE = 17
STEP = SIZE + 9


def analyse(screen: Screen, tmp_path, monkeypatch):
    path = tmp_path / "synthetic.png"
    screen.image.save(path)
    provider = FakeOcrProvider([OcrLine(text, bbox, 0.99) for text, bbox in screen.lines])
    monkeypatch.setattr(offline, "get_provider", lambda: provider)
    return offline.analyse_files([path])


def title(s: Screen, text: str) -> None:
    s.checkbox("unchecked", size=24)
    s.text(text, x=80, size=20, bold=True)


def row(s: Screen, cells: list[tuple[int, list[str]]]) -> None:
    top = s.y
    tallest = max(len(lines) for _, lines in cells)
    for x, lines in cells:
        for index, line in enumerate(lines):
            s.y = top + index * STEP
            s.text(line, x=x, size=SIZE, advance=False)
    s.y = top + tallest * STEP + 16


def inline_items() -> Screen:
    """'라벨: 값' 줄 — 항목 값 끝에 '문자 수신 동의 여부'."""
    s = Screen(width=820, height=420)
    title(s, "[선택] 홍보 목적의 개인정보 이용 동의")
    for line in ("이용 목적: 신상품 안내 및 할인 행사 참여 권유", "수집 항목: 성명, 휴대전화번호, 문자 수신 동의 여부", "보유 기간: 동의 철회 시까지"):
        s.text(line, x=40, size=SIZE)
    return s


def header_row_table() -> Screen:
    """머리글 행 표 — 항목 칸 둘째 줄에 '앱 알림 수신 동의 여부'."""
    s = Screen(width=900, height=440)
    title(s, "개인정보 마케팅 활용 동의 (선택)")
    row(s, [(60, ["항목"]), (380, ["이용 목적"]), (680, ["보유 기간"])])
    row(s, [(40, ["이름, 이메일 주소,", "앱 알림 수신 동의 여부"]), (330, ["맞춤 상품 안내 및", "판매 권유"]), (640, ["회원 탈퇴 시까지"])])
    return s


def label_column_table() -> Screen:
    """라벨 열 표 — 항목 값 칸이 '…SMS 수신 동의'로 끝남."""
    s = Screen(width=860, height=440)
    title(s, "[선택] 마케팅 목적 개인정보 수집·이용 동의")
    row(s, [(40, ["수집 항목"]), (240, ["연락처, 구매 내역, SMS 수신 동의"])])
    row(s, [(40, ["이용 목적"]), (240, ["새 상품 소식 안내 및 구매 권유"])])
    row(s, [(40, ["보유 기간"]), (240, ["동의 철회 시까지"])])
    return s


VARIANTS = {
    "SLOT-VALUE-NOT-STATEMENT-inline-items": inline_items,
    "SLOT-VALUE-NOT-STATEMENT-header-row-table": header_row_table,
    "SLOT-VALUE-NOT-STATEMENT-label-column-table": label_column_table,
}


def unit(result):
    units = [view for view in result["blocks"] if not view.is_master and not view.skip_reason]
    assert len(units) == 1, [view.header_text for view in result["blocks"]]
    return units[0]


def finding(result, view, rule):
    return next((f for f in result["findings"] if f["rule_id"] == rule and f.get("consent_block_id") == view.id), None)


@pytest.mark.parametrize("case", sorted(VARIANTS))
def test_SLOT_VALUE_NOT_STATEMENT_processing_only(case, tmp_path, monkeypatch):
    """고지 칸 값의 '수신 동의'는 광고 수신 동의 문구가 아니다 → 처리(마케팅 활용) 동의만 있는 화면(C5-02 기준 1 미흡 + 질의), 위반 아님."""
    result = analyse(VARIANTS[case](), tmp_path, monkeypatch)
    view = unit(result)
    assert {"items", "purpose"} <= set(view.slots), (case, view.slots)
    c502 = finding(result, view, "C5-02")
    assert c502 is not None and c502["status"] == "deficient", (case, c502)
    assert "광고성 정보 수신 동의가 화면에 없습니다" in c502["reason"], (case, c502["reason"])
    assert not [f["rule_id"] for f in result["findings"] if f["status"] == "violation"], case


def statement_outside_slots() -> Screen:
    """반례: 고지 칸 아래 따로 있는 동의 문장 줄은 동의 문구다(광고 수신 동의 블록). 이 줄은 마지막 칸(보유 기간) 값의 이어짐으로 묶이지만
    동의 문장으로 끝나므로 동의 문구로 남는다."""
    s = inline_items()
    s.y += 10
    s.text("본인은 위 내용을 확인하였으며 이벤트 문자 수신에 동의합니다.", x=40, size=SIZE)
    return s


def reception_title() -> Screen:
    """반례: 제목이 수신 동의면 칸 값과 관계없이 광고 수신 동의 블록이다."""
    s = Screen(width=820, height=420)
    title(s, "[선택] 문자 소식 수신 동의")
    for line in ("이용 목적: 신상품 안내 및 할인 행사 참여 권유", "수집 항목: 휴대전화번호, 문자 수신 동의 여부", "보유 기간: 동의 철회 시까지"):
        s.text(line, x=40, size=SIZE)
    return s


@pytest.mark.parametrize("make", [statement_outside_slots, reception_title], ids=["SLOT-VALUE-NOT-STATEMENT-neg-statement-line", "SLOT-VALUE-NOT-STATEMENT-neg-title"])
def test_SLOT_VALUE_NOT_STATEMENT_real_statements_still_count(make, tmp_path, monkeypatch):
    result = analyse(make(), tmp_path, monkeypatch)
    view = unit(result)
    c502 = finding(result, view, "C5-02")
    assert c502 is not None and c502["status"] == "violation", c502   # '광고' 표시 없는 광고 수신 동의(상세가 보임) — 기준 1 위반 그대로
