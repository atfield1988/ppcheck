"""'읽은 글자가 맞음' 단추(2026-12-25 사용자 지시, API 0.4.25). OCR 없음.

원리(LETTERS-BUTTON): 신뢰도가 낮은 줄은 사람이 화면과 대조해 '맞음'이라고 하면 사람이 확인한 글자다. 글자는 그대로이고 규칙만 다시 평가한다.
- 한 줄씩, 신뢰도가 낮은 줄에만. 수정 이력에 남고, 취소하면 확인하기 전과 똑같은 결과로 돌아간다.
- 글자만 확인한 것이다. 강조와 체크 상태까지 확인한 것으로 보지 않는다.
- 무엇이 바뀌었는지(판정마다 전·후)를 응답으로 알린다. 확인필요가 위반·미흡으로 바뀔 수 있다.
"""
from __future__ import annotations

import re

import pytest
from sqlalchemy import select, update

from app.database import SessionLocal
from app.models import domain as m
from app.services import pipeline
from test_api_e2e import all_pages, client, ocr  # noqa: F401 (fixture)
from test_letters_confirmed import BASE, MARK, WEAK, Case, screen
from test_page_reading import HIGH, LOW, analyse

IDS = [case[0] for case in WEAK]


class Line(Case):
    """신뢰도가 낮은 줄을 가진 화면. region 은 그 첫 줄이다(also: 신뢰도가 낮은 다른 줄에 든 말)."""

    def __init__(self, client, ocr, lines, low, *also) -> None:  # noqa: F811
        self.client = client
        self.analysis = analyse(client, ocr, screen(*lines), lambda text: LOW if any(word in text for word in (low, *also)) else HIGH)
        self.base = f"/api/v1/analyses/{self.analysis['id']}"
        self.region = next(item for item in all_pages(client, f"{self.base}/regions") if low in item["text"])
        self.block = self.region["consent_block_id"]

    def press(self, yes: bool = True, region: str | None = None, **more):
        return self.client.post(f"{self.base}/corrections", json={"region_id": region or self.region["id"], "patch": {"text_confirmed": yes, **more}, "rerun_rules": True})

    def row(self, region: str | None = None) -> dict:
        return next(item for item in all_pages(self.client, f"{self.base}/regions") if item["id"] == (region or self.region["id"]))

    def result(self) -> tuple:
        findings = [{key: value for key, value in item.items() if key != "id"} for item in all_pages(self.client, f"{self.base}/findings")]
        return self.client.get(self.base).json()["result_hash"], findings

    def report(self, **params) -> str:
        response = self.client.get(f"{self.base}/report", params={"format": "html", **params})
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", response.text))


@pytest.mark.parametrize("name, lines, low, rule, sure", WEAK, ids=IDS)
def test_LETTERS_BUTTON_confirms_one_line_and_tells_what_changed(client, ocr, name, lines, low, rule, sure):  # noqa: F811
    line = Line(client, ocr, lines, low)
    assert line.status(rule) == "needs_review" and line.row()["letters"] == "unsure"
    response = line.press()
    assert response.status_code == 202, response.text
    assert line.status(rule) == sure and line.row()["letters"] == "confirmed"
    changed = {(item["rule_id"], item["consent_block_id"]): (item["before"], item["after"]) for item in response.json()["changes"]["findings"]}
    assert changed[rule, line.block] == ("needs_review", sure)
    assert next(item for item in response.json()["changes"]["findings"] if item["rule_id"] == rule)["title"] == line.finding(rule)["title"]
    assert {block for _, block in changed} == {line.block}   # 그 줄이 있는 동의만 바뀐다


@pytest.mark.parametrize("name, lines, low, rule, sure", WEAK, ids=IDS)
def test_LETTERS_BUTTON_can_be_undone(client, ocr, name, lines, low, rule, sure):  # noqa: F811
    line = Line(client, ocr, lines, low)
    before = line.result()
    assert line.press().status_code == 202 and line.result()[0] != before[0]
    response = line.press(False)
    assert response.status_code == 202 and line.result() == before and line.row()["letters"] == "unsure"
    assert ("needs_review" in {item["after"] for item in response.json()["changes"]["findings"]}) and line.status(rule) == "needs_review"
    assert line.press().status_code == 202 and line.status(rule) == sure   # 취소한 뒤 다시 확인할 수 있다


