"""강조 기준선 표본에서 마케팅 목적 칸을 뺀다(유형 ID BASELINE-MARKETING-PURPOSE, 2026-12-21 세트 5 후속 4단계 B1 — s5_07·08 CMN-04-01).

원인: 기준선 표본(pipeline.baseline_prose)은 강조 판정 대상 줄(보유기간·제공받는 자 등)을 빼지만, 마케팅 영역 블록의 목적 칸은
'광고 … 전송'처럼 문구(important_marketing)에 걸린 줄만 뺐다. '…홍보 소식 제공'처럼 걸리지 않는 여러 줄 목적 칸이 굵고 크면 그 줄들이 표본에 섞여
기준선(중앙값)을 강조된 글씨 쪽으로 끌어올리고, 똑같이 강조된 보유기간이 '강조 없음'이 됐다. 표 머리글 행을 빼는 것만으로는 풀리지 않는다
(s5_07: 크기 비율 1.18 → 1.08, docs/metrics/emphasis_baseline_2026-12-21.md).
원리: 홍보·판매 권유 목적은 시행령 제17조제3항제1호의 중요한 내용이라 강조가 허용되는 칸이다(과잉 강조 점검도 빼는 칸 — rule_engine.purpose_may_be_emphasized).
강조가 허용되는 칸은 '본문 보통 글씨' 표본이 아니다. 일반 수집·이용의 목적 칸은 강조 대상이 아니므로 표본에 그대로 둔다.
"""
from __future__ import annotations

import pytest

from app.services import pipeline
from screens import Screen
from test_emphasis_baseline import analyse, paragraph, row, status, unit_of
from test_structure_units import screen

GRAY = (70, 70, 70)
REFUSAL = ["위 정보 수집에 관한 동의를 거부할 권리가 있으며, 거부하셔도", "회원 자격은 그대로 유지되고 행사 소식만 받지 못합니다."]


def header_table(strong_retention: bool) -> Screen:
    """머리글 행 표: 목적 칸이 여러 줄이고 굵고 크다."""
    s = Screen(width=1000, height=900)
    s.text("[선택] 문화 행사 홍보 소식 수신을 위한 개인정보 수집·이용 동의", size=24, bold=True)
    for x, label in ((40, "수집 항목"), (330, "이용 목적"), (720, "보유 기간")):
        s.text(label, x=x, size=20, advance=False)
    s.y += 44
    top = s.y
    s.text("이름, 휴대전화번호", x=40, size=20, color=GRAY, advance=False)
    s.text("회원 탈퇴 시까지", x=720, size=25 if strong_retention else 20, bold=strong_retention, color=None if strong_retention else GRAY, advance=False)
    for line in ("신간 도서와 문화 강좌에", "관한 홍보 소식 제공,", "독서 모임 할인 혜택과", "회원 전용 판촉 자료", "작가 초청 강연 일정과", "및 새 단장 소식 제공"):
        s.text(line, x=330, size=25, bold=True, advance=False)
        s.y += 36
    s.y = max(s.y, top + 200) + 20
    paragraph(s, REFUSAL, size=20, color=GRAY)
    s.labelled_checkbox("unchecked", "위 내용에 동의합니다.", size=20)
    return s


def label_table(strong_retention: bool) -> Screen:
    """라벨 열 표."""
    s = Screen(width=1000, height=1000)
    s.text("[선택] 신상품 홍보 소식을 위한 개인정보 수집·이용 동의", size=24, bold=True)
    s.text("이용 목적", size=20, advance=False)
    for line in ("계절별 신상품과 매장 행사에 관한", "홍보 소식 제공, 멤버 전용 할인", "혜택과 시식 행사 초대장 제공,", "새로 여는 매장의 판촉물 증정,", "계절 음료 교환권과 사은품 제공,", "정기 소식지에 실린 할인권 제공"):
        s.text(line, x=330, size=25, bold=True, advance=False)
        s.y += 36
    s.y += 24
    s.text("수집 항목", size=20, advance=False)
    s.text("이름, 전자우편 주소, 거주 지역", x=330, size=20, color=GRAY)
    s.y += 10
    s.text("보유 기간", size=20, advance=False)
    s.text("동의 철회 시까지", x=330, size=25 if strong_retention else 20, bold=strong_retention, color=None if strong_retention else GRAY)
    s.y += 10
    paragraph(s, REFUSAL, size=20, color=GRAY)
    s.labelled_checkbox("unchecked", "위 내용에 동의합니다.", size=20)
    return s


