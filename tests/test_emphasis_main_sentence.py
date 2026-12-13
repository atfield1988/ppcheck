"""CMN-04-01 은 중요한 내용 종류마다 '값 칸의 주 문장'이 강조돼 있으면 충족이다(유형 ID EMPH-MAIN, 2026-12-13 사용자 결정).

원리: 시행령 제17조제3항이 요구하는 것은 중요한 내용(① 홍보·판매 권유 연락 사실 ② 민감·고유식별·주민등록번호 항목 ③ 보유·이용 기간
④ 제공받는 자·제공 목적) 자체의 강조다. 종류마다 그 종류의 주 문장(값 칸·문장)을 보고, 같은 칸·문단의 단서('(단, …)'), 설명 문장,
각주('※'·'*'·'①'), 다른 칸의 재언급(줄을 이어 찾을 때 다른 칸까지 묶인 줄), 줄바꿈으로 갈린 라벨 조각은 판정에 넣지 않는다.
한 종류라도 주 문장이 강조되지 않으면 미흡이고 사유에 빠진 종류를 적는다. 단서·각주만 강조되고 주 문장이 보통 글씨여도 미흡이다.

변형(화면은 저장소 나눔고딕으로 그리고 강조는 굵게+밑줄, 문구는 평가용·회귀 세트와 겹치지 않게 새로 지음):
- main_bold_proviso_plain: 주 문장 강조 + 단서·각주 보통 → 충족(고치기 전에도 통과 — 지키는 테스트)
- proviso_bold_main_plain: 보유기간 단서만 굵게, 주 문장 보통 → 미흡(보유 및 이용 기간)
- contact_plain_other_cell_bold: 홍보 연락 문장 보통, 목적 칸('마케팅 행사 소식', 굵게)과 항목 칸('휴대전화번호')이 이어 찾기로
  한 종류에 묶임 → 미흡(홍보·판매 권유 목적의 연락)
- split_label_bold_value_plain: 라벨이 두 줄('제공받는' / '자')로 갈린 표, 라벨 굵게·값 보통 → 미흡(제공받는 자)
- split_label_plain_value_bold: 같은 표, 라벨 보통·값 굵게 → 충족(지키는 테스트)
"""
from __future__ import annotations

import pytest

from app.services import offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen

SIZE = 18
STEP = SIZE + 10


def analyse(screen: Screen, tmp_path, monkeypatch):
    path = tmp_path / "synthetic.png"
    screen.image.save(path)
    provider = FakeOcrProvider([OcrLine(text, bbox, 0.99) for text, bbox in screen.lines])
    monkeypatch.setattr(offline, "get_provider", lambda: provider)
    return offline.analyse_files([path])


def cmn_04_01(result):
    units = [view for view in result["blocks"] if not view.is_master and not view.skip_reason]
    assert len(units) == 1, [view.header_text for view in units]
    return next(f for f in result["findings"] if f["rule_id"] == "CMN-04-01" and f["consent_block_id"] == units[0].id)


def line(s: Screen, text: str, strong: bool = False) -> None:
    s.text(text, size=SIZE, bold=strong, underline=strong)


def cells(s: Screen, label: list[str], value: list[str], label_strong: bool = False, value_strong: bool = False) -> None:
    """라벨 열 표 한 행(왼쪽 라벨 칸, 오른쪽 값 칸)."""
    top = s.y
    for index, text in enumerate(label):
        s.y = top + index * STEP
        s.text(text, x=40, size=SIZE, bold=label_strong, underline=label_strong, advance=False)
    for index, text in enumerate(value):
        s.y = top + index * STEP
        s.text(text, x=240, size=SIZE, bold=value_strong, underline=value_strong, advance=False)
    s.y = top + max(len(label), len(value)) * STEP + 18


def third_party(main_strong: bool, proviso_strong: bool) -> Screen:
    s = Screen(height=600)
    s.checkbox("unchecked", size=24)
    s.text("[선택] 사은품 배송 정보 제3자 제공 동의", x=80, size=20, bold=True)
    line(s, "제공받는 자: 주식회사 바른택배(02-777-1234)", True)
    line(s, "제공 목적: 사은품 배송과 배송 문의 응대", True)
    line(s, "제공 항목: 이름, 휴대전화번호, 배송지 주소")
    line(s, "제공받는 자의 보유·이용 기간: 배송 완료일부터 1개월", main_strong)
    line(s, "(단, 다른 법령에서 보존을 정한 경우 그 기간까지 보관)", proviso_strong)
    line(s, "※ 제공받는 자는 배송 업무 외에는 정보를 이용하지 않습니다.")
    line(s, "동의를 거부할 수 있으며, 거부하시면 사은품을 받으실 수 없습니다.")
    return s


def marketing_contact_plain() -> Screen:
    s = Screen(height=600)
    s.checkbox("unchecked", size=24)
    s.text("[선택] 광고성 정보 수신 동의", x=80, size=20, bold=True)
    cells(s, ["목적"], ["마케팅 행사 소식"], value_strong=True)
    cells(s, ["항목"], ["휴대전화번호"])
    cells(s, ["보유 기간"], ["동의 철회 시까지"], value_strong=True)
    line(s, "회사는 위 목적으로 문자 광고를 발송하여 연락할 수 있습니다.")
    line(s, "동의를 거부할 수 있으며, 거부해도 회원 서비스는 그대로 이용하실 수 있습니다.")
    return s


def split_label(label_strong: bool, value_strong: bool) -> Screen:
    s = Screen(height=640)
    s.checkbox("unchecked", size=24)
    s.text("[선택] 동호회 연락처 제3자 제공 동의", x=80, size=20, bold=True)
    cells(s, ["제공받는", "자"], ["(주)푸른산악회"], label_strong, value_strong)
    cells(s, ["제공 목적"], ["산행 일정 공지"], value_strong=True)
    cells(s, ["제공 항목"], ["이름, 휴대전화번호"])
    cells(s, ["보유 기간"], ["회원 탈퇴 시까지"], value_strong=True)
    line(s, "동의를 거부할 수 있으며, 거부해도 동호회 활동에는 제한이 없습니다.")
    return s


CASES = {
    "main_bold_proviso_plain": (lambda: third_party(True, False), "conforming", None),
    "proviso_bold_main_plain": (lambda: third_party(False, True), "deficient", "보유 및 이용 기간"),
    "contact_plain_other_cell_bold": (marketing_contact_plain, "deficient", "홍보·판매 권유 목적의 연락"),
    "split_label_bold_value_plain": (lambda: split_label(True, False), "deficient", "제공받는 자"),
    "split_label_plain_value_bold": (lambda: split_label(False, True), "conforming", None),
}


@pytest.mark.parametrize("key", sorted(CASES))
def test_EMPH_MAIN_each_kind_main_sentence(key, tmp_path, monkeypatch):
    make, status, missing = CASES[key]
    finding = cmn_04_01(analyse(make(), tmp_path, monkeypatch))
    assert finding["status"] == status, finding["reason"]
    if missing:
        assert missing in finding["reason"], finding["reason"]


def test_EMPH_MAIN_reason_names_only_missing_kind(tmp_path, monkeypatch):
    """사유에는 빠진 종류만 적는다 — 강조된 제공받는 자·제공 목적은 적지 않는다."""
    finding = cmn_04_01(analyse(third_party(False, True), tmp_path, monkeypatch))
    head = finding["reason"].split(". ")[0]
    assert "보유 및 이용 기간" in head and "제공받는 자:" not in head and "이용 목적" not in head, head
