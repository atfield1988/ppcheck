"""OCR 추상화. 실제 엔진은 RapidOCR(ONNX, 한국어 PP-OCRv5 mobile)이며 모델 파일은 로컬 경로로 고정한다."""
from __future__ import annotations

import hashlib
import json
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, NamedTuple, Sequence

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


class OcrLines(list):
    """읽은 줄(OcrLine) 목록. lost 는 글자 자리로 찾았지만 글자를 읽지 못했거나 신뢰도가 아주 낮아(ocr.text_score_min 미만) 버린 줄의 자리다(PAGE-READING)."""

    def __init__(self, lines: Sequence[OcrLine] = (), lost: Sequence[tuple[float, float, float, float]] = ()) -> None:
        super().__init__(lines)
        self.lost = [tuple(box) for box in lost]


class OcrModelMissingError(RuntimeError):
    pass


class OcrProvider(ABC):
    version: str = "unknown"

    def model_files_status(self) -> str | None:
        """모델 파일과 manifest 대조 결과(match·mismatch·missing). 모델 파일이 없는 제공자(테스트용)는 None."""
        return None

    @abstractmethod
    def recognize(self, image: np.ndarray) -> list[OcrLine]:
        """BGR 이미지에서 텍스트 행을 읽는다. 결과는 (y, x) 순으로 정렬한다. 버린 줄을 아는 제공자는 OcrLines 를 돌려준다."""


def sort_lines(lines: Sequence[OcrLine]) -> list[OcrLine]:
    return sorted(lines, key=lambda line: (round(line.bbox[1], 1), round(line.bbox[0], 1), line.text))


