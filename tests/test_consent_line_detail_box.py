"""동의 줄 + 바로 아래 상세 상자를 한 판정 단위로 묶기 — 4(웨딩, 2026-11-25 사용자 승인).

원리(유형 ID LINE-PLUS-BOX): "컨트롤만 있고 고지 슬롯 없는 동의 줄 + 바로 아래 고지 슬롯만 있고 컨트롤 없는 상자 + 두 제목의 [필수]/[선택] 표시
일치"면 한 동의다. 동의 줄을 아래 상자의 판정 단위에 합친다(상자 제목이 단위 제목, 동의 줄의 체크박스가 그 단위의 동의 수단).
실측: 개발용 web_wedding_member_01 — '증빙 자료 분석을 위한 … 동의합니다. (필수)'(체크박스) + 회색 상자 '[필수] 개인정보 수집 및 이용 동의'
(항목·목적·보유기간)가 두 블록으로 갈려 상자 블록은 '동의 수단 없음', 동의 줄 블록은 '고지사항 없음'이었다(확정 정답 D: 판정은 상자 블록).
반례: 각자 상세가 있는 동의 줄 두 개, 목록의 '>' 항목, [필수]/[선택] 표시가 다른 경우는 합치지 않는다.

문구는 원래 캡처 문구와 겹치지 않게 지었다(OCR 없음, 영역 좌표를 직접 만든다).
"""
from __future__ import annotations

import pytest

from test_structure_units import run


def line(text: str) -> list:
    return [[("□", 40.0), (text, 80.0)]]


def box(header: str) -> list:
    return [header, "· 수집 항목: 이름, 예약 번호", "· 수집 목적: 객실 업그레이드 대상 확인", "· 보유 및 이용 기간: 확인 완료 후 즉시 파기"]


def units(views):
    return [view for view in views if not view.skip_reason]


@pytest.mark.parametrize("statement, header", [
    ("예약 확인서 분석을 위한 개인정보 수집에 동의합니다. (필수)", "[필수] 개인정보 수집 및 이용 동의"),
    ("[선택] 회원 등급 심사용 정보 수집에 동의합니다", "(선택) 등급 심사 정보 수집 동의"),
    ("(필수) 이벤트 응모 확인을 위한 정보 수집 동의", "[필수] 응모 정보 수집·이용"),
])
def test_line_plus_box_is_one_unit(statement, header):
    views, _ = run([line(statement), box(header)])
    judged = units(views)
    assert len(judged) == 1, [view.header_text for view in judged]
    unit = judged[0]
    assert unit.header_text == header
    assert unit.controls, "동의 줄의 체크박스가 단위의 동의 수단이어야 한다"
    assert views[0].skip_code == "merged" and views[0].merged_into == unit.id


def test_line_plus_box_counter_each_has_details():
    """반례: 각자 상세(슬롯)가 있는 동의 줄 두 개는 합치지 않는다."""
    first = [[("□", 40.0), ("[필수] 숙박 예약 정보 수집 동의", 80.0)], "· 수집 항목: 이름", "· 보유 기간: 숙박 종료 후 1년"]
    views, _ = run([first, box("[필수] 개인정보 수집 및 이용 동의")])
    assert len(units(views)) == 2


def test_line_plus_box_counter_list_item():
    """반례: 목록의 '>' 항목(상세가 다른 화면)은 아래 블록을 흡수하지 않는다."""
    item = [[("□", 40.0), ("[필수] 개인정보 수집 및 이용 동의", 80.0), (">", 640.0)]]   # 목록 화면처럼 '>'는 줄 끝의 따로 읽힌 글자
    views, _ = run([item, box("[필수] 위치 정보 수집 및 이용 동의")])
    assert len(units(views)) == 2


def test_line_plus_box_counter_marker_mismatch():
    """반례: [필수]/[선택] 표시가 다르면 다른 동의다."""
    views, _ = run([line("예약 확인서 분석을 위한 개인정보 수집에 동의합니다. (필수)"), box("[선택] 개인정보 수집 및 이용 동의")])
    assert len(units(views)) == 2
