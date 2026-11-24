"""검수 화면의 글자 체크·글자 선택지 상태 지정 — R4-2(2026-11-24).

원리(유형 ID glyph_state_*): OCR 텍스트 영역이 동의 수단(control_type glyph — '√동의'처럼 글자로 읽은 체크, glyph_choice — '□ 예 □ 아니오'
같은 글자 선택지 쌍)이면 검수자가 그 상태(선택됨·미선택·판정불가)를 지정할 수 있고, 지정하면 규칙(CMN-05-02)이 다시 평가된다.
화면(BlockInspectorList)은 이 영역에 상태 선택칸을 보이고 corrections API 의 patch.checked 로 저장한다(API 는 이전부터 동작 — 이 테스트는
화면이 기대는 동작을 고정한다. 화면 변경 자체는 npm run build 와 브라우저 확인으로 본다).
"""
from __future__ import annotations

import pytest

from screens import Screen
from test_api_e2e import all_pages, analyse, client, ocr, status_of  # noqa: F401  (pytest fixture 재사용)

QUESTION = "위와 같이 개인정보를 수집·이용하는 데 동의하십니까?"


def glyph_screen(choice: str) -> Screen:
    s = Screen(height=700)
    s.text("[선택] 고객 의견 조사 참여 동의", size=30, bold=True)
    s.text("수집 목적: 고객 만족도 조사")
    s.text("수집 항목: 이름, 휴대전화번호")
    s.text("보유 기간: 조사 종료 후 3개월")
    s.text("동의를 거부하실 수 있으며, 거부하셔도 서비스 이용에는 제한이 없습니다.")
    s.text(QUESTION)
    s.text(choice)
    return s


@pytest.mark.parametrize("choice, before", [("예 / 아니오", "needs_review"), ("○동의 ○미동의", "needs_review"), ("√동의", "needs_review")],
                         ids=["glyph_state_choice_yes_no", "glyph_state_choice_agree", "glyph_state_glyph_checked"])
def test_glyph_region_state_correction(client, ocr, choice, before):  # noqa: F811
    _, analysis_id = analyse(client, ocr, [glyph_screen(choice)])
    base = f"/api/v1/analyses/{analysis_id}"
    regions = all_pages(client, f"{base}/regions")
    glyph = next(region for region in regions if region["kind"] == "text" and region["visual_features"].get("control_type") in ("glyph", "glyph_choice"))
    assert before in status_of(all_pages(client, f"{base}/findings"), "CMN-05-02")
    client.post(f"{base}/corrections", json={"region_id": glyph["id"], "patch": {"checked": False}})
    assert set(status_of(all_pages(client, f"{base}/findings"), "CMN-05-02")) == {"conforming"}
    client.post(f"{base}/corrections", json={"region_id": glyph["id"], "patch": {"checked": None}})
    assert "needs_review" in status_of(all_pages(client, f"{base}/findings"), "CMN-05-02")
