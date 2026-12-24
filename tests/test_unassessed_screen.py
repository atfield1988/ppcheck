"""점검하지 않은 화면을 '완료·검토함'으로 내보내지 않는다(2026-12-23 사용자 결정 Q4 뒷부분, 외부 감사 검증 IA-54·55·29). OCR 없음.

원리(유형 ID UNASSESSED-SCREEN): 판정이 없는 것은 적합이 아니다.
- 평가한 블록이 0개면 상태는 확인필요이고 안내 '점검한 동의 없음'이 붙는다. 보고서에는 '검토하여 작성'도 '위반·미흡으로 판정된 사항이 없습니다'도
  나오지 않고 이 화면을 점검하지 못했다고 적는다.
- 여러 장 중 한 장이라도 글자가 0줄이거나, 제외된 블록에 개인정보 고지 칸이 있으면 안내에 그 장이 나온다.
- 검수 기록이 0건이면 어떤 경우에도 '컨설턴트가 검토하여 작성'을 쓰지 않는다.
- 안내와 상태는 result_hash 에 들어가지 않는다.

화면은 묶음 2(잘못 뺀 동의) 뒤에도 계속 빠져야 하는 것만 쓴다: 이용약관, 연령 확인, 전체 동의, 동의와 관계없는 화면, 글자 없는 화면.
"""
from __future__ import annotations

import pytest

from app.services import pipeline, report
from screens import Screen, standard_screen
from test_api_e2e import analyse, client, ocr  # noqa: F401  (fixture)

REVIEWED = "검토하여 작성"
NO_ISSUES = "위반·미흡으로 판정된 사항이 없습니다"


def blank_screen(shade: int = 200, height: int = 700) -> Screen:
    """글자 없는 장(사진·그림만 있는 화면)."""
    s = Screen(height=height)
    s.draw.rectangle([80, 90, 820, height - 80], fill=(shade, shade - 30, shade - 70))
    s.draw.ellipse([260, 200, 520, 460], fill=(90, 120, shade))
    return s


def terms_screen() -> Screen:
    s = Screen()
    s.labelled_checkbox("unchecked", "[필수] 서비스 이용약관 동의")
    s.text("제1조 (목적) 이 약관은 도서 대여 서비스의 이용 조건을 정합니다.")
    s.text("제2조 (이용 시간) 대여 시간은 매장 운영 시간을 따릅니다.")
    return s


def age_screen() -> Screen:
    s = Screen()
    s.labelled_checkbox("unchecked", "약관 전체 동의")
    s.separator()
    s.labelled_checkbox("unchecked", "[필수] 만 14세 이상입니다")
    return s


def unrelated_screen() -> Screen:
    s = Screen()
    s.text("주문 내역", size=30, bold=True)
    s.text("상품을 준비하고 있습니다")
    return s


UNASSESSED = {"terms": terms_screen, "age_and_master": age_screen, "unrelated": unrelated_screen, "blank": blank_screen}


def fetch(client, analysis_id):
    base = f"/api/v1/analyses/{analysis_id}"
    return {"analysis": client.get(base).json(), "internal": client.get(f"{base}/report").text, "client": client.get(f"{base}/report", params={"audience": "client"}).text,
            "client_csv": client.get(f"{base}/report", params={"audience": "client", "format": "csv"}).content.decode("utf-8-sig"),
            "blocks": client.get(f"{base}/consent-blocks").json()}


def codes(analysis, code):
    return [notice for notice in analysis["notices"] if notice["code"] == code]


@pytest.mark.parametrize("name", list(UNASSESSED))
def test_UNASSESSED_SCREEN_is_not_reported_as_done(client, ocr, name):
    _, analysis_id = analyse(client, ocr, [UNASSESSED[name]()])
    data = fetch(client, analysis_id)
    assert all(block["is_master"] or block["document_type"] not in ("안내·고지", "필수 동의", "선택 동의") for block in data["blocks"])   # 전제: 평가한 블록 0개
    assert data["analysis"]["status"] == "needs_review"
    notice = codes(data["analysis"], "no_assessed_block")
    assert len(notice) == 1 and notice[0]["page_index"] is None and "점검한 동의 없음" in notice[0]["message"]
    for text in (data["internal"], data["client"], data["client_csv"]):
        assert REVIEWED not in text and NO_ISSUES not in text
        assert "점검한 동의 없음" in text
    assert "이 화면을 점검하지 못했습니다" in data["client"] and "이 화면을 점검하지 못했습니다" in data["client_csv"]


@pytest.mark.parametrize("order, blank_at", [((0, 1), 1), ((1, 0), 0), ((0, 1, 2), 1)])
@pytest.mark.parametrize("stitch", [True, False])
def test_UNASSESSED_PAGE_without_text_is_named(client, ocr, order, blank_at, stitch):
    """여러 장 중 글자 0줄인 장의 번호가 안내에 나온다(첫 장·가운데 장·끝 장, 이어 붙임 여부와 관계없이)."""
    pool = [standard_screen(), blank_screen(), standard_screen(purpose="고객 만족도 조사")]
    _, analysis_id = analyse(client, ocr, [pool[index] for index in order], stitch_images=stitch)
    analysis = client.get(f"/api/v1/analyses/{analysis_id}").json()
    notice = codes(analysis, "page_without_text")
    assert [item["page_index"] for item in notice] == [blank_at]
    assert notice[0]["asset_id"] == analysis["pages"][blank_at]["asset_id"]
    assert not codes(analysis, "no_assessed_block")   # 다른 장은 평가했다


