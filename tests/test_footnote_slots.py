"""값 끝의 각주 표시와 각주 문장(유형 ID FOOTNOTE-SLOT, 2026-12-13 사용자 지시 — 평가용 세트 4 new_06 '활용①').

원리:
- 값 끝의 각주 표시('①'·'1)'·'*')는 값의 일부가 아니다 — 슬롯 값에서 뗀다.
- 그 표시로 시작하는 각주 문장(과 같은 문단의 이어지는 줄)은 슬롯 값이 아니다 — 위 칸·위 값의 이어지는 줄로 넣지 않는다.
- 라벨 열 표에서 값 칸의 줄은 줄 간격 없이 이어지는 한 덩어리(값 칸)로 라벨에 배정한다. 라벨이 칸 맨 위에 붙고 값이 여러 줄이면
  두 라벨 사이 중간선으로 나누는 지금 방식은 값 칸의 마지막 줄(각주 표시가 붙어 글자 상자가 큰 '활용①' 같은 줄)을 다음 라벨로 넘긴다.

변형(화면은 저장소 나눔고딕, 문구는 평가용·회귀 세트와 겹치지 않게 새로 지음): 각주 표시 '①'·'1)'·'*' 세 가지 × 라벨 열 표(값 칸 4줄,
라벨은 칸 맨 위) + 표 아래 각주 문단, 라벨 아래 값 줄 + 바로 아래 각주 줄. 반례: 각주 표시 없는 같은 표(값 칸 배정 그대로),
라벨이 값 칸 세로 가운데에 있는 표, 칸 사이 간격이 없는 촘촘한 라벨 열 표(줄마다 다른 라벨).
"""
from __future__ import annotations

import pytest

from app.services import offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen

SIZE = 17
LINE = SIZE + 7     # 값 칸 안 줄 간격(촘촘)
PAD = 34            # 표 칸 사이 간격


def analyse(screen: Screen, tmp_path, monkeypatch):
    path = tmp_path / "synthetic.png"
    screen.image.save(path)
    provider = FakeOcrProvider([OcrLine(text, bbox, 0.99) for text, bbox in screen.lines])
    monkeypatch.setattr(offline, "get_provider", lambda: provider)
    return offline.analyse_files([path])


def unit(result):
    views = [view for view in result["blocks"] if not view.is_master and not view.skip_reason]
    assert len(views) == 1, [view.header_text for view in views]
    return views[0]


def value(view, name):
    return view.slots.get(name, {}).get("value", "").replace(" ", "")


def table_row(s: Screen, label: str, lines: list[str], centered: bool = False, pad: int = PAD) -> None:
    top = s.y
    label_y = top + (len(lines) - 1) * LINE // 2 if centered else top
    s.y = label_y
    s.text(label, x=40, size=SIZE, advance=False)
    for index, text in enumerate(lines):
        s.y = top + index * LINE
        s.text(text, x=200, size=SIZE, advance=False)
    s.y = top + len(lines) * LINE + pad


PURPOSE = {
    "①": ["앱 이용 기록과 관심 상품을 바탕으로", "고객님의 취향을 분석하여 새로운 상품", "소식과 할인 혜택을 맞춤형으로 알리는", "광고에 활용①"],
    "1)": ["구매 내역과 방문 매장 정보를 바탕으로", "고객님께 어울리는 신상품과 행사", "정보를 골라 문자와 앱 알림으로", "보내는 광고에 이용1)"],
    "*": ["시청 기록과 즐겨찾기 정보를 바탕으로", "고객님이 좋아할 만한 공연과 전시", "소식을 골라 추천하고 할인 광고를", "보내는 데 활용*"],
}
FOOTNOTE = {
    "①": ["① 앱 이용 기록에는 광고 식별자로 모은 방문 기록이 포함되며, 자세한", "내용은 개인정보처리방침에서 확인할 수 있습니다."],
    "1)": ["1) 방문 매장 정보는 결제한 매장의 위치를 말하며, 자세한 내용은", "개인정보처리방침에서 확인할 수 있습니다."],
    "*": ["* 즐겨찾기 정보는 앱에서 저장한 공연과 전시 목록을 말하며, 자세한", "내용은 개인정보처리방침에서 확인할 수 있습니다."],
}


def footnoted_table(mark: str, with_mark: bool = True) -> Screen:
    s = Screen(height=700)
    s.checkbox("unchecked", size=24)
    s.text("[선택] 맞춤형 광고 정보 수집 동의", x=80, size=20, bold=True)
    s.y += 10
    lines = PURPOSE[mark] if with_mark else [*PURPOSE[mark][:-1], PURPOSE[mark][-1].rstrip("①*").removesuffix("1)")]
    table_row(s, "목적", lines)
    table_row(s, "항목", ["생년월일, 관심 분야"])
    table_row(s, "보유 기간", ["동의 철회 시까지"])
    s.text("동의를 거부할 수 있으며, 거부해도 기본 서비스 이용에는 제한이 없습니다.", size=SIZE)
    if with_mark:
        s.y += 10
        for text in FOOTNOTE[mark]:
            s.text(text, size=SIZE - 2)
    return s


