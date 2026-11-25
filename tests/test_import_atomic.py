"""import_review_sheet.py 원자성(OCR 없음).

원리: 판정표 가져오기는 모든 검사(항목·묶음·파일 중복)를 끝낸 뒤에만 이미지를 real/ 로 옮기고 judgments.yaml 을 쓴다.
옮기기·쓰기 중간에 실패하면 이미 옮긴 이미지를 원래 자리로 되돌리고 judgments.yaml 은 처음 바이트 그대로 둔다.
(오류 유형 IMPORT-ATOMIC: 검사 전에 이미지를 옮겨, 검사 실패 시 이미지는 real/ 에 있고 판정은 없는 상태가 남던 문제, 2026-11-25)
"""
from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

import pytest
import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
HEADER = "구분,파일,capture_state,블록,블록 제목,규칙,규칙명,검수 판정,메모\n"
NEW = ["--split", "holdout", "--device", "mobile", "--control", "none", "--layout", "modal"]


def _load():
    spec = importlib.util.spec_from_file_location("import_review_sheet", ROOT / "scripts" / "import_review_sheet.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def env(tmp_path, monkeypatch):
    importer = _load()
    real, images = tmp_path / "real", tmp_path / "images"
    real.mkdir()
    images.mkdir()
    judgments = real / "judgments.yaml"
    existing = {"captures": {"old.png": {"split": "dev", "device": "web", "control": "none", "layout": "page",
                                         "expect": [{"block": 1, "title": "t", "rule": "C3-01", "status": "conforming"}]}}}
    judgments.write_text(yaml.safe_dump(existing, allow_unicode=True), encoding="utf-8")
    Image.new("RGB", (8, 8), "white").save(real / "old.png")
    monkeypatch.setattr(importer, "JUDGMENTS", judgments)
    monkeypatch.setattr(importer, "REAL", real)
    return importer, real, images, judgments


def _image(path: Path, color: str) -> None:
    Image.new("RGB", (8, 8), color).save(path)


def _state(real: Path, images: Path, judgments: Path) -> tuple:
    return sorted(p.name for p in real.iterdir()), sorted(p.name for p in images.iterdir()), judgments.read_bytes()


def test_import_atomic_validation_failure_duplicate_page(env, tmp_path):
    """IMPORT-ATOMIC 변형 1: 묶음의 장이 같은 파일(validate_pages 실패) — 이미지를 옮기지 않는다."""
    importer, real, images, judgments = env
    _image(images / "p_a.png", "red")
    before = _state(real, images, judgments)
    sheet = tmp_path / "s.csv"
    sheet.write_text(HEADER + "판정,p_bundle,unknown/unknown,1,제공 동의,C3-01,t,적합,\n", encoding="utf-8-sig")
    with pytest.raises(SystemExit):
        importer.main([str(sheet), "--images", str(images), *NEW, "--bundle", "p_bundle=p_a.png,p_a.png"])
    assert _state(real, images, judgments) == before


def test_import_atomic_validation_failure_file_used_twice(env, tmp_path):
    """IMPORT-ATOMIC 변형 2: 새 묶음이 다른 판정 단위의 파일을 씀(validate_unique_files 실패) — 새 장도 옮기지 않는다."""
    importer, real, images, judgments = env
    _image(images / "q_new.png", "blue")
    before = _state(real, images, judgments)
    sheet = tmp_path / "s.csv"
    sheet.write_text(HEADER + "판정,q_bundle,unknown/unknown,1,광고 수신 동의,C5-02,t,미흡,\n", encoding="utf-8-sig")
    with pytest.raises(SystemExit):
        importer.main([str(sheet), "--images", str(images), *NEW, "--bundle", "q_bundle=q_new.png,old.png"])
    assert _state(real, images, judgments) == before


def test_import_atomic_move_failure_rolls_back(env, tmp_path, monkeypatch):
    """IMPORT-ATOMIC 변형 3: 두 장 중 둘째 장을 옮기다 실패 — 먼저 옮긴 장을 되돌리고 judgments.yaml 은 그대로."""
    importer, real, images, judgments = env
    _image(images / "r_1.png", "green")
    _image(images / "r_2.png", "yellow")
    before = _state(real, images, judgments)
    real_move, calls = shutil.move, []

    def flaky_move(src, dst):
        calls.append(Path(src).name)
        if Path(src).name == "r_2.png":
            raise OSError("디스크 오류(시험)")
        return real_move(src, dst)

    monkeypatch.setattr(importer.shutil, "move", flaky_move)
    sheet = tmp_path / "s.csv"
    sheet.write_text(HEADER + "판정,r_bundle,unknown/unknown,2,개인정보 제3자 제공,B2-01,t,미흡,\n", encoding="utf-8-sig")
    with pytest.raises(OSError):
        importer.main([str(sheet), "--images", str(images), *NEW, "--bundle", "r_bundle=r_1.png,r_2.png"])
    assert "r_2.png" in calls
    assert _state(real, images, judgments) == before


def test_import_atomic_write_failure_rolls_back(env, tmp_path, monkeypatch):
    """IMPORT-ATOMIC 변형 4: 1장 캡처를 옮긴 뒤 judgments.yaml 쓰기 실패 — 이미지를 되돌리고 judgments.yaml 바이트는 처음 그대로."""
    importer, real, images, judgments = env
    _image(images / "s_single.png", "purple")
    before = _state(real, images, judgments)
    original_write = Path.write_text

    def failing_write(self, *args, **kwargs):
        if self == judgments:
            original_write(self, "부분 기록", encoding="utf-8")  # 쓰다 만 상태를 흉내 낸다
            raise OSError("쓰기 실패(시험)")
        return original_write(self, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", failing_write)
    sheet = tmp_path / "s.csv"
    sheet.write_text(HEADER + "판정,s_single.png,unknown,1,[선택] 마케팅 동의,C5-02,t,미흡,\n", encoding="utf-8-sig")
    with pytest.raises(OSError):
        importer.main([str(sheet), "--images", str(images), *NEW])
    assert _state(real, images, judgments) == before


def test_import_atomic_success_still_moves_and_writes(env, tmp_path):
    """정상 가져오기는 그대로: 이미지를 옮기고 sha256 을 옮긴 파일 기준으로 고정한다."""
    importer, real, images, judgments = env
    _image(images / "t_single.png", "orange")
    sheet = tmp_path / "s.csv"
    sheet.write_text(HEADER + "판정,t_single.png,unknown,1,[선택] 마케팅 동의,C5-02,t,미흡,\n", encoding="utf-8-sig")
    importer.main([str(sheet), "--images", str(images), *NEW])
    import hashlib
    entry = yaml.safe_load(judgments.read_text(encoding="utf-8"))["captures"]["t_single.png"]
    assert (real / "t_single.png").is_file() and not (images / "t_single.png").exists()
    assert entry["sha256"] == hashlib.sha256((real / "t_single.png").read_bytes()).hexdigest()
