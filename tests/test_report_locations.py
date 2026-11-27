"""보고서 '근거 위치': 행 라벨 + 셀 단위로 합친 좌표(실사용 점검 의견 6 — 1단계, 2026-11-27 사용자 결정). OCR 없음.

원리(유형 ID):
- REPORT-LOCATION: 근거 영역이 한 슬롯(목적·보유 기간 등)의 값 줄이면 줄바꿈으로 갈라진 좌표를 셀 하나(같은 장의 합집합)로 합치고
  행 라벨을 붙인다("보유 및 이용 기간: 1장 [x1, y1, x2, y2]"). 라벨 칸(줄 전체가 라벨)은 값 칸이 있으면 합치지 않는다.
  슬롯에 속하지 않는 영역·탐색 범위·다른 장의 영역은 따로 둔다(반례). finding 자체(result_hash)는 바꾸지 않고 보고서 출력에서만 합친다.
  '표 N' 번호는 구조 과제라 넣지 않는다.

좌표·문구는 합성이다.
"""
from __future__ import annotations

from app.services import report


def ev(rid, text, bbox, page=0, kind="region"):
    return {"asset_id": "a", "page_index": page, "bbox": list(bbox), "quote": text, "region_id": rid, "kind": kind}


def test_REPORT_LOCATION_label_column_cell_lines_are_merged():
    evidence = [ev("l", "보유 기간", (40, 300, 200, 330)), ev("v1", "강좌 종료일로부터 1년 또는 관계 법령에", (304, 300, 957, 330)),
                ev("v2", "따른 보존 기간", (304, 340, 600, 370))]
    slots = {"l": "retention_period", "v1": "retention_period", "v2": "retention_period"}
    (item,) = report.evidence_locations(evidence, slots)
    assert item["label"] == "보유 및 이용 기간" and item["bbox"] == [304, 300, 957, 370]
    assert report.location_text(item) == "보유 및 이용 기간: 1장 [304, 300, 957, 370]"
    assert item["quote"] == "강좌 종료일로부터 1년 또는 관계 법령에 따른 보존 기간"


def test_REPORT_LOCATION_inline_label_value_with_continuation():
    evidence = [ev("v1", "목적: 수강 신청 접수와 출결", (80, 100, 700, 130)), ev("v2", "관리를 위한 연락", (80, 140, 400, 170))]
    (item,) = report.evidence_locations(evidence, {"v1": "purpose", "v2": "purpose"})
    assert item["label"] == "수집·이용 목적" and item["bbox"] == [80, 100, 700, 170]


def test_REPORT_LOCATION_header_table_cells_by_slot():
    # 머리글 행 표: 항목 칸 두 줄과 보유기간 칸 한 줄 → 슬롯마다 하나
    evidence = [ev("i1", "이름, 휴대전화번호,", (80, 200, 300, 230)), ev("i2", "이메일", (80, 240, 160, 270)), ev("r1", "탈퇴 시까지", (560, 200, 700, 230))]
    items = report.evidence_locations(evidence, {"i1": "items", "i2": "items", "r1": "retention_period"})
    assert [(item["label"], item["bbox"]) for item in items] == [("개인정보 항목", [80, 200, 300, 270]), ("보유 및 이용 기간", [560, 200, 700, 230])]


def test_REPORT_LOCATION_unslotted_search_area_and_other_page_stay_separate():
    evidence = [ev("h", "[필수] 수집 동의", (40, 10, 300, 40)), ev("v1", "회원 관리", (80, 100, 300, 130)), ev("v2", "및 본인 확인", (80, 100, 300, 130), page=1),
                ev(None, "", (40, 10, 900, 500), kind="search_area")]
    items = report.evidence_locations(evidence, {"v1": "purpose", "v2": "purpose"})
    assert [report.location_text(item) for item in items] == ["1장 [40, 10, 300, 40]", "수집·이용 목적: 1장 [80, 100, 300, 130]",
                                                              "수집·이용 목적: 2장 [80, 100, 300, 130]", "탐색 범위 1장 [40, 10, 900, 500]"]
