"""픽셀 계측: 4대 시각 강조 속성, 체크박스·토글 상태, 수평 구분선.

모든 수치는 thresholds.yaml 을 따른다. 측정값은 소수 4자리로 반올림해 결정론을 유지한다.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from statistics import median
from typing import Any, Callable, Sequence

import cv2
import numpy as np

BBox = tuple[float, float, float, float]


def r4(value: float) -> float:
    return round(float(value), 4)


def to_lab(bgr: np.ndarray) -> np.ndarray:
    """실제 CIE Lab 단위(L 0~100)."""
    return cv2.cvtColor(np.ascontiguousarray(bgr).astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)


def delta_e(a: Sequence[float], b: Sequence[float]) -> float:
    return float(np.sqrt(sum((float(x) - float(y)) ** 2 for x, y in zip(a, b))))


def _border_median(lab: np.ndarray) -> np.ndarray:
    border = np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])
    return np.median(border, axis=0)


def _dominant_color(lab: np.ndarray) -> np.ndarray:
    """가장 많이 나오는 색(=배경). 테두리 화소는 줄 간격이 좁으면 이웃 줄 글자에 걸리므로 쓰지 않는다."""
    pixels = lab.reshape(-1, 3)
    keys = (np.round(pixels[:, 0] / 4.0).astype(np.int64) << 16) + (np.round(pixels[:, 1] / 8.0).astype(np.int64) + 64 << 8) + (np.round(pixels[:, 2] / 8.0).astype(np.int64) + 64)
    values, counts = np.unique(keys, return_counts=True)
    return np.median(pixels[keys == values[int(np.argmax(counts))]], axis=0)


def _foreground(lab: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """배경(최빈색)과의 색 거리로 전경 마스크를 만든다. 다크 모드에서도 같은 식이 성립한다."""
    background = _dominant_color(lab)
    distance = np.sqrt(((lab - background) ** 2).sum(axis=2))
    peak = float(distance.max())
    if peak < 12.0:
        return np.zeros(distance.shape, dtype=bool), distance, background
    scaled = np.clip(distance / peak * 255.0, 0, 255).astype(np.uint8)
    level, _ = cv2.threshold(scaled, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return distance >= max(12.0, level / 255.0 * peak), distance, background


def page_theme(image: np.ndarray, cfg: dict[str, Any]) -> dict[str, Any]:
    """페이지(자산) 단위 어두운 배경 감지. 판정에는 쓰지 않고 '지원 범위 밖(다크 모드)' 안내에만 쓴다.

    배경 = 페이지 최빈색(고정 간격 표본), 전경 = 그 배경과 색 거리로 가른 글자 화소의 명도 중앙값.
    배경 명도가 상한 미만이고 전경보다 어두우면(다크 모드 정의: 배경 명도 < 전경 명도) 어두운 배경이다.
    """
    step = max(1, int(cfg["sample_step_px"]))
    lab = to_lab(np.ascontiguousarray(image[::step, ::step]))
    mask, _, background = _foreground(lab)
    background_l = r4(background[0])
    foreground_l = r4(float(np.median(lab[..., 0][mask]))) if mask.any() else None
    dark = background_l < float(cfg["dark_background_lightness_max"]) and foreground_l is not None and background_l < foreground_l
    return {"background_lightness": background_l, "foreground_lightness": foreground_l, "dark_background": bool(dark)}


@dataclass
class LineMetrics:
    font_height_px: float = 0.0
    stroke_ratio: float = 0.0  # 획 두께 / 글자 높이
    text_lab: tuple[float, float, float] = (0.0, 0.0, 0.0)
    background_lab: tuple[float, float, float] = (100.0, 0.0, 0.0)
    has_underline: bool = False


SCALE = 3  # 획 두께를 안정적으로 재기 위한 확대 배율(양자화 오차 감소)


def measure_line(image: np.ndarray, bbox: BBox, cfg: dict[str, Any]) -> LineMetrics:
    height, width = image.shape[:2]
    x1, y1, x2, y2 = (int(round(v)) for v in bbox)
    box_h = max(1, y2 - y1)
    pad_x = int(box_h * 0.25) + 4
    ex1, ex2 = max(0, x1 - pad_x), min(width, x2 + pad_x)
    ey1, ey2 = max(0, y1 - 2), min(height, y2 + int(box_h * 0.35) + 2)
    if ex2 - ex1 < 4 or ey2 - ey1 < 4:
        return LineMetrics()
    crop = cv2.resize(np.ascontiguousarray(image[ey1:ey2, ex1:ex2]), None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_CUBIC)
    lab = to_lab(crop)
    mask, distance, background = _foreground(lab)
    metrics = LineMetrics(background_lab=tuple(r4(v) for v in background))
    if not mask.any():
        return metrics

    left, right = (x1 - ex1) * SCALE, (x2 - ex1) * SCALE
    body = mask[: (y2 - ey1) * SCALE, left:right]
    columns = np.flatnonzero(body.any(axis=0) & (body.mean(axis=0) < 0.9)) if body.size else np.array([], dtype=int)
    if columns.size == 0:
        return metrics
    ink_left, ink_right = left + int(columns[0]), left + int(columns[-1]) + 1
    ink_width = max(1, ink_right - ink_left)

    # 밑줄: 글자 폭의 80% 이상을 덮고 글자 폭 밖으로는 이어지지 않는 얇은 가로선.
    # OCR 박스는 아래 여백이 들쭉날쭉해서 '박스 하단 15%'만 보면 놓친다. 박스 높이의 (1 - 3×15%) 지점부터 아래 여유분까지 훑는다.
    # 밑줄은 글자보다 옅게 렌더링되는 일이 많아 글자용 Otsu 마스크가 아니라 느슨한 기준을 쓴다.
    glyph_bottom = mask.shape[0]
    if cfg.get("underline_enabled", True) and ink_width >= box_h * SCALE * 0.5:
        faint = distance >= max(10.0, float(distance.max()) * 0.25)
        row_fill = faint[:, ink_left:ink_right].sum(axis=1) / ink_width
        zone_top = ((y2 - ey1) - int(round(box_h * cfg["underline_bottom_ratio"] * 3))) * SCALE
        gap = 3 * SCALE
        outside = np.concatenate([faint[:, :max(0, ink_left - gap)], faint[:, min(faint.shape[1], ink_right + gap):]], axis=1)
        max_thickness = max(3, int(round(box_h * 0.15))) * SCALE
        row = max(0, zone_top)
        while row < faint.shape[0]:
            if row_fill[row] < cfg["underline_min_width_ratio"]:
                row += 1
                continue
            end = row
            while end + 1 < faint.shape[0] and row_fill[end + 1] >= cfg["underline_min_width_ratio"]:
                end += 1
            spill = outside[row:end + 1].mean() if outside.shape[1] else 0.0
            # 밑줄은 글자 사이에서도 끊기지 않는다. 받침의 가로획(목, 적, 일 …)은 글자 사이에 틈이 있다.
            band = faint[row:end + 1, ink_left:ink_right].any(axis=0).astype(np.uint8)
            edges = np.flatnonzero(np.diff(np.concatenate([[0], band, [0]])))
            longest = int((edges[1::2] - edges[::2]).max()) if edges.size else 0
            if end - row + 1 <= max_thickness and spill < 0.2 and longest >= ink_width * cfg["underline_min_width_ratio"]:
                metrics.has_underline = True
                glyph_bottom = min(glyph_bottom, row)
                break
            row = end + 1

    # 글자 계측은 OCR bbox 의 세로 범위 안에서만 한다(아래로 넓힌 영역은 밑줄 탐지 전용: 다음 줄이 섞이지 않게).
    glyph_bottom = min(glyph_bottom, (y2 - ey1) * SCALE)
    glyph = mask[:glyph_bottom, ink_left:ink_right].copy()
    if glyph.size:
        glyph[glyph.mean(axis=1) >= 0.9, :] = False  # 표의 가로 테두리
        glyph[:, glyph.mean(axis=0) >= 0.9] = False  # 표의 세로 테두리
    rows = np.flatnonzero(glyph.any(axis=1))
    if rows.size == 0:
        return metrics
    # 쉼표·괄호·받침 꼬리처럼 듬성한 행은 글자 높이에서 뺀다(행마다 문장부호 유무로 높이가 달라지는 것 방지).
    # 줄 간격이 좁으면 계측 영역 끝에 이웃 줄 글자의 끝이 걸린다. 빈 행으로 나뉜 잉크 덩어리 중 가장 큰 것만 이 줄로 본다.
    inked = glyph.any(axis=1)
    runs, start = [], None
    for index, value in enumerate(np.append(inked, False)):
        if value and start is None:
            start = index
        elif not value and start is not None:
            runs.append((start, index))
            start = None
    merged_runs: list[list[int]] = []
    for run_start, run_end in runs:
        if merged_runs and run_start - merged_runs[-1][1] <= SCALE:  # 1px 이하 틈은 같은 줄(자모 사이)
            merged_runs[-1][1] = run_end
        else:
            merged_runs.append([run_start, run_end])
    run_start, run_end = max(merged_runs, key=lambda run: int(glyph[run[0]:run[1]].sum()))
    glyph = glyph[run_start:run_end]
    profile = glyph.sum(axis=1)
    strong = np.flatnonzero(profile >= profile.max() * 0.2)
    top = run_start + int(strong[0])
    glyph = glyph[int(strong[0]):int(strong[-1]) + 1]
    font_height = glyph.shape[0]
    contours, _ = cv2.findContours(glyph.astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    perimeter = sum(cv2.arcLength(contour, True) for contour in contours)
    stroke_width = 2.0 * float(glyph.sum()) / perimeter if perimeter > 0 else 0.0

    core_distance = distance[top:top + font_height, ink_left:ink_right]
    core_lab = lab[top:top + font_height, ink_left:ink_right]
    cutoff = np.percentile(core_distance[glyph], 60)
    core = core_lab[glyph & (core_distance >= cutoff)]
    metrics.font_height_px = r4(font_height / SCALE)
    metrics.stroke_ratio = r4(stroke_width / font_height)
    metrics.text_lab = tuple(r4(v) for v in np.median(core, axis=0))
    return metrics


def emphasis_features(metrics: LineMetrics, baseline: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    """블록 본문 기준선(baseline)에 대한 상대값으로 4대 강조 속성을 판정한다. 임계값은 저장하는 값(반올림한 값)과 비교한다(ROUNDED-COMPARE, 2026-12-24)."""
    scale = r4(metrics.font_height_px / baseline["font_height"]) if baseline["font_height"] else 1.0
    taller = r4(metrics.font_height_px - baseline["font_height"])
    stroke = r4(metrics.stroke_ratio / baseline["stroke_ratio"]) if baseline["stroke_ratio"] else 1.0
    color = r4(delta_e(metrics.text_lab, baseline["text_lab"])) if metrics.font_height_px else 0.0
    background = r4(delta_e(metrics.background_lab, baseline["background_lab"]) / 100.0) if metrics.font_height_px else 0.0   # 글자를 재지 못한 자리(가림 상자 등)의 색은 강조가 아니다
    # 작은 글씨(저해상도 캡처)에서는 1~2px 계측 오차만으로 비율이 넘으므로 절대 차이도 함께 요구한다.
    is_larger = scale >= cfg["font_scale_ratio_min"] and taller >= cfg["font_scale_min_delta_px"]
    is_bold = stroke >= cfg["stroke_density_ratio_min"]
    color_highlight = color >= cfg["color_distance_min"] or background >= cfg["background_contrast_min"]
    has_underline = bool(metrics.has_underline)
    # 하나하나는 약해도 두 가지 이상이 함께 나타나면(조금 크고 + 조금 굵고 + 조금 진함) 사람 눈에는 강조다.
    # 약한 색 신호는 더 진하거나 채도가 높은 쪽만 센다(연한 회색은 강조가 아님, thresholds 1.0.8).
    stronger = metrics.text_lab[0] <= baseline["text_lab"][0] or r4(_chroma(metrics.text_lab) - _chroma(baseline["text_lab"])) >= cfg.get("soft_color_chroma_min", 0)
    soft = [scale >= cfg["soft_scale_min"] and taller >= cfg["font_scale_min_delta_px"] - 1, stroke >= cfg["soft_stroke_min"], color >= cfg["soft_color_min"] and stronger]
    combined = sum(soft) >= cfg["soft_min_signals"]
    return {
        "font_height_px": r4(metrics.font_height_px),
        "font_scale_ratio": scale,
        "stroke_density": stroke,
        "color_distance": color,
        "has_underline": has_underline,
        "is_larger": bool(is_larger),
        "is_bold": bool(is_bold),
        "color_highlight": bool(color_highlight),
        "combined_emphasis": bool(combined),
        "is_emphasized": bool(is_larger or is_bold or color_highlight or has_underline or combined),
    }


def baseline_of(metrics: Sequence[LineMetrics]) -> dict[str, Any]:
    valid = [item for item in metrics if item.font_height_px > 0]
    if not valid:
        return {"font_height": 0.0, "stroke_ratio": 0.0, "text_lab": (0.0, 0.0, 0.0), "background_lab": (100.0, 0.0, 0.0)}
    return {
        "font_height": median(item.font_height_px for item in valid),
        "stroke_ratio": median(item.stroke_ratio for item in valid),
        "text_lab": tuple(median(item.text_lab[i] for item in valid) for i in range(3)),
        "background_lab": tuple(median(item.background_lab[i] for item in valid) for i in range(3)),
    }


def with_plain_colour(baseline: dict[str, Any], plain: Sequence[LineMetrics], cfg: dict[str, Any]) -> dict[str, Any]:
    """기준 글자색·배경색을 보통 줄(plain — 강조 후보를 뺀 본문 문장 줄)의 색으로 바꾼 기준선(BASELINE-CANDIDATE-COLOUR, 2026-12-24).

    줄이 적은 화면에서 중요한 내용을 색으로 강조하면 줄 전체의 중앙값이 강조 색 쪽으로 밀린다. 크기·굵기는 줄이 적으면 계측 흔들림이 커서 바꾸지 않는다.
    보통 줄끼리 색이 다르면 다른 줄들과 가장 가까운 색, 그래도 갈리면 채도가 낮은 쪽을 쓴다. 보통 줄도 강조돼 있을 수 있으므로 고른 색의 채도가
    기준선보다 soft_color_chroma_min 이상 높으면 바꾸지 않고, 보통 줄이 하나뿐이면 채도가 그만큼 낮을 때만 바꾼다."""
    gap = cfg["soft_color_chroma_min"]
    result = dict(baseline)
    for key in ("text_lab", "background_lab"):
        colours = [getattr(item, key) for item in plain if item.font_height_px > 0]
        if not colours:
            continue
        chosen = min(colours, key=lambda lab: (r4(sum(delta_e(lab, other) for other in colours)), _chroma(lab) // gap, delta_e(lab, baseline[key])))
        less = r4(_chroma(baseline[key]) - _chroma(chosen))
        if less >= gap or (len(colours) > 1 and less > -gap):
            result[key] = chosen
    return result


def _chroma(lab: Sequence[float]) -> float:
    return (lab[1] ** 2 + lab[2] ** 2) ** 0.5


def edge_bands(image: np.ndarray, cfg: dict[str, Any]) -> tuple[float, float]:
    """이미지 위·아래 가장자리에 붙은 시스템 띠 후보의 범위 (위 띠 끝 y, 아래 띠 시작 y). 없으면 (0, 높이).

    띠 = 가장자리 행부터 양 끝 여백 열(폭의 edge_margin_ratio)의 명도가 한결같이(edge_tolerance 이내) 이어지는 구간이고,
    그 명도가 화면 배경(최빈 명도)보다 min_darker 이상 어두우며 높이가 폭의 max_height_ratio 이하인 것이다.
    위치·구조만 본다(글자는 보지 않는다 — 한글 행 보호는 layout_cluster.extract_page 가 한다). 휴대폰 상태바·내비게이션 바·
    브라우저 주소창이 여기에 해당하고, 회색 화면 위 흰 패널처럼 화면보다 밝은 띠는 해당하지 않는다.
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.int16)
    height, width = gray.shape
    margin = max(2, int(width * float(cfg["edge_margin_ratio"])))
    edge = np.concatenate([gray[:, :margin], gray[:, -margin:]], axis=1)
    edge_mean, edge_spread = edge.mean(axis=1), edge.max(axis=1) - edge.min(axis=1)
    counts = np.bincount(gray.ravel(), minlength=256)
    page = int(np.argmax(counts))
    tolerance, limit = float(cfg["edge_tolerance"]), int(width * float(cfg["max_height_ratio"]))

    def run(rows: Sequence[int]) -> int:
        first = float(edge_mean[rows[0]])
        if page - first < float(cfg["min_darker"]):
            return 0
        length = 0
        for y in rows:
            if abs(float(edge_mean[y]) - first) > tolerance or float(edge_spread[y]) > tolerance:
                break
            length += 1
        return length if length <= limit else 0

    top = run(range(height))
    bottom = run(range(height - 1, -1, -1))
    return float(top), float(height - bottom)


