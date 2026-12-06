"""고객 제출용 보고서(audience=client, 실사용 점검 의견 23·9, 2026-11-27 설계 승인). OCR 없음.

원리(유형 ID):
- CLIENT-WORDING: 분석 결과(사유)는 그대로 두고 보고서를 낼 때만 backend/data/report_client.yaml 로 문장 단위 결정론 변환을 한다 —
  도구 조작 안내 문장은 지우거나 '추가 확인이 필요합니다'로, 내부 표현('검수 기준'·'체크하는 줄'·'검수자가 … 표시')은 바꾸고,
  지시 문체('삭제합니다'·'…하세요')는 권고 문체로, 출처는 문서명과 쪽수를 남기고 '인쇄'만 뺀다.
- CLIENT-TRACE: 제출용 문장마다 내부 사유의 몇 번째 문장에서 왔는지 남긴다(거꾸로 찾기).
- CLIENT-MEANING: 문장 삭제가 의미를 잘라 먹지 않는다 — 모든 미흡·위반·확인필요 사유 문구(설정 순회)에서 첫 문장(결론)은 남고,
  원 사유의 등급 표현(위반·미흡·확인필요)은 제출용에도 남는다.
- 내부용(audience=internal, 기본)은 지금과 같다(반례). 제출용 CSV 는 내부 열(자동화 수준·매핑 버전·검수 판정·메모·카탈로그 전체 근거)을 숨긴다.
"""
from __future__ import annotations

import pytest

from app import config
from app.services import report
from test_reason_wording import NOT_ISSUE_KEYS, _reasons


@pytest.mark.parametrize("original,expected", [
    ("체크박스의 선택 상태를 픽셀로 판정할 수 없습니다. 상태를 직접 지정해 주세요.", "체크박스의 선택 상태를 픽셀로 판정할 수 없습니다."),
    ("강조 대상 영역을 찾지 못했습니다. 슬롯을 수동으로 지정한 뒤 다시 점검하세요.", "강조 대상 영역을 찾지 못했습니다."),
    ("상세 내용이 별도 화면('>'·'보기')에 있는 것으로 보입니다. 상세 화면 캡처를 함께 올려 점검하세요.", "상세 내용이 별도 화면('>'·'보기')에 있는 것으로 보입니다. 상세 화면의 추가 확인이 필요합니다."),
])
def test_CLIENT_WORDING_tool_instructions(original, expected):
    assert report.client_text(original) == expected


@pytest.mark.parametrize("original,expected", [
    ("동의 화면에 적힌 대로 발송된다고 가정합니다(검수 기준).", "동의 화면에 적힌 대로 발송된다고 가정합니다(점검 기준)."),
    ("체크하는 줄·제목에 '광고'가 없습니다.", "동의 문구·제목에 '광고'가 없습니다."),
    ("동의 체크박스가 선택된 상태입니다. 검수자가 최초 진입 상태로 표시함(조작 전 화면).", "동의 체크박스가 선택된 상태입니다. 최초 진입 화면으로 확인됨(조작 전 화면)."),
])
def test_CLIENT_WORDING_internal_expressions(original, expected):
    assert report.client_text(original) == expected


@pytest.mark.parametrize("original,expected", [
    ("동의를 받지 않으므로 동의 거부권 문구는 삭제합니다.", "동의를 받지 않으므로 동의 거부권 문구는 삭제를 권고합니다."),
    ("법령상 근거가 따로 있는지 확인하세요.", "법령상 근거가 따로 있는지 확인이 필요합니다."),
    ("유형이 미상이라 이 판정은 확인필요로 둡니다.", "유형이 미상이라 이 판정은 확인필요로 판정합니다."),
])
def test_CLIENT_WORDING_recommendation_tone(original, expected):
    assert report.client_text(original) == expected


