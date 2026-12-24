"""글자를 고쳤을 때만 사람이 확인한 글자로 본다(2026-12-24 사용자 지시 묶음 9 C-8, 감사 IA-83). OCR 없음.

원리(LETTERS-CONFIRMED): 신뢰도가 낮은 글자만 근거로 한 위반·미흡은 확인필요로 낮추고, 사람이 확인한 글자는 낮추지 않는다. 사람이 글자를 고쳤을 때만 확인한 글자다.
- 블록을 옮기거나 Case 만 바꾼 것은 글자를 확인한 것이 아니다. 강조 표시만 고친 것도 글자를 확인한 것은 아니다(강조는 고친 값을 따른다).
- 예전 분석에 남은 '수정됨' 표시도 고친 내용으로 다시 판단한다.
"""
from __future__ import annotations

import pytest

from app.database import SessionLocal
from app.models import domain as m
from test_api_e2e import all_pages, client, ocr  # noqa: F401 (fixture)
from test_page_reading import HIGH, LOW, analyse
from screens import Screen

MARK = "글자 확인 필요"


def screen(*lines: str) -> Screen:
    s = Screen(height=760)
    s.labelled_checkbox("unchecked", "[선택] 도예 공방 후기 정보 수집·이용 동의")
    for line in lines:
        s.text(line)
    s.separator()
    s.labelled_checkbox("unchecked", "[선택] 가마 사용 기록 정보 수집·이용 동의")
    for line in ("수집 목적: 가마 사용 통계 작성", "수집 항목: 사용 일시", "보유 및 이용 기간: 회원 탈퇴 시까지", "동의를 거부할 수 있으며 거부 시 통계 기능을 이용할 수 없습니다."):
        s.text(line)
    return s


BASE = ["수집 목적: 도예 작품 후기 정리", "수집 항목: 이름, 작품 사진", "보유 및 이용 기간: 회원 탈퇴 시까지", "동의를 거부할 수 있으며 거부 시 후기 기능을 이용할 수 없습니다."]
# (이름, 화면의 줄, 신뢰도가 낮은 줄에 든 말, 규칙, 글자를 확인하면 나올 판정)
WEAK = [
    ("기간만 적은 보유기간", [*BASE[:2], "보유 및 이용 기간: 3년", BASE[3]], "3년", "CMN-03-01", "deficient"),
    ("회원가입을 막는 문구", [*BASE[:3], "동의하지 않으시면 회원가입을 하실 수 없습니다."], "회원가입", "C1-02", "violation"),
    ("무엇인지 말하지 않는 항목", [BASE[0], "수집 항목: 기타 필요한 정보", *BASE[2:]], "필요한 정보", "CMN-03-01", "deficient"),
]


class Case:
    def __init__(self, client, ocr, lines, low) -> None:  # noqa: F811
        self.client = client
        self.analysis = analyse(client, ocr, screen(*lines), lambda text: LOW if low in text else HIGH)
        self.base = f"/api/v1/analyses/{self.analysis['id']}"
        self.region = next(item for item in all_pages(client, f"{self.base}/regions") if low in item["text"])
        self.block = self.region["consent_block_id"]
        self.other = next(item["id"] for item in client.get(f"{self.base}/consent-blocks").json() if item["id"] != self.block)

    def fix(self, **patch) -> None:
        response = self.client.post(f"{self.base}/corrections", json={"region_id": self.region["id"], "patch": patch, "rerun_rules": True})
        assert response.status_code == 202, response.text

    def finding(self, rule: str) -> dict:
        return next(item for item in all_pages(self.client, f"{self.base}/findings") if item["rule_id"] == rule and item["consent_block_id"] == self.block)

    def status(self, rule: str) -> str:
        return self.finding(rule)["status"]


NOT_LETTERS = {
    "블록을 옮겼다가 되돌림": lambda case: (case.fix(consent_block_id=case.other), case.fix(consent_block_id=case.block)),
    "같은 블록으로 지정": lambda case: case.fix(consent_block_id=case.block),
    "Case 만 바꿈": lambda case: case.fix(case_id="C-1"),
    "강조 표시만 고침": lambda case: case.fix(is_bold=True),
}