@dataclass
class Control:
    bbox: BBox
    control_type: str  # checkbox | round | toggle | check_icon
    checked: bool | None
    fill_density: float
    saturation: float
    extra: dict[str, Any] = field(default_factory=dict)


def _contains(outer: BBox, inner: BBox, margin: float = 2.0) -> bool:
    return outer[0] - margin <= inner[0] and outer[1] - margin <= inner[1] and outer[2] + margin >= inner[2] and outer[3] + margin >= inner[3]


def _is_separate_from_text(image: np.ndarray, candidate: BBox, text_box: BBox) -> bool:
    """텍스트 bbox 안에 들어온 후보가 글자의 일부(ㅇ, ㅁ, O, 0)가 아니라 떨어져 있는 컨트롤인지 확인한다."""
    cx1, cy1, cx2, cy2 = (int(round(v)) for v in candidate)
    tx1, _, tx2, _ = (int(round(v)) for v in text_box)
    side = max(1, cx2 - cx1)
    need = max(3, int(side * 0.3))  # 체크박스와 라벨 사이 여백(실측 6px/16px)
    center = (cx1 + cx2) / 2
    at_left = center < tx1 + (text_box[3] - text_box[1]) * 1.3
    at_right = center > tx2 - (text_box[3] - text_box[1]) * 1.3
    if not (at_left or at_right):
        return False
    strip = image[cy1:cy2, cx2 + 1:cx2 + 1 + need] if at_left else image[cy1:cy2, max(0, cx1 - 1 - need):max(0, cx1 - 1)]
    if strip.size == 0:
        return True
    lab = to_lab(strip)
    background = to_lab(image[max(0, cy1 - 3):cy1, cx1:cx2]) if cy1 >= 3 else lab
    reference = np.median(background.reshape(-1, 3), axis=0)
    return float((np.sqrt(((lab - reference) ** 2).sum(axis=2)) > 25).mean()) < 0.03


