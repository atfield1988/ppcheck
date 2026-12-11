"""OCR 추상화. 실제 엔진은 RapidOCR(ONNX, 한국어 PP-OCRv5 mobile)이며 모델 파일은 로컬 경로로 고정한다."""
from __future__ import annotations

import hashlib
import json
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

import numpy as np

from app import config

MODEL_FILES = {
    "det": "ch_PP-OCRv5_det_mobile.onnx",
    "rec": "korean_PP-OCRv5_rec_mobile.onnx",
}


@dataclass(frozen=True)
class OcrLine:
    text: str
    bbox: tuple[float, float, float, float]  # x1, y1, x2, y2 (입력 이미지 픽셀)
    confidence: float


class OcrModelMissingError(RuntimeError):
    pass


class OcrProvider(ABC):
    version: str = "unknown"

    def model_files_status(self) -> str | None:
        """모델 파일과 manifest 대조 결과(match·mismatch·missing). 모델 파일이 없는 제공자(테스트용)는 None."""
        return None

    @abstractmethod
    def recognize(self, image: np.ndarray) -> list[OcrLine]:
        """BGR 이미지에서 텍스트 행을 읽는다. 결과는 (y, x) 순으로 정렬한다."""


def sort_lines(lines: Sequence[OcrLine]) -> list[OcrLine]:
    return sorted(lines, key=lambda line: (round(line.bbox[1], 1), round(line.bbox[0], 1), line.text))


def _iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    if width <= 0 or height <= 0:
        return 0.0
    inter = width * height
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter)


def tile_spans(height: int, tile_height: int, overlap: int) -> list[tuple[int, int]]:
    if height <= tile_height:
        return [(0, height)]
    spans, top = [], 0
    while True:
        bottom = min(height, top + tile_height)
        spans.append((top, bottom))
        if bottom >= height:
            return spans
        top = bottom - overlap


def merge_tiled(tiles: list[tuple[int, int, list[OcrLine]]]) -> list[OcrLine]:
    """타일별 결과를 원본 좌표로 옮기고, 타일 경계에서 잘린 행과 겹친 영역의 중복 행을 제거한다."""
    merged: list[OcrLine] = []
    last = len(tiles) - 1
    for index, (top, bottom, lines) in enumerate(tiles):
        for line in lines:
            x1, y1, x2, y2 = line.bbox
            cut_top = index > 0 and y1 <= 2
            cut_bottom = index < last and y2 >= (bottom - top) - 2
            if cut_top or cut_bottom:
                continue
            moved = OcrLine(line.text, (x1, y1 + top, x2, y2 + top), line.confidence)
            duplicate = next((i for i, other in enumerate(merged) if _iou(other.bbox, moved.bbox) > 0.5), None)
            if duplicate is None:
                merged.append(moved)
            elif moved.confidence > merged[duplicate].confidence:
                merged[duplicate] = moved
    return sort_lines(merged)


