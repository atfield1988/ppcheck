"""양호 HTML: 사용자가 비우거나 고친 값(HTML-USER-INPUT, 2026-12-24 사용자 지시 묶음 4-1, 외부 감사 검증 IA-56·58). OCR 없음.

원리: 요청에 그 칸이 있으면 빈 값도 사용자의 뜻이다. 비운 칸은 [입력 필요] 로 남고 화면의 문구가 되살아나지 않는다. 고친 거부권 문장 뒤에 화면의 불이익 문장을 붙이지 않는다.
칸을 보내지 않으면 지금처럼 화면에서 읽은 값을 쓴다. 보낸 값이 화면에서 읽은 값과 같으면 읽은 값으로 보고 확인 표시를 단다.
"""
from __future__ import annotations

import pytest

from html_maker import consent, maker  # noqa: F401 (fixture)
from test_api_e2e import client, ocr  # noqa: F401 (fixture)

SURVEY = ("[선택] 공방 체험 의견 정보 수집·이용 동의", "수집 목적: 체험 만족도 조사", "수집 항목: 닉네임, 연령대", "보유 기간: 조사 종료일로부터 2개월",
          "동의를 거부하실 수 있습니다.", "거부하시면 체험 의견 조사 참여가 제한됩니다.")
SHARE = ("[선택] 개인정보 제3자 제공 동의", "제공받는 자: 주식회사 나래공예(02-000-0000)", "제공 목적: 공예 재료 견본 배송", "제공 항목: 이름, 주소", "제공받는 자의 보유 기간: 견본 배송 완료일로부터 1개월",
         "귀하는 제공에 대한 동의를 거부할 권리가 있습니다.", "동의하지 않으시면 재료 견본을 받으실 수 없습니다.")
JOIN = ("[선택] 정기 간행물 구독자 의견 정보 수집·이용 동의", "수집 목적: 독자 설문 조사", "수집 항목: 이름, 직업", "보유 기간: 설문 종료일로부터 3개월",
        "이용자는 동의를 거부할 권리가 있으나, 거부 시 설문 참여가 제한됩니다.")
SCREENS = {"survey": SURVEY, "share": SHARE, "one-sentence": JOIN}


@pytest.mark.parametrize("name,key,original", [("survey", "items", "닉네임, 연령대"), ("survey", "purpose", "체험 만족도 조사"), ("survey", "retention_period", "조사 종료일로부터 2개월"),
                                               ("share", "recipient", "나래공예"), ("share", "provision_purpose", "견본 배송"), ("one-sentence", "items", "이름, 직업")])
def test_HTML_USER_INPUT_cleared_value_stays_cleared(name, key, original, maker):  # noqa: F811
    maker.start(consent(*SCREENS[name]))
    assert original in maker.make().body
    document = maker.make_from_form({key: ""})
    label = next(field["label"] for field in maker.plan()["fields"] if field["key"] == key)
    assert f"[입력 필요: {label}]" in document.cells[label] and original not in document.cells[label], document.cells
    assert key in maker.made["placeholders"]


@pytest.mark.parametrize("name,screen_words", [("survey", "체험 의견 조사 참여가 제한됩니다"), ("share", "재료 견본을 받으실 수 없습니다"), ("one-sentence", "설문 참여가 제한됩니다")])
@pytest.mark.parametrize("edited", ["동의를 거부하셔도 불이익이 없습니다.", "동의하지 않을 권리가 있으며 상담 창구에서 안내합니다."])
def test_HTML_USER_INPUT_edited_refusal_is_the_whole_refusal(name, screen_words, edited, maker):  # noqa: F811
    maker.start(consent(*SCREENS[name]))
    document = maker.make_from_form({"refusal_right": edited})
    assert edited in document.body and screen_words not in document.body, document.body


@pytest.mark.parametrize("name,screen_words", [("survey", "체험 의견 조사 참여가 제한됩니다"), ("share", "재료 견본을 받으실 수 없습니다"), ("one-sentence", "설문 참여가 제한됩니다")])
def test_HTML_USER_INPUT_cleared_refusal_does_not_return(name, screen_words, maker):  # noqa: F811
    maker.start(consent(*SCREENS[name]))
    document = maker.make_from_form({"refusal_right": ""})
    assert screen_words not in document.body and "[입력 필요: " in document.body and "refusal_right" in maker.made["placeholders"]


@pytest.mark.parametrize("name,words", [("survey", ["동의를 거부하실 수 있습니다", "체험 의견 조사 참여가 제한됩니다"]), ("share", ["거부할 권리가 있습니다", "재료 견본을 받으실 수 없습니다"]),
                                        ("one-sentence", ["거부할 권리가 있으나, 거부 시 설문 참여가 제한됩니다"])])
def test_HTML_USER_INPUT_form_shows_the_whole_refusal_and_keeps_it(name, words, maker):  # noqa: F811
    """입력칸에 보이는 거부권 문장이 문서에 나가는 문장과 같다. 그대로 보내거나 보내지 않으면 같은 문서다"""
    maker.start(consent(*SCREENS[name]))
    shown = next(field["value"] for field in maker.plan()["fields"] if field["key"] == "refusal_right")
    assert all(word in shown for word in words), shown
    assert maker.make_from_form().html == maker.make().html and all(word in maker.make().body for word in words)


def test_HTML_USER_INPUT_new_value_is_used_without_a_mark(maker):  # noqa: F811
    maker.start(consent("[선택] 공방 체험 의견 정보 수집·이용 동의", "수집 목적: 체험만족도조사분석및응답통계작성", *SURVEY[2:]))
    assert "띄어쓰기 확인" in maker.make().box
    document = maker.make_from_form({"purpose": "체험 만족도 조사 분석"})
    assert document.cells["수집·이용 목적"] == "체험 만족도 조사 분석" and "띄어쓰기 확인" not in document.box


@pytest.mark.parametrize("changed", [lambda value: value, lambda value: f"  {value} ", lambda value: value.replace(", ", ",")])
def test_HTML_USER_INPUT_unchanged_value_keeps_its_mark(changed, maker):  # noqa: F811
    """화면에서 만들 때는 읽은 값을 그대로 보낸다(IA-58)"""
    lines = ("[선택] 공방 체험 의견 정보 수집·이용 동의", "수집 목적: 체험만족도조사분석및응답통계작성, 답례품 발송", *SURVEY[2:])
    maker.start(consent(*lines))
    value = next(field["value"] for field in maker.plan()["fields"] if field["key"] == "purpose")
    assert "띄어쓰기 확인" in maker.make_from_form({"purpose": changed(value)}).box