def classify_control(image: np.ndarray, bbox: BBox, control_type: str, cfg: dict[str, Any]) -> Control:
    height, width = image.shape[:2]
    x1, y1, x2, y2 = (int(round(v)) for v in bbox)
    w, h = x2 - x1, y2 - y1
    ring = 3
    outer = image[max(0, y1 - ring):min(height, y2 + ring), max(0, x1 - ring):min(width, x2 + ring)]
    reference = _border_median(to_lab(outer))
    shrink_x, shrink_y = max(2, int(w * 0.24)), max(2, int(h * 0.24))
    interior = image[y1 + shrink_y:y2 - shrink_y, x1 + shrink_x:x2 - shrink_x]
    if interior.size == 0:
        return Control(bbox, control_type, None, 0.0, 0.0)
    lab = to_lab(interior)
    ink = np.sqrt(((lab - reference) ** 2).sum(axis=2)) > 10.0
    density = r4(float(ink.mean()))   # 임계값은 저장하는 값(반올림한 값)과 비교한다(ROUNDED-COMPARE)
    hsv = cv2.cvtColor(np.ascontiguousarray(interior), cv2.COLOR_BGR2HSV)
    saturation = r4(float(hsv[:, :, 1][ink].mean() / 255.0)) if ink.any() else 0.0
    contrast = r4(float(abs(lab[:, :, 0][ink].mean() - reference[0]) / 100.0)) if ink.any() else 0.0

    filled_min, margin = cfg["checked_fill_density_min"], cfg["ambiguous_margin"]
    if control_type == "toggle":
        body = np.ascontiguousarray(image[y1:y2, x1:x2])
        whole = cv2.cvtColor(body, cv2.COLOR_BGR2HSV)
        saturation = r4(float(whole[:, :, 1].mean() / 255.0))
        # 색만으로 판정하므로 '꺼짐'은 연한 무채색 트랙일 때만 확정한다(R3 판독 2026-11-24). 진한 무채색(검정·진회색 켜짐 디자인)·
        # 옅은 유채색(흐린 켜짐·옅은 색 꺼짐)은 판정 불가로 둔다. 꺼짐을 잘못 확신하면 사전 선택(CMN-05-02)을 놓친다.
        body_lab = to_lab(body)
        body_ink = np.sqrt(((body_lab - reference) ** 2).sum(axis=2)) > 10.0
        lightness = r4(float(np.median(body_lab[:, :, 0][body_ink])) if body_ink.any() else float(reference[0]))
        if saturation >= cfg["checked_saturation_min"]:
            checked = True
        elif saturation <= cfg["toggle_off_saturation_max"] and lightness >= cfg["toggle_off_lightness_min"]:
            checked = False
        else:
            checked = None
    elif density < r4(filled_min - margin):
        checked = False
    elif density < filled_min:
        checked = None
    elif saturation >= cfg["checked_saturation_min"]:
        checked = True
    elif saturation <= cfg["unchecked_saturation_max"] and contrast >= cfg["achromatic_checked_contrast_min"]:
        checked = True  # 무채색 진한 체크 표시
    else:
        checked = None  # 옅은 회색 채움 등: 선택/비활성 구분 불가
    return Control(bbox, control_type, checked, density, saturation, {"contrast": contrast, "solid": control_type != "toggle" and _is_solid(to_lab(image[y1:y2, x1:x2]), lab, reference)})


