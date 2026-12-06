"""제출용 보고서(audience=client)의 머리 안내를 범위 문장 하나로 바꾼다(실사용 점검 2차 의견 4, 2026-12-01 사용자 승인). OCR 없음.

원리(유형 ID CLIENT-SCOPE-NOTE): 제출용에는 도구 내부 상태(카탈로그 '개발용 기준 초안', 분석 상태 '검수 필요', 매핑 검토 상태 '사용자 검토 완료(인증심사원
검토 전)', "판정은 검토자의 판단을 돕는 후보")를 싣지 않고 "본 결과는 자동 점검 도구의 결과를 컨설턴트가 검토하여 작성한 것으로, 화면 캡처로
확인할 수 있는 범위에 한정됩니다."만 싣는다(2026-12-06: 화면에 적힌 내용만 점검하고 실제 처리가 화면과 같은지는 점검하지 않는다는 문장으로 보완). 제출용 CSV 는 첫 행(안내)에 같은 문장을 둔다. 내부용은 그대로다(반례).
"""
from __future__ import annotations

import pytest

from report_screens import reports

SCOPE = ("본 결과는 자동 점검 도구의 결과를 컨설턴트가 검토하여 작성한 것으로, 화면 캡처에 적힌 내용만 점검했습니다. "
         "실제 개인정보 처리(수집·제공·위탁·광고 전송 등)가 화면에 적힌 내용과 같은지는 점검하지 않았으며, 이는 「현장 확인 항목」의 질의와 증빙으로 확인해야 합니다.")
# 2026-12-06 외부 감사 처리(AB-3 처리와 별도, 처리안 04 7절): 실제 처리가 화면과 같은지는 점검하지 않는다는 뜻을 분명히 한다.
INTERNAL_ONLY = ["판단을 돕는 후보", "검수 필요", "인증심사원", "사용자 검토", "개발용 기준 초안"]


@pytest.mark.parametrize("screen", ["standard", "survey", "list"])
def test_CLIENT_SCOPE_NOTE_replaces_internal_status(screen):
    data = reports(screen)
    client = data["client_html"]
    assert SCOPE in client
    assert not [word for word in INTERNAL_ONLY if word in client], [word for word in INTERNAL_ONLY if word in client]
    assert data["client_csv"][1][0] == "안내" and SCOPE in " ".join(data["client_csv"][1])
    # 내부용은 그대로(카탈로그·매핑 상태, 판단 후보 안내)
    internal = data["internal_html"]
    assert "판단을 돕는 후보" in internal and "인증심사원" in internal and SCOPE not in internal
    assert data["internal_csv"][1][0] != "안내" or SCOPE not in " ".join(data["internal_csv"][1])
