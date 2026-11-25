"""여러 장 묶음의 겹침 처리 — 같은 위치에 고정된 시스템 띠(상태바·내비게이션 바)를 빼고 본문 띠로 겹침을 찾는다(2026-11-25 사용자 승인).

원리(유형 ID STITCH-FIXED-BAR): 휴대폰 스크롤 캡처는 장마다 같은 화면 위치에 상태바(위)·내비게이션 바(아래)가 찍힌다.
앞 장 맨 아래 띠에 내비게이션 바가 들어가면 뒷장에서 그 띠를 찾지 못해 겹침이 0이 되고, 겹친 행이 두 번 들어가 블록이 중복된다
(실측: mobile_kakao_signup_01+02, 아래 15% 띠 일치 0.297 < 0.88, 본문 띠 일치 1.0).
고친 뒤: 앞 장의 아래 시스템 띠와 뒷장의 위 시스템 띠(image_features.edge_bands + 한글 행 보호)를 빼고 본문 띠로 겹침을 찾는다.
뒷장의 상태바 영역 글자와 앞 장의 내비게이션 바 영역은 버린다.
성공 기준: 묶음 분석 결과(블록·판정 행) = 두 장을 손으로 이어 붙인 한 장의 분석 결과.

변형: bar_heights_a / bar_heights_b(띠 높이), floating_button(내비게이션 바 위 같은 화면 위치의 떠 있는 버튼),
web_no_bars(띠 없는 웹 스크롤 — 기존에도 되던 지키는 변형). 문구는 실제 캡처와 겹치지 않게 지었다(OCR 없음, 그린 글자의 bbox).
"""
from __future__ import annotations

import hashlib

import numpy as np
import pytest
from PIL import Image, ImageDraw

from app.services import offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen, font

WIDTH = 900
DARK = (10, 10, 10)


def long_content(height: int = 1900) -> Screen:
    """스크롤되는 본문(시스템 띠 없음). 필수 동의 + 표 모양 행들 + 선택 동의 + 거부권."""
    s = Screen(width=WIDTH, height=height)
    s.text("[필수] 온라인 예약 개인정보 수집 동의", size=30, bold=True)
    s.text("수집 목적: 객실 예약 확인 및 체크인 안내")
    s.text("수집 항목: 예약자 이름, 휴대전화번호")
    s.text("보유 기간: 숙박 종료 후 1년")
    s.text("동의를 거부할 권리가 있으나 거부하시면 예약이 불가합니다.")
    s.checkbox("unchecked")
    s.text("위 내용에 동의합니다", x=86)
    s.y += 30
    s.separator()
    s.text("[선택] 객실 업그레이드 안내 수신 동의", size=30, bold=True)
    s.text("이용 목적: 업그레이드 가능 객실 안내 연락")
    s.text("이용 항목: 휴대전화번호")
    s.text("보유 기간: 동의 철회 시까지")
    s.text("동의하지 않아도 예약 서비스는 이용하실 수 있습니다.")
    s.checkbox("unchecked")
    s.text("위 내용에 동의합니다", x=86)
    s.y += 30
    s.separator()
    s.text("[선택] 개인정보 제3자 제공 동의", size=30, bold=True)
    s.text("제공받는 자: 주식회사 푸른셔틀(02-555-0199)")
    s.text("제공 목적: 공항 셔틀 탑승 확인")
    s.text("제공 항목: 예약자 이름")
    s.text("제공받는 자의 보유·이용 기간: 탑승일로부터 1개월")
    s.text("동의를 거부할 권리가 있으며 거부 시 셔틀 예약만 제한됩니다.")
    s.checkbox("unchecked")
    s.text("위 내용에 동의합니다", x=86)
    return s


class Page:
    """화면 한 장(이미지 + 그 장의 OCR 결과)."""

    def __init__(self, image: Image.Image, lines: list[tuple[str, tuple[float, float, float, float]]]) -> None:
        self.image, self.lines = image, lines

    def array(self) -> np.ndarray:
        return np.ascontiguousarray(np.asarray(self.image)[:, :, ::-1])


