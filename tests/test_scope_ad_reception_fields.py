"""광고 수신만 받는 동의의 고지 칸은 '점검 안 함'이다(유형 ID SCOPE-AD-FIELDS, 2026-12-27 사용자 지시 시범 적용 C-1).

원리: 광고성 정보 수신만 받는 동의(정보통신망법 제50조)는 개인정보 처리 목적·항목·보유기간을 알리는 동의가 아니다. 칸이 하나도 없다는 CMN-03-01 확인필요를 화면과 보고서에서
'점검 안 함'으로 보인다. 저장된 상태와 사유 코드는 그대로다.
반례: 목적·항목·보유기간 칸이 하나라도 있는 수신 동의, 마케팅 활용(처리)을 함께 받는 동의, 거래 알림 동의, 동의가 아닌 안내문은 지금처럼 본다.
"""
from __future__ import annotations

import pytest

from app.services import review_scope
from pilot_screens import analyse, draw, finding, units

KIND = "not_this_consent"
REFUSAL = "동의를 거부할 수 있으며, 거부하시면 소식을 받아보실 수 없습니다."


def judged(lines, tmp_path, monkeypatch, rule="CMN-03-01", box="unchecked"):
    result = analyse(draw([(lines[0], {"box": box} if box else {}), *lines[1:]]), tmp_path, monkeypatch)
    view, = units(result)
    return finding(result, view, rule)


@pytest.mark.parametrize("lines", [
    ["[선택] 광고성 정보 수신 동의", "문자와 이메일로 새 강연 소식을 보내 드립니다.", REFUSAL],
    ["[선택] 야간 광고성 정보 수신 동의 (21시 ~ 익일 8시)", "앱 푸시로 심야 특강 할인 소식을 보내 드립니다.", REFUSAL],
    ["(선택) 이벤트·혜택 광고 문자 수신 동의", "수신 거부: 고객센터 080-555-0100(무료)", REFUSAL],
], ids=["plain", "night", "event"])
def test_SCOPE_AD_FIELDS_reception_only_is_not_checked(lines, tmp_path, monkeypatch):
    found = judged(lines, tmp_path, monkeypatch)
    assert (found["status"], found["reason_codes"]) == ("needs_review", ["slots_unseen"])   # 저장되는 상태와 사유 코드는 그대로다
    assert review_scope.not_checked(found) == KIND and not review_scope.unknown_causes(found) and review_scope.look_at(found) == []


@pytest.mark.parametrize("lines, box", [
    (["[선택] 광고성 정보 수신 동의", "이용 목적: 일정에 따라 필요한 정보 안내", REFUSAL], "unchecked"),
    (["[선택] 광고성 정보 수신 동의", "보유 기간: 회사 정책에 따라 보관", REFUSAL], "unchecked"),
    (["[선택] 개인정보 마케팅 활용 및 광고성 정보 수신 동의", "문자로 새 강연 소식을 보내 드립니다.", REFUSAL], "unchecked"),
    (["[선택] 강연 만족도 조사 정보 수집·이용 동의", "조사 결과는 강연 개선에 씁니다.", REFUSAL], "unchecked"),
    (["광고성 정보 수신동의 처리결과 안내", "2026년 12월 1일 광고성 정보 수신에 동의하셨습니다.", "전송자: 늘봄문화재단"], None),
], ids=["purpose", "retention", "with_processing", "processing", "notice"])
def test_SCOPE_AD_FIELDS_counterexamples_stay_open(lines, box, tmp_path, monkeypatch):
    found = judged(lines, tmp_path, monkeypatch, box=box)
    assert review_scope.not_checked(found) is None and "reception_fields" not in found.get("review_causes", []), (found["status"], found["reason_codes"], found.get("review_causes"))
