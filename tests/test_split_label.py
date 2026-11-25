"""두 줄로 나뉜 라벨 칸·머리글 칸 — 4(b)(2026-11-25 사용자 승인).

원리(유형 ID SPLIT-LABEL): 좁은 라벨 칸·머리글 칸에서 라벨이 두 줄로 줄바꿈되면('보유' / '기간', '보유 기' / '간', '제공받는' / '자')
한 줄씩은 라벨이 아니라 슬롯을 못 찾는다(실측: 개발용 mobile_kakao_signup 표 1~4의 보유기간 칸, mobile_employee_spouse_01 머리글
'제공받는/자'). 위아래로 붙은 두 줄(줄 간격이 글자 높이 이하, 왼쪽 끝 또는 가운데가 맞음)이 각각은 라벨이 아니고 **합친 결과가 기존 슬롯
라벨 어휘와 정확히 일치할 때만** 한 라벨로 읽는다(5단계 C-2 '라벨 첫 글자가 떨어진 줄'·머리글 두 줄 합치기와 같은 조건).
반례: 합친 결과가 라벨 어휘와 정확히 같지 않거나('보유'+'기간 안내'), 한쪽이 이미 라벨이면('목적'+'확인') 합치지 않는다.

문구는 원래 캡처 문구와 겹치지 않게 지었다(OCR 없음, 영역 좌표를 직접 만든다).
"""
from __future__ import annotations

import pytest

from test_structure_units import LINE_H, run, screen, status
from app.services import pipeline

HEADER = "[필수] 개인정보 수집·이용 동의"


def label_column(upper: str, lower: str, value: str) -> list:
    """라벨 열 표: 목적·항목 행 + 두 줄 라벨의 보유기간 행(값은 첫 줄 옆)."""
    return [HEADER, [("목적", 40.0), ("주문 상품 배송", 200.0)], [("항목", 40.0), ("이름, 주소", 200.0)],
            [(upper, 40.0), (value, 200.0)], [(lower, 40.0)], "동의를 거부할 수 있으나 거부 시 주문이 불가합니다.", [("□", 40.0), ("동의합니다", 80.0)]]


@pytest.mark.parametrize("upper, lower, value", [
    ("보유", "기간", "주문 완료 후 3개월"),
    ("보유 기", "간", "배송 완료일로부터 6개월"),
    ("보유 및 이용", "기간", "회원 탈퇴 시까지"),
])
def test_split_label_column_retention(upper, lower, value):
    views, findings = run([label_column(upper, lower, value)])
    slot = views[0].slots.get("retention_period")
    assert slot is not None and slot["value"] == value, views[0].slots
    assert status(findings, "CMN-03-01", views[0]) == "conforming"


@pytest.mark.parametrize("upper, lower", [("보유", "기간 안내"), ("목적", "확인")])
def test_split_label_counter_not_exact_or_already_label(upper, lower):
    """반례: 합친 결과가 라벨 어휘와 정확히 같지 않거나 한쪽이 이미 라벨이면 합치지 않는다(보유기간 라벨이 생기지 않음)."""
    views, _ = run([label_column(upper, lower, "주문 완료 후 3개월")])
    assert "retention_period" not in views[0].slots or views[0].slots["retention_period"]["value"] != "주문 완료 후 3개월"


def header_row(upper: str, lower: str, recipient: str):
    """머리글 행 표: '제공받는' / '자' 두 줄 머리글(가운데 정렬)과 한 줄 머리글이 세로 가운데에 놓인 표(행 높이가 칸마다 다름)."""
    rows = [HEADER.replace("수집·이용", "제3자 제공"),
            [(upper, 40.0)],
            [("항목", 220.0), ("제공 목적", 380.0), ("보유 기간", 560.0)],
            [(lower, 40.0)],
            [(recipient, 40.0), ("이름", 220.0), ("예약 확인", 380.0), ("이용 종료 시까지", 560.0)],
            [("□", 40.0), ("동의합니다", 80.0)]]
    regions, defs, height = screen([rows])
    by_text = {region["text"]: region for region in regions if region["kind"] == "text"}
    top, bottom = by_text[upper], by_text[lower]
    middle = by_text["항목"]["vy1"]
    # 두 줄 머리글을 한 줄 머리글의 위·아래로 붙인다(사이 간격 4px), 아래 줄은 가운데 정렬
    for region, y in ((top, middle - LINE_H / 2 - 2), (bottom, middle + LINE_H / 2 + 2)):
        region["vy1"], region["vy2"] = y, y + LINE_H
        region["bbox"] = [region["bbox"][0], y, region["bbox"][2], y + LINE_H]
    width = (top["bbox"][2] - top["bbox"][0] - (bottom["bbox"][2] - bottom["bbox"][0])) / 2
    bottom["bbox"] = [top["bbox"][0] + width, bottom["bbox"][1], top["bbox"][0] + width + bottom["bbox"][2] - bottom["bbox"][0], bottom["bbox"][3]]
    views, _, findings = pipeline.assess(regions, defs, [], {"document_type": "auto"}, height)
    return views, findings


@pytest.mark.parametrize("upper, lower, recipient", [
    ("제공받는", "자", "주식회사 바른여행"),
    ("제공 받는", "자", "한빛렌터카 주식회사"),
    ("제공", "받는 자", "푸른숙박 주식회사"),
])
def test_split_label_header_row_recipient(upper, lower, recipient):
    views, _ = header_row(upper, lower, recipient)
    slot = views[0].slots.get("recipient")
    assert slot is not None and slot["value"] == recipient, views[0].slots
    assert "items" in views[0].slots and lower not in views[0].slots["items"]["value"]
