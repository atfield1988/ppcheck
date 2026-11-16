"""동의 블록의 유형(A 고지 / B 필수 / C 선택)과 처리 영역을 판정하고 카탈로그 Case 로 연결한다."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app import config
from app.services.textnorm import compact, marker, rx

Region = dict[str, Any]


@dataclass
class BlockView:
    id: str
    index: int
    texts: list[Region]
    controls: list[Region]
    header: Region | None
    is_master: bool = False
    type: str = "A"
    type_source: str = "none"
    areas: list[str] = field(default_factory=list)
    header_areas: list[str] = field(default_factory=list)
    area_regions: dict[str, list[Region]] = field(default_factory=dict)
    case_ids: list[str] = field(default_factory=list)
    primary_case: str | None = None
    routing_notes: list[str] = field(default_factory=list)
    slots: dict[str, dict[str, Any]] = field(default_factory=dict)
    is_ad_message: bool = False

    @property
    def header_text(self) -> str:
        return self.header["text"] if self.header else ""

    @property
    def lines(self) -> list[tuple[Region, str]]:
        return [(region, compact(region["text"])) for region in self.texts]

    def find(self, pattern) -> list[Region]:
        """블록 전체(행을 이어 붙인 압축 텍스트)에서 패턴을 찾아 걸친 영역들을 돌려준다."""
        joined, spans = "", []
        for region, text in self.lines:
            spans.append((len(joined), len(joined) + len(text), region))
            joined += text
        hits: list[Region] = []
        for match in pattern.finditer(joined):
            for start, end, region in spans:
                if start < match.end() and end > match.start() and not any(region is hit for hit in hits):
                    hits.append(region)
        return hits


def _strip_excluded(text: str, excludes: list[str]) -> str:
    for phrase in excludes:
        text = text.replace(compact(phrase), "")
    return text


def _area_hits(view: BlockView, spec: dict[str, Any]) -> list[Region]:
    hits: list[Region] = []
    excludes = spec.get("exclude", [])
    for region, text in view.lines:
        cleaned = _strip_excluded(text, excludes)
        if any(rx(pattern).search(cleaned) for pattern in spec["patterns"]):
            hits.append(region)
    return hits


def detect_type(view: BlockView) -> tuple[str, str]:
    header = compact(view.header_text)
    if marker("optional").search(header):
        return "C", "header"
    if marker("mandatory").search(header):
        return "B", "header"
    has_agree = any(marker("agree_statement").search(text) for _, text in view.lines)
    has_consent = bool(view.controls) or has_agree or bool(marker("consent_word").search(header))
    if not has_consent or (marker("notice_word").search(header) and not view.controls and not has_agree):
        return "A", "no_consent_control"
    for _, text in view.lines:
        if marker("optional").search(text):
            return "C", "body"
        if marker("mandatory").search(text):
            return "B", "body"
    return "B", "assumed"


def route(view: BlockView, project: dict[str, Any] | None = None) -> BlockView:
    cfg = config.patterns()
    project = project or {}
    view.type, view.type_source = detect_type(view)
    view.is_ad_message = any(marker("ad_message").search(text) for _, text in view.lines)

    matched: dict[str, list[Region]] = {}
    for name, spec in cfg["areas"].items():
        hits = _area_hits(view, spec)
        if name == "general":
            hits = [region for region in hits if region is view.header]  # 일반 수집·이용은 제목으로만 판단
        if hits:
            matched[name] = hits
    if not matched:
        hint = cfg["document_type_areas"].get(project.get("document_type", "auto"))
        matched[hint or "general"] = [view.header] if view.header else []
        view.routing_notes.append(f"영역을 문구로 찾지 못해 {'프로젝트 문서 유형' if hint else '기본값(일반 수집·이용)'}을 사용했습니다.")
    if project.get("age_group") == "includes_under_14" and "child" not in matched:
        matched["child"] = [view.header] if view.header else []
        view.routing_notes.append("프로젝트가 만 14세 미만 아동을 포함하므로 아동 Case 를 함께 심사합니다.")

    names = list(cfg["areas"])
    order = sorted(matched, key=lambda name: (cfg["areas"][name]["priority"], names.index(name)))
    view.areas = order
    view.area_regions = matched
    view.header_areas = [name for name in order if view.header is not None and any(region is view.header for region in matched[name])]

    cases: list[str] = []
    for name in order:
        row = cfg["case_matrix"][name]
        selected = row.get(view.type) or row.get("fallback", {}).get(view.type, [])
        if not row.get(view.type) and selected:
            view.routing_notes.append(f"{name} 영역에는 {view.type}형 Case 가 없어 {', '.join(selected)} 기준으로 심사합니다.")
        for case_id in selected:
            if case_id not in cases:
                cases.append(case_id)
    view.case_ids = cases
    view.primary_case = cases[0] if cases else None
    return view
