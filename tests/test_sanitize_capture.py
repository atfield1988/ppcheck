"""scripts/sanitize_capture.py 단위 테스트(합성 이미지, OCR 없음)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from PIL import Image, PngImagePlugin

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("sanitize_capture", ROOT / "scripts" / "sanitize_capture.py")
sanitize_capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sanitize_capture)


def _png_with_metadata(path: Path) -> None:
    image = Image.new("RGB", (40, 20), (10, 120, 200))
    info = PngImagePlugin.PngInfo()
    info.add_text("Author", "홍길동")
    info.add_text("Comment", "private")
    exif = Image.Exif()
    exif[0x010F] = "SecretCam"
    image.save(path, pnginfo=info, exif=exif.tobytes())


def test_metadata_removed_and_pixels_kept(tmp_path):
    source = tmp_path / "in.png"
    _png_with_metadata(source)
    with Image.open(source) as before:
        assert before.text and len(before.getexif()) > 0  # 입력에는 메타데이터가 있다
    original = source.read_bytes()
    result = sanitize_capture.sanitize(source, "web_signup_03.png", tmp_path / "out")
    assert source.read_bytes() == original  # 원본은 그대로
    with Image.open(result["path"]) as out:
        assert out.format == "PNG" and out.size == (40, 20) and out.getpixel((0, 0)) == (10, 120, 200)
        assert not out.text and len(out.getexif()) == 0 and not out.info
    assert b"private" not in result["path"].read_bytes() and b"SecretCam" not in result["path"].read_bytes()
    assert len(result["sha256"]) == 64


def test_exif_rotation_applied_from_jpeg(tmp_path):
    source = tmp_path / "in.jpg"
    exif = Image.Exif()
    exif[0x0112] = 6  # 시계 방향 90도 회전 필요
    Image.new("RGB", (30, 10), (255, 0, 0)).save(source, exif=exif.tobytes())
    result = sanitize_capture.sanitize(source, "mobile_toggle_02.png", tmp_path)
    with Image.open(result["path"]) as out:
        assert out.size == (10, 30) and len(out.getexif()) == 0


@pytest.mark.parametrize("name", ["web_signup_3.png", "desktop_signup_01.png", "Web_signup_01.png", "web_signup_01.jpg", "web_01.png", "web__signup_01.png", "paper_scan_001.png", "web-signup_01.png"])
def test_bad_names_rejected(tmp_path, name):
    source = tmp_path / "in.png"
    _png_with_metadata(source)
    with pytest.raises(sanitize_capture.SanitizeError):
        sanitize_capture.sanitize(source, name, tmp_path / "out")
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("name", ["web_signup_03.png", "mobile_toggle_02.png", "paper_scan_01.png", "web_a_b2_c_99.png"])
def test_good_names_accepted(name):
    assert sanitize_capture.NAME_PATTERN.fullmatch(name)


def test_refuses_overwrite(tmp_path):
    source = tmp_path / "in.png"
    _png_with_metadata(source)
    out = tmp_path / "out"
    first = sanitize_capture.sanitize(source, "paper_scan_01.png", out)
    before = first["path"].read_bytes()
    with pytest.raises(sanitize_capture.SanitizeError):
        sanitize_capture.sanitize(source, "paper_scan_01.png", out)
    assert first["path"].read_bytes() == before


def test_rejects_non_image_and_oversize(tmp_path, monkeypatch):
    fake = tmp_path / "fake.png"
    fake.write_bytes(b"not an image at all")
    with pytest.raises(sanitize_capture.SanitizeError):
        sanitize_capture.sanitize(fake, "web_signup_01.png", tmp_path)
    source = tmp_path / "in.png"
    _png_with_metadata(source)
    monkeypatch.setattr(sanitize_capture, "MAX_BYTES", source.stat().st_size - 1)  # 입력 상한 초과
    with pytest.raises(sanitize_capture.SanitizeError):
        sanitize_capture.sanitize(source, "web_signup_01.png", tmp_path / "out")
    big = tmp_path / "big.png"
    Image.new("RGB", (400, 400)).save(big)
    monkeypatch.setattr(sanitize_capture, "MAX_BYTES", 10**9)
    monkeypatch.setattr(sanitize_capture.config, "MAX_IMAGE_PIXELS", 1000)  # 픽셀 수 상한 초과
    with pytest.raises(sanitize_capture.SanitizeError):
        sanitize_capture.sanitize(big, "web_signup_02.png", tmp_path / "out")


def test_output_over_limit_not_kept(tmp_path, monkeypatch):
    source = tmp_path / "noise.jpg"
    Image.frombytes("RGB", (200, 200), bytes((x * 7919 + y * 104729) % 251 for x in range(200) for y in range(200) for _ in range(3))).save(source, quality=10)
    monkeypatch.setattr(sanitize_capture, "MAX_BYTES", source.stat().st_size + 100)  # 입력은 통과, PNG 출력은 상한 초과
    out = tmp_path / "out"
    with pytest.raises(sanitize_capture.SanitizeError):
        sanitize_capture.sanitize(source, "web_noise_01.png", out)
    assert not (out / "web_noise_01.png").exists()  # 상한 초과 출력은 남기지 않는다


def _out(tmp_path):
    return tmp_path / "out"


@pytest.mark.parametrize("mode", ["RGBA", "LA"])
def test_alpha_input_rejected(tmp_path, mode):
    source = tmp_path / "a.png"
    Image.new(mode, (10, 10), (255, 0, 0, 0) if mode == "RGBA" else (255, 0)).save(source)
    with pytest.raises(sanitize_capture.SanitizeError, match="불투명 단색"):
        sanitize_capture.sanitize(source, "web_alpha_01.png", _out(tmp_path))
    assert not list(_out(tmp_path).glob("*")) if _out(tmp_path).exists() else True


def test_palette_transparency_rejected(tmp_path):
    source = tmp_path / "p.png"
    Image.new("P", (10, 10), 0).save(source, transparency=0)
    with pytest.raises(sanitize_capture.SanitizeError, match="투명"):
        sanitize_capture.sanitize(source, "web_pal_01.png", _out(tmp_path))
    plain = tmp_path / "p2.png"
    Image.new("P", (10, 10), 0).save(plain)
    assert sanitize_capture.sanitize(plain, "web_pal_02.png", _out(tmp_path))["size"] == (10, 10)  # 투명 없는 팔레트는 허용


@pytest.mark.parametrize(("mode", "fmt"), [("I;16", "PNG"), ("1", "PNG"), ("CMYK", "JPEG")])
def test_unsupported_modes_rejected(tmp_path, mode, fmt):
    source = tmp_path / f"m.{fmt.lower()}"
    Image.new(mode, (8, 8)).save(source, format=fmt)
    with pytest.raises(sanitize_capture.SanitizeError):
        sanitize_capture.sanitize(source, "web_mode_01.png", _out(tmp_path))


def test_icc_warns_and_is_removed(tmp_path, capsys):
    from PIL import ImageCms
    source = tmp_path / "icc.png"
    Image.new("RGB", (10, 10), (1, 2, 3)).save(source, icc_profile=ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    result = sanitize_capture.sanitize(source, "web_icc_01.png", _out(tmp_path))
    assert "ICC" in capsys.readouterr().err
    with Image.open(result["path"]) as out:
        assert "icc_profile" not in out.info and not out.info


def test_partial_file_removed_on_save_failure(tmp_path, monkeypatch):
    source = tmp_path / "in.png"
    Image.new("RGB", (10, 10)).save(source)

    def boom(self, fp, format=None, **kw):
        fp.write(b"partial")
        raise RuntimeError("disk")

    monkeypatch.setattr(Image.Image, "save", boom)
    with pytest.raises(RuntimeError):
        sanitize_capture.sanitize(source, "web_fail_01.png", _out(tmp_path))
    assert list(_out(tmp_path).iterdir()) == []  # 부분 파일·임시 파일이 없다


def test_multi_frame_rejected(tmp_path):
    source = tmp_path / "anim.png"
    frames = [Image.new("RGB", (10, 10), (i * 80, 0, 0)) for i in range(3)]
    frames[0].save(source, save_all=True, append_images=frames[1:], duration=50)
    with Image.open(source) as probe:
        assert getattr(probe, "n_frames", 1) > 1
    with pytest.raises(sanitize_capture.SanitizeError, match="다중 프레임"):
        sanitize_capture.sanitize(source, "web_anim_01.png", _out(tmp_path))
