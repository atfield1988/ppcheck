"""합성 동의 화면 이미지. 저장소에 포함한 나눔고딕으로 그려 시스템 글꼴에 의존하지 않는다."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONTS = Path(__file__).resolve().parent / "fixtures" / "fonts"
BLUE = (0, 82, 204)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / ("NanumGothic-Bold.ttf" if bold else "NanumGothic-Regular.ttf")), size)


class Screen:
    def __init__(self, width: int = 900, height: int = 1100, dark: bool = False) -> None:
        self.dark = dark
        self.fg, self.bg = ((235, 235, 235), (18, 18, 18)) if dark else ((20, 20, 20), (255, 255, 255))
        self.image = Image.new("RGB", (width, height), self.bg)
        self.draw = ImageDraw.Draw(self.image)
        self.lines: list[tuple[str, tuple[float, float, float, float]]] = []
        self.y = 40

    def text(self, value: str, x: int = 40, size: int = 26, color=None, bold: bool = False, underline: bool = False, advance: bool = True) -> tuple[float, float, float, float]:
        face = font(size, bold)
        left, top, right, bottom = self.draw.textbbox((x, self.y), value, font=face)
        self.draw.text((x, self.y), value, font=face, fill=color or self.fg)
        if underline:
            self.draw.line([(left, bottom + 4), (right, bottom + 4)], fill=color or self.fg, width=2)
        bbox = (float(left - 2), float(top - 3), float(right + 2), float(bottom + 3))
        self.lines.append((value, bbox))
        if advance:
            self.y += int(size * 1.9)
        return bbox

    def checkbox(self, state: str, x: int = 40, size: int = 30) -> None:
        """state: checked | unchecked | faint | filled"""
        box = [x, self.y, x + size, self.y + size]
        if state == "filled":
            self.draw.rounded_rectangle(box, radius=5, fill=BLUE)
            self.draw.line([(x + 6, self.y + 15), (x + 13, self.y + 22), (x + 24, self.y + 8)], fill=(255, 255, 255), width=4)
        elif state == "faint":
            self.draw.rounded_rectangle(box, radius=5, fill=(205, 205, 205) if not self.dark else (70, 70, 70))
        else:
            self.draw.rectangle(box, outline=self.fg, width=2)
            if state == "checked":
                self.draw.line([(x + 6, self.y + 15), (x + 13, self.y + 23), (x + 25, self.y + 6)], fill=self.fg, width=4)

    def labelled_checkbox(self, state: str, label: str, **kwargs) -> None:
        self.checkbox(state)
        self.text(label, x=86, **kwargs)

    def separator(self) -> None:
        self.y += 6
        self.draw.line([(30, self.y), (self.image.width - 30, self.y)], fill=(170, 170, 170) if not self.dark else (90, 90, 90), width=2)
        self.y += 24

    def array(self) -> np.ndarray:
        return np.ascontiguousarray(np.asarray(self.image)[:, :, ::-1])

    def png(self) -> bytes:
        import io
        buffer = io.BytesIO()
        self.image.save(buffer, "PNG")
        return buffer.getvalue()


def standard_screen(dark: bool = False, purpose: str = "회원 가입 및 본인 확인") -> Screen:
    """필수 블록(체크됨, 보유기간 강조) + 구분선 + 선택 제3자 제공 블록(미선택, '제휴사 등').

    purpose: 필수 블록의 수집 목적. 기본값('회원 가입 및 본인 확인')은 계약 이행이라 안내문 전환 대상이다. 동의 블록의 동의 수단(CMN-05-01·05-02)을
    보는 테스트는 '고객 만족도 조사'(회사 주도 처리, 동의 필요 — 확정 기준의 예시)를 준다(2026-11-24 사용자 결정: 전환 대상은 동의 수단을 점검하지 않음)."""
    s = Screen(dark=dark)
    s.text("회원가입 약관 동의", size=30, bold=True)
    s.separator()
    s.labelled_checkbox("checked", "[필수] 개인정보 수집·이용 동의")
    s.text(f"수집 목적: {purpose}")
    s.text("수집 항목: 이름, 전자우편, 휴대전화번호")
    s.text("보유 및 이용 기간: 회원 탈퇴 시까지", size=34, color=BLUE if not dark else (255, 80, 80))
    s.text("동의를 거부할 권리가 있으며, 거부 시 회원가입이 제한됩니다.")
    s.separator()
    s.labelled_checkbox("unchecked", "[선택] 개인정보 제3자 제공 동의")
    s.text("제공받는 자: 제휴사 등")
    s.text("제공 목적: 제휴 서비스 안내")
    s.text("제공 항목: 이름, 휴대전화번호")
    s.text("제공받는 자의 보유 및 이용 기간: 제공 목적 달성 시까지")
    return s
