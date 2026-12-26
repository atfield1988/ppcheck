"""양호 HTML: 양식과 맞지 않는 목적, 빠진 거부권(2026-12-24 사용자 지시 묶음 4-2, 왕복 시험에서 찾음). OCR 없음.

- HTML-FORM-PURPOSE: 화면에 필수·선택 표시가 없는 동의를 '필수' 양식으로 만들면 그 문서가 홍보 목적을 필수 동의로 받게 되고, 선택 양식이라도 홍보와 다른 목적을 한 칸에
  적으면 묶은 동의가 된다. 그 목적은 채우지 않고 [입력 필요] 로 두며 원래 문구와 이유를 '검토 사항'에 보인다.
- HTML-REFUSAL-MISSING: 화면에 불이익 문장만 있고 거부권 문장이 없으면 문서에도 거부권이 빠졌다는 [입력 필요] 를 둔다.
"""
from __future__ import annotations

import pytest

from html_maker import consent, maker  # noqa: F401 (fixture)
from test_api_e2e import client, ocr  # noqa: F401 (fixture)

REFUSAL = ("동의를 거부하실 수 있습니다.", "거부하시면 해당 안내를 받으실 수 없습니다.")


def provision(purpose, mark=""):
    return consent(f"{mark}개인정보 제3자 제공 동의", "제공받는 자: 주식회사 도담가마(02-000-0000)", f"제공 목적: {purpose}", "제공 항목: 이름, 주소", "제공받는 자의 보유 기간: 배송 완료일로부터 1개월", *REFUSAL)


def sensitive(purpose, mark=""):
    return consent(f"{mark}민감정보 수집·이용 동의", f"수집 목적: {purpose}", "수집 항목: 장애등급", "보유 기간: 강습 종료일로부터 1개월", *REFUSAL)


def overseas(purpose, mark=""):
    return consent(f"{mark}개인정보 국외 이전 동의", "이전 항목: 이름, 이메일", "이전되는 국가: 독일", "이전 일시 및 방법: 신청할 때 네트워크로 전송", "이전받는 자: Sample Kiln GmbH (kiln@example.com)",
                   f"이전받는 자의 이용 목적: {purpose}", "이전받는 자의 보유 기간: 강습 종료일로부터 1개월", *REFUSAL)


def collection(purpose, mark=""):
    return consent(f"{mark}도자기 교실 행사 정보 수집·이용 동의", f"수집 목적: {purpose}", "수집 항목: 이름, 연락처", "보유 기간: 행사 종료일로부터 1개월", *REFUSAL)


@pytest.mark.parametrize("draw,purpose,case_id", [(provision, "신상품 판매 권유", "B-2"), (sensitive, "보조기구 할인 광고 발송", "B-1"), (overseas, "가을 신상품 홍보", "B-3")])
@pytest.mark.parametrize("form", [True, False])
def test_HTML_FORM_PURPOSE_marketing_is_not_written_into_a_mandatory_form(draw, purpose, case_id, form, maker):  # noqa: F811
    maker.start(draw(purpose))
    document = maker.make_from_form() if form else maker.make()
    assert maker.made["case_id"] == case_id
    assert purpose not in document.body and purpose in document.box and "선택 동의로" in document.box, document.cells


@pytest.mark.parametrize("draw,purpose", [(provision, "신상품 판매 권유"), (sensitive, "보조기구 할인 광고 발송"), (overseas, "가을 신상품 홍보")])
def test_HTML_FORM_PURPOSE_optional_form_keeps_the_marketing_purpose(draw, purpose, maker):  # noqa: F811
    maker.start(draw(purpose, "[선택] "))
    document = maker.make()
    assert maker.made["case_id"].startswith("C") and purpose in document.body and purpose not in document.box, (maker.made["case_id"], document.box)


@pytest.mark.parametrize("draw,purpose", [(provision, "완성 작품 배송"), (sensitive, "강습 자리 배정"), (overseas, "강습 신청 자료 보관")])
def test_HTML_FORM_PURPOSE_other_purposes_stay_in_the_mandatory_form(draw, purpose, maker):  # noqa: F811
    maker.start(draw(purpose))
    document = maker.make()
    assert maker.made["case_id"].startswith("B") and purpose in document.body and "선택 동의로" not in document.box, (maker.made["case_id"], document.cells, document.box)


