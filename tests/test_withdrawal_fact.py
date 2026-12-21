"""철회의 결과만 적은 문장은 수신거부·철회 방법이 아니다(유형 ID UNSUB-FACT, 2026-12-21 세트 5 후속 4단계 B2 — s5_16 C5-05).

원리: C5-05 는 '방법'이 화면에 있는지를 본다(R2-c 기준 2). '동의를 철회하시면 …이 중단됩니다'처럼 철회를 조건으로 그 결과만 말하는 절은 방법이 아니다 —
방법 없음(기본 확인필요)이다. 같은 줄에 경로·전화번호 같은 방법이 있으면 그대로 방법으로 본다.
전송 매체 표기(MEDIA-CASE): 'push'·'앱푸쉬'처럼 대소문자·표기가 달라도 같은 매체다(s5_08 C5-03).
"""
from __future__ import annotations

import pytest

from app.services import accuracy, rule_engine
from app.services.textnorm import phrase
from test_rule_and_html import make_block

BASE = ["[선택] 광고성 정보 수신 동의", "문자로 신상품 광고를 보내드립니다.", "보유 기간: 회원 탈퇴 시까지", "동의를 거부할 권리가 있으며, 거부하셔도 쇼핑은 이용하실 수 있습니다."]


def finding(line, rule_id="C5-05"):
    view = make_block([*BASE, line], checked=False)
    return next(f for f in rule_engine.evaluate([view]) if f["rule_id"] == rule_id and f["consent_block_id"] == view.id)


@pytest.mark.parametrize("line", ["광고 수신 동의를 철회하시면 할인 소식 발송이 중단됩니다.", "수신 동의 철회 시 문자 발송 목적의 이용을 멈춥니다.", "수신동의를 철회한 경우 해당 정보는 더 이상 쓰지 않습니다."])
def test_UNSUB_FACT_result_only_is_not_a_method(line):
    found = finding(line)
    assert found["status"] == "needs_review" and accuracy.is_default_review(found), (found["status"], found["reason"])


@pytest.mark.parametrize("line", ["무료 수신거부 080-555-0177", "수신 동의 철회 방법: 문자 하단의 링크를 눌러 주세요.", "고객센터(02-555-0188)에서 언제든 수신 동의를 철회하실 수 있습니다.",
                                  "수신 동의를 철회하시려면 문자 하단의 수신거부 링크를 눌러 주세요."])
def test_UNSUB_FACT_counterexample_methods(line):
    assert finding(line)["status"] == "conforming", finding(line)["reason"]


@pytest.mark.parametrize("text", ["SMS, Push", "문자/push", "앱푸쉬", "앱 PUSH", "앱 푸시"])
def test_MEDIA_CASE_push_spellings(text):
    assert phrase("media_push").search(text.replace(" ", ""))


def test_MEDIA_CASE_two_media_in_one_consent_is_reviewed():
    view = make_block(["[선택] 광고성 정보 수신 동의(문자, push)", "신상품 광고를 보내드립니다.", "보유 기간: 회원 탈퇴 시까지"], checked=False)
    found = next(f for f in rule_engine.evaluate([view]) if f["rule_id"] == "C5-03" and f["consent_block_id"] == view.id)
    assert found["status"] == "needs_review", found["reason"]
