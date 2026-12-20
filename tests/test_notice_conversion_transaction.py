"""안내문 전환 대상 인식 — 2026-12-20 세트 5 후속 3단계 지시 B1(s5_01·s5_05·s5_15).

원리 1(유형 ID CONVERT-SUBJECT-TRANSACTION): 정보주체의 거래·신청(주문·결제·구매·신청·문의·예약)과 그 이행 행위(처리·접수·배송·발송·회신·답변·확인·인도)가
목적 칸의 한 구절 안에 있으면(사이에 짧은 말 — '주문/결제 시 상품 배송', '신청 처리 및 결과 회신') 계약 이행·요청에 따른 조치다(법 제15조제1항제4호).
고치기 전에는 정해진 명사·동사 짝('주문 처리'·'배송 안내')만 보아 사이에 말이 끼면 놓쳤다. 필수(B형) 일반 개인정보 동의면 CMN-01-01 미흡.
반례: 거래 명사와 이행 동사가 멀거나(맞춤 상품 추천) 이행 동사가 없는 목적.
s5_15(전환 대상 블록의 과잉 강조)는 고치지 않았다 — 기존 기준(tests/test_rule_and_html.py::test_notice_bound_blocks_do_not_require_emphasis '강조 과다는
2026-11-19 결정에 들어 있지 않아 안내문 대상 블록에서도 그대로 본다')과 세트 5 정답이 달라 사용자 결정이 필요하다.
문구는 세트 5 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen

SIZE = 17
STEP = SIZE + 9


def analyse(screen: Screen, tmp_path, monkeypatch):
    path = tmp_path / "synthetic.png"
    screen.image.save(path)
    provider = FakeOcrProvider([OcrLine(text, bbox, 0.99) for text, bbox in screen.lines])
    monkeypatch.setattr(offline, "get_provider", lambda: provider)
    return offline.analyse_files([path])


def finding(result, rule):
    units = [view for view in result["blocks"] if not view.is_master and not view.skip_reason]
    assert len(units) == 1, [view.header_text for view in units]
    return next(f for f in result["findings"] if f["rule_id"] == rule and f["consent_block_id"] == units[0].id)


def inline(purpose: str, title: str = "[필수] 개인정보 수집·이용 동의") -> Screen:
    s = Screen(width=860, height=420)
    s.checkbox("unchecked", size=24)
    s.text(title, x=80, size=20, bold=True)
    s.text(f"수집 목적: {purpose}", size=SIZE)
    s.text("수집 항목: 이름, 휴대전화번호, 주소", size=SIZE)
    s.text("보유 기간: 거래 종료일로부터 5년", size=SIZE)
    s.text("동의를 거부할 수 있으나, 거부하시면 서비스를 이용하실 수 없습니다.", size=SIZE)
    return s


def table(purpose: list[str]) -> Screen:
    s = Screen(width=900, height=420)
    s.checkbox("unchecked", size=24)
    s.text("[필수] 개인정보 수집 및 이용 동의", x=80, size=20, bold=True)
    top = s.y
    for x, text in ((60, "수집 항목"), (360, "수집 목적"), (680, "보유 기간")):
        s.y = top
        s.text(text, x=x, size=SIZE, advance=False)
    top += STEP + 10
    for x, lines in ((40, ["이름, 연락처, 주소"]), (340, purpose), (660, ["거래 종료 후 5년"])):
        for index, line in enumerate(lines):
            s.y = top + index * STEP
            s.text(line, x=x, size=SIZE, advance=False)
    s.y = top + len(purpose) * STEP + 16
    s.text("동의를 거부할 수 있으나, 거부하시면 서비스를 이용하실 수 없습니다.", size=SIZE)
    return s


TRANSACTION = {
    "CONVERT-SUBJECT-TRANSACTION-application-reply": lambda: inline("견적 신청 접수 및 결과 회신"),
    "CONVERT-SUBJECT-TRANSACTION-purchase-dispatch": lambda: inline("구매/결제 완료 후 물품 발송"),
    "CONVERT-SUBJECT-TRANSACTION-booking-dispatch": lambda: inline("온라인 예약 시 이용권 발송 및 예약 확인"),
    "CONVERT-SUBJECT-TRANSACTION-table-order": lambda: table(["주문 상품 인도 및", "반품 처리"]),
}


@pytest.mark.parametrize("case", sorted(TRANSACTION))
def test_CONVERT_SUBJECT_TRANSACTION_is_notice_conversion(case, tmp_path, monkeypatch):
    f = finding(analyse(TRANSACTION[case](), tmp_path, monkeypatch), "CMN-01-01")
    assert f["status"] == "deficient", (case, f["reason"])
    assert "법 제15조제1항제4호" in f["reason"], (case, f["reason"])


TRANSACTION_NEG = {
    "CONVERT-SUBJECT-TRANSACTION-neg-recommendation": lambda: inline("구매 이력 분석을 통한 맞춤 상품 추천"),
    "CONVERT-SUBJECT-TRANSACTION-neg-statistics": lambda: inline("서비스 이용 통계 작성 및 품질 개선"),
    "CONVERT-SUBJECT-TRANSACTION-neg-far-verb": lambda: inline("주문 고객 대상 신규 서비스 설문 결과 확인"),
}


@pytest.mark.parametrize("case", sorted(TRANSACTION_NEG))
def test_CONVERT_SUBJECT_TRANSACTION_negatives(case, tmp_path, monkeypatch):
    f = finding(analyse(TRANSACTION_NEG[case](), tmp_path, monkeypatch), "CMN-01-01")
    assert f["status"] != "deficient", (case, f["reason"])