@pytest.mark.parametrize("mark", list(PURPOSE), ids=["circled", "paren", "star"])
def test_FOOTNOTE_SLOT_marked_last_line_stays_in_its_cell(mark, tmp_path, monkeypatch):
    """값 칸 마지막 줄(각주 표시 붙음)은 그 칸의 값이다 — 다음 라벨(항목)로 넘어가지 않는다."""
    view = unit(analyse(footnoted_table(mark), tmp_path, monkeypatch))
    last = PURPOSE[mark][-1].replace(" ", "").rstrip("①*").removesuffix("1)")
    assert last in value(view, "purpose"), value(view, "purpose")
    assert value(view, "items") == "생년월일,관심분야", value(view, "items")


@pytest.mark.parametrize("mark", list(PURPOSE), ids=["circled", "paren", "star"])
def test_FOOTNOTE_SLOT_mark_is_removed_from_value(mark, tmp_path, monkeypatch):
    view = unit(analyse(footnoted_table(mark), tmp_path, monkeypatch))
    assert not value(view, "purpose").endswith(mark), value(view, "purpose")


@pytest.mark.parametrize("mark", list(PURPOSE), ids=["circled", "paren", "star"])
def test_FOOTNOTE_SLOT_footnote_sentence_is_not_a_slot_value(mark, tmp_path, monkeypatch):
    view = unit(analyse(footnoted_table(mark), tmp_path, monkeypatch))
    head = FOOTNOTE[mark][0].replace(" ", "")[2:14]
    assert all(head not in slot.get("value", "").replace(" ", "") for slot in view.slots.values()), {k: v["value"] for k, v in view.slots.items()}


BELOW = {
    "①": ("회원 탈퇴 시까지①", "① 다만 다른 법령에서 보존 기간을 정한 경우 그 기간까지 보관합니다."),
    "1)": ("서비스 해지 후 30일까지1)", "1) 해지 후 30일은 요금 정산 확인을 위해 보관하는 기간입니다."),
    "*": ("마지막 이용일부터 1년까지*", "* 1년 동안 이용하지 않으면 휴면 회원으로 바뀝니다."),
}


@pytest.mark.parametrize("mark", list(BELOW), ids=["circled", "paren", "star"])
def test_FOOTNOTE_SLOT_footnote_line_under_label_value(mark, tmp_path, monkeypatch):
    """라벨 아래 값 줄 바로 다음의 각주 줄은 값의 이어지는 줄이 아니다."""
    retention, note = BELOW[mark]
    s = Screen(height=520)
    s.checkbox("unchecked", size=24)
    s.text("[선택] 멤버십 혜택 안내 정보 수집 동의", x=80, size=20, bold=True)
    for text in ("수집 목적", "멤버십 혜택 안내", "수집 항목", "이름, 휴대전화번호", "보유 기간", retention, note,
                 "동의를 거부할 수 있으며, 거부해도 회원 서비스 이용에는 제한이 없습니다."):
        s.text(text, size=SIZE)
    view = unit(analyse(s, tmp_path, monkeypatch))
    got = value(view, "retention_period")
    assert got == retention.replace(" ", "")[: -len(mark)], got


# ---- 반례: 값 칸 배정은 그대로 ----------------------------------------------------------------------------------

def test_FOOTNOTE_SLOT_counterexample_unmarked_table(tmp_path, monkeypatch):
    view = unit(analyse(footnoted_table("①", with_mark=False), tmp_path, monkeypatch))
    assert value(view, "purpose").endswith("광고에활용") and value(view, "items") == "생년월일,관심분야"


def test_FOOTNOTE_SLOT_counterexample_centered_labels(tmp_path, monkeypatch):
    """라벨이 값 칸 세로 가운데 — 칸마다 그 라벨의 값."""
    s = Screen(height=640)
    s.checkbox("unchecked", size=24)
    s.text("[선택] 공연 소식 정보 수집 동의", x=80, size=20, bold=True)
    s.y += 10
    table_row(s, "목적", ["관심 공연의 예매 일정과", "할인 행사 소식을 문자로", "알려 드리기 위함"], centered=True)
    table_row(s, "항목", ["이름, 휴대전화번호,", "관심 장르"], centered=True)
    table_row(s, "보유 기간", ["동의 철회 시까지"], centered=True)
    s.text("동의를 거부할 수 있으며, 거부해도 예매 서비스 이용에는 제한이 없습니다.", size=SIZE)
    view = unit(analyse(s, tmp_path, monkeypatch))
    assert value(view, "purpose") == "관심공연의예매일정과할인행사소식을문자로알려드리기위함", value(view, "purpose")
    assert value(view, "items") == "이름,휴대전화번호,관심장르", value(view, "items")


def test_FOOTNOTE_SLOT_counterexample_tight_rows(tmp_path, monkeypatch):
    """칸 사이 간격이 없는 촘촘한 라벨 열 표 — 줄마다 그 줄의 라벨."""
    s = Screen(height=520)
    s.checkbox("unchecked", size=24)
    s.text("[선택] 설문 참여 정보 수집 동의", x=80, size=20, bold=True)
    s.y += 10
    for label, text in (("목적", "설문 결과 분석과 경품 발송"), ("항목", "이름, 휴대전화번호"), ("보유 기간", "경품 발송 후 1개월")):
        table_row(s, label, [text], pad=LINE - SIZE + 2)
    s.text("동의를 거부할 수 있으며, 거부해도 설문 외 서비스 이용에는 제한이 없습니다.", size=SIZE)
    view = unit(analyse(s, tmp_path, monkeypatch))
    assert value(view, "purpose") == "설문결과분석과경품발송" and value(view, "items") == "이름,휴대전화번호", {k: v["value"] for k, v in view.slots.items()}
    assert value(view, "retention_period") == "경품발송후1개월"
