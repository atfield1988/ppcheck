"""여러 장을 이을 때의 이음매와 겹치지 않는 장(SEAM-LINE·PAGE-JOIN, 2026-12-24 사용자 지시 묶음 5-2, 외부 감사 검증 IA-32·IA-31). 실제 OCR 없음.

원리:
- SEAM-LINE: 겹치게 찍은 두 장에서 한 줄은 한 번만 남는다. 이음매에 걸려 한 장에서 잘린 줄은 온전히 찍힌 장의 것을 쓴다. 겹친 높이가 작아도(글 한 줄 안팎) 겹침을 안다.
- PAGE-JOIN: 겹치지 않는 다음 장은 앞 장에 이어진 화면인지 알 수 없다.
  · 다음 장이 자기 동의 제목이나 자기 이름이 있는 동의 수단으로 시작하면 별도 동의다. 앞 장의 동의에 붙이지 않는다.
  · 그렇지 않으면 이어 보되 '이어진 화면인지 확인' 안내를 낸다.
  · 어느 쪽이든 겹치지 않은 다른 장의 값으로만 누락이 채워진 적합은 확인필요다. 앞 장만으로도 적합이면 그대로다.
"""
from __future__ import annotations

import pytest

from app.services import layout_cluster as layout
from app.services import offline
from screens import Screen
from test_api_e2e import all_pages, analyse, client, ocr  # noqa: F401  (fixture)
from test_stitch_fixed_bars import WIDTH, ByImage, Page

REFUSAL = "동의를 거부하실 수 있으며, 거부하셔도 불이익이 없습니다."


def run(tmp_path, monkeypatch, pages) -> dict:
    paths = []
    for index, page in enumerate(pages):
        paths.append(tmp_path / f"page_{index}.png")
        page.image.save(paths[-1])
    monkeypatch.setattr(offline, "get_provider", lambda: ByImage(pages))
    return offline.analyse_files(paths)


