"""동의 블록의 유형(A 고지 / B 필수 / C 선택)과 처리 영역을 판정하고 카탈로그 Case 로 연결한다."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Iterator, Sequence

from app import config
from app.services.denial import erase, without_denied
from app.services.textnorm import compact, marker, marks, rx

Region = dict[str, Any]
AREA_LABELS = {"general": "일반 개인정보 수집·이용", "sensitive": "민감·고유식별정보", "rrn": "주민등록번호", "third_party": "제3자 제공", "out_of_purpose": "목적 외 이용·제공", "additional_use": "추가 이용·제공", "consignment": "처리 위탁·영업양도", "marketing": "마케팅·광고", "overseas": "국외 이전", "child": "아동", "special_media": "프로그램·게시판 광고"}
TYPE_LABELS = {"A": "안내·고지(A형)", "B": "필수 동의(B형)", "C": "선택 동의(C형)"}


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
    # 블록 안 표가 둘 이상이면 표마다 슬롯(slot_detector.table_units). slots 는 첫 표 기준이고, 목적·항목·보유기간을 보는 판정·사유는 이 목록을 쓴다(2차 의견 1)
    tables: list[dict[str, dict[str, Any]]] = field(default_factory=list)
    shared_slots: dict[str, dict[str, Any]] = field(default_factory=dict)  # 문서 하단의 공통 고지(거부권 등)
    shared_source: BlockView | None = field(default=None, repr=False, compare=False)  # 그 공통 고지가 적힌 블록
    is_ad_message: bool = False
    info_types: list[str] = field(default_factory=list)  # 정보 유형(sensitive·unique_id): 조건부 ISMS-P 매핑에 쓴다
    skip_reason: str | None = None  # 개인정보 동의가 아닌 블록(이용약관 등): 규칙 평가 제외
    skip_code: str | None = None  # 제외 사유 코드(R4-1): age_check | terms | input_prompt | leading | merged. 표시·판단은 이 코드로 한다
    has_detail_link: bool = False  # '>'·'보기' 등 상세 내용이 다른 화면에 있다는 표시
    context_titles: list[str] = field(default_factory=list)  # 바로 앞 제목 조각 블록(팝업 제목 등)의 제목. 규칙 평가에서 그 블록을 빼고 이 블록의 맥락으로 쓴다(1.0.22)
    # 구조 개선 2·3단계(2026-11-23): 라벨 없는 컨트롤(스크롤바 화살표 등)은 controls 에서 빼 둔다(동의 수단·유형 판정에 쓰지 않음, 영역 목록에는 남김).
    unlabeled_controls: list[Region] = field(default_factory=list)
    merged_ids: list[str] = field(default_factory=list)  # 이 판정 단위에 합친 조각 블록 id
    merged_into: str | None = None  # 이 블록이 합쳐진 판정 단위 블록 id(조각)
    detected_slots: list[dict[str, Any]] = field(default_factory=list)  # 자동 탐지 슬롯(저장용)
    header_text_areas: list[str] = field(default_factory=list)  # 제목 줄 문구로 찾은 영역(기본값·프로젝트 힌트 제외)
    context: dict[str, Any] | None = None  # 블록 맥락(rule_engine.block_context, 평가마다 한 번 계산)
    issues: dict[str, list[dict[str, Any]]] = field(default_factory=dict)  # 규칙마다 찾은 문제(저장·해시에 넣지 않는다). 양호 HTML 이 판정과 값을 잇는 데 쓴다(html_review)
    known_cells: tuple[Any, set[str]] | None = None  # table_cells 의 계산 결과(글자가 바뀌면 다시 계산)

    @property
    def is_ad_only(self) -> bool:
        """광고 메시지 자체('(광고)'로 시작하는 줄이 있고 동의 컨트롤·'동의' 제목이 없음). SPAM 규칙만 평가한다(배치 4 Q8)."""
        return self.is_ad_message and not self.controls and "동의" not in compact(self.header_text)

    @property
    def header_text(self) -> str:
        return self.header["text"] if self.header else ""

    @property
    def lines(self) -> list[tuple[Region, str]]:
        return [(region, compact(region["text"])) for region in self.texts]

    @property
    def wrapped_cells(self) -> list[list[tuple[Region, str]]]:
        """표에서 여러 줄로 갈린 칸(slots.*.cells)마다 그 줄들(NARROW-CELL, 2026-12-24 사용자 지시)."""
        ids = [cell for name in sorted(self.slots) for cell in self.slots[name].get("cells", [])]
        lines = {region["id"]: (region, text) for region, text in self.lines} if ids else {}
        cells = [[lines[region_id] for region_id in cell if region_id in lines] for cell in ids]
        return [cell for index, cell in enumerate(cells) if len(cell) >= 2 and cell not in cells[:index]]

    @property
    def table_cells(self) -> set[str]:
        """고지 표의 칸에 든 글자 영역의 id — 버튼이 아니다(TABLE-CELL-NOT-BUTTON)."""
        from app.services.slot_detector import table_cell_ids  # 순환 import 방지
        key = [(region["id"], region["text"], region["bbox"]) for region in self.texts]
        if self.known_cells is None or self.known_cells[0] != key:
            self.known_cells = (key, table_cell_ids(self.texts, self.button_words))
        return self.known_cells[1]

    @property
    def button_words(self) -> re.Pattern[str]:
        """줄 전체가 버튼 글자인가(보기 종료·[동의]·버튼 동사로 끝나는 말)."""
        words = config.patterns()["buttons"]
        return rx(f"(?:{words['dismiss']})|(?:{config.patterns()['fragments']['agree_button']})|(?:.*{words['verb']})")

    @property
    def reading_order(self) -> list[tuple[Region, str]]:
        """이어 읽는 순서의 줄: 위에서 아래로, 갈린 표 칸은 첫 줄 자리에서 그 칸을 다 읽고 옆 칸으로 넘어간다."""
        rest = {line[0]["id"]: cell[1:] for cell in self.wrapped_cells for line in cell[:1]}
        moved = {line[0]["id"] for lines in rest.values() for line in lines}
        return [line for first in self.lines if first[0]["id"] not in moved for line in (first, *rest.get(first[0]["id"], []))]

    def find(self, pattern, exclude_header: bool = False, mask=None, texts: dict[int, str] | None = None) -> list[Region]:
        """블록 전체(행을 이어 붙인 압축 텍스트)에서 패턴을 찾아 걸친 영역들을 돌려준다.

        mask: 이 패턴들(정규식 목록)이 걸친 범위 안에만 있는 일치는 버린다(예: 보유기간의 법령 보존 단서 속 '법령에 따라 보관', 1.0.25).
        줄을 이어 붙인 텍스트에서 찾으므로 줄바꿈으로 갈린 단서도 덮는다. texts: id(영역)마다 대신 쓸 글(부정한 절을 지운 글 등).
        """
        joined, spans = "", []
        for region, text in self.reading_order:
            if exclude_header and region is self.header:
                continue
            text = text if texts is None else texts[id(region)]
            spans.append((len(joined), len(joined) + len(text), region))
            joined += text
        masked = [(item.start(), item.end()) for masker in (mask or []) for item in masker.finditer(joined)]
        hits: list[Region] = []
        for match in pattern.finditer(joined):
            if any(start <= match.start() and match.end() <= end for start, end in masked):
                continue
            for start, end, region in spans:
                if start < match.end() and end > match.start() and not any(region is hit for hit in hits):
                    hits.append(region)
        return hits


def _strip_excluded(text: str, excludes: list[str]) -> str:
    for phrase in excludes:
        text = text.replace(compact(phrase), "")
    return text


def is_button_line(view: BlockView, region: Region) -> bool:
    """버튼 줄인가(1.0.24): 블록 맨 아래 줄들 중 짧은 줄이면서 버튼 동사로 끝나거나 블록 가운데 정렬. 제목 줄과 고지 표의 칸은 버튼이 아니다."""
    cfg = config.patterns()["buttons"]
    if region is view.header or len(view.texts) < 2:
        return False
    ordered = sorted(view.texts, key=lambda item: (item["vy1"], item["bbox"][0]))
    if not any(item is region for item in ordered[-cfg["bottom_lines"]:]):
        return False
    text = compact(region["text"])
    if not text or len(text) > cfg["max_chars"] or region["id"] in view.table_cells:
        return False
    if re.search(cfg["verb"], text):
        return True
    if any(other is not region and other["vy1"] < region["vy2"] and other["vy2"] > region["vy1"] and not view.button_words.fullmatch(compact(other["text"])) for other in view.texts):
        return False   # 버튼 줄에는 버튼만 있다. 옆에 다른 글자가 있으면 라벨을 알아보지 못한 표의 칸이다
    left, right = min(item["bbox"][0] for item in view.texts), max(item["bbox"][2] for item in view.texts)
    span = right - left
    if span <= 0:
        return False
    centre = (region["bbox"][0] + region["bbox"][2]) / 2
    width = region["bbox"][2] - region["bbox"][0]
    return abs(centre - (left + right) / 2) <= span * cfg["centre_tolerance"] and width <= span * cfg["centre_max_width"]


def without_other_consent(lines: Sequence[tuple[Region, str]]) -> list[tuple[Region, str]]:
    """다른 동의를 가리키는 구절('(…동의 후 여권번호 입력 시)', phrases.other_consent_reference)을 지운 줄(4(e), 2026-11-25 사용자 결정 A:
    다른 동의를 가리키는 문구 속 정보 유형은 이 블록의 항목이 아니다). 구절이 여러 줄에 걸쳐도 이어 붙여 찾고 줄마다 덮인 글자를 지운다."""
    pattern = rx(config.patterns()["phrases"]["other_consent_reference"])
    joined = "".join(text for _, text in lines)
    covered = [False] * len(joined)
    for match in pattern.finditer(joined):
        for index in range(match.start(), match.end()):
            covered[index] = True
    if not any(covered):
        return list(lines)
    out, start = [], 0
    for region, text in lines:
        out.append((region, "".join(char for offset, char in enumerate(text) if not covered[start + offset])))
        start += len(text)
    return out


def _area_hits(view: BlockView, spec: dict[str, Any], lines: Sequence[tuple[Region, str]] | None = None) -> list[Region]:
    hits: list[Region] = []
    excludes = spec.get("exclude", [])
    for region, text in (view.lines if lines is None else lines):
        if is_button_line(view, region):
            continue  # 버튼 글자로 영역이 바뀌면 안 된다(2026-11-22 사용자 지시)
        cleaned = _strip_excluded(text, excludes)
        if any(rx(pattern).search(cleaned) for pattern in spec["patterns"]):
            hits.append(region)
    # 줄이 갈린 표 칸은 이어서도 본다('상품 판매 권' / '유'). 줄 하나로 이미 찾은 칸은 그대로 둔다(NARROW-CELL)
    given = {region["id"]: text for region, text in (view.lines if lines is None else lines)}
    for cell in view.wrapped_cells:
        if not any(region is hit for region, _ in cell for hit in hits):
            cleaned = _strip_excluded("".join(given.get(region["id"], "") for region, _ in cell), excludes)
            if any(rx(pattern).search(cleaned) for pattern in spec["patterns"]):
                hits.extend(region for region, _ in cell)
    return hits


def privacy_matters(text: str) -> set[str]:
    """줄(압축 텍스트)이 가리키는 개인정보 처리 사항: 처리 영역(areas) 이름. 처리방침은 일반 수집·이용으로 본다(Q6).
    아동 영역은 빼고 '만 14세 미만은 …' 뒤의 설명도 보지 않는다 — 연령 확인 줄의 조건이지 그 줄이 받는 처리 사항이 아니다."""
    text = re.split(r"만?14세미만(?!이아님)", text)[0]
    found = {name for name, spec in config.patterns()["areas"].items() if name != "child"
             and any(rx(pattern).search(_strip_excluded(erase(text, name), spec.get("exclude", []))) for pattern in spec["patterns"])}
    return found | ({"general"} if marker("privacy_policy").search(text) else set())


def consent_line(view: BlockView) -> str:
    """제목 줄(압축 텍스트). 이어지는 글('…만 14세 이상이며,')로 끝나면 바로 다음 줄까지 붙인다."""
    text = compact(view.header_text)
    if view.header is not None and marker("line_continues").search(text):
        following = next((region for region in view.texts if region["vy1"] >= (view.header["vy1"] + view.header["vy2"]) / 2), None)
        text += compact(following["text"]) if following is not None else ""
    return text


def notice_fields(slots: dict[str, dict[str, Any]]) -> set[str]:
    """값이 있는 개인정보 고지 칸(fragments.substantive_slots). '목적' 하나뿐이면 약관 조문의 제목('1. 목적: 이 약관은 …')과 구분할 수 없어 세지 않는다."""
    found = {name for name in config.patterns()["fragments"]["substantive_slots"] if compact(slots.get(name, {}).get("value", ""))}
    return found if found - {"purpose"} else set()


def provision_slots(view: BlockView) -> list[str]:
    """제3자 제공을 가리키는 칸(제공받는 자·제공 목적). 라벨이 '이전받는 자'인 칸은 뺀다 — 국외 이전(법 제28조의8제2항)과 영업양도(제27조)의 말이라 그것만으로
    제3자 제공이라고 할 수 없다(OVERSEAS-TRANSFEREE, 2026-12-24 사용자 지시 A-1)."""
    texts = {region["id"]: compact(region["text"]) for region in view.texts}
    joined = {name: "".join(texts.get(region_id, "") for region_id in view.slots[name].get("region_ids", [])) for name in ("recipient", "provision_purpose") if name in view.slots}
    return [name for name, text in joined.items() if "제공받는" in text or not marker("transferee_label").search(text)]


def takes_privacy_consent(view: BlockView) -> bool:
    """제외 표지(연령 확인·이용약관)가 있는 블록이 개인정보 처리 동의도 받는가(EXCLUDE-JOINT, 2026-12-23 사용자 지시).
    블록에 고지 칸이 있거나, 제목 줄이 개인정보 처리 사항을 가리키면서 동의를 받는다(동의 수단이 붙었거나 '…동의'·'…동의합니다'로 끝남).
    동의 간주 문장('…동의한 것으로 봅니다')·바닥글 링크('이용약관 | 개인정보처리방침')는 동의를 받는 줄이 아니다."""
    if notice_fields(view.slots):
        return True
    text = consent_line(view)
    if not privacy_matters(text) or (marker("age_check").search(text) and not marker("consent_word").search(text)):
        return False
    return bool(view.controls) or bool(rx(config.patterns()["fragments"]["consent_statement"]).search(text) or marker("consent_title").search(text))


def item_marker_ids(view: BlockView) -> set[int]:
    """블록 안에서 '필수'·'선택' 표지가 항목 표지(표 칸·목록 줄 중간)인 글자 영역의 id() — 유형 판정에 쓰지 않는다(2단계 원리 1).
    컨트롤 옆 줄의 표지는 헤더 표지다(layout_cluster.item_marker_regions)."""
    from app.services import layout_cluster as layout  # 순환 import 방지
    padding = config.thresholds()["consent_block"]["checkbox_search_padding_px"]
    labelled = {id(label) for control in view.controls if control.get("kind") == "control"
                for label in [layout.control_label(control, view.texts, padding)] if label is not None}
    return layout.item_marker_regions(view.texts, lambda region: id(region) in labelled)


def standing_limits(pattern: re.Pattern[str], text: str, masks: Sequence[re.Pattern[str]] = ()) -> Iterator[re.Match[str]]:
    """강제·제한 문구(phrases.coercion_*)의 일치 중 부정되지 않은 것. 유형 판정과 규칙 점검(rule_engine._Unnegated)이 함께 쓴다.

    - 끝(제한·불가 서술어)이 부정 절('동의하지 않아도 … 제한이 없습니다') 안에 있으면 부정된 것이다(4단계 NEG-RESTRICT, 2026-12-13 사용자 지시). 강제 문구 정규식은
      앞 문장의 '동의를 거부'부터 시작해 마침표를 넘어 일치할 수 있어 시작이 아니라 서술어로 본다.
    - 부정된 서술어보다 앞에서 끝난 제한이 '하실 수 없으나'·'제한되며'로 맺어졌으면 뒤의 부정은 다른 것에 관한 말이고 앞의 제한은 그대로다(LIMIT-BEFORE-DENIAL,
      2026-12-27 사용자 지시). '제한되거나 불이익이 없습니다'처럼 부정에 함께 걸린 것은 제한이 아니다.
    - 버린 일치 다음 글자부터 다시 찾는다 — 겹치지 않게 찾으면 앞 문장에서 시작해 부정 절에서 끝난 일치가 뒤의 실제 제한 문구를 가린다(REFUSAL-CORE-GUARANTEED 반례).
    masks: 부정 절처럼, 끝이 그 안에 있는 일치를 함께 버릴 범위."""
    phrases = config.patterns()["phrases"]
    denials = [(item.start(), item.start("denied"), item.end()) for item in rx(phrases["restriction_negated"]).finditer(text)]
    hidden = [item.span() for mask in masks for item in mask.finditer(text)]
    closed = rx(phrases["limit_closed"])

    def denied(last: int) -> bool:
        return any(start < last <= end for start, end in hidden) or any(
            start < last <= end and not (last <= predicate and closed.match(text, last, predicate)) for start, predicate, end in denials)

    position = 0
    while position <= len(text):
        match = pattern.search(text, position)
        if match is None:
            return
        if denied(match.end()):
            # 뒤의 부정된 서술어까지 길게 잡힌 일치('가입은 제한되나 구매에는 제한')면 그 앞에서 끝나는 제한을 본다
            shorter = [pattern.match(text, match.start(), predicate) for start, predicate, end in denials if start < match.end() <= end and match.start() < predicate]
            match, begin = next((found for found in shorter if found and not denied(found.end())), None), match.start()
            if match is None:
                position = begin + 1
                continue
        yield match
        position = max(match.end(), match.start() + 1)


def _names_core_service(joined: str) -> bool:
    """거부하면 제한되는 대상으로 본래 서비스(회원가입·구매 등)를 적었는가(RESTRICTED-OBJECT)."""
    return any(any(standing_limits(rx(config.patterns()["phrases"][name]), joined)) for name in ("coercion_hard", "coercion_soft_core"))


def _marketing_consent(view: BlockView) -> bool:
    """마케팅 동의인가: 제목이 마케팅 영역이거나, 제목에 다른 영역이 없고 목적 칸에 적은 것이 모두 마케팅이다."""
    areas = config.patterns()["areas"]

    def named(text: str) -> set[str]:
        return {name for name, spec in areas.items() if name != "general" and any(rx(pattern).search(_strip_excluded(text, spec.get("exclude", []))) for pattern in spec["patterns"])}
    header = named(compact(view.header_text))
    purposes = [part for part in re.split(r"[,·/]|및", compact(view.slots.get("purpose", {}).get("value") or "")) if part]
    return "marketing" in header or (not header and bool(purposes) and all("marketing" in named(part) for part in purposes))


def detect_type(view: BlockView) -> tuple[str, str]:
    items = item_marker_ids(view)
    # 제목 줄 자체가 항목 표지 칸이면(표 칸이 블록 첫 줄로 잡힌 경우) 그 표지로 유형을 정하지 않는다
    header = "" if view.header is not None and id(view.header) in items else compact(view.header_text)
    lines = [(region, text) for region, text in view.lines if id(region) not in items]
    if marker("notice_label").search(header):
        return "A", "header"
    has_agree = any(marker("agree_statement").search(text) for _, text in view.lines)
    # 체크박스가 없어도 '…동의' 소제목이나 '동의를 거부하실 수 있으나' 문장이 있으면 동의 문서다(확인 버튼으로 동의).
    refusal = rx(config.patterns()["slots"]["refusal_right"]["sentence"])
    subtitle = any(marker("consent_title").search(text) for _, text in view.lines)
    in_body = subtitle or any(refusal.search(text) for _, text in view.lines)
    has_consent = bool(view.controls) or has_agree or in_body or bool(marker("consent_word").search(header))
    # 항목마다 [필수]/[선택] 표시가 붙은 상세 표는 동의 문서의 상세다(회원가입 시 받는 필수 동의의 상세 등).
    tagged = sum(1 for _, text in view.lines if re.fullmatch(r"[\[\(]?(필수|선택)[\]\)]?", text))
    mandatory = sum(1 for _, text in view.lines if re.fullmatch(r"[\[\(]?필수[\]\)]?", text))
    # 항목 표지가 '선택' 하나뿐이어도 거부권 문장이 있으면 선택 동의의 상세다(ITEM-TAG-SINGLE-OPTIONAL, 2026-12-20 세트 5 후속 3단계 B4 — s5_07·08)
    # 제목이 '…안내'이면 2026-11-19 결정대로 아래 안내문(A형) 판정을 따른다
    single_optional = tagged == 1 and mandatory == 0 and any(refusal.search(text) for _, text in view.lines) and not marker("notice_title").search(header)
    if (tagged >= 2 or single_optional) and not view.controls and not (marks("optional", header) or marks("mandatory", header)):
        return ("B" if mandatory >= tagged - mandatory else "C"), "item_tags"
    # 제목이 '…안내'이고 제목에 '동의'가 없으며 동의 수단(라벨 붙은 컨트롤·글자 선택지·동의 문장·'…동의' 소제목)이 없으면,
    # 거부권·불이익 문장이 있어도 안내문(A형)이다(2026-11-19 사용자 결정). 제목·본문의 '[필수]'·'(필수)' 표시가 있어도 같다 —
    # '[필수]'는 수집 항목이 필수라는 표시로 본다(2026-11-23 Q2). 다만 표시를 무시하는 것은 제목이 '…안내'로 끝날 때(notice_title_end)뿐이다 —
    # 표 행('목적: … 안내 …')이 제목 줄로 잡힌 블록은 예전처럼 본문의 필수·선택 표시를 본다. 라벨 없는 컨트롤은 view.controls 에 없다(구조 개선 2단계).
    if marker("notice_title").search(header) and not marker("consent_word").search(header) and not view.controls and not has_agree and not subtitle and (
            marker("notice_title_end").search(header)
            or not any(marks("mandatory", text) or marks("optional", text) for _, text in lines)):
        return "A", "notice_title"
    # 수신동의 여부 확인 안내(정보통신망법 제50조제8항): 제목의 '수신동의 (여부) 확인'은 동의를 받는 문서가 아니다. 동의 수단이 없으면 A형(S3-06, 1.0.66).
    if marker("a8_reconfirm_title").search(header) and not view.controls and not has_agree and not in_body:
        return "A", "reconfirm_notice"
    if marks("optional", header):
        return "C", "header"
    if marks("mandatory", header):
        return "B", "header"
    notice_titled = bool(marker("notice_word").search(header)) and not view.controls and not has_agree and not in_body
    # '[필수]' 표지(항목 표지 포함)가 있으면 동의 표현이 없다는 이유만으로 안내문으로 보지 않는다(6단계 MANDATORY-NOT-NOTICE, 2026-12-14 사용자 지시).
    # 제목이 안내·고지·처리방침인 블록은 '[필수]'가 있어도 A형 그대로다(2026-11-23 사용자 결정). 필수·선택 구분에는 항목 표지를 여전히 쓰지 않는다.
    if notice_titled or (not has_consent and not any(marker("mandatory_tag").search(text) for _, text in view.lines)):
        return "A", "no_consent_control"
    for _, text in lines:
        if marks("optional", text):
            return "C", "body"
        if marks("mandatory", text):
            return "B", "body"
    if view.find(marker("not_mandatory")):
        return "C", "body"   # 필수 동의가 아니라고 적은 동의 = 선택 동의
    # 거부 시 이용 불가 문구는 대상(본래 서비스·해당 서비스)과 관계없이 사실상 필수로 본다(coercion_other 는 대상을 가리지 않는 문구, 1.0.17 의 coercion_hard 와 같음).
    # 부정된 것('동의하지 않아도 … 거절하지 않습니다')은 강제 문구가 아니다(4단계 NEG-RESTRICT, 규칙 점검과 같은 판단)
    joined = "".join(text for _, text in view.lines)
    coerced = any(standing_limits(rx(config.patterns()["phrases"]["coercion_other"]), joined))
    demanded = coerced or view.find(rx(config.patterns()["phrases"]["consent_demand"]))
    # 표시 없는 마케팅 동의는 대상이 불분명한 이용 불가 문구('해당 서비스 이용 불가')만으로 필수 동의로 보지 않는다(UNMARKED-VAGUE, 2026-12-23 결정 Q5 ①)
    if demanded and (_names_core_service(joined) or not _marketing_consent(view)):
        return "B", "inferred"  # 동의하지 않으면 이용 불가 = 사실상 필수
    if view.find(rx(config.patterns()["phrases"]["optional_refusal"])):
        return "C", "inferred"  # 거부해도 서비스 이용 가능 / 거부 시 마케팅·혜택 안내만 받지 못함 = 선택
    return "B", "assumed"


def strip_carrier(text: str) -> str:
    """줄(압축 텍스트) 앞의 통신사 표기('[Web발신]'·'[국제발신]')를 지운다. 광고 메시지 판정과 '(광고)' 뒤 상호 인식이 같은 줄을 본다(재감사 R-09, AD-PREFIX-SAME)."""
    return marker("carrier_prefix").sub("", text)


def coupon_notice_kind(line: str) -> str | None:
    """A7-01(R2-c 기준 3·8차 안내서): 동의 없는 서비스·정보성 알림으로 설명하는 줄(compact)의 종류.

    violation: 일방 제공 명목(회원가입·생일 등)의 쿠폰·마일리지 발급·소멸 안내 또는 이용 촉구 정보.
    event: 이벤트 참여 보상 쿠폰(8차 13쪽에서 예외가 빠짐, 명시적 신청인지 확인필요 — 2026-12-02 결정 D1 (b)).
    unrequested: 그 밖의 쿠폰·마일리지·포인트(8차 Q&A 01-01 '명시적으로 신청한 적이 없는 쿠폰'인지 확인필요 — 결정 D2 (b)).
    예외(coupon_exempt: 구매 적립·다운로드·신청한 쿠폰·거래 정보 등)이거나 해당 없으면 None.
    """
    phrases = config.patterns()["phrases"]
    if not rx(phrases["notice_claim"]).search(line) or rx(phrases["coupon_scope"]).search(line):
        return None
    # 예외 단어는 그 구절에만 적용한다(외부 감사 S3-11, COUPON-CLAUSE). 종류는 구절 중 가장 무거운 것(violation > event > unrequested)
    kinds = set()
    for clause in rx(phrases["coupon_clause_split"]).split(line):
        if not clause or rx(phrases["coupon_exempt"]).search(clause):
            continue
        subject = rx(phrases["coupon_subject"]).search(clause)
        if (subject and rx(phrases["coupon_unilateral"]).search(clause)) or rx(phrases["usage_nudge"]).search(clause):
            kinds.add("violation")
        elif subject and rx(phrases["coupon_event"]).search(clause):
            kinds.add("event")
        elif subject:
            kinds.add("unrequested")
    return next((kind for kind in ("violation", "event", "unrequested") if kind in kinds), None)


def detail_marked(view: BlockView) -> bool:
    """상세 내용이 다른 화면에 있다는 표시가 있는가: '>'·'보기' 글자 줄, 또는 행 오른쪽 끝의 '>' 셰브런 모양
    (visual_features.detail_chevron — OCR 이 '>'를 읽지 못한 경우, DETAIL-CHEVRON 2026-12-20 사용자 지시)."""
    return any(marker("detail_link").search(text) or (region.get("visual_features") or {}).get("detail_chevron") for region, text in view.lines)


def _media_child_count(view: BlockView) -> int:
    """수신 동의 줄 아래 매체 하위 줄('이메일'·'앱 푸시')의 수 — 선택 줄이지 고지 내용이 아니라 목록 항목 줄 수에서 뺀다(CHECK-ICON-MEDIA-CHILD b).
    동의 수단이 붙은 하위 줄이 있을 때만."""
    from app.services.layout_cluster import media_child_rows  # 순환 import 방지
    if len(view.controls) < 2:
        return 0
    rows = media_child_rows([(region["text"], region["bbox"][0], region["vy1"], region["bbox"][2], region["vy2"]) for region in view.texts])
    beside = {index for index, region in enumerate(view.texts) for control in view.controls if region["vy1"] < control["vy2"] and region["vy2"] > control["vy1"]}
    return sum(len(children) for _, children in rows if set(children) & beside)


def route(view: BlockView, project: dict[str, Any] | None = None) -> BlockView:
    cfg = config.patterns()
    project = project or {}
    view.type, view.type_source = detect_type(view)
    view.is_ad_message = any(marker("ad_message").search(strip_carrier(text)) for _, text in view.lines)
    if view.is_ad_only:
        view.routing_notes.append("광고 메시지('(광고)' 표기)로 보여 개인정보 처리 규칙은 평가하지 않고 광고 전송 규칙(SPAM-OUT)만 평가합니다.")
    # 상세 내용이 다른 화면에 있다는 표시('>'·'보기' 글자 또는 행 끝 셰브런 모양 — detail_marked), 또는 제목과 한두 줄 설명뿐인 목록 항목
    # 광고 메시지에는 상세 화면이 없다 — 줄 수 휴리스틱을 쓰지 않는다(재감사 R-11, AD-NO-LIST-HEURISTIC). 상세 표지('>'·'보기')는 그대로 본다
    view.has_detail_link = detail_marked(view) or (not view.slots and len(view.texts) - _media_child_count(view) <= 3 and not view.is_ad_message)

    matched: dict[str, list[Region]] = {}
    own_lines = without_other_consent(view.lines)  # 다른 동의를 가리키는 구절 속 정보 유형은 이 블록의 항목이 아니다(4(e))
    for name, spec in cfg["areas"].items():
        hits = _area_hits(view, spec, without_denied(own_lines, name, view.wrapped_cells))   # 그 처리를 하지 않는다는 절은 뺀다(PROCESSING-DENIAL)
        if name == "general":
            hits = [region for region in hits if region is view.header]  # 일반 수집·이용은 제목으로만 판단
        if hits:
            matched[name] = hits
    # 제공받는 자·제공 목적 슬롯이 있고 글자로 잡힌 다른 영역(위탁·국외 이전 등)이 없으면 제3자 제공 영역이다(2026-11-25 사용자 승인, 유형 TP-FROM-SLOTS).
    # 표 머리글이 두 줄로 갈리거나('제공받는'/'자') 라벨 어휘가 영역 글자 패턴보다 넓을 때('제공받는 곳') 슬롯 구조로 정한다. '수탁자'도
    # recipient 슬롯이므로 다른 영역이 잡힌 블록은 그대로 둔다. '이전받는 자' 칸은 제공 칸이 아니다(provision_slots). 문구 목록이 아니라 슬롯 구조로 판별한다.
    slot_names = provision_slots(view)
    if slot_names and not any(name != "general" for name in matched):
        ids = {region_id for name in slot_names for region_id in view.slots[name].get("region_ids", [])}
        matched["third_party"] = [region for region in view.texts if region["id"] in ids] or ([view.header] if view.header else [])
        view.routing_notes.append("제공받는 자·제공 목적 칸이 있어 제3자 제공 영역으로 심사합니다(글자로 다른 영역을 찾지 못함).")
    # 제목이 '광고 … 수신'('[선택] 광고 수신 동의')이고 본문에 광고 발송 문장이 있으면 마케팅 영역이다. '광고' 단독은 영역 표지가 아니어서
    # 일반 수집·이용(C-1)으로 라우팅되던 결함(2026-12-06 발견, 2026-12-07 사용자 지시, 유형 ROUTE-AD-RECEIVE). 구조 신호 두 가지가 함께 있을 때만.
    if "marketing" not in matched and view.header is not None and marker("ad_receive_title").search(compact(view.header_text)):
        sending = [region for region, text in view.lines if region is not view.header and rx(cfg["phrases"]["ad_send_sentence"]).search(text)]
        if sending:
            matched["marketing"] = [view.header, *sending]
            view.routing_notes.append("제목이 광고 수신이고 본문에 광고 발송 문장이 있어 마케팅(광고성 정보) 영역으로 심사합니다.")
        elif _media_child_count(view):   # 아래에 매체별 선택 줄이 딸린 광고 수신 동의(MEDIA-CHILD-NAMED)
            matched["marketing"] = [view.header]
            view.routing_notes.append("제목이 광고 수신이고 아래에 전송매체별 선택 줄이 있어 마케팅(광고성 정보) 영역으로 심사합니다.")
    view.header_text_areas = [name for name, hits in matched.items() if view.header is not None and any(region is view.header for region in hits)]
    aged, terms = bool(marker("age_check").search(compact(view.header_text))), not matched and bool(marker("terms").search(compact(view.header_text)))
    joint = (aged or terms) and takes_privacy_consent(view)
    if joint:
        view.routing_notes.append(f"{'만 14세 이상 확인' if aged else '이용약관 동의'} 표지가 있으나 개인정보 처리 동의를 함께 받거나 고지 칸이 있어 규칙을 평가합니다.")
    if aged and not joint:
        view.skip_reason, view.skip_code = "만 14세 이상 여부를 확인하는 항목으로 개인정보 처리 동의가 아닙니다. 규칙 평가에서 제외했습니다.", "age_check"
        view.routing_notes.append(view.skip_reason)
        return view
    if terms and not joint:
        view.skip_reason, view.skip_code = "이용약관 동의로 보이며 개인정보 처리 동의가 아닙니다. 규칙 평가에서 제외했습니다.", "terms"
        view.routing_notes.append(view.skip_reason)
        return view
    if not matched:
        hint = cfg["document_type_areas"].get(project.get("document_type", "auto"))
        matched[hint or "general"] = [view.header] if view.header else []
        view.routing_notes.append(f"영역을 문구로 찾지 못해 {'프로젝트 문서 유형' if hint else '기본값(일반 수집·이용)'}을 사용했습니다.")
    if project.get("age_group") == "includes_under_14" and "child" not in matched:
        matched["child"] = [view.header] if view.header else []
        view.routing_notes.append("프로젝트가 만 14세 미만 아동을 포함하므로 아동 Case 를 함께 심사합니다.")

    # 제목이 '고유식별정보 수집·이용 동의'처럼 특정 정보를 가리키면 그 '수집·이용'은 일반 수집·이용 Case 가 아니다.
    special_in_title = view.header is not None and any(any(region is view.header for region in matched.get(name, [])) for name in ("sensitive", "rrn"))
    if special_in_title:
        matched.pop("general", None)
    sensitive = cfg["areas"]["sensitive"]
    cleaned_lines = [_strip_excluded(text, sensitive.get("exclude", [])) for _, text in without_denied(own_lines, "sensitive", view.wrapped_cells)]
    view.info_types = sorted(name for name, pattern in (sensitive.get("info_types") or {}).items() if any(rx(pattern).search(text) for text in cleaned_lines))
    # 체크박스 없는 제3자 제공 상세(팝업)가 법적 근거 없이 안내문으로 분류되면 동의 문서로 본다(1.0.22, 첫 평가용 측정 유형 오분류 재현).
    # 제목이 '안내'인 제3자 제공(2026-11-23 Q2 의 A형 판정)도 같다: 제공은 계약 이행 예외가 없어 동의가 필요하다(법 제17조제1항, 2026-11-23 결정).
    # 보유기간의 법령 보존 단서('단, 관계 법령에 … 보관')는 제공의 법적 근거가 아니므로 지운 뒤 본다(구조 개선 4단계).
    if view.type == "A" and view.type_source in ("no_consent_control", "notice_title") and "third_party" in matched:
        legal = re.compile(cfg["third_party_consent"]["legal_basis"])
        joined = re.sub(cfg["phrases"]["retention_law_proviso"], "", "".join(text for _, text in view.lines))
        if not legal.search(joined):
            header = compact(view.header_text)
            if marks("optional", header):
                view.type, view.type_source = "C", "header"
            elif marks("mandatory", header):
                view.type, view.type_source = "B", "header"
            else:
                view.type, view.type_source = "C", "unknown_type"  # 유형 미상: C-3 공통 규칙으로 심사하고 유형 의존 규칙은 확인필요(rule_engine)
            view.routing_notes.append(cfg["third_party_consent"]["note"] if view.type_source == "unknown_type" else cfg["third_party_consent"]["note_marked"])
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
            view.routing_notes.append(f"{AREA_LABELS.get(name, name)} 영역에는 {TYPE_LABELS[view.type]} Case 가 없어 {', '.join(selected)} 기준으로 심사합니다.")
        for case_id in selected:
            if case_id not in cases:
                cases.append(case_id)
    # R2-c 기준 3: 쿠폰·마일리지 발급·소멸 안내나 이용 촉구 정보를 동의 없는 알림으로 설명하는 줄이 있으면 A-7(광고성/안내성 구분)을 함께 심사한다.
    for _, text in view.lines:
        if coupon_notice_kind(compact(text)):
            if "A-7" not in cases:
                cases.append("A-7")
                view.routing_notes.append("쿠폰·마일리지 발급·소멸 안내 또는 이용 촉구 정보를 동의 없는 알림으로 설명하는 문구가 있어 A-7(광고성 정보 해당 여부)을 함께 심사합니다.")
            break
    # 처리결과 통지·수신동의 여부 확인 안내(A-8)는 그 표지가 있는 안내에만 적용한다. 체크박스 없는 수신 동의 상세 표에는 적용하지 않는다(2차).
    if "A-8" in cases and not any(re.search(cfg["fragments"]["a8_notice"], compact(text)) for _, text in view.lines):
        cases = [case_id for case_id in cases if case_id != "A-8"]
        view.routing_notes.append("처리결과 통지·수신동의 여부 확인 안내의 표지(처리결과·동의 일자·전송자 등)가 없어 A-8 Case 는 심사하지 않습니다.")
    view.case_ids = cases
    view.primary_case = cases[0] if cases else None
    return view
