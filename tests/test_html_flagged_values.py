"""양호 HTML: 판정에 쓰인 값(2026-12-24 사용자 지시 묶음 4-2·4-3, 외부 감사 검증 IA-57·58). OCR 없음.

- HTML-FLAGGED-VALUE: 위반·미흡으로 지적된 값은 문서에 그대로 채우지 않고 [입력 필요] 로 둔다. 원래 문구와 사유는 '검토 사항' 상자에 보인다. 대체 문구를 지어내지 않는다.
  사용자가 직접 적은 값은 그대로 두되 지적된 문구와 같으면 확인 표시를 단다. 양식이 해결하는 지적(강조, 체크박스 상태, 라벨 등)은 값의 문제가 아니라 값을 비우지 않는다.
- HTML-REVIEW-REASON: 확인필요인 값과 OCR 신뢰도가 낮은 값은 채우고 '검토 사항'에 사유를 보인다.
"""
from __future__ import annotations

import re

import pytest
from sqlalchemy import select

from app import config
from app.database import SessionLocal
from app.models import domain
from app.services import html_review, rule_engine
from html_maker import consent, maker  # noqa: F401 (fixture)
from test_api_e2e import client, ocr  # noqa: F401 (fixture)

GOOD = {"title": "[선택] 도자기 교실 후기 정보 수집·이용 동의", "purpose": "후기 공모전 심사", "items": "이름, 작품 사진", "retention": "공모전 종료일로부터 1개월",
        "refusal": "동의를 거부하실 수 있습니다.", "disadvantage": "거부하시면 후기 공모전에 참여하실 수 없습니다."}


def screen(**changes):
    v = {**GOOD, **changes}
    return consent(v["title"], f"수집 목적: {v['purpose']}", f"수집 항목: {v['items']}", f"보유 기간: {v['retention']}", v["refusal"], v["disadvantage"])


def provision(recipient="주식회사 도담가마(02-000-0000)", retention="작품 배송 완료일로부터 1개월", disadvantage="거부하시면 작품 배송을 받으실 수 없습니다."):
    return consent("[선택] 개인정보 제3자 제공 동의", f"제공받는 자: {recipient}", "제공 목적: 완성 작품 배송", "제공 항목: 이름, 주소", f"제공받는 자의 보유 기간: {retention}",
                   "동의를 거부하실 수 있습니다.", disadvantage)


LABELS = {"purpose": "수집·이용 목적", "items": "개인정보 항목", "retention_period": "보유 및 이용 기간", "recipient": "제공받는 자"}
FLAGGED = {
    "recipient-list": (provision(recipient="제휴 업체 등"), "recipient", "제휴 업체 등", "C3-02"),
    "recipient-kind": (provision(recipient="당사 협력사 및 계열사"), "recipient", "당사 협력사 및 계열사", "C3-02"),
    "items-etc": (screen(items="이름, 작품 사진 등"), "items", "이름, 작품 사진 등", "CMN-03-01"),
    "items-unnamed": (screen(items="이름, 심사에 필요한 정보"), "items", "이름, 심사에 필요한 정보", "CMN-03-01"),
    "items-sensitive": (screen(items="이름, 장애등급"), "items", "이름, 장애등급", "CMN-05-03"),
    "purpose-vague": (screen(purpose="서비스 제공 등"), "purpose", "서비스 제공 등", "CMN-03-01"),
    "retention-forever": (screen(retention="영구 보관"), "retention_period", "영구 보관", "CMN-03-01"),
    "purpose-marketing": (screen(title="[필수] 도자기 교실 수강 정보 수집·이용 동의", purpose="수강 만족도 조사, 신상품 홍보 문자 발송"), "purpose", "신상품 홍보 문자 발송", "C5-08"),
}