def _shared(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    """두 상자가 가로·세로로 겹친 정도(각각 작은 쪽 길이에 대한 비율 중 작은 값). 한쪽은 한 상자, 다른 쪽은 두 상자로 읽었거나 한쪽이 잘렸어도 같은 줄인 것을 안다."""
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    if width <= 0 or height <= 0:
        return 0.0
    return min(width / min(a[2] - a[0], b[2] - b[0]), height / min(a[3] - a[1], b[3] - b[1]))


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


class Piece(NamedTuple):
    """겹쳐 찍힌(읽은) 두 그림 중 한쪽에서 나온 줄. bbox 는 이어 붙인 좌표, cut 은 그 그림의 경계에서 잘렸는가."""
    bbox: tuple[float, float, float, float]
    confidence: float
    cut: bool
    item: Any


def _better(upper: list[Piece], lower: list[Piece]) -> list[Piece]:
    """같은 자리를 두 그림에서 읽은 결과 중 남길 쪽: 잘리지 않은 쪽, 둘 다 온전하면 신뢰도가 높은 쪽, 둘 다 잘렸으면 넓게 읽은 쪽."""
    cut = [any(piece.cut for piece in side) for side in (upper, lower)]
    if cut[0] != cut[1]:
        return lower if cut[0] else upper
    if cut[0]:
        area = [sum((piece.bbox[2] - piece.bbox[0]) * (piece.bbox[3] - piece.bbox[1]) for piece in side) for side in (upper, lower)]
        return lower if area[1] > area[0] else upper
    mean = [round(sum(piece.confidence for piece in side) / len(side), 4) for side in (upper, lower)]
    return lower if mean[1] > mean[0] else upper


def merge_overlap(upper: list[Piece], lower: list[Piece]) -> list[Piece]:
    """겹친 두 그림의 줄을 합친다. 같은 자리의 글은 한 번만 남긴다 — 겹치는 줄끼리 한 묶음으로 모아(한쪽은 한 상자, 다른 쪽은 두 상자로 읽었을 수 있다) 묶음째 한쪽을 고른다."""
    kept: list[Piece] = []
    upper, lower = list(upper), list(lower)
    while lower:
        below, above, grown = [lower.pop(0)], [], True
        while grown:
            more = [piece for piece in upper if any(_shared(piece.bbox, other.bbox) > 0.5 for other in below)]
            upper = [piece for piece in upper if not any(piece is other for other in more)]
            above += more
            joined = [piece for piece in lower if any(_shared(piece.bbox, other.bbox) > 0.5 for other in above)]
            lower = [piece for piece in lower if not any(piece is other for other in joined)]
            below += joined
            grown = bool(more or joined)
        kept += _better(above, below) if above else below
    return [*upper, *kept]


def merge_tiled(tiles: list[tuple[int, int, list[OcrLine]]]) -> OcrLines:
    """타일별 결과를 원본 좌표로 옮기고, 겹친 영역에서 두 번 읽은 글을 한 번만 남긴다. 경계에서 잘린 줄은 온전히 읽은 쪽이 있으면 그쪽을 쓰고, 어느 쪽도 온전히 읽지
    못했으면 버리지 않는다(LARGE-CAPTURE-TILES, 외부 감사 검증 IA-13)."""
    merged: list[Piece] = []
    lost: list[tuple[float, float, float, float]] = []
    last = len(tiles) - 1
    for index, (top, bottom, lines) in enumerate(tiles):
        pieces = []
        for line in lines:
            x1, y1, x2, y2 = line.bbox
            moved = OcrLine(line.text, (x1, y1 + top, x2, y2 + top), line.confidence)
            pieces.append(Piece(moved.bbox, line.confidence, (index > 0 and y1 <= 2) or (index < last and y2 >= (bottom - top) - 2), moved))
        merged = merge_overlap(merged, pieces)
        for x1, y1, x2, y2 in getattr(lines, "lost", ()):
            box = (x1, y1 + top, x2, y2 + top)
            if not any(_shared(box, other) > 0.5 for other in lost):
                lost.append(box)
    # 겹쳐 읽은 다른 조각에서 읽힌 자리는 버린 줄이 아니다
    return OcrLines(sort_lines([piece.item for piece in merged]), [box for box in lost if not any(_shared(box, piece.bbox) > 0.5 for piece in merged)])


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
                # 엔진이 말없이 버리지 않게 모두 받고, _run 이 ocr.text_score_min 미만을 세면서 버린다(PAGE-READING)
                "Global.text_score": 0.0,
                # 엔진은 긴 변이 이 값을 넘는 그림을 줄여서 읽는다(기본 2,000 — 작은 글씨를 놓친다). 큰 캡처는 recognize 가 나눠 주므로 줄이지 않는다(LARGE-CAPTURE-TILES).
                "Global.max_side_len": config.MAX_IMAGE_PIXELS,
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

    def _run(self, image: np.ndarray) -> OcrLines:
        result = self._load()(image)
        if result is None or result.boxes is None:
            return OcrLines()
        lines, lost, least = [], [], config.thresholds()["ocr"]["text_score_min"]
        for box, text, score in zip(result.boxes, result.txts, result.scores):
            points = np.asarray(box, dtype=float)
            bbox = (float(points[:, 0].min()), float(points[:, 1].min()), float(points[:, 0].max()), float(points[:, 1].max()))
            if text and text.strip() and score >= least:
                lines.append(OcrLine(text.strip(), tuple(round(value, 1) for value in bbox), round(float(score), 4)))
            else:
                lost.append(tuple(round(value, 1) for value in bbox))
        return OcrLines(sort_lines(lines), lost)

    def recognize(self, image: np.ndarray) -> OcrLines:
        """긴 변이 tile_long_side_px 를 넘거나 폭보다 tile_aspect_trigger 배 넘게 길면 위아래로 나눠 원래 크기로 읽는다. 폭은 나누지 않는다(글줄이 세로로 잘린다)."""
        cfg = config.thresholds()["ocr"]
        height, width = image.shape[:2]
        with self._lock:
            if max(height, width) <= cfg["tile_long_side_px"] and height <= width * cfg["tile_aspect_trigger"]:
                return self._run(image)
            tile_height = max(2 * cfg["tile_overlap_px"], min(cfg["tile_height_px"], cfg["tile_max_pixels"] // width))   # 메모리는 조각 넓이에 비례한다
            tiles = [(top, bottom, self._run(image[top:bottom])) for top, bottom in tile_spans(height, tile_height, cfg["tile_overlap_px"])]
        return merge_tiled(tiles)


class FakeOcrProvider(OcrProvider):
    """테스트용. 고정된 행 목록 또는 image -> 행 목록 함수를 돌려준다."""

    version = "fake-ocr-1"

    def __init__(self, lines: Sequence[OcrLine] | Callable[[np.ndarray], Sequence[OcrLine]]) -> None:
        self._lines = lines
        self.calls = 0

    def recognize(self, image: np.ndarray) -> OcrLines:
        self.calls += 1
        lines = self._lines(image) if callable(self._lines) else self._lines
        return OcrLines(sort_lines(list(lines)), getattr(lines, "lost", ()))


_provider: OcrProvider | None = None


def get_provider() -> OcrProvider:
    global _provider
    if _provider is None:
        _provider = RapidOcrProvider()
    return _provider


def set_provider(provider: OcrProvider | None) -> None:
    global _provider
    _provider = provider