def test_UNASSESSED_PAGE_is_named_in_reports(client, ocr):
    _, analysis_id = analyse(client, ocr, [terms_screen(), blank_screen(), standard_screen()])
    data = fetch(client, analysis_id)
    for text in (data["internal"], data["client"], data["client_csv"]):
        assert "2장: 읽은 글자가 없" in text and "점검한 동의 없음" not in text


def review_all(analysis_id: str) -> None:
    """검수할 판정을 모두 '동의'로 기록한다(한 번에 저장)."""
    from uuid import uuid4

    from app.database import SessionLocal
    from app.models import domain as m
    with SessionLocal() as session:
        for finding in session.query(m.Finding).filter_by(analysis_id=analysis_id).all():
            data = finding.data
            session.add(m.Review(id=str(uuid4()), analysis_id=analysis_id, rule_id=data["rule_id"], consent_block_id=data["consent_block_id"], tool_status=data["status"], expected_status=None, note=""))
        session.commit()


@pytest.mark.parametrize("blank_at, count, stitch", [(1, 2, True), (0, 2, False), (2, 3, True)])
def test_UNASSESSED_PAGE_is_named_in_client_report_even_after_review(client, ocr, blank_at, count, stitch):
    """제출용(HTML·CSV)에는 일부 장을 읽지 못했다는 안내가 검수 전후·장 순서·이어 붙임과 관계없이 나온다(2026-12-24 사용자 지시)."""
    screens = [blank_screen(210) if index == blank_at else standard_screen(purpose=["도서 대여 예약", "고객 만족도 조사", "강좌 신청"][index]) for index in range(count)]
    _, analysis_id = analyse(client, ocr, screens, stitch_images=stitch)
    for reviewed in (False, True):
        if reviewed:
            review_all(analysis_id)
        data = fetch(client, analysis_id)
        assert (REVIEWED in data["client"]) == reviewed
        for text in (data["client"], data["client_csv"]):
            assert f"{blank_at + 1}장: 읽은 글자가 없" in text


def test_UNASSESSED_PAGE_single_blank_has_both_notices(client, ocr):
    _, analysis_id = analyse(client, ocr, [blank_screen(230)])
    analysis = client.get(f"/api/v1/analyses/{analysis_id}").json()
    assert [(item["code"], item["page_index"]) for item in analysis["notices"]] == [("page_without_text", 0), ("no_assessed_block", None)]


def region(identifier, text, page, y):
    return {"id": identifier, "asset_id": f"asset-{page}", "page_index": page, "kind": "text", "bbox": [40.0, y, 700.0, y + 28.0], "text": text, "confidence": 0.99,
            "visual_features": {}, "vy1": y + page * 1000, "vy2": y + 28.0 + page * 1000, "consent_block_id": "block-1", "corrected": False}


@pytest.mark.parametrize("lines", [["이용 목적: 도서 대여 예약", "이용 항목: 이름, 연락처"], ["보유 및 이용 기간: 회원 탈퇴 시까지"], ["제공받는 자: 주식회사 가나다서점"]])
@pytest.mark.parametrize("document_type", ["규칙 평가 제외", "이용약관(개인정보 동의 아님)", "master_toggle"])
def test_EXCLUDED_BLOCK_with_notice_fields_is_named(lines, document_type):
    """제외된 블록에 개인정보 고지 칸이 있으면 그 칸이 있는 장이 안내에 나온다."""
    pages = [{"asset_id": f"asset-{index}", "page_index": index, "width": 900, "height": 1000, "virtual_offset": index * 1000.0, "overlap": 0.0} for index in range(2)]
    regions = [{**region("r0", "안내 문구", 0, 40.0), "consent_block_id": None}, region("r1", "도서 대여 이용약관", 1, 40.0), *(region(f"r{index + 2}", text, 1, 100.0 + 50 * index) for index, text in enumerate(lines))]
    block = {"id": "block-1", "is_master": document_type == "master_toggle", "data": {"document_type": document_type, "region_ids": [item["id"] for item in regions[1:]]}}
    found = [item for item in pipeline.analysis_notices(pages, None, [block], regions) if item["code"] == "excluded_notice_fields"]
    assert [(item["page_index"], item["asset_id"]) for item in found] == [(1, "asset-1")]
    # 앞 블록에 합쳐 평가한 조각과 고지 칸이 없는 제외 블록은 안내하지 않는다
    merged = {**block, "is_master": False, "data": {**block["data"], "document_type": "조각(앞 블록에 합쳐 평가)"}}
    assert not [item for item in pipeline.analysis_notices(pages, None, [merged], regions) if item["code"] == "excluded_notice_fields"]
    assert not [item for item in pipeline.analysis_notices(pages, None, [block], regions[:2]) if item["code"] == "excluded_notice_fields"]


@pytest.mark.parametrize("pending", [0, 3])
@pytest.mark.parametrize("assessed", [0, 2])
def test_NO_REVIEW_never_claims_consultant_review(pending, assessed):
    """검수 기록 0건이면 검수 전 건수나 평가한 블록 수와 관계없이 '검토하여 작성'이 아니다."""
    assert REVIEWED not in report.client_scope({"pending": pending, "reviewed": 0}, assessed)


def test_REVIEWED_screen_keeps_existing_header_and_no_notice(client, ocr):
    """대조: 평가한 블록이 있고 모두 읽은 화면은 안내가 없고 머리말도 그대로다."""
    assert REVIEWED in report.client_scope({"pending": 0, "reviewed": 5}, 2)
    _, analysis_id = analyse(client, ocr, [standard_screen()])
    data = fetch(client, analysis_id)
    assert data["analysis"]["notices"] == [] and "이 화면을 점검하지 못했습니다" not in data["client"] and "컨설턴트 검토 전입니다" in data["client"]