def test_LETTERS_BUTTON_keeps_the_letters_and_the_history(client, ocr):  # noqa: F811
    line = Line(client, ocr, WEAK[0][1], WEAK[0][2])
    before = line.row()
    line.press(), line.press(False), line.press()
    after = line.row()
    assert {**after, "letters": "unsure"} == before   # 글자·강조·체크 상태·'수정됨' 표시가 그대로다
    with SessionLocal() as session:
        session.execute(update(m.Correction).values(created_at=m.utcnow()))   # 같은 때에 저장돼도 저장한 차례를 안다
        session.commit()
        rows = session.scalars(select(m.Correction).where(m.Correction.analysis_id == line.analysis["id"])).all()
        assert sorted(row.patch["text_confirmed"] for row in rows) == [False, True, True] and {row.region_id for row in rows} == {before["id"]}
    assert line.row()["letters"] == "confirmed"


def test_LETTERS_BUTTON_one_line_at_a_time(client, ocr):  # noqa: F811
    """보유기간과 거부권 줄이 모두 흐릴 때 한 줄만 확인하면 다른 줄은 그대로다."""
    line = Line(client, ocr, [*BASE[:2], "보유 및 이용 기간: 3년", BASE[3], "동의하지 않으시면 회원가입을 하실 수 없습니다."], "3년", "회원가입")
    other = next(item for item in all_pages(client, f"{line.base}/regions") if "회원가입" in item["text"])
    assert line.status("C1-02") == "needs_review"
    line.press()
    assert line.row()["letters"] == "confirmed" and line.row(other["id"])["letters"] == "unsure"
    assert line.status("CMN-03-01") == "deficient" and line.status("C1-02") == "needs_review"


def test_LETTERS_BUTTON_does_not_confirm_marks_or_emphasis(client, ocr):  # noqa: F811
    """글자로 읽힌 '√'의 선택 상태와 강조 계측은 확인한 것이 아니다."""
    line = Line(client, ocr, [*BASE, "√ [선택] 도예 소식지 수신 동의"], "소식지")
    marks = [item for item in all_pages(client, f"{line.base}/findings") if item["rule_id"] == "CMN-05-02"]
    assert line.press().status_code == 202
    after = line.row()
    assert after["corrected"] is False and after["visual_features"] == line.region["visual_features"]
    assert [item["status"] for item in all_pages(client, f"{line.base}/findings") if item["rule_id"] == "CMN-05-02"] == [item["status"] for item in marks]
    with SessionLocal() as session:
        regions, _, _ = pipeline._stored(session, session.get(m.Analysis, line.analysis["id"]))
    stored = next(item for item in regions if item["id"] == after["id"])
    assert stored["text_corrected"] is True and stored["corrected"] is False


@pytest.mark.parametrize("name", ["신뢰도가 높은 줄", "체크박스", "이미 확인한 줄", "글자를 고친 줄"])
def test_LETTERS_BUTTON_only_where_the_letters_are_unsure(client, ocr, name):  # noqa: F811
    line = Line(client, ocr, WEAK[0][1], WEAK[0][2])
    rows = all_pages(client, f"{line.base}/regions")
    target = {"신뢰도가 높은 줄": next(item for item in rows if "수집 목적" in item["text"]), "체크박스": next(item for item in rows if item["kind"] == "control")}.get(name, line.region)["id"]
    if name == "이미 확인한 줄":
        line.press()
    if name == "글자를 고친 줄":
        line.fix(text="보유 및 이용 기간: 회원 탈퇴 시까지")
    before = line.result()
    response = line.press(region=target)
    assert response.status_code == 409 and response.json()["title"] == "letters_not_unsure" and response.json()["detail"]
    assert line.result() == before


