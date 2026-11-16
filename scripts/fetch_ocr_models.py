#!/usr/bin/env python3
"""OCR 모델(검출·한국어 인식)을 backend/models/ 에 1회 내려받는다.

분석 실행 중에는 네트워크를 쓰지 않는다. 이 스크립트만 설치 시점에 한 번 실행한다.
폐쇄망 PC에서는 다른 PC에서 받은 backend/models/ 폴더를 통째로 복사하면 된다.
URL과 SHA-256은 설치된 rapidocr 패키지의 default_models.yaml 에서 읽는다.
"""
from __future__ import annotations

import hashlib
import json
import sys
from importlib import metadata
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "backend" / "models"
WANTED = {
    "ch_PP-OCRv5_det_mobile.onnx": ("PP-OCRv5", "det", "ch_PP-OCRv5_det_mobile"),
    "korean_PP-OCRv5_rec_mobile.onnx": ("PP-OCRv5", "rec", "korean_PP-OCRv5_rec_mobile"),
}


def main() -> None:
    import rapidocr
    import requests

    registry = yaml.safe_load((Path(rapidocr.__file__).parent / "default_models.yaml").read_text(encoding="utf-8"))["onnxruntime"]
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    files: dict[str, str] = {}
    for filename, (version, kind, key) in WANTED.items():
        entry = registry[version][kind][key]
        target = MODELS_DIR / filename
        if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != entry["SHA256"]:
            print(f"downloading {filename} ...")
            response = requests.get(entry["model_dir"], timeout=300)
            response.raise_for_status()
            target.write_bytes(response.content)
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        if digest != entry["SHA256"]:
            target.unlink()
            sys.exit(f"SHA-256 mismatch for {filename}: {digest}")
        files[filename] = digest
    manifest = {"rapidocr": metadata.version("rapidocr"), "onnxruntime": metadata.version("onnxruntime"), "files": files}
    (MODELS_DIR / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"ok: {len(files)} model files in {MODELS_DIR}")


if __name__ == "__main__":
    main()
