"""제출용 보고서에서 미점검·대응없음 목록을 범위 문장 한 줄로 대신한다(실사용 점검 2차 의견 5, 2026-12-01 사용자 승인). OCR 없음.

원리(유형 ID CLIENT-SCOPE-LIST): 제출용에는 '도구가 점검하지 않는 ISMS-P 확인사항' 목록과 'ISMS-P 대응 항목 없음' 목록을 싣지 않고 범위 문장 한 줄
("본 점검은 화면 캡처로 확인할 수 있는 항목에 한정되며, ISMS-P 3장 세부점검항목 중 N개는 점검 범위에 포함되지 않습니다.")로 대신한다.
2026-12-06: 끝에 "실제 처리가 화면과 같은지는 점검 범위에 포함되지 않습니다."를 덧붙인다(외부 감사 처리안 04 7절). N 은 매핑에서 계산한다(점검하지 않는 확인사항 수). 내부용은 목록을 유지한다(반례).
"""
from __future__ import annotations

import pytest

from app.services import report
from report_screens import reports


@pytest.mark.parametrize("screen", ["standard", "list", "two_consents"])
def test_CLIENT_SCOPE_LIST_lists_replaced_by_one_sentence(screen):
    data = reports(screen)
    count = len(report.unchecked_items())
    sentence = f"본 점검은 화면 캡처로 확인할 수 있는 항목에 한정되며, ISMS-P 3장 세부점검항목 중 {count}개는 점검 범위에 포함되지 않습니다. 실제 처리가 화면과 같은지는 점검 범위에 포함되지 않습니다."
    client = data["client_html"]
    assert sentence in client and report.UNCHECKED_TITLE not in client and report.UNMAPPED_TITLE not in client
    kinds = [row[0] for row in data["client_csv"] if row]
    assert "미점검" not in kinds and "대응없음" not in kinds and any(sentence in " ".join(row) for row in data["client_csv"])
    internal = data["internal_html"]
    assert report.UNCHECKED_TITLE in internal and report.UNMAPPED_TITLE in internal and sentence not in internal
    assert "미점검" in [row[0] for row in data["internal_csv"] if row]