@pytest.mark.parametrize("how", NOT_LETTERS)
@pytest.mark.parametrize("name, lines, low, rule, sure", WEAK, ids=[case[0] for case in WEAK])
def test_LETTERS_CONFIRMED_not_by_moving_or_marking(client, ocr, name, lines, low, rule, sure, how):  # noqa: F811
    case = Case(client, ocr, lines, low)
    assert case.status(rule) == "needs_review"
    NOT_LETTERS[how](case)
    assert case.status(rule) == "needs_review"


@pytest.mark.parametrize("name, lines, low, rule, sure", WEAK, ids=[case[0] for case in WEAK])
def test_LETTERS_CONFIRMED_by_writing_the_letters(client, ocr, name, lines, low, rule, sure):  # noqa: F811
    case = Case(client, ocr, lines, low)
    case.fix(text=case.region["text"])   # 읽은 글자가 맞다고 그대로 적음
    assert case.status(rule) == sure
    case.fix(consent_block_id=case.block)   # 그 뒤에 블록을 지정해도 확인한 글자다
    assert case.status(rule) == sure


@pytest.mark.parametrize("how", ["같은 블록으로 지정", "Case 만 바꿈", "강조 표시만 고침"])
def test_LETTERS_CONFIRMED_conforming_still_asks_for_a_look(client, ocr, how):  # noqa: F811
    case = Case(client, ocr, BASE, "보유")
    assert MARK in case.finding("CMN-03-01")["reason"]
    NOT_LETTERS[how](case)
    assert MARK in case.finding("CMN-03-01")["reason"]
    case.fix(text=case.region["text"])
    assert MARK not in case.finding("CMN-03-01")["reason"]


def test_LETTERS_CONFIRMED_good_html_still_asks_for_a_look(client, ocr):  # noqa: F811
    case = Case(client, ocr, BASE, "보유")

    def review() -> str:
        fields = case.client.get(f"{case.base}/html-fields", params={"consent_block_id": case.block}).json()["fields"]
        return str(next(item for item in fields if item["key"] == "retention_period")["review"])

    before = review()
    assert "신뢰도" in before
    case.fix(consent_block_id=case.block)
    assert review() == before
    case.fix(text=case.region["text"])
    assert "신뢰도" not in review()


@pytest.mark.parametrize("patch, marked", [({"case_id": "C-1"}, False), ({"consent_block_id": None}, False), ({"text": "수집 항목: 이름"}, True), ({"is_bold": True}, True), ({"has_underline": True}, True)])
def test_LETTERS_CONFIRMED_corrected_mark(client, ocr, patch, marked):  # noqa: F811
    """'수정됨' 표시와 강조 계측(고친 값을 따름)은 내용(글자, 강조, 체크 상태)을 고쳤을 때만."""
    case = Case(client, ocr, BASE, "보유")
    case.fix(**patch)
    assert next(item for item in all_pages(client, f"{case.base}/regions") if item["id"] == case.region["id"])["corrected"] is marked


def test_LETTERS_CONFIRMED_old_analysis(client, ocr):  # noqa: F811
    """예전 도구가 블록을 옮긴 줄에 남긴 '수정됨' 표시: 다시 평가하면 고친 내용으로 판단한다."""
    name, lines, low, rule, sure = WEAK[0]
    case = Case(client, ocr, lines, low)
    case.fix(consent_block_id=case.block)
    with SessionLocal() as session:
        session.get(m.Region, case.region["id"]).corrected = True
        session.commit()
    title = next(item for item in all_pages(client, f"{case.base}/regions") if "도예 공방" in item["text"])
    response = client.post(f"{case.base}/corrections", json={"region_id": title["id"], "patch": {"case_id": "C-1"}, "rerun_rules": True})
    assert response.status_code == 202 and case.status(rule) == "needs_review"
