"""보고서의 법령·안내서 명칭 표기를 내부용과 제출용에서 같게 한다(실사용 점검 2차 의견 9, 2026-12-01 사용자 승인). OCR 없음.

원리(유형 ID SOURCE-NAMES): 사유·질의의 안내서 약칭('통합 안내서 2025.7.', 'ISMS-P 인증기준 안내서', '불법스팸 방지 안내서 제8차', '스팸 안내서')은
보고서를 낼 때 정식 명칭(「개인정보 처리 통합 안내서」(2025.7.), 「ISMS-P 인증기준 안내서」, 「불법 스팸 방지를 위한 정보통신망법 안내서」(제8차))으로
내부용·제출용 모두 바꾼다(backend/data/report_client.yaml names, 분석 결과는 그대로). 쪽수 표기('인쇄')는 제출용만 뺀다.
이미 정식 명칭이면 겹쳐 바꾸지 않는다(반례).
"""
from __future__ import annotations

import pytest

from app.services import report

CASES = [
    ("근거가 필요합니다(통합 안내서 2025.7. 64쪽).", "근거가 필요합니다(「개인정보 처리 통합 안내서」(2025.7.) 64쪽).", "근거가 필요합니다(「개인정보 처리 통합 안내서」(2025.7.) 64쪽)."),
    ("결함사례입니다(ISMS-P 인증기준 안내서 3.1.7 결함사례 1).", "결함사례입니다(「ISMS-P 인증기준 안내서」 3.1.7 결함사례 1).", "결함사례입니다(「ISMS-P 인증기준 안내서」 3.1.7 결함사례 1)."),
    ("표시해야 합니다(불법스팸 방지 안내서 제8차 인쇄 15쪽).", "표시해야 합니다(「불법 스팸 방지를 위한 정보통신망법 안내서」(제8차) 인쇄 15쪽).",
     "표시해야 합니다(「불법 스팸 방지를 위한 정보통신망법 안내서」(제8차) 15쪽)."),
    ("업체명도 됩니다(스팸 안내서 21쪽).", "업체명도 됩니다(「불법 스팸 방지를 위한 정보통신망법 안내서」(제8차) 21쪽).", "업체명도 됩니다(「불법 스팸 방지를 위한 정보통신망법 안내서」(제8차) 21쪽)."),
]


@pytest.mark.parametrize("original,internal,client", CASES)
def test_SOURCE_NAMES_same_in_both_audiences(original, internal, client):
    assert report.convert_text(original, "internal") == internal
    assert report.convert_text(original, "client") == client


@pytest.mark.parametrize("text", ["개인정보보호위원회 「개인정보 처리 통합 안내서」(2025.7.)의 고지 양식", "「ISMS-P 인증기준 안내서」 3.3.4"])
def test_SOURCE_NAMES_official_names_untouched(text):
    assert report.convert_text(text, "internal") == text and report.convert_text(text, "client") == text
