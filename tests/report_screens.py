"""보고서(내부용·제출용) 테스트용 합성 화면과 보고서 받기(실사용 점검 2차 의견 4~9). OCR 없음(ScreenOcr).

화면 문구는 실사용 캡처(카카오·캐세이·목록) 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import csv
import io

from screens import Screen, standard_screen


def list_screen() -> Screen:
    """목록 화면: 상세가 다른 화면('>')에 있는 선택 수신 동의 두 항목(같은 질의가 두 블록에 나옴)."""
    s = Screen()
    s.text("학원 회원가입 약관", size=30, bold=True)
    s.separator()
    s.labelled_checkbox("unchecked", "[선택] 강좌 소식 문자 수신 동의 >")
    s.separator()
    s.labelled_checkbox("unchecked", "[선택] 체험 수업 혜택 정보 수신 동의 >")
    return s


def two_consents_screen() -> Screen:
    """같은 규칙·질의가 두 블록에 나오는 동의 화면(회사 주도 목적 두 개)."""
    s = Screen()
    s.text("학원 서비스 이용 동의", size=30, bold=True)
    s.separator()
    s.labelled_checkbox("unchecked", "[선택] 수강 만족도 조사 정보 수집·이용 동의")
    s.text("수집 목적: 수강 만족도 조사")
    s.text("수집 항목: 이름, 휴대전화번호")
    s.text("보유 및 이용 기간: 조사 종료일로부터 6개월")
    s.text("동의를 거부할 수 있으며 거부 시 조사 참여가 제한됩니다.")
    s.separator()
    s.labelled_checkbox("unchecked", "[선택] 강좌 추천 정보 수집·이용 동의")
    s.text("수집 목적: 강좌 추천 통계 분석")
    s.text("수집 항목: 수강 이력")
    s.text("보유 및 이용 기간: 회원 탈퇴 시까지")
    s.text("동의를 거부할 수 있으며 거부 시 추천 기능이 제한됩니다.")
    return s


SCREENS = {"standard": standard_screen, "survey": lambda: standard_screen(purpose="고객 만족도 조사"), "list": list_screen, "two_consents": two_consents_screen,
           # 안내문 전환 대상(계약 이행) 변형: 동의 수단 점검을 건너뛰어 ISMS-P 항목에 해당없음이 섞인다(의견 8)
           "contract_lesson": lambda: standard_screen(purpose="수강 계약 이행 및 강의 일정 안내"), "contract_delivery": lambda: standard_screen(purpose="주문 상품 배송을 위한 계약 이행")}


def reports(screen_name: str) -> dict:
    """화면을 분석해 내부용·제출용 보고서(HTML·CSV 행)를 돌려준다."""
    from fastapi.testclient import TestClient

    from app import main
    from app.services import ocr_provider
    from test_api_e2e import ScreenOcr, analyse

    provider = ScreenOcr()
    ocr_provider.set_provider(provider)
    try:
        with TestClient(main.app, base_url="http://127.0.0.1", raise_server_exceptions=False) as client:
            _, analysis_id = analyse(client, provider, [SCREENS[screen_name]()])
            base = f"/api/v1/analyses/{analysis_id}/report"

            def rows(params):
                response = client.get(base, params={"format": "csv", **params})
                assert response.status_code == 200, response.text
                return list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))

            internal_html, client_html = client.get(base).text, client.get(base, params={"audience": "client"}).text
            return {"internal_html": internal_html, "client_html": client_html, "internal_csv": rows({}), "client_csv": rows({"audience": "client"}),
                    "findings": client.get(f"/api/v1/analyses/{analysis_id}/findings", params={"limit": 500}).json()["data"]}
    finally:
        ocr_provider.set_provider(None)


def section(html: str, start: str, end: str | None = None) -> str:
    begin = html.index(start)
    finish = html.index(end, begin) if end and end in html[begin:] else len(html)
    return html[begin:finish]


def questionnaire_rows(html: str) -> list[dict]:
    """현장 질의서(5절)의 행: data-rule(규칙 또는 detail_request)·data-blocks(블록 번호)."""
    import re
    part = section(html, "<h2>5.", "<h2>6.")
    return [{"rule": rule, "blocks": blocks, "html": body} for rule, blocks, body in re.findall(r'<tr data-rule="([^"]*)" data-blocks="([^"]*)">(.*?)</tr>', part, re.S)]
