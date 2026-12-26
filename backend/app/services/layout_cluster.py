"""행 클러스터링, 다중 이미지 가상 좌표(virtual_offset), ConsentBlock 분할, 블록 기준선 대비 강조 판정."""
from __future__ import annotations

import re
import unicodedata
from bisect import bisect_right
from typing import Any, NamedTuple, Sequence

import cv2
import numpy as np

from app import config
from app.services import image_features as features
from app.services.ocr_provider import OcrLine, Piece, merge_overlap
from app.services.textnorm import compact, marker, marks, normalize, rx

Region = dict[str, Any]
CHOICE_OPTION = re.compile(r"(동의)?거부")  # 압축 텍스트(□○● 제거 후) 전체가 선택지 '거부'·'동의 거부'인 경우
# 헤더 표지('필수'·'선택')의 구조 위치(구조 개선 1단계, 2026-11-23): 줄 앞쪽(번호·기호 뒤 포함) 또는 줄 끝에 있을 때만 헤더다.
# 문장 중간의 '필수 동의'·'(필수)'·'[선택]'은 헤더가 아니다. 압축 텍스트(공백 제거)에 적용한다.
GLYPH_ONLY = re.compile(r"[^0-9A-Za-z가-힣ㄱ-ㅎㅏ-ㅣ]+")  # 글자·숫자·한글이 하나도 없는 줄(닫기 버튼 '×'·화살표 등)
CHECK_GLYPH = re.compile(r"[√✓✔]")
CENTERED_NAME_MIN = 8   # 가운데에 있는 '…동의' 줄이 버튼('동의'·'확인 및 동의')이 아니라 제목이라고 볼 최소 글자 수
CLOSE_TAIL = re.compile(r"\s*([×✕✖╳]|(?<=[가-힣)\]\s])[xX])\s*$")   # 줄 끝에 붙어 읽힌 닫기 단추('…수신 동의 ×')
TITLE_NOTE = re.compile(r"(?<=.)\([^()]*\)$")   # 제목 뒤의 괄호 설명('…수신 동의(밤 9시~익일 오전 8시)') — 줄이 갈렸으면 이어 읽은 뒤에 본다(POPUP-TITLE-NOTE)
MEDIA_CHILD_GAP = 2.5  # 수신 동의 줄과 매체 하위 줄, 하위 줄끼리의 최대 간격(부모 글자 높이의 배수)
MARKER_HEAD = re.compile(r"[\d①-⑳\W_]*")  # 표지 앞에 올 수 있는 것: 번호('1.')·기호('·')·괄호뿐
MARKER_TAIL = re.compile(r"[\W_]*")  # 표지 뒤에 올 수 있는 것: 문장부호·괄호뿐
TITLE_MARKER = re.compile(r"[\[\(<]?(필수|선택)[\]\)>]?")
LIST_END = re.compile(r"[,，/·、]$")  # 항목 목록이 줄바꿈으로 이어지는 줄 끝(쉼표·슬래시·가운뎃점)
LIST_SEPARATOR = re.compile(r"[,，/、]")
SENTENCE_CLOSE = re.compile(r"([.?!。]|다)$")
HEADER_CELL_MAX = 8  # 머리글 행의 라벨 아닌 칸(구분·서비스 등)의 최대 글자 수(압축) — slot_detector 머리글 행 표와 같은 값
TABLE_ROW_GAP = 3.0  # 표 본문 행 사이 간격이 머리글 글자 높이의 이 배수를 넘으면 표가 끝난 것으로 본다


def _glyph_width(char: str) -> float:
    """글자 폭 어림(한글·한자 1, 영문·숫자 0.55, 문장부호 0.35, 공백 0.3)."""
    if char.isspace():
        return 0.3
    if "가" <= char <= "힣" or "一" <= char <= "鿿":
        return 1.0
    return 0.55 if char.isalnum() else 0.35


def inline_value_start(text: str, label_of) -> float | None:
    """'라벨: 값' 또는 '(라벨) 값'(5단계 LABEL-PAREN, 2026-12-13) 한 줄이면 값이 시작하는 위치(줄 폭에 대한 비율, 콜론·닫는 괄호 뒤 공백 포함).
    라벨 부분이 슬롯 라벨과 정확히 일치할 때만."""
    body = text.lstrip(" ·•-–—※*→➡▶►")
    if body.startswith("(") and ")" in body:
        close = text.index(")", len(text) - len(body))
        left, right = text[:close], text[close + 1:]
        if right.strip() and label_of(body[1: body.index(")")]):
            head = text[: close + 1] + right[: len(right) - len(right.lstrip())]
            total = sum(_glyph_width(char) for char in text)
            return sum(_glyph_width(char) for char in head) / total if total else None
    if ":" not in text:
        return None
    left, right = text.split(":", 1)
    if not right.strip() or not label_of(left):
        return None
    head = left + ":" + right[: len(right) - len(right.lstrip())]
    total = sum(_glyph_width(char) for char in text)
    return sum(_glyph_width(char) for char in head) / total if total else None


def inline_value_end(text: str) -> float:
    """한 줄 값 끝에 붙은 괄호 설명이 시작하는 위치(줄 폭에 대한 비율). 끝 괄호 설명이 없거나 줄이 괄호로 끝나지 않으면 1.0.
    괄호 앞에 값 글자가 있을 때만(값 전체가 괄호면 그대로)."""
    stripped = text.rstrip()
    if not stripped.endswith(")") or "(" not in stripped:
        return 1.0
    depth, open_at = 0, None
    for index in range(len(stripped) - 1, -1, -1):
        depth += {")": 1, "(": -1}.get(stripped[index], 0)
        if depth == 0:
            open_at = index
            break
    if not open_at or not stripped[:open_at].strip() or stripped[:open_at].rstrip().endswith((":", ")")):
        return 1.0
    total = sum(_glyph_width(char) for char in text)
    return sum(_glyph_width(char) for char in text[:open_at]) / total if total else 1.0


