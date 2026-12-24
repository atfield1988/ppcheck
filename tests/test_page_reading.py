"""못 읽은 것을 알린다(PAGE-READING, 2026-12-24 사용자 지시 묶음 5-4, 외부 감사 검증 IA-29·IA-30).

원리:
- 장마다 읽은 줄 수, 평균 신뢰도, 버린 줄 수(글자 자리로 찾았지만 읽지 못했거나 신뢰도가 아주 낮은 줄), 어느 동의에도 배정되지 않은 줄 수를 적는다.
- 평균 신뢰도가 기준(ocr.garbled_mean_confidence)보다 낮은 장은 글자가 많이 깨진 것이다. 그 장을 안내하고 분석 상태를 확인필요로 둔다. 판정은 바꾸지 않는다.
- 신뢰도가 낮은 글자만 근거로 한 적합에는 '글자 확인 필요'와 어느 내용인지를 적는다. 판정은 그대로다. 사람이 고친 글자는 확인된 글자다.
기준값의 근거: 합성 화면 9개를 줄이고 흐리게 한 99장에서 평균 신뢰도 0.85 미만인 27장은 모두 글자의 10% 넘게 틀리고 판정이 6행 이상 달라졌다. 0.90 이상인 65장은 가장 나빠도 10.4%였다(thresholds.yaml 주석).
"""
from __future__ import annotations

import types

import numpy as np
import pytest

from app import config
from app.services import offline
from app.services.ocr_provider import OcrLine, OcrLines, RapidOcrProvider, merge_tiled
from screens import Screen
from test_api_e2e import PROJECT, VERSIONS, all_pages, client, ocr, upload  # noqa: F401  (fixture)

LOW, HIGH = 0.45, 0.96
FIELDS = ("수집 목적: 연극 관람 후기 정리", "수집 항목: 이름, 관람 날짜", "보유 기간: 공연 종료일로부터 1개월", "동의를 거부하실 수 있으며, 거부하셔도 불이익이 없습니다.")
TITLE = "[선택] 연극 후기 정보 수집·이용 동의"


def screen(extra: tuple[str, ...] = ()) -> Screen:
    s = Screen(height=520 + 50 * len(extra))
    for line in extra:   # 동의 앞의 화면 제목
        s.text(line, size=30, bold=True)
    if extra:
        s.separator()
    s.labelled_checkbox("unchecked", TITLE)
    for line in FIELDS:
        s.text(line)
    return s


def analyse(client, ocr, shown: Screen, confidence, lost: int = 0) -> dict:
    """confidence: 줄마다의 신뢰도를 주는 함수 또는 값. lost: 버린 줄 수."""
    data = ocr.register(shown)
    key = next(reversed(ocr.known))
    of = confidence if callable(confidence) else lambda text: confidence
    ocr.known[key] = OcrLines([OcrLine(line.text, line.bbox, of(line.text)) for line in ocr.known[key]], [(700.0, 400.0 + 20 * index, 760.0, 415.0 + 20 * index) for index in range(lost)])
    project = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    assert upload(client, project, data).status_code == 201
    analysis_id = client.post(f"/api/v1/projects/{project}/analyses", json=VERSIONS).json()["id"]
    analysis = client.get(f"/api/v1/analyses/{analysis_id}").json()
    assert analysis["status"] in ("needs_review", "completed"), analysis
    return analysis


def codes(analysis: dict) -> list[str]:
    return [notice["code"] for notice in analysis["notices"]]


# ----- 기록 -------------------------------------------------------------------------------------
def test_PAGE_READING_is_recorded_for_every_page(client, ocr):
    analysis = analyse(client, ocr, screen(extra=("우리 동네 소극장",)), HIGH, lost=3)
    assert analysis["pages"][0]["reading"] == {"lines": 6, "mean_confidence": HIGH, "dropped_lines": 3, "unassigned_lines": 1}
    assert "page_text_garbled" not in codes(analysis)


def test_PAGE_READING_page_without_letters(client, ocr):
    analysis = analyse(client, ocr, Screen(height=300), HIGH)
    assert analysis["pages"][0]["reading"] == {"lines": 0, "mean_confidence": None, "dropped_lines": 0, "unassigned_lines": 0}
    assert "page_without_text" in codes(analysis) and "page_text_garbled" not in codes(analysis)


