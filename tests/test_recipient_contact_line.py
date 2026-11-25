"""수집·제공 항목 칸의 '연락처'·'주소' 같은 줄은 제공받는 자의 연락처가 아니다(2026-11-25, 결정 6 적용 오류 수정).

원리(유형 ID CONTACT-LINE-ITEMS): C3-02·B2-02 의 연락처 확인은 수령자 칸 값 또는 '연락처: …' 줄을 본다. 그런데 항목 칸 값이 줄바꿈되어
'연락처'·'전화번호'·'주소'만 한 줄로 읽히면(제공하는 항목) 그 줄이 '연락처 줄'로 잡혀 연락처가 있다고 본다.
다른 슬롯(항목 등)의 값으로 쓰인 줄은 연락처 줄이 아니다(슬롯 구조로 판별).
실측: 개발용 mobile_employee_spouse_01 항목 칸 '회원번호(배우자), 이름, 생년월일, 연락처'의 마지막 줄 '연락처' → C3-02 적합(정답 확인필요, 결정 6).
반례: 항목 칸 밖의 '연락처: 02-…' 줄은 계속 연락처로 인정.

문구는 원래 캡처 문구와 겹치지 않게 지었다(OCR 없음).
"""
from __future__ import annotations

import pytest

from test_structure_units import run, status

CHECK = [("□", 40.0), ("위 제공에 동의합니다", 80.0)]


def table(last_item_line: str, extra: list | None = None) -> list:
    return ["[선택] 개인정보 제3자 제공 동의",
            [("제공받는 자", 40.0), ("항목", 260.0), ("제공 목적", 460.0)],
            [("푸른셔틀 주식회사", 40.0), ("이름, 탑승일,", 260.0), ("셔틀 좌석 배정", 460.0)],
            [(last_item_line, 260.0)],
            "제공받는 자의 보유·이용 기간: 탑승일로부터 1개월", "동의를 거부할 권리가 있으며 거부해도 예약은 가능합니다.", *(extra or []), CHECK]


@pytest.mark.parametrize("item", ["연락처", "전화번호", "주소"])
def test_contact_line_items_cell_is_not_recipient_contact(item):
    views, findings = run([table(item)])
    view = views[0]
    assert item in view.slots["items"]["value"]
    assert status(findings, "C3-02", view) == "needs_review"


def test_contact_line_counter_real_contact_line():
    """반례: 항목 칸 밖의 '연락처: …' 줄은 제공받는 자 연락처로 인정한다."""
    views, findings = run([table("연락처", extra=["연락처: 02-555-0123"])])
    assert status(findings, "C3-02", views[0]) == "conforming"