@pytest.mark.parametrize("name", sorted(FLAGGED))
@pytest.mark.parametrize("form", [True, False])
def test_HTML_FLAGGED_VALUE_is_left_open_with_its_reason_in_the_box(name, form, maker):  # noqa: F811
    image, key, words, rule = FLAGGED[name]
    maker.start(image)
    assert maker.findings(rule)[0] in ("violation", "deficient")
    document = maker.make_from_form() if form else maker.make()
    label = LABELS[key]
    cell = next(value for name_, value in document.cells.items() if label in name_)
    assert words not in document.body and cell.startswith("[입력 필요: "), cell
    assert f"'{words}'" in document.box or words in document.box
    assert rule in document.box and ("미흡" in document.box or "위반" in document.box), document.box


@pytest.mark.parametrize("name", sorted(FLAGGED))
def test_HTML_FLAGGED_VALUE_leaves_the_other_values(name, maker):  # noqa: F811
    image, key, words, _ = FLAGGED[name]
    maker.start(image)
    document = maker.make()
    kept = {"items": "이름, 작품 사진", "purpose": "후기 공모전 심사", "retention_period": "공모전 종료일로부터 1개월"} if "recipient" not in name else {"retention_period": "작품 배송 완료일로부터 1개월", "items": "이름, 주소"}
    if name == "purpose-marketing":
        kept.pop("purpose")
    for other, value in kept.items():
        if other != key:
            assert any(value == cell or cell.startswith(value) for cell in document.cells.values()), (other, document.cells)


REFUSALS = {
    "violation": (provision(disadvantage="동의하지 않으시면 회원가입이 불가합니다."), "회원가입이 불가합니다", "C3-03"),
    "violation-collect": (screen(disadvantage="미동의 시 회원 등록이 되지 않습니다."), "회원 등록이 되지 않습니다", "C1-02"),
    "deficient": (screen(disadvantage="동의하지 않으시면 구매가 제한됩니다."), "구매가 제한됩니다", "C1-02"),
}


@pytest.mark.parametrize("name", sorted(REFUSALS))
@pytest.mark.parametrize("form", [True, False])
def test_HTML_FLAGGED_VALUE_disadvantage_only(name, form, maker):  # noqa: F811
    """불이익 문장만 지적됐으면 거부권 문장은 남기고 불이익만 비운다. 본래 서비스를 이용할 수 있다는 말도 지어내지 않는다"""
    image, words, rule = REFUSALS[name]
    maker.start(image)
    document = maker.make_from_form() if form else maker.make()
    assert words not in document.body and "동의를 거부하실 수 있습니다." in document.body and "[입력 필요: 거부 시 불이익]" in document.body, document.body
    assert words in document.box and rule in document.box and "기본 서비스는 이용할 수 있습니다" not in document.body


def test_HTML_FLAGGED_VALUE_one_sentence_refusal(maker):  # noqa: F811
    """거부권과 불이익이 한 문장이면 문장 전체를 비운다"""
    maker.start(screen(refusal="동의를 거부하실 수 있으나, 거부 시 회원가입이 불가합니다.", disadvantage="문의는 공방 안내소로 해 주세요."))
    document = maker.make()
    assert "회원가입이 불가" not in document.body and "[입력 필요: 동의 거부권 및 거부 시 불이익]" in document.body and "회원가입이 불가" in document.box


@pytest.mark.parametrize("retention,kept,asked", [("3년", "3년 [입력 필요: ", "기산점"), ("관세법에 따라 2년 보관", "관세법에 따라 2년 보관 [입력 필요: ", "기산점"), ("관계 법령에 따른 보존기간", "[입력 필요: ", "보존 기간")])
def test_HTML_FLAGGED_VALUE_retention_keeps_the_completion_form(retention, kept, asked, maker):  # noqa: F811
    """보유기간은 빠진 요소를 [입력 필요] 로 밝히는 기존 보완(의견 7, 2026-11-27 결정)을 쓰고, 원래 문구와 사유를 상자에 보인다"""
    maker.start(screen(retention=retention))
    document = maker.make_from_form()
    cell = document.cells["보유 및 이용 기간"]
    assert cell.startswith(kept) and asked in cell and f"'{retention}'" in document.box and "CMN-03-01" in document.box, (cell, document.box)