def test_PAGE_READING_follows_a_correction(client, ocr):
    """검수자가 줄을 동의에 넣으면 배정되지 않은 줄 수가 준다. 읽은 결과(줄 수·신뢰도·버린 줄)는 그대로다."""
    analysis = analyse(client, ocr, screen(extra=("우리 동네 소극장",)), HIGH, lost=2)
    base = f"/api/v1/analyses/{analysis['id']}"
    region = next(item for item in all_pages(client, f"{base}/regions") if item["text"] == "우리 동네 소극장")
    block = client.get(f"{base}/consent-blocks").json()[0]
    assert client.post(f"{base}/corrections", json={"region_id": region["id"], "patch": {"consent_block_id": block["id"]}, "rerun_rules": True}).status_code == 202
    assert client.get(base).json()["pages"][0]["reading"] == {"lines": 6, "mean_confidence": HIGH, "dropped_lines": 2, "unassigned_lines": 0}


def test_PAGE_READING_engine_lines_below_the_floor_are_counted(monkeypatch):
    """엔진이 찾은 글자 자리 중 신뢰도 0.3 미만이거나 빈 것은 버리고 센다. 나머지 줄은 전과 같다."""
    reader = RapidOcrProvider()
    box = lambda y: [[10, y], [200, y], [200, y + 20], [10, y + 20]]
    monkeypatch.setattr(reader, "_load", lambda: lambda image: types.SimpleNamespace(boxes=[box(10), box(50), box(90), box(130)], txts=["보유 기간", "ㅁㄴ", "", "1년"], scores=[0.9, 0.29, 0.0, 0.3]))
    lines = reader.recognize(np.zeros((200, 300, 3), np.uint8))
    assert [line.text for line in lines] == ["보유 기간", "1년"] and len(lines.lost) == 2


def test_PAGE_READING_lost_lines_in_overlapping_tiles_are_counted_once():
    upper = OcrLines([OcrLine("가", (0, 100, 90, 130), 0.9), OcrLine("나", (0, 1700, 90, 1730), 0.9)], [(200, 1650, 300, 1670), (200, 1790, 300, 1800), (400, 1700, 500, 1730)])
    lower = OcrLines([OcrLine("다", (200, 228, 300, 250), 0.9)], [(200, 90, 300, 110), (0, 900, 90, 930)])
    merged = merge_tiled([(0, 1800, upper), (1560, 3360, lower)])
    assert [line.text for line in merged] == ["가", "나", "다"]
    assert sorted(merged.lost) == [(0, 2460, 90, 2490), (200, 1650, 300, 1670), (400, 1700, 500, 1730)]   # 경계에서 잘려 못 읽은 자리는 아래 조각이 읽었다


# ----- 많이 깨진 장 --------------------------------------------------------------------------------
@pytest.mark.parametrize("confidence, garbled", [(0.60, True), (0.74, True), (0.8499, True), (0.85, False), (0.90, False), (0.98, False)])
def test_PAGE_READING_garbled_page_is_named(client, ocr, confidence, garbled):
    analysis = analyse(client, ocr, screen(), confidence)
    notices = [notice for notice in analysis["notices"] if notice["code"] == "page_text_garbled"]
    assert bool(notices) is garbled and bool(analysis["pages"][0]["reading"].get("garbled")) is garbled
    if garbled:
        assert analysis["status"] == "needs_review" and notices[0]["page_index"] == 0 and f"{confidence:.2f}" in notices[0]["message"]


def test_PAGE_READING_one_bad_line_is_not_a_garbled_page(client, ocr):
    analysis = analyse(client, ocr, screen(), lambda text: LOW if "항목" in text else HIGH)
    assert "page_text_garbled" not in codes(analysis)


def test_PAGE_READING_garbled_page_does_not_change_verdicts(client, ocr):
    rows = []
    for confidence in (HIGH, 0.70):
        analysis = analyse(client, ocr, screen(), confidence)
        rows.append([(item["rule_id"], item["status"]) for item in all_pages(client, f"/api/v1/analyses/{analysis['id']}/findings")])
    assert rows[0] == rows[1]