@pytest.mark.parametrize("original,expected", [
    ("표시해야 합니다(불법스팸 방지 안내서 제8차 인쇄 15쪽).", "표시해야 합니다(「불법 스팸 방지를 위한 정보통신망법 안내서」(제8차) 15쪽)."),
    ("광고성 정보입니다(불법스팸 방지 안내서 제8차 인쇄 13·73쪽, KISA 참고이미지 (4)).", "광고성 정보입니다(「불법 스팸 방지를 위한 정보통신망법 안내서」(제8차) 13·73쪽, KISA 참고이미지 (4))."),
    ("복잡한 절차(모든 매체, 안내서 인쇄 21쪽).", "복잡한 절차(모든 매체, 안내서 21쪽)."),
])
def test_CLIENT_WORDING_source_pages(original, expected):
    assert report.client_text(original) == expected


def test_CLIENT_TRACE_sentence_sources():
    original = "강조 대상 영역을 찾지 못했습니다. 슬롯을 수동으로 지정한 뒤 다시 점검하세요. 보유기간은 중요한 내용입니다(검수 기준)."
    assert report.client_sentences(original) == [("강조 대상 영역을 찾지 못했습니다.", 1), ("보유기간은 중요한 내용입니다(점검 기준).", 3)]
    # 괄호 안의 마침표에서는 나누지 않는다
    assert [n for _, n in report.client_sentences("가입이 제한됩니다(예: 회원가입. 구매). 확인이 필요합니다.")] == [1, 2]


def test_CLIENT_MEANING_conclusions_survive():
    grades = ("위반", "미흡", "확인필요")
    for rule, cfg in sorted(config.patterns()["rule_checks"].items()):
        for path, status, text in _reasons(cfg):
            if status not in ("violation", "deficient", "needs_review") or "{" in text:
                continue
            converted = report.client_sentences(text)
            assert converted and converted[0][1] == 1, (rule, path, text)
            for grade in grades:
                if grade in text:
                    assert grade in report.client_text(text), (rule, path, text)


def test_CLIENT_internal_audience_unchanged_and_columns():
    text = "상세 화면 캡처를 함께 올려 점검하세요(검수 기준)."
    assert report.convert_text(text, "internal") == text
    hidden = {"자동화 수준", "ISMS-P 매핑 버전", "검수 판정", "검수 메모", "법적 근거(카탈로그 전체·내부용)"}
    columns = report.csv_columns("client")
    assert not hidden & set(columns) and "참조(내부 사유 문장)" in columns
    assert report.csv_columns("internal") == report.CSV_COLUMNS


def test_CLIENT_report_endpoint():
    import csv
    import io

    from fastapi.testclient import TestClient

    from app import main
    from app.services import ocr_provider
    from screens import standard_screen
    from test_api_e2e import ScreenOcr, analyse

    provider = ScreenOcr()
    ocr_provider.set_provider(provider)
    try:
        with TestClient(main.app, raise_server_exceptions=False) as client:
            _, analysis_id = analyse(client, provider, [standard_screen()])
            base = f"/api/v1/analyses/{analysis_id}/report"
            internal = client.get(base, params={"format": "csv"})
            client_csv = client.get(base, params={"format": "csv", "audience": "client"})
            assert internal.status_code == 200 and client_csv.status_code == 200
            head_internal = next(csv.reader(io.StringIO(internal.content.decode("utf-8-sig"))))
            head_client = next(csv.reader(io.StringIO(client_csv.content.decode("utf-8-sig"))))
            assert head_internal == report.CSV_COLUMNS and head_client == report.csv_columns("client")
            html = client.get(base, params={"audience": "client"}).text
            assert "검수 판정</td>" not in html and "카탈로그 전체·내부용" not in html and "data-reason-sentences=" in html
            assert "검수 판정</td>" in client.get(base).text  # 내부용은 그대로
            assert client.get(base, params={"audience": "staff"}).status_code == 422
    finally:
        ocr_provider.set_provider(None)