@pytest.mark.parametrize("name", ["recipient-list", "items-etc", "purpose-vague", "items-sensitive"])
def test_HTML_FLAGGED_VALUE_typed_by_the_user_is_kept(name, maker):  # noqa: F811
    """직접 적은 값은 유지한다. 지적된 문구와 같으면 확인 표시, 다르면 표시 없음"""
    image, key, words, rule = FLAGGED[name]
    maker.start(image)
    same = maker.make_from_form({key: f" {words}"})
    assert any(words in cell and "[확인 " in cell for cell in same.cells.values()), same.cells
    assert "지적된 문구와 같습니다" in same.box and rule in same.box
    other = maker.make_from_form({key: "직접 확인해 적은 값"})
    assert "직접 확인해 적은 값" in other.cells.values() and rule not in other.box, other.box


@pytest.mark.parametrize("name", ["recipient-list", "items-etc", "retention-forever"])
def test_HTML_FLAGGED_VALUE_in_the_form(name, maker):  # noqa: F811
    """입력칸은 비워 두고 원래 문구와 사유를 함께 준다"""
    image, key, words, rule = FLAGGED[name]
    maker.start(image)
    field = next(field for field in maker.plan()["fields"] if field["key"] == key)
    assert field["value"] == "" and field["detected_value"] == words and field["review"]["original"] == words and field["review"]["status"] == "deficient"
    assert [reason["rule_id"] for reason in field["review"]["reasons"]] == [rule] and field["review"]["reasons"][0]["reason"]
    assert all(other["review"] is None for other in maker.plan()["fields"] if other["key"] not in (key, "recipient_contact", "refusal_right"))


FORMAT = {
    "not-emphasized": (screen(), "CMN-04-01", "공모전 종료일로부터 1개월"),
    "retention-label": (consent("[선택] 개인정보 제3자 제공 동의", "제공받는 자: 주식회사 도담가마(02-000-0000)", "제공 목적: 완성 작품 배송", "제공 항목: 이름, 주소", "보유 기간: 작품 배송 완료일로부터 1개월", GOOD["refusal"], "거부하시면 작품 배송을 받으실 수 없습니다."),
                        "C3-01", "작품 배송 완료일로부터 1개월"),
    "no-control": (consent(GOOD["title"], "수집 목적: 후기 공모전 심사", "수집 항목: 이름, 작품 사진", "보유 기간: 공모전 종료일로부터 1개월", GOOD["refusal"], GOOD["disadvantage"], "가입하기를 누르시면 동의한 것으로 봅니다.", control=False), "CMN-05-01", "이름, 작품 사진"),
}


@pytest.mark.parametrize("name", sorted(FORMAT))
def test_HTML_FLAGGED_VALUE_counterexample_the_form_solves_it(name, maker):  # noqa: F811
    image, rule, value = FORMAT[name]
    maker.start(image)
    assert set(maker.findings(rule)) & {"violation", "deficient"}, maker.findings(rule)
    document = maker.make()
    assert any(cell.startswith(value) for cell in document.cells.values()) and rule not in document.box, (document.cells, document.box)


# ----- HTML-REVIEW-REASON -------------------------------------------------------------------------
REVIEW = {
    "retention": (screen(retention="목적 달성 후 1년"), "목적 달성 후 1년", "CMN-03-01"),
    "retention-none": (screen(retention="회사 정책에 따라 보관"), "회사 정책에 따라 보관", "CMN-03-01"),
    "recipient-contact": (provision(recipient="주식회사 도담가마"), "주식회사 도담가마", "C3-02"),
    "disadvantage": (screen(disadvantage="거부하시면 해당 서비스 이용이 불가합니다."), "해당 서비스 이용이 불가합니다", "C1-02"),
}


@pytest.mark.parametrize("name", sorted(REVIEW))
@pytest.mark.parametrize("form", [True, False])
def test_HTML_REVIEW_REASON_needs_review_value_is_filled_and_explained(name, form, maker):  # noqa: F811
    image, words, rule = REVIEW[name]
    maker.start(image)
    assert "needs_review" in maker.findings(rule)
    document = maker.make_from_form() if form else maker.make()
    assert words in document.body and "확인필요" in document.box and rule in document.box and "[확인 " in document.body, document.box


