"""ENG-F02 좁힌 대안(유형 ID MEDIA-NONE-REASON, 2026-12-11 사용자 결정 ② — 2026-12-08 결정 ⑥ 수정).

원리: 화면에 전송매체 어휘가 하나도 없으면 C5-03(매체별 선택 권고)은 볼 대상이 없다. S2-04·S2-05 와 같은 좁힌 대안으로 **상태는 적합 그대로** 두고
사유만 사실대로 쓴다 — '매체 표시가 없어 매체별 선택 여부를 볼 수 없습니다(매체 누락은 C5-02가 지적).' 매체 누락 지적은 C5-02(확인필요)가 한다.
고치기 전에는 '화면에서 확인할 수 있는 요건을 충족합니다'(근거 없는 적합 문장)였다. 평가용 정답(mobile_beauty_trial_marketing_01 블록 1 C5-03 적합)은 그대로.
반례: 매체가 하나 이상 적혀 있으면 이 사유를 쓰지 않는다. 목록 항목은 지금처럼 list_item_pass(확인필요).
"""
from __future__ import annotations

import pytest

from test_consent_units import build, finding

REASON = "매체 표시가 없어 매체별 선택 여부를 볼 수 없습니다(매체 누락은 C5-02가 지적)"


@pytest.mark.parametrize("body", ["회원님께 신상품 광고를 보내드립니다.", "할인 행사와 이벤트 광고성 정보를 보내드립니다.", "맞춤 혜택 광고를 받아보실 수 있습니다."])
def test_MEDIA_NONE_REASON_no_media_keeps_conforming_with_fact(body):
    view = build(["[선택] 광고성 정보 수신 동의", body, "보유 기간: 동의 철회 시까지", "광고성 정보 수신에 동의합니다"], [(3, [40.0], "checkbox")])
    result = finding(view, "C5-03")
    assert result["status"] == "conforming" and REASON in result["reason"] and result["reason_codes"] == ["media_none"], result
    assert "요건을 충족합니다" not in result["reason"]
    assert finding(view, "C5-02")["status"] == "needs_review"


@pytest.mark.parametrize("body", ["신상품 광고를 문자로 보내드립니다.", "할인 소식을 이메일로 보내드립니다.", "이벤트 알림을 앱 푸시로 보내드립니다."])
def test_MEDIA_NONE_REASON_counterexample_one_medium(body):
    view = build(["[선택] 광고성 정보 수신 동의", body, "보유 기간: 동의 철회 시까지", "광고성 정보 수신에 동의합니다"], [(3, [40.0], "checkbox")])
    assert REASON not in finding(view, "C5-03")["reason"]


def test_MEDIA_NONE_REASON_counterexample_list_item():
    view = build(["[선택] 광고성 정보 수신 동의 >", "혜택 소식을 보내드립니다."], [(0, [40.0], "checkbox")])
    assert view.has_detail_link and finding(view, "C5-03")["status"] == "needs_review"
