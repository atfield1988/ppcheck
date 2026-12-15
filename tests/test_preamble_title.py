"""6단계 — 화면 머리말로 빠진 동의 제목, 붙여 쓴 거부권 문장, '[필수]' 표지와 안내문 유형(2026-12-14 사용자 지시, 평가용 세트 4 new_03·new_04).

원리(유형 ID):
- TITLE-PREAMBLE: 구분선 위 머리말(블록 밖)에 홀로 있는 줄이 개인정보 처리를 가리키는 '…동의'·'…안내' 제목이고 바로 아래 블록에 제목이 없으면
  그 블록의 제목이다. 제목 줄부터 아래 머리말 줄을 블록에 넣는다. 제목 줄 위의 서비스명은 블록 밖에 그대로 둔다.
  반례: 서비스명·페이지 제목('약관 동의'·'이용 안내' 등 처리 영역을 가리키지 않는 제목), 자기 제목([필수]/[선택] 헤더·'…동의' 첫 줄·컨트롤 옆 줄)이 있는 블록.
- REFUSAL-JOINED: '…이용동의에 거부할 수 있습니다'처럼 '동의' 뒤 조사가 '를'이 아니거나 붙여 쓴 거부권 문장도 거부권 문장이다.
- MANDATORY-NOT-NOTICE: '[필수]' 표지가 있는 블록은 '동의 표현이 없다'는 이유만으로 안내문(A형)이 되지 않는다. 제목이 안내('…안내'·'[안내]'·처리방침)인 블록은
  '[필수]'가 있어도 A형 그대로다(2026-11-23 사용자 결정 유지).

문구는 평가용·회귀 세트 캡처 문구와 겹치지 않게 새로 지었다.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from screens import Screen
from test_consent_units import build
from test_item_marker_split import SIZE, analyse, assert_no_contained, no_violation, row, units

XS = [40, 330, 620]


def table(s: Screen, body: list[list[str]], head=("수집 항목", "수집 목적", "보유 기간")) -> None:
    row(s, list(zip(XS, [[cell] for cell in head])))
    row(s, list(zip(XS, body)))


# ---- TITLE-PREAMBLE: 머리말로 빠진 제목을 바로 아래 블록에 붙인다 ------------------------------------------------------

def consent_over_table() -> Screen:
    """동의서 제목 / 구분선 / 머리글 행 표 / 거부권 문장."""
    s = Screen(height=520)
    s.text("회원 개인정보 수집·이용 동의서", size=26, bold=True)
    s.separator()
    table(s, [["이름, 생년월일,", "연락처"], ["회원 등록과", "대출 관리"], ["회원 탈퇴 시까지"]])
    s.text("동의를 거부하실 수 있으나, 거부하시면 회원 등록이 어렵습니다.", size=SIZE)
    return s


def service_name_then_consent() -> Screen:
    """서비스명 / 제3자 제공 동의 제목 / 구분선 / '라벨: 값' — 서비스명은 블록에 넣지 않는다."""
    s = Screen(height=560)
    s.text("나들이숲", size=30, bold=True)
    s.text("개인정보 제3자 제공 동의", size=24, bold=True)
    s.separator()
    for line in ("제공받는 자: 가람투어 주식회사(02-345-0101)", "제공 목적: 숙박 예약 확인", "제공 항목: 예약자 이름, 연락처",
                 "제공받는 자의 보유·이용 기간: 퇴실일부터 3개월", "제공을 거부할 권리가 있으며, 거부 시 숙박 예약이 제한됩니다."):
        s.text(line, size=SIZE)
    return s


def title_after_master_toggle() -> Screen:
    """전체 동의 줄 아래의 제목 / 구분선 / 본문 — 맨 앞이 아닌 머리말."""
    s = Screen(height=560)
    s.labelled_checkbox("unchecked", "전체 동의", size=22)
    s.text("홍보 문자 발송 동의", size=24, bold=True)
    s.separator()
    for line in ("이용 목적: 신간 도서 홍보 문자 발송", "처리 항목: 휴대전화번호", "보관 기간: 수신 해지 시까지", "동의하지 않으셔도 도서 주문에는 제한이 없습니다."):
        s.text(line, size=SIZE)
    return s


def title_with_lead_sentence() -> Screen:
    """제목 / 짧은 설명 문장 / 구분선 / 표 — 제목 줄부터 아래 머리말 줄이 모두 블록에 들어간다."""
    s = Screen(height=520)
    s.text("마케팅 정보 활용 동의", size=26, bold=True)
    s.text("아래 내용을 읽고 결정해 주세요.", size=SIZE)
    s.separator()
    table(s, [["휴대전화번호"], ["계절 할인 행사", "홍보"], ["활용 중단 요청", "시까지"]])
    return s


def notice_over_table() -> Screen:
    """'…안내' 제목도 같다(안내문 A형)."""
    s = Screen(height=480)
    s.text("예약 고객 개인정보 처리 안내", size=26, bold=True)
    s.separator()
    table(s, [["예약자 이름,", "연락처"], ["예약 확인"], ["이용일부터 1년"]])
    s.text("법적 근거: 개인정보 보호법 제15조제1항제4호", size=SIZE)
    return s


ADOPT = {
    "consent-over-table": (consent_over_table, "회원 개인정보 수집·이용 동의서", "B"),
    "service-name-then-consent": (service_name_then_consent, "개인정보 제3자 제공 동의", "B"),
    "after-master-toggle": (title_after_master_toggle, "홍보 문자 발송 동의", None),
    "lead-sentence": (title_with_lead_sentence, "마케팅 정보 활용 동의", None),
    "notice-title": (notice_over_table, "예약 고객 개인정보 처리 안내", "A"),
}


@pytest.mark.parametrize("key", sorted(ADOPT))
def test_TITLE_PREAMBLE_title_above_rule_becomes_block_title(key, tmp_path, monkeypatch):
    make, title, block_type = ADOPT[key]
    result = analyse(make(), tmp_path, monkeypatch)
    unit = units(result)
    assert [view.header_text for view in unit] == [title]
    if block_type:
        assert unit[0].type == block_type, (unit[0].type, unit[0].type_source)
    assert {"items", "purpose", "retention_period"} & set(unit[0].slots), sorted(unit[0].slots)
    assert_no_contained(result)
    assert no_violation(result) == []


def test_TITLE_PREAMBLE_service_name_stays_outside(tmp_path, monkeypatch):
    result = analyse(service_name_then_consent(), tmp_path, monkeypatch)
    outside = [region["text"] for region in result["regions"] if region["kind"] == "text" and region.get("consent_block_id") is None]
    assert outside == ["나들이숲"]


def test_TITLE_PREAMBLE_lines_under_title_go_with_it(tmp_path, monkeypatch):
    result = analyse(title_with_lead_sentence(), tmp_path, monkeypatch)
    assert "아래 내용을 읽고 결정해 주세요." in [region["text"] for region in units(result)[0].texts]


def page_title(*titles: str):
    def make() -> Screen:
        s = Screen(height=520)
        for text in titles:
            s.text(text, size=26, bold=True)
        s.separator()
        table(s, [["이름, 연락처"], ["강습 일정 안내"], ["강습 종료 후", "2개월"]])
        s.text("동의를 거부하실 수 있으나, 거부하시면 강습 신청이 어렵습니다.", size=SIZE)
        return s
    return make


def own_title_line() -> Screen:
    """페이지 제목 아래 블록에 표시 없는 자기 제목('…동의' 첫 줄)이 있다."""
    s = Screen(height=560)
    s.text("개인정보 처리 동의", size=28, bold=True)
    s.separator()
    s.text("강습생 건강 상태 확인을 위한 정보 수집 동의", size=20, bold=True)
    table(s, [["이름, 연락처"], ["강습 일정 안내"], ["강습 종료 후", "2개월"]])
    return s


def own_marked_header() -> Screen:
    s = Screen(height=560)
    s.text("개인정보 처리 동의", size=28, bold=True)
    s.separator()
    s.labelled_checkbox("unchecked", "[선택] 강습 소식 문자 수신 동의", size=20)
    for line in ("이용 목적: 강습 개설 소식 홍보", "처리 항목: 휴대전화번호", "보관 기간: 수신 해지 시까지"):
        s.text(line, size=SIZE)
    return s


def control_line_is_own_title() -> Screen:
    """구분선 바로 아래 줄에 체크박스가 있는 목록 항목 — 그 줄이 자기 제목이다."""
    s = Screen(height=420)
    s.text("개인정보 수집·이용 동의", size=28, bold=True)
    s.separator()
    s.labelled_checkbox("unchecked", "만 14세 이상입니다", size=20)
    return s


KEEP_OUT = {
    "service-and-page-title": (page_title("두루수영장", "강습 신청"), "수집 항목"),
    "terms-page-title": (page_title("약관 동의"), "수집 항목"),
    "general-notice-title": (page_title("시설 이용 안내"), "수집 항목"),
    "own-title-line": (own_title_line, "강습생 건강 상태 확인을 위한 정보 수집 동의"),
    "own-marked-header": (own_marked_header, "[선택] 강습 소식 문자 수신 동의"),
    "control-line": (control_line_is_own_title, "만 14세 이상입니다"),
}


@pytest.mark.parametrize("key", sorted(KEEP_OUT))
def test_TITLE_PREAMBLE_counterexample_page_title_stays_out(key, tmp_path, monkeypatch):
    make, header = KEEP_OUT[key]
    result = analyse(make(), tmp_path, monkeypatch)
    views = [view for view in result["blocks"] if not view.is_master]
    assert [view.header_text for view in views] == [header]


# ---- REFUSAL-JOINED: 붙여 쓴 거부권 문장 ---------------------------------------------------------------------------------

BODY = ["체험단 정보 수집·이용 동의", "수집 목적: 체험단 선정", "수집 항목: 이름, 연락처", "보유 기간: 체험 종료일부터 1개월"]


@pytest.mark.parametrize("sentence", [
    "신청자는 [필수]정보 수집 및 활용동의에 거부할수있습니다.",
    "체험단 정보 제공동의에 대하여 거부하실 수 있으며, 이 경우 체험단 신청이 어렵습니다.",
    "정보 수집동의는 거부할 수 있습니다.",
    "개인정보 처리에 대한 동의에대해거부하실수있습니다.",
])
def test_REFUSAL_JOINED_sentence_is_refusal_right(sentence):
    view = build([*BODY, sentence], [])
    assert "refusal_right" in view.slots, sorted(view.slots)


@pytest.mark.parametrize("sentence", [
    "회사는 정당한 사유가 있으면 열람 요구에 거부할 수 있습니다.",
    "동의 여부를 확인한 뒤 신청서를 제출해 주세요.",
    "동의에 앞서 안내문을 읽어 주세요.",
])
def test_REFUSAL_JOINED_counterexample(sentence):
    view = build([*BODY, sentence], [])
    assert "refusal_right" not in view.slots, view.slots.get("refusal_right")


# ---- MANDATORY-NOT-NOTICE: '[필수]' 표지가 있는 블록은 안내문이 아니다 --------------------------------------------------------

@pytest.mark.parametrize("lines", [
    ["수집 항목: [필수] 이름, 연락처", "수집 목적: 공구 대여 신청 확인", "보유 기간: 반납일부터 6개월"],
    ["공구 대여 신청", "수집 목적: 공구 대여 신청 확인", "수집 항목: 이름(필수), 연락처(필수)", "보유 기간: 반납일부터 6개월"],
    ["공구 대여 신청", "수집 목적: 공구 대여 신청 확인", "수집 항목: 이름, 연락처", "보유 기간: 반납일부터 6개월", "대여 신청자는 [필수] 정보를 제공하지 않을 수 있습니다."],
], ids=["item-label", "item-tags-in-line", "mid-sentence"])
def test_MANDATORY_NOT_NOTICE_marker_blocks_notice_fallback(lines):
    view = build(lines, [])
    assert view.type == "B", (view.type, view.type_source)
    found = [f["rule_id"] for f in rule_engine.evaluate([view]) if f["rule_id"] == "CMN-01-02" and f["status"] in ("violation", "deficient")]
    assert found == []


@pytest.mark.parametrize("header", ["[필수] 공구 대여 개인정보 처리 안내", "공구 대여 개인정보 처리 안내", "[안내] 공구 대여 정보 처리", "개인정보 처리방침"])
def test_MANDATORY_NOT_NOTICE_counterexample_notice_title_keeps_type_a(header):
    """제목이 안내·처리방침이면 항목의 '[필수]' 표시가 있어도 안내문(A형) 그대로다(2026-11-23 사용자 결정)."""
    view = build([header, "처리 목적: 공구 대여 신청 확인", "처리 항목: [필수] 이름, 연락처", "보유 기간: 반납일부터 6개월"], [])
    assert view.type == "A", (view.type, view.type_source)


def test_MANDATORY_NOT_NOTICE_counterexample_no_marker_stays_notice():
    view = build(["공구 대여 신청", "처리 목적: 공구 대여 신청 확인", "처리 항목: 이름, 연락처", "보유 기간: 반납일부터 6개월"], [])
    assert view.type == "A", (view.type, view.type_source)
