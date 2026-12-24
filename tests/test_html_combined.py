"""같은 동의 문서의 안내문 전환 대상 블록들을 양호 HTML 하나(목적별 행)로 합친다(실사용 점검 의견 8, 2026-11-27 설계 승인).

원리(유형 ID):
- HTML-COMBINED-GROUPS: 한 블록 안에 같은 구조의 표가 이어지면(카카오 표 2~4) 슬롯은 첫 표 값만 담는다. 양호 HTML 을 합칠 때는
  블록 글줄을 표 단위로 나눈다 — 이미 나온 슬롯의 라벨(줄 전체가 라벨, 또는 '라벨: 값')이 다시 나오면 새 표이고, 경계는 앞 표의
  마지막 라벨 줄과 새 라벨 줄 사이의 줄 간격 중 가장 큰 곳이다(값 첫 줄이 라벨보다 위에 있는 표 대응). 판정·슬롯은 바꾸지 않는다.
- HTML-COMBINED-RENDER: 합친 문서는 A형(안내) 한 장 — 표의 행마다 목적·항목·보유 및 이용 기간·처리의 법적 근거. 법적 근거와 보유기간
  보완(제21조, 의견 4·7)은 행마다 계산한다. 체크박스·동의 거부권 문구는 없다.
- HTML-COMBINED-API: POST /html 의 consent_block_ids(선택)로 요청한다. 모든 블록이 안내문(A형) 또는 안내문 전환 대상이어야 하고,
  아니면 409. 기존 단일 블록 요청은 그대로다.

합성 좌표·문구는 실사용 캡처(카카오 회원가입) 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import html_remediator

H = 30.0


def r(rid, text, x1, y, x2=None):
    x2 = x2 if x2 is not None else x1 + len(text) * 18.0
    return {"id": rid, "asset_id": "a", "page_index": 0, "kind": "text", "text": text, "confidence": 0.99, "bbox": [x1, y, x2, y + H], "vy1": y, "vy2": y + H,
            "visual_features": {"is_emphasized": False, "font_scale_ratio": 1.0}}


def label_column_tables():
    """라벨 열 표 두 개. 둘째 표는 목적 값 첫 줄이 라벨보다 위에 있다(값 두 줄, 라벨은 가운데)."""
    return [
        r("a1", "목적", 100, 100), r("a2", "강좌 수강 신청 접수", 300, 100),
        r("a3", "항목", 100, 200), r("a4", "이름, 연락처", 300, 200),
        r("a5", "보유 기간", 100, 300), r("a6", "수강 종료 시까지", 300, 300),
        r("b2", "수강료 환불 처리 및 관계 법령상", 300, 620), r("b1", "목적", 100, 640), r("b2b", "의무 준수", 300, 660),
        r("b3", "항목", 100, 760), r("b4", "환불 계좌번호", 300, 760),
        r("b5", "보유 기간", 100, 860), r("b6", "환불 완료일로부터 5년", 300, 860),
    ]


def inline_sections():
    return [r("a1", "· 목적 : 도서 대출 관리", 80, 100), r("a2", "· 항목 : 이름, 학번", 80, 150), r("a3", "· 보유 기간 : 졸업 시까지", 80, 200),
            r("b1", "· 목적 : 연체료 정산", 80, 400), r("b2", "· 항목 : 계좌번호", 80, 450), r("b3", "· 보유 기간 : 정산 완료 후 1년", 80, 500)]


def three_tables():
    rows = []
    for n, (purpose, items, period) in enumerate([("숙소 예약 접수", "예약자 이름", "체크아웃 시까지"), ("객실 요금 정산", "결제 카드 정보", "정산일로부터 5년"), ("분실물 보관 연락", "연락처", "반환 완료 시까지")]):
        y = 100 + n * 400
        rows += [r(f"{n}1", "수집 목적", 100, y), r(f"{n}2", purpose, 300, y), r(f"{n}3", "수집 항목", 100, y + 100), r(f"{n}4", items, 300, y + 100),
                 r(f"{n}5", "보유 기간", 100, y + 200), r(f"{n}6", period, 300, y + 200)]
    return rows


@pytest.mark.parametrize("texts,expected", [
    (label_column_tables(), [("강좌 수강 신청 접수", "수강 종료 시까지"), ("수강료 환불 처리 및 관계 법령상 의무 준수", "환불 완료일로부터 5년")]),
    (inline_sections(), [("도서 대출 관리", "졸업 시까지"), ("연체료 정산", "정산 완료 후 1년")]),
    (three_tables(), [("숙소 예약 접수", "체크아웃 시까지"), ("객실 요금 정산", "정산일로부터 5년"), ("분실물 보관 연락", "반환 완료 시까지")]),
])
def test_HTML_COMBINED_GROUPS_split_repeated_tables(texts, expected):
    groups = html_remediator.table_groups(texts)
    assert [(group.get("purpose"), group.get("retention_period")) for group in groups] == expected, groups


def test_HTML_COMBINED_GROUPS_single_table_is_one_group():
    groups = html_remediator.table_groups(label_column_tables()[:6])
    assert len(groups) == 1 and groups[0]["items"] == "이름, 연락처"


def test_HTML_COMBINED_RENDER_rows_per_table():
    groups = html_remediator.table_groups(label_column_tables()) + html_remediator.table_groups(inline_sections())
    result = html_remediator.render_combined("A-1", groups)
    html = result["html"]
    assert html.count('<tr class="purpose-row">') == 4
    for purpose in ("강좌 수강 신청 접수", "수강료 환불 처리 및 관계 법령상 의무 준수", "도서 대출 관리", "연체료 정산"):
        assert purpose in html
    assert "제15조제1항제2호" in html  # 목적에 법령상 의무가 있는 행만(A안)
    assert html.count("제15조제1항제2호") == 1
    assert '<input type="checkbox"' not in html and "거부할 권리" not in html and "검토 후 사용" in html
    assert result["case_id"] == "A-1" and result["template"] == "type_a_combined.html"


# ---- HTML-COMBINED-API -------------------------------------------------------------------------------------

def _notice_screen():
    from screens import Screen

    s = Screen(height=1300)
    s.text("회원가입 정보 수집 동의", size=30, bold=True)
    s.separator()
    s.labelled_checkbox("unchecked", "[필수] 회원 정보 수집·이용 동의")
    s.text("수집 목적: 회원 가입 의사 확인 및 회원 관리")
    s.text("수집 항목: 아이디, 비밀번호")
    s.text("보유 기간: 회원 탈퇴 시까지")
    s.separator()
    s.labelled_checkbox("unchecked", "[필수] 본인 확인 정보 수집·이용 동의")
    s.text("수집 목적: 이용자 식별 및 본인 확인")
    s.text("수집 항목: 휴대전화번호")
    s.text("보유 기간: 회원 탈퇴 시 또는 법령에 따른 보존기간")
    s.separator()
    s.labelled_checkbox("unchecked", "[선택] 설문 참여 정보 수집·이용 동의")
    s.text("수집 목적: 고객 만족도 조사")
    s.text("수집 항목: 이메일")
    s.text("보유 기간: 조사 종료 후 1개월")
    return s


def test_HTML_COMBINED_API_notice_blocks_into_one_document():
    from fastapi.testclient import TestClient

    from app import config, main
    from app.services import ocr_provider
    from test_api_e2e import ScreenOcr, analyse

    provider = ScreenOcr()
    ocr_provider.set_provider(provider)
    try:
        with TestClient(main.app, base_url="http://127.0.0.1", raise_server_exceptions=False) as client:
            _, analysis_id = analyse(client, provider, [_notice_screen()])
            base = f"/api/v1/analyses/{analysis_id}"
            blocks = [b for b in client.get(f"{base}/consent-blocks").json() if "수집·이용 동의" in (b.get("header_text") or "")]
            assert len(blocks) == 3, [b.get("header_text") for b in client.get(f"{base}/consent-blocks").json()]
            ids = [b["id"] for b in blocks]
            response = client.post(f"{base}/html", json={"template_version": config.TEMPLATE_VERSION, "consent_block_ids": ids[:2], "fields": {}})
            assert response.status_code == 201, response.text
            body = response.json()
            assert body["case_id"].startswith("A-") and body["template"] == "type_a_combined.html"
            html = client.get(body["download_url"]).text
            assert html.count('<tr class="purpose-row">') == 2
            assert "회원 가입 의사 확인 및 회원 관리" in html and "이용자 식별 및 본인 확인" in html
            assert "제21조제1항 단서·제3항" in html  # 둘째 행의 법령 보존(의견 7)
            # 동의가 필요한 블록(회사 주도 설문)이 섞이면 합치지 않는다
            refused = client.post(f"{base}/html", json={"template_version": config.TEMPLATE_VERSION, "consent_block_ids": ids, "fields": {}})
            assert refused.status_code == 409 and refused.headers["content-type"].startswith("application/problem+json")
            # 단일 블록 요청은 그대로
            single = client.post(f"{base}/html", json={"template_version": config.TEMPLATE_VERSION, "consent_block_id": ids[0], "fields": {}})
            assert single.status_code == 201 and single.json()["template"] == "type_a_notice.html"
    finally:
        ocr_provider.set_provider(None)