def test_PAGE_READING_reports(client, ocr):
    analysis = analyse(client, ocr, screen(), 0.70, lost=4)
    base = f"/api/v1/analyses/{analysis['id']}/report"
    internal, submitted = client.get(base).text, client.get(base, params={"audience": "client"}).text
    for text in (internal, submitted):
        assert "글자가 많이 깨졌을 수 있습니다" in text
    assert "다시 분석하세요" in internal and "다시 분석하세요" not in submitted
    assert "버린 줄 4" in internal and "평균 신뢰도 0.70" in internal and "버린 줄" not in submitted


# ----- 낮은 신뢰도의 적합 ----------------------------------------------------------------------------
def finding_of(client, analysis: dict, rule: str) -> dict:
    return next(item for item in all_pages(client, f"/api/v1/analyses/{analysis['id']}/findings") if item["rule_id"] == rule)


MARK = "글자 확인 필요"


@pytest.mark.parametrize("rule", ["C1-01", "CMN-03-01", "CMN-05-03"])
def test_PAGE_READING_conforming_on_unsure_letters_is_marked(client, ocr, rule):
    clear, unsure = (finding_of(client, analyse(client, ocr, screen(), confidence), rule) for confidence in (HIGH, LOW))
    assert clear["status"] == unsure["status"] == "conforming"
    assert MARK not in clear["reason"] and MARK in unsure["reason"] and "text_check" in unsure["reason_codes"]


@pytest.mark.parametrize("word, label", [("보유 기간", "보유 및 이용 기간"), ("수집 항목", "항목"), ("거부", "거부권")])
def test_PAGE_READING_names_the_unsure_part(client, ocr, word, label):
    """한 칸만 흐려도 그 칸에 대한 판단은 흐린 글자만 근거로 한 것이다. 어느 내용인지 적는다."""
    finding = finding_of(client, analyse(client, ocr, screen(), lambda text: LOW if word in text else HIGH), "C1-01")
    assert finding["status"] == "conforming" and MARK in finding["reason"] and label in finding["reason"].split(MARK)[1], finding["reason"]


def test_PAGE_READING_a_rule_that_does_not_use_the_unsure_line_is_not_marked(client, ocr):
    analysis = analyse(client, ocr, screen(), lambda text: LOW if "거부" in text else HIGH)
    assert MARK in finding_of(client, analysis, "C1-01")["reason"] and MARK not in finding_of(client, analysis, "CMN-03-01")["reason"]


def test_PAGE_READING_corrected_letters_are_sure(client, ocr):
    analysis = analyse(client, ocr, screen(), lambda text: LOW if "보유" in text else HIGH)
    base = f"/api/v1/analyses/{analysis['id']}"
    region = next(item for item in all_pages(client, f"{base}/regions") if "보유" in item["text"])
    client.post(f"{base}/corrections", json={"region_id": region["id"], "patch": {"text": region["text"]}, "rerun_rules": True})
    assert MARK not in finding_of(client, analysis, "C1-01")["reason"]


def test_PAGE_READING_threshold_is_in_the_file():
    cfg = config.thresholds()["ocr"]
    assert 0 < cfg["minimum_confidence_for_auto_pattern"] < cfg["garbled_mean_confidence"] < 1


# ----- 실제 OCR ----------------------------------------------------------------------------------
@pytest.mark.ocr
@pytest.mark.parametrize("scale, garbled", [(1.0, False), (0.33, True)])
def test_PAGE_READING_shrunken_capture(tmp_path, scale, garbled):
    """작은 글씨 화면을 3분의 1로 줄인 그림은 많이 깨진 장이고 원본은 아니다."""
    s = Screen(width=640, height=360)
    s.checkbox("unchecked", size=16)
    s.text(TITLE, x=66, size=15)
    for line in FIELDS:
        s.text(line, size=15)
    path = tmp_path / "small.png"
    s.image.resize((int(640 * scale), int(360 * scale))).save(path)
    reading = offline.analyse_files([path])["pages"][0]["reading"]
    assert bool(reading.get("garbled")) is garbled, reading
