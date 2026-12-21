"""라벨 열 표: 가운데 정렬 라벨 열과 두 줄로 갈린 라벨, 관형어가 붙은 라벨(2026-12-21 세트 5 후속 4단계 B2 — s5_18 B2-01·CMN-03-01, s5_19 CMN-03-01).

원리:
- LABEL-COLUMN-CENTER: 라벨 칸이 가운데 정렬이면 라벨 왼쪽 끝이 글자 수만큼 달라진다. 왼쪽 끝이나 **가운데**가 맞는 라벨들은 한 라벨 열이다
  (머리글 행 표의 열 배정과 같은 기준). 열이 갈리면 사이 라벨을 모르는 채 값 범위를 넓게 잡아 다른 칸 값을 삼킨다.
- SPLIT-LABEL-GENITIVE: 두 줄 라벨의 윗줄이 '의'로 끝나면('제공받는 자의' / '보유·이용 기간') 뒤에 이어지는 말이 있는 라벨 조각이다.
  조각마다 다른 라벨로 읽히더라도 이어 붙인 라벨로 읽는다.
- LABEL-MODIFIER: '수집한·수집된 개인정보의 보유기간'처럼 관형어가 붙어도 같은 라벨이다.
"""
from __future__ import annotations

import pytest

from app.services import pipeline, rule_engine, slot_detector

CH = 16.0   # 글자 폭
H = 24.0


def region(rid, text, x, y):
    return {"id": rid, "asset_id": "asset-0", "page_index": 0, "kind": "text", "text": text, "confidence": 0.99, "bbox": [x, y, x + len(text) * CH, y + H],
            "vy1": y, "vy2": y + H, "consent_block_id": "blk0", "corrected": False, "visual_features": {"is_emphasized": False, "font_scale_ratio": 1.0}}


def centered_table(title, rows, center=150.0, value_x=330.0, pitch=26.0, cell_gap=44.0):
    """rows: (라벨 줄들, 값 줄들). 라벨 줄은 가운데 정렬, 라벨·값 모두 칸 세로 가운데에 놓는다."""
    regions = [region("t", title, 40.0, 20.0)]
    y = 90.0
    for index, (labels, values) in enumerate(rows):
        height = max(len(labels), len(values)) * pitch
        for kind, lines, x_of in (("l", labels, lambda text: center - len(text) * CH / 2), ("v", values, lambda text: value_x)):
            top = y + (height - len(lines) * pitch) / 2
            for line, text in enumerate(lines):
                regions.append(region(f"{kind}{index}-{line}", text, x_of(text), top + line * pitch))
        y += height + cell_gap
    return regions


TABLES = {
    "recipient_five_rows": ("장학 지원 정보 제3자 제공 동의서", [
        (["제공하는 자"], ["한빛장학회"]),
        (["제공받는 자"], ["주식회사 다온교육"]),
        (["제공받는 자의 이용 목적"], ["온라인 강의 이용권 발급과 발급 알림,", "수강 현황 집계"]),
        (["제공 항목"], ["수강생 이름, 휴대전화번호"]),
        (["제공받는 자의", "보유·이용 기간"], ["장학 사업 종료일까지", "강의 이용 기록은 별도로 관리하며 이름을", "지운 통계만 남깁니다"]),
        (["동의 거부 권리 및 불이익"], ["동의를 거부할 권리가 있으며, 거부하시면", "이용권을 받으실 수 없습니다."])],
        {"recipient": "주식회사 다온교육", "provision_purpose": "온라인 강의 이용권 발급과 발급 알림, 수강 현황 집계", "items": "수강생 이름, 휴대전화번호",
         "retention_period": "장학 사업 종료일까지 강의 이용 기록은 별도로 관리하며 이름을 지운 통계만 남깁니다"}),
    "collection_long_and_short_labels": ("시설 견학 신청 정보 수집·이용 동의서", [
        (["이용 목적"], ["견학 일정 배정"]),
        (["수집하는 개인정보의 항목"], ["보호자 이름, 연락처,", "견학 희망일, 참가 인원,", "차량 번호, 단체 이름,", "통학 버스 이용 여부"]),
        (["보유 기간"], ["견학일로부터 1개월"])],
        {"items": "보호자 이름, 연락처, 견학 희망일, 참가 인원, 차량 번호, 단체 이름, 통학 버스 이용 여부", "purpose": "견학 일정 배정", "retention_period": "견학일로부터 1개월"}),
    "recipient_split_purpose": ("보험 상담 정보 제3자 제공 동의", [
        (["제공받는 자"], ["새길보험중개 주식회사"]),
        (["제공받는 자의", "이용 목적"], ["가입 상담 연락과 상담 일정 조율,", "상담 결과 정리"]),
        (["제공 항목"], ["이름, 연락처"]),
        (["제공받는 자의", "보유 및 이용 기간"], ["상담 종료일로부터 3개월"])],
        {"recipient": "새길보험중개 주식회사", "provision_purpose": "가입 상담 연락과 상담 일정 조율, 상담 결과 정리", "items": "이름, 연락처", "retention_period": "상담 종료일로부터 3개월"}),
}


