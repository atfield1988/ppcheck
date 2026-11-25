"""제3자 제공 영역을 슬롯 구조로 정하기 + 닫기 버튼 글자를 헤더 후보에서 빼기 — 배우자 인증 화면(2026-11-25 사용자 승인, 결정 E 정정).

원리 1(유형 ID TP-FROM-SLOTS): 영역은 글자 패턴으로 정하는데, 표 머리글이 두 줄로 갈리거나('제공받는'/'자') 라벨 어휘가 영역 패턴보다 넓으면
('제공받는 곳') 제공받는 자·제공 목적 슬롯은 읽혀도 제3자 제공 영역이 잡히지 않는다. 제공받는 자(recipient) 또는 제공 목적(provision_purpose)
슬롯이 있고 글자로 잡힌 다른 영역(위탁·국외 이전 등)이 없으면 제3자 제공 영역으로 본다(문구 목록이 아니라 슬롯 구조).
'수탁자'·'이전받는 자'도 recipient 슬롯이라, 위탁·국외 이전 글자가 잡힌 블록은 그대로 둔다(반례).
원리 2(유형 ID CLOSE-GLYPH-HEADER): 표시([필수] 등) 있는 제목이 없을 때 블록 헤더는 첫 글자 줄인데, 팝업의 닫기 버튼 글자('×' 등 — 글자·숫자·한글이
하나도 없는 줄)가 첫 줄이면 헤더가 된다. 그런 줄은 헤더 후보에서 뺀다.
실측: 개발용 mobile_employee_spouse_01(헤더 '×', 영역 일반 → 안내문 A형으로 오분류). 결정 4-2 대로 표시 없는 제3자 제공 팝업은 유형 미상(C, unknown_type).

문구는 원래 캡처 문구와 겹치지 않게 지었다(OCR 없음).
"""
from __future__ import annotations

import pytest

from app.services import offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen
from test_structure_units import run, status

BUTTON = "확인"


@pytest.mark.parametrize("rows", [
    # 머리글 행 표, '제공받는' / '자' 두 줄 머리글(제목에 '제공' 없음)
    ["임직원 가족 인증", [("제공받는", 40.0), ("항목", 220.0), ("제공 목적", 380.0), ("보유 기간", 560.0)], [("자", 40.0)],
     [("한결복지 주식회사", 40.0), ("가족 이름", 220.0), ("가족 여부 확인", 380.0), ("인증 완료 시까지", 560.0)], BUTTON],
    # 라벨 열 표, 라벨 '제공받는 곳'(영역 글자 패턴 밖)
    ["제휴 포인트 연동", [("제공받는 곳", 40.0), ("다온포인트 주식회사", 260.0)], [("제공 목적", 40.0), ("포인트 적립", 260.0)],
     [("항목", 40.0), ("회원 번호", 260.0)], [("보유 기간", 40.0), ("연동 해지 시까지", 260.0)], BUTTON],
    # '라벨: 값', 라벨 '제공받는 회사' + '제공하는 목적'
    ["협력사 회원 확인", "제공받는 회사: 바른렌탈 주식회사", "제공하는 목적: 렌탈 회원 여부 확인", "항목: 이름, 휴대전화번호",
     "보유 기간: 확인 완료 후 1개월", BUTTON],
])
def test_tp_from_slots_unmarked_popup_is_third_party_unknown_type(rows):
    views, findings = run([rows])
    view = views[0]
    assert "third_party" in view.areas, (view.areas, sorted(view.slots))
    assert (view.type, view.type_source) == ("C", "unknown_type")   # 결정 4-2: 표시 없는 제3자 제공 팝업 = 유형 미상
    assert status(findings, "C3-01", view) == "deficient"            # 라벨 '보유 기간'(제공받는 자의 보유·이용 기간 아님)


@pytest.mark.parametrize("rows, area", [
    (["상담 업무 위탁 안내", [("수탁자", 40.0), ("한빛콜센터", 260.0)], [("위탁 업무", 40.0), ("고객 상담 응대", 260.0)], BUTTON], "consignment"),
    (["국외 이전 안내", [("이전받는 자", 40.0), ("Sora Travel Ltd.", 260.0)], [("이전되는 국가", 40.0), ("일본", 260.0)], BUTTON], "overseas"),
])
def test_tp_from_slots_counter_other_area_kept(rows, area):
    """반례: '수탁자'·'이전받는 자'(recipient 슬롯)여도 위탁·국외 이전 글자가 잡힌 블록은 제3자 제공으로 바꾸지 않는다."""
    views, _ = run([rows])
    assert area in views[0].areas and "third_party" not in views[0].areas, views[0].areas


def test_tp_from_slots_counter_no_recipient_slots():
    """반례: 제공받는 자·제공 목적 슬롯이 없으면 일반 수집·이용 그대로."""
    views, _ = run([["회원 정보 수집 동의", "수집 목적: 회원 관리", "항목: 이름", "보유 기간: 탈퇴 시까지", BUTTON]])
    assert "third_party" not in views[0].areas


def _popup(close: str) -> Screen:
    s = Screen(width=700, height=500)
    s.text(close, x=640, size=26, advance=False)
    s.y += 6
    s.text("임직원 가족 정보 확인", x=200, size=28, bold=True)
    s.text("가족 이름과 회원 번호를 확인합니다.")
    s.text("확인 완료 후 인증 결과를 알려 드립니다.")
    return s


@pytest.mark.parametrize("close", ["×", "✕", "✖"])
def test_close_glyph_header_not_header(close, tmp_path, monkeypatch):
    s = _popup(close)
    path = tmp_path / "popup.png"
    s.image.save(path)
    provider = FakeOcrProvider([OcrLine(text, box, 0.99) for text, box in s.lines])
    monkeypatch.setattr(offline, "get_provider", lambda: provider)
    result = offline.analyse_files([path])
    assert result["blocks"][0].header_text == "임직원 가족 정보 확인"


def test_close_glyph_counter_symbol_led_title_kept(tmp_path, monkeypatch):
    """반례: 기호로 시작해도 한글이 있는 줄('※ 이용 안내')은 헤더 후보다."""
    s = Screen(width=700, height=400)
    s.text("※ 가족 인증 이용 안내", size=28)
    s.text("가족 이름과 회원 번호를 확인합니다.")
    path = tmp_path / "popup.png"
    s.image.save(path)
    provider = FakeOcrProvider([OcrLine(text, box, 0.99) for text, box in s.lines])
    monkeypatch.setattr(offline, "get_provider", lambda: provider)
    assert offline.analyse_files([path])["blocks"][0].header_text == "※ 가족 인증 이용 안내"
