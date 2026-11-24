"""시스템 띠(휴대폰 상태바·내비게이션 바·브라우저 주소창) — R3 판독(2026-11-24).

원리(유형 ID sysbar_*): 이미지 위·아래 가장자리에 붙은 가로 띠가 (1) 폭 전체에서 한 색이고 (2) 화면 배경보다 어둡고
(3) 높이가 폭의 system_bar.max_height_ratio 이하이며 (4) 띠 안 글자에 한글이 없으면 시스템 띠다. 시스템 띠 안의 글자 행은
블록·제목·본문·강조 기준선 표본에서 빼고(영역은 블록 밖으로 남김), 띠 안의 컨트롤 후보는 버린다. 문구 목록이 아니라 위치·구조로 판별한다.

- sysbar_status_dark: 검은 상태바 + 검은 내비게이션 바(휴대폰 전체 화면 캡처)
- sysbar_browser_light: 화면보다 조금 어두운 연회색 주소창 띠 + 아래 경계선
- sysbar_status_colored: 진한 남색 상태바(높이·글자 위치를 바꿈), 아래 띠 없음
- sysbar_guard_*: 지키는 변형 — 한글 제목이 있는 어두운 띠(모달 제목줄), 화면보다 밝은 흰 패널(회색 화면 위 흰 동의 영역),
  화면과 같은 색의 맨 윗줄, 폭의 16%보다 두꺼운 어두운 머리 띠는 시스템 띠가 아니다.

실측 근거(tests/fixtures/real 41장): 시스템 띠가 있는 캡처는 mobile_kakao_marketing_01(상태바 0~103px·배경 8, 내비게이션 바
2196~2340px)과 mobile_posqr_signup_01(주소창 0~49px·배경 253, 화면 255) 2장. 흰 패널이 회색 화면보다 밝은 캡처(user_signup_form·
web_shinhan_exchange_01·web_hotline_report_01·web_profile_beauty_01)는 맨 위 띠에 동의 제목·컨트롤이 있다.
화면은 저장소의 나눔고딕으로 그리고 고정 OCR 결과(그린 글자의 bbox)로 돌린다. 문구·회사명은 원래 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import numpy as np
import pytest

from app.services import layout_cluster as layout
from app.services import offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen

WHITE = (255, 255, 255)
GRAY = (90, 90, 90)


def analyse(screen: Screen, tmp_path, monkeypatch):
    path = tmp_path / "synthetic.png"
    screen.image.save(path)
    provider = FakeOcrProvider([OcrLine(text, bbox, 0.99) for text, bbox in screen.lines])
    monkeypatch.setattr(offline, "get_provider", lambda: provider)
    return offline.analyse_files([path])


def band(s: Screen, top: int, bottom: int, color) -> None:
    s.draw.rectangle([0, top, s.image.width, bottom - 1], fill=color)


def toggle_icon(s: Screen, x: int, y: int, w: int, h: int, color) -> None:
    """배터리·신호 아이콘처럼 토글 비율(가로 1.5~2.3배)의 둥근 사각형."""
    s.draw.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, outline=color, width=3)
    s.draw.rounded_rectangle([x + 4, y + 4, x + w * 0.6, y + h - 4], radius=(h - 8) // 2, fill=color)


def consent_body(s: Screen, title: str, rows: list[str], refusal: list[str]) -> None:
    s.text(title, size=32, bold=True)
    for line in rows:
        s.text(line, size=24)
    for line in refusal:
        s.text(line, size=24, color=GRAY)
    s.checkbox("unchecked")
    s.text("위 내용에 동의합니다", x=86, size=24)


def status_dark_screen() -> Screen:
    s = Screen(width=900, height=1900)
    band(s, 0, 84, (10, 10, 10))
    s.y = 22
    s.text("10:07", x=36, size=34, color=WHITE, bold=True, advance=False)
    s.text("LTE", x=640, size=22, color=WHITE, advance=False)
    toggle_icon(s, 760, 26, 64, 32, WHITE)
    s.y = 160
    consent_body(s, "[선택] 이벤트 소식 수신 동의",
                 ["목적: 신규 매장 개점 소식과 시즌 할인 안내", "항목: 휴대전화번호, 이메일", "보유 및 이용기간: 동의 철회 시까지"],
                 ["동의를 거부하실 수 있으며, 거부하시면 이벤트 소식을", "받아보실 수 없습니다."])
    band(s, 1780, 1900, (10, 10, 10))
    s.y = 1815
    s.text("|||", x=200, size=40, color=WHITE, advance=False)
    s.draw.ellipse([425, 1815, 475, 1865], outline=WHITE, width=4)
    return s


def browser_light_screen() -> Screen:
    s = Screen(width=740, height=1300)
    band(s, 0, 100, (251, 251, 251))
    s.draw.rounded_rectangle([90, 18, 560, 82], radius=30, fill=(206, 206, 206))
    s.y = 34
    s.text("shop.example.kr/join/agree", x=120, size=24, color=(40, 40, 40), advance=False)
    s.draw.rectangle([600, 32, 636, 68], outline=(40, 40, 40), width=3)
    s.text("12", x=606, size=20, color=(40, 40, 40), advance=False)
    s.draw.line([(0, 100), (740, 100)], fill=(228, 228, 228), width=2)
    s.y = 150
    consent_body(s, "[필수] 개인정보 수집 및 이용 동의",
                 ["목적: 회원 식별 및 주문 상품 배송", "항목: 이름, 주소, 연락처", "보유 및 이용기간: 회원 탈퇴 시까지"],
                 ["동의를 거부할 수 있으나 거부 시 가입이 제한됩니다."])
    return s


def status_colored_screen() -> Screen:
    s = Screen(width=1000, height=1500)
    band(s, 0, 120, (20, 30, 70))
    s.y = 40
    s.text("5G", x=700, size=30, color=WHITE, advance=False)
    s.text("8:15", x=860, size=34, color=WHITE, advance=False)
    toggle_icon(s, 60, 44, 70, 34, WHITE)
    s.y = 200
    consent_body(s, "[선택] 맞춤 쿠폰 알림 수신 동의",
                 ["목적: 관심 상품 쿠폰 알림 발송", "항목: 앱 푸시 토큰, 관심 카테고리", "보유 및 이용기간: 동의일로부터 1년"],
                 ["동의하지 않으셔도 앱의 기본 기능은 이용하실 수", "있습니다."])
    return s


POSITIVE = {
    "sysbar_status_dark": (status_dark_screen, ["10:07", "LTE", "|||"], "[선택] 이벤트 소식 수신 동의"),
    "sysbar_browser_light": (browser_light_screen, ["shop.example.kr/join/agree", "12"], "[필수] 개인정보 수집 및 이용 동의"),
    "sysbar_status_colored": (status_colored_screen, ["5G", "8:15"], "[선택] 맞춤 쿠폰 알림 수신 동의"),
}


@pytest.mark.parametrize("case", sorted(POSITIVE))
def test_system_bar_rows_leave_blocks(case, tmp_path, monkeypatch):
    make, bar_texts, title = POSITIVE[case]
    screen = make()
    result = analyse(screen, tmp_path, monkeypatch)
    views = [view for view in result["blocks"] if not view.merged_into]
    assert views[0].header_text == title  # 상태바 시각이 블록 제목이 되지 않는다
    in_blocks = {region["text"] for view in result["blocks"] for region in view.texts}
    for text in bar_texts:
        assert text not in in_blocks, text  # 시스템 띠 글자는 블록 본문이 아니다
        region = next(region for region in result["regions"] if region["text"] == text)
        assert region["consent_block_id"] is None  # 영역(근거)은 남는다


@pytest.mark.parametrize("case", sorted(POSITIVE))
def test_system_bar_controls_dropped(case, tmp_path, monkeypatch):
    make, _, _ = POSITIVE[case]
    screen = make()
    result = analyse(screen, tmp_path, monkeypatch)
    width = screen.image.width
    top_limit = width * 0.16
    bottom_limit = screen.image.height - width * 0.16
    controls = [region for region in result["regions"] if region["kind"] == "control"]
    assert controls, "본문 체크박스는 남아야 한다"
    for control in controls:
        cy = (control["bbox"][1] + control["bbox"][3]) / 2
        assert top_limit < cy < bottom_limit, control  # 아이콘(배터리·홈 버튼)은 컨트롤이 아니다


@pytest.mark.parametrize("case", sorted(POSITIVE))
def test_system_bar_rows_not_in_page_baseline(case):
    make, bar_texts, _ = POSITIVE[case]
    screen = make()
    image = np.asarray(screen.image)[:, :, ::-1].copy()
    regions, _ = layout.extract_page(image, [OcrLine(text, bbox, 0.99) for text, bbox in screen.lines], "a", 0)
    samples = {region["text"] for region in layout.baseline_texts(regions)}
    for text in bar_texts:
        assert text not in samples, text


# ---- 지키는 변형 -------------------------------------------------------------------------------------------------------------
def guard_hangul_title_band() -> Screen:
    """어두운 모달 제목줄(가장자리에 붙고 화면보다 어두움)이어도 한글 제목이면 동의 제목이다."""
    s = Screen(width=800, height=1000)
    band(s, 0, 90, (30, 40, 60))
    s.y = 26
    s.text("[선택] 혜택 알림 수신 동의", x=40, size=30, color=WHITE, bold=True, advance=False)
    s.text("×", x=740, size=30, color=WHITE, advance=False)
    s.y = 140
    for line in ["목적: 할인 행사 알림 발송", "항목: 휴대전화번호", "보유 및 이용기간: 동의 철회 시까지"]:
        s.text(line, size=24)
    s.checkbox("unchecked")
    s.text("동의합니다", x=86, size=24)
    return s


def guard_light_panel() -> Screen:
    """회색 화면 위 흰 동의 영역: 맨 위 띠가 화면 배경보다 밝으면 시스템 띠가 아니다(user_signup_form 형태)."""
    s = Screen(width=860, height=900)
    s.draw.rectangle([0, 0, 860, 900], fill=(238, 238, 238))
    band(s, 0, 86, WHITE)
    s.y = 22
    s.checkbox("unchecked", x=30)
    s.text("[필수] 서비스 이용약관 동의", x=80, size=24, advance=False)
    s.y = 130
    s.draw.rectangle([0, 120, 860, 520], fill=WHITE)
    s.text("[필수] 개인정보 수집·이용 동의", size=26, bold=True)
    for line in ["목적: 본인 확인", "항목: 이름, 생년월일", "보유 및 이용기간: 회원 탈퇴 시까지"]:
        s.text(line, size=22)
    return s


def guard_same_color_top() -> Screen:
    """화면과 같은 흰색의 맨 윗줄(라틴 글자뿐)은 띠가 아니다."""
    s = Screen(width=800, height=900)
    s.y = 12
    s.text("STEP 2 / 3", x=40, size=24)
    s.text("[선택] 설문 참여 안내 수신 동의", size=28, bold=True)
    for line in ["목적: 서비스 품질 설문 발송", "항목: 이메일", "보유 및 이용기간: 설문 종료 후 1개월"]:
        s.text(line, size=22)
    s.checkbox("unchecked")
    s.text("동의합니다", x=86, size=22)
    return s


def guard_thick_dark_header() -> Screen:
    """폭의 16%보다 두꺼운 어두운 머리 띠(사이트 머리글 배너)는 시스템 띠로 보지 않는다."""
    s = Screen(width=800, height=1000)
    band(s, 0, 200, (15, 15, 15))
    s.y = 80
    s.text("MEMBERSHIP", x=40, size=40, color=WHITE, advance=False)
    s.y = 240
    s.text("[선택] 제휴 혜택 안내 수신 동의", size=28, bold=True)
    for line in ["목적: 제휴 혜택 안내", "항목: 이메일", "보유 및 이용기간: 동의 철회 시까지"]:
        s.text(line, size=22)
    s.checkbox("unchecked")
    s.text("동의합니다", x=86, size=22)
    return s


GUARDS = {
    "sysbar_guard_hangul_title_band": (guard_hangul_title_band, "[선택] 혜택 알림 수신 동의"),
    "sysbar_guard_light_panel": (guard_light_panel, "[필수] 서비스 이용약관 동의"),
    "sysbar_guard_same_color_top": (guard_same_color_top, "STEP 2 / 3"),
    "sysbar_guard_thick_dark_header": (guard_thick_dark_header, "MEMBERSHIP"),
}


@pytest.mark.parametrize("case", sorted(GUARDS))
def test_non_system_top_rows_kept(case):
    make, text = GUARDS[case]
    screen = make()
    image = np.asarray(screen.image)[:, :, ::-1].copy()
    regions, _ = layout.extract_page(image, [OcrLine(t, bbox, 0.99) for t, bbox in screen.lines], "a", 0)
    region = next(region for region in regions if region["text"] == text)
    assert not region.get("_system_ui")
    assert any(r is region for r in layout.baseline_texts(regions))  # 표본 함수가 이 행을 시스템 띠로 빼지 않는다


def test_guard_hangul_title_band_stays_header(tmp_path, monkeypatch):
    result = analyse(guard_hangul_title_band(), tmp_path, monkeypatch)
    views = [view for view in result["blocks"] if not view.merged_into]
    assert views[0].header_text == "[선택] 혜택 알림 수신 동의"
    assert any(region["kind"] == "control" for region in result["regions"])