def test_HTML_FORM_PURPOSE_typed_by_the_user_is_kept_with_a_mark(maker):  # noqa: F811
    maker.start(provision("신상품 판매 권유"))
    document = maker.make_from_form({"provision_purpose": "신상품 판매 권유"})
    assert "신상품 판매 권유" in document.body and "직접 입력한 값" in document.box and "선택 동의로" in document.box
    document = maker.make_from_form({"provision_purpose": "완성 작품 배송"})
    assert "완성 작품 배송" in document.body and "선택 동의로" not in document.box


@pytest.mark.parametrize("purpose,mixed", [("경품 배송, 신상품 광고 발송", True), ("행사 만족도 조사 및 할인 광고 문자 발송", True), ("공방 서비스 개선, 신상품 홍보 문자 발송", True), ("신상품 광고 발송", False)])
def test_HTML_FORM_PURPOSE_mixed_marketing_is_not_written_into_an_optional_form(purpose, mixed, maker):  # noqa: F811
    maker.start(collection(purpose))
    document = maker.make(target_case_id="C-5")
    assert (purpose in document.body) != mixed and (purpose in document.box) == mixed, (document.cells, document.box)


@pytest.mark.parametrize("line", ["거부 시 행사 안내를 받으실 수 없습니다.", "동의하지 않으시면 행사 안내가 제한됩니다.", "미동의 시 행사 안내 문자를 받으실 수 없습니다."])
def test_HTML_REFUSAL_MISSING_is_shown_before_the_disadvantage(line, maker):  # noqa: F811
    maker.start(consent("[선택] 도자기 교실 행사 정보 수집·이용 동의", "수집 목적: 행사 일정 안내", "수집 항목: 이름, 연락처", "보유 기간: 행사 종료일로부터 1개월", line))
    assert "[입력 필요: 동의 거부권]" in maker.make().body
    document = maker.make_from_form()
    assert "[입력 필요: 동의 거부권]" in document.body and "refusal_right" in maker.made["placeholders"], document.body
    document = maker.make_from_form({"refusal_right": line})
    assert line in document.body and "[입력 필요: 동의 거부권]" not in document.body   # 사용자가 고친 글에는 붙이지 않는다


@pytest.mark.parametrize("mark, form, missing", [("[선택]", "C-1", False), ("[필수]", "B-1", True)])
def test_HTML_REFUSAL_MISSING_refusal_case_is_the_notice_of_an_optional_consent(mark, form, missing, maker):  # noqa: F811
    """선택 동의의 '거부하셔도 불이익은 없습니다'는 거부권 고지를 겸한다(REFUSAL-CASE-STATED, 2026-12-27 사용자 결정). 필수 동의는 그대로다."""
    line = "거부하셔도 불이익은 없습니다."
    maker.start(consent(f"{mark} 도자기 교실 행사 정보 수집·이용 동의", "수집 목적: 행사 일정 안내", "수집 항목: 이름, 연락처", "보유 기간: 행사 종료일로부터 1개월", line))
    body = maker.make(target_case_id=form).body
    assert line in body and ("[입력 필요: 동의 거부권]" in body) == missing, body


def test_HTML_REFUSAL_MISSING_not_added_when_the_right_is_stated(maker):  # noqa: F811
    maker.start(collection("행사 일정 안내", "[선택] "))
    assert "[입력 필요: 동의 거부권]" not in maker.make().body
    maker.start(consent("[선택] 도자기 교실 행사 정보 수집·이용 동의", "수집 목적: 행사 일정 안내", "수집 항목: 이름, 연락처", "보유 기간: 행사 종료일로부터 1개월", "동의를 거부하실 수 있으나, 거부 시 행사 안내를 받으실 수 없습니다."))
    assert "[입력 필요: 동의 거부권]" not in maker.make().body