def extract_page(image: np.ndarray, lines: Sequence[OcrLine], asset_id: str, page_index: int,
                 raw_lines: list[tuple[float, float, float]] | None = None) -> tuple[list[Region], list[float]]:
    """한 장의 이미지에서 텍스트 행·컨트롤 영역과 수평 구분선을 뽑는다. 좌표는 해당 이미지의 원본 픽셀이다.
    raw_lines 를 주면 표 행 구분선을 거르기 전의 가로선 (y, x1, x2)를 채운다(여러 장 묶음은 이어 붙인 뒤 stitched_separators 로 다시 거른다)."""
    cfg = config.thresholds()
    regions: list[Region] = []
    measure_boxes = _unoverlapped(lines)
    glyph_checked, glyph_declined = (rx(config.patterns()["markers"][name]) for name in ("glyph_checked", "glyph_declined"))
    for line, measure_box in zip(lines, measure_boxes):
        metrics = features.measure_line(image, measure_box, cfg["emphasis"])
        visual: dict[str, Any] = {}
        raw = unicodedata.normalize("NFC", line.text)
        # OCR이 체크 기호를 글자로 읽은 경우('√동의', '필수: √동의', '√동의하지않음'): 선택된 항목을 컨트롤 상태로 기록한다.
        if glyph_checked.search(raw):
            visual = {"checked": True, "control_type": "glyph"}
        elif glyph_declined.search(raw):
            visual = {"checked": False, "control_type": "glyph", "declined_selected": True}
        regions.append({
            "asset_id": asset_id, "page_index": page_index, "kind": "text", "bbox": [round(float(v), 1) for v in line.bbox],
            "text": line.text, "confidence": round(float(line.confidence), 4), "visual_features": visual, "_metrics": metrics, "_measure_box": measure_box,
        })
    in_band = mark_system_bands(image, regions, cfg["system_bar"])
    text_boxes = [tuple(region["bbox"]) for region in regions]
    heights = sorted(region["_metrics"].font_height_px for region in regions if region["_metrics"].font_height_px > 0 and not region.get("_system_ui"))
    line_height = heights[len(heights) // 2] if heights else 0.0
    # 테두리 없는 ✓ 아이콘(check_icon)은 라벨에 동의 표지([필수]·[선택]·동의)가 있을 때만 동의 수단으로 인정한다 — 장식용 ✓ 글머리 방지(2026-12-13 사용자 결정 A c)
    consent_label = [marker(name) for name in ("mandatory", "optional", "consent_word")]

    # '…수신 동의' 줄 바로 아래 매체 하위 줄('이메일'·'앱 푸시')도 ✓ 아이콘의 라벨이다(CHECK-ICON-MEDIA-CHILD, 2026-12-21 사용자 결정 A3 ③)
    media_children = {child for _, children in media_child_rows([(region["text"], *region["bbox"]) for region in regions]) for child in children}

    def label_ok(index: int) -> bool:
        packed = compact(regions[index]["text"])
        return index in media_children or any(pattern.search(packed) for pattern in consent_label)

    controls = features.detect_controls(image, text_boxes, line_height, cfg["checkbox"], [region["text"] for region in regions], label_ok)
    # OCR 이 매체 하위 줄이나 동의 이름 줄의 ✓ 아이콘을 글자('√')로 읽은 영역은 글자가 아니라 같은 아이콘이다(상태 null)
    label_gap = line_height * cfg["checkbox"]["check_icon"]["label_gap_ratio_max"]
    consent_rows = {index for index, region in enumerate(regions) if _consent_name(compact(region["text"])) and not _control_beside(region["bbox"], controls, label_gap)}
    ticks = _check_ticks(regions, media_children | consent_rows, label_gap)
    controls = sorted([*controls, *(features.Control(tuple(regions[index]["bbox"]), "check_icon", None, 0.0, 0.0) for index in ticks)], key=lambda item: (item.bbox[1], item.bbox[0]))
    regions = [region for index, region in enumerate(regions) if index not in ticks]
    controls = [control for control in controls if not in_band(control.bbox)]  # 시스템 띠의 아이콘(배터리·홈 버튼)은 컨트롤이 아니다
    # 표 머리글 라벨 앞의 장식 기호('□ 수집 항목', '■ 이용 목적')는 OCR 영역 안에서 기호로 읽혀 컨트롤 후보가 된다. 라벨만 있는 칸의 기호는 동의 수단이 아니다.
    from app.services.slot_detector import label_of  # 순환 import 방지

    def is_label(text: str) -> bool:
        # '거부'·'동의 거부'는 거부권 라벨 정규식(refusal_right.label)에도 맞지만 '○ 동의 ○ 거부' 선택지의 한쪽이다(glyph_choice 의 거부 선택지). 진짜 컨트롤을 지우지 않는다.
        return bool(label_of(text)) and not CHOICE_OPTION.fullmatch(compact(text))

    def decorates_label(control: features.Control) -> bool:
        cx, cy = (control.bbox[0] + control.bbox[2]) / 2, (control.bbox[1] + control.bbox[3]) / 2
        return any(region["bbox"][0] <= cx <= region["bbox"][2] and region["bbox"][1] <= cy <= region["bbox"][3] and is_label(region["text"]) for region in regions)

    controls = [control for control in controls if not decorates_label(control)]
    # 줄 앞의 ✓ 를 동의 이름과 한 줄로 읽은 경우('√ [선택] … 동의')도 같은 아이콘이다(CHECK-GLYPH-LINE, 2026-12-24). 그림으로 잡힌 컨트롤이 있으면 그것을 쓴다.
    for region in regions:
        head, rest = region["text"].strip()[:1], region["text"].strip()[1:]
        if CHECK_GLYPH.fullmatch(head) and _consent_name(compact(rest)) and "checked" not in region["visual_features"] and not _control_beside(region["bbox"], controls, label_gap):
            region["visual_features"] = {"checked": None, "control_type": "glyph"}
    # OCR 검출 박스가 라벨 옆 체크박스까지 포함하면 글자 높이·획 두께가 부풀려진다. 컨트롤을 뺀 범위로 다시 잰다.
    for region in regions:
        x1, y1, x2, y2 = region["bbox"]
        for control in controls:
            cx1, cy1, cx2, cy2 = control.bbox
            if min(y2, cy2) - max(y1, cy1) < (cy2 - cy1) * 0.5 or cx2 <= x1 or cx1 >= x2:
                continue
            if cx1 - x1 <= (x2 - x1) * 0.25:
                x1 = min(x2 - 4, cx2 + 2)
            elif x2 - cx2 <= (x2 - x1) * 0.25:
                x2 = max(x1 + 4, cx1 - 2)
        if [x1, x2] != [region["bbox"][0], region["bbox"][2]]:
            region["bbox"] = [round(float(x1), 1), y1, round(float(x2), 1), y2]
            mx1, my1, mx2, my2 = region["_measure_box"]
            region["_metrics"] = features.measure_line(image, (max(mx1, x1), my1, min(mx2, x2), my2), cfg["emphasis"])
    controls = _without_bullets(controls, regions)   # 계측 범위에서 글머리를 뺀 뒤에 지운다
    # '라벨: 값' 한 줄은 값 부분을 따로 잰다(강조는 값으로 판단, 2026-11-24 결정 5). 글자 폭 비율로 값이 시작하는 x를 어림한다.
    for region in regions:
        split = inline_value_start(region["text"], label_of)
        if split is None:
            continue
        mx1, my1, mx2, my2 = region["_measure_box"]
        x1, x2 = max(mx1, region["bbox"][0]), min(mx2, region["bbox"][2])
        start = x1 + (x2 - x1) * split
        # 값 끝에 붙은 괄호 설명('5년(계약 또는 청약철회 등에 관한 기록)')은 값의 주 문장이 아니다 — 계측 범위에서 뺀다
        # (CMN-04-01 은 주 문장의 강조를 본다, 2026-12-13 사용자 결정. 5단계 괄호 라벨에서 드러남)
        end = x1 + (x2 - x1) * inline_value_end(region["text"])
        if end - start >= (my2 - my1):
            x2 = end
        if x2 - start >= (my2 - my1):  # 값 부분이 글자 하나 폭보다 좁으면 따로 재지 않는다
            value = features.measure_line(image, (start, my1, x2, my2), cfg["emphasis"])
            # 줄 전체에 그은 밑줄은 값 부분의 밑줄이다(값만 잘라 재면 선이 라벨 쪽으로 이어져 '글자 폭 밖으로 이어지는 선'으로 빠진다).
            # 줄 밑줄은 줄 글자 폭의 80% 이상을 덮어야 하므로 라벨에만 그은 짧은 밑줄은 여기 해당하지 않는다.
            value.has_underline = value.has_underline or region["_metrics"].has_underline
            region["_value_metrics"] = value
    # 행 오른쪽 끝의 '>' 셰브런 = 상세 표시(DETAIL-CHEVRON, 2026-12-20 사용자 지시). OCR 이 '>'를 글자로 읽지 못해도 목록 항목을 알아본다.
    # 참일 때만 키를 넣는다(없는 행의 영역 내용은 그대로).
    rows = [region for region in regions if not region.get("_system_ui")]
    marks = features.detect_detail_chevrons(image, [(tuple(region["bbox"]), region["_metrics"].font_height_px) for region in rows], text_boxes, cfg["detail_chevron"])
    for region, marked in zip(rows, marks):
        if marked:
            region["visual_features"]["detail_chevron"] = True
    _mark_column_cells(image, rows, label_of, line_height, cfg["table_cells"])
    for control in controls:
        regions.append({
            "asset_id": asset_id, "page_index": page_index, "kind": "control", "bbox": [round(float(v), 1) for v in control.bbox],
            "text": "", "confidence": 1.0,
            "visual_features": {"checked": control.checked, "control_type": control.control_type, "fill_density": control.fill_density, "saturation": control.saturation},
        })
    separator_lines = features.detect_separator_lines(image, text_boxes, cfg["consent_block"])
    if raw_lines is not None:
        raw_lines.extend(separator_lines)
    texts = [region["bbox"] for region in regions if region["kind"] == "text"]
    return regions, block_separators(separator_lines, texts, image.shape[1], image.shape[0], cfg["consent_block"])


def _without_bullets(controls: Sequence[features.Control], texts: Sequence[Region]) -> list[features.Control]:
    """제목·목록의 채운 글머리('■'·'●')를 뺀 컨트롤(FILLED-BULLET, 2026-12-24 사용자 지시). 채운 기호는 같은 줄이 동의 문구이거나, 동의 이름 등에
    [필수]·[선택] 표지가 붙었거나, 같은 줄에 비어 있는 '□'·'○'가 있을 때만 동의 수단이다. 같은 줄에 글이 없는 것은 그대로 둔다(라벨 없는 컨트롤)."""
    if not any(control.extra.get("solid") for control in controls):
        return list(controls)
    items = [{**region, "vy1": region["bbox"][1], "vy2": region["bbox"][3]} for region in texts]
    marked = item_marker_regions(items)

    def same_row(control: features.Control, box: Sequence[float]) -> bool:
        return control.bbox[1] < (box[1] + box[3]) / 2 < control.bbox[3] or box[1] < (control.bbox[1] + control.bbox[3]) / 2 < box[3]

    def is_bullet(control: features.Control) -> bool:
        row = sorted((item for item in items if same_row(control, item["bbox"])), key=lambda item: item["bbox"][0])
        others = [other for other in controls if other is not control and same_row(control, other.bbox)]
        if not row or any(other.checked is False for other in others) or any(EMPTY_BOX.search(item["text"]) for item in row):
            return False
        x1, x2, side = control.bbox[0], control.bbox[2], control.bbox[3] - control.bbox[1]
        limit = min((other.bbox[0] for other in others if other.bbox[0] >= x2), default=float("inf"))
        beside: list[Region] = []
        for item in row:   # 기호 오른쪽으로 이어진 글(다음 컨트롤 전까지)
            if item["bbox"][2] > x2 and item["bbox"][0] < limit and item["bbox"][0] - (beside[-1]["bbox"][2] if beside else x2) <= side * BULLET_GAP:
                beside.append(item)
        beside = beside or [item for item in row if item["bbox"][2] <= x1 + side][-1:]   # 글 뒤에 붙은 기호
        return bool(beside) and not _marks_consent("".join(compact(item["text"]) for item in beside), beside[0]["text"], any(id(item) in marked for item in beside))

    return [control for control in controls if not (control.extra.get("solid") and is_bullet(control))]


EMPTY_BOX = re.compile(r"[□☐○◯]")
BULLET_GAP = 4   # 기호와 글, 글과 글 사이가 기호 높이의 이 배수 이하면 이어진 줄이다(control_label 과 같은 값)


def _marks_consent(text: str, head: str, item_marker: bool) -> bool:
    """채운 기호 옆 글(압축 텍스트)이 동의 문구(동의 문장·선택지 낱말)이거나 [필수]·[선택] 표지가 붙은 동의인가. 고지 라벨('수집 항목: 이름(필수)'),
    항목 목록의 표지, '…안내' 제목의 표지는 동의의 표지가 아니다."""
    from app.services.slot_detector import _split_inline, label_of  # 순환 import 방지
    words = text.strip(".:·")
    if marker("choice_option").fullmatch(words) or rx(config.patterns()["fragments"]["consent_statement"]).search(text) or any(match.end() >= len(words) for match in marker("agree_statement").finditer(text)):
        return True
    if not (_edge_marker(text, "mandatory") or _edge_marker(text, "optional")):
        return False
    if _consent_name(text):
        return True
    head = re.sub(r"^[^\w(]+", "", TITLE_MARKER.sub("", head))
    notice = marker("notice_title_end").search(text) and not marker("consent_word").search(text)
    return not (item_marker or notice or label_of(head) or _split_inline(head) or LIST_SEPARATOR.search(text))


def _mark_column_cells(image: np.ndarray, texts: Sequence[Region], label_of: Any, line_height: float, cfg: dict[str, Any]) -> None:
    """머리글 행 표(한 행에 고지 라벨이 둘 이상)의 머리글마다 그 열의 칸을 visual_features.column_cells 에 적는다(BLANK-CELL, 2026-12-24).
    규칙만 다시 평가할 때는 이미지를 보지 않으므로 영역에 남겨 둔다. 표 선으로 나뉜 칸이 없으면 넣지 않는다."""
    from app.services.slot_detector import merge_split_labels  # 순환 import 방지
    items = merge_split_labels([{"id": str(index), "text": region["text"], "bbox": region["bbox"], "vy1": region["bbox"][1], "vy2": region["bbox"][3], "region": region} for index, region in enumerate(texts)])
    heads = [row for row in cluster_rows(items) if sum(1 for item in row if label_of(item["text"])) >= 2]
    for index, head in enumerate(heads):
        bottom = max(item["bbox"][3] for item in heads[index + 1]) if index + 1 < len(heads) else image.shape[0]
        for item, cells in zip(head, features.detect_column_cells(image, [item["bbox"] for item in head], bottom, line_height, cfg)):
            if cells:
                item["region"]["visual_features"]["column_cells"] = cells


def stitched_separators(raw_lines: Sequence[Sequence[tuple[float, float, float]]], stitched: Sequence[StitchedPage],
                        regions: Sequence[Region], widths: Sequence[int], total_height: float) -> list[float]:
    """여러 장 묶음의 블록 구분선(가상 y). 장마다 따로 거르면 장 끝의 표 테두리는 아래 띠(다음 장의 표 행)를 못 봐 블록 구분선으로 남는다
    (실측: mobile_kakao_signup_01 표 3 아래 테두리 — 이어 붙인 한 장에서는 표 안쪽 선). 그래서 겹침·시스템 띠 밖의 가로선을 가상 좌표로 옮겨
    이어 붙인 글자 행과 함께 block_separators 로 한 번에 거른다(2026-11-25, 유형 STITCH-FIXED-BAR)."""
    lines = [(y + page.offset, x1, x2) for page_lines, page in zip(raw_lines, stitched) for y, x1, x2 in page_lines if page.cut < y < page.bottom]
    texts = [(region["bbox"][0], region["vy1"], region["bbox"][2], region["vy2"]) for region in regions if region["kind"] == "text"]
    return block_separators(lines, texts, max(widths), total_height, config.thresholds()["consent_block"])


HANGUL = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")


def mark_system_bands(image: np.ndarray, regions: Sequence[Region], cfg: dict[str, Any]):
    """시스템 띠(휴대폰 상태바·내비게이션 바·브라우저 주소창, R3 판독 2026-11-24) 안의 글자 행에 `_system_ui` 를 붙이고,
    띠 안에 있는지 묻는 함수(bbox → bool)를 돌려준다. 띠의 위치·구조는 image_features.edge_bands 가 정한다.

    띠 안(세로 가운데가 띠 안이고 띠 경계를 넘지 않음) 글자 행에 한글이 하나라도 있으면 그 띠는 시스템 띠로 보지 않는다
    (가장자리에 붙은 어두운 모달 제목줄의 동의 제목을 지킨다). 문구 목록은 쓰지 않는다.
    """
    top, bottom = features.edge_bands(image, cfg)
    slack = float(cfg["edge_slack_px"])

    def inside(bbox: Sequence[float], start: float, end: float) -> bool:
        center = (bbox[1] + bbox[3]) / 2
        return start <= center < end and bbox[1] >= start - slack and bbox[3] <= end + slack

    bands = []
    for start, end in ((0.0, top), (bottom, float(image.shape[0]))):
        if end - start <= 0:
            continue
        members = [region for region in regions if region["kind"] == "text" and inside(region["bbox"], start, end)]
        if any(HANGUL.search(unicodedata.normalize("NFC", region["text"])) for region in members):
            continue
        bands.append((start, end))
        for region in members:
            region["_system_ui"] = True
    return lambda bbox: any(inside(bbox, start, end) for start, end in bands)


def system_band_limits(image: np.ndarray, regions: Sequence[Region], cfg: dict[str, Any]) -> tuple[float, float]:
    """시스템 띠의 범위 (위 띠 끝 y, 아래 띠 시작 y). 없으면 (0, 높이). mark_system_bands 와 같은 판별(edge_bands + 띠 안 한글 행 보호)이다.
    여러 장 묶음의 겹침 찾기(stitch_pages)가 장마다 같은 화면 위치에 찍히는 상태바·내비게이션 바를 빼는 데 쓴다."""
    top, bottom = features.edge_bands(image, cfg)
    slack, height = float(cfg["edge_slack_px"]), float(image.shape[0])

    def korean(start: float, end: float) -> bool:
        for region in regions:
            if region["kind"] != "text":
                continue
            center = (region["bbox"][1] + region["bbox"][3]) / 2
            if start <= center < end and region["bbox"][1] >= start - slack and region["bbox"][3] <= end + slack and HANGUL.search(unicodedata.normalize("NFC", region["text"])):
                return True
        return False

    if top > 0 and korean(0.0, top):
        top = 0.0
    if bottom < height and korean(bottom, height):
        bottom = height
    return top, bottom


def baseline_texts(regions: Sequence[Region]) -> list[Region]:
    """화면 전체 기준선(블록 본문 행이 적을 때 쓰는 페이지 기준선)의 표본: 시스템 띠 밖의 글자 행."""
    return [region for region in regions if region["kind"] == "text" and not region.get("_system_ui")]


def block_separators(lines: Sequence[tuple[float, float, float]], text_boxes: Sequence[Sequence[float]], width: float, height: float, cfg: dict[str, Any]) -> list[float]:
    """수평선 중 블록 구분선의 y 좌표. 가로줄만 있는 표(세로 테두리 없음)의 행 구분선은 뺀다(구조 개선 1단계, 2026-11-23).

    원리: x 범위가 같은 가로선이 이어지고 그 사이 행들이 표의 칸(머리글 행의 칸)에 맞춰 정렬되면 표 하나다. 블록은 표 묶음의
    맨 위 선과 정렬이 끊기는 선(표 아래 문장 앞)에서만 자른다.
    - 같은 표의 선: 바로 위 선과 x 시작·끝 차이가 table_rule_x_tolerance_ratio × 폭 안.
    - 기준 칸: 위 띠(위 선과의 사이)에서 칸이 가장 많은 행. 앞 선이 이미 표의 행 구분선이면 그 표의 기준 칸(머리글)과 비교해 칸이 많은 쪽.
    - 정렬: 띠의 행을 위에서부터 보며 각 칸이 기준 칸 하나에만 맞는지 본다(칸 범위가 기준 칸 가운데를 덮거나 왼쪽 끝 차이가
      table_column_align_ratio × 폭 안). 기준 칸 둘 이상에 걸친 칸(표를 가로지르는 문장)이 나오면 거기서 멈춘다. 맞은 기준 칸이 2개 이상이면 정렬.
    - 위 띠와 아래 띠(다음 선, 없으면 페이지 끝까지)가 모두 정렬되면 그 선은 표의 행 구분선이다.
    """
    ordered = sorted(lines)
    if len(ordered) < 2:
        return [y for y, _, _ in ordered]
    x_tolerance = width * cfg["table_rule_x_tolerance_ratio"]
    align = width * cfg["table_column_align_ratio"]
    clustered = cluster_rows([{"vy1": box[1], "vy2": box[3], "bbox": box} for box in text_boxes])
    rows = [[(item["bbox"][0], item["bbox"][2]) for item in row] for row in clustered]  # cluster_rows 가 x 순으로 정렬해 둔다
    centers = [sum(item["vy1"] + item["vy2"] for item in row) / (2 * len(row)) for row in clustered]

    def band(top: float, bottom: float) -> list[list[tuple[float, float]]]:
        return [row for row, center in zip(rows, centers) if top < center < bottom]

    def covered(band_rows: list[list[tuple[float, float]]], reference: list[tuple[float, float]]) -> int:
        columns: set[int] = set()
        for row in band_rows:
            hits = [[index for index, (rx1, rx2) in enumerate(reference) if x1 - align <= (rx1 + rx2) / 2 <= x2 + align or abs(x1 - rx1) <= align] for x1, x2 in row]
            if any(len(hit) >= 2 for hit in hits):
                break  # 표를 가로지르는 문장 = 표가 끝났다
            columns.update(hit[0] for hit in hits if len(hit) == 1)
        return len(columns)

    kept: list[float] = []
    table_columns: list[tuple[float, float]] | None = None  # 직전 선이 표의 행 구분선이면 그 표의 기준 칸
    for index, (y, x1, x2) in enumerate(ordered):
        interior = False
        if index > 0:
            above_y, above_x1, above_x2 = ordered[index - 1]
            below_y = ordered[index + 1][0] if index + 1 < len(ordered) else float(height)
            upper, lower = band(above_y, y), band(y, below_y)
            candidates = [row for row in upper if len(row) >= 2] + ([table_columns] if table_columns else [])
            reference = max(candidates, key=lambda row: (len(row), -row[0][0], row[0][1])) if candidates else None
            if (reference is not None and abs(x1 - above_x1) <= x_tolerance and abs(x2 - above_x2) <= x_tolerance
                    and covered(upper, reference) >= 2 and covered(lower, reference) >= 2):
                interior = True
                table_columns = reference
        if not interior:
            table_columns = None
            kept.append(y)
    return kept


def _unoverlapped(lines: Sequence[OcrLine]) -> list[tuple[float, float, float, float]]:
    """줄 간격이 좁으면 OCR 영역이 아랫줄·윗줄과 겹친다. 계측용 영역만 겹친 높이의 가운데에서 잘라 이웃 줄이 섞이지 않게 한다."""
    boxes = [list(line.bbox) for line in lines]
    for i, upper in enumerate(lines):
        for j, lower in enumerate(lines):
            if i == j or lower.bbox[1] <= upper.bbox[1]:
                continue
            width = min(upper.bbox[2], lower.bbox[2]) - max(upper.bbox[0], lower.bbox[0])
            overlap = upper.bbox[3] - lower.bbox[1]
            if width <= 0.3 * min(upper.bbox[2] - upper.bbox[0], lower.bbox[2] - lower.bbox[0]) or overlap <= 0:
                continue
            middle = lower.bbox[1] + overlap / 2
            boxes[i][3] = min(boxes[i][3], middle)
            boxes[j][1] = max(boxes[j][1], middle)
    return [tuple(box) for box in boxes]


class StitchedPage(NamedTuple):
    """이어 붙인 한 장: 가상 좌표로 옮기는 값(offset), 앞 장과 겹쳐 위에서 버릴 높이(cut), 남길 아래 끝 y(bottom), 앞 장과 겹치는가(overlapped)."""
    offset: float
    cut: float
    bottom: float
    overlapped: bool


def _letters_only(gray: np.ndarray, cfg: dict[str, Any]) -> np.ndarray:
    """글자만 남긴 명암: 명암이 자주 바뀌지 않는 행(빈 바탕·가로선)은 0으로 두고, 나머지 행에서 행 평균과 열 평균(세로선)을 뺀다.
    표 선이나 구분선이 같다는 것은 겹침의 근거가 아니다(SEAM-LINE)."""
    values = gray.astype(np.float32)
    lettered = (np.abs(np.diff(values, axis=1)) > cfg["letters_step_min"]).sum(axis=1) >= cfg["letters_steps_per_row_min"]
    result = np.zeros_like(values)
    if lettered.any():
        rows = values[lettered]
        rows = rows - rows.mean(axis=1, keepdims=True)
        result[lettered] = rows - rows.mean(axis=0, keepdims=True)
    return result


def _letters_match(above: np.ndarray, below: np.ndarray, height: int, cfg: dict[str, Any]) -> float:
    """앞 장 맨 아래 height 줄과 뒷장 맨 위 height 줄의 글자가 같은 정도(-1~1). 한쪽이라도 글자가 없으면 0."""
    height = min(height, above.shape[0], below.shape[0])
    first, second = _letters_only(above[-height:], cfg), _letters_only(below[:height], cfg)
    if min(first.std(), second.std()) <= cfg["letters_std_min"]:
        return 0.0
    return round(float((first * second).mean() / (first.std() * second.std())), 4)


def _overlap_height(above: np.ndarray, below: np.ndarray, strip_height: int, cfg: dict[str, Any]) -> int:
    """앞 장(above)의 맨 아래와 뒷장(below)의 맨 위가 겹친 높이. 없으면 0. 회색조, 시스템 띠는 뺀 본문이다(SEAM-LINE).

    후보는 둘이다: 앞 장 맨 아래 띠(strip_height)를 뒷장 위쪽 절반에서 찾은 자리들, 띠보다 짧은 겹침 높이들. 같은 문장이 되풀이되는 화면(동의마다 같은 거부권
    문장)에서는 띠가 엉뚱한 자리에도 맞으므로, 겹쳤다고 본 높이 전체의 글자를 견줘 가장 잘 맞는 후보를 쓴다. 띠 후보는 전체의 절반 이상이 맞아야 한다
    (장마다 고정된 앱 머리글 때문에 전부 맞지는 않는다)."""
    found: list[tuple[float, int]] = []
    strip = above[-strip_height:]
    if _letters_only(strip, cfg).std() > cfg["letters_std_min"]:
        search = below[:max(strip.shape[0] + 1, below.shape[0] // 2)]
        if search.shape[0] > strip.shape[0]:
            scores = cv2.matchTemplate(search, strip, cv2.TM_CCOEFF_NORMED)[:, 0]
            spots: list[int] = []
            for position in sorted((int(y) for y in np.flatnonzero(scores >= cfg["template_match_threshold"])), key=lambda y: (-round(float(scores[y]), 4), y)):
                if all(abs(position - spot) > cfg["short_overlap_min_px"] for spot in spots):
                    spots.append(position)
            for position in spots:
                height = position + strip.shape[0]
                score = _letters_match(above, below, height, cfg)
                if score >= cfg["overlap_match_threshold"]:
                    found.append((score, height))
    rows_above, rows_below = above.mean(axis=1), below.mean(axis=1)
    for height in range(int(cfg["short_overlap_min_px"]), min(strip_height, above.shape[0], below.shape[0]) + 1):
        if np.abs(rows_above[-height:] - rows_below[:height]).mean() > cfg["short_overlap_row_difference_max"]:
            continue   # 줄마다의 평균 명암부터 다르면 겹침이 아니다(빠른 거르기)
        score = _letters_match(above, below, height, cfg)
        if score >= cfg["short_overlap_match_threshold"]:
            found.append((score, height))
    return max(found)[1] if found else 0


def stitch_pages(images: Sequence[np.ndarray], pages: Sequence[Sequence[Region]] | None = None) -> list[StitchedPage]:
    """각 장을 이어 붙이는 자리(StitchedPage). 이미지를 다시 인코딩하지 않고 좌표만 잇는다.

    겹침 찾기(2026-11-25 사용자 승인, 유형 STITCH-FIXED-BAR): 앞 장의 아래 시스템 띠(내비게이션 바)와 뒷장의 위 시스템 띠(상태바)를 빼고,
    앞 장 본문 맨 아래 띠를 뒷장 본문 위쪽에서 찾는다(띠는 system_band_limits — 장마다 같은 화면 위치에 찍히는 고정 띠, 한글 행 보호).
    찾으면 뒷장의 겹친 높이(상태바 포함)를 버리고, 못 찾아도 뒷장 상태바는 버린다. 뒤에 장이 이어지는 앞 장은 내비게이션 바 앞까지만 남긴다.
    pages(장별 영역)가 없거나 띠가 없으면 예전과 같다(앞 장 맨 아래 띠를 뒷장 위쪽 절반에서 찾음).
    띠보다 짧은 겹침도 찾고, 겹쳤다고 본 높이 전체의 글자가 맞아야 겹침이다(_overlap_height, SEAM-LINE, 2026-12-24 사용자 지시 묶음 5-2).
    """
    cfg = config.thresholds()["stitching"]
    bar_cfg = config.thresholds()["system_bar"]
    if pages is not None:
        limits = [system_band_limits(image, regions, bar_cfg) for image, regions in zip(images, pages)]
    else:
        limits = [(0.0, float(image.shape[0])) for image in images]
    offsets: list[float] = []
    cuts: list[float] = []
    bottoms = [float(image.shape[0]) for image in images]
    overlapped = [False] * len(images)
    for index, image in enumerate(images):
        if index == 0:
            offsets.append(0.0)
            cuts.append(0.0)
            continue
        previous = images[index - 1]
        content_end, content_top = int(limits[index - 1][1]), int(limits[index][0])
        cut = float(content_top)
        if previous.shape[1] == image.shape[1]:
            strip_height = max(8, int(previous.shape[0] * cfg["duplicate_match_region_ratio"]))
            height = _overlap_height(cv2.cvtColor(previous[:content_end], cv2.COLOR_BGR2GRAY), cv2.cvtColor(image[content_top:], cv2.COLOR_BGR2GRAY), strip_height, cfg)
            if height:
                cut, overlapped[index] = float(content_top + height), True
        bottoms[index - 1] = float(content_end)
        offsets.append(offsets[-1] + content_end - cut)
        cuts.append(cut)
    return [StitchedPage(*values) for values in zip(offsets, cuts, bottoms, overlapped)]


def stitch_offsets(images: Sequence[np.ndarray], pages: Sequence[Sequence[Region]] | None = None) -> list[tuple[float, float]]:
    """각 장의 (virtual_offset, 앞 장과 겹쳐 버리는 상단 높이) — stitch_pages 의 앞 두 값."""
    return [(page.offset, page.cut) for page in stitch_pages(images, pages)]


def apply_virtual_coordinates(pages: Sequence[list[Region]], offsets: Sequence[tuple[float, float]], bottoms: Sequence[float] | None = None) -> list[Region]:
    """가상 Y좌표(vy1, vy2)를 붙이고, 겹친 영역에서 중복으로 읽힌 뒷장 상단 영역(상태바 포함)은 버린다.
    bottoms(장별 남길 아래 끝 y, stitch_pages)가 있으면 그 아래에서 시작하는 영역(다음 장이 이어지는 장의 내비게이션 바)도 버린다.
    이음매에 걸려 두 장에서 읽힌 줄·컨트롤은 한 번만 남긴다 — 한 장에서 잘렸으면 온전히 찍힌 장의 것(SEAM-LINE, 외부 감사 검증 IA-32)."""
    merged: list[Region] = []
    for index, (regions, (offset, overlap)) in enumerate(zip(pages, offsets)):
        bottom = bottoms[index] if bottoms is not None else None
        page_regions: list[Region] = []
        for region in regions:
            if overlap and region["bbox"][3] <= overlap + 1:
                continue
            if bottom is not None and region["bbox"][1] >= bottom:
                continue
            region["vy1"], region["vy2"] = round(region["bbox"][1] + offset, 1), round(region["bbox"][3] + offset, 1)
            page_regions.append(region)
        if overlap:
            seam = max(region["vy2"] for region in page_regions) if page_regions else 0.0
            above = [region for region in merged if region["page_index"] == index - 1 and region["vy2"] > offset and region["vy1"] < seam]
            end = bottoms[index - 1] if bottoms is not None else None
            kept = []
            for kind in ("text", "control"):
                upper = [Piece((r["bbox"][0], r["vy1"], r["bbox"][2], r["vy2"]), r["confidence"], end is not None and r["bbox"][3] >= end - 2, r) for r in above if r["kind"] == kind]
                lower = [Piece((r["bbox"][0], r["vy1"], r["bbox"][2], r["vy2"]), r["confidence"], r["bbox"][1] <= 2, r) for r in page_regions if r["kind"] == kind]
                kept += [piece.item for piece in merge_overlap(upper, lower)]
            merged = [region for region in merged if not any(region is item for item in above)]
            page_regions = kept
        merged.extend(page_regions)
    merged.sort(key=lambda region: (region["vy1"], region["bbox"][0], region["kind"], region["text"]))
    return merged


def opens_own_consent(regions: Sequence[Region], page_index: int, width: float = 0.0) -> bool:
    """page_index 장이 자기 동의 제목이나 자기 이름이 있는 동의 수단으로 시작하는가(PAGE-JOIN, 2026-12-24 사용자 지시 묶음 5-2). regions 는 이어 붙인 전체 영역.

    맨 윗줄(시스템 띠·기호 제외)이 블록 헤더('[필수] …'·체크박스 옆 '…동의')이거나 전체 동의이거나, 왼쪽 끝(또는 큰 글씨)에 홀로 있는 '…동의' 제목이거나
    개인정보 처리를 가리키는 '…안내' 제목이거나, 처리 이름을 적은 동의 문장이 붙은 체크박스이면 참이다. 두세 줄로 갈린 제목은 이어 읽는다.
    고지 칸 라벨·값, 표 칸의 항목 표지, 거부권 문장, 이름 없는 '동의합니다', 앞의 것을 가리키는 '위 …' 줄은 자기 제목이 아니다.
    팝업의 닫기 단추('×'·'X'·'닫기', 제목 끝에 붙어 읽힌 것 포함)는 제목의 글이 아니라 떼고 보고, 처리 이름을 적은 제목은 가운데에 있어도 제목이다(POPUP-OWN-TITLE,
    2026-12-26 사용자 지시). 제목 뒤의 괄호 설명은 다음 줄에서 닫혀도 제목에 딸린 말이다(POPUP-TITLE-NOTE, 2026-12-27 사용자 지시)."""
    from app.services.slot_detector import _split_inline, label_of  # 순환 import 방지
    dismiss = rx(config.patterns()["buttons"]["dismiss"])
    texts = [{**region, "text": CLOSE_TAIL.sub("", region["text"])} if CLOSE_TAIL.search(region["text"]) else region for region in regions
             if region["kind"] == "text" and not region.get("_system_ui") and not GLYPH_ONLY.fullmatch(compact(region["text"]) or " ")]
    own = [region for region in texts if region["page_index"] == page_index and not dismiss.search(compact(region["text"]))]
    if not own:
        return False
    padding = config.thresholds()["consent_block"]["checkbox_search_padding_px"]
    controls = [region for region in regions if region["kind"] == "control" and region["page_index"] == page_index]
    beside = {id(label) for label in (control_label(control, own, padding) for control in controls) if label is not None}
    items = item_marker_regions(texts, lambda region: id(region) in beside)
    rows = cluster_rows(own)
    first = rows[0]
    if any(label_of(region["text"]) or _split_inline(region["text"]) or marker("refers_above").search(compact(region["text"])) for region in first):
        return False
    for region in first:
        flags = _flags({**region, "_controls": [True] if id(region) in beside else []}, id(region) in items)
        if flags["header"] or flags["master"]:
            return True
        text = compact(region["text"])
        if id(region) in beside and marker("consent_word").search(text) and _names_processing(text) and not flags["agree"] and not _refusal_line(text):
            return True
    heights = sorted(region["vy2"] - region["vy1"] for region in own)
    left, right, middle, head = min(region["bbox"][0] for region in own), max(region["bbox"][2] for region in own), heights[len(heights) // 2], first[0]
    if len(first) > 1:
        return False
    leading = head["bbox"][0] - left <= middle or head["vy2"] - head["vy1"] >= middle * config.thresholds()["emphasis"]["font_scale_ratio_min"]
    if not leading and all(abs(head["bbox"][0] + head["bbox"][2] - span) > middle * 2 for span in (left + right, width)):   # 본문의 가운데 또는 화면(width)의 가운데
        return False   # 왼쪽 끝도 가운데도 아닌 줄(표의 값 칸 등)
    text, bottom = "", head["vy1"]
    for row in rows[:3]:
        line = compact(row[0]["text"])
        if len(row) > 1 or label_of(row[0]["text"]) or _split_inline(row[0]["text"]) or row[0]["vy1"] - bottom > middle or re.search(r"[.다요]$", text):
            break
        text, bottom = text + line, row[0]["vy2"]
        title = TITLE_NOTE.sub("", text)
        if _title_shaped(title) and (_names_processing(title) or (_consent_name(title) and (leading or len(title) >= CENTERED_NAME_MIN))):
            return True
    return False


class JoinedPages(NamedTuple):
    """여러 장(한 장 포함)을 이어 붙인 결과. joins: 앞 장과 겹치지 않은 장의 page_index → 'separate'(자기 동의로 시작, 또는 이어 붙이지 않기로 한 분석) |
    'continued'(이어 보되 이어진 화면인지 확인 필요). 겹친 장과 첫 장은 넣지 않는다."""
    regions: list[Region]
    separators: list[float]
    total_height: float
    stitched: list[StitchedPage]
    joins: dict[int, str]

    @property
    def separate_starts(self) -> list[float]:
        return [self.stitched[index].offset for index in sorted(self.joins) if self.joins[index] == "separate"]

    def page_info(self, index: int) -> dict[str, Any]:
        """분석 pages 항목에 적는 좌표와 이음 상태(join 은 겹치지 않은 장에만)."""
        return {"virtual_offset": self.stitched[index].offset, "overlap": self.stitched[index].cut, **({"join": self.joins[index]} if index in self.joins else {})}


def join_pages(images: Sequence[np.ndarray], pages: Sequence[list[Region]], separators_by_page: Sequence[Sequence[float]],
               raw_lines: Sequence[Sequence[tuple[float, float, float]]], stitch: bool = True) -> JoinedPages:
    """장마다 뽑은 영역·구분선을 한 화면의 가상 좌표로 잇는다. 분석(pipeline)·오프라인(offline)·대비 측정(scripts/measure_contrast.py)이 같이 쓴다."""
    if stitch:
        stitched = stitch_pages(images, pages)
    else:
        stitched, top = [], 0.0
        for image in images:
            stitched.append(StitchedPage(top, 0.0, float(image.shape[0]), False))
            top += image.shape[0]
    regions = apply_virtual_coordinates(pages, [(page.offset, page.cut) for page in stitched], [page.bottom for page in stitched])
    total_height = max((page.offset + image.shape[0] for image, page in zip(images, stitched)), default=0.0)
    if stitch and len(images) > 1:  # 여러 장: 이어 붙인 좌표에서 구분선을 한 번에 거른다(장 끝 표 테두리, STITCH-FIXED-BAR)
        separators = stitched_separators(raw_lines, stitched, regions, [image.shape[1] for image in images], total_height)
    else:
        separators = [value + page.offset for values, page in zip(separators_by_page, stitched) for value in values if page.cut < value < page.bottom]
    read = {region["page_index"] for region in regions if region["kind"] == "text" and not region.get("_system_ui")}
    joins = {index: "separate" if not stitch or opens_own_consent(regions, index, float(images[index].shape[1])) else "continued" for index in range(1, len(images))
             if not stitched[index].overlapped and index in read and any(before in read for before in range(index))}
    return JoinedPages(regions, separators, total_height, stitched, joins)


def cluster_rows(regions: Sequence[Region]) -> list[list[Region]]:
    """세로 가운데가 가까운 영역을 한 행으로 묶는다. 허용치는 비교하는 글자 중 작은 쪽의 높이로 정한다 — 캡처 전체 높이로 정하면
    긴 문서에서 위아래 줄이 한 행이 된다(ROW-LETTER-HEIGHT, 2026-12-24)."""
    cfg = config.thresholds()["coordinate"]
    rows: list[list[Region]] = []
    for region in sorted(regions, key=lambda item: ((item["vy1"] + item["vy2"]) / 2, item["bbox"][0])):
        center = (region["vy1"] + region["vy2"]) / 2
        if rows:
            height = min(item["vy2"] - item["vy1"] for item in [region, *rows[-1]])
            tolerance = max(cfg["row_tolerance_min_px"], height * cfg["row_tolerance_text_ratio"])
            if abs(center - sum((r["vy1"] + r["vy2"]) / 2 for r in rows[-1]) / len(rows[-1])) <= tolerance:
                rows[-1].append(region)
                continue
        rows.append([region])
    for row in rows:
        row.sort(key=lambda item: item["bbox"][0])
    return rows


def media_child_rows(items: Sequence[tuple[str, float, float, float, float]]) -> list[tuple[int, list[int]]]:
    """수신 동의 줄과 그 아래 매체 하위 줄(CHECK-ICON-MEDIA-CHILD): [(부모 줄 순번, [하위 줄 순번, …])]. items: (글자, x1, y1, x2, y2).

    부모 = '…수신 동의'로 끝나는 줄(markers.media_parent). 하위 줄 = 부모 바로 아래로 끊기지 않고 이어지는 줄(간격이 부모 글자 높이의 MEDIA_CHILD_GAP 배 이하,
    부모보다 왼쪽에서 시작하지 않음) 중 맨 앞 글자 영역이 매체 이름뿐인 줄(markers.media_name). 매체 이름에 '[선택]' 표지나 '수신 동의'가 붙은 줄(markers.media_item)은
    부모보다 들여 썼을 때만 하위 줄이고, 그 줄의 나머지 매체 칸도 함께 센다(MEDIA-CHILD-NAMED, 2026-12-26 사용자 지시). 그렇지 않은 줄이 나오면 멈춘다."""
    parent, media, named = marker("media_parent"), marker("media_name"), marker("media_item")
    lines: list[list[int]] = []
    for index in sorted((i for i, item in enumerate(items) if not GLYPH_ONLY.fullmatch(item[0] or " ")), key=lambda i: (items[i][2] + items[i][4], items[i][1])):
        middle = (items[index][2] + items[index][4]) / 2
        if lines and items[lines[-1][0]][2] <= middle <= items[lines[-1][0]][4]:
            lines[-1].append(index)
        else:
            lines.append([index])
    heads = [min(line, key=lambda i: items[i][1]) for line in lines]
    line_of = {head: line for head, line in zip(heads, lines)}
    found: list[tuple[int, list[int]]] = []
    for position, head in enumerate(heads):
        if not parent.search(compact(items[head][0])):
            continue
        height, bottom, children = items[head][4] - items[head][2], items[head][4], []
        own_medium = bool(named.fullmatch(compact(items[head][0])))   # '이메일 수신 동의'처럼 스스로 한 매체의 동의인 줄은 다른 매체 동의의 부모가 아니다
        for child in heads[position + 1:]:
            text, indent = compact(items[child][0]), items[child][1] - items[head][1]
            if items[child][2] - bottom > height * MEDIA_CHILD_GAP or indent < -height * 0.5:
                break
            if media.fullmatch(text):
                children.append(child)
            elif named.fullmatch(text) and indent > height * 0.5 and not own_medium:
                children.extend(cell for cell in line_of[child] if named.fullmatch(compact(items[cell][0])))
            else:
                break
            bottom = items[child][4]
        if children:
            found.append((head, children))
    return found


def _control_beside(box: Sequence[float], controls: Sequence[features.Control], max_gap: float) -> bool:
    """그 줄의 앞쪽(왼쪽 끝 바로 앞, 또는 줄 상자 안 왼쪽)에 그림으로 잡힌 컨트롤이 있는가."""
    return any(control.bbox[1] < (box[1] + box[3]) / 2 < control.bbox[3] and box[0] - max_gap <= control.bbox[2] and control.bbox[0] <= box[0] + max_gap for control in controls)


def _check_ticks(regions: Sequence[Region], children: set[int], max_gap: float) -> set[int]:
    """라벨 줄(children) 바로 왼쪽에 체크 기호만 읽힌 글자 영역의 순번."""
    ticks = set()
    for index, region in enumerate(regions):
        if not CHECK_GLYPH.fullmatch(region["text"].strip()):
            continue
        x1, y1, x2, y2 = region["bbox"]
        if any(regions[child]["bbox"][1] <= (y1 + y2) / 2 <= regions[child]["bbox"][3] and -2 <= regions[child]["bbox"][0] - x2 <= max_gap for child in children):
            ticks.add(index)
    return ticks


def _centered_lines(control: Region, texts: Sequence[Region], padding: float) -> list[list[Region]]:
    """컨트롤이 세로 가운데에 놓인 여러 줄(위에서 아래로, 줄마다 이어진 글자 영역들). 컨트롤이 한 줄에 맞춰져 있으면 빈 목록(TITLE-WRAP).

    줄들은 컨트롤 바로 오른쪽에서 왼쪽 끝이 맞고 글자 높이 안의 간격으로 이어진다. 한 제목(_one_title)인 묶음이 있으면 그것, 없으면 컨트롤 위아래의 두 줄이다."""
    side = control["vy2"] - control["vy1"]
    middle = (control["vy1"] + control["vy2"]) / 2
    lines: list[list[Region]] = []
    for row in cluster_rows([text for text in texts if text["page_index"] == control["page_index"] and text["bbox"][0] >= control["bbox"][0]
                             and text["vy1"] < control["vy2"] + side * 3 and text["vy2"] > control["vy1"] - side * 3]):
        line = row[:1]
        for text in row[1:]:   # OCR 이 한 줄을 나눠 읽은 조각만 잇는다(오른쪽 끝의 '>'·'보기'는 떨어져 있다)
            if text["bbox"][0] - line[-1]["bbox"][2] > text["vy2"] - text["vy1"]:
                break
            line.append(text)
        if line[0]["bbox"][0] - control["bbox"][2] <= max(padding, side * 4):
            lines.append(line)

    def centre(line: Sequence[Region]) -> float:
        return (line[0]["vy1"] + line[0]["vy2"]) / 2

    def follows(upper: Region, lower: Region) -> bool:
        height = min(upper["vy2"] - upper["vy1"], lower["vy2"] - lower["vy1"])
        return (upper["vy1"] + upper["vy2"]) / 2 < lower["vy1"] <= upper["vy2"] + height and abs(lower["bbox"][0] - upper["bbox"][0]) <= height

    # 한 줄에 맞춘 컨트롤은 두 줄 묶음의 가운데에서 줄 간격의 절반만큼 떨어져 있다. 그 절반(간격의 1/4) 안이면 묶음의 가운데로 본다.
    centered = [run for start in range(len(lines)) for end in range(start + 2, len(lines) + 1) for run in [lines[start:end]]
                if all(follows(upper[0], lower[0]) for upper, lower in zip(run, run[1:]))
                and abs((centre(run[0]) + centre(run[-1])) / 2 - middle) <= (centre(run[1]) - centre(run[0])) / 4]
    return next((run for run in centered if _one_title(run)), next((run for run in centered if len(run) == 2), []))


def _one_title(lines: Sequence[Sequence[Region]]) -> bool:
    """이어진 줄들이 한 제목인가: 마지막 줄 전에는 끝나지 않은 글이고, 둘째 줄부터는 새 표지·고지 라벨로 시작하지 않으며, 이어 읽으면
    '…동의'·'…안내' 제목이나 동의 문장이다."""
    from app.services.slot_detector import _split_inline, label_of  # 순환 import 방지
    texts = [compact("".join(region["text"] for region in line)) for line in lines]
    if any(_consent_name(text) or marker("notice_title_end").search(text) or marker("agree_statement").search(text) or SENTENCE_CLOSE.search(text) for text in texts[:-1]):
        return False
    if any(label_of(line[0]["text"]) or _split_inline(line[0]["text"]) or _starts_with_marker(text) for line, text in zip(lines[1:], texts[1:])):
        return False
    joined = "".join(texts)
    return _consent_name(joined) or bool(marker("notice_title_end").search(joined) or rx(config.patterns()["fragments"]["consent_statement"]).search(joined))


def _starts_with_marker(text: str) -> bool:
    """압축 텍스트가 '[필수]'·'[선택]' 표지로 시작하고 뒤에 글이 이어지는가."""
    return any(MARKER_HEAD.fullmatch(text[:match.start()]) and not MARKER_TAIL.fullmatch(text[match.end():]) for match in _marker_matches(text))


def join_wrapped_titles(texts: Sequence[Region], controls: Sequence[Region]) -> list[Region]:
    """컨트롤이 가운데에 놓인 여러 줄 제목을 한 영역으로 합친 목록(TITLE-WRAP, 2026-12-24 사용자 지시). 합친 영역은 첫 줄의 id 를 쓰고 모든 줄을
    덮으며, 나머지 영역의 id 는 merged_region_ids 에 둔다. 합칠 것이 없으면 받은 영역 그대로다."""
    padding = config.thresholds()["consent_block"]["checkbox_search_padding_px"]
    merged: dict[int, Region] = {}
    dropped: set[int] = set()
    for control in controls:
        lines = _centered_lines(control, texts, padding) if control["kind"] == "control" else []
        parts = [region for line in lines for region in line]
        if not lines or any(id(part) in merged or id(part) in dropped for part in parts) or not _one_title(lines):
            continue
        boxes = [part["bbox"] for part in parts]
        merged[id(parts[0])] = {**parts[0], "text": " ".join(part["text"].strip() for part in parts), "vy1": min(part["vy1"] for part in parts), "vy2": max(part["vy2"] for part in parts),
                                "bbox": [min(box[0] for box in boxes), min(box[1] for box in boxes), max(box[2] for box in boxes), max(box[3] for box in boxes)],
                                "merged_region_ids": [part["id"] for part in parts[1:] if "id" in part], "_parts": parts}
        dropped.update(id(part) for part in parts[1:])
    return [merged.get(id(text), text) for text in texts if id(text) not in dropped]


def control_label(control: Region, texts: Sequence[Region], padding: float) -> Region | None:
    """컨트롤의 라벨: 같은 행(컨트롤과 글자 줄 중 낮은 쪽 높이의 40% 이상 겹침)에서 가장 가까운 텍스트(오른쪽 라벨 우선). 가까운 텍스트가 없으면 None.
    컨트롤이 이어진 여러 줄의 가운데에 있으면 첫 줄이 라벨이다(둘째 줄은 제목의 나머지이거나 설명). 단 둘째 줄이 '[필수]'·'[선택]'으로 시작하면 가까운 쪽을 고른다."""
    lines = _centered_lines(control, texts, padding)
    if lines and not any(_starts_with_marker(compact(line[0]["text"])) for line in lines[1:]):
        return lines[0][0]
    cx1, _, cx2, _ = control["bbox"]
    side = control["vy2"] - control["vy1"]
    best, best_distance = None, None
    for text in texts:
        overlap = min(control["vy2"], text["vy2"]) - max(control["vy1"], text["vy1"])
        if overlap < min(side, text["vy2"] - text["vy1"]) * 0.4:   # 토글은 글자보다 커서 두 줄 제목의 가운데에 있으면 한 줄과 조금만 겹친다
            continue
        tx1, _, tx2, _ = text["bbox"]
        gap = tx1 - cx2 if tx1 >= cx1 else cx1 - tx2
        distance = max(0.0, gap) + (0 if tx1 >= cx1 else side)  # 오른쪽 라벨 우선
        if gap <= max(padding, side * 4) and (best_distance is None or distance < best_distance):
            best, best_distance = text, distance
    return best


def labelled_control_ids(regions: Sequence[Region]) -> set[str]:
    """라벨(같은 행의 가까운 텍스트)이 붙은 컨트롤 영역의 id. 영역을 바꾸지 않는다(규칙 평가 단계에서 다시 계산, 구조 개선 2단계)."""
    padding = config.thresholds()["consent_block"]["checkbox_search_padding_px"]
    texts = [region for region in regions if region["kind"] == "text"]
    return {control["id"] for control in regions if control["kind"] == "control" and control_label(control, texts, padding) is not None}


def attach_controls(regions: Sequence[Region]) -> None:
    """컨트롤을 같은 행의 가장 가까운 텍스트(라벨)에 연결한다."""
    padding = config.thresholds()["consent_block"]["checkbox_search_padding_px"]
    texts = [region for region in regions if region["kind"] == "text"]
    for control in (region for region in regions if region["kind"] == "control"):
        best = control_label(control, texts, padding)
        control["_label"] = best
        if best is not None:
            best.setdefault("_controls", []).append(control)


def own_consent_toggles(texts: Sequence[Region]) -> set[int]:
    """'모두·전체 동의' 표지가 있지만 화면 전체 동의가 아니라 그 줄 자체가 동의인 줄의 id()(TOGGLE-OWN-CONSENT, 2026-12-23 사용자 지시).

    전체 동의는 따로 고르는 동의들을 한 번에 고르는 줄이다. 그래서
    - 처리 사항을 적은 줄은 그 사항마다 따로 고르는 줄(컨트롤이 붙었거나 '[필수]'·'[선택]' 표지가 있는 다른 줄)이 있을 때만 전체 동의다.
    - 처리 사항을 적지 않은 줄('위 내용에 모두 동의합니다')은 화면의 유일한 동의 수단이고 고지 칸이 있으면 그 고지에 대한 동의다. 따로 있는
      동의 제목('[필수]'·'[선택]' 표지 또는 '…동의')이 하나면 고지 칸 아래에 있을 때만이다(위에 있으면 그 제목이 개별 동의이고 이 줄은 전체 동의다)."""
    from app.services.case_router import notice_fields, privacy_matters  # 순환 import 방지
    from app.services.slot_detector import detect_slots
    toggles = [text for text in texts if marker("master_toggle").search(compact(text["text"]))]
    if not toggles:
        return set()
    others = [text for text in texts if not any(text is toggle for toggle in toggles)]
    controlled = [text for text in others if text.get("_controls")]
    tagged = [text for text in others if _edge_marker(compact(text["text"]), "mandatory") or _edge_marker(compact(text["text"]), "optional")]
    titled = [text for text in others if any(text is tag for tag in tagged) or _consent_name(compact(text["text"]))]
    offered = {matter for text in [*controlled, *tagged] for matter in privacy_matters(compact(text["text"]))}
    own: set[int] = set()
    for toggle in toggles:
        matters = privacy_matters(compact(toggle["text"]))
        if matters:
            if not matters <= offered:
                own.add(id(toggle))
        elif len(toggles) == 1 and toggle.get("_controls") and not controlled and len(titled) <= 1:
            around = [text for text in others if not titled or text["vy1"] < toggle["vy1"]]
            slots = {slot["slot_type"]: slot for slot in detect_slots([{"id": str(index), **text} for index, text in enumerate(around)], max((text["vy2"] for text in texts), default=0.0))}
            if notice_fields(slots):
                own.add(id(toggle))
    return own


def _flags(region: Region, item: bool = False, media_parent: bool = False, own_consent: bool = False) -> dict[str, bool]:
    """item: 이 줄의 '필수'·'선택' 표지가 항목 표지(item_marker_regions)면 그 표지로는 헤더가 되지 않는다(2단계 원리 1).
    거부권·간주 문장 줄은 표지로 시작해도 헤더가 아니다(2단계 원리 2 — '필수 개인정보 … 동의하지 않을 수 있으나')."""
    text = compact(region["text"])
    has_control = bool(region.get("_controls"))
    # 매체 하위 줄이 딸린 수신 동의 줄의 '모두 동의'는 매체별 일괄 선택이지 화면 전체 동의가 아니다(CHECK-ICON-MEDIA-CHILD b)
    master = bool(marker("master_toggle").search(text)) and not media_parent and not own_consent
    agree = bool(marker("agree_statement").search(text)) and not media_parent   # 매체별 선택이 딸린 '…수신에 동의합니다' 뒤에서 동의가 끝나지 않는다
    labelled = (not item and (_edge_marker(text, "mandatory") or _edge_marker(text, "optional"))) or bool(marker("notice_label").search(text))
    # 표 셀 안의 '[필수]'·'[선택]'(항목 구분 표시)만 있는 셀은 동의 블록 제목이 아니다. 제목이 되려면 표시 말고도 내용이 있어야 한다.
    if labelled and len(re.sub(r"[\[\]()<>:\s]|필수|선택|안내|고지|알림", "", text)) < 2:
        labelled = False
    titled = bool(marker("consent_title").search(text)) and has_control and not agree
    header = (labelled or titled) and not master and not agree and not _refusal_line(text)
    return {"master": master, "agree": agree and not master, "header": header}


def _edge_marker(text: str, name: str) -> bool:
    """'필수'·'선택' 표지가 줄 앞쪽(번호·기호 뒤 포함) 또는 줄 끝에 있는지(문장 중간의 표지는 헤더가 아니다)."""
    return any(MARKER_HEAD.fullmatch(text[:match.start()]) or MARKER_TAIL.fullmatch(text[match.end():]) for match in marks(name, text))


def _title_key(text: str) -> str:
    """제목 비교용: 압축 텍스트에서 '필수'·'선택' 표지, 번호·기호·괄호를 지운 것."""
    return re.sub(r"[\d①-⑳\W_]", "", TITLE_MARKER.sub("", compact(text)))


def _opposite_choice(first: str, second: str) -> bool:
    """한쪽 제목은 '필수', 다른 쪽은 '선택'인가 — 이름이 같아도 따로 받는 두 동의다(SAME-NAME-CHOICE, 2026-12-26 사용자 지시)."""
    kinds = [{name for name in ("mandatory", "optional") if marks(name, compact(text))} for text in (first, second)]
    return all(kinds) and not kinds[0] & kinds[1]


def _marker_matches(text: str) -> list[re.Match[str]]:
    return sorted([*marks("mandatory", text), *marks("optional", text)], key=lambda match: match.start())


def _consent_name(text: str) -> bool:
    """표지를 뗀 줄이 동의 이름('…동의'·'…동의서')인가 — 동의 이름에 붙은 표지는 항목 표지가 아니라 그 동의의 표지다."""
    return bool(marker("consent_title").search(TITLE_MARKER.sub("", text).rstrip(".:·")))


def _column_of(cell: Region, columns: Sequence[Region]) -> int:
    """칸이 속한 머리글 칸: 가운데 거리 또는 왼쪽 끝 거리가 가장 가까운 칸(slot_detector 머리글 행 표와 같은 기준)."""
    center = (cell["bbox"][0] + cell["bbox"][2]) / 2
    return min(range(len(columns)), key=lambda index: min(abs(center - (columns[index]["bbox"][0] + columns[index]["bbox"][2]) / 2),
                                                          abs(cell["bbox"][0] - columns[index]["bbox"][0])))


def item_marker_regions(texts: Sequence[Region], beside_control=None, cuts: Sequence[float] = ()) -> set[int]:
    """'필수'·'선택' 표지가 항목 표지인 글자 영역의 id() — 항목 표지는 동의 헤더가 아니다(2단계 원리 1, 2026-12-13 사용자 지시).

    항목 표지는 블록 경계·유형 판정·슬롯 표 읽기의 '새 블록 시작'에 쓰지 않는다. 동의 헤더는 블록의 제목 줄이거나 컨트롤 옆 줄일 때만이다.
    - ITEM-MARKER-CELL 표 칸: 머리글 행 표(라벨 칸 2개 이상인 행)의 본문 칸 — 같은 행에 다른 칸이 있거나 첫 열이 아닌 칸.
      본문은 머리글 아래로 새 머리글 행·표를 가로지르는 한 줄(표 폭 80% 초과)·문장 슬롯 줄('※' 줄)·블록 구분선(cuts)·큰 간격이 나오기 전까지다.
      라벨 열 표의 값 칸(왼쪽 라벨 칸 오른쪽, 라벨에서 줄 높이 3.5배 안) — 2단계 보류 뒤 2026-12-13 사용자 결정으로 넣음.
    - ITEM-MARKER-LIST 목록 줄 중간: 줄 앞 표지인데 바로 윗줄(같은 문단)이 쉼표·슬래시로 끝나거나, 윗줄이 값에 표지가 붙은 '라벨: 값' 목록 줄.
      한 줄에 표지가 둘 이상이고 목록 구분자(쉼표·슬래시)가 있는 줄(항목마다 붙은 표지).
    - LABEL-QUALIFIED 고지 라벨 뒤에 붙은 표지('수집 항목(필수)').
    컨트롤 옆 줄(beside_control)과 동의 이름('…동의')에 붙은 표지는 항목 표지가 아니다. 문구 목록은 쓰지 않는다(위치·구조만).
    """
    from app.services.slot_detector import _is_sentence_slot, label_of  # 순환 import 방지

    near_control = beside_control or (lambda region: False)

    def candidate(region: Region) -> bool:
        text = compact(region["text"])
        return bool(_marker_matches(text)) and not _consent_name(text) and not near_control(region)

    if not any(candidate(region) for region in texts):
        return set()
    rows = cluster_rows(texts)
    items = {id(region) for region in texts if candidate(region) and label_of(region["text"])}   # 고지 라벨에 붙은 표지('2. 수집 항목(필수)', LABEL-QUALIFIED)
    # ITEM-MARKER-CELL: 머리글 행 표의 본문 칸
    for index, header in enumerate(rows):
        if sum(1 for cell in header if label_of(cell["text"])) < 2:
            continue
        columns = [cell for cell in header if label_of(cell["text"]) or len(compact(cell["text"])) <= HEADER_CELL_MAX]
        left, right = min(cell["bbox"][0] for cell in columns), max(cell["bbox"][2] for cell in columns)
        height = max(cell["vy2"] - cell["vy1"] for cell in columns)
        bottom = max(cell["vy2"] for cell in header)
        for below in rows[index + 1:]:
            top = min(cell["vy1"] for cell in below)
            if top - bottom > height * TABLE_ROW_GAP or any(bottom <= cut <= top for cut in cuts):
                break
            if sum(1 for cell in below if label_of(cell["text"])) >= 2:
                break
            if len(below) == 1:
                only = below[0]
                text = compact(only["text"])
                if text.startswith("※") or _is_sentence_slot(text) or only["bbox"][2] - only["bbox"][0] > (right - left) * 0.8:
                    break
            placed = {_column_of(cell, columns) for cell in below}
            for cell in below:
                if candidate(cell) and (len(placed) >= 2 or _column_of(cell, columns) > 0):
                    items.add(id(cell))
            bottom = max(bottom, max(cell["vy2"] for cell in below))
    # ITEM-MARKER-CELL: 라벨 열 표의 값 칸(라벨이 둘 이상인 머리글 행의 라벨은 라벨 열이 아니다). 2단계에서 보류했다가 CMN-04-01 종류별 주 문장
    # 판정과 함께 넣음(2026-12-13 사용자 결정 — 보류 사유였던 offlineqr CMN-04-01 은 주 문장 판정으로 정답 근거(홍보 연락 미강조)대로 미흡).
    row_labels = {id(cell): sum(1 for other in row if label_of(other["text"])) for row in rows for cell in row}
    labels = [region for region in texts if label_of(region["text"]) and row_labels.get(id(region), 0) < 2]
    for region in texts:
        if id(region) in items or not candidate(region):
            continue
        center = (region["vy1"] + region["vy2"]) / 2
        owners = [label for label in labels if label["bbox"][2] <= region["bbox"][0] + 2 and label["vy1"] <= center]
        if not owners:
            continue
        owner = max(owners, key=lambda label: (label["vy1"], label["bbox"][0]))
        if center - (owner["vy1"] + owner["vy2"]) / 2 <= (owner["vy2"] - owner["vy1"]) * 3.5:
            items.add(id(region))
    # ITEM-MARKER-LIST: 목록 줄 중간
    for region in texts:
        if id(region) in items or not candidate(region):
            continue
        text = compact(region["text"])
        matches = _marker_matches(text)
        if len(matches) >= 2 and LIST_SEPARATOR.search(text):
            items.add(id(region))
            continue
        if not MARKER_HEAD.fullmatch(text[:matches[0].start()]):
            continue
        height = region["vy2"] - region["vy1"]
        above = [other for other in texts if other is not region and other["vy2"] <= region["vy1"] + height * 0.3
                 and region["vy1"] - other["vy2"] <= height and abs(other["bbox"][0] - region["bbox"][0]) <= height * 1.5]
        if not above:
            continue
        upper = max(above, key=lambda other: (other["vy2"], -other["bbox"][0]))
        upper_text = compact(upper["text"])
        if LIST_END.search(upper_text):
            items.add(id(region))
            continue
        value = normalize(upper["text"]).split(":", 1)
        if len(value) == 2 and label_of(value[0]) and _marker_matches(compact(value[1])) and not SENTENCE_CLOSE.search(upper_text):
            items.add(id(region))
    return items


def table_label_cells(texts: Sequence[Region]) -> set[int]:
    """표 라벨·머리글 칸인 글자 영역의 id() — 머리글 행 표의 머리글 행(라벨 칸이 둘 이상인 행의 라벨 칸과 라벨 아닌 짧은 칸),
    라벨 열 표의 라벨 칸(값이 오른쪽에 있는 라벨이 둘 이상 세로로 겹치는 열, 그 사이의 라벨 아닌 칸·두 줄로 갈린 조각 포함).
    강조 기준선 표본에서 바탕색이 다른 칸을 빼는 데 쓴다(BASELINE-TINTED-LABEL, 2026-12-21). 라벨 어휘(label_of)와 위치만 본다."""
    from app.services.slot_detector import label_of, merge_split_labels  # 순환 import 방지

    source = {str(index): region for index, region in enumerate(texts)}
    cells = merge_split_labels([{**region, "id": key} for key, region in source.items()])   # 블록을 나눈 직후에는 영역 id 가 없어 순번을 쓴다
    found: set[str] = set()

    def add(cell: Region) -> None:
        found.update([cell["id"], *cell.get("merged_region_ids", [])])

    for row in cluster_rows(cells):
        if sum(1 for cell in row if label_of(cell["text"])) >= 2:
            for cell in row:
                if label_of(cell["text"]) or len(compact(cell["text"])) <= HEADER_CELL_MAX:
                    add(cell)

    def beside(label: Region) -> list[Region]:
        return [cell for cell in cells if cell is not label and cell["bbox"][0] >= label["bbox"][2] - 2 and cell["vy1"] < label["vy2"] and cell["vy2"] > label["vy1"]]

    labels = [(cell, values) for cell in cells if cell["id"] not in found and label_of(cell["text"]) for values in [beside(cell)] if values]
    for label, _ in labels:
        column = [(cell, values) for cell, values in labels if cell["bbox"][0] < label["bbox"][2] and cell["bbox"][2] > label["bbox"][0]]
        if len(column) < 2:
            continue
        left, right = min(cell["bbox"][0] for cell, _ in column), max(cell["bbox"][2] for cell, _ in column)
        top, bottom = min(cell["vy1"] for cell, _ in column), max(cell["vy2"] for cell, _ in column)
        value_x = min(value["bbox"][0] for _, values in column for value in values)
        for cell in cells:
            if cell["bbox"][2] <= value_x + 2 and cell["bbox"][0] < right and cell["bbox"][2] > left and top <= (cell["vy1"] + cell["vy2"]) / 2 <= bottom:
                add(cell)
    return {id(source[key]) for key in found}


def _without_tinted_labels(sample: Sequence[Region], texts: Sequence[Region], cfg: dict[str, Any]) -> list[Region]:
    """기준선 표본에서 바탕색이 다른 표 라벨·머리글 칸을 뺀다(BASELINE-TINTED-LABEL, 2026-12-21). 나머지 표본의 배경 중앙값과
    background_contrast_min 이상 다른 칸만 — 배경이 같은 머리글 칸은 그대로 둔다(사용자 결정 대기)."""
    cells = table_label_cells(texts)
    plain = [region for region in sample if id(region) not in cells and region["_metrics"].font_height_px > 0]
    if not cells or not plain:
        return list(sample)
    background = features.baseline_of([region["_metrics"] for region in plain])["background_lab"]
    return [region for region in sample if id(region) not in cells
            or features.r4(features.delta_e(region["_metrics"].background_lab, background) / 100.0) < cfg["background_contrast_min"]]


def _header_row_only(texts: Sequence[Region]) -> bool:
    """표 머리글 행만 있는 조각인가: 한 행에 칸 2개 이상, 라벨 칸 2개 이상, 나머지 칸은 짧은 머리글(구분·서비스 등)."""
    from app.services.slot_detector import label_of  # 순환 import 방지
    if len(texts) < 2 or len(cluster_rows(texts)) != 1:
        return False
    return (sum(1 for region in texts if label_of(region["text"])) >= 2
            and all(label_of(region["text"]) or len(compact(region["text"])) <= HEADER_CELL_MAX for region in texts))


def _refusal_paragraph(texts: Sequence[Region]) -> bool:
    """거부권·불이익 문단만 있는 조각인가: 한 줄에 글자 영역 하나씩이고, 줄을 이어 문장(문장부호·'다'로 끝)으로 나누면 모든 문장이
    거부권·불이익·간주 문장이다(거부권·불이익 라벨 줄은 문단 머리로 둔다)."""
    from app.services.slot_detector import label_of  # 순환 import 방지
    rows = cluster_rows(texts)
    if not rows or any(len(row) != 1 for row in rows):
        return False
    slots = config.patterns()["slots"]
    patterns = [rx(slots["refusal_right"]["sentence"]), rx(slots["disadvantage"]["sentence"]), rx(config.patterns()["fragments"]["continuation"])]
    sentences, current = [], ""
    for row in rows:
        text = compact(row[0]["text"])
        if not current and label_of(row[0]["text"]) in ("refusal_right", "disadvantage"):
            continue
        current += text
        if SENTENCE_CLOSE.search(text):
            sentences.append(current)
            current = ""
    if current:
        sentences.append(current)
    return bool(sentences) and all(any(pattern.search(sentence) for pattern in patterns) for sentence in sentences)


def _attach_fragments(segments: list[dict[str, Any]], has_slot_text, cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """표 머리글 행·거부권 문단은 단독 블록이 되지 않는다(2단계 원리 2, 2026-12-13 사용자 지시 — 유형 ATTACH-HEADER-ROW·ATTACH-REFUSAL).

    헤더·컨트롤이 없는 조각 중 표 머리글 행만 있는 조각은 바로 아래 조각(표 본문)에, 거부권·불이익 문단만 있는 조각은 바로 위 동의 조각
    (헤더·컨트롤·슬롯이 있거나 줄이 많은 조각)에 붙인다. 위에 붙일 조각이 없으면 아래 조각에 붙이고, 머리글 행은 아래 조각에 제목이 있으면
    위 조각에 붙인다. 아래 조각에는 제목(헤더)이 없을 때만 붙인다 — 다음 동의 제목 앞의 문장은 그 동의의 것이 아니다. 전체 동의 조각에는
    붙이지 않는다(붙일 곳이 없으면 예전처럼 둔다).
    예외: 문서 맨 끝의 거부권 문단 앞에 동의 조각(헤더·컨트롤)이 둘 이상이면 공통 거부권이라 한 블록에 붙이지 않는다 — 판정 단위 단계
    (pipeline._share_trailing_refusal, 공통 범위 표지)가 앞의 모든 동의에 적용한다(CLAUDE.md '문서 하단의 공통 거부권 문구').
    """
    def kind(segment: dict[str, Any]) -> str | None:
        if segment["header"] is not None or segment["is_master"] or segment["has_control"]:
            return None
        texts = [region for region in segment["regions"] if region["kind"] == "text"]
        return "header_row" if _header_row_only(texts) else "refusal" if _refusal_paragraph(texts) else None

    def consent_like(segment: dict[str, Any]) -> bool:
        return not segment["is_master"] and (segment["header"] is not None or segment["has_control"] or has_slot_text(segment)
                                             or segment["text_count"] > cfg["preamble_max_lines"])

    def absorb(target: dict[str, Any], sources: Sequence[dict[str, Any]]) -> None:
        for source in sources:
            target["regions"].extend(source["regions"])
            target["text_count"] += source["text_count"]
            target["row_count"] += source["row_count"]
            target["has_control"] = target["has_control"] or source["has_control"]

    result: list[dict[str, Any]] = []
    waiting: list[dict[str, Any]] = []  # 아래 조각에 붙을 조각
    for position, segment in enumerate(segments):
        following = segments[position + 1] if position + 1 < len(segments) else None
        found = kind(segment)
        if found == "refusal":
            consents = sum(1 for other in segments[:position] if other["header"] is not None or other["has_control"])
            if following is None and consents >= 2:
                found = None  # 문서 맨 끝의 공통 거부권
        if found == "refusal" and not waiting and result and consent_like(result[-1]):
            absorb(result[-1], [segment])
            continue
        # 아래 조각에는 제목(헤더)이 없을 때만 붙인다: 거부권 문장·머리글 행은 앞 내용·아래 표 본문에 딸린 것이지 다음 동의 제목 앞에 오지 않는다.
        if found is not None and following is not None and not following["is_master"] and following["header"] is None:
            waiting.append(segment)
            continue
        if found == "header_row" and not waiting and result and not result[-1]["is_master"]:
            absorb(result[-1], [segment])
            continue
        if waiting and not segment["is_master"]:
            absorb(segment, waiting)
            waiting = []
        result.extend(waiting)
        waiting = []
        result.append(segment)
    if waiting and result and not result[-1]["is_master"]:
        absorb(result[-1], waiting)
    else:
        result.extend(waiting)
    return result


def _names_processing(text: str) -> bool:
    """제목(압축 텍스트)이 개인정보 처리 영역(areas — 일반 수집·이용, 마케팅, 제3자 제공 등)을 가리키는가."""
    from app.services.case_router import _strip_excluded  # 순환 import 방지
    return any(rx(pattern).search(_strip_excluded(text, spec.get("exclude", []))) for spec in config.patterns()["areas"].values() for pattern in spec["patterns"])


def _title_shaped(text: str) -> bool:
    """압축 텍스트가 '…동의'·'…안내' 제목 형태인가(동의 문장·거부권 문장 제외)."""
    return bool(marker("consent_title").search(text) or marker("notice_title_end").search(text)) and not marker("agree_statement").search(text) and not _refusal_line(text)


def _has_own_title(segment: dict[str, Any]) -> bool:
    """조각에 자기 제목이 있는가: 표지·컨트롤 헤더, 또는 고지 내용(슬롯 라벨·컨트롤 줄)보다 위에 홀로 있는 '…동의'·'…안내' 줄.
    맨 윗줄에 컨트롤이 붙어 있으면(목록 항목) 그 줄이 제목이다."""
    from app.services.slot_detector import _split_inline, label_of  # 순환 import 방지
    if segment["header"] is not None:
        return True
    for index, row in enumerate(cluster_rows([region for region in segment["regions"] if region["kind"] == "text"])):
        if any(text.get("_controls") for text in row):
            return index == 0
        if any(label_of(text["text"]) or _split_inline(text["text"]) for text in row):
            return False
        if len(row) == 1 and _title_shaped(compact(row[0]["text"])):
            return True
    return False


def _adopt_preamble_title(above: dict[str, Any], segment: dict[str, Any]) -> None:
    """블록 밖에 남는 머리말 조각(above)의 동의 제목을 바로 아래 블록(segment)의 제목으로 붙인다(6단계 TITLE-PREAMBLE, 2026-12-14 사용자 지시).

    제목 줄 = 한 행에 홀로 있고 개인정보 처리 영역을 가리키는 '…동의'·'…안내' 줄 중 블록에 가장 가까운 것. 그 줄부터 아래 머리말 줄까지 블록에
    넣고, 그 위 줄(서비스명·페이지 제목)은 블록 밖에 둔다. 자기 제목이 있는 블록에는 붙이지 않는다. 문구 목록은 쓰지 않는다(제목 형태·위치·처리 영역)."""
    if _has_own_title(segment):
        return
    rows = cluster_rows([region for region in above["regions"] if region["kind"] == "text"])
    title = next((row[0] for row in reversed(rows) if len(row) == 1 and _title_shaped(compact(row[0]["text"])) and _names_processing(compact(row[0]["text"]))), None)
    if title is None:
        return
    moved = [region for region in above["regions"] if region["vy1"] >= title["vy1"]]
    above["regions"] = [region for region in above["regions"] if region["vy1"] < title["vy1"]]
    segment["regions"] = [*moved, *segment["regions"]]
    segment["header"] = title


def _refusal_line(text: str) -> bool:
    """거부권·간주 문장 줄(slots.refusal_right.sentence, fragments.continuation) — 문장은 동의 헤더가 아니다(2단계 원리 2, ATTACH-REFUSAL)."""
    return bool(rx(config.patterns()["slots"]["refusal_right"]["sentence"]).search(text) or rx(config.patterns()["fragments"]["continuation"]).search(text))


def build_blocks(regions: list[Region], separators: Sequence[float], total_height: float, page_starts: Sequence[float] = ()) -> list[dict[str, Any]]:
    """[필수]/[선택] 헤더, 체크박스 위치, 수평 구분선으로 화면을 독립 동의 블록으로 나눈다.

    page_starts(가상 y)는 별도 동의로 시작하는 장의 처음이다(JoinedPages.separate_starts). 조각을 합칠 때 이 경계를 넘지 않는다(PAGE-JOIN).
    regions 는 vy1/vy2 가 붙은 전체 영역 목록이다. 각 영역에 `_block`(블록 순번 또는 None)을 기록한다.
    """
    cfg = config.thresholds()["consent_block"]
    system = [region for region in regions if region.get("_system_ui")]  # 시스템 띠 글자 행: 어느 블록에도 넣지 않는다(영역은 남는다)
    for region in system:
        region["_block"] = None
    regions = [region for region in regions if not region.get("_system_ui")]
    attach_controls(regions)
    texts = join_wrapped_titles([region for region in regions if region["kind"] == "text"], [region for region in regions if region["kind"] == "control"])
    rows = cluster_rows(texts)
    cuts: list[float] = [float(value) for value in separators] + [float(value) for value in page_starts if value > 0]
    items = item_marker_regions(texts, lambda region: bool(region.get("_controls")), cuts)
    media = [(parent, children) for parent, children in media_child_rows([(text["text"], text["bbox"][0], text["vy1"], text["bbox"][2], text["vy2"]) for text in texts])
             if any(texts[child].get("_controls") for child in children)]
    media_parents, media_children = {id(texts[parent]) for parent, _ in media}, {id(texts[child]) for _, children in media for child in children}
    own_toggles = own_consent_toggles(texts)
    for row in rows:
        row_regions = row + [control for text in row for control in text.get("_controls", [])]
        top, bottom = min(r["vy1"] for r in row_regions), max(r["vy2"] for r in row_regions)
        flags = [_flags(text, id(text) in items, id(text) in media_parents, id(text) in own_toggles) for text in row]
        flags = [dict.fromkeys(flag, False) if id(text) in media_children else flag for text, flag in zip(row, flags)]   # 매체별 선택 줄은 새 동의의 제목이 아니다
        for text, flag in zip(row, flags):
            for part in text.get("_parts", [text]):   # 합친 제목은 첫 줄만 헤더다(나머지 줄은 아래 anchor 로 첫 줄과 같은 조각에 든다)
                part["_flags"] = flag if part is text or part is text["_parts"][0] else dict.fromkeys(flag, False)
        if any(flag["header"] or flag["master"] for flag in flags):
            cuts.append(top - 0.5)
        if any(flag["master"] or (flag["agree"] and text.get("_controls")) for text, flag in zip(row, flags)):
            cuts.append(bottom + 0.5)
    cuts = sorted(set(cuts))
    starts = sorted(float(value) for value in page_starts if value > 0)
    row_of = {id(part): index for index, row in enumerate(rows) for text in row for part in text.get("_parts", [text])}
    title_of = {id(part): text for text in texts for part in text.get("_parts", [])}

    def anchor(region: Region) -> float:
        label = region.get("_label")
        source = label if region["kind"] == "control" and label is not None else region
        source = title_of.get(id(source), source)
        return (source["vy1"] + source["vy2"]) / 2

    segments: dict[int, list[Region]] = {}
    for region in regions:
        segments.setdefault(bisect_right(cuts, anchor(region)), []).append(region)

    ordered: list[dict[str, Any]] = []
    for key in sorted(segments):
        members = segments[key]
        member_texts = [region for region in members if region["kind"] == "text"]
        part = bisect_right(starts, anchor(members[0]))
        if not member_texts:
            if ordered and ordered[-1]["part"] == part:
                ordered[-1]["regions"].extend(members)
            continue
        header = next((region for region in member_texts if region["_flags"]["header"]), None)
        ordered.append({
            "part": part,
            "regions": members,
            "header": header,
            # 같은 조각에 [필수]/[선택] 헤더가 있으면 그 줄의 '전체동의'는 매체별 일괄 선택이지 페이지 전체 동의가 아니다.
            "is_master": header is None and any(region["_flags"]["master"] for region in member_texts),
            # 같은 행에 라벨이 없는 컨트롤(스크롤바 화살표 등)은 동의 수단이 아니므로 블록을 남길지 정하는 데 쓰지 않는다(구조 개선 1단계).
            "has_control": any(region["kind"] == "control" and region.get("_label") is not None for region in members),
            "text_count": len(member_texts),
            "row_count": len({row_of[id(region)] for region in member_texts}),
        })

    from app.services.slot_detector import label_of, _split_inline  # 순환 import 방지

    def has_slot_text(segment: dict[str, Any]) -> bool:
        return any(region["kind"] == "text" and (label_of(region["text"]) or _split_inline(region["text"])) for region in segment["regions"])


    # 헤더만 있는 조각 뒤의 헤더 없는 조각(헤더 / 구분선 / 본문 배치)은 한 블록으로 합친다.
    # 헤더 조각에 고지 내용(슬롯)이 없고 바로 뒤 조각이 헤더 없는 고지 내용이면(헤더 줄 / 회색 상자 안 내용 배치) 합친다.
    # 제목 줄만 있는 조각 바로 뒤에 같은 제목이 '필수'·'선택' 표시만 붙어 다시 나오면(제목 / 상자 안 '· 같은 제목 (필수)') 앞 제목의 상세다.
    def repeats_title(previous: dict[str, Any], segment: dict[str, Any]) -> bool:
        if segment["header"] is None or previous["row_count"] > 1:
            return False
        first, second = (title_of.get(id(item["header"]), item["header"])["text"] for item in (previous, segment))   # 줄이 갈린 제목은 제목 전체로 견준다
        return bool(_title_key(first)) and _title_key(first) == _title_key(second) and not _opposite_choice(first, second)

    ordered = [segment for part in sorted({segment["part"] for segment in ordered}) for segment in _attach_fragments([item for item in ordered if item["part"] == part], has_slot_text, cfg)]
    merged: list[dict[str, Any]] = []
    for segment in ordered:
        previous = merged[-1] if merged else None
        if previous and previous["part"] == segment["part"] and not segment["is_master"] and previous["header"] is not None and not previous["is_master"] and (
                (segment["header"] is None and (previous["row_count"] <= 1 or (has_slot_text(segment) and not has_slot_text(previous)))) or repeats_title(previous, segment)):
            previous["regions"].extend(segment["regions"])
            previous["text_count"] += segment["text_count"]
            previous["row_count"] += segment["row_count"]
            previous["has_control"] = previous["has_control"] or segment["has_control"]
        else:
            merged.append(segment)

    # 제목·버튼처럼 헤더도 컨트롤도 없는 짧은 조각은 동의 블록으로 보지 않는다(다른 블록이 있을 때만).
    def substantial(segment: dict[str, Any]) -> bool:
        return segment["is_master"] or segment["header"] is not None or segment["has_control"] or segment["text_count"] > cfg["preamble_max_lines"] or has_slot_text(segment)

    # 헤더도 컨트롤도 슬롯도 없는 짧은 조각: 앞에 블록이 있으면 그 블록에 붙이고(문장을 잃지 않는다),
    # 맨 앞의 것(화면 제목)만 블록에서 제외한다.
    folded: list[dict[str, Any]] = []
    for segment in merged:
        if not substantial(segment) and folded and folded[-1]["part"] == segment["part"] and substantial(folded[-1]) and not folded[-1]["is_master"]:
            folded[-1]["regions"].extend(segment["regions"])
            folded[-1]["text_count"] += segment["text_count"]
        else:
            folded.append(segment)
    merged = folded
    # 맨 앞의 제목·수신처·머리말(헤더·컨트롤·슬롯이 없는 조각)은 줄 수가 조금 많아도 블록으로 보지 않는다.
    for part in sorted({segment["part"] for segment in merged}):
        leading, *rest = [segment for segment in merged if segment["part"] == part]
        if rest and leading["header"] is None and not leading["has_control"] and not has_slot_text(leading) and leading["text_count"] <= cfg["leading_preamble_max_lines"]:
            leading["text_count"] = 0
    kept = [segment for segment in merged if substantial(segment)]
    keep = kept if kept else merged
    for above, segment in zip(merged, merged[1:]):
        if above["part"] == segment["part"] and not segment["is_master"] and any(segment is item for item in keep) and not any(above is item for item in keep):
            _adopt_preamble_title(above, segment)
    blocks: list[dict[str, Any]] = []
    for region in regions:
        region["_block"] = None
    for segment in merged:
        if not any(segment is kept for kept in keep):
            continue
        index = len(blocks)
        members = sorted(segment["regions"], key=lambda region: (region["vy1"], region["bbox"][0], region["kind"]))
        for region in members:
            region["_block"] = index
        # 표시 있는 제목이 없으면 첫 글자 줄이 헤더다. 다만 닫기 버튼 글자('×' 등 — 글자·숫자·한글이 하나도 없는 줄)는 헤더 후보에서 뺀다(2026-11-25, CLOSE-GLYPH-HEADER)
        texts = [region for region in members if region["kind"] == "text"]
        header = segment["header"] or next((region for region in texts if not GLYPH_ONLY.fullmatch(compact(region["text"]))), texts[0])
        blocks.append({"index": index, "regions": members, "header": header, "is_master": segment["is_master"]})
    for block in blocks:
        if not block["is_master"]:
            mark_glyph_choices(block["regions"], total_height)
    return blocks


def _choice_text(regions: Sequence[Region]) -> str:
    """선택지 비교용 텍스트: 압축 텍스트에서 괄호 '( )'와 구분자 '/'·'|'를 지운다(□○● 는 압축에서 이미 지워짐)."""
    return re.sub(r"[()\[\]/|]", "", "".join(compact(region["text"]) for region in regions))


def mark_glyph_choices(members: Sequence[Region], total_height: float) -> list[Region]:
    """'…동의' 줄 근처의 글자 선택지 쌍('예 아니오', '□ 예 □ 아니오', '동의함 동의하지 않음')을 동의 수단으로 기록한다.

    2026-11-19 사용자 결정(CMN-05-01): □가 탐지되지 않아도 동의 수단으로 인정하고, 선택 상태는 글자로 알 수 없으므로 checked=None.
    선택지 줄(또는 줄 안에서 이어진 칸들)의 텍스트 전체가 markers.glyph_choice 와 일치해야 하고, 같은 블록에서 '동의'가 든 다른 줄이
    같은 줄이거나 위로 glyph_choice_near_rows 줄 이내에 있어야 한다. 픽셀로 찾은 컨트롤이 같은 줄에 있거나 글자 체크 기호('√동의')로
    이미 상태를 기록한 칸은 건드리지 않는다. 기록한 칸(선택지의 첫 칸)을 돌려준다.
    동의 문장 끝에 선택지 쌍이 이어진 줄('…에 □ 동의합니다. □ 동의하지 않습니다.', markers.glyph_choice_tail)도 같다 — 그 줄 자체가 동의 문장이라
    근처의 '동의' 줄은 보지 않는다(GLYPH-CHOICE-SENTENCE, 2026-12-21 세트 5 후속 4단계).
    """
    pattern, tail = marker("glyph_choice"), marker("glyph_choice_tail")
    near = int(config.patterns()["markers"].get("glyph_choice_near_rows", 2))
    texts = [region for region in members if region["kind"] == "text"]
    controls = [region for region in members if region["kind"] == "control"]
    rows = cluster_rows(texts)
    marked: list[Region] = []
    for row_index, row in enumerate(rows):
        run = next((row[start:end] for start in range(len(row)) for end in range(len(row), start, -1) if pattern.search(_choice_text(row[start:end]))), None)
        in_sentence = run is None
        if in_sentence:
            run = next((row[start:] for start in range(len(row) - 1, -1, -1) if tail.search(_choice_text(row[start:]))), None)
        if run is None or any("checked" in region["visual_features"] or region.get("_controls") for region in run):
            continue
        top, bottom = min(region["vy1"] for region in run), max(region["vy2"] for region in run)
        if any(min(bottom, control["vy2"]) - max(top, control["vy1"]) > 0 for control in controls):
            continue  # 선택지 옆 체크박스를 픽셀로 찾았다(그 컨트롤이 동의 수단)
        nearby = [region for other in rows[max(0, row_index - near):row_index + 1] for region in other if not any(region is item for item in run)]
        if not in_sentence and not any(marker("consent_word").search(compact(region["text"])) for region in nearby):
            continue
        run[0]["visual_features"].update({"checked": None, "control_type": "glyph_choice"})
        marked.append(run[0])
    return marked


def apply_emphasis(regions: Sequence[Region], blocks: Sequence[dict[str, Any]]) -> None:
    """블록 본문 행의 중앙값을 기준선으로 4대 강조 속성을 채운다(본문 행이 적으면 화면 전체 기준)."""
    cfg = config.thresholds()["emphasis"]
    texts = [region for region in regions if region["kind"] == "text"]
    page_baseline = features.baseline_of([region["_metrics"] for region in baseline_texts(regions)])
    assigned: set[int] = set()
    for block in blocks:
        block_texts = [region for region in block["regions"] if region["kind"] == "text"]
        body = _without_tinted_labels([region for region in block_texts if region is not block["header"]], block_texts, cfg)
        baseline = features.baseline_of([region["_metrics"] for region in body]) if len(body) >= cfg["baseline_min_rows"] else page_baseline
        for region in block_texts:
            _update_emphasis(region, baseline, cfg)
            assigned.add(id(region))
    for region in texts:
        if id(region) not in assigned:
            _update_emphasis(region, page_baseline, cfg)


def _update_emphasis(region: Region, baseline: dict[str, Any], cfg: dict[str, Any]) -> None:
    """기준선(baseline)으로 4대 강조 속성을 채운다. 쓴 기준선은 _baseline 에 남긴다. '라벨: 값' 한 줄은 값 부분의 강조 여부를 value_emphasized 로 함께 둔다(2026-11-24 결정 5)."""
    region["_baseline"] = baseline
    region["visual_features"].update(features.emphasis_features(region["_metrics"], baseline, cfg))
    if region.get("_value_metrics") is not None:
        value = region["_value_metrics"]
        emphasized = features.emphasis_features(value, baseline, cfg)["is_emphasized"]
        # 값 부분을 재지 못했으면(글자 높이 0) null — '강조 없음'이 아니다(UNMEASURED-LINE, 2026-12-24)
        region["visual_features"]["value_emphasized"] = emphasized if emphasized or value.font_height_px else None


def apply_unit_emphasis(regions: Sequence[Region], units: Sequence[tuple[Sequence[str], Sequence[str], Sequence[str]]]) -> None:
    """판정 단위 본문 문장 행 기준선으로 4대 강조 속성을 다시 채운다(구조 개선 5단계 A+B, thresholds 1.0.10).

    units: (단위의 텍스트 영역 id 목록, 기준선 표본 — 본문 문장 행 id 목록, 일반 항목 칸의 영역 id 목록). 표본이 emphasis.baseline_prose_min_rows 미만인 단위는
    apply_emphasis 가 쓴 기준선(레이아웃 블록 본문)에서 색만 보통 줄(표본 + 강조 대상이 아닌
    일반 항목 칸)의 색으로 바꾼다(features.with_plain_colour).
    """
    cfg = config.thresholds()["emphasis"]
    by_id = {region["id"]: region for region in regions if region["kind"] == "text"}
    for ids, sample, items in units:
        texts = [by_id[region_id] for region_id in ids if region_id in by_id]
        body = _without_tinted_labels([by_id[region_id] for region_id in sample if region_id in by_id], texts, cfg)
        baseline = features.baseline_of([region["_metrics"] for region in body]) if len(body) >= cfg["baseline_prose_min_rows"] else None
        plain = [region["_metrics"] for region in body] + [by_id[region_id]["_metrics"] for region_id in items if region_id in by_id and region_id not in sample]
        for region_id in ids:
            if region_id in by_id:
                region = by_id[region_id]
                _update_emphasis(region, baseline or features.with_plain_colour(region["_baseline"], plain, cfg), cfg)