@pytest.mark.parametrize("form", [True, False])
def test_HTML_REVIEW_REASON_low_confidence(form, maker):  # noqa: F811
    maker.start(screen(), confidence=0.41)
    document = maker.make_from_form() if form else maker.make()
    assert "이름, 작품 사진" in document.body and document.box.count("OCR 신뢰도") >= 3 and "원문과 대조" in document.box


def test_HTML_REVIEW_REASON_counterexample_nothing_to_check(maker):  # noqa: F811
    """기본 확인필요(문제 문구가 없으나 운영 확인이 필요하다는 것)는 값의 문제가 아니다"""
    maker.start(screen())
    assert maker.make().box == "" and maker.make_from_form().box == ""


def test_HTML_REVIEW_REASON_goes_away_when_the_value_is_changed(maker):  # noqa: F811
    maker.start(REVIEW["retention"][0])
    assert "CMN-03-01" not in maker.make_from_form({"retention_period": "공모전 종료일로부터 1년"}).box


# ----- 유형을 바꾸는 문서 ----------------------------------------------------------------------------
@pytest.mark.parametrize("purpose,flagged", [("수강 신청 접수 및 수강료 결제", False), ("수강 문의에 대한 답변 및 고객 만족도 조사", True)])
def test_HTML_FLAGGED_VALUE_notice_document(purpose, flagged, maker):  # noqa: F811
    """안내문으로 바꾸면 해결되는 목적은 채운다. 동의가 필요한 회사 주도 처리가 섞인 목적은 안내문으로도 해결되지 않아 비운다"""
    maker.start(consent("[필수] 도자기 교실 수강 정보 수집·이용 동의", f"수집 목적: {purpose}", "수집 항목: 이름, 연락처", "보유 기간: 수강 종료일로부터 1개월"))
    assert "deficient" in maker.findings("CMN-01-01")
    document = maker.make()
    assert maker.made["template"] == "type_a_notice.html" and (purpose in document.body) != flagged and (purpose in document.box) == flagged


def test_HTML_FLAGGED_VALUE_notice_purpose_in_a_consent_document(maker):  # noqa: F811
    """안내문 대상인데 사용자가 동의문을 고르면 그 목적은 해결되지 않은 지적이다"""
    maker.start(consent("[필수] 도자기 교실 수강 정보 수집·이용 동의", "수집 목적: 수강 신청 접수 및 수강료 결제", "수집 항목: 이름, 연락처", "보유 기간: 수강 종료일로부터 1개월"))
    document = maker.make(target_case_id="B-1")
    assert "수강 신청 접수" not in document.body and "수강 신청 접수" in document.box and "CMN-01-01" in document.box


@pytest.mark.parametrize("purpose,flagged", [("신상품 홍보 문자 발송", False), ("신상품 할인 광고성 정보 발송", False), ("수강 만족도 조사, 신상품 홍보 문자 발송", True)])
def test_HTML_FLAGGED_VALUE_mandatory_marketing(purpose, flagged, maker):  # noqa: F811
    """필수 동의 속 홍보는 선택 동의 양식으로 해결된다. 다른 목적과 한 칸에 섞인 홍보는 선택 동의로도 해결되지 않는다"""
    maker.start(screen(title="[필수] 도자기 교실 소식 정보 수집·이용 동의", purpose=purpose))
    assert "violation" in maker.findings("C5-08")
    document = maker.make()
    assert maker.made["case_id"] == "C-5" and (purpose in document.body) != flagged and (purpose in document.box) == flagged, document.cells


@pytest.mark.parametrize("purpose,flagged", [("신상품 할인 광고 문자 발송", False), ("수강 만족도 조사, 신상품 할인 광고 문자 발송", True)])
def test_HTML_FLAGGED_VALUE_mandatory_marketing_in_the_optional_form(purpose, flagged, maker):  # noqa: F811
    """마케팅 Case 로 읽히지 않은 필수 동의의 홍보 목적도 선택 동의 양식을 고르면 해결된다. 섞인 목적은 그대로 지적이다"""
    maker.start(screen(title="[필수] 도자기 교실 소식 정보 수집·이용 동의", purpose=purpose))
    assert "deficient" in maker.findings("CMN-05-03") and "violation" not in maker.findings("C5-08")
    assert purpose not in maker.make().body
    document = maker.make(target_case_id="C-5")
    assert (purpose in document.body) != flagged and (purpose in document.box) == flagged, document.cells