def two_column_table(strong_retention: bool) -> Screen:
    """보유 기간이 왼쪽 열, 목적이 오른쪽 열인 두 칸 표. 항목은 표 위 '라벨: 값' 한 줄이다."""
    s = Screen(width=1000, height=1000)
    s.text("[선택] 회원 대상 판촉 홍보를 위한 개인정보 수집·이용 동의", size=24, bold=True)
    s.text("수집 항목: 이름, 생일, 휴대전화번호", size=20, color=GRAY)
    s.text("보유 기간", x=60, size=20, bold=True, advance=False)
    s.text("이용 목적", x=600, size=20, bold=True)
    top = s.y
    s.text("탈퇴 신청일로부터 30일", x=60, size=25 if strong_retention else 20, bold=strong_retention, color=None if strong_retention else GRAY, advance=False)
    for line in ("생일 축하 할인권과 신메뉴 홍보 소식", "제공, 단골 고객 전용 시식회 초대장", "제공, 매장별 판촉 행사 일정과", "경품 소식 제공, 계절 한정 상품", "교환권 제공, 우수 고객 감사 행사", "초대장과 기념품 제공"):
        s.text(line, x=520, size=25, bold=True, advance=False)
        s.y += 36
    s.y = max(s.y, top + 220) + 20
    paragraph(s, [*REFUSAL, "동의 여부는 매장에서도 언제든지 바꾸실 수 있습니다."], size=20, color=GRAY)
    s.labelled_checkbox("unchecked", "위 내용에 동의합니다.", size=20)
    return s


SCREENS = {"header_table": (header_table, "회원 탈퇴 시까지"), "label_table": (label_table, "동의 철회 시까지"), "two_column_table": (two_column_table, "탈퇴 신청일로부터 30일")}


@pytest.mark.parametrize("name", sorted(SCREENS))
def test_BASELINE_MARKETING_PURPOSE_strong_retention_is_emphasized(name, tmp_path, monkeypatch):
    build, retention = SCREENS[name]
    result = analyse(build(True), tmp_path, monkeypatch)
    view = unit_of(result, retention)
    assert "marketing" in view.areas and view.slots["retention_period"]["value"] == retention, view.slots
    assert row(view, retention)["visual_features"]["is_emphasized"], row(view, retention)["visual_features"]
    assert status(result, view, "CMN-04-01") == "conforming", [f["reason"] for f in result["findings"] if f["rule_id"] == "CMN-04-01"]


@pytest.mark.parametrize("name", sorted(SCREENS))
def test_BASELINE_MARKETING_PURPOSE_counterexample_plain_retention(name, tmp_path, monkeypatch):
    """반례: 목적 칸만 강조되고 보유기간이 보통 글씨이면 여전히 '보유기간 강조 없음' 미흡이다."""
    build, retention = SCREENS[name]
    result = analyse(build(False), tmp_path, monkeypatch)
    view = unit_of(result, retention)
    assert not row(view, retention)["visual_features"]["is_emphasized"], row(view, retention)["visual_features"]
    assert status(result, view, "CMN-04-01") == "deficient"


ROWS = ["수집 항목: 이름, 휴대전화번호", "보유 기간: 동의 철회 시까지", "위 동의를 거부할 권리가 있습니다."]


@pytest.mark.parametrize("title, purpose, kept", [
    ("[선택] 매장 홍보 소식 수신 동의", "이용 목적: 신메뉴와 시식회 소식 제공", False),            # 마케팅 영역 → 표본에서 뺌
    ("[선택] 독서 모임 운영을 위한 정보 수집 동의", "이용 목적: 독서 모임 조 편성과 출석 관리", True),   # 일반 목적 → 표본에 둠
    ("[선택] 만족도 설문을 위한 정보 수집 동의", "이용 목적: 강좌 만족도 설문 조사", True),
])
def test_BASELINE_MARKETING_PURPOSE_sample_membership(title, purpose, kept):
    regions, defs, height = screen([[title, purpose, *ROWS]])
    views, _, _ = pipeline.assess(regions, defs, [], {"document_type": "auto"}, height)
    assert (purpose in {region["text"] for region in pipeline.baseline_prose(views[0])}) is kept