def _is_solid(body: np.ndarray, interior: np.ndarray, reference: np.ndarray) -> bool:
    """속까지 한 색으로 채운 사각형·원('■'·'●')인가(FILLED-BULLET). body: 후보 전체, interior: 안쪽 영역, reference: 바탕색.

    채운 색 = 안쪽 색의 중앙값. 가운데 가로줄·세로줄의 잉크 양 끝 사이와 안쪽 영역에 채운 색보다 바탕색에 가까운 화소가 없어야 한다
    — 흰 ✓, 라디오의 테두리와 점 사이 틈, 빈 칸은 모두 여기서 빠진다."""
    fill = np.median(interior.reshape(-1, 3), axis=0)
    limit = float(np.sqrt(((fill - reference) ** 2).sum())) / 2
    if limit <= 5.0:
        return False   # 안쪽이 바탕색이다(빈 칸)
    away = np.sqrt(((body - fill) ** 2).sum(axis=2)) > limit
    for line in (away[away.shape[0] // 2], away[:, away.shape[1] // 2]):
        ink = np.flatnonzero(~line)
        if ink.size == 0 or line[ink[0]:ink[-1] + 1].any():
            return False
    return not (np.sqrt(((interior - fill) ** 2).sum(axis=2)) > limit).any()


def _frame_shape(lab: np.ndarray, box: tuple[int, int, int, int], cfg: dict[str, Any]) -> str | None:
    """컨트롤의 테두리는 네 변 모두에서 끊기지 않는다(외곽선이든 채움이든). 글자 덩어리는 어느 변에서든 끊긴다.

    각 변의 가운데 절반 구간에서, 안쪽으로 변 길이의 15% 깊이 안에 잉크가 있는 위치의 비율을 본다.
    네 변 모두 기준 이상이면 컨트롤이고, 모서리에도 잉크가 있으면 사각형(checkbox), 없으면 원형(round)이다.
    """
    x1, y1, x2, y2 = box
    height, width = lab.shape[:2]
    ring = lab[max(0, y1 - 3):min(height, y2 + 3), max(0, x1 - 3):min(width, x2 + 3)]
    reference = _border_median(ring)
    distance = np.sqrt(((lab[y1:y2, x1:x2] - reference) ** 2).sum(axis=2))
    # 연회색 테두리(색차 5~10)도 테두리로 본다. 기준은 후보 안 최대 색차에 비례하되 배경 잡음(색차 4 미만)은 버린다.
    ink = distance > max(cfg["frame_ink_min"], min(10.0, float(distance.max()) * 0.45))
    # 윤곽 영역은 테두리보다 몇 px 크게 잡힌다(선 굵기·팽창). 잉크가 있는 범위로 좁혀 네 변을 정확히 본다.
    rows, cols = np.flatnonzero(ink.any(axis=1)), np.flatnonzero(ink.any(axis=0))
    if rows.size < 4 or cols.size < 4:
        return None
    ink = ink[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
    h, w = ink.shape
    depth_y, depth_x = max(2, int(round(h * 0.15))), max(2, int(round(w * 0.15)))
    mid_x, mid_y = slice(w // 4, w - w // 4), slice(h // 4, h - h // 4)
    sides = [ink[:depth_y, mid_x].any(axis=0), ink[h - depth_y:, mid_x].any(axis=0), ink[mid_y, :depth_x].any(axis=1), ink[mid_y, w - depth_x:].any(axis=1)]
    if any(side.size == 0 or side.mean() < cfg["frame_coverage_min"] for side in sides):
        return None
    corner_y, corner_x = max(2, h // 8), max(2, w // 8)
    corners = [ink[:corner_y, :corner_x], ink[:corner_y, w - corner_x:], ink[h - corner_y:, :corner_x], ink[h - corner_y:, w - corner_x:]]
    return "checkbox" if sum(bool(corner.mean() >= 0.25) for corner in corners) >= 3 else "round"


def _check_icon_shape(lab: np.ndarray, box: tuple[int, int, int, int], cfg: dict[str, Any]) -> BBox | None:
    """테두리 없는 체크 표시(✓) 한 획인가(2026-12-13 사용자 결정 A). 맞으면 잉크 범위 bbox, 아니면 None.

    ✓ = 왼쪽 짧은 팔이 내려가 꼭짓점(폭의 vertex 범위)에서 오른쪽 긴 팔이 위 끝까지 올라가는 한 획. 글자 덩어리는 여러 획이거나
    꼭짓점·끝 위치가 맞지 않고, '∨' 펼침 화살표는 꼭짓점이 가운데·두 팔 끝 높이가 같아 빠진다. 수치는 thresholds.yaml checkbox.check_icon.
    """
    icon = cfg["check_icon"]
    x1, y1, x2, y2 = box
    height, width = lab.shape[:2]
    ring = lab[max(0, y1 - 3):min(height, y2 + 3), max(0, x1 - 3):min(width, x2 + 3)]
    distance = np.sqrt(((lab[y1:y2, x1:x2] - _border_median(ring)) ** 2).sum(axis=2))
    if distance.size == 0 or float(distance.max()) < icon["ink_delta_e_min"]:
        return None
    ink = distance > max(cfg["frame_ink_min"], float(distance.max()) * icon["ink_ratio"])
    count, labels, stats, _ = cv2.connectedComponentsWithStats(ink.astype(np.uint8), 8)
    if count < 2:
        return None
    largest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    if stats[largest, cv2.CC_STAT_AREA] < icon["single_stroke_min"] * int((labels > 0).sum()):
        return None  # 한 획이 아니다(글자의 여러 획)
    ink = labels == largest
    rows, cols = np.flatnonzero(ink.any(axis=1)), np.flatnonzero(ink.any(axis=0))
    ink = ink[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
    h, w = ink.shape
    if h < 5 or w < 6 or not (icon["aspect_min"] <= w / h <= icon["aspect_max"]) or not (icon["fill_min"] <= float(ink.mean()) <= icon["fill_max"]):
        return None
    if not ink.any(axis=0).all():
        return None  # 열마다 잉크가 있어야 한 획
    top = ink.argmax(axis=0)
    bottom = h - 1 - ink[::-1].argmax(axis=0)
    if int((bottom - top + 1).max()) > max(icon["thickness_px_min"], icon["thickness_ratio_max"] * h):
        return None
    vertex = int(np.flatnonzero(bottom == bottom.max()).mean())
    if not (icon["vertex_min"] <= vertex / (w - 1) <= icon["vertex_max"]):
        return None
    if (np.diff(top[:vertex + 1]) < -1).any() or (np.diff(top[vertex:]) > 1).any():
        return None  # 왼팔은 내려가고 오른팔은 올라가야 한다
    if top[-1] > icon["right_end_max"] * h or top[0] < icon["left_end_min"] * h:
        return None  # 오른쪽 끝이 위, 왼쪽 끝은 그보다 아래(✓). '∨'는 두 끝이 같은 높이
    return (float(x1 + cols[0]), float(y1 + rows[0]), float(x1 + cols[-1] + 1), float(y1 + rows[-1] + 1))


def detect_check_icons(image: np.ndarray, lab_image: np.ndarray, edges: np.ndarray, text_boxes: Sequence[BBox], texts: Sequence[str] | None,
                       line_height: float, cfg: dict[str, Any], existing: Sequence[Control], label_ok: Callable[[int], bool] | None) -> list[Control]:
    """테두리 없는 ✓ 아이콘 컨트롤(control_type check_icon, 상태 null — 판정 신뢰가 낮으면 null 원칙, 2026-12-13 사용자 결정 A).

    조건: OCR 글자 영역 밖, 이미 찾은 테두리 컨트롤 밖, 크기는 글자 높이 근처, ✓ 한 획 모양(_check_icon_shape), 같은 행 오른쪽 가까이의
    라벨이 동의 표지([필수]·[선택]·동의)를 갖거나 수신 동의 줄 아래 매체 하위 줄일 것(label_ok(글자 영역 순번) — 장식용 ✓ 글머리 방지). 라벨 판정 함수가 없으면 찾지 않는다.
    """
    if label_ok is None or texts is None:
        return []
    icon = cfg["check_icon"]
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    found: list[Control] = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if h < line_height * icon["height_ratio_min"] or h > line_height * icon["height_ratio_max"] or w > line_height * icon["width_ratio_max"]:
            continue
        cx, cy = x + w / 2, y + h / 2
        if any(b[0] - 1 <= cx <= b[2] + 1 and b[1] - 1 <= cy <= b[3] + 1 for b in text_boxes):
            continue  # 글자 영역 안(글자 획)은 보지 않는다
        if any(c.bbox[0] - 2 <= cx <= c.bbox[2] + 2 and c.bbox[1] - 2 <= cy <= c.bbox[3] + 2 for c in existing):
            continue  # 테두리 컨트롤 안의 체크 표시
        tight = _check_icon_shape(lab_image, (max(0, x - 1), max(0, y - 1), x + w + 1, y + h + 1), cfg)
        if tight is None:
            continue
        tight_h = tight[3] - tight[1]
        labels = [index for index, box in enumerate(text_boxes)
                  if min(tight[3], box[3]) - max(tight[1], box[1]) >= tight_h * 0.4 and 0 <= box[0] - tight[2] <= line_height * icon["label_gap_ratio_max"]]
        if not any(label_ok(index) for index in labels):
            continue
        if any(_contains(other.bbox, tight) or _contains(tight, other.bbox) for other in found):
            continue
        found.append(Control(tight, "check_icon", None, 0.0, 0.0))
    return found


def _chevron_shape(ink: np.ndarray, cfg: dict[str, Any]) -> bool:
    """'>' 셰브런 한 획인가(DETAIL-CHEVRON, 2026-12-20 사용자 지시). ink 는 덩어리 하나의 잉크 범위(잘라 낸 bool 배열).

    '>' = 위 끝에서 오른쪽 아래로 곧게 내려가 오른쪽 가운데 꼭짓점에서 왼쪽 아래 끝으로 곧게 내려가는 한 획: 행마다 잉크 한 토막이고,
    토막의 오른쪽 끝 x 가 꼭짓점까지 늘었다가 줄며, 위·아래 끝 행의 잉크가 왼쪽에 있다. '<'(꼭짓점 왼쪽)·'∨'·✓(폭이 높이보다 넓음)·
    ')'(팔이 굽음 — 꼭짓점 쪽으로 갈수록 기울기가 줄어듦)는 빠진다. 수치는 thresholds.yaml detail_chevron.
    """
    h, w = ink.shape
    if h < 5 or w < 2 or not (cfg["aspect_min"] <= w / h <= cfg["aspect_max"]) or not ink.any(axis=1).all():
        return False
    left = ink.argmax(axis=1)
    right = w - 1 - ink[:, ::-1].argmax(axis=1)
    runs = right - left + 1
    if (runs - ink.sum(axis=1) > 1).any() or int(runs.max()) > max(cfg["thickness_px_min"], cfg["thickness_ratio_max"] * h):
        return False  # 행마다 얇은 토막 하나(이음매의 1px 틈은 허용)
    peak = np.flatnonzero(right == right.max())
    first, last = int(peak[0]), int(peak[-1])   # 꼭짓점 행들(굵은 선은 이음매에서 한두 행이 들어갈 수 있다)
    if not (cfg["vertex_min"] <= (first + last) / 2 / (h - 1) <= cfg["vertex_max"]) or (last - first) > cfg["tip_span_max"] * h:
        return False  # 꼭짓점이 오른쪽 가운데의 뾰족한 끝이 아니다(괄호·세로선은 오른쪽 끝이 길게 이어짐)
    end_max = cfg["end_x_max"] * (w - 1)
    if left[0] > end_max or left[-1] > end_max:
        return False  # 두 끝이 왼쪽
    tolerance = max(cfg["straight_px"], cfg["straight_ratio"] * w)
    for arm in (right[:first + 1], right[last:][::-1]):   # 끝 → 꼭짓점
        if (np.diff(arm) < -1).any():
            return False  # 위 팔은 오른쪽 아래로, 아래 팔은 오른쪽 위로(꼭짓점을 향해)
        if len(arm) < 3:
            return False
        line = np.linspace(float(arm[0]), float(arm[-1]), len(arm))
        if float(np.abs(arm - line).max()) > tolerance:
            return False  # 팔이 곧지 않다(괄호의 곡선)
        third = max(1, len(arm) // 3)
        outer, inner = float(arm[third] - arm[0]), float(arm[-1] - arm[-1 - third])
        if outer > max(cfg["straight_px"], inner * cfg["bend_ratio_max"]):
            return False  # 끝 쪽 기울기가 꼭짓점 쪽보다 크게 가파르면 곡선(괄호)
    return True


def detect_detail_chevrons(image: np.ndarray, rows: Sequence[tuple[BBox, float]], text_boxes: Sequence[BBox], cfg: dict[str, Any]) -> list[bool]:
    """글자 행마다 오른쪽 끝에 상세 표시 셰브런('>')이 있는가(DETAIL-CHEVRON, 2026-12-20 사용자 지시 — 평가용 세트 5 s5_14).

    목록형 동의 화면의 '>'는 OCR 이 글자로 읽지 못하는 일이 있다(s5_14: 영역 누락). 그래서 글자에 기대지 않고 픽셀로 본다:
    행 bbox 오른쪽 끝부터 같은 행의 다음 글자 영역(없으면 이미지 끝)까지, 행 띠(글자 높이 × band_margin_ratio 만큼 위아래로 넓힘) 안에서
    가장 가까운 잉크 덩어리가 '>' 한 획(_chevron_shape)이고 높이가 글자 높이 근처면 참. 행 글자의 넘친 획(창 왼쪽 끝에 닿음)은 건너뛰고,
    행 띠를 위아래로 가로지르는 것(표 세로 테두리·큰 화살표)이 가장 가까우면 거짓. rows = (행 bbox, 글자 높이). 수치는 thresholds.yaml detail_chevron.
    """
    height, width = image.shape[:2]
    out: list[bool] = []
    for box, font_height in rows:
        x1, y1, x2, y2 = box
        size = font_height if font_height > 0 else (y2 - y1)
        margin = size * cfg["band_margin_ratio"]
        top, bottom = max(0, int(y1 - margin)), min(height, int(np.ceil(y2 + margin)))
        start, end = min(width, int(np.ceil(x2))), width
        for other in text_boxes:
            if other is box or tuple(other) == tuple(box):
                continue
            overlap = min(y2, other[3]) - max(y1, other[1])
            if overlap >= 0.5 * min(y2 - y1, other[3] - other[1]) and other[0] >= x2 - 2:
                end = min(end, int(other[0]))
        out.append(_row_chevron(image, (start, top, end, bottom), size, cfg))
    return out


def _row_chevron(image: np.ndarray, window: tuple[int, int, int, int], size: float, cfg: dict[str, Any]) -> bool:
    start, top, end, bottom = window
    if end - start < 3 or bottom - top < 5:
        return False
    lab = to_lab(image[top:bottom, start:end])
    distance = np.sqrt(((lab - np.median(lab.reshape(-1, 3), axis=0)) ** 2).sum(axis=2))
    count, labels, stats, _ = cv2.connectedComponentsWithStats((distance > cfg["ink_delta_e_min"]).astype(np.uint8), 8)
    order = sorted(range(1, count), key=lambda index: (int(stats[index, cv2.CC_STAT_LEFT]), int(stats[index, cv2.CC_STAT_TOP])))
    for index in order:
        x, y, w, h, area = (int(value) for value in stats[index, :5])
        if area < cfg["min_area_px"] or x == 0:
            continue  # 잡티, 행 글자의 넘친 획
        if y == 0 or y + h >= bottom - top:
            return False  # 행 띠를 가로지르는 것(표 세로 테두리·큰 화살표)
        if not (cfg["height_ratio_min"] * size <= h <= cfg["height_ratio_max"] * size):
            return False
        local = np.where(labels[y:y + h, x:x + w] == index, distance[y:y + h, x:x + w], 0.0)
        ink = local > max(cfg["ink_delta_e_min"], float(local.max()) * cfg["ink_ratio"])
        parts, part_labels, part_stats, _ = cv2.connectedComponentsWithStats(ink.astype(np.uint8), 8)
        if parts < 2:
            return False
        largest = 1 + int(np.argmax(part_stats[1:, cv2.CC_STAT_AREA]))
        stroke = part_labels == largest
        rows, cols = np.flatnonzero(stroke.any(axis=1)), np.flatnonzero(stroke.any(axis=0))
        return _chevron_shape(stroke[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1], cfg)
    return False


def detect_controls(image: np.ndarray, text_boxes: Sequence[BBox], line_height: float, cfg: dict[str, Any], texts: Sequence[str] | None = None,
                    label_ok: Callable[[int], bool] | None = None) -> list[Control]:
    """사각 체크박스·원형 체크·토글 후보를 윤곽선으로 찾고 상태를 판정한다. label_ok 를 주면 테두리 없는 ✓ 아이콘(check_icon)도 찾는다."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    lab_image = to_lab(image)
    edges = cv2.dilate(cv2.Canny(gray, 40, 120), np.ones((2, 2), np.uint8))
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    line_height = line_height or 20.0
    side_min = max(6.0, line_height * cfg["min_side_ratio_to_line_height"])
    side_max = line_height * cfg["max_side_ratio_to_line_height"]
    area_max = line_height ** 2 * cfg["max_area_ratio_to_line_height"]   # 캡처 배율이 달라도 같은 컨트롤이 남도록 글자 높이로 정한다(CONTROL-AREA-RATIO)
    candidates: list[tuple[BBox, str]] = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        area = w * h
        if not (cfg["min_area_px"] <= area <= area_max) or h < side_min or h > side_max:
            continue
        aspect = w / h
        if cfg["square_aspect_min"] <= aspect <= cfg["square_aspect_max"]:
            if cv2.contourArea(contour) / area < cfg["shape_extent_min"]:
                continue
            shape = _frame_shape(lab_image, (x, y, x + w, y + h), cfg)
            if shape is None:
                continue  # 네 변이 이어져 있지 않다 = 글자 획이 뭉친 덩어리
            kind = shape
        elif cfg["toggle_aspect_min"] <= aspect <= cfg["toggle_aspect_max"]:
            if cv2.contourArea(contour) / area < 0.75:
                continue
            kind = "toggle"
        else:
            continue
        candidates.append(((float(x), float(y), float(x + w), float(y + h)), kind))

    candidates.sort(key=lambda item: (-(item[0][2] - item[0][0]) * (item[0][3] - item[0][1]), item[0][1], item[0][0]))
    kept: list[tuple[BBox, str]] = []
    for bbox, kind in candidates:
        if any(_contains(other, bbox) for other, _ in kept):
            continue  # 테두리 안쪽 윤곽·체크 표시
        center = ((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)
        host_index = next((index for index, box in enumerate(text_boxes) if box[0] <= center[0] <= box[2] and box[1] <= center[1] <= box[3]), None)
        if host_index is not None:
            host = text_boxes[host_index]
            # 글자의 일부(ㅇ, ㅁ 등)는 행 높이보다 뚜렷이 작다. 라벨 옆 컨트롤은 글자 높이와 비슷하거나 크다.
            if (bbox[3] - bbox[1]) < (host[3] - host[1]) * 0.6 or kind == "toggle" or not _is_separate_from_text(image, bbox, host):
                continue
            # OCR 영역 안의 컨트롤은 그 끝에 기호(√, □ …)로 읽혀야 한다. 끝 글자가 한글·영숫자면 글자의 일부(및의 ㅁ, 동의 ㅇ)다.
            if texts is not None:
                text = texts[host_index].strip()
                at_left = center[0] - host[0] < host[2] - center[0]
                edge = (text[:1] if at_left else text[-1:]) or " "
                if "가" <= edge <= "힣" or edge.isalnum():
                    continue
        kept.append((bbox, kind))
    controls = [classify_control(image, bbox, kind, cfg) for bbox, kind in kept]
    if cfg.get("check_icon"):
        controls += detect_check_icons(image, lab_image, edges, text_boxes, texts, line_height, cfg, controls, label_ok)
    return sorted(controls, key=lambda item: (item.bbox[1], item.bbox[0]))


def _spread(blank: np.ndarray, at: int) -> tuple[int, int]:
    """at 을 포함하는 이어진 구간(blank 가 거짓인 곳)의 처음과 끝."""
    left, right = np.flatnonzero(blank[:at]), np.flatnonzero(blank[at:])
    return (int(left[-1]) + 1 if left.size else 0), (at + int(right[0]) - 1 if right.size else len(blank) - 1)


def detect_column_cells(image: np.ndarray, header: Sequence[BBox], bottom: float, line_height: float, cfg: dict[str, Any]) -> list[list[list[int | None]]]:
    """머리글 행의 칸마다 그 아래 열의 칸들 [[x1, y1, x2, y2], …](위에서 아래로, 이미지 픽셀). 표 선(또는 바탕색 경계)으로 나뉜 칸만 찾는다(BLANK-CELL).

    칸의 위·아래 경계 = 머리글 가운데를 지나는 가로선 중 양 끝이 세로선에 닿거나 머리글 칸 둘 이상을 지나는 것(글자 밑줄은 둘 다 아니다).
    위아래로 합쳐진 칸은 그 열에 선이 없어 한 칸으로 나온다. x1·x2 는 칸 옆의 세로선이고 없으면 None 이다. bottom: 여기까지만 본다(다음 표의 머리글)."""
    top = max(0, int(min(box[1] for box in header)))
    area = to_lab(image[top:min(image.shape[0], int(bottom) + 1)])
    limit, touch = cfg["edge_delta_e_min"], int(cfg["touch_px"])
    across, down = np.zeros(area.shape[:2], np.uint8), np.zeros(area.shape[:2], np.uint8)
    across[1:] = np.sqrt(((area[1:] - area[:-1]) ** 2).sum(axis=2)) > limit
    down[:, 1:] = np.sqrt(((area[:, 1:] - area[:, :-1]) ** 2).sum(axis=2)) > limit
    across = cv2.morphologyEx(across, cv2.MORPH_OPEN, np.ones((1, max(3, int(line_height * cfg["horizontal_run_ratio"]))), np.uint8))
    down = cv2.morphologyEx(down, cv2.MORPH_OPEN, np.ones((max(3, int(line_height * cfg["vertical_run_ratio"])), 1), np.uint8))
    centers = [(box[0] + box[2]) / 2 for box in header]

    def touches(x: int, y: int) -> bool:
        return bool(down[max(0, y - touch):y + touch + 1, max(0, x - touch):x + touch + 1].any())

    columns: list[list[list[int | None]]] = []
    for box, center in zip(header, centers):
        x = min(max(int(center), 0), area.shape[1] - 1)
        start = max(0, int(box[3]) - top)
        lines: list[list[int]] = []   # [위, 아래](두께가 있는 선은 위·아래 경계가 따로 잡힌다)
        for y in (int(value) + start for value in np.flatnonzero(across[start:, x])):
            left, right = _spread(across[y] == 0, x)
            if sum(left <= other <= right for other in centers) < 2 and not (touches(left, y) and touches(right, y)):
                continue
            if lines and y - lines[-1][1] <= touch * 2:
                lines[-1][1] = y
            else:
                lines.append([y, y])
        cells: list[list[int | None]] = []
        for upper, lower in zip(lines, lines[1:]):
            y1, y2 = upper[1], lower[0]
            if y2 - y1 < line_height:
                continue   # 글자가 들어갈 수 없는 틈(겹선)
            walls = np.flatnonzero(down[(y1 + y2) // 2])
            before, after = walls[walls <= x], walls[walls > x]
            cells.append([int(before[-1]) if before.size else None, y1 + top, int(after[0]) if after.size else None, y2 + top])
        columns.append(cells)
    return columns


def detect_separators(image: np.ndarray, text_boxes: Sequence[BBox], cfg: dict[str, Any]) -> list[float]:
    """이미지 폭의 일정 비율 이상을 가로지르는 얇은 수평선의 y 좌표."""
    return [y for y, _, _ in detect_separator_lines(image, text_boxes, cfg)]


def detect_separator_lines(image: np.ndarray, text_boxes: Sequence[BBox], cfg: dict[str, Any]) -> list[tuple[float, float, float]]:
    """detect_separators 와 같은 수평선을 (y, x1, x2) 로 돌려준다(가로줄만 있는 표의 행 구분선을 가려내는 데 x 범위를 쓴다)."""
    height, width = image.shape[:2]
    lab = to_lab(image)
    background = np.median(lab.reshape(-1, 3)[:: max(1, (height * width) // 20000)], axis=0)
    binary = (np.sqrt(((lab - background) ** 2).sum(axis=2)) > 8.0).astype(np.uint8)
    min_width = int(width * cfg["horizontal_separator_min_width_ratio"])
    opened = cv2.morphologyEx(binary, cv2.MORPH_OPEN, np.ones((1, max(3, min_width)), np.uint8))
    count, _, stats, _ = cv2.connectedComponentsWithStats(opened, connectivity=8)
    max_thickness = max(6, cfg["separator_line_thickness_px"] * 3)
    vertical_length = max(16, int(height * 0.01))
    vertical = cv2.morphologyEx(binary, cv2.MORPH_OPEN, np.ones((vertical_length, 1), np.uint8))
    lines: list[tuple[float, float, float]] = []
    for index in range(1, count):
        x, y, w, h, _ = stats[index]
        if w < min_width or h > max_thickness:
            continue
        center = y + h / 2
        if vertical[max(0, y - 3):y + h + 3, x:x + w].any():
            continue  # 세로선과 맞닿은 가로선 = 표·상자 테두리
        underline = any(
            box[3] - (box[3] - box[1]) * 0.25 <= center <= box[3] + (box[3] - box[1]) * 0.45 and x >= box[0] - (box[3] - box[1]) and x + w <= box[2] + (box[3] - box[1])
            for box in text_boxes
        )
        if not underline:
            lines.append((round(float(center), 1), float(x), float(x + w)))
    merged: list[tuple[float, float, float]] = []
    for line in sorted(lines):
        if not merged or line[0] - merged[-1][0] > max_thickness:
            merged.append(line)
    return merged
