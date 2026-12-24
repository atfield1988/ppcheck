"""민감정보·고유식별정보 어휘는 영역 판정과 강조 대상 판정이 같은 것을 쓴다(SENSITIVE-VOCABULARY, 2026-12-24 사용자 지시 A-4). OCR 없음.

원리: 처리 영역에서 민감정보로 보는 항목('장애등급'·'질병')은 강조 대상(시행령 제17조제3항제2호)에서도 민감정보다. 강조하면 과잉 강조가 아니고, 강조하지 않으면 중요한 내용의
강조 누락이다. 강조 대상은 항목이다 — 목적 칸에만 적힌 말('질병 예방 강좌 안내')과 받지 않는다고 적은 정보는 항목이 아니다.
문구는 감사 재현 화면·회귀 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from screens import Screen
from table_screens import consent_table
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

ITEM = "민감정보·고유식별정보 항목"
OVER = "강조 대상이 아닌 내용이 강조 표시"
PURPOSE = "수집 목적: 복지 시설 이용 안내"
SENSITIVE = ["장애등급", "장애 유형", "질병", "진료기록", "건강보험 자격", "범죄경력", "노동조합 가입 여부", "정치적 견해", "지문정보", "유전정보", "성적 지향", "고유식별정보(여권번호)"]
BEFORE = ["건강정보", "여권번호", "운전면허번호", "생체인식정보", "주민등록번호"]   # 전부터 두 판정이 같던 말
GENERAL = ["건강기능식품 구매 이력", "건강한 식단 선호", "이름, 연락처", "관심 시설"]


def screen(items: str, *lines: str, strong: bool, title: str = "[선택] 복지 시설 이용 정보 수집·이용 동의", purpose: str = PURPOSE) -> Screen:
    s = Screen(width=1000, height=700)
    s.checkbox("unchecked", size=24)
    s.text(title, x=86, size=24)
    s.text(purpose, size=22)
    s.text(f"수집 항목: {items}", size=26 if strong else 22, bold=strong, underline=strong)
    s.text("보유 기간: 시설 이용 종료일로부터 1년", size=26, bold=True, underline=True)
    for value in (*lines, "동의를 거부하실 수 있으며, 거부 시 시설 안내를 받으실 수 없습니다."):
        s.text(value, size=22)
    return s


@pytest.mark.parametrize("item", [*SENSITIVE, *BEFORE])
def test_SENSITIVE_VOCABULARY_emphasis_is_not_excessive(item, analyse):  # noqa: F811
    status, reason = found(analyse(screen(f"이름, {item}", strong=True)), "CMN-04-01")
    assert status == "conforming" and OVER not in reason, reason


@pytest.mark.parametrize("item", [*SENSITIVE, *BEFORE])
def test_SENSITIVE_VOCABULARY_plain_item_lacks_emphasis(item, analyse):  # noqa: F811
    status, reason = found(analyse(screen(f"이름, {item}", strong=False)), "CMN-04-01")
    assert status == "deficient" and ITEM in reason, reason


@pytest.mark.parametrize("item", GENERAL)
def test_SENSITIVE_VOCABULARY_general_items_stay_general(item, analyse):  # noqa: F811
    status, reason = found(analyse(screen(item, strong=True)), "CMN-04-01")
    assert status == "deficient" and OVER in reason, reason
    assert found(analyse(screen(item, strong=False)), "CMN-04-01")[0] == "conforming"


@pytest.mark.parametrize("purpose", ["질병 예방 강좌 안내", "장애 여부에 따른 시설 배정 안내", "진료 기록 열람 방법 안내"])
def test_SENSITIVE_VOCABULARY_purpose_is_not_an_item(purpose, analyse):  # noqa: F811
    reason = found(analyse(screen("이름, 연락처", strong=False, purpose=f"수집 목적: {purpose}")), "CMN-04-01")[1]
    assert ITEM not in reason, reason


@pytest.mark.parametrize("sentence", ["질병 정보는 수집하지 않습니다.", "장애등급과 진료기록은 받지 않으며 수집하지도 않습니다.", "범죄경력은 요구하지 않습니다."])
def test_SENSITIVE_VOCABULARY_denied_items_are_not_items(sentence, analyse):  # noqa: F811
    reason = found(analyse(screen("이름, 연락처", sentence, strong=False)), "CMN-04-01")[1]
    assert ITEM not in reason, reason


@pytest.mark.parametrize("item", ["장애등급", "질병, 진료기록", "노동조합 가입 여부"])
def test_SENSITIVE_VOCABULARY_in_a_table(item, analyse):  # noqa: F811
    rows = [["수집 목적", "수집 항목", "보유 기간"], ["복지 시설 이용 안내", item, "시설 이용 종료일로부터 1년"]]
    status, reason = found(analyse(consent_table("[선택] 민감정보 수집·이용 동의", (40, 400, 700, 1100), rows, ["동의를 거부하실 수 있으며, 거부 시 시설 안내를 받으실 수 없습니다."])), "CMN-04-01")
    assert status == "deficient" and ITEM in reason and OVER not in reason, reason


@pytest.mark.parametrize("item", ["장애등급", "진료기록"])
def test_SENSITIVE_VOCABULARY_notice_conversion_keeps_the_exception(item, analyse):  # noqa: F811
    """안내문 전환 대상이어도 민감정보 항목의 강조 누락은 지적한다(2026-11-19 결정의 범위가 같은 어휘를 따른다)."""
    result = analyse(screen(f"이름, {item}", strong=False, title="[필수] 복지 시설 이용 신청 정보 수집·이용 동의", purpose="수집 목적: 시설 이용 신청 접수 및 처리 결과 회신"))
    status, reason = found(result, "CMN-04-01")
    assert status == "deficient" and "강조" in reason, reason