@pytest.mark.parametrize("name", sorted(TABLES))
def test_LABEL_COLUMN_CENTER_values_stay_in_their_row(name):
    title, rows, expected = TABLES[name]
    found = {slot["slot_type"]: slot["value"] for slot in slot_detector.detect_slots(centered_table(title, rows), 1200)}
    for slot, value in expected.items():
        assert found.get(slot) == value, (slot, found)


@pytest.mark.parametrize("name", ["recipient_five_rows", "recipient_split_purpose"])
def test_SPLIT_LABEL_GENITIVE_is_one_table(name):
    """갈린 라벨 조각('제공받는 자의')을 '제공받는 자' 라벨의 재등장으로 읽어 표를 둘로 나누지 않는다."""
    title, rows, _ = TABLES[name]
    regions = centered_table(title, rows)
    assert slot_detector.table_units(regions) == []
    views, _, findings = pipeline.assess(regions, [{"id": "blk0", "index": 0, "header_region_id": "t", "is_master": False}], [], {"document_type": "auto"}, 1200)
    by_rule = {finding["rule_id"]: finding for finding in findings if finding["consent_block_id"] == views[0].id}
    reason = by_rule["B2-01"]["reason"]   # 거부권 행이 없는 표는 '동의 거부권' 누락만 지적한다
    assert not any(label in reason for label in ("제공받는 자,", "개인정보 항목", "보유 및 이용 기간", "이용 목적", "라벨이")), reason


def test_LABEL_COLUMN_CENTER_left_aligned_table_unchanged():
    """왼쪽 정렬 라벨 열은 그대로 읽는다."""
    regions = [region("t", "[선택] 강좌 안내 정보 수집 동의", 40.0, 20.0)]
    for index, (label, value) in enumerate([("수집 목적", "강좌 개설 안내"), ("수집하는 개인정보 항목", "이름, 전자우편"), ("보유 기간", "수강 종료 후 1년")]):
        regions += [region(f"l{index}", label, 40.0, 90.0 + index * 60), region(f"v{index}", value, 420.0, 90.0 + index * 60)]
    found = {slot["slot_type"]: slot["value"] for slot in slot_detector.detect_slots(regions, 1200)}
    assert found == {"purpose": "강좌 개설 안내", "items": "이름, 전자우편", "retention_period": "수강 종료 후 1년"}, found


@pytest.mark.parametrize("upper, lower", [("제공받는 자", "보유 기간"), ("수집 항목", "보유 기간")])
def test_SPLIT_LABEL_GENITIVE_counterexample_two_labels(upper, lower):
    """반례: 윗줄이 '의'로 끝나지 않으면 위아래 두 라벨은 따로다."""
    merged = slot_detector.merge_split_labels([region("a", upper, 40.0, 40.0), region("b", lower, 40.0, 66.0)])
    assert [item["text"] for item in merged] == [upper, lower]


@pytest.mark.parametrize("label, slot", [
    ("2. 수집한 개인정보의 보유 및 이용기간 :", "retention_period"), ("수집된 개인정보의 보관 기간", "retention_period"), ("나. 수집하는 개인정보의 이용기간", "retention_period"),
    ("수집한 개인정보의 이용 목적", "purpose"), ("수집된 개인정보의 항목", "items"),
])
def test_LABEL_MODIFIER_label_with_participle(label, slot):
    assert slot_detector.label_of(label) == slot


@pytest.mark.parametrize("text", ["수집한 개인정보는 신청 후 6개월 보관", "수집한 개인정보의 안전한 관리", "수집된 개인정보의 보유 기간이 지나면 파기합니다"])
def test_LABEL_MODIFIER_counterexample_sentences(text):
    assert slot_detector.label_of(text) is None


def test_LABEL_MODIFIER_value_lines_are_split_by_the_label():
    lines = ["[선택] 소모임 홍보 정보 수집 동의", "1. 개인정보의 수집 목적 :", "소모임 행사 소식 제공", "2. 수집한 개인정보의 보유 및 이용기간 :", "소모임 해산일까지 보관"]
    regions = [region(f"r{index}", text, 40.0, 30.0 + index * 40) for index, text in enumerate(lines)]
    found = {slot["slot_type"]: slot["value"] for slot in slot_detector.detect_slots(regions, 400)}
    assert found.get("purpose") == "소모임 행사 소식 제공" and found.get("retention_period") == "소모임 해산일까지 보관", found


def test_rule_engine_reads_genitive_label_for_recipient_scope():
    """B2-01 라벨 점검은 갈린 라벨의 윗줄('제공받는 자의')만으로도 제공받는 자의 기간임을 안다."""
    title, rows, _ = TABLES["recipient_split_purpose"]
    regions = centered_table(title, rows)
    views, _, _ = pipeline.assess(regions, [{"id": "blk0", "index": 0, "header_region_id": "t", "is_master": False}], [], {"document_type": "auto"}, 1200)
    assert rule_engine._check_recipient_retention_label(views[0], {"status": "deficient"}) == []