@pytest.mark.parametrize("line", ["동의하지 않으면 가입할 수 없습니다.", "미동의 시 회원 등록이 되지 않습니다.", "동의하셔야만 회원가입이 완료됩니다."])
def test_HTML_FLAGGED_VALUE_restriction_line_outside_the_slots(line, maker):  # noqa: F811
    """거부하면 본래 서비스를 막는다는 줄은 불이익 칸으로 읽히지 않았어도 원래 문구로 보이고, 지적되지 않은 거부권 문장은 남는다"""
    maker.start(screen(disadvantage=line))
    assert "violation" in maker.findings("C1-02")
    document = maker.make()
    assert line not in document.body and line in document.box and "동의를 거부하실 수 있습니다. [입력 필요: 거부 시 불이익]" in document.body, document.body


@pytest.mark.parametrize("purpose", ["독자 의견 조사", "공방 이용 통계 작성"])
def test_HTML_REVIEW_REASON_required_consent_as_a_notice(purpose, maker):  # noqa: F811
    """'필수 동의'를 안내문으로 만들면 그 목적을 동의 없이 처리할 수 있는지가 남은 확인 사항이다"""
    maker.start(screen(title="[필수] 도자기 교실 이용 정보 수집·이용 동의", purpose=purpose))
    assert maker.findings("CMN-01-01") == ["needs_review"]
    document = maker.make()
    assert maker.made["template"] == "type_a_notice.html" and purpose in document.body and "확인필요(CMN-01-01)" in document.box, document.box


# ----- 판정과 값을 잇는 규칙 -------------------------------------------------------------------------
def reason_codes():
    """점검이 낼 수 있는 사유 코드: 점검 종류, 코드에 적힌 것, 패턴 파일에 적힌 것"""
    source = (config.BACKEND_DIR / "app/services/rule_engine.py").read_text(encoding="utf-8")
    found = {*rule_engine.CHECKS, *re.findall(r'code="([a-z_]+)"', source)}

    def walk(node):
        if isinstance(node, dict):
            found.update([node["code"]] if isinstance(node.get("code"), str) else [])
            node = list(node.values())
        for item in node if isinstance(node, list) else []:
            walk(item)

    walk(list(config.patterns()["rule_checks"].values()))
    return found


def test_HTML_FLAGGED_VALUE_every_reason_code_has_a_treatment():
    """새 점검을 만들면 그 지적이 어느 값의 문제인지(또는 양식이 해결하는지) 정해야 한다. 정하지 않은 지적은 문서에서 조용히 사라진다"""
    known = html_review.SOLVED | html_review.SOLVED_BY_SPLIT | html_review.DEFAULT_CODES | set(html_review.CODE_SLOTS) | html_review.BY_PLACE
    assert reason_codes() - known == set()


def test_HTML_FLAGGED_VALUE_saved_finding_is_the_basis(maker):  # noqa: F811
    """다른 버전으로 분석해 다시 계산한 판정이 저장된 것과 다르면 저장된 사유와 근거 자리를 쓴다"""
    maker.start(screen())
    items = next(region["id"] for region in maker.client.get(f"{maker.base}/regions", params={"limit": 500}).json()["data"] if "작품 사진" in (region["text"] or ""))
    with SessionLocal() as session:
        row = session.scalar(select(domain.Finding).where(domain.Finding.analysis_id == maker.base.rsplit("/", 1)[1], domain.Finding.rule_id == "CMN-03-01"))
        assert row.status == "conforming"
        row.status = "deficient"
        row.data = {**row.data, "status": "deficient", "reason": "옛 버전의 사유", "reason_codes": ["forbid"], "evidence": [{"kind": "region", "region_id": items}]}
        session.commit()
    document = maker.make()
    assert document.cells["개인정보 항목"].startswith("[입력 필요: ") and "미흡(CMN-03-01): 옛 버전의 사유" in document.box, document.box