def _status_bar(draw: ImageDraw.ImageDraw, height: int, clock: str, lines: list) -> None:
    draw.rectangle([0, 0, WIDTH, height - 1], fill=DARK)
    face = font(max(14, height // 3))
    left, top, right, bottom = draw.textbbox((30, height // 4), clock, font=face)
    draw.text((30, height // 4), clock, font=face, fill=(240, 240, 240))
    draw.rectangle([WIDTH - 90, height // 3, WIDTH - 40, height // 3 + height // 4], outline=(240, 240, 240), width=2)  # 배터리 아이콘
    lines.append((clock, (float(left - 2), float(top - 3), float(right + 2), float(bottom + 3))))


def _nav_bar(draw: ImageDraw.ImageDraw, top: int, height: int) -> None:
    draw.rectangle([0, top, WIDTH, top + height - 1], fill=DARK)
    for x in (WIDTH // 4, WIDTH // 2, 3 * WIDTH // 4):  # 내비게이션 버튼
        draw.rectangle([x - 15, top + height // 3, x + 15, top + height // 3 + 30], outline=(230, 230, 230), width=3)


def _button(draw: ImageDraw.ImageDraw, page_height: int, nav: int) -> None:
    """내비게이션 바 위, 같은 화면 위치에 떠 있는 둥근 버튼('맨 위로' 같은 것)."""
    y = page_height - nav - 110
    draw.ellipse([WIDTH - 120, y, WIDTH - 30, y + 90], fill=(245, 245, 245), outline=(120, 120, 120), width=3)
    draw.line([(WIDTH - 75, y + 20), (WIDTH - 75, y + 70)], fill=(40, 40, 40), width=6)


def phone_page(content: Screen, top: int, view: int, status: int, nav: int, button: bool) -> Page:
    """본문 content 의 [top, top+view) 를 상태바·내비게이션 바 사이에 넣은 휴대폰 캡처 한 장. 잘린 줄은 OCR 결과에 넣지 않는다."""
    height = status + view + nav
    image = Image.new("RGB", (WIDTH, height), (255, 255, 255))
    image.paste(content.image.crop((0, top, WIDTH, top + view)), (0, status))
    draw = ImageDraw.Draw(image)
    lines: list = []
    if status:
        _status_bar(draw, status, "10:24", lines)
    if nav:
        _nav_bar(draw, status + view, nav)
    if button:
        _button(draw, height, nav)
    for text, (x1, y1, x2, y2) in content.lines:
        if y1 >= top and y2 <= top + view:
            lines.append((text, (x1, y1 - top + status, x2, y2 - top + status)))
    return Page(image, lines)


def joined_page(first: Page, second: Page, first_bottom: int, second_top: int) -> Page:
    """손으로 이어 붙인 한 장: 앞 장의 [0, first_bottom) + 뒷장의 [second_top, 끝). (실측에서 기준 화면을 만든 방식과 같다.)"""
    a, b = first.image, second.image
    image = Image.new("RGB", (WIDTH, first_bottom + b.height - second_top), (255, 255, 255))
    image.paste(a.crop((0, 0, WIDTH, first_bottom)), (0, 0))
    image.paste(b.crop((0, second_top, WIDTH, b.height)), (0, first_bottom))
    lines = [(t, box) for t, box in first.lines if box[3] <= first_bottom]
    lines += [(t, (box[0], box[1] - second_top + first_bottom, box[2], box[3] - second_top + first_bottom)) for t, box in second.lines if box[1] >= second_top]
    return Page(image, lines)


class ByImage(FakeOcrProvider):
    def __init__(self, pages) -> None:
        known = {hashlib.sha256(page.array().tobytes()).hexdigest(): [OcrLine(t, b, 0.99) for t, b in page.lines] for page in pages}
        super().__init__(lambda image: known[hashlib.sha256(np.ascontiguousarray(image).tobytes()).hexdigest()])


def analyse(tmp_path, monkeypatch, pages, name):
    paths = []
    for index, page in enumerate(pages):
        path = tmp_path / f"{name}_{index}.png"
        page.image.save(path)
        paths.append(path)
    monkeypatch.setattr(offline, "get_provider", lambda: ByImage(pages))
    return offline.analyse_files(paths)


def summary(result) -> tuple[list, list, list]:
    blocks = [(view.header_text, view.type, view.primary_case) for view in result["blocks"]]
    index = {f"b{view.index}": position for position, view in enumerate(result["blocks"])}
    rows = sorted((index.get(f.get("consent_block_id"), -1), f["rule_id"], f["status"]) for f in result["findings"])
    texts = sorted(region["text"] for region in result["regions"] if region["kind"] == "text")
    return blocks, rows, texts


CASES = {
    # 이름: (상태바 높이, 내비게이션 바 높이, 떠 있는 버튼, 한 장 본문 높이, 둘째 장 스크롤 위치)
    "bar_heights_a": (60, 100, False, 1150, 700),
    "bar_heights_b": (95, 140, False, 1150, 660),
    "floating_button": (70, 110, True, 1150, 680),
    "web_no_bars": (0, 0, False, 1150, 700),
}


def table_content(height: int = 1900) -> Screen:
    """라벨 열 표가 이어지는 본문: 제목 + 표 3개(표마다 아래 테두리만 가로선) + 거부권 문장. 표끼리 칸이 맞아 이어 붙이면 한 표 묶음이다.
    표마다 값을 다르게 둔다(같은 행이 되풀이되면 겹침 띠가 다른 표의 같은 행에 맞을 수 있다 — 이번 수정 범위 밖)."""
    s = Screen(width=WIDTH, height=height)
    s.text("멤버십 가입 개인정보 수집 및 이용 동의", size=30, bold=True)
    s.y += 20
    for rows in ((("이용 목적", "적립금 지급 및 사용 내역 관리"), ("수집 항목", "이름, 생년월일"), ("보유 기간", "멤버십 해지 시까지")),
                 (("이용 목적", "등급 산정 결과 안내 연락"), ("수집 항목", "휴대전화번호"), ("보유 기간", "등급 산정일로부터 1년")),
                 (("이용 목적", "제휴 매장 결제 시 본인 확인"), ("수집 항목", "회원 번호"), ("보유 기간", "결제 완료 후 3개월"))):
        for label, value in rows:
            s.text(label, x=60, advance=False)
            s.text(value, x=300)
        s.y += 4
        s.draw.line([(50, s.y), (WIDTH - 50, s.y)], fill=(120, 120, 120), width=3)
        s.y += 90
    s.text("동의를 거부하실 수 있으나 동의하지 않으면 멤버십 가입이 불가합니다.")
    return s


TABLE_CASES = {
    # 이름: (상태바, 내비게이션 바, 한 장 본문 높이, 둘째 장 스크롤 위치) — 첫 장 본문이 둘째 표 아래 테두리 바로 뒤에서 끝난다
    "table_end_phone": (80, 120, 560, 300),
    "table_end_web": (0, 0, 560, 300),
}


@pytest.mark.parametrize("case", list(TABLE_CASES))
def test_stitch_fixed_bar_table_border_at_page_end(case, tmp_path, monkeypatch):
    """장 끝의 표 아래 테두리는 다음 장의 표와 이어지면 블록 구분선이 아니다(이어 붙인 한 장과 같은 블록)."""
    status, nav, view, scroll = TABLE_CASES[case]
    content = table_content(height=scroll + view + 20)
    first = phone_page(content, 0, view, status, nav, False)
    second = phone_page(content, scroll, view, status, nav, False)
    reference = joined_page(first, second, status + view, status + (view - scroll))
    bundle = summary(analyse(tmp_path, monkeypatch, [first, second], f"{case}_bundle"))
    single = summary(analyse(tmp_path, monkeypatch, [reference], f"{case}_single"))
    assert bundle[2] == single[2]
    assert bundle[0] == single[0], "묶음의 블록이 이어 붙인 한 장과 다르다(장 끝 표 테두리)"
    assert bundle[1] == single[1]


@pytest.mark.parametrize("case", list(CASES))
def test_stitch_fixed_bar_bundle_equals_joined_single(case, tmp_path, monkeypatch):
    status, nav, button, view, scroll = CASES[case]
    content = long_content(height=scroll + view + 20)
    first = phone_page(content, 0, view, status, nav, button)
    second = phone_page(content, scroll, view, status, nav, button)
    # 기준: 앞 장은 내비게이션 바 앞까지, 뒷장은 겹친 본문(앞 장 본문 끝까지)이 끝나는 곳부터
    reference = joined_page(first, second, status + view, status + (view - scroll))
    bundle = summary(analyse(tmp_path, monkeypatch, [first, second], f"{case}_bundle"))
    single = summary(analyse(tmp_path, monkeypatch, [reference], f"{case}_single"))
    assert bundle[2] == single[2], "묶음에 중복되거나 빠진 글자 행이 있다(겹침·상태바 처리)"
    assert bundle[0] == single[0], "묶음의 블록이 이어 붙인 한 장과 다르다"
    assert bundle[1] == single[1], "묶음의 판정 행이 이어 붙인 한 장과 다르다"