@pytest.mark.parametrize("name", ["확인한 적 없음", "이미 취소함", "글자를 고친 줄"])
def test_LETTERS_BUTTON_undo_only_what_was_confirmed(client, ocr, name):  # noqa: F811
    line = Line(client, ocr, WEAK[0][1], WEAK[0][2])
    if name == "이미 취소함":
        line.press(), line.press(False)
    if name == "글자를 고친 줄":
        line.fix(text="보유 및 이용 기간: 회원 탈퇴 시까지")
    response = line.press(False)
    assert response.status_code == 409 and response.json()["title"] == "letters_not_confirmed"


@pytest.mark.parametrize("patch", [{"text_confirmed": None}, {"text_confirmed": True, "text": "보유 및 이용 기간: 5년"}, {"text_confirmed": True, "is_bold": True}, {"text_confirmed": True, "checked": False}])
def test_LETTERS_BUTTON_is_not_mixed_with_other_changes(client, ocr, patch):  # noqa: F811
    line = Line(client, ocr, WEAK[0][1], WEAK[0][2])
    response = client.post(f"{line.base}/corrections", json={"region_id": line.region["id"], "patch": patch, "rerun_rules": True})
    assert response.status_code == 422 and line.row() == line.region


def test_LETTERS_BUTTON_editing_after_confirming_is_an_edit(client, ocr):  # noqa: F811
    line = Line(client, ocr, WEAK[0][1], WEAK[0][2])
    line.press()
    line.fix(text="보유 및 이용 기간: 회원 탈퇴 시까지")
    assert line.row()["letters"] == "edited" and line.status("CMN-03-01") == "conforming"
    line.fix(consent_block_id=line.block)
    assert line.row()["letters"] == "edited"


def test_LETTERS_BUTTON_reason_only_change_is_counted(client, ocr):  # noqa: F811
    """적합 사유의 '글자 확인 필요'가 없어진 것은 판정이 바뀐 것이 아니라 사유만 바뀐 것이다."""
    line = Line(client, ocr, BASE, "보유")
    assert MARK in line.finding("CMN-03-01")["reason"]
    changes = line.press().json()["changes"]
    assert MARK not in line.finding("CMN-03-01")["reason"]
    assert "CMN-03-01" not in {item["rule_id"] for item in changes["findings"]} and changes["reason_only"] >= 1


def test_LETTERS_BUTTON_good_html_follows(client, ocr):  # noqa: F811
    line = Line(client, ocr, BASE, "보유")

    def review() -> str:
        fields = client.get(f"{line.base}/html-fields", params={"consent_block_id": line.block}).json()["fields"]
        return str(next(item for item in fields if item["key"] == "retention_period")["review"])

    before = review()
    assert "신뢰도" in before
    line.press()
    assert "신뢰도" not in review()
    line.press(False)
    assert review() == before


def test_LETTERS_BUTTON_internal_report_counts_the_lines(client, ocr):  # noqa: F811
    line = Line(client, ocr, WEAK[0][1], WEAK[0][2])
    assert "사람이 확인한 글자 0줄" in line.report()
    line.press()
    assert "사람이 확인한 글자 1줄(맞음 확인 1줄 · 글자 고침 0줄)" in line.report() and "사람의 수정 0건" in line.report()
    title = next(item for item in all_pages(client, f"{line.base}/regions") if "도예 공방" in item["text"])
    client.post(f"{line.base}/corrections", json={"region_id": title["id"], "patch": {"text": title["text"] + " "}, "rerun_rules": True})
    assert "사람이 확인한 글자 2줄(맞음 확인 1줄 · 글자 고침 1줄)" in line.report() and "사람의 수정 1건" in line.report()
    line.press(False)
    assert "사람이 확인한 글자 1줄(맞음 확인 0줄 · 글자 고침 1줄)" in line.report()
    assert "사람이 확인한 글자" not in line.report(audience="client")


def test_LETTERS_BUTTON_other_corrections_also_report_changes(client, ocr):  # noqa: F811
    line = Line(client, ocr, WEAK[0][1], WEAK[0][2])
    response = client.post(f"{line.base}/corrections", json={"region_id": line.region["id"], "patch": {"text": line.region["text"]}, "rerun_rules": False})
    assert response.json()["changes"] == {"findings": [], "reason_only": 0}   # 다시 평가하지 않으면 바뀐 것도 없다