class RapidOcrProvider(OcrProvider):
    def __init__(self, models_dir: Path | None = None) -> None:
        self.models_dir = Path(models_dir or config.MODELS_DIR)
        self._engine = None
        self._lock = threading.Lock()
        self.version = self._model_version()
        self._model_files_status: str | None = None

    def model_files_status(self) -> str:
        """모델 파일 바이트의 SHA-256 을 manifest.json 과 대조한다(처음 한 번 계산, S6-02, 2026-12-11 사용자 결정 ④). 불일치여도 실패시키지 않는다 —
        분석 안내(notices)에 남긴다."""
        if self._model_files_status is None:
            manifest = self.models_dir / "manifest.json"
            expected = json.loads(manifest.read_text(encoding="utf-8")).get("files", {}) if manifest.is_file() else {}
            status = "match" if expected else "missing"
            for name in MODEL_FILES.values():
                path = self.models_dir / name
                if not path.is_file() or name not in expected:
                    status = "missing"
                    break
                if hashlib.sha256(path.read_bytes()).hexdigest() != expected[name]:
                    status = "mismatch"
            self._model_files_status = status
        return self._model_files_status

    def _paths(self) -> dict[str, Path]:
        paths = {key: self.models_dir / name for key, name in MODEL_FILES.items()}
        missing = [str(path) for path in paths.values() if not path.is_file()]
        if missing:
            raise OcrModelMissingError("OCR 모델 파일이 없습니다. `python scripts/fetch_ocr_models.py` 를 먼저 실행하세요: " + ", ".join(missing))
        return paths

    def _model_version(self) -> str:
        manifest = self.models_dir / "manifest.json"
        if manifest.is_file():
            data = json.loads(manifest.read_text(encoding="utf-8"))
            digest = hashlib.sha256(json.dumps(data.get("files", {}), sort_keys=True).encode("utf-8")).hexdigest()[:12]
            return f"rapidocr-{data.get('rapidocr', '?')}/onnxruntime-{data.get('onnxruntime', '?')}/PP-OCRv5-korean-mobile/{digest}"
        return "rapidocr/PP-OCRv5-korean-mobile/unverified"

    def _load(self):
        if self._engine is None:
            from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR

            paths = self._paths()
            self._engine = RapidOCR(params={
                "Global.log_level": "error",
                "Global.text_score": 0.3,
                # 방향 분류기는 끈다. 중국어로 학습된 분류기가 한글 행을 180도 뒤집힌 것으로 오판해 인식을 망친다.
                # 화면 캡처는 항상 정방향이고, 사진의 회전은 EXIF로 먼저 바로잡는다.
                "Global.use_cls": False,
                "Det.ocr_version": OCRVersion.PPOCRV5,
                "Det.model_type": ModelType.MOBILE,
                "Det.model_path": str(paths["det"]),
                "Rec.lang_type": LangRec.KOREAN,
                "Rec.ocr_version": OCRVersion.PPOCRV5,
                "Rec.model_type": ModelType.MOBILE,
                "Rec.model_path": str(paths["rec"]),
            })
        return self._engine

    def _run(self, image: np.ndarray) -> list[OcrLine]:
        result = self._load()(image)
        if result is None or result.boxes is None:
            return []
        lines = []
        for box, text, score in zip(result.boxes, result.txts, result.scores):
            points = np.asarray(box, dtype=float)
            bbox = (float(points[:, 0].min()), float(points[:, 1].min()), float(points[:, 0].max()), float(points[:, 1].max()))
            if text and text.strip():
                lines.append(OcrLine(text.strip(), tuple(round(value, 1) for value in bbox), round(float(score), 4)))
        return sort_lines(lines)

    def recognize(self, image: np.ndarray) -> list[OcrLine]:
        cfg = config.thresholds()["ocr"]
        height, width = image.shape[:2]
        with self._lock:
            if height <= width * cfg["tile_aspect_trigger"]:
                return self._run(image)
            tiles = [(top, bottom, self._run(image[top:bottom])) for top, bottom in tile_spans(height, cfg["tile_height_px"], cfg["tile_overlap_px"])]
        return merge_tiled(tiles)


class FakeOcrProvider(OcrProvider):
    """테스트용. 고정된 행 목록 또는 image -> 행 목록 함수를 돌려준다."""

    version = "fake-ocr-1"

    def __init__(self, lines: Sequence[OcrLine] | Callable[[np.ndarray], Sequence[OcrLine]]) -> None:
        self._lines = lines
        self.calls = 0

    def recognize(self, image: np.ndarray) -> list[OcrLine]:
        self.calls += 1
        lines = self._lines(image) if callable(self._lines) else self._lines
        return sort_lines(list(lines))


_provider: OcrProvider | None = None


def get_provider() -> OcrProvider:
    global _provider
    if _provider is None:
        _provider = RapidOcrProvider()
    return _provider


def set_provider(provider: OcrProvider | None) -> None:
    global _provider
    _provider = provider
