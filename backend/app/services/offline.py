"""DB·서버 없이 캡처 파일을 바로 분석한다(검수 판정표 생성, 판정 회귀 테스트용). 파이프라인과 같은 단계를 쓴다."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

from app.services import layout_cluster as layout
from app.services import pipeline
from app.services.ocr_provider import get_provider


def analyse_files(paths: Sequence[Path], project: dict[str, Any] | None = None, capture_states: Sequence[str] | None = None) -> dict[str, Any]:
    """여러 장을 한 화면으로 이어 분석한다. 반환: blocks(BlockView 목록)·findings·regions.

    capture_states: 캡처(paths)마다의 capture_state(unknown|initial|after_interaction). 없으면 모두 unknown.
    """
    states = list(capture_states) if capture_states is not None else ["unknown"] * len(paths)
    if len(states) != len(paths):
        raise ValueError("capture_states_length_mismatch")
    provider = get_provider()
    images = [pipeline.load_image(path) for path in paths]
    pages, separators, raw_lines = [], [], []
    for index, (path, image) in enumerate(zip(paths, images)):
        page_lines: list = []
        regions, seps = layout.extract_page(image, provider.recognize(image), Path(path).name, index, page_lines)
        pages.append(regions)
        separators.append(seps)
        raw_lines.append(page_lines)
    stitched = layout.stitch_pages(images, pages)
    offsets, bottoms = [(offset, cut) for offset, cut, _ in stitched], [bottom for _, _, bottom in stitched]
    regions = layout.apply_virtual_coordinates(pages, offsets, bottoms)
    total = max((offset + image.shape[0] for image, (offset, _) in zip(images, offsets)), default=0.0)
    if len(images) > 1:  # 여러 장: 이어 붙인 좌표에서 구분선을 한 번에 거른다(장 끝 표 테두리, STITCH-FIXED-BAR)
        seps = layout.stitched_separators(raw_lines, stitched, regions, [image.shape[1] for image in images], total)
    else:
        seps = [value + offset for values, (offset, overlap), bottom in zip(separators, offsets, bottoms) for value in values if overlap < value < bottom]
    blocks = layout.build_blocks(regions, seps, total)
    layout.apply_emphasis(regions, blocks)
    for index, region in enumerate(regions):
        region["id"] = f"r{index}"
    definitions = []
    for block in blocks:
        for region in block["regions"]:
            region["consent_block_id"] = f"b{block['index']}"
        definitions.append({"id": f"b{block['index']}", "index": block["index"], "header_region_id": block["header"]["id"], "is_master": block["is_master"]})
    pipeline.refine_emphasis(regions, definitions, project or {"document_type": "auto"}, total)  # 판정 단위 본문 문장 행 기준선(5단계 A+B)
    clean = [{key: value for key, value in region.items() if not key.startswith("_")} for region in regions]
    for region in clean:
        region.setdefault("consent_block_id", None)
        region.setdefault("corrected", False)
    views, _, findings = pipeline.assess(clean, definitions, [], project or {"document_type": "auto"}, total, dict(enumerate(states)))
    return {"blocks": views, "findings": findings, "regions": clean}
