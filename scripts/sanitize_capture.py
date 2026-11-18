#!/usr/bin/env python3
"""캡처의 메타데이터(EXIF·PNG 텍스트 청크·ICC 등)를 없애 PNG로 저장한다. 픽셀만 새 Image 객체로 복사한다.

    python scripts/sanitize_capture.py <입력파일> --name <저장할이름.png> [--out tests/fixtures/candidates]

- 입력은 PNG/JPEG(매직 바이트로 확인). 8비트 RGB/L/P만 받고, 알파·투명·다중 프레임·16비트·CMYK 등은 거부한다. ICC는 경고 후 제거한다.
   EXIF 회전을 먼저 적용한다. 원본 파일은 건드리지 않는다.
- 저장 이름 규칙: web|mobile|paper 로 시작, 소문자·숫자 단어, 끝은 두 자리 번호(예: web_signup_03.png, mobile_toggle_02.png, paper_scan_01.png).
- 입력·출력 20MB 초과, 픽셀 수 상한 초과(앱의 업로드 상한 설정 재사용), 같은 이름 파일이 이미 있으면 실패한다(덮어쓰지 않는다).
- 저장 후 다시 열어 info·EXIF가 비었는지 확인하고 결과와 SHA-256을 출력한다. 네트워크는 쓰지 않는다.
- 이미지에 찍힌 개인정보는 이 도구가 지우지 않는다. 가림 처리는 캡처 전에 한다.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app import config  # noqa: E402

NAME_PATTERN = re.compile(r"^(web|mobile|paper)_[a-z0-9]+(_[a-z0-9]+)*_[0-9]{2}\.png$")
DEFAULT_OUT = ROOT / "tests" / "fixtures" / "candidates"
MAX_BYTES = config.MAX_UPLOAD_BYTES
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"
ALLOWED_MODES = ("RGB", "L", "P")  # 8비트만. 16비트(I;16)·I·F·CMYK·YCbCr 등은 거부
ALPHA_MODES = ("RGBA", "LA", "PA", "RGBa", "La")


class SanitizeError(Exception):
    pass


def sanitize(source: Path, name: str, out_dir: Path = DEFAULT_OUT) -> dict:
    if not NAME_PATTERN.fullmatch(name):
        raise SanitizeError(f"저장 이름 '{name}' 이(가) 규칙에 맞지 않는다: {NAME_PATTERN.pattern}")
    if not source.is_file():
        raise SanitizeError(f"입력 파일이 없다: {source}")
    size = source.stat().st_size
    if size > MAX_BYTES:
        raise SanitizeError(f"입력이 {MAX_BYTES // (1024 * 1024)}MB를 넘는다({size} bytes)")
    data = source.read_bytes()
    if not (data.startswith(PNG_MAGIC) or data.startswith(JPEG_MAGIC)):
        raise SanitizeError("PNG/JPEG 파일이 아니다(매직 바이트 불일치)")
    target = out_dir / name
    if target.exists():
        raise SanitizeError(f"같은 이름 파일이 이미 있다(덮어쓰지 않는다): {target.name}")
    if data.startswith(PNG_MAGIC) and len(data) > 24 and data[24] == 16:
        raise SanitizeError("16비트 PNG는 지원하지 않는다(8비트 RGB로 다시 저장하라)")
    Image.MAX_IMAGE_PIXELS = config.MAX_IMAGE_PIXELS
    try:
        with Image.open(source) as opened:
            if opened.width * opened.height > config.MAX_IMAGE_PIXELS:
                raise SanitizeError(f"픽셀 수가 상한({config.MAX_IMAGE_PIXELS})을 넘는다")
            if getattr(opened, "n_frames", 1) > 1:
                raise SanitizeError("다중 프레임(APNG 등) 입력은 지원하지 않는다(한 장짜리 평면 PNG로 저장하라)")
            if opened.mode in ALPHA_MODES or "transparency" in opened.info:
                raise SanitizeError("알파·투명 정보가 있는 입력은 거부한다. 투명 지우개·알파 마스크로 가린 픽셀은 변환하면 되살아날 수 있다. "
                                    "가릴 곳을 불투명 단색으로 칠한 뒤 평면(알파 없는) PNG로 다시 저장해서 넣어라")
            if opened.mode not in ALLOWED_MODES:
                raise SanitizeError(f"지원하지 않는 이미지 모드 {opened.mode}(8비트 RGB/L/P만 지원)")
            if "icc_profile" in opened.info:
                print("경고: ICC 프로파일이 붙은 입력이다. 출력에서는 제거되며 색이 달라 보일 수 있다.", file=sys.stderr)
            rotated = ImageOps.exif_transpose(opened)  # 회전을 먼저 적용한다
            rgb = rotated.convert("RGB")
            clean = Image.frombytes("RGB", rgb.size, rgb.tobytes())  # 메타데이터가 없는 새 객체에 픽셀만 복사한다
    except Image.DecompressionBombError as error:
        raise SanitizeError(f"픽셀 수가 상한({config.MAX_IMAGE_PIXELS})을 넘는다") from error
    except OSError as error:
        raise SanitizeError("이미지를 열 수 없다(손상된 파일)") from error
    out_dir.mkdir(parents=True, exist_ok=True)
    temp = out_dir / f".{name}.tmp"
    try:
        with temp.open("wb") as handle:
            clean.save(handle, format="PNG")
        written = temp.stat().st_size
        if written > MAX_BYTES:
            raise SanitizeError(f"출력이 {MAX_BYTES // (1024 * 1024)}MB를 넘어 저장하지 않았다({written} bytes)")
        with Image.open(temp) as check:
            exif_empty = len(check.getexif()) == 0
            leftover = sorted(check.info)
            text_empty = not getattr(check, "text", {})
            size_px = check.size
        if leftover or not exif_empty or not text_empty:
            raise SanitizeError(f"메타데이터가 남아 저장하지 않았다: info={leftover}, exif_empty={exif_empty}, text_empty={text_empty}")
        try:
            os.link(temp, target)  # 이미 있으면 FileExistsError — 덮어쓰지 않는다
        except FileExistsError as error:
            raise SanitizeError(f"같은 이름 파일이 이미 있다(덮어쓰지 않는다): {target.name}") from error
    finally:
        temp.unlink(missing_ok=True)  # 예외가 나도 부분 파일·임시 파일을 남기지 않는다
    return {"path": target, "size": size_px, "bytes": written, "sha256": hashlib.sha256(target.read_bytes()).hexdigest(), "info_keys": leftover, "exif_empty": exif_empty, "text_empty": text_empty}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", type=Path)
    parser.add_argument("--name", required=True, help="저장할 이름(예: web_signup_03.png)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    try:
        result = sanitize(args.input, args.name, args.out)
    except SanitizeError as error:
        raise SystemExit(f"실패: {error}") from error
    print(f"저장: {result['path']}")
    print(f"크기: {result['size'][0]}x{result['size'][1]} px, {result['bytes']} bytes")
    print(f"메타데이터 확인: info 키 {result['info_keys'] or '없음'}, EXIF {'비어 있음' if result['exif_empty'] else '남음'}, 텍스트 청크 {'비어 있음' if result['text_empty'] else '남음'}")
    print(f"SHA-256: {result['sha256']}")


if __name__ == "__main__":
    main()