def crop(content: Screen, top: int, bottom: int) -> Page:
    """본문의 [top, bottom)을 찍은 한 장. 끝에 걸린 줄은 보이는 부분만, 깨진 글자로 읽힌다(6px 미만으로 보이면 읽지 못한다)."""
    lines = []
    for text, (x1, y1, x2, y2) in content.lines:
        shown = min(y2, bottom) - max(y1, top)
        if shown >= 6:
            whole = shown >= y2 - y1
            lines.append((text if whole else "뎌" * max(2, len(text) // 2), (x1, max(y1, top) - top, x2, min(y2, bottom) - top)))
    return Page(content.image.crop((0, top, content.image.width, bottom)), lines)


def survey(height: int = 1500) -> Screen:
    """선택 동의 둘. 거부권 문장은 두 동의가 같다(같은 문장이 되풀이되는 화면에서도 겹친 자리를 바로 찾아야 한다)."""
    s = Screen(width=WIDTH, height=height)
    for title, rows in ((("[선택] 목공 수업 후기 정보 수집·이용 동의"), ("수집 목적: 후기 공모전 심사", "수집 항목: 이름, 작품 사진", "보유 기간: 공모전 종료일로부터 1개월")),
                        (("[선택] 목공 수업 설문 정보 수집·이용 동의"), ("수집 목적: 수업 만족도 조사", "수집 항목: 연령대", "보유 기간: 설문 응답일로부터 6개월"))):
        s.labelled_checkbox("unchecked", title)
        for row in rows:
            s.text(row)
        s.text(REFUSAL)
        s.separator()
    return s


def rows_of(result) -> tuple[list, list, list]:
    index = {f"b{view.index}": position for position, view in enumerate(result["blocks"])}
    return ([(view.header_text, view.type, view.primary_case) for view in result["blocks"]],
            sorted((index.get(f.get("consent_block_id"), -1), f["rule_id"], f["status"]) for f in result["findings"]),
            sorted(region["text"] for region in result["regions"] if region["kind"] == "text"))


# ----- SEAM-LINE ---------------------------------------------------------------------------------
@pytest.mark.parametrize("overlap", [44, 60, 90, 150, 260])
@pytest.mark.parametrize("cut", [212, 263, 300, 351, 402, 437])
def test_SEAM_LINE_two_pages_judge_like_one(tmp_path, monkeypatch, cut, overlap):
    content = survey()
    whole = run(tmp_path, monkeypatch, [Page(content.image, content.lines)])
    pages = [crop(content, 0, cut), crop(content, cut - overlap, content.image.height)]
    result = run(tmp_path, monkeypatch, pages)
    assert rows_of(result) == rows_of(whole)


def region(page: int, text: str, x1: float, y1: float, x2: float, y2: float, kind: str = "text", confidence: float = 0.9) -> dict:
    return {"asset_id": f"a{page}", "page_index": page, "kind": kind, "bbox": [x1, y1, x2, y2], "text": text, "confidence": confidence, "visual_features": {}}


SEAMS = {
    # 이름: (앞 장 줄, 뒷장 줄, 남는 줄) — 앞 장은 높이 600, 뒷장은 위 200px이 겹친다
    "upper_is_cut": ([region(0, "보유 기", 40, 588, 400, 600, confidence=0.99)], [region(1, "보유 기간: 1년", 40, 188, 400, 216, confidence=0.8)], ["보유 기간: 1년"]),
    "lower_is_cut": ([region(0, "보유 기간: 1년", 40, 390, 400, 418)], [region(1, "ㅂㅇ ㄱㅎ", 40, 0, 400, 18)], ["보유 기간: 1년"]),
    "both_whole": ([region(0, "보유 기간: 1년", 40, 570, 400, 597)], [region(1, "보유 기간: 1년", 40, 171, 400, 203)], ["보유 기간: 1년"]),
    "upper_cut_into_two": ([region(0, "보유", 40, 586, 100, 600), region(0, "기간", 110, 586, 170, 600)], [region(1, "보유 기간: 1년", 40, 186, 400, 214)], ["보유 기간: 1년"]),
    "lower_read_as_two": ([region(0, "보유 기간 1", 40, 586, 400, 600)], [region(1, "보유 기간", 40, 186, 160, 214), region(1, "1년", 180, 186, 230, 214)], ["1년", "보유 기간"]),
    "neighbours_stay": ([region(0, "수집 항목: 이름", 40, 560, 400, 588)], [region(1, "보유 기간: 1년", 40, 194, 400, 222)], ["보유 기간: 1년", "수집 항목: 이름"]),
    "same_row_other_cell": ([region(0, "보유 기간", 40, 572, 160, 598)], [region(1, "1년", 300, 174, 360, 203)], ["1년", "보유 기간"]),
}


@pytest.mark.parametrize("name", list(SEAMS))
def test_SEAM_LINE_is_kept_once(name):
    upper, lower, expected = SEAMS[name]
    pages = [[dict(item) for item in upper], [dict(item) for item in lower]]
    merged = layout.apply_virtual_coordinates(pages, [(0.0, 0.0), (400.0, 200.0)], [600.0, 900.0])
    assert sorted(item["text"] for item in merged) == expected


def test_SEAM_LINE_a_cut_checkbox_is_kept_once():
    pages = [[region(0, "", 40, 585, 70, 600, kind="control")], [region(1, "", 40, 185, 70, 215, kind="control"), region(1, "[선택] 소식 수신 동의", 80, 186, 400, 214)]]
    merged = layout.apply_virtual_coordinates(pages, [(0.0, 0.0), (400.0, 200.0)], [600.0, 900.0])
    assert [(item["kind"], item["page_index"]) for item in merged] == [("control", 1), ("text", 1)]


@pytest.mark.parametrize("overlap", [30, 44, 60, 90, 120])
def test_SEAM_LINE_a_short_overlap_is_found(overlap):
    image = survey().array()
    first, second = image[:437], image[437 - overlap:]
    assert layout.stitch_offsets([first, second])[1] == (437.0 - overlap, float(overlap))


def ruled(rows: int, height: int = 500) -> Screen:
    """글자 없는 빈 표: 세로선과 가로선만 있다."""
    s = Screen(width=WIDTH, height=height)
    for x in (40, 300, 860):
        s.draw.line([(x, 0), (x, height)], fill=(120, 120, 120), width=2)
    for y in range(0, height, height // rows):
        s.draw.line([(40, y), (860, y)], fill=(120, 120, 120), width=2)
    return s


@pytest.mark.parametrize("name, pages", [
    ("other_text", lambda: (survey().array()[:437], survey().array()[437:])),
    ("table_lines_only", lambda: (ruled(10).array(), ruled(10).array())),
    ("blank", lambda: (Screen(height=400).array(), Screen(height=400).array())),
    ("same_separator", lambda: (survey().array()[:352], survey().array()[340:])),
], ids=lambda value: value if isinstance(value, str) else "")
def test_SEAM_LINE_lines_and_blanks_are_not_an_overlap(name, pages):
    """표 선·구분선·빈 바탕이 같다는 것만으로는 겹침이 아니다(글자가 같아야 한다)."""
    first, second = pages()
    if name == "same_separator":   # 구분선 앞뒤만 겹친다
        first, second = first.copy(), second.copy()
        first[:, :] = 255
        second[:12, :] = 255
        first[-6:-4, 30:-30] = 170
        second[6:8, 30:-30] = 170
    assert layout.stitch_offsets([first, second])[1] == (float(first.shape[0]), 0.0)


# ----- PAGE-JOIN ---------------------------------------------------------------------------------
def consent_page(retention: bool = False, refusal: bool = False, control: bool = True, height: int = 420) -> Screen:
    """앞 장: 선택 동의. 보유기간·거부권은 빠져 있다(기본)."""
    s = Screen(width=WIDTH, height=height)
    if control:
        s.checkbox("unchecked")
    s.text("[선택] 도서 추천 정보 수집·이용 동의", x=86)
    s.text("수집 목적: 추천 도서 목록 작성")
    s.text("수집 항목: 이름, 관심 분야")
    if retention:
        s.text("보유 기간: 동의일로부터 1년")
    if refusal:
        s.text(REFUSAL)
    return s


def other_page(*lines, boxed: bool = False, size: int = 26, height: int = 460) -> Screen:
    s = Screen(width=WIDTH, height=height)
    for index, line in enumerate(lines):
        if index == 0 and boxed:
            s.labelled_checkbox("unchecked", line)
        else:
            s.text(line, size=size if index == 0 else 26)
    return s


def page(screen: Screen) -> Page:
    return Page(screen.image, screen.lines)


def of_first_block(result, rule: str) -> dict:
    first = next(view for view in result["blocks"] if view.header_text.startswith("[선택] 도서 추천"))
    return next(f for f in result["findings"] if f["rule_id"] == rule and f["consent_block_id"] == first.id)


FIELDS = ("보유 기간: 동의일로부터 1년", REFUSAL)
OWN_START = {
    "title": other_page("강연회 소식 수신을 위한 동의", *FIELDS),
    "title_large": other_page("독서 모임 개인정보 수집·이용 동의서", *FIELDS, size=36),
    "notice_title": other_page("택배 예약 개인정보 처리 안내", *FIELDS),
    "tagged": other_page("[선택] 강연회 참가 개인정보 수집·이용 동의", *FIELDS),
    "control": other_page("강연회 참가 개인정보 수집·이용에 동의합니다", *FIELDS, boxed=True),
    "control_title": other_page("강연회 소식 수신 동의", *FIELDS, boxed=True),
}


@pytest.mark.parametrize("name", list(OWN_START))
def test_PAGE_JOIN_a_page_with_its_own_title_is_another_consent(tmp_path, monkeypatch, name):
    alone = run(tmp_path, monkeypatch, [page(consent_page())])
    result = run(tmp_path, monkeypatch, [page(consent_page()), page(OWN_START[name])])
    finding = of_first_block(result, "C1-01")
    assert finding["status"] == "deficient" == of_first_block(alone, "C1-01")["status"], finding["reason"]
    assert "보유" in finding["reason"]
    first = next(view for view in result["blocks"] if view.header_text.startswith("[선택] 도서 추천"))
    assert {region["page_index"] for region in first.texts} == {0}
    assert [item.get("join") for item in result["pages"]] == [None, "separate"]


CONTINUED = {
    "field": other_page(*FIELDS),
    "plain_text": other_page("추천 목록은 담당 사서가 작성합니다.", *FIELDS),
    "field_heading": other_page("보유 및 이용 기간", "동의일로부터 1년", REFUSAL),
    "bare_control": other_page("동의합니다", *FIELDS, boxed=True),
    "above_control": other_page("위 내용에 동의합니다", *FIELDS, boxed=True),
}


@pytest.mark.parametrize("name", list(CONTINUED))
def test_PAGE_JOIN_values_only_on_an_unconnected_page_need_a_check(tmp_path, monkeypatch, name):
    result = run(tmp_path, monkeypatch, [page(consent_page()), page(CONTINUED[name])])
    finding = of_first_block(result, "C1-01")
    assert finding["status"] == "needs_review", (finding["status"], finding["reason"])
    assert "2번째 장" in finding["reason"] and any("이어진" in question for question in finding["audit_questions"])
    assert [item.get("join") for item in result["pages"]] == [None, "continued"]


def test_PAGE_JOIN_a_control_on_an_unconnected_page_needs_a_check(tmp_path, monkeypatch):
    pages = [page(consent_page(retention=True, refusal=True, control=False)), page(other_page("위 내용에 동의합니다", boxed=True))]
    result = run(tmp_path, monkeypatch, pages)
    assert of_first_block(result, "CMN-05-01")["status"] == "needs_review"
    assert of_first_block(result, "C1-01")["status"] == "conforming"


@pytest.mark.parametrize("name", ["field", "plain_text", "bare_control"])
def test_PAGE_JOIN_what_the_first_page_already_shows_stays(tmp_path, monkeypatch, name):
    first = consent_page(retention=True, refusal=True)
    result = run(tmp_path, monkeypatch, [page(first), page(CONTINUED[name])])
    assert of_first_block(result, "C1-01")["status"] == "conforming"


def test_PAGE_JOIN_overlapping_pages_are_one_screen(tmp_path, monkeypatch):
    content = consent_page(retention=True, refusal=True, height=460)
    result = run(tmp_path, monkeypatch, [crop(content, 0, 230), crop(content, 130, 460)])
    assert of_first_block(result, "C1-01")["status"] == "conforming"
    assert all("join" not in item for item in result["pages"])


def test_PAGE_JOIN_common_refusal_on_another_page_needs_a_check(tmp_path, monkeypatch):
    """문서 아래의 공통 거부권 문구가 겹치지 않은 다른 장에만 있으면 앞 동의의 거부권은 확인필요다."""
    second = other_page("[선택] 강연회 참가 정보 수집·이용 동의", "수집 목적: 강연회 좌석 배정", "수집 항목: 이름", "보유 기간: 강연회 종료일로부터 1개월", "각 동의를 거부하실 수 있으며, 거부하셔도 불이익이 없습니다.", boxed=True)
    result = run(tmp_path, monkeypatch, [page(consent_page(retention=True)), page(second)])
    assert of_first_block(result, "C1-01")["status"] == "needs_review", of_first_block(result, "C1-01")["reason"]


def test_PAGE_JOIN_a_table_cell_is_not_a_title(tmp_path, monkeypatch):
    """표 중간에서 잘린 다음 장: 첫 줄이 '[필수] …' 항목 칸이어도 새 동의가 아니다."""
    s = Screen(width=WIDTH, height=360)
    s.text("수집 항목", advance=False)
    s.text("[필수] 이름, 관심 분야", x=300)
    s.text("보유 기간", advance=False)
    s.text("동의일로부터 1년", x=300)
    s.text(REFUSAL)
    result = run(tmp_path, monkeypatch, [page(consent_page()), page(s)])
    assert [item.get("join") for item in result["pages"]] == [None, "continued"]
    assert of_first_block(result, "C1-01")["status"] == "needs_review"


def test_PAGE_JOIN_three_pages(tmp_path, monkeypatch):
    """겹친 장은 한 화면, 겹치지 않은 장만 따로 본다."""
    content = consent_page(retention=True, height=460)
    pages = [crop(content, 0, 230), crop(content, 130, 460), page(other_page(REFUSAL))]
    result = run(tmp_path, monkeypatch, pages)
    assert [item.get("join") for item in result["pages"]] == [None, None, "continued"]
    finding = of_first_block(result, "C1-01")
    assert finding["status"] == "needs_review" and "3번째 장" in finding["reason"] and "2번째 장" not in finding["reason"]


def test_PAGE_JOIN_notice_and_rerun(client, ocr):
    _, analysis_id = analyse(client, ocr, [consent_page(), CONTINUED["field"]])
    base = f"/api/v1/analyses/{analysis_id}"
    analysis = client.get(base).json()
    notices = [item for item in analysis["notices"] if item["code"] == "page_join_unconfirmed"]
    assert [item["page_index"] for item in notices] == [1] and "이어진 화면인지 확인" in notices[0]["message"]
    assert [item.get("join") for item in analysis["pages"]] == [None, "continued"]
    before = {(f["rule_id"], f["consent_block_id"]): f["status"] for f in all_pages(client, f"{base}/findings")}
    assert before[("C1-01", client.get(f"{base}/consent-blocks").json()[0]["id"])] == "needs_review"
    target = next(item for item in all_pages(client, f"{base}/regions") if item["text"].startswith("수집 목적"))
    response = client.post(f"{base}/corrections", json={"region_id": target["id"], "patch": {"text": target["text"]}, "rerun_rules": True})
    assert response.status_code == 202, response.text
    assert {(f["rule_id"], f["consent_block_id"]): f["status"] for f in all_pages(client, f"{base}/findings")} == before   # 규칙만 다시 평가해도 같다


def test_PAGE_JOIN_no_notice_for_one_page_or_own_title(client, ocr):
    for screens in ([consent_page()], [consent_page(), OWN_START["tagged"]]):
        _, analysis_id = analyse(client, ocr, screens)
        assert not [item for item in client.get(f"/api/v1/analyses/{analysis_id}").json()["notices"] if item["code"] == "page_join_unconfirmed"]


def test_PAGE_JOIN_pages_not_stitched_are_separate(client, ocr):
    """이어 붙이지 않기로 한 분석(stitch_images=false)에서도 다른 장의 값으로 누락을 채우지 않는다."""
    _, analysis_id = analyse(client, ocr, [consent_page(), CONTINUED["field"]], stitch_images=False)
    base = f"/api/v1/analyses/{analysis_id}"
    block = next(item for item in client.get(f"{base}/consent-blocks").json() if item["header_text"].startswith("[선택] 도서 추천"))
    finding = next(f for f in all_pages(client, f"{base}/findings") if f["rule_id"] == "C1-01" and f["consent_block_id"] == block["id"])
    assert finding["status"] in ("deficient", "needs_review")


def test_PAGE_JOIN_reports_name_the_page(client, ocr):
    """안내와 사유는 내부용·제출용 보고서에 모두 나오고, 제출용에는 다시 캡처하라는 지시가 없다."""
    _, analysis_id = analyse(client, ocr, [consent_page(), CONTINUED["field"]])
    base = f"/api/v1/analyses/{analysis_id}"
    internal, submitted = client.get(f"{base}/report").text, client.get(f"{base}/report", params={"audience": "client"}).text
    for text in (internal, submitted):
        assert "이어진 화면인지 확인이 필요합니다" in text and "겹치지 않은 2번째 장에만 있습니다" in text
    assert "캡처하세요" in internal and "캡처하세요" not in submitted


def test_PAGE_JOIN_evidence_and_html_point_at_the_other_page(client, ocr):
    """근거에 다른 장의 값 자리가 있고, 양호 HTML 은 그 값을 채우되 확인할 사유를 단다."""
    _, analysis_id = analyse(client, ocr, [consent_page(), CONTINUED["field"]])
    base = f"/api/v1/analyses/{analysis_id}"
    block = client.get(f"{base}/consent-blocks").json()[0]
    finding = next(f for f in all_pages(client, f"{base}/findings") if f["rule_id"] == "C1-01" and f["consent_block_id"] == block["id"])
    assert any(item["page_index"] == 1 and "보유 기간" in item["quote"] for item in finding["evidence"]), finding["evidence"]
    fields = {field["key"]: field for field in client.get(f"{base}/html-fields", params={"consent_block_id": block["id"]}).json()["fields"]}
    assert fields["retention_period"]["value"] and any("이어진 화면" in item["reason"] for item in fields["retention_period"]["review"]["reasons"]), fields["retention_period"]
    assert not (fields["purpose"].get("review") or {}).get("reasons")
