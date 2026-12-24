"""국외 이전에서 개인정보를 받는 자는 '이전받는 자'다(OVERSEAS-TRANSFEREE, 2026-12-24 사용자 지시 A-1, 법 제28조의8제2항제3호·제4호). OCR 없음.

원리:
- 양식: 국외 이전 동의문은 '이전받는 자'·'이전받는 자의 이용 목적'으로 적는다. '제공받는 자'로 적으면 다시 점검할 때 제3자 제공이 함께 묶인 동의로 읽혔다.
- 점검: '이전받는 자' 라벨만으로 제3자 제공으로 보지 않는다. 제3자 제공은 '제공받는 자' 같은 제공 칸이나 제3자 제공 문구로 본다.
문구는 감사 재현 화면·회귀 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from html_maker import maker  # noqa: F401 (fixture)
from table_screens import consent_table
from test_api_e2e import client, ocr  # noqa: F401 (fixture)
from test_html_round_trip import redraw
from test_processing_denial import screen
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

MOVED = ("이전되는 개인정보 항목: 이름, 주소", "이전되는 국가: 독일", "이전 일시 및 방법: 주문 시 네트워크 전송")
KEEP = "이전받는 자의 보유 및 이용 기간: 작품 배송 완료일로부터 1개월"
REFUSE = "국외 이전을 거부하실 수 있으며(고객센터로 요청), 거부 시 해외 작품 배송을 이용할 수 없습니다."
RECEIVER = "이전받는 자: Garam Art GmbH(help@example.de)"
PURPOSE = "이전받는 자의 이용 목적: 해외 작품 배송"
# 제3자 제공이라는 말이 본문에 있어도 이 동의가 받는 것은 국외 이전 하나다
OTHER_MATTER = ["이전받는 자가 정보를 제3자에게 다시 제공하려면 별도로 동의를 받아야 합니다.", "국내 배송 업체에 대한 제3자 제공 동의는 따로 받습니다.", "제3자 제공 현황은 처리방침에서 확인할 수 있습니다."]


def areas_of(result) -> set[str]:
    return {area for view in result["blocks"] if not view.skip_code for area in view.areas}


@pytest.mark.parametrize("mark", ["[필수]", "[선택]"])
@pytest.mark.parametrize("sentence", OTHER_MATTER)
def test_OVERSEAS_TRANSFEREE_label_is_not_a_provision_cell(sentence, mark, analyse):  # noqa: F811
    status, reason = found(analyse(screen(f"{mark} 개인정보 국외 이전 동의", *MOVED, RECEIVER, PURPOSE, KEEP, REFUSE, sentence)), "CMN-05-03")
    assert status == "conforming", reason


TABLES = {
    "row-header": [["이전받는 자", "이전받는 자의 이용 목적", "이전되는 항목", "보유 기간"], ["Garam Art GmbH", "해외 작품 배송", "이름, 주소", "배송 완료일로부터 1개월"]],
    "split-header": [["이전받는\n자", "이전받는 자의\n이용 목적", "이전되는\n항목", "보유 기간"], ["Garam Art GmbH", "해외 작품 배송", "이름, 주소", "배송 완료일로부터 1개월"]],
    "company": [["이전받는 회사", "이용 목적", "이전되는 항목", "보유 기간"], ["Garam Art GmbH", "해외 작품 배송", "이름, 주소", "배송 완료일로부터 1개월"]],
}


@pytest.mark.parametrize("name", sorted(TABLES))
def test_OVERSEAS_TRANSFEREE_label_alone_is_not_third_party(name, analyse):  # noqa: F811
    result = analyse(consent_table("[선택] 해외 전시 작품 배송 정보 이전 동의", (40, 300, 560, 800, 1100), TABLES[name], ["동의를 거부하실 수 있으며, 거부 시 해외 배송을 이용할 수 없습니다."]))
    assert "third_party" not in areas_of(result)


def test_OVERSEAS_TRANSFEREE_line_label_alone_is_not_third_party(analyse):  # noqa: F811
    assert "third_party" not in areas_of(analyse(screen("[선택] 작품 배송 정보 이전 동의", "이전받는 자: 가람미술 주식회사", PURPOSE, "이전 항목: 이름, 주소", "보유 기간: 배송 완료일로부터 1개월")))


PROVISION = {
    "recipient-label": ("[선택] 작품 배송 정보 동의", ["제공받는 자: 가람미술 주식회사", "제공 목적: 작품 배송", "제공 항목: 이름, 주소", "제공받는 자의 보유 기간: 배송 완료일로부터 1개월"]),
    "both-labels": ("[선택] 개인정보 국외 이전 동의", [*MOVED, RECEIVER, PURPOSE, KEEP, "제공받는 자: 가람미술 주식회사", "제공 목적: 국내 배송"]),
    "recipient-only-overseas": ("[선택] 개인정보 국외 이전 동의", [*MOVED, "제공받는 자: Garam Art GmbH(help@example.de)", "제공받는 자의 이용 목적: 해외 작품 배송", KEEP]),
}


@pytest.mark.parametrize("name", sorted(PROVISION))
def test_OVERSEAS_TRANSFEREE_provision_labels_still_mean_third_party(name, analyse):  # noqa: F811
    title, lines = PROVISION[name]
    assert "third_party" in areas_of(analyse(screen(title, *lines)))


# ----- 양식 -------------------------------------------------------------------------------------
@pytest.mark.parametrize("mark", ["[필수]", "[선택]"])
def test_OVERSEAS_TRANSFEREE_form_labels(mark, maker):  # noqa: F811
    maker.start(screen(f"{mark} 개인정보 국외 이전 동의", *MOVED, RECEIVER, PURPOSE, KEEP, REFUSE))
    document = maker.make()
    assert document.cells["이전받는 자"].startswith("Garam Art GmbH") and "해외 작품 배송" in document.cells["이전받는 자의 이용 목적"]
    assert "제공받는" not in document.body
    labels = {field["key"]: field["label"] for field in maker.plan()["fields"]}
    assert labels["recipient"] == "이전받는 자" and labels["provision_purpose"] == "이전받는 자의 이용 목적"


def test_OVERSEAS_TRANSFEREE_form_placeholders(maker):  # noqa: F811
    maker.start(screen("[선택] 개인정보 국외 이전 동의", *MOVED, KEEP, REFUSE))
    document = maker.make()
    assert "[입력 필요: 이전받는 자]" in document.body and "[입력 필요: 이전받는 자의 이용 목적]" in document.body


def test_OVERSEAS_TRANSFEREE_provision_form_keeps_its_labels(maker):  # noqa: F811
    maker.start(screen("[선택] 개인정보 제3자 제공 동의", "제공받는 자: 주식회사 가람미술(02-000-0000)", "제공 목적: 작품 배송", "제공 항목: 이름, 주소", "제공받는 자의 보유 기간: 배송 완료일로부터 1개월", "동의를 거부하실 수 있습니다. 거부하시면 작품 배송을 받으실 수 없습니다."))
    cells = maker.make().cells
    assert "제공받는 자" in cells and "제공받는 자의 이용 목적" in cells and not any("이전받는" in label for label in cells)


@pytest.mark.parametrize("mark", ["[필수]", "[선택]"])
def test_OVERSEAS_TRANSFEREE_round_trip_has_no_bundle(mark, maker):  # noqa: F811
    maker.start(screen(f"{mark} 개인정보 국외 이전 동의", *MOVED, RECEIVER, PURPOSE, KEEP, REFUSE))
    maker.start(redraw(maker.make().html))
    assert "deficient" not in maker.findings("CMN-05-03") and "deficient" not in maker.findings("CMN-04-01")
