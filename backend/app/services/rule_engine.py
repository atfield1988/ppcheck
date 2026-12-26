"""72개 규칙 평가기와 ISMS-P Roll-up 집계기.

규칙의 법적 내용(제목·근거·질의·증빙)은 카탈로그가, 화면에서 자동으로 볼 수 있는 점검은
regex_patterns.yaml 의 rule_checks 가 정한다. manual 규칙은 적용되면 항상 needs_review 다.
"""
from __future__ import annotations

import copy
import re
import statistics
import unicodedata
from contextvars import ContextVar
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Callable, Mapping, NamedTuple, Sequence

from app import config
from app.services import case_router
from app.services.case_router import AREA_LABELS, BlockView, coupon_notice_kind, detail_marked, strip_carrier, without_other_consent
from app.services.denial import erase, reserved, without_denied, without_denied_purpose
from app.services.textnorm import DAYTIME_RANGES, NIGHT_RANGES, compact, marker, night_mention, normalize, original_of, original_span, phrase, rx

Region = dict[str, Any]

# 사유에 인용된 조문(보고서 '법적 근거' 칸, 실사용 점검 의견 22). '법'·'영'은 개인정보 보호법·시행령의 도구 표기이며 앞 글자가 한글이면
# (소득세법 등 다른 법률) 뽑지 않는다. '취지'로만 확정된 근거는 '취지'까지 뽑는다(2차 의견 20).
_ARTICLE = r"제\d+조(?:의\d+)?(?:제\d+항)?(?:제\d+호)?"
LAW_CITATION = re.compile(r"(?:「[^」]+」\s?|정보통신망법\s|표준 개인정보 보호지침\s|(?<![가-힣])시행령\s|(?<![가-힣])영\s|(?<![가-힣])법\s)" + _ARTICLE
                          + r"(?:\s?[·~,]\s?제\d+(?:조|항|호)(?:의\d+)?(?:제\d+항)?(?:제\d+호)?)*(?:\s단서(?:·제\d+항)?)?(?:\s취지)?|(?<![가-힣])시행령\s별표\d+")
STATUS_PRIORITY = ["violation", "deficient", "needs_review", "conforming", "not_applicable"]
SHOWN_PRIORITY = [*STATUS_PRIORITY[:-1], "not_checked", STATUS_PRIORITY[-1]]   # 표시·집계용: '점검 안 함'(저장된 판정에는 없는 값, services/review_scope)
ACTIVITY_AREAS = {"general", "third_party", "overseas", "marketing"}  # 따로 동의받아야 하는 처리 행위
CAPTURE_STATES = ("unknown", "initial", "after_interaction")  # 업로드 시 검수자가 표시한 캡처 상태(기본 unknown)


CONSENT_CONTROLS = ("unknown", "present", "absent")
INITIAL_STATES = ("unknown", "off", "on", "as_shown")


@dataclass(frozen=True)
class ConsentInput:
    """동의 하나에 쓰는 사용자 입력(CONSENT-INPUT, 2026-12-26 사용자 지시 C). pipeline.consent_inputs 가 캡처 입력과 동의 입력에서 만든다.

    - control: 동의 체크박스가 있는가(unknown|present|absent)
    - initial: 처음 상태(unknown|off|on). '화면에 보이는 그대로'는 shown_pages 로 나타낸다
    - shown_pages: 보이는 상태가 최초 진입 상태인 장
    - own: 이 동의에 직접 입력한 값인가(캡처 입력과 예전 capture_state 보다 앞선다)"""
    control: str = "unknown"
    initial: str = "unknown"
    shown_pages: frozenset[int] = frozenset()
    own: bool = False


NO_INPUT = ConsentInput()


@dataclass(frozen=True)
class EvalContext:
    """평가 중인 화면 하나의 맥락(외부 감사 S6-01, 2026-12-06). evaluate 가 요청(분석)마다 만들고 끝나면 되돌린다.

    - screen: 그 화면의 전체 블록(같은 화면의 다른 블록을 보는 점검용 — C5-01·C5-02·C5-04·CMN-05-03 등)
    - capture_states: page_index → capture_state(CMN-05-02)
    - consent_inputs: 블록 id → 사용자가 입력한 동의 수단(CMN-05-01·05-02, ConsentInput). 입력이 없는 블록은 들어 있지 않다
    모듈 전역 변수에 두면 같은 프로세스에서 동시에 도는 두 분석(BackgroundTasks, 수정 뒤 재평가)이 서로의 화면을 덮어쓴다.
    ContextVar 는 스레드·작업마다 따로라 평가끼리 섞이지 않는다(tests/test_eval_isolation.py, 유형 ID EVAL-ISOLATION).
    """
    screen: tuple[BlockView, ...]
    capture_states: Mapping[int, str]
    consent_inputs: Mapping[str, ConsentInput]


_EVAL: ContextVar[EvalContext] = ContextVar("rule_engine_eval")   # 기본값 없음: evaluate 밖에서 읽으면 오류(조용히 빈 화면으로 판정하지 않는다)


def _eval_context() -> EvalContext:
    try:
        return _EVAL.get()
    except LookupError:
        raise RuntimeError("rule_engine: 화면·캡처 상태는 evaluate() 안에서만 읽을 수 있습니다(요청별 평가 컨텍스트 없음)") from None


def _screen_views() -> tuple[BlockView, ...]:
    """평가 중인 화면의 전체 블록. evaluate 밖에서 부르면 RuntimeError."""
    return _eval_context().screen


def _capture_state(page_index: int) -> str:
    return _eval_context().capture_states.get(page_index, "unknown")


VALUE_CELL_SIZE_TOLERANCE = 0.10  # 값 칸끼리 굵기를 견줄 때 글자 높이 차이 허용 비율(획 비율은 글자 크기에 따라 달라짐)
PURPOSE_ALIAS_AREAS = {"third_party", "overseas"}
MEDIA = ["media_sms", "media_email", "media_push", "media_phone", "media_messenger"]


def worst(statuses: Sequence[str]) -> str:
    return min(statuses, key=SHOWN_PRIORITY.index)


def as_list(value: Any) -> list[str]:
    if value is None:
        return []
    return [str(item) for item in value] if isinstance(value, list) else [str(value)]


def evidence_of(regions: Sequence[Region]) -> list[dict[str, Any]]:
    items, seen = [], set()
    for region in regions:
        if region is None or region["id"] in seen:
            continue
        seen.add(region["id"])
        items.append({"asset_id": region["asset_id"], "page_index": region["page_index"], "bbox": list(region["bbox"]), "quote": region["text"], "region_id": region["id"], "kind": "region"})
    return items


def search_areas(views: Sequence[BlockView]) -> list[dict[str, Any]]:
    """'찾지 못함' 판정의 탐색 범위: 찾아본 블록들이 차지한 영역(페이지마다 하나). 캡처가 화면 전체를 담지 못했을 수 있어 범위를 남긴다."""
    by_page: dict[tuple[int, str], list[float]] = {}
    for region in [region for view in views for region in [*view.texts, *view.controls]]:
        key = (region["page_index"], region["asset_id"])
        x1, y1, x2, y2 = region["bbox"]
        box = by_page.setdefault(key, [x1, y1, x2, y2])
        box[:] = [min(box[0], x1), min(box[1], y1), max(box[2], x2), max(box[3], y2)]
    return [{"asset_id": asset_id, "page_index": page, "bbox": [round(value, 1) for value in box], "quote": "", "region_id": None, "kind": "search_area"} for (page, asset_id), box in sorted(by_page.items())]


def _slot_regions(view: BlockView, name: str) -> list[Region]:
    slot = view.slots.get(name)
    if not slot:
        return []
    by_id = {region["id"]: region for region in [*view.texts, *view.controls]}
    return [by_id[region_id] for region_id in slot.get("region_ids", []) if region_id in by_id]


TABLE_SLOT_LABELS = {"purpose": "처리 목적", "items": "개인정보 항목", "retention_period": "보유 기간", "provision_purpose": "제공 목적"}


def _table_slots(view: BlockView, name: str) -> list[tuple[int | None, dict[str, Any]]]:
    """슬롯의 출처 목록 [(표 번호, 슬롯)]. 블록 안 표가 둘 이상이면 표마다(번호 1부터), 아니면 블록 슬롯 하나(번호 None) — 2차 의견 1."""
    if view.tables:
        return [(number, table[name]) for number, table in enumerate(view.tables, start=1) if (table.get(name) or {}).get("value")]
    slot = view.slots.get(name)
    return [(None, slot)] if slot and slot.get("value") else []


def _regions_of(view: BlockView, slot: Mapping[str, Any]) -> list[Region]:
    by_id = {region["id"]: region for region in [*view.texts, *view.controls]}
    return [by_id[region_id] for region_id in slot.get("region_ids", []) if region_id in by_id]


def has_slot(view: BlockView, name: str) -> bool:
    if name in view.slots or name in view.shared_slots or (name == "refusal_right" and _refusal_case_stated(view)):
        return True
    # 제3자 제공·국외 이전 블록의 '이용 목적'은 제공받는 자의 이용 목적으로 본다.
    if not PURPOSE_ALIAS_AREAS & set(view.areas):
        return False
    return (name == "provision_purpose" and "purpose" in view.slots) or (name == "purpose" and "provision_purpose" in view.slots)


def _blank_slots(view: BlockView, names: Sequence[str], tables: bool = True, signs: Sequence[str] = ("blank", "blank_rows")) -> list[tuple[int | None, str, dict[str, Any]]]:
    """값이 빈 칸이 있는(signs 중 하나가 있는) 고지 슬롯 [(표 번호, 슬롯 이름, 슬롯)](BLANK-CELL). tables: 블록 안 표가 여럿이면 표마다 본다."""
    alias = {"provision_purpose": "purpose", "purpose": "provision_purpose"} if PURPOSE_ALIAS_AREAS & set(view.areas) else {}   # has_slot 과 같은 원리
    found, seen = [], set()
    for name in names:
        def of(slots: Mapping[str, dict[str, Any]]) -> dict[str, Any] | None:
            return slots.get(name) or slots.get(alias.get(name, ""))
        sources = [(number, of(table)) for number, table in enumerate(view.tables, start=1) if of(table)] if tables else []
        for number, slot in sources or [(None, of(view.slots))]:
            if slot and any(slot.get(sign) for sign in signs) and (number, slot["slot_type"]) not in seen:
                seen.add((number, slot["slot_type"]))
                found.append((number, name, slot))
    return found


def _blank_issues(view: BlockView, names: Sequence[str], labels: Mapping[str, str] | None = None, tables: bool = True) -> list[dict[str, Any]]:
    """값이 빈 고지 칸은 '있음'도 '누락'도 아니고 확인필요다(2026-12-23 사용자 결정 Q4). 일부 행만 비면 어느 행인지 적는다."""
    cfg = config.patterns()["blank_cell"]
    labels = labels or config.patterns()["slot_labels"]
    issues = []
    for number, name, slot in _blank_slots(view, names, tables):
        label = (f"표 {number} " if number else "") + labels[name]
        rows = ", ".join((cfg["row"] if row["label"] else cfg["row_only"]).format(row=row["row"], label=_clip(row["label"])) for row in slot.get("blank_rows", []))
        issues.append(_issue("needs_review", cfg["reason"].format(label=label, where=f"({rows})" if rows else ""), _regions_of(view, slot)[:1], cfg["question"].format(label=label), code="blank_cell"))
    # 표 선이 없어 빈 칸인지 합쳐진 칸인지 모르는 열은 판정을 바꾸지 않고 사유와 질의만 붙인다(UNRULED-ROWS, 2026-12-24 사용자 결정)
    unseen = ", ".join((f"표 {number} " if number else "") + labels[name] for number, name, _ in _blank_slots(view, names, tables, signs=("unseen_rows",)))
    if unseen:
        issues.append({**_note(cfg["unseen_reason"].format(label=unseen)), "question": cfg["unseen_question"].format(label=unseen)})
    return issues


def _issue(status: str, reason: str, regions: Sequence[Region] = (), question: str | Sequence[str] | None = None, missing: bool = False, evidence_required: Sequence[str] = (), code: str | None = None, searched: str | None = None, cause: str | None = None) -> dict[str, Any]:
    """missing: 필수 표시가 없다는 판정(탐색 범위를 남기고, 목록 항목에서는 확인필요로 낮춘다). searched: 등급은 그대로 두고 탐색 범위만 남긴다
    — "block"(이 블록에서 찾음) | "screen"(화면 전체에서 찾음)(SEARCH-AREA, 2026-12-24).
    code: 사유 코드(R4-1). 판정표 제외·안내문 제안 같은 판단은 사유 문구가 아니라 이 코드로 한다. 없으면 evaluate 가 점검 종류(check type)로 채운다.
    cause: 확인필요의 원인 코드(DOCUMENT-ONLY). 동의서에서 확인할 것인지 '점검 안 함'인지 나누는 데 쓴다. 사유 코드와 같으면 적지 않는다."""
    return {"status": status, "reason": reason, "regions": list(regions), "question": question, "missing": missing, "evidence_required": list(evidence_required), "code": code, "searched": searched, "cause": cause}


def _note(reason: str, cause: str | None = None) -> dict[str, Any]:
    """상태·근거에 영향 없이 사유에만 붙이는 메모(예: 같은 사실을 Case 규칙에서 본다는 안내).
    cause: 적힌 문구를 근거로 적합 대신 기본 확인필요에 머물게 하는 메모의 원인 코드(DOCUMENT-ONLY)."""
    return {**_issue("not_applicable", reason, cause=cause), "note": True}


class _Found(NamedTuple):
    """원문에서 [first, last) 자리의 일치(re.Match 처럼 start()·end() 로 쓴다)."""
    first: int
    last: int

    def start(self) -> int:
        return self.first

    def end(self) -> int:
        return self.last


def _without_denied_limits(text: str, negated: Sequence[tuple[int, int]]) -> tuple[str, list[int]]:
    """(거부 조건 없이 적은 '서비스 이용에는 제한이 없습니다' 절을 지운 글, 남은 글자마다 원문의 자리) — BARE-DENIED-LIMIT, 2026-12-27 사용자 지시.

    그 절을 지워 거부권 문장이 뒤의 실제 제한('다만 일부 서비스 이용이 제한될 수 있습니다')에 이어지게 한다. negated(거부 조건부터 부정까지의 절) 안의 것은 그대로 둔다.
    제한이 없다는 대상과 함께 지우되, 그 앞에 부정하지 않은 제한이 이어져 있으면('회원가입은 하실 수 없지만 …') '제한이 없습니다'만 지운다."""
    kept, position = [], 0
    for item in phrase("restriction_denied").finditer(text):
        if any(start <= item.start() < end for start, end in negated):
            continue
        begin = max((edge.end() for edge in phrase("clause_edge").finditer(text, position, item.start())), default=item.start())
        if phrase("refusal_limits").search(text, begin, item.start()):
            begin = item.start()
        kept.extend(range(position, begin))
        position = item.end()
    kept.extend(range(position, len(text)))
    return "".join(text[index] for index in kept), kept


class _Unnegated:
    """강제·제한 문구 일치 중 부정된 것을 버린다(case_router.standing_limits)."""

    def __init__(self, pattern: re.Pattern[str], also: re.Pattern[str] | None = None):
        """also: 부정 절처럼, 끝이 그 안에 있는 일치를 함께 버릴 범위(이 동의의 목적으로 한정한 제한 절, REFUSAL-OWN-PURPOSE)."""
        self.pattern, self.also = pattern, also

    def finditer(self, text: str):
        text, kept = _without_denied_limits(text, [item.span() for item in phrase("restriction_negated").finditer(text)])
        for match in case_router.standing_limits(self.pattern, text, [mask for mask in (phrase("mandatory_scope"), self.also) if mask is not None]):
            yield _Found(kept[match.start()], kept[match.end() - 1] + 1)

    def search(self, text: str):
        return next(iter(self.finditer(text)), None)


def _restriction_pattern(name: str):
    """coercion_* 는 부정 절을 거른 패턴, 그 밖은 그대로."""
    return _Unnegated(phrase(name)) if name in config.patterns()["refusal_disadvantage"].get("negatable", []) else phrase(name)


def _find_restriction(view: BlockView, name: str, mask: Sequence[re.Pattern[str]] = ()) -> list[Region]:
    return view.find(_restriction_pattern(name), mask=list(mask))


def _blocked(view: BlockView, check: dict[str, Any]) -> bool:
    """unless 문구가 블록에 있으면 이 점검은 하지 않는다(더 무거운 점검이 같은 사실을 본다)."""
    return any(_find_restriction(view, name) for name in check.get("unless", []))


def _skipped(view: BlockView, reason: str) -> dict[str, Any]:
    """안내문 전환 대상이라 건너뛴 점검의 기록. 다른 문제가 없으면 finding 은 해당없음 + 이 사유가 된다(2026-11-19 사용자 결정)."""
    return {**_issue("not_applicable", reason, [view.header] if view.header else [], code="notice_skip"), "skipped": True}


def _important_groups(view: BlockView) -> list[tuple[str, str, list[Region]]]:
    """(출처 키, 표시 이름, 영역). 출처 키는 슬롯 이름 또는 important_content.phrases 의 패턴 이름."""
    cfg = config.patterns()
    labels = cfg["slot_labels"]
    groups: list[tuple[str, str, list[Region]]] = []
    for name in cfg["important_content"]["slots"]:
        if view.slots.get(name, {}).get("blank"):
            continue   # 값이 비어 강조 여부를 볼 글자가 없다(라벨 칸으로 대신 보지 않는다, BLANK-CELL)
        regions = _slot_regions(view, name)
        if not regions and name == "provision_purpose" and PURPOSE_ALIAS_AREAS & set(view.areas):
            # 제3자 제공·국외 이전 블록의 '목적'·'이용 목적'은 제공받는 자의 이용 목적이다(has_slot·과잉 강조 점검과 같은 원리, 5단계 C-1)
            regions = _slot_regions(view, "purpose")
        if regions:
            groups.append((name, labels[name], regions))
    used = {region["id"] for _, _, regions in groups for region in regions}
    names = {"important_marketing": "홍보·판매 권유 목적의 연락", "important_identifiers": "민감정보·고유식별정보 항목"}
    for key in cfg["important_content"]["phrases"]:
        if key == "important_marketing" and transaction_notice_only(view):
            continue   # 거래 알림뿐인 동의의 '광고'는 하지 않는다는 문장에만 있다(TRANSACTION-ONLY)
        hits = _promotion_contacts(view) if key == "important_marketing" else _special_items(view)
        regions = [region for region in hits if region["id"] not in used]
        if regions:
            groups.append((key, names[key], regions))
    return groups


def _special_text(text: str) -> str:
    """민감정보·고유식별정보를 찾을 글(압축): 처리 영역 판정처럼 제외어와 받지 않는다고 적은 절을 뺀다(SENSITIVE-VOCABULARY)."""
    return case_router._strip_excluded(erase(text, "sensitive"), config.patterns()["areas"]["sensitive"].get("exclude", []))


def _special_items(view: BlockView) -> list[Region]:
    """민감정보·고유식별정보·주민등록번호 항목이 적힌 줄(SENSITIVE-VOCABULARY, 2026-12-24 사용자 지시 A-4). 어휘는 처리 영역 판정과 같다. 강조 대상은 항목이라
    목적 칸에만 적힌 말('질병 예방 강좌 안내')은 세지 않는다."""
    excludes = config.patterns()["areas"]["sensitive"].get("exclude", [])
    texts = {id(region): case_router._strip_excluded(text, excludes) for region, text in without_denied(view.lines, "sensitive", view.wrapped_cells)}
    purposes = {region["id"] for region in _slot_regions(view, "purpose")} - {region["id"] for region in _slot_regions(view, "items")}
    pattern = phrase("important_identifiers")
    hits = view.find(pattern, exclude_header=True, texts=texts)
    # 줄을 이어 붙이면 앞 줄 끝 글자 때문에 낱말의 처음이 아닌 것처럼 보일 수 있어 줄마다도 본다(SENSITIVE-GLUED)
    hits += [region for region, _ in view.lines if region is not view.header and pattern.search(texts[id(region)]) and not any(region is hit for hit in hits)]
    return [region for region in hits if region["id"] not in purposes]


def _promotion_contacts(view: BlockView) -> list[Region]:
    """홍보·판매 권유 연락을 한다고 적은 줄(DENIED-CONTACT, 2026-12-24 사용자 결정). 하지 않는다는 절은 빼고, '마케팅 목적 외로는 보내지 않습니다'는 넣는다."""
    texts = {id(region): text for region, text in without_denied(view.lines, "promotion_contact", view.wrapped_cells)}
    hits = view.find(phrase("important_marketing"), exclude_header=True, texts=texts)
    kept = [region for region in reserved(view.lines, "promotion_contact", view.wrapped_cells) if region is not view.header]
    return [region for region, _ in view.lines if any(region is hit for hit in [*hits, *kept])]


# 주 문장이 아닌 줄의 머리(CMN-04-01 종류별 주 문장, 2026-12-13 사용자 결정): 단서 '(단'·'(다만'·'단,', 참고 '※', 별표 각주 '*'. 글머리('-'·'·') 뒤도 본다.
NOT_MAIN_HEAD = re.compile(r"^[-·•]*(\((단|다만)|단[,:]|※|\*)")
PROVISO_OPEN = re.compile(r"\((단|다만)")
FOOTNOTE_MARK = re.compile(r"([①-⑳]|\*{1,3}|\d{1,2}\))$")


def _has_value(text: str) -> bool:
    """'라벨: 값' 꼴로 ':' 뒤에 값이 있는가."""
    parts = normalize(text).split(":", 1)
    return len(parts) == 2 and bool(parts[1].strip())


def _slot_owners(view: BlockView) -> tuple[dict[str, str], set[str], set[str]]:
    """(영역 id → 슬롯 이름, 표 라벨 칸 영역 id, 그중 값이 오른쪽에 있는 라벨 열 표의 라벨 칸 id). 라벨 칸은 슬롯의 첫 영역 중 슬롯 라벨로 읽히고 ':' 뒤 값이 없는 줄이다
    ('라벨: 값' 한 줄은 값, 거부권 문장처럼 라벨 아닌 첫 줄은 값)."""
    from app.services.slot_detector import label_of

    owner: dict[str, str] = {}
    for name, slot in view.slots.items():
        for region_id in slot.get("region_ids", []):
            owner.setdefault(region_id, name)
    by_id = {region["id"]: region for region in view.texts}
    labels, columns = set(), set()
    for slot in view.slots.values():
        ids = [region_id for region_id in slot.get("region_ids", []) if region_id in by_id]
        if len(ids) < 2 or slot.get("layout") == "sentence" or _has_value(by_id[ids[0]]["text"]):
            continue
        first = by_id[ids[0]]
        # 라벨 열 표: 같은 슬롯의 값이 첫 줄 오른쪽 같은 행에 있으면 첫 줄은 라벨 칸(줄바꿈으로 갈린 라벨 '제공받는'처럼 라벨로 읽히지 않아도)
        beside = any(by_id[other]["bbox"][0] > first["bbox"][2] and by_id[other]["vy1"] < first["vy2"] and by_id[other]["vy2"] > first["vy1"] for other in ids[1:])
        if label_of(first["text"]) or beside:
            labels.add(ids[0])
        if beside:
            columns.add(ids[0])
    return owner, labels, columns


def _main_sentence(view: BlockView, key: str, regions: list[Region]) -> list[Region]:
    """중요한 내용 한 종류의 주 문장 영역(CMN-04-01, 2026-12-13 사용자 결정 — 시행령 제17조제3항이 요구하는 것은 중요한 내용 자체의 강조).

    판정에 넣지 않는 줄: 표 라벨 칸과 그 열에 줄바꿈으로 갈린 라벨 조각, 단서('(단, …)' — 닫는 괄호까지 다음 줄 포함)·참고('※')·별표 각주,
    본문 각주 문단(앞 줄 끝에 붙은 각주 표시 '①'·'1)'·'*'로 시작하는 줄) — 단 그 종류가 각주·참고 문단에만 있으면 그 각주가 주 문장(FOOTNOTE-MAIN), 문구로 찾는 종류(홍보 연락·민감/고유식별 항목)에서 한 줄 안에서도,
    같은 칸·같은 문단의 이웃 줄과 이어서도 그 문구가 되지 않는 줄(다른 칸까지 이어 찾아 묶인 재언급)."""
    from app.services.slot_detector import label_of

    owner, labels, columns = _slot_owners(view)
    lines = [(region, compact(region["text"])) for region in view.texts if region is not view.header]
    marks = {match.group(1) for _, text in lines for match in [FOOTNOTE_MARK.search(text)] if match and len(text) > len(match.group(1))}
    label_columns = [view_region for view_region in view.texts if view_region["id"] in columns]   # 값이 오른쪽에 있는 라벨 칸만(머리글 행 표의 값은 라벨 아래)

    def label_piece(region: Region) -> bool:
        if region["id"] in labels:
            return True
        if label_of(region["text"]) and not _has_value(region["text"]):   # '라벨: 값' 한 줄은 값이 있으니 라벨 조각 아님
            return True
        # 라벨 칸 바로 아래 같은 열(왼쪽 끝이 라벨 칸 왼쪽 끝 가까이, 값 칸보다 왼쪽)의 짧은 줄 = 줄바꿈으로 갈린 라벨 조각
        height = region["vy2"] - region["vy1"]
        return any(abs(region["bbox"][0] - cell["bbox"][0]) <= height and 0 <= region["vy1"] - cell["vy2"] <= height * 1.5
                   and owner.get(region["id"]) == owner.get(cell["id"]) for cell in label_columns)

    def footnote(text: str) -> bool:
        return any(text.lstrip("-·•").startswith(mark) for mark in marks)

    kept, notes, open_proviso, note = [], [], False, None
    for region in sorted(regions, key=lambda item: (item["vy1"], item["bbox"][0])):
        text = compact(region["text"])
        if open_proviso:
            open_proviso = ")" not in text
            continue
        if note is not None:
            # 각주·참고 문단은 같은 칸(슬롯 밖이면 슬롯 밖)에서 줄 간격 없이 이어지는 줄까지다
            height = note["vy2"] - note["vy1"]
            if owner.get(region["id"]) == owner.get(note["id"]) and region["vy1"] - note["vy2"] <= height * 0.8 and not NOT_MAIN_HEAD.search(text) and not footnote(text):
                note = region
                notes.append(region)
                continue
            note = None
        if NOT_MAIN_HEAD.search(text) or footnote(text):
            open_proviso = bool(PROVISO_OPEN.match(text.lstrip("-·•"))) and ")" not in text
            note = None if PROVISO_OPEN.match(text.lstrip("-·•")) else region
            if note is not None and not label_piece(region):
                notes.append(region)
            continue
        opened = max((match.start() for match in PROVISO_OPEN.finditer(text)), default=-1)
        open_proviso = opened > 0 and ")" not in text[opened:]   # 줄 가운데서 연 단서는 닫는 괄호까지 다음 줄도 단서
        if label_piece(region):
            continue
        kept.append(region)
    # 그 종류가 각주·참고 문단에만 있으면 그 각주가 주 문장이다(FOOTNOTE-MAIN, 2026-12-19 사용자 결정 — 위 '각주는 넣지 않음'은 본문에 주 문장이 따로 있을 때)
    if key not in config.patterns()["important_content"]["phrases"]:
        return kept or notes
    pattern = phrase(key)
    index = {region["id"]: position for position, (region, _) in enumerate(lines)}

    def joins(a: int, b: int) -> bool:
        (first, first_text), (second, second_text) = lines[a], lines[b]
        oa, ob = owner.get(first["id"]), owner.get(second["id"])
        if (oa is not None and ob is not None and oa != ob) or first["id"] in labels or second["id"] in labels:
            return False
        return bool(pattern.search(first_text + second_text))

    def stated(region: Region) -> bool:
        position = index.get(region["id"])
        if position is None or pattern.search(lines[position][1]):
            return True
        return (position > 0 and joins(position - 1, position)) or (position + 1 < len(lines) and joins(position, position + 1))

    main = [region for region in kept if stated(region)]
    if main:
        return main
    # 각주만 주 문장으로 삼는 것은 그 내용이 블록의 다른 본문 줄(다른 칸 값으로 묶인 줄 포함)에 없을 때뿐이다
    elsewhere = {region["id"] for region in regions}
    if any(pattern.search(text) for region, text in lines if region["id"] not in elsewhere and not NOT_MAIN_HEAD.search(text) and not footnote(text)):
        return []
    return [region for region in notes if stated(region)]


def important_main_groups(view: BlockView, keys: set[str] | None = None) -> list[tuple[str, list[Region]]]:
    """CMN-04-01 이 보는 종류별 주 문장(빈 종류는 뺀다)."""
    groups = []
    for key, label, regions in _important_groups(view):
        if keys is not None and key not in keys:
            continue
        main = _main_sentence(view, key, regions)
        if main:
            groups.append((label, main))
    return groups


def important_regions(view: BlockView) -> list[tuple[str, list[Region]]]:
    """시행령 제17조제3항의 중요한 내용이 적힌 영역(슬롯 단위·문구 단위)."""
    return [(label, regions) for _, label, regions in _important_groups(view)]


def should_be_notice(view: BlockView) -> bool:
    """동의가 아니라 안내문으로 제공해야 하는 블록인가(CMN-01-01 의 안내문 전환 판정과 같은 기준). 규칙은 이 함수 대신 block_context 를 읽는다."""
    return any(issue["status"] == "deficient" for issue in _check_nonconsent_basis(view, {"status": "deficient"}))


def block_context(view: BlockView) -> dict[str, Any]:
    """블록 맥락(구조 개선 3단계, 2026-11-23 회의록 ④ 3번). 라우팅이 끝난 블록마다 evaluate 가 한 번 계산하고, 예외를 가진 규칙은 이 값만 읽는다.

    - notice_kind: 'notice'(A형 안내문) | 'convert'(B·C형인데 동의 외 근거로 처리 → 안내문 전환 대상, CMN-01-01 미흡과 같은 기준) | 'consent'
    - third_party: 제3자 제공 블록(제3자 제공 영역이 제목에 있거나 제공받는 자·제공 목적 슬롯이 있음 — '이전받는 자' 칸은 아님). 본문의 '제3자에게 제공하지 않습니다'만으로는 아님
    - identifier_items: 민감정보·고유식별정보·주민등록번호 항목 영역(안내문 전환 대상에서도 강조를 보는 예외)
    - consent_means: 동의 수단(라벨 붙은 컨트롤·글자 선택지·글자 체크 기호)
    - consent_means_exempt: 동의 수단(CMN-05-01·05-02)을 점검하지 않는 블록 — 안내문 전환 대상(동의를 받지 않아야 하므로 거부권·강조 예외와
      같은 원리, 2026-11-23 기준·2026-11-24 사용자 결정 2). A형 안내문은 원래 CMN-05-01 대상이 아니다(when.types).
      예외: 민감정보·고유식별정보·주민등록번호 항목(identifier_items)이 있으면 계속 점검한다 — 법령상 근거가 없으면 별도 동의를 유지해야 하므로
      강조 예외와 같은 이유(2026-11-24 사용자 결정, 개발용 user_signup_form 블록 3). 뒷자리를 가린 주민등록번호 증명서는 identifier_items 에서 빠진다(결정 6)
    - list_item: 상세가 다른 화면에 있는 목록 항목(상세 표시가 있고 고지 슬롯이 없음)
    - ad_only, detail_link: 광고 메시지 자체, 상세 표시
    - ad_reception_only: 광고성 정보 수신 동의만 받는 블록(개인정보 처리 동의를 함께 받지 않음) — CMN-04-01 근거 표기(AD-RECEPTION-CITE)
    - marketing_processing: 개인정보를 마케팅에 활용하는 처리 동의인데 고지 칸을 보는 다른 Case 규칙이 없는 블록 — C1-01(MARKETING-NOTICE)
    """
    third = "third_party" in view.areas and ("third_party" in view.header_areas or bool(case_router.provision_slots(view)))
    substantive = config.patterns()["fragments"]["substantive_slots"]
    kind = "notice" if view.type == "A" else "convert" if should_be_notice(view) else "consent"
    identifiers = _identifier_items(view)
    return {
        "notice_kind": kind, "third_party": third,
        "identifier_items": identifiers,
        "consent_means": bool(view.controls), "consent_means_exempt": kind == "convert" and not identifiers, "list_item": view.has_detail_link and not any(name in view.slots for name in substantive),
        "ad_only": view.is_ad_only, "detail_link": view.has_detail_link,
        "ad_reception_only": _ad_reception_only(view), "marketing_processing": _marketing_processing(view),
    }


def _marketing_processing(view: BlockView) -> bool:
    """개인정보를 마케팅에 활용하는 처리 동의인가(MARKETING-NOTICE, 2026-12-24 사용자 지시 묶음 8-1). 광고 수신만 받는 동의(_ad_reception_only)와 거래 알림뿐인
    동의는 아니다. 아동·광고 프로그램 말고 다른 영역이 함께 있으면 그 Case 규칙이나 CMN-03-01 이 고지 칸을 본다."""
    if view.type not in ("B", "C") or "marketing" not in view.areas or set(view.areas) - {"marketing", "child", "special_media"}:
        return False
    if _ad_reception_only(view) or transaction_notice_only(view):
        return False
    return _marketing_in_statements(view) or any(name in view.slots for name in ("purpose", "items", "retention_period"))


def _identifier_items(view: BlockView) -> list[tuple[str, list[Region]]]:
    """민감정보·고유식별정보·주민등록번호 항목 영역. 뒷자리를 가린 주민등록번호 증명서 항목만 걸린 줄은 뺀다(강조 예외 범위, 2026-11-23 결정 6)."""
    pattern = phrase("important_identifiers")
    # 다른 동의를 가리키는 구절('(…동의 후 여권번호 입력 시)') 속 정보 유형은 이 블록의 항목이 아니다(4(e), 2026-11-25 사용자 결정 A)
    own = {id(region): text for region, text in without_other_consent(view.lines)}
    items = []
    for key, label, regions in _important_groups(view):
        if key != "important_identifiers":
            continue
        regions = [region for region in regions if not pattern.search(compact(region["text"])) or _outside_masked(view, region, pattern)]
        regions = [region for region in regions if not pattern.search(compact(region["text"])) or pattern.search(own.get(id(region), compact(region["text"])))]
        if any(pattern.search(own.get(id(region), compact(region["text"]))) for region in regions):
            items.append((label, regions))
    return items


def context_of(view: BlockView) -> dict[str, Any]:
    """evaluate 가 계산해 둔 맥락. 점검 함수를 따로 부른 경우에만 여기서 계산한다."""
    if view.context is None:
        view.context = block_context(view)
    return view.context


def _context_matches(view: BlockView, condition: Mapping[str, Any] | None) -> bool:
    """rule_checks 의 context 조건(키: 값 또는 값 목록)이 모두 맞는가."""
    context = context_of(view)
    return all(context.get(key) in value if isinstance(value, list) else context.get(key) == value for key, value in (condition or {}).items())


def provides_out_of_purpose(view: BlockView) -> bool:
    """목적 외 이용·제공 동의에 '제공'이 있는가(OUT-OF-PURPOSE-USE, 2026-12-24 사용자 결정, 법 제18조제3항제1호). 제공 칸이 있거나 다른 곳에 제공한다고 적었을 때다.
    제공하지 않는다는 절, 다른 동의를 가리키는 문장, 법문을 옮긴 조건('제공 시에는 제공받는 자의 …'), 정보주체에게 보내 주는 것은 제공이 아니다."""
    if case_router.provision_slots(view):
        return True
    lines = without_denied(without_denied(view.lines, "third_party", view.wrapped_cells), "out_of_purpose", view.wrapped_cells)
    text = "\n".join(phrase("provision_not_here").sub("\n", line) for _, line in lines)
    receivers = (text[max(0, match.start() - 20):match.start()] for match in phrase("provision_to").finditer(text))
    return bool(phrase("out_of_purpose_provision").search(text)) or any(not phrase("subject_receiver").search(receiver) for receiver in receivers)


def _check_require_slots(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    if check.get("third_party_note") and context_of(view)["third_party"]:
        return [_note(check["third_party_note"])]   # B1-02: 제3자 제공 블록은 B2-01 이 점검(외부 감사 AB-F05 (가))
    slots, notes = list(check["slots"]), []
    skip = check.get("skip_if_notice")
    if skip and context_of(view)["notice_kind"] == "convert":
        # 안내문으로 바꿔야 하는 블록에서 동의 거부권 문구는 오히려 삭제 대상이다.
        if skip is True:
            return []  # 사유 없이 점검 전체를 건너뛴다(현재 쓰는 규칙 없음)
        reasons = config.patterns()["notice_bound"]["skipped_slots"]
        # 지정한 슬롯만 건너뛰고 나머지는 그대로 본다(B1-02). 건너뛴 슬롯은 사유를 남긴다(B1-02·CMN-02-02, 2026-11-19 사용자 결정).
        notes = [_skipped(view, reasons[name]) for name in slots if name in skip]
        slots = [name for name in slots if name not in skip]
    if check.get("if_provided") and not provides_out_of_purpose(view):
        return notes   # C4-01: 제공받는 자는 목적 외 '제공'이 있을 때만(외부 감사 S4-12, OUT-OF-PURPOSE-USE)
    labels = {**config.patterns()["slot_labels"], **check.get("labels", {})}   # 규칙별 칸 이름(C4-01 이용 목적 — S4-11)
    absent = [name for name in slots if not has_slot(view, name)]
    missing = [labels[name] for name in absent]
    if not check.get("blank_elsewhere"):   # CMN-03-01 은 blank_cells 가 본다
        notes = [*_blank_issues(view, slots, labels), *notes]
    notes += [_note(text) for name, text in (check.get("elsewhere") or {}).items() if not has_slot(view, name)]   # 다른 규칙이 보는 칸의 누락은 메모만
    if not missing:
        return notes
    # reason 을 주면 그 문구({missing})와 질의를 쓴다(법정 필수가 아닌 권고 항목, A1-02·A2-02·A4-02 배치 4).
    reason = check["reason"].format(missing=", ".join(missing)) if check.get("reason") else "필수 고지사항을 화면에서 찾지 못했습니다: " + ", ".join(missing) + ". 빠진 사항을 함께 적을 것을 권고합니다."
    # slot_questions: 빠진 슬롯마다 다른 질의(S3-08, 2026-12-06 — 설명 문장은 한 번, 질의는 빠진 것만)
    question = [check["slot_questions"][name] for name in absent if name in check["slot_questions"]] if check.get("slot_questions") else check.get("question")
    return [_issue(check["status"], reason, [view.header] if view.header else [], question, missing=True), *notes]


def _check_blank_cells(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """값이 빈 고지 칸(BLANK-CELL, CMN-03-01). 표가 여럿이면 table_rules 가 표마다 부른다."""
    return _blank_issues(view, check["slots"], tables=False)


def _check_refusal_dup_note(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """CMN-02-02 거부권 누락을 같은 블록의 Case 규칙도 고지사항 누락으로 지적하면 그 사실을 메모로 남긴다(외부 감사 S2-11 좁힌 대안, 2026-12-06 결정).
    판정은 그대로 두며, 두 규칙은 ISMS-P 코드가 달라 코드 집계에서는 중복이 아니다."""
    if has_slot(view, "refusal_right") or context_of(view)["notice_kind"] == "convert":
        return []
    specs = config.patterns()["rule_checks"]
    named = []
    for rule in config.catalog_rules():
        spec = specs.get(rule["rule_id"]) or {}
        if rule["parent_id"] not in view.case_ids or (spec.get("when", {}).get("types") and view.type not in spec["when"]["types"]):
            continue
        if any(item["type"] == "require_slots" and "refusal_right" in item["slots"] and (not item.get("types") or view.type in item["types"]) for item in spec.get("checks", [])):
            named.append(rule["rule_id"])
    if not named:
        return []
    return [_note(check["reason"].format(rules="·".join(sorted(named))))]


def _check_multi_area_dup_note(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """CMN-05-03 묶음(영역 묶음·민감정보 혼재)을 같은 블록의 Case 규칙(multi_area 점검이 있는 B1-01·C2-01)도 지적하면 메모(재감사 R-19).
    거부권(S2-11)·강조(S3-16) 중복 메모와 같은 원리 — 판정은 그대로 둔다."""
    specs = config.patterns()["rule_checks"]
    own = next(item for item in specs["CMN-05-03"]["checks"] if item["type"] == "multi_area")
    if not _check_multi_area(view, own):
        return []
    named = []
    for rule in config.catalog_rules():
        spec = specs.get(rule["rule_id"]) or {}
        if rule["parent_id"] not in view.case_ids or (spec.get("when", {}).get("types") and view.type not in spec["when"]["types"]):
            continue
        if any(item["type"] == "multi_area" and (not item.get("types") or view.type in item["types"]) for item in spec.get("checks", [])):
            named.append(rule["rule_id"])
    return [_note(check["reason"].format(rules="·".join(sorted(named))))] if named else []


def _check_emphasis_dup_note(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """CMN-04-01 강조 누락을 같은 블록의 Case 규칙(emphasis 점검이 있는 규칙)도 지적하면 메모(외부 감사 S3-16, 2026-12-07 결정).
    S2-11 좁힌 대안(2026-12-06 결정)과 같은 원리 — 판정은 그대로 둔다."""
    specs = config.patterns()["rule_checks"]
    own = next(item for item in specs["CMN-04-01"]["checks"] if item["type"] == "emphasis")
    if not any(issue["status"] in ("deficient", "needs_review") and not issue.get("skipped") and not issue.get("note") for issue in _check_emphasis(view, own)):
        return []
    named = []
    for rule in config.catalog_rules():
        spec = specs.get(rule["rule_id"]) or {}
        if rule["parent_id"] not in view.case_ids or (spec.get("when", {}).get("types") and view.type not in spec["when"]["types"]):
            continue
        if any(item["type"] == "emphasis" and (not item.get("types") or view.type in item["types"]) for item in spec.get("checks", [])):
            named.append(rule["rule_id"])
    return [_note(check["reason"].format(rules="·".join(sorted(named))))] if named else []


def _check_forbid(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    if check.get("types") and view.type not in check["types"]:
        return []
    if _blocked(view, check) or (check.get("skip_own_purpose") and _own_purpose_clause(view)):
        return []
    deferred = [rule for case, rule in (check.get("unless_cases") or {}).items() if case in view.case_ids]
    patterns, exempt_note = list(check["patterns"]), None
    exempt = next((spec for area, spec in (check.get("exempt_areas") or {}).items() if area in view.areas), None)
    if exempt:
        # 법령이 고지를 요구하는 문구는 이 영역에서 지적하지 않는다(CMN-01-02 국외 이전 안내, 2026-11-20 사용자 결정 배치 3 Q3).
        if any(_find_restriction(view, name) for name in patterns):
            exempt_note = exempt.get("note")
        patterns = list(exempt.get("patterns", []))
    hits: list[Region] = []
    for name in patterns:
        pattern = phrase(name)
        if check.get("in_slots"):
            for slot_name in check["in_slots"]:
                slot = view.slots.get(slot_name)
                if slot and _restriction_pattern(name).search(compact(slot.get("value", ""))):
                    hits.extend(_slot_regions(view, slot_name) or ([view.header] if view.header else []))
        else:
            skip = {region_id for slot_name in check.get("skip_slots", []) for region_id in view.slots.get(slot_name, {}).get("region_ids", [])}
            mask = [phrase(name) for name in check.get("mask", [])]  # 이 문구 범위 안의 일치는 보지 않는다(보유기간 법령 보존 단서, 1.0.25)
            hits.extend(region for region in _find_restriction(view, name, mask) if region["id"] not in skip)
    if not hits:
        return [_note(exempt_note)] if exempt_note else []
    if deferred:
        # 같은 블록의 Case 규칙이 같은 문구를 판정한다(2026-11-20 사용자 결정 Q5). 상태는 바꾸지 않고 사유에만 남긴다.
        return [_note("선택 동의 거부 시 서비스 이용 제한 문구는 이 블록의 " + "·".join(deferred) + " 규칙에서 판정합니다(같은 사실을 두 번 세지 않음).")]
    return [_issue(check["status"], check["reason"], hits, check.get("question"))]


def _check_transfer_notice(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """A6-04 영업양도 통지의 법정 사항(법 제27조제1항 제2호·제3호, 외부 감사 S3-02). 연락처는 이전받는 자 표지가 있는 줄에서만 센다."""
    transferee, contact = phrase("transferee"), phrase("recipient_contact")
    named = [text for _, text in view.lines if transferee.search(text)]
    missing = [] if named else ["name"]
    if not any(contact.search(transferee.sub("", text)) for text in named):
        missing.append("contact")
    if not view.find(phrase("transfer_optout")):
        missing.append("optout")
    if not missing:
        return []
    items = "제" + "·제".join(dict.fromkeys(["2호" if part in ("name", "contact") else "3호" for part in missing]))
    reason = check["reason"].format(missing=", ".join(check["parts"][part] for part in missing), items=items)
    return [_issue(check["status"], reason, [view.header] if view.header else [], missing=True)]


def _check_require(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    if _blocked(view, check):
        return []
    present = [bool(view.find(phrase(name))) for name in check["patterns"]]
    satisfied = all(present) if check.get("all") else any(present)
    if satisfied:
        return []
    notice = check.get("if_notice")
    if notice and context_of(view)["notice_kind"] == "convert":
        # 안내문 전환 대상 블록(CMN-01-01 미흡)에서는 낮춰서 묻는다(B4-01, 2026-11-20 사용자 결정 배치 3 Q5).
        return [_issue(notice["status"], notice["reason"], [view.header] if view.header else [], notice.get("question"), missing=True)]
    return [_issue(check["status"], check["reason"], [view.header] if view.header else [], missing=True)]


def _check_emphasis(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    if check.get("skip_if_notice") and context_of(view)["notice_kind"] == "convert":
        # 안내문으로 바꿔야 하는 블록: 강조만 보완하고 동의를 유지하는 잘못된 수정을 막으려 강조 누락을 지적하지 않는다(2026-11-19 사용자 결정).
        # 민감정보·고유식별정보·주민등록번호 항목(important_identifiers)은 예외로 계속 본다(별도 동의를 유지하면 강조가 의무, 2026-11-19 사용자 결정).
        notice = config.patterns()["notice_bound"]
        identifiers = context_of(view)["identifier_items"]
        # 종류별 주 문장으로 본다(2026-12-13 사용자 결정): 민감·고유식별 항목의 주 문장
        main_identifiers = important_main_groups(view, {"important_identifiers"}) if identifiers else []
        issues = _emphasis_issues(view, check, main_identifiers, lambda labels: notice["identifier_emphasis"].format(labels=labels))
        if issues:
            return issues
        # 건너뛴 사유는 계측 결과를 따른다: 중요한 내용이 모두 강조돼 있으면 "동의를 유지해도 강조는 충족"(판정은 그대로, 실사용 점검 의견 3, NOTICE-EMPH-MET)
        # 민감·고유식별 항목은 위에서 따로 점검했으므로 그 밖의 중요한 내용만 본다(없으면 지금 문구 그대로)
        groups = [(label, regions) for key, label, regions in _important_groups(view) if key != "important_identifiers"]
        main = [group for group in important_main_groups(view) if group[0] in {label for label, _ in groups}]
        met = bool(main) and all(value_emphasized(regions) for _, regions in main)
        labels = ", ".join(label for label, _ in groups)
        if identifiers:  # 민감·고유식별·주민번호 항목은 점검했고 강조돼 있다 → 점검한 부분은 적합, 나머지는 건너뛴 사유만 남긴다
            return [{**_skipped(view, notice["identifier_emphasis_ok_met"].format(labels=labels) if met else notice["identifier_emphasis_ok"]), "status": "conforming"}]
        return [_skipped(view, notice["emphasis_skipped_met"].format(labels=labels) if met else notice["emphasis_skipped"])]
    blank = _blank_issues(view, [name for name in config.patterns()["important_content"]["slots"] if view.slots.get(name, {}).get("blank")], tables=False)
    if not important_regions(view):
        if blank:
            return blank
        return [_issue(check.get("none_status", "needs_review"), "강조 대상인 중요한 내용(보유기간, 제공받는 자 등) 영역을 찾지 못했습니다. 슬롯을 수동으로 지정한 뒤 다시 점검하세요.", [view.header] if view.header else [], missing=True,
                       cause=_detail_cause(view, "important_absent"))]
    # 종류마다 주 문장이 강조돼야 충족 — 단서·설명·각주·다른 칸 재언급·라벨 조각은 판정에 넣지 않는다(2026-12-13 사용자 결정, tests/test_emphasis_main_sentence.py)
    return [*_emphasis_issues(view, check, important_main_groups(view), lambda labels: "중요한 내용이 다른 내용과 구분되도록 강조(크기·색·굵기·밑줄)되어 있지 않습니다: " + labels + ". 이 내용을 글씨 크기·색·굵기·밑줄 등으로 다른 내용과 구분해 표시할 것을 권고합니다."), *blank]


def _one_letter(region: Region) -> bool:
    """줄이 갈려 한 글자만 남은 줄('1' / '년', NARROW-CELL). 글자 모양에 따라 본체 높이가 크게 달라('등'·'사') 보통 글씨도 크거나 굵거나 밑줄이 있는
    것처럼 재어진다 — 크기·굵기·밑줄은 알 수 없고 색만 잴 수 있다. 사람이 고친 영역은 고친 값을 따른다."""
    return len(compact(region["text"])) == 1 and not region.get("corrected")


def value_emphasized(regions: Sequence[Region]) -> bool:
    """중요 내용 영역의 강조 여부를 값으로 본다(2026-11-24 결정 5: 확정 판정 '라벨만 굵게 → 미흡'과 '판정 가능 여부는 값 셀로 본다'에 맞춤).
    표의 라벨 셀(줄 전체가 슬롯 라벨)은 빼고, '라벨: 값' 한 줄은 값 부분(value_emphasized), 문장은 그 줄로 본다.
    한 글자뿐인 줄은 색만 본다(_one_letter).
    사람이 강조 속성을 고친 영역은 고친 값을 따른다. 라벨 셀만 있으면 라벨 셀로 본다."""
    from app.services.slot_detector import label_of

    def flag(region: Region) -> bool:
        features = region.get("visual_features", {})
        if _one_letter(region):
            return bool(features.get("color_highlight"))
        if region.get("corrected") or "value_emphasized" not in features:
            return bool(features.get("is_emphasized"))
        return bool(features["value_emphasized"])

    values = [region for region in regions if not label_of(region["text"])] or list(regions)
    return any(flag(region) for region in values)


def _emphasis_issues(view: BlockView, check: dict[str, Any], groups: list[tuple[str, list[Region]]], reason_of: Callable[[str], str]) -> list[dict[str, Any]]:
    plain = [(label, regions) for label, regions in groups if not value_emphasized(regions)]
    if not plain:
        return []
    # 판정 가능 여부는 값 셀로 본다(라벨 셀 '보유기간'이 커도 값 '2년'을 잴 수 없으면 판정 불가).
    labels = {slot["region_ids"][0] for slot in view.slots.values() if len(slot.get("region_ids", [])) > 1 and slot.get("layout") != "sentence"}

    def values_of(regions: list[Region]) -> list[Region]:
        return [region for region in regions if region["id"] not in labels] or regions

    # 재지 못한 줄이 하나라도 있으면 그 줄이 강조돼 있는지 모른다 — 미흡이 아니라 확인필요(UNMEASURED-LINE, 2026-12-24 사용자 지시, 외부 감사 검증 IA-36)
    failed = [(label, regions) for label, regions in plain if any(unmeasured(region) for region in values_of(regions))]
    rest = [group for group in plain if group not in failed]
    measurable = [(label, regions) for label, regions in rest if any(emphasis_measurable(region) for region in values_of(regions))]
    unmeasurable = [group for group in rest if group not in measurable]
    issues = []
    if measurable:
        issues.append({**_issue(check["status"], reason_of(", ".join(label for label, _ in measurable)),[region for _, regions in measurable for region in regions]), "emphasis": True})
    if unmeasurable:
        issues.append(_issue("needs_review", "글자가 너무 작고 짧아(저해상도) 강조 여부를 픽셀로 판정할 수 없습니다: " + ", ".join(label for label, _ in unmeasurable) + ". 원본 해상도 캡처로 다시 분석하거나 검수 화면에서 강조 속성을 직접 지정하세요.", [region for _, regions in unmeasurable for region in regions]))
    if failed:
        issues.append(_issue("needs_review", "글자의 크기·굵기·색을 재지 못해 강조 여부를 판정할 수 없습니다: " + ", ".join(label for label, _ in failed) + ". 이 내용이 강조되어 있는지 원본에서 확인이 필요합니다.", [region for _, regions in failed for region in regions]))
    return issues


def unmeasured(region: Region) -> bool:
    """그 자리의 화소로 글자를 재지 못한 영역인가(글자 높이 0, 또는 '라벨: 값' 한 줄의 값 부분이 null). 사람이 고친 영역은 고친 값을 따른다."""
    measured = region.get("visual_features", {})
    return not region.get("corrected") and (measured.get("font_height_px") == 0 or measured.get("value_emphasized", False) is None)


def emphasis_measurable(region: Region) -> bool:
    """밑줄·굵기를 픽셀로 가릴 수 있을 만큼 글자가 큰가. 사람이 강조 속성을 고친 영역은 항상 판정 가능으로 본다."""
    if region.get("corrected"):
        return True
    if unmeasured(region):
        return False
    cfg = config.thresholds()["emphasis"]
    height = region.get("visual_features", {}).get("font_height_px")
    if height is None:
        return True   # 계측값이 없는 영역(잰 적 없음)
    width = region["bbox"][2] - region["bbox"][0]
    return height >= cfg["reliable_min_font_px"] or width >= height * cfg["reliable_min_width_ratio"]


def _check_small_text(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    limit = config.thresholds()["readability"]["small_text_ratio_max"]
    small = [(label, regions) for label, regions in important_regions(view) if all(0 < region.get("visual_features", {}).get("font_scale_ratio", 1.0) < limit for region in regions)]
    if not small:
        return []
    return [_issue(check["status"], "중요한 내용이 본문보다 작은 글씨로 표시되어 있습니다: " + ", ".join(label for label, _ in small) + ". 중요한 내용을 본문보다 작지 않은 글씨로 표시할 것을 권고합니다.", [region for _, regions in small for region in regions])]


def consent_input_of(view: BlockView) -> ConsentInput:
    """이 동의에 쓰는 사용자 입력. 동의 수단을 보지 않는 블록(안내문, 안내문 전환 대상)에는 쓰지 않는다. 전체 동의·이용약관·광고 메시지는 규칙 적용 대상이 아니다."""
    if view.type not in ("B", "C") or context_of(view)["consent_means_exempt"]:
        return NO_INPUT
    return _eval_context().consent_inputs.get(view.id, NO_INPUT)


def _shown_state(view: BlockView, control: Region) -> str:
    """이 컨트롤의 상태를 어떤 캡처의 것으로 보는가(CAPTURE_STATES). '화면에 보이는 그대로'라고 입력한 장은 최초 진입 화면이다."""
    given = consent_input_of(view)
    if control["page_index"] in given.shown_pages:
        return "initial"
    return "unknown" if given.own else capture_state_of(control)


def capture_state_of(region: Region) -> str:
    """컨트롤이 있는 캡처(page_index)의 capture_state. 표시가 없거나 알 수 없는 값이면 unknown."""
    state = _capture_state(region["page_index"])
    return state if state in CAPTURE_STATES else "unknown"


def _option_kind(control: Region, view: BlockView) -> str | None:
    """컨트롤이 가리키는 선택지: 'agree'(동의함·예) | 'decline'(동의하지 않음·아니오) | None(선택지 글자가 아님).

    글자는 같은 줄에서 오른쪽으로 다음 컨트롤 앞까지다(글자가 모두 컨트롤들의 왼쪽에 있으면 왼쪽으로 앞 컨트롤 뒤까지, _row_units 와 같은 방법).
    그 안에서 컨트롤에 가장 가까운 선택지 낱말 하나만 본다 — 옆 라디오를 OCR 이 'O' 로 읽으면 다음 선택지까지 이어져 있다('동의 O 미동의').
    글자로 읽힌 표시(glyph·glyph_choice)는 이미 동의 선택 상태로 적혀 있어 보지 않는다."""
    if control["visual_features"].get("control_type") in ("glyph", "glyph_choice"):
        return None
    left, _, right, _ = control["bbox"]
    row = [other["bbox"] for other in view.controls if other is not control and other["vy1"] < control["vy2"] and other["vy2"] > control["vy1"]]
    chars = _placed_chars([text for text in view.texts if text is not control and text["vy1"] < (control["vy1"] + control["vy2"]) / 2 < text["vy2"]])
    first, last = min([left, *(box[0] for box in row)]), max([right, *(box[2] for box in row)])
    on_left = any(x < first for _, x in chars) and not any(x > last for _, x in chars)
    low, high = (max((box[2] for box in row if box[2] <= left), default=float("-inf")), left) if on_left else (right, min((box[0] for box in row if box[0] >= right), default=float("inf")))
    found = list(marker("choice_option").finditer("".join(char for char, x in chars if low < x < high)))
    if not found:
        return None
    return "decline" if marker("choice_negative").match(found[-1 if on_left else 0].group(0)) else "agree"


def _consent_choices(view: BlockView) -> tuple[list[tuple[list[Region], bool | None]], list[list[Region]]]:
    """이 블록의 (동의 선택 상태가 정해진 컨트롤 묶음과 그 상태, 어느 쪽이 선택됐는지 알 수 없는 선택지 쌍)(DECLINE-OPTION, 2026-12-24 사용자 지시).

    '동의하지 않음' 같은 부정 선택지는 선택돼 있어도 동의가 선택된 것이 아니다. 이웃한 긍정 선택지와 한 쌍으로 보고, 둘 중 하나만 선택됐거나
    둘 다 선택되지 않았을 때만 상태를 정한다. 짝이 보이지 않는 부정 선택지는 선택돼 있을 때만 '동의 선택 안 됨'이다.
    세로로 놓인 선택지는 줄마다 다른 블록으로 갈릴 수 있어 짝은 화면 전체에서 찾고, 쌍의 상태는 긍정 선택지가 있는 블록에서 판정한다."""
    owner = {id(control): other for other in (view, *_screen_views()) if other is view or not (other.is_master or other.merged_into) for control in other.controls}
    controls = sorted({id(control): control for other in owner.values() for control in other.controls}.values(), key=lambda item: (item["vy1"] + item["vy2"], item["bbox"][0]))
    rows: list[list[Region]] = []
    for control in controls:   # 한 줄의 컨트롤은 높이가 몇 px 어긋나도 왼쪽부터 센다
        if rows and control["vy1"] < (rows[-1][0]["vy1"] + rows[-1][0]["vy2"]) / 2 < control["vy2"]:
            rows[-1].append(control)
        else:
            rows.append([control])
    controls = [control for row in rows for control in sorted(row, key=lambda item: item["bbox"][0])]
    kinds = [_option_kind(control, owner[id(control)]) for control in controls]
    state = [control["visual_features"].get("checked") for control in controls]

    def pairs(index: int, other: int) -> bool:
        """이웃한 긍정 선택지인가: 같은 줄이거나 컨트롤 높이의 두 배 안에서 이어진 줄."""
        if not 0 <= other < len(controls) or other in used or kinds[other] != "agree":
            return False
        upper, lower = controls[min(index, other)], controls[max(index, other)]
        return lower["vy1"] - upper["vy2"] <= 2 * (upper["vy2"] - upper["vy1"])

    settled, unclear, used = [], [], set()
    for index, kind in enumerate(kinds):
        if kind != "decline":
            continue
        mate = next((other for other in (index - 1, index + 1) if pairs(index, other)), None)
        used |= {index} if mate is None else {index, mate}
        here = owner[id(controls[index])] is view
        if mate is None:
            if here:
                (settled.append(([controls[index]], False)) if state[index] is True else unclear.append([controls[index]]))
        elif owner[id(controls[mate])] is not view:
            settled += [([controls[index]], False)] if here else []
        elif None in (state[index], state[mate]) or (state[index] and state[mate]):
            unclear.append([controls[mate], controls[index]])
        else:
            settled.append(([controls[mate]], True) if state[mate] else ([controls[mate], controls[index]], False))
    settled += [([control], state[index]) for index, control in enumerate(controls) if index not in used and owner[id(control)] is view]
    return settled, unclear


def _check_checkbox(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """컨트롤별로 (체크 상태 × 캡처 상태) 칸을 골라, 같은 칸의 컨트롤을 한 issue 로 묶는다. 블록 상태는 evaluate 가 가장 나쁜 것으로 정한다."""
    issues = []
    given = consent_input_of(view)
    if given.control == "present" and given.initial in ("on", "off"):
        where = list(view.controls) or ([view.header] if view.header else [])
        status = "violation" if given.initial == "on" else "conforming"
        return [_issue(status, CONSENT_INPUT_REASONS[given.initial], where, code=f"input_{given.initial}")]
    settled, unclear = _consent_choices(view)
    chosen = {id(control): value for group, value in settled for control in group}
    judged = [control for control in view.controls if id(control) in chosen]
    for state in CAPTURE_STATES:
        cells = check.get("by_capture_state", {}).get(state, {})
        for key, value in (("checked", True), ("unchecked", False)):
            cell = cells.get(key)
            controls = [control for control in judged if chosen[id(control)] is value and _shown_state(view, control) == state]
            if cell and controls:
                issues.append(_issue(cell["status"], cell["reason"], controls, cell.get("question"), evidence_required=as_list(cell.get("evidence_required"))))
    if unclear:
        issues.append(_issue(check["unknown_status"], check["unclear_choice_reason"], [control for group in unclear for control in group]))
    unknown = [control for control in judged if chosen[id(control)] is None]
    # 글자로 그린 선택지 쌍('예 / 아니오')은 선택 상태를 글자로 알 수 없다(2026-11-19 사용자 결정). 픽셀 판정불가와 사유를 나눈다.
    glyph = [control for control in unknown if control["visual_features"].get("control_type") == "glyph_choice"]
    pixel = [control for control in unknown if not any(control is item for item in glyph)]
    if pixel:
        issues.append(_issue(check["unknown_status"], check["unknown_reason"], pixel))
    if glyph:
        issues.append(_issue(check["unknown_status"], check.get("glyph_choice_reason", check["unknown_reason"]), glyph))
    return issues


def _has_consent_means(view: BlockView) -> bool:
    from app.services.textnorm import marker

    return bool(view.controls) or any(marker("agree_statement").search(text) for _, text in view.lines) or bool(marker("consent_word").search(compact(view.header_text)))


def button_kinds(view: BlockView) -> list[tuple[Region, str]]:
    """블록의 버튼 줄과 성격: 'dismiss'(보던 화면만 닫음 — 확인·닫기·×) 또는 'action'(처리를 실행 — 등록·신청 등).
    버튼 줄은 case_router.is_button_line(블록 맨 아래 짧은 줄), 그리고 줄 전체가 보기 종료 버튼 글자인 줄(위쪽 닫기 '×' 등)이다. 고지 표의 칸은 버튼이 아니다."""
    from app.services.case_router import is_button_line

    dismiss = re.compile(config.patterns()["buttons"]["dismiss"])
    out = []
    for region, text in view.lines:
        if region is view.header or region["id"] in view.table_cells:
            continue
        if dismiss.fullmatch(text):
            out.append((region, "dismiss"))
        elif is_button_line(view, region):
            out.append((region, "action"))
    return out


def _check_consent_control(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    if not _has_consent_means(view):
        return []
    basis = check.get("legal_basis")
    if basis:
        # 개인정보 보호법 외 법률명 + 조항이 법적 근거 칸·'근거' 라벨 줄에 있으면 위반 대신 확인필요 + 질의(외부 감사 S3-07 절충안).
        # 다른 줄(목적 줄 괄호 등)의 법률명은 처리 근거가 아니다(재감사 R-15, 2026-12-08 결정 ⑤). '관계 법령에 따라'·보호법 조항만이면 위반 그대로
        pattern = phrase("other_law_article")
        slot = view.slots.get("legal_basis") or {}
        field = {region["id"] for region in _slot_regions(view, "legal_basis")} if slot.get("layout") != "sentence" else set()
        lines = [(region, text) for region, text in view.lines if region["id"] in field or phrase("legal_basis_line").search(text)]
        laws, named = [], ""
        for region, text in lines:
            for match in pattern.finditer(text):
                if not phrase("same_law").search(match.group(1)):
                    named = match.group(1)
                # '같은 법 시행령'은 앞에 적은 법률의 시행령이다(SAME-LAW-DECREE, 2026-12-24). 앞에 적은 법률이 없으면 다른 법률 근거로 세지 않는다
                if named and not named.endswith("개인정보보호법"):
                    laws.append((region, match.group(0)))
        if laws:
            return [_issue(basis["status"], basis["reason"].format(law=", ".join(dict.fromkeys(law for _, law in laws))), [region for region, _ in laws], basis.get("question"))]
    masked = check.get("masked_document")
    if masked:
        # 뒷자리를 가린 증명서뿐이면 확인필요(MASKED-RRN-DOCUMENT, 2026-12-23 결정 Q1). 가리지 않은 주민등록번호가 하나라도 있으면 위반 그대로
        numbers = [re.compile(pattern) for pattern in config.patterns()["areas"]["rrn"]["patterns"]]
        regions = view.area_regions.get("rrn", [])
        if regions and not any(_outside_masked(view, region, pattern) for region in regions for pattern in numbers):
            return [_issue(masked["status"], masked["reason"], regions, masked["question"], code="masked_rrn_document")]
    return [_issue(check["status"], check["reason"], [*view.area_regions.get("rrn", []), *view.controls])]


def agree_button(view: BlockView) -> Region | None:
    """'[동의]' 라벨 버튼(AGREE-BUTTON, 2026-12-21 사용자 결정 A3 ①, 통합 안내서 121쪽): 라벨 전체가 동의 버튼 글자(fragments.agree_button)이고, 같은 줄과 아래에는
    버튼(보기 종료·동의)만 있으며, 바로 윗줄과 줄 높이보다 많이 떨어진 줄. 줄바꿈으로 홀로 남은 '동의' 낱말은 윗줄에 붙어 있어 버튼이 아니다."""
    agree, dismiss = re.compile(config.patterns()["fragments"]["agree_button"]), re.compile(config.patterns()["buttons"]["dismiss"])

    def is_button(region: Region, text: str) -> bool:
        return bool(agree.fullmatch(text) or dismiss.fullmatch(text)) and region["id"] not in view.table_cells

    body = [region for region, text in view.lines if not is_button(region, text)]
    for region, text in view.lines:
        if region is view.header or not agree.fullmatch(text) or region["id"] in view.table_cells:
            continue
        height = region["vy2"] - region["vy1"]
        if body and all(region["vy1"] - other["vy2"] > height for other in body):
            return region
    return None


def _agree_button_shared(view: BlockView) -> bool:
    """이 동의(컨트롤 없음)가 같은 화면의 컨트롤 없는 다른 동의와 [동의] 버튼을 함께 쓰는가. 어느 동의의 버튼인지 알 수 없다(2026-12-22 사용자 확정)."""
    bare = [other for other in _screen_views() if other.type in ("B", "C") and not (other.is_master or other.skip_reason or other.controls)]
    return len(bare) >= 2 and any(other is view for other in bare) and any(agree_button(other) is not None for other in bare)


def _own_agree_button(view: BlockView) -> bool:
    """이 동의만의 [동의] 버튼이 있는가."""
    return agree_button(view) is not None and not _agree_button_shared(view)


CONSENT_INPUT_REASONS = {
    "present": "명시적인 동의 수단(체크박스)이 있습니다(사용자 입력).",
    "absent": "동의를 받으면서 정보주체가 동의 여부를 직접 표시할 수단(체크박스)을 두지 않았습니다(사용자 입력). 동의 여부를 명확하게 표시할 수 있는 수단(처음에 선택되지 않은 체크박스 등)을 둘 것을 권고합니다(시행령 제17조제1항제4호).",
    "third_party": "제3자 제공은 계약 이행 예외가 없어 정보주체의 동의가 필요합니다(법 제17조제1항).",
    "mismatch": "동의 체크박스가 없다고 입력되어 있으나 화면에서 체크박스로 보이는 것을 찾았습니다. 입력과 화면이 다릅니다. 이 동의의 체크박스가 맞는지 확인하세요.",
    "on": "동의 체크박스가 처음부터 선택되어 있습니다(사용자 입력). 동의 체크박스는 처음에 선택되지 않은 상태로 둘 것을 권고합니다.",
    "off": "동의 체크박스가 처음에 선택되어 있지 않습니다(사용자 입력).",
}


def _consent_control_given(view: BlockView) -> list[dict[str, Any]] | None:
    """동의 체크박스가 있는지 사용자가 입력했을 때의 결과(CONSENT-INPUT). None 이면 입력으로 정하지 않고 화면에서 본다.
    '없음'이어도 글자 선택지('예 / 아니오')와 [동의] 버튼은 동의 수단이고, 동의 간주 문구는 그 점검이 판정한다."""
    given = consent_input_of(view)
    if given.control == "present":
        return []
    if given.control != "absent":
        return None
    seen = [control for control in view.controls if control["visual_features"].get("control_type") != "glyph_choice"]
    if seen:
        return [_issue("needs_review", CONSENT_INPUT_REASONS["mismatch"], seen, code="input_mismatch")]
    if view.controls or _own_agree_button(view) or _agree_button_shared(view) or _find_restriction(view, "deemed_consent"):
        return None
    reason = " ".join([CONSENT_INPUT_REASONS["absent"], *([CONSENT_INPUT_REASONS["third_party"]] if context_of(view)["third_party"] else [])])
    return [{**_issue("deficient", reason, [view.header] if view.header else [], code="input_absent"), "type_independent": True, "given": True}]


def _check_no_control(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    given = _consent_control_given(view)
    if given is not None:
        return given
    if view.controls or _blocked(view, check) or _own_agree_button(view):
        return []
    if _agree_button_shared(view):
        shared = config.patterns()["agree_button_shared"]
        return [_issue(shared["status"], shared["reason"], [view.header] if view.header else [], shared["question"], code="agree_button_shared")]
    dismiss = check.get("dismiss_only")
    if dismiss:
        # 버튼 성격(2026-11-23 결정 4): 화면만 닫는 버튼(보기 종료)만 있는 상세 팝업이면 동의 수단이 앞 화면에 있을 수 있다.
        buttons = button_kinds(view)
        if buttons and all(kind == "dismiss" for _, kind in buttons):
            return [_issue(dismiss["status"], dismiss["reason"], [region for region, _ in buttons], dismiss.get("question"), searched="block")]
        unseen = check.get("no_button")
        # 버튼도 간주 문구도 없고 제목이 '…안내'(동의를 안내로만 처리)가 아니면 동의 수단이 앞 화면이나 캡처 밖에 있을 수 있다(결정 4 보완).
        if unseen and not buttons and not re.search(config.patterns()["markers"]["notice_title_end"], compact(view.header_text)):
            return [_issue(unseen["status"], unseen["reason"], [view.header] if view.header else [], unseen.get("question"), missing=True, cause="no_control")]   # 동의 수단은 목록 줄에서도 본다
    reason = check.get("reason", "동의 여부를 표시하는 수단(체크박스 등)을 화면에서 찾지 못했습니다.")
    variants = check.get("reasons") or {}
    if variants:
        # 실제로 해당하는 경우 하나만 적는다(실사용 점검 의견 20): 동작 버튼만 있음 / 제목이 '…안내'라 안내로만 처리
        actions = [region for region, kind in button_kinds(view) if kind == "action"]
        if actions and "button" in variants:
            reason = variants["button"].format(quote=", ".join(f"'{normalize(region['text'])}'" for region in actions))
        elif "notice" in variants and re.search(config.patterns()["markers"]["notice_title_end"], compact(view.header_text)):
            reason = variants["notice"]
    return [_issue(check["status"], reason, [view.header] if view.header else [], check.get("question"), searched="block")]


def _placed_chars(texts: Sequence[Region]) -> list[tuple[str, float]]:
    """한 줄 글자들의 (글자, 가운데 x). x 순서."""
    chars: list[tuple[str, float]] = []
    for text in texts:
        value = unicodedata.normalize("NFC", text["text"] or "")   # 공백을 줄이지 않은 원문으로 글자 위치를 잡는다(normalize 는 연속 공백을 한 칸으로 줄임)
        if value:
            width = (text["bbox"][2] - text["bbox"][0]) / len(value)
            chars.extend((normalize(char), text["bbox"][0] + width * (index + 0.5)) for index, char in enumerate(value) if not char.isspace() and normalize(char))
    return sorted(chars, key=lambda item: item[1])


def _row_units(row: list[Region], texts: Sequence[Region]) -> list[str]:
    """한 줄의 컨트롤을 동의 단위로 나누고 단위마다 라벨(압축 텍스트)을 돌려준다(재감사 R-03·R-04·NEW-02, CONSENT-COVER).

    - 컨트롤이 하나면 그 줄 글자 전체가 라벨이다.
    - 반대 선택지 쌍(markers.choice_pair)은 x 순서로 이웃한 두 컨트롤만 묶는다. 쌍이 줄의 컨트롤을 모두 차지하면 x 순서로 둘씩,
      아니면 선택지 글자(긍정어·부정어) 위치에 가장 가까운 이웃 두 컨트롤을 고른다.
    - 라벨은 컨트롤별 글자 구간이다: 낱개 컨트롤은 자기 오른쪽 글자(다음 컨트롤 앞까지, 글자가 모두 컨트롤 왼쪽에 있으면 왼쪽 구간),
      쌍은 선택지 글자를 뺀 쌍 앞의 주제 글(앞 단위 뒤부터). 글자 x 는 OCR 상자 폭을 글자 수로 나눠 잡는다.
    """
    controls = sorted(row, key=lambda item: ((item["bbox"][0] + item["bbox"][2]) / 2, item["vy1"]))
    if len(controls) == 1:
        return [compact("".join(text["text"] for text in sorted(texts, key=lambda text: text["bbox"][0])))]
    centres = [(item["bbox"][0] + item["bbox"][2]) / 2 for item in controls]
    chars = _placed_chars(texts)
    joined = "".join(char for char, _ in chars)
    tail, negative = marker("choice_pair_tail"), marker("choice_negative")
    matches = []
    for found in marker("choice_pair").finditer(joined):
        stop = found.end() + (len(tail.match(joined, found.end()).group(0)) if tail.match(joined, found.end()) else 0)
        neg = negative.search(joined, found.start() + 1, found.end())
        matches.append((found.start(), stop, neg.start() if neg else found.start() + 1))
    pairs: list[tuple[int, tuple[int, int, int]]] = []
    if matches and 2 * len(matches) == len(controls):
        pairs = [(2 * index, found) for index, found in enumerate(matches)]
    else:
        used: set[int] = set()
        for found in matches:
            free = [index for index in range(len(controls) - 1) if index not in used and index + 1 not in used]
            if not free:
                break
            first = min(free, key=lambda index: (abs(centres[index] - chars[found[0]][1]) + abs(centres[index + 1] - chars[found[2]][1]), index))
            used |= {first, first + 1}
            pairs.append((first, found))
    choice = {position for _, (begin, stop, _) in pairs for position in range(begin, stop)}
    paired = {index for first, _ in pairs for index in (first, first + 1)}
    singles = [index for index in range(len(controls)) if index not in paired]
    free_chars = [position for position in range(len(chars)) if position not in choice]
    left_side = any(chars[p][1] < centres[0] for p in free_chars) and not any(chars[p][1] >= centres[-1] for p in free_chars)
    owner: dict[int, int] = {}
    for index in singles:
        if left_side:
            low, high = (centres[index - 1] if index else float("-inf")), centres[index]
            owner.update({p: index for p in free_chars if low < chars[p][1] <= high})
        else:
            low, high = centres[index], (centres[index + 1] if index + 1 < len(controls) else float("inf"))
            owner.update({p: index for p in free_chars if low <= chars[p][1] < high})
    starts = sorted((found[0], first) for first, found in pairs)
    for p in free_chars:
        if p in owner or not starts:
            continue
        following = [first for begin, first in starts if begin > p]
        owner[p] = following[0] if following else starts[-1][1]   # 쌍의 주제 글은 쌍 앞 글자(없으면 마지막 쌍 뒤)
    units = sorted([(centres[first], first) for first, _ in pairs] + [(centres[index], index) for index in singles])
    return [compact("".join(chars[p][0] for p in sorted(p for p, who in owner.items() if who == index))) for _, index in units]


def _consent_units(view: BlockView) -> list[str]:
    """동의 단위와 그 라벨(외부 감사 S2-01·CMN-F09·ENG-F02·ENG-F03 → 재감사 R-01~R-08, 유형 ID CONSENT-UNITS·CONSENT-COVER).

    원리: 같은 줄에서 x 순서로 이웃한 반대 선택지 쌍(동의함/동의하지 않음, 예/아니오, 동의/미동의 — markers.choice_pair)은 동의 수단 1개다.
    그 밖의 컨트롤은 하나씩 센다. 컨트롤마다 대응하는 동의 사항(영역·매체·야간)은 그 컨트롤의 글자 구간 라벨로 확인한다(_row_units).
    컨트롤 개수만으로 '따로 동의받는다'고 보지 않는다.
    """
    rows: list[list[Region]] = []
    for control in sorted(view.controls, key=lambda item: (item["vy1"], item["bbox"][0])):
        middle = (control["vy1"] + control["vy2"]) / 2
        for row in rows:
            if row[0]["vy1"] - 2 <= middle <= row[0]["vy2"] + 2:
                row.append(control)
                break
        else:
            rows.append([control])
    units: list[str] = []
    for row in rows:
        top, bottom = min(item["vy1"] for item in row), max(item["vy2"] for item in row)
        units.extend(_row_units(row, [text for text in view.texts if text["vy1"] < bottom and text["vy2"] > top]))
    return units


def _uncovered(view: BlockView, matters: Sequence[str], hits: Callable[[str], set[str]]) -> list[str]:
    """처리 사항(matters) 중 그 사항만 가리키는 동의 단위가 없는 것(CONSENT-COVER 원리, 재감사 R-01~R-03·NEW-01).

    hits(라벨) = 그 라벨이 가리키는 사항 집합. 가리키는 사항이 하나뿐인 단위만 그 사항을 '따로' 받는다. 사항이 하나 이하이면 묶음이 아니다.
    """
    if len(matters) < 2:
        return []
    covered: set[str] = set()
    for label in _consent_units(view):
        found = hits(label)
        if len(found) == 1:
            covered |= found
    return [matter for matter in matters if matter not in covered]


def _area_hits(label: str) -> set[str]:
    """라벨이 가리키는 처리 영역(ACTIVITY_AREAS + sensitive + 목적 외 이용·제공). 제목과 같은 정리: 마케팅·민감정보 목적의 수집·이용은 그 하나다."""
    rest = _without_out_of_purpose(label)
    found = {name for name in sorted(ACTIVITY_AREAS | {"sensitive"}) if _area_label(name, rest)} | ({"out_of_purpose"} if rest != label else set())
    if found & {"marketing", "sensitive"}:
        found.discard("general")
    return found


def _area_label(name: str, label: str) -> bool:
    return any(re.search(pattern, label) for pattern in config.patterns()["areas"][name]["patterns"])


def _phrase_label(name: str, label: str) -> bool:
    return bool(phrase(name).search(label))


def _transaction_words_only(text: str) -> bool:
    """거래 낱말(주문·배송·재입고 등)이 있고 광고 내용(할인·신상품·혜택 등)은 없는가. 둘이 함께 있으면 광고 수신 표지다(TRANSACTION-NOTICE)."""
    return bool(phrase("ad_reception_exclude").search(text)) and not phrase("ad_promotion").search(text)


def _ad_label(name: str, label: str) -> bool:
    """C5-01 마케팅 활용/광고 수신 라벨. 광고 수신은 블록 판정(received)과 같은 표지 — 넓은 표지 포함(재감사 NEW-03)."""
    if name == "ad_reception":
        return bool(phrase("ad_reception").search(label) or (phrase("ad_reception_broad").search(label) and not _transaction_words_only(label)))
    return _phrase_label(name, label)


def _hits_of(names: Sequence[str], match: Callable[[str, str], bool]) -> Callable[[str], set[str]]:
    return lambda label: {name for name in names if match(name, label)}


def _body_slot_areas(view: BlockView) -> list[tuple[str, list[Region]]]:
    """본문 고지 칸(슬롯)으로 드러난 처리 행위와 그 칸의 영역(외부 감사 S2-02, BUNDLE-BODY-SLOTS).

    제3자 제공은 제공받는 자·제공 목적 칸(블록 맥락 third_party 와 같은 신호), 국외 이전은 이전 국가·이전 방법 칸. 영역 표지가 블록에
    있어야 한다. 본문 문장('제3자에게 제공하지 않습니다')과 '이전받는 자' 칸(OVERSEAS-TRANSFEREE)은 제공 칸이 아니라서 세지 않는다.
    """
    slots = {"third_party": case_router.provision_slots(view), "overseas": [name for name in ("overseas_country", "overseas_method") if name in view.slots]}
    return [(area, [region for name in names for region in _slot_regions(view, name)]) for area, names in slots.items() if area in view.areas and names]


def _check_multi_area(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    issues = [*_bundled_areas(view, check), *_title_sensitive_bundle(view, check)]
    return issues if any(issue.get("sensitive_in_general") for issue in issues) else [*issues, *_special_pair(view, check)]


def _without_out_of_purpose(text: str) -> str:
    """동의 문구에서 목적 외 이용·제공을 가리키는 말('수집·이용 목적 외 이용 및 제3자 제공')을 뺀 글 — 나머지에 다른 처리가 적혀 있는지 본다."""
    return phrase("out_of_purpose_act").sub(" ", text)


def _out_of_purpose_lines(view: BlockView) -> list[Region]:
    """목적 외 이용·제공의 동의를 받는 줄 — 제목과 '…에 동의합니다' 문장(OUT-OF-PURPOSE-BUNDLE, 2026-12-24 사용자 지시 묶음 8-3). 그 사항만 가리키는 동의 단위가
    바로 아래에 따로 있으면 []."""
    if any(_area_hits(label) == {"out_of_purpose"} for label in _units_below(view)):
        return []
    sentence = re.compile(config.patterns()["fragments"]["consent_statement"])
    return [region for region, text in _statement_lines(view) if (region is view.header or sentence.search(text)) and phrase("out_of_purpose_act").search(text)]


def _joint_sensitive(text: str) -> list[str]:
    """동의 문구(압축 텍스트)가 일반 개인정보와 나란히 적은(또는 포함한다고 적은) 민감·고유식별정보 표현, 나란하지 않으면 []."""
    sensitive = config.patterns()["areas"]["sensitive"]
    names = re.compile("|".join(sensitive["patterns"]))
    text = case_router._strip_excluded(text, sensitive.get("exclude", []))
    if not phrase("joint_sensitive").search(names.sub("§", text)):
        return []
    return [match.group(0) for match in names.finditer(text)]


def _title_sensitive_bundle(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """제목이 일반 개인정보와 민감·고유식별정보를 한 동의로 묶은 것(TITLE-SENSITIVE-BUNDLE, 2026-12-24 사용자 지시 묶음 8-2). 민감·고유식별정보만 가리키는
    동의 단위가 따로 있으면 묶음이 아니다. 주민등록번호는 따로 동의받을 수 있는 정보가 아니라 여기서 보지 않는다(A3-02)."""
    found = "".join(_joint_sensitive(case_router.consent_line(view)))
    if not found:
        return []
    types = config.patterns()["areas"]["sensitive"]["info_types"]
    units = "".join(label for label in [*_consent_units(view), *_units_below(view)] if _area_hits(label) == {"sensitive"} and not _joint_sensitive(label))
    kinds = [kind for name, kind in check["title_bundle"]["kinds"].items() if re.search(types[name], found) and not re.search(types[name], units)]
    if not kinds:
        return []
    reason = check["title_bundle"]["reason"].format(names="·".join(kind["label"] for kind in kinds), cite=", ".join(kind["cite"] for kind in kinds))
    return [_issue(check["status"], reason, [view.header] if view.header else [])]


def _special_pair(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """민감정보와 고유식별정보를 한 동의로 받는 것(SPECIAL-PAIR-BUNDLE, 2026-12-24 사용자 결정, 법 제22조제1항제5호·제6호). 제목에 두 가지가 모두 있거나 항목 칸에 두 가지가
    모두 있고, 그 하나만 가리키는 동의 단위가 없는 것이 있을 때. 다른 동의를 거친 뒤 입력한다고 적은 정보, 받지 않는다고 적은 정보와 주민등록번호는 세지 않는다."""
    pair = check.get("special_pair")
    if not pair:
        return []
    sensitive = config.patterns()["areas"]["sensitive"]
    types = sensitive["info_types"]
    ids = {region["id"] for region in _slot_regions(view, "items")}
    items = [(region, case_router._strip_excluded(text, sensitive.get("exclude", []))) for region, text in without_other_consent(without_denied(view.lines, "sensitive", view.wrapped_cells)) if region["id"] in ids and region is not view.header]
    title = case_router._strip_excluded(case_router.consent_line(view), sensitive.get("exclude", []))
    in_title = all(re.search(pattern, title) for pattern in types.values())
    in_items = all(any(re.search(pattern, text) for _, text in items) for pattern in types.values())
    if not (in_title or in_items):
        return []
    units = [{name for name, pattern in types.items() if re.search(pattern, label)} for label in [*_consent_units(view), *_units_below(view), *_units_above(view)]]
    if all({name} in units for name in types):
        return []
    evidence = [view.header] if in_title and view.header else []
    evidence += [region for region, text in items if in_items and any(re.search(pattern, text) for pattern in types.values())]
    return [_issue(check["status"], pair["reason"], evidence)]


def _units_above(view: BlockView) -> list[str]:
    """바로 위에 이어진, 고지 칸 없이 동의 수단만 있는 블록들의 동의 단위 — 체크박스를 먼저 늘어놓고 고지 칸을 맨 아래에 한 번 적은 화면에서는 이 고지에 대한 동의다."""
    labels: list[str] = []
    for other in sorted((item for item in _screen_views() if item.index < view.index and not item.merged_into), key=lambda item: -item.index):
        if not other.controls or case_router.notice_fields(other.slots):
            break
        labels.extend(_consent_units(other))
    return labels


def _units_below(view: BlockView) -> list[str]:
    """동의 수단이 없는 블록 바로 아래에 이어진, 고지 칸 없이 동의 수단만 있는 블록들의 동의 단위 — 위 고지에 대한 동의를 항목별로 나눠 받는 줄이다."""
    labels: list[str] = []
    if not view.controls:
        for other in sorted((item for item in _screen_views() if item.index > view.index), key=lambda item: item.index):
            if not other.controls or case_router.notice_fields(other.slots):
                break
            labels.extend(_consent_units(other))
    return labels


def _bundled_areas(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    names = {"general": "수집·이용", "third_party": "제3자 제공", "overseas": "국외 이전", "marketing": "마케팅·광고", "out_of_purpose": "목적 외 이용·제공"}
    in_title = [name for name in view.header_areas if name in ACTIVITY_AREAS and (name not in ("general", "third_party") or _area_label(name, _without_out_of_purpose(compact(view.header_text))))]
    outside = _out_of_purpose_lines(view) if in_title != ["marketing"] else []   # '홍보를 위한 목적 외 이용'의 홍보는 그 다른 목적이다
    in_title += ["out_of_purpose"] if outside else []
    if "marketing" in in_title and "general" in in_title:
        in_title.remove("general")  # '혜택정보 발송을 위한 수집·이용'은 마케팅 목적의 수집·이용 하나다
    # 본문 고지 칸으로 드러난 처리 행위(외부 감사 S2-02, BUNDLE-BODY-SLOTS): 제목에 없어도 제공·국외 이전 칸이 있으면 따로 동의받을 사항이다.
    in_body = [(name, regions) for name, regions in _body_slot_areas(view) if name not in in_title and not (outside and name == "third_party")]   # 목적 외 제공의 제공받는 자(제18조제3항제1호)
    # 처리 사항마다 그 사항만 가리키는 동의 단위가 있어야 따로 동의받는 것이다(재감사 R-01·NEW-01, CONSENT-COVER). 다른 단위가 있다고 묶음이 사라지지 않는다.
    uncovered = _uncovered(view, [*in_title, *(name for name, _ in in_body)], _area_hits)
    if uncovered:
        matters = [names[name] for name in in_title] + [f"{names[name]}(본문 칸)" for name, _ in in_body]
        evidence = [view.header] + [region for regions in ([outside] + [regions for _, regions in in_body]) for region in regions if region is not view.header]
        cite = f" (근거: {check['out_of_purpose_cite']})" if "out_of_purpose" in uncovered else ""
        if len(uncovered) < len(matters):
            left = ", ".join(names[name] for name in uncovered)
            return [_issue(check["status"], f"별도로 동의받아야 하는 사항({', '.join(matters)}) 중 {left}은(는) 그 사항만 가리키는 동의 수단이 없어 다른 사항과 하나의 동의로 묶여 있습니다. 각 사항을 구분해 따로 동의받을 것을 권고합니다." + cite, evidence)]
        return [_issue(check["status"], "별도로 동의받아야 하는 사항이 하나의 동의로 묶여 있습니다: " + ", ".join(matters) + ". 각 사항을 구분해 따로 동의받을 것을 권고합니다." + cite, evidence)]
    sensitive_regions = _unmasked_sensitive(view)
    units = _consent_units(view)
    if len(units) >= 2 and any(_area_hits(label) == {"sensitive"} for label in units):
        sensitive_regions = []   # 민감정보만 가리키는 동의 단위가 따로 있다(재감사 R-05 반례)
    if sensitive_regions and "sensitive" not in view.header_areas and "general" in view.header_areas:
        separate = [other for other in _screen_views() if other is not view and "sensitive" in other.header_areas and not other.is_master]
        if separate:
            # 검수 기준: 별도 동의가 따로 있어도 일반 동의 항목에 같은 고유식별정보가 들어 있으면 취약하다.
            types = config.patterns()["areas"]["sensitive"]["info_types"]
            joined = "".join(compact(region["text"]) for region in sensitive_regions)
            cites = [text for name, text in (("sensitive", "법 제23조제1항제1호"), ("unique_id", "법 제24조제1항제1호")) if re.search(types[name], joined)]
            cite = f" (근거: {', '.join(cites)})" if cites else ""   # 주민등록번호만이면 확정 근거가 없어 붙이지 않는다(2차 의견 20)
            return [{**_issue(check["status"], f"같은 화면에 민감정보·고유식별정보 별도 동의(블록 {separate[0].index + 1})가 있으나 일반 수집·이용 항목에도 같은 정보가 들어 있습니다. 고유식별정보·민감정보는 일반 항목에서 빼고 별도로 분리해 동의받거나 안내해야 합니다.{cite}", sensitive_regions), "sensitive_in_general": True}]
        return [{**_issue(check["status"], "민감정보·고유식별정보 항목이 일반 개인정보 수집·이용 동의 안에 포함되어 별도 동의로 구분되지 않습니다. 민감정보·고유식별정보는 일반 항목에서 빼고 별도로 동의받거나 안내할 것을 권고합니다.", sensitive_regions), "sensitive_in_general": True}]
    return []


def _check_terms_bundle(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """이용약관과 개인정보 처리(방침)를 한 줄로 묶은 동의(TERMS-PRIVACY-BUNDLE, 2026-12-23 사용자 결정 Q6). 개인정보 처리만 가리키는 동의 단위가
    블록에 따로 있으면 묶음이 아니다."""
    text = case_router.consent_line(view)
    if not marker("terms").search(text) or not case_router.privacy_matters(text):
        return []
    if any(case_router.privacy_matters(label) and not marker("terms").search(label) for label in _consent_units(view)):
        return []
    regions = [view.header] if view.header else []
    bundle = _issue(check["status"], check["reason"], regions, check["question"])
    marketing = check["marketing"]
    found = _bundled_marketing_words(view, text, marketing["patterns"])
    if not found or any(issue["status"] == marketing["status"] and not issue.get("note") for issue in [*_same_rule(view, "CMN-05-03", "mandatory_marketing"), *_same_rule(view, "CMN-05-03", "optional_marketing")]):
        return [bundle]   # 광고가 없거나, 같은 규칙의 다른 점검(필수·선택 동의 목적 칸의 마케팅)이 이미 미흡으로 지적함
    judged = [rule_id for rule_id, kind in marketing["judged_by"].items() if any(issue["status"] in ("violation", "deficient") for issue in _same_rule(view, rule_id, kind))]
    if judged:
        return [bundle, _note(marketing["note"].format(found=found, rules="·".join(judged)))]
    return [_issue(marketing["status"], marketing["reason"].format(found=found), regions, check["question"])]


def _bundled_marketing_words(view: BlockView, line: str, patterns: Sequence[str]) -> str:
    """동의 줄·제목이나 목적 칸에 적힌 홍보·판매 권유(광고) 표현(원문), 없으면 ''(TERMS-AD-BUNDLE). 맞춤형 추천은 마케팅으로 단정하지 않으므로 지운 뒤 본다.
    동의 줄의 광고 수신 표지는 C5-01 과 같은 것(_ad_label)을 쓴다."""
    purposes = [slot["value"] for name in ("purpose", "provision_purpose") for _, slot in _table_slots(view, name)]
    for original, packed in [(view.header_text, line), *((value, _promoted(value)) for value in purposes)]:
        rest = phrase("personalized_recommendation").sub(" ", packed)
        hit = next((match.group(0) for name in patterns for match in [phrase(name).search(rest)] if match), None)
        if hit is None and packed is line and _ad_label("ad_reception", rest):
            hit = next(match.group(0) for name in ("ad_reception", "ad_reception_broad") for match in [phrase(name).search(rest)] if match)
        if hit is not None:
            return original_of(original, hit)
    return ""


def _same_rule(view: BlockView, rule_id: str, kind: str) -> list[dict[str, Any]]:
    """같은 블록에서 규칙 rule_id 의 점검 kind 가 최종으로 내는 결과(목록 항목·낮은 신뢰도·유형 미상으로 낮춘 뒤). 그 규칙을 이 블록에서 평가하지 않으면 빈 목록."""
    parent = _rule_parent(rule_id)
    if parent in {case["case_id"] for case in config.catalog()["cases"]} and parent not in view.case_ids:
        return []
    checks = [check for check in config.patterns()["rule_checks"][rule_id]["checks"] if check["type"] == kind and (not check.get("types") or view.type in check["types"])]
    return [_settled(view, rule_id, issue) for check in checks for issue in CHECKS[kind](view, check)]


def _outside_masked(view: BlockView, region: Region, pattern: re.Pattern[str]) -> bool:
    """영역에서 pattern 이 걸린 곳 중 뒷자리를 가린 주민등록번호 증명서 항목(phrases.masked_rrn_document) 밖에 있는 것이 있는가(2026-11-23 결정 6).

    표 칸은 열 순서로 이어진 슬롯 값에서, 아니면 블록 줄 순서로 이어 붙인 글에서 항목 범위를 찾는다(칸 안 줄바꿈 '…주민등록번호 뒷자리' / '마스킹)').
    """
    text = compact(region["text"])
    hits = [match.span() for match in pattern.finditer(text)]
    if not hits:
        return False
    masked = phrase("masked_rrn_document")
    contexts = [compact(slot.get("value", "")) for _, slot in sorted(view.slots.items()) if region["id"] in slot.get("region_ids", [])]
    contexts.append(compact("".join(line for _, line in view.lines)))
    for context in contexts:
        at = context.find(text)
        if at < 0:
            continue
        spans = [match.span() for match in masked.finditer(context)]
        return any(not any(begin <= at + start and at + finish <= end for begin, end in spans) for start, finish in hits)
    return True


def _unmasked_sensitive(view: BlockView) -> list[Region]:
    """민감·고유식별 영역으로 잡힌 줄 중 뒷자리를 가린 주민등록번호 증명서 항목 밖에서도 걸리는 줄(2026-11-23 결정 6)."""
    regions = view.area_regions.get("sensitive", []) if "sensitive" in view.areas else []
    patterns = [re.compile(pattern) for pattern in config.patterns()["areas"]["sensitive"]["patterns"]]
    return [region for region in regions if any(_outside_masked(view, region, pattern) for pattern in patterns)]


def _check_mandatory_type(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    if view.type != "B" or (view.type_source == "assumed" and not check.get("allow_assumed")):
        return []
    if check.get("transaction") and transaction_notice_only(view):
        return [_transaction_issue(view, check)]
    # 목록 항목이면 목적이 상세 화면에 있어 이 화면에서 볼 것이 없다
    return [_issue(check["status"], check["reason"], [view.header] if view.header else [], cause=_detail_cause(view) if context_of(view)["list_item"] else None)]


def _distinct_matters(view: BlockView) -> int:
    """서로 다른 동의 사항을 가리키는 단위 수(재감사 R-06, 2026-12-08 결정 ④).

    라벨이 가리키는 동의 사항 = 영역·정보 유형·'[필수]/[선택]'. 같은 사항을 가리키는 단위, 사항을 가리키지 않는 단위('위 내용에 동의합니다')는
    각각 하나로 센다. 세로 배치 쌍(다른 줄의 '동의함'·'동의하지 않음', 2026-11-19 보류)은 바꾸지 않는다 — 부정 선택지 라벨은 따로 센다.
    """
    types = config.patterns()["areas"]["sensitive"]["info_types"]
    keys: set[tuple[str, ...]] = set()
    negatives = 0
    for label in _consent_units(view):
        if marker("choice_negative").fullmatch(label):
            negatives += 1
            continue
        tag = re.search(r"필수|선택", label)
        keys.add(tuple(sorted(_area_hits(label))) + tuple(sorted(name for name, pattern in types.items() if re.search(pattern, label))) + ((tag.group(0),) if tag else ()))
    return len(keys) + negatives


def _check_both(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    hits = [view.find(phrase(name)) for name in check["patterns"]]
    if all(hits) and _distinct_matters(view) <= 1:   # 같은 줄 반대 선택지 쌍·동의 사항을 가리키지 않는 단위는 동의 하나(CONSENT-UNITS, 재감사 R-06)
        return [_issue(check["status"], check["reason"], [region for group in hits for region in group])]
    return []


def _check_item_choice(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """한 동의 안의 [필수]·[선택] 항목 섞임(ITEM-CHOICE-MIXED, 2026-12-21 사용자 결정 A3 ④, 법 제22조제1항·제5항 취지).
    항목 줄(항목 칸 값, '수집 항목: …' 줄, 표 칸·목록의 항목 표지)에 두 표지가 다 있고 선택 항목만 가리키는 동의 단위가 없으면 미흡이다."""
    from app.services.layout_cluster import item_marker_regions
    from app.services.slot_detector import _split_inline, slot_names

    beside = {region["id"] for region in view.texts for control in view.controls if region["vy1"] < control["vy2"] and region["vy2"] > control["vy1"]}
    marked = item_marker_regions(view.texts)
    ids = {region["id"] for region in view.texts if id(region) in marked} | {region["id"] for region in _slot_value_regions(view, "items")}
    for region in view.texts:
        inline = _split_inline(region["text"])
        if inline and "items" in slot_names(inline[0]):
            ids.add(region["id"])
    lines = [(region, text) for region, text in view.lines if region["id"] in ids and region["id"] not in beside and region is not view.header]
    tag = re.compile(r"[\[(<](필수|선택)[\])>]")
    tagged = [(region, set(tag.findall(text))) for region, text in lines]
    if {name for _, names in tagged for name in names} != {"필수", "선택"}:
        return []
    units = _consent_units(view)
    if (len(units) >= 2 and any("선택" in label for label in units)) or view.find(phrase("optional_items_blank")):
        return []
    regions = [region for region, names in tagged if names]
    unseen = check["unseen"]
    if view.type_source == "assumed" and not view.controls and not _own_agree_button(view):
        return [_issue(unseen["status"], unseen["reason"], regions, unseen["question"], searched="block")]
    return [_issue(check["status"], check["reason"], regions, searched="block")]


def _media_found(view: BlockView) -> list[tuple[str, list[Region]]]:
    """화면에 적힌 전송매체(이름, 영역). 항목 칸의 '이메일 주소'·'휴대전화번호'는 수집 항목이지 매체 고지가 아니다 — 항목 칸에서는 수신 동의를 적은 값만,
    연락처 항목 이름을 지우고 본다(MEDIA-NONE-RECEPTION, 2026-12-21)."""
    values = {region["id"]: compact(region["text"]) for region in _slot_value_regions(view, "items")}
    records = bool(phrase("reception_record").search(compact((view.slots.get("items") or {}).get("value", ""))))

    def notice(name: str, region: Region) -> bool:
        if region["id"] not in values:
            return True
        # 항목 칸은 명사 나열이다. 항목 줄 아래로 이어져 값에 묶인 문장('소식은 앱 푸시로 보내드립니다.')은 고지 문장이라 매체 고지로 본다
        text = values[region["id"]]
        return (records or bool(re.search(r"다\.?$", text))) and bool(phrase(name).search(phrase("contact_item").sub("", text)))

    found = [(name, [region for region in view.find(phrase(name)) if notice(name, region)]) for name in MEDIA]
    return [(name, regions) for name, regions in found if regions]


def _check_multi_media(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    notice = bool(check.get("transaction")) and transaction_notice_only(view)
    if not _media_found(view) and check.get("none") and not context_of(view)["list_item"]:
        if notice:
            return [_transaction_issue(view, check)]
        # 광고 수신 동의(수신 동의 문구 또는 목적 칸의 광고 전송)에 매체가 하나도 없으면 확인필요 + C5-02 기준 5와 같은 질의(2026-12-21 사용자 결정 A3 ⑤).
        # 광고 전송을 말하지 않는 처리 동의는 매체별 선택을 볼 대상이 없다 — 적합 그대로, 사유만 사실대로(2026-12-11 결정 ②). 목록 항목은 list_item_pass
        none = check["none"]
        outcome = {**none, **none["reception"]} if is_ad_reception(view) or _purpose_ad_transmission(view) else none
        return [_issue(outcome["status"], outcome["reason"], [view.header] if view.header else [], outcome.get("question"), code=none.get("code"), searched="block" if outcome["status"] != "conforming" else None)]
    found = [(name, regions) for name, regions in ((name, view.find(phrase(name))) for name in MEDIA) if regions]
    hits = _hits_of(MEDIA, _phrase_label)
    left = set(_uncovered(view, [name for name, _ in found], hits))   # 매체마다 그 매체만 가리키는 단위(CONSENT-COVER, 재감사 R-03)
    message = {"media_sms", "media_messenger"}
    units = [hits(label) for label in _consent_units(view)] if left and left <= message else []
    if message in units and any(len(unit) == 1 and not unit & message for unit in units):
        left = set()   # 매체별 줄이 따로 있는 화면에서 '문자, 카카오톡' 한 줄은 매체별 선택이다(CHECK-ICON-MEDIA-CHILD c)
    if left:
        return [_transaction_issue(view, check) if notice else _issue(check["status"], check["reason"], [region for _, group in found for region in group])]
    if len(found) >= 2 and context_of(view)["list_item"]:   # 목록 항목이어도 매체별 선택 줄이 이 화면에 보인다 — '상세에 있어 볼 수 없음'(list_item_pass)이 아니다
        return [_issue(check["separate"]["status"], check["separate"]["reason"], [region for _, group in found for region in group], code=check["separate"]["code"])]
    return []


def _check_if_present(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    if _blocked(view, check):
        return []
    hits = [region for name in check["patterns"] for region in view.find(phrase(name))]
    if not hits:
        return []
    if check.get("require") and any(view.find(phrase(name)) for name in check["require"]):
        return []
    if check.get("dedicated_header"):
        # 이 블록 자체가 전용 동의(예: 야간 수신 동의)이거나, 화면에 전용 동의 블록이 따로 있으면 충족이다.
        dedicated = phrase(check["dedicated_header"])
        if any(dedicated.search(compact(other.header_text)) and (other.controls or other is view) for other in _screen_views()):
            return []
    return [_issue(check["status"], check["reason"], hits, check.get("question"))]


def _dedicated_night(view: BlockView, pattern_name: str, bundled: str | None = None) -> bool:
    """이 블록 자체가 전용 동의(예: 야간 수신 동의)이거나, 화면에 전용 동의 블록이 따로 있는가.
    bundled: 이 패턴에 걸리는 제목('광고 수신(야간 포함)')은 일반 수신과 함께 받는 것이라 전용 동의로 보지 않는다(NIGHT-BUNDLED)."""
    excluded = phrase(bundled) if bundled else None

    def is_dedicated(title: str) -> bool:
        text = compact(title)
        return night_mention(text, pattern_name) and not (excluded and excluded.search(text))   # 주간 시각 범위는 야간 표지 아님(NIGHT-DAYTIME-RANGE)

    if any(is_dedicated(title) for title in view.context_titles):
        return True  # 팝업 제목(앞 제목 조각)이 전용 동의를 가리킨다
    return any(is_dedicated(other.header_text) and (other.controls or other is view) for other in _screen_views())


def _check_night_ad(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """야간(21시~익일 8시) 광고 전송 별도 동의(C5-04, 2026-11-20 사용자 결정 배치 3 Q7·Q8·Q9).

    - 고객센터·상담 운영 시간 줄('운영: 평일 오전 8시~오후 6시')의 시각은 야간 전송 문구가 아니다(광고·발송 문구가 함께 있는 줄은 그대로 본다).
    - 전송 시간대가 주간(08~21시) 안인 시각 범위('오전 8시부터 오후 9시까지')의 '오전8시'·'오후9시'는 야간 문구가 아니다. 야간 구간에 걸치는
      시각 범위('오후 9시부터 다음날 오전 8시까지', '오전 7시~오후 10시')는 야간 문구다(3단계 NIGHT-DAYTIME-RANGE, 2026-12-13 사용자 지시).
    - 남은 야간 문구 줄이 모두 '야간에는 발송하지 않습니다' 같은 부정문이면 해당없음 + 질의.
    - 전송 매체가 전자우편뿐이면 해당없음(정보통신망법 제50조제3항 단서, 시행령 제61조제2항).
    - 그 밖에 야간 별도 동의 수단(야간 라벨이 붙은 컨트롤, 야간 전용 동의 블록)이 없으면 위반(R2-c Q6, 2026-11-22 — 화면에 적힌 대로 전송한다고 가정).
      컨트롤 개수는 보지 않는다 — '예/아니오' 같은 반대 선택지 쌍은 야간 별도 동의가 아니다(CONSENT-UNITS, 2026-12-06).
    """
    operating, ad_words = phrase(check["operating"]), phrase(check["ad_words"])
    hits = [region for name in check["patterns"] for region in view.find(phrase(name), mask=[DAYTIME_RANGES])] + view.find(NIGHT_RANGES)
    hits = [region for region in dict((region["id"], region) for region in hits).values()
            if not (operating.search(compact(region["text"])) and not ad_words.search(compact(region["text"])))]
    if not hits:
        return [_issue("not_applicable", check["none_reason"], [view.header] if view.header else [])]  # R2-c Q6: 야간 문구 없음 → 해당없음
    negated = {region["id"] for region in view.find(phrase(check["negation"]))}
    if all(region["id"] in negated for region in hits):
        return [_issue("not_applicable", check["negated"]["reason"], hits, check["negated"].get("question"))]
    media = {name for name, _ in _media_found(view)}   # 항목 칸의 연락처는 매체 고지가 아니다(NIGHT-ITEMS, C5-02·C5-03 과 같은 판단)
    if check["email"] in media and not media & set(check.get("other_media", [])):
        return [_issue("not_applicable", check["email_only"]["reason"], hits, check["email_only"].get("question"))]
    bundled_cfg = check.get("bundled") or {}
    bundled_pattern = phrase(bundled_cfg["pattern"]) if bundled_cfg else None
    units = _consent_units(view)
    night_labels = [label for label in units if night_mention(label, check["dedicated_header"])] if check.get("dedicated_header") else []
    night_only = [label for label in night_labels if not (bundled_pattern and bundled_pattern.search(label))]
    # 야간 전용 단위는 일반 수신 단위와 따로 있을 때만 별도 동의다. 단위가 하나뿐이면 라벨 문구와 관계없이 야간 묶음(재감사 R-07, 2026-12-08 결정 ③)
    night_unit = bool(night_only) and len(units) >= 2 and len(units) > len(night_only)
    bundled_labels = [label for label in night_labels if label not in night_only or not night_unit]
    if night_unit or (check.get("dedicated_header") and _dedicated_night(view, check["dedicated_header"], bundled_cfg.get("pattern"))):
        return [_issue("conforming", check["dedicated_reason"], hits)]  # R2-c Q6: 야간 별도 동의 있음 → 적합
    if check.get("transaction") and transaction_notice_only(view):
        return [_transaction_issue(view, check, hits)]   # 광고 전송이 아니므로 위반·미흡을 내지 않는다
    if view.has_detail_link and not view.slots:
        return [_issue("needs_review", check["unseen_reason"], hits, cause=_detail_cause(view))]  # 목록 항목: 상세 화면의 별도 동의를 볼 수 없어 위반을 내지 않는다(R2-c 게이트)
    titles = [title for title in [view.header_text, *view.context_titles] if title]
    if bundled_labels or (bundled_pattern and any(bundled_pattern.search(compact(title)) for title in titles)):
        quote = (bundled_labels[0] if bundled_labels else next(compact(t) for t in titles if bundled_pattern.search(compact(t))))[:60]
        return [_issue("deficient", bundled_cfg["reason"].format(quote=quote), hits, bundled_cfg.get("question"))]   # 한 수단으로 함께 받음 → 미흡(NIGHT-BUNDLED)
    return [_issue(check["status"], check["reason"], hits, searched="screen")]


OVERSEAS_VAGUE = {
    "recipient": "이전받는 자가 포괄적으로 적혀 있습니다('{value}'). 이전받는 자를 성명(법인은 명칭)으로 특정해 적어야 합니다(법 제28조의8제2항제3호).",
    "country": "이전되는 국가가 포괄적으로 적혀 있습니다('{value}'). 개인정보가 이전되는 국가를 모두 특정해 적어야 합니다(법 제28조의8제2항제2호).",
    "link": "이전받는 자를 링크·목록으로 안내합니다('{value}'). 목록에 이전받는 자가 성명(법인은 명칭)과 연락처로 모두 특정되는지 확인이 필요합니다.",
    "link_question": "링크·목록에 이전받는 자가 성명(법인은 명칭)과 연락처로 모두 특정되는지",
    "unnamed": "이전되는 국가 칸에 국가명이 보이지 않습니다('{value}'). 개인정보가 이전되는 국가를 국가명으로 특정해 적었는지 확인이 필요합니다(법 제28조의8제2항제2호).",
    "unnamed_question": "이전되는 국가가 국가명으로 모두 특정되는지",
}


def _overseas_vague(view: BlockView) -> list[dict[str, Any]]:
    """국외 이전의 이전받는 자·국가가 포괄적이면 미흡, 링크·목록이면 확인필요(외부 감사 CS-F06·AB-F06, 2026-12-07 사용자 결정 ⑤ — C3-02 배치 4 Q6 과 같은 표지)."""
    issues = []
    recipient = view.slots.get("recipient", {}).get("value", "")
    if recipient:
        value = compact(recipient)
        if phrase("recipient_link").search(value):
            issues.append(_issue("needs_review", OVERSEAS_VAGUE["link"].format(value=normalize(recipient)[:40]), _slot_regions(view, "recipient"), OVERSEAS_VAGUE["link_question"], code="overseas_recipient_link"))
        elif phrase("vague_recipient").search(value) or phrase("recipient_type_only").search(re.sub(r"\(.*?\)", "", value)):
            issues.append(_issue("deficient", OVERSEAS_VAGUE["recipient"].format(value=normalize(recipient)[:40]), _slot_regions(view, "recipient"), code="overseas_recipient_vague"))
    country = view.slots.get("overseas_country", {}).get("value", "")
    if country and phrase("overseas_country_vague").search(compact(country)):
        issues.append(_issue("deficient", OVERSEAS_VAGUE["country"].format(value=normalize(country)[:40]), _slot_regions(view, "overseas_country"), code="overseas_country_vague"))
    elif country and not phrase("overseas_country_name").search(compact(country)):
        # 국가명이 하나도 없으면 확인필요(재감사 R-14 — 예시 문구가 아니라 국가명 존재로 판단)
        issues.append(_issue("needs_review", OVERSEAS_VAGUE["unnamed"].format(value=normalize(country)[:40]), _slot_regions(view, "overseas_country"), OVERSEAS_VAGUE["unnamed_question"], code="overseas_country_unnamed"))
    return issues

def _check_overseas_notice(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """국외 이전 고지(법 제28조의8제2항 각 호(5개 호), 2026-11-20 사용자 결정 배치 3 Q2). 실제로 빠진 것만 지적한다.

    - 제1·2·4호와 제3호 성명은 슬롯(결합 라벨 '이전되는 국가, 시기 및 방법' 등 포함)
    - 제3호 연락처: 수령자 칸(라벨·값)에 연락처 표시(연락처·전화·전자우편·주소·@·전화번호)가 있거나 '연락처: …' 줄이 있으면 충족
    - 제5호: 이전 거부 문장(거부권 슬롯 또는 overseas_refusal) + 방법(요청 경로 등)과 효과(거부 시 …) 모두(S3-20). 방법·효과는 거부 문장 줄·거부권/불이익 슬롯 줄과 그 바로 다음 줄에서만 찾는다
    """
    missing: list[str] = []
    contact_cfg, refusal_cfg = check["contact"], check["refusal"]
    unknown_corp = False

    def has_contact() -> bool:
        if not has_slot(view, "recipient"):
            return False
        text = compact(" ".join([view.slots.get("recipient", {}).get("value", ""), *(region["text"] for region in _slot_regions(view, "recipient"))]))
        if any(phrase(name).search(text) for name in contact_cfg["patterns"]):
            return True
        line = phrase(contact_cfg["line"])
        decorations = "[]()<>-·" + config.patterns()["normalize"].get("label_decorations", "")
        return any(line.search(text.strip(decorations)) for _, text in view.lines)

    def refusal_state() -> str:
        statement = view.find(phrase(refusal_cfg["statement"]))
        slotted = [*_slot_regions(view, "refusal_right"), *_slot_regions(view, "disadvantage")]
        if not statement and not has_slot(view, "refusal_right"):
            return "missing"
        order = [region["id"] for region in view.texts]
        scope_ids = {region["id"] for region in [*statement, *slotted]}
        scope_ids |= {order[order.index(region_id) + 1] for region_id in list(scope_ids) if region_id in order and order.index(region_id) + 1 < len(order)}
        text = compact(" ".join(region["text"] for region in view.texts if region["id"] in scope_ids))
        text += compact(" ".join(view.shared_slots.get(name, {}).get("value", "") for name in ("refusal_right", "disadvantage")))
        # 방법·절차와 효과를 모두 알려야 한다(법 제28조의8제2항제5호, 외부 감사 S3-20 — 2026-12-06 사용자 결정)
        lacking = [name for name in ("method", "effect") if not phrase(refusal_cfg[name]).search(text)]
        return "ok" if not lacking else "detail:" + ",".join(lacking)

    refusal = None
    for item in check["items"]:
        if item.get("contact"):
            ok = has_contact() or bool(view.slots.get("recipient", {}).get("blank"))   # 이전받는 자 칸이 비면 연락처도 알 수 없다(BLANK-CELL)
            if not ok and has_slot(view, "recipient") and not phrase(contact_cfg["corp"]).search(view.slots["recipient"].get("value", "")):
                # 제3호 연락처는 법인일 때만 요구한다(법 제28조의8제2항제3호 괄호). 법인인지 화면에서 알 수 없으면 확인필요(외부 감사 S3-21·S4-13, 2026-12-06 결정)
                unknown_corp = True
                ok = True
        elif item.get("refusal"):
            refusal = refusal_state()
            ok = refusal == "ok"
        else:
            ok = all(has_slot(view, name) for name in item["slots"])
        if not ok:
            label = f"제{item['ho']}호 {item['label']}"
            if item.get("refusal") and refusal and refusal.startswith("detail:"):
                names = {"method": "거부 방법·절차(요청 경로 등)", "effect": "거부의 효과(거부 시 …)"}
                label += "(" + check["refusal_detail"].format(parts=", ".join(names[name] for name in refusal.split(":")[1].split(","))) + ")"
            missing.append(label)
    issues = [_issue(check["status"], check["reason"].format(missing=", ".join(missing)), [view.header] if view.header else [], missing=True)] if missing else []
    issues += _blank_issues(view, [name for item in check["items"] for name in item.get("slots", [])])
    vague = _overseas_vague(view)
    if unknown_corp and not any(issue.get("code") in ("overseas_recipient_link", "overseas_recipient_vague") for issue in vague):   # 국가 포괄 지적과 독립(재감사 NEW-06)
        issues.append(_issue("needs_review", contact_cfg["unknown_corp_reason"], _slot_regions(view, "recipient"), contact_cfg["unknown_corp_question"], code="overseas_contact_corp_unknown"))
    return [*issues, *vague]


def _slot_value_regions(view: BlockView, name: str) -> list[Region]:
    """슬롯의 값 영역(라벨 셀 제외). 한 줄짜리 '라벨: 값'은 그 줄 자체."""
    regions = _slot_regions(view, name)
    if view.slots.get(name, {}).get("layout") == "sentence":
        return regions  # 문장 절에서 뽑은 값은 라벨 셀이 없다(걸친 줄이 모두 값)
    return regions[1:] if len(regions) > 1 else regions


def is_subject_negotiation(text: str) -> bool:
    """정보주체가 먼저 제안·신청한 거래의 검토·협의·상담인가(계약 체결 과정의 요청에 따른 조치, 2026-11-24 사용자 확정 기준).
    회사가 먼저 연락하는 영업·제휴 권유(company_solicitation)는 아니다."""
    value = compact(text)
    return bool(phrase("negotiation_basis").search(value)) and not phrase("company_solicitation").search(value)


def _check_nonconsent_basis(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """처리 목적이 동의가 아닌 적법근거를 가리키는데 동의 형식으로 받는 경우. 필수(B형)는 check.status(미흡), 선택(C형)은 확인필요·권고 문체
    (외부 감사 S2-07·08 절충안, 2026-12-06 사용자 결정). should_be_notice 는 미흡만 보므로 C형은 안내문 전환 대상(convert)이 되지 않아
    거부권·강조·동의 수단 점검이 그대로 적용된다."""
    issues = _nonconsent_basis_issues(view, check)
    if view.type != "C":
        return issues
    cfg = config.patterns()["nonconsent_basis"]
    softened = []
    for issue in issues:
        if issue["status"] != check["status"]:
            softened.append(issue)
            continue
        reason = issue["reason"].replace("제공해야 합니다.", "제공할 것을 권고합니다.").replace("분리해야 합니다", "분리할 것을 권고합니다").replace(
            "동의를 받지 않으므로 동의 거부권 문구는 삭제합니다.", "안내문으로 바꾼다면 동의 거부권 문구는 삭제합니다.")
        softened.append({**issue, "status": "needs_review", "reason": reason + cfg["optional_note"], "question": cfg["optional_question"]})
    return softened


def _nonconsent_basis_issues(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """처리 목적이 동의가 아닌 적법근거(계약 이행, 법령상 의무)를 가리키는데 동의 형식으로 받는 경우."""
    # 블록 안 표가 여럿이면 모든 표의 목적을 본다(2차 의견 1, 2026-12-01 사용자 승인).
    def hits(name: str, slots: Sequence[str], when: Callable[[str], bool] | None = None) -> list[Region]:
        pattern, found = phrase(name), []
        for slot_name in slots:
            for _, slot in _table_slots(view, slot_name):
                value = slot.get("value", "")
                if pattern.search(compact(value)) and (when is None or when(value)):
                    found.extend(region for region in (_regions_of(view, slot) or ([view.header] if view.header else [])) if not any(region is other for other in found))
        return found

    areas = set(view.areas)
    legal = hits("legal_duty_basis", ["purpose", "provision_purpose"])
    # 정보주체가 먼저 요청한 문의·건의·민원·상담·A/S 의 접수·처리·회신은 법 제15조제1항제4호 후단의 처리다(2026-11-19 사용자 결정).
    agreement, request = hits("contract_basis", ["purpose"]), hits("request_basis", ["purpose"])
    agreement += [region for region in hits("negotiation_basis", ["purpose"], is_subject_negotiation) if not any(region is other for other in agreement)]
    # 정보주체의 거래·신청 + 이행 행위가 한 구절 안에 있음('주문/결제 시 상품 배송', '신청 처리 및 결과 회신' — CONVERT-SUBJECT-TRANSACTION, 2026-12-20)
    agreement += [region for region in hits("subject_transaction", ["purpose"]) if not any(region is other for other in agreement)]
    contract = [*agreement, *(region for region in request if not any(region is other for other in agreement))]
    # 안내문으로 바꿀 때의 권고: 제목, 법적 근거 열(구체적 법률명), 동의 거부권 문구 삭제
    advice = " 문서 제목을 '동의'가 아닌 '안내'로 바꾸고, 법적 근거 열을 추가해 근거 조항과 구체적인 법률명을 함께 적는 것을 권고합니다."
    if "refusal_right" in view.slots or "refusal_right" in view.shared_slots:
        advice += " 동의를 받지 않으므로 동의 거부권 문구는 삭제합니다."
    if areas & {"third_party", "overseas"}:
        if legal:
            quoted = _quoted(view, 'provision_purpose') or _quoted(view, 'purpose')
            if "overseas" in areas:
                # 국외 이전: 법령상 의무로 인한 이전 근거는 법 제28조의8제1항제2호(법률·조약 등의 국외 이전에 관한 특별한 규정) — 제15조제1항제2호보다 좁아
                # 조건문으로 쓴다(외부 감사 CMN-F01, privacy-lawyer 대조·2026-12-07 사용자 결정). 제3자 제공과 함께면 제17조제1항제2호도(제28조의8제4항)
                cite = "법 제17조제1항제2호, 제28조의8제1항제2호" if "third_party" in areas else "법 제28조의8제1항제2호"
                return [_issue(check["status"], f"이전 목적{quoted}이 법령상 의무의 이행입니다({cite}). 법률·조약 등에 국외 이전에 관한 특별한 규정이 있으면 별도 동의 없이 이전할 수 있으므로, 그 근거가 있다면 동의를 받지 말고 안내문 형태로 제공해야 합니다." + advice, legal, code="notice_conversion")]
            return [_issue(check["status"], f"제공 목적{quoted}이 법령상 의무(자료제출 요구 등)의 이행입니다(법 제17조제1항제2호)." + " 법령에 근거한 제공은 동의 대상이 아니므로 동의를 받지 말고 안내문 형태로 제공해야 합니다." + advice, legal, code="notice_conversion")]
    elif areas & {"sensitive", "rrn"}:
        # 법령상 의무에 따른 고유식별정보·민감정보 처리는 동의 대상이 아니다. 계약 이행만 적힌 경우는 별도 동의가 필요하므로 지적하지 않는다.
        if legal:
            basis = "계약 이행과 법령상 의무" if contract else "법령상 의무"
            # 있는 정보 유형의 조문만(외부 감사 CMN-F02, privacy-lawyer 대조): 민감 제23조제1항제2호, 고유식별 제24조제1항제2호, 주민등록번호 제24조의2제1항제1호
            kinds = [(name, cite) for name, cite in (("sensitive", "제23조제1항제2호"), ("unique_id", "제24조제1항제2호")) if name in (view.info_types or [])]
            if "rrn" in areas:
                kinds.append(("rrn", "제24조의2제1항제1호"))
            cite = "법 " + "·".join(cite for _, cite in kinds) if kinds else "법 제23조제1항제2호·제24조제1항제2호"
            subject = "주민등록번호" if [name for name, _ in kinds] == ["rrn"] else "고유식별정보·민감정보"
            return [_issue(check["status"], f"처리 목적{_quoted(view, 'purpose')}이 {basis}에 따른 {subject} 처리인데({cite}) 수집·이용 동의문 형태로 운영하고 있습니다. 동의가 아니라 안내문 형태로 제공해야 합니다." + advice, [*contract, *legal], code="notice_conversion")]
        if contract:
            # 계약 이행 예외(법 제15조제1항제4호)는 일반 개인정보에만 적용된다.
            if "rrn" in areas:
                # 주민등록번호는 동의로도 처리할 수 없으므로 동의 형식이 맞다고 하지 않는다(RRN-CONSENT-WORDING, 2026-12-24 사용자 지시 묶음 8-5)
                wording = config.patterns()["nonconsent_basis"]["rrn_contract"]
                return [_issue("needs_review", wording["reason"] + (wording["other"] if view.info_types else ""), contract)]
            return [_issue("needs_review", "목적이 계약 이행이지만 민감정보·고유식별정보에는 계약 이행 예외가 적용되지 않습니다. 법령에 구체적 근거가 없다면 별도 고지와 별도 동의가 필요하므로 동의 형식은 맞습니다(법 제23조제1항, 제24조제1항). 법령상 근거가 따로 있는지 확인하세요.", contract)]
    elif "marketing" not in areas and (contract or legal):
        request_label = config.patterns()["nonconsent_basis"]["request"]
        named = ("계약 이행(" + request_label + " 포함)" if agreement else request_label) if request else "계약 이행"
        basis = f"{named}과 법령상 의무의 이행" if contract and legal else named if contract else "법령상 의무의 이행"
        # 근거 조항 인용(CLAUDE.md '안내문으로 바꿀 때': 계약의 체결·이행 제15조제1항제4호, 관계 법령상 의무 제2호 — 보고서 판정 근거 조문, 의견 22)
        cites = ", ".join([*(["법 제15조제1항제4호"] if contract else []), *(["법 제15조제1항제2호"] if legal else [])])
        reason = f"처리 목적{_quoted(view, 'purpose')}이 {basis}입니다({cites}). 동의가 아닌 적법근거로 처리하는 개인정보는 수집·이용 동의가 아니라 안내문 형태로 제공해야 합니다."
        excluded = _other_consent_identifiers(view)
        if excluded:
            # 다른 동의 구절 속 정보 유형을 이 블록의 항목에서 뺐다는 사실(결정 A)을 적는다 — "여권번호가 있는데 왜 일반 블록인가" 방지(2차 의견 12)
            names = ", ".join(f"'{name}'" for name in excluded)
            reason += config.patterns()["nonconsent_basis"]["other_consent_note"].format(names=names, josa="은" if _has_batchim(excluded[-1]) else "는")
        # 요청 응대·계약 이행과 회사 주도 처리(만족도 조사·설문)가 섞인 목적: 미흡 유지 + 분리 권고(2026-11-19 사용자 결정).
        for _, slot in (_table_slots(view, "purpose") if contract else []):
            company = phrase("company_driven_purpose").search(compact(slot.get("value", "")))
            if company:
                reason += config.patterns()["nonconsent_basis"]["mixed_company"].format(company=original_span(slot.get("value", ""), company.start(), company.end()))
                break
        # 항목 중 그 근거에 필요하지 않은(법령상 의무는 불가피하지 않은) 것은 별도 동의(선택)로 분리(2차 의견 11, 2026-12-01 사용자 승인)
        need = "계약 이행에 필요하지 않거나 법령상 의무 이행에 불가피하지 않은" if contract and legal else "계약 이행에 필요하지 않은" if contract else "법령상 의무 이행에 불가피하지 않은"
        split = config.patterns()["nonconsent_basis"]["split_advice"].format(need=need)   # 외부 감사 S2-15
        return [_issue(check["status"], reason + advice + split, [*contract, *legal], code="notice_conversion")]
    return []


def _other_consent_identifiers(view: BlockView) -> list[str]:
    """다른 동의를 가리키는 구절('(…동의 후 여권번호 입력 시)') 안에만 나오는 민감·고유식별 정보 유형 이름(결정 A로 이 블록의 항목에서 뺀 것)."""
    pattern = phrase("important_identifiers")
    own = {match.group(0) for _, text in without_other_consent(view.lines) for match in pattern.finditer(text)}
    return [name for name in dict.fromkeys(match.group(0) for _, text in view.lines for match in pattern.finditer(text)) if name not in own]


def _has_batchim(word: str) -> bool:
    last = word[-1] if word else ""
    return "가" <= last <= "힣" and (ord(last) - ord("가")) % 28 != 0


QUOTE_MAX = 60


def _quoted(view: BlockView, slot_name: str) -> str:
    """사유에 넣을 슬롯 원문 인용("('…')"). 같은 화면의 블록 사유를 구분한다(실사용 점검 의견 5). 값이 없으면 빈 문자열."""
    sources = _table_slots(view, slot_name)
    if len(sources) > 1:  # 블록 안 표마다 인용(2차 의견 1)
        return "(" + ", ".join(f"표 {number} '{_clip(normalize(slot['value']))}'" for number, slot in sources) + ")"
    value = normalize(sources[0][1]["value"]) if sources else ""
    if not value:
        return ""
    return f"('{_clip(value)}')"


def _clip(value: str) -> str:
    return f"{value[:QUOTE_MAX]}…" if len(value) > QUOTE_MAX else value


def _distinguish_repeated(views: Sequence[BlockView], findings: list[dict[str, Any]]) -> None:
    """같은 화면에서 같은 규칙이 두 블록 이상에 같은 문장(위반·미흡·확인필요)으로 나오면 블록 제목을 사유 앞에 인용한다(의견 19).
    지적이 없는 기본 확인 문장(pass·pass_default·pass_reason)은 그대로 둔다."""
    titles = {view.id: normalize(view.header_text).rstrip(" >").strip() for view in views}
    groups: dict[tuple[str, str, str], set[str]] = {}
    for finding in findings:
        if finding["status"] in ("violation", "deficient", "needs_review") and finding.get("consent_block_id") and not set(finding["reason_codes"]) <= {"pass", "pass_default", "pass_reason"}:
            groups.setdefault((finding["rule_id"], finding["status"], finding["reason"]), set()).add(finding["consent_block_id"])
    for finding in findings:
        blocks = groups.get((finding["rule_id"], finding["status"], finding["reason"]), set())
        title = titles.get(finding.get("consent_block_id") or "", "")
        if len(blocks) > 1 and title:
            finding["reason"] = f"'{title[:QUOTE_MAX]}': " + finding["reason"]


GAP_LABELS = {"법률명": "구체적인 법률명", "기간": "보존 기간", "기산점": "기산점(언제부터인지)"}


def retention_gaps(value: str) -> list[str]:
    """보유기간 문구에서 빠진 요소('법률명', '기간', '기산점'). '또는'으로 이어진 부분마다 따로 본다.

    - 기간만 적음('2년', '5년간 보유 후 파기') → 기산점
    - 법령 보존: 법률명·기간·기산점이 모두 있어야 한다('관세법에 따라 2년' → 기산점)
    - 기산점+기간('동의일로부터 2년'), 종료 사유('회원 탈퇴 시까지') → 양호
    '회원탈퇴 시(5일 이내 삭제)'의 '5일'은 탈퇴를 기산점으로 한 기간이다.
    """
    gaps: list[str] = []

    def add(name: str) -> None:
        if name not in gaps:
            gaps.append(name)

    for segment in compact(without_law_proviso(value)).split("또는"):
        if not segment:
            continue
        has_law = _mentions_law(segment)
        has_duration = bool(phrase("retention_duration").search(segment))
        has_start = bool(phrase("retention_start").search(segment))
        if has_law:
            if not phrase("specific_law").search(segment):
                add("법률명")
            if not has_duration:
                add("기간")
            if not has_start:
                add("기산점")
        elif has_duration and not has_start:
            add("기산점")
    return [name for name in GAP_LABELS if name in gaps]


def without_law_proviso(value: str) -> str:
    """주 문장 뒤의 법령 보존 단서('(단, 관계법령에 … 따라 보관)')를 뺀 보유기간(2026-11-22 사용자 결정).
    단서를 빼고 남는 주 문장이 없으면(법령 보존이 보유기간의 전부) 그대로 둔다."""
    text = compact(value)
    main = phrase("retention_law_proviso").sub("", text)
    # '단, 다음(아래) … 보존합니다' 뒤의 법령 보존 목록(2026-12-12 사용자 결정): 앞에 주 문장이 있고 뒤 목록이 법령을 언급하면 단서로 뺀다
    listed = phrase("retention_law_proviso_list").search(main)
    if listed and main[:listed.start()].strip("(),.*") and _mentions_law(main[listed.start():]):
        main = main[:listed.start()]
    if main == text or not main.strip("(),"):
        return value
    return main  # 여러 줄(행)마다 붙은 단서도 모두 뺀다


law_retention_gaps = retention_gaps  # 이전 이름


def _mentions_law(segment: str) -> bool:
    """법령을 언급하는가. 다른 문서 지시어와 그 조항('처리방침 제7조')은 법령이 아니므로 지우고 본다(2026-12-12 결정 D)."""
    rest = phrase("retention_document_reference").sub("", segment)
    return bool(phrase("law_reference").search(rest) or phrase("specific_law").search(rest))


def retention_unspecified_parts(value: str) -> list[tuple[str, str]]:
    """보유기간의 '또는' 부분 중 화면만으로 파기 시점을 알 수 없는 것과 그 종류(2026-12-12 사용자 결정 D).

    - 'document_reference': 기간·기산점·종료 사유 없이 다른 문서(처리방침·약관 등)를 가리키기만 함('법령 언급뿐'과 같은 성격)
    - 'abstract_period': '서비스 제공기간'처럼 만료 시점을 특정하지 못하는 추상적 기간. '일정 기간'은 앞에 끝나는 일이 있어도('탈퇴 후 일정 기간') 같다
    - 'open_ended': 끝나는 때 없이 '계속 보관'(영구·무기한과 같음)
    - 'no_sign': 기간·기산점·끝나는 사유·법령 표지가 하나도 없음('운영 방침에 맞춰 관리', '-')
    같은 부분에 기간(N년 등)이나 구체적 만료 이벤트(탈퇴·해지·철회·종료·만료·완료)가 있으면 해당하지 않는다('서비스 이용계약 종료 시까지').
    법령을 언급하는 부분은 retention_gaps 가, 포괄·영구 표현(vague_retention·permanent_retention)은 forbid 점검이 본다(같은 사실을 두 번 세지 않음).
    """
    parts: list[tuple[str, str]] = []
    for segment in compact(without_law_proviso(value)).split("또는"):
        if not segment or phrase("retention_duration").search(segment) or _mentions_law(segment) or any(phrase(name).search(segment) for name in ("vague_retention", "permanent_retention")):
            continue
        if phrase("retention_open_ended").search(segment):
            parts.append((segment, "open_ended"))
            continue
        if phrase("retention_indefinite_period").search(segment):
            parts.append((segment, "abstract_period"))
            continue
        if phrase("retention_concrete_event").search(segment):
            continue
        if phrase("retention_document_reference").search(segment):
            parts.append((segment, "document_reference"))
        elif phrase("retention_abstract_period").search(segment):
            parts.append((segment, "abstract_period"))
        elif not phrase("retention_sign").search(phrase("retention_open_decision").sub("", segment)):
            parts.append((segment, "no_sign"))
    return parts


def is_law_only(segment: str) -> bool:
    """보유기간의 '또는' 한 부분이 법령을 언급하면서 보존 기간이 없는가('법령 언급뿐'). 양호 HTML 보유기간 보완(의견 7)과 CMN-03-01 의
    안내문 전환 대상 제21조 안내(2차 의견 10)가 같은 기준을 쓴다."""
    packed = compact(without_law_proviso(segment))
    return bool(segment.strip() and _mentions_law(packed) and not phrase("retention_duration").search(packed))


def purpose_achieved_kinds(value: str) -> list[tuple[str, str]]:
    """보유기간 중 목적 달성을 파기 시점으로 삼는 부분('또는'으로 나눈 압축 텍스트)과 그 종류.

    2026-11-19 사용자 결정(2026-12-12 결정으로 'undetermined' 를 양호로 바꿈, 패턴 1.0.84):
    - 'undetermined': '이용 목적이 달성된 경우 지체 없이 파기', '목적 달성 시까지'처럼 만료 이벤트가 없음 → 양호(분류만 하고 지적하지 않음)
    - 'extra_period': '목적 달성 후 1년'처럼 추상적 기산점 + 추가 기간 → 확인필요(다른 사유)
    - '회원 탈퇴 등 이용 목적 달성 시', '경품 발송 완료 후 … 목적 달성 시'처럼 같은 부분에서 '목적 달성' 앞에
      구체적 만료·완료 이벤트(retention_concrete_event)가 있으면 해당하지 않는다(양호).
    - '의견수렴 및 회신 등 이용 목적이 달성된 경우'처럼 '목적 달성' 바로 앞이 구체적 업무 행위 + 등(retention_task_event)이어도
      해당하지 않는다(양호, B 확장). '수집 등 이용 목적'·'서비스 제공 등 이용 목적'은 업무 행위가 아니므로 해당한다.
    '회원 탈퇴 시까지'·'동의 철회 시까지'는 목적 달성 문구가 아니므로 해당하지 않는다.
    """
    kinds: list[tuple[str, str]] = []
    # 법령 보존 단서(뒤 목록의 기간)는 '목적 달성 후 N년'으로 오인하지 않도록 빼고 본다(2026-12-12 사용자 결정, 1.0.84)
    for segment in compact(without_law_proviso(value)).split("또는"):
        match = phrase("retention_purpose_achieved").search(segment) if segment else None
        if not match:
            continue
        before = segment[:match.start()]
        if phrase("retention_concrete_event").search(before) or phrase("retention_task_event").search(before):
            continue
        kinds.append((segment, "extra_period" if phrase("retention_duration").search(segment) else "undetermined"))
    return kinds


def purpose_achieved_parts(value: str) -> list[str]:
    """목적 달성을 파기 시점으로 삼는 부분(purpose_achieved_kinds 의 부분 텍스트). 'undetermined' 부분은 2026-12-12부터 양호다."""
    return [segment for segment, _ in purpose_achieved_kinds(value)]


def _check_provision_unclear(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """개인정보의 '제공' 표현이 있는데 제공받는 자가 없음(PROVISION-NO-RECIPIENT, 2026-12-21 사용자 결정 A3 ⑥). 고지 칸 값·라벨 밖의 줄을 이어 본다."""
    from app.services.slot_detector import label_of

    if "recipient" in view.slots:
        return []
    values = _notice_value_ids(view)
    joined, spans = "", []
    for region, text in view.lines:
        text = "." if region["id"] in values or label_of(region["text"]) else text   # 건너뛴 칸은 문장 경계로 둔다
        spans.append((len(joined), len(joined) + len(text), region))
        joined += text
    hits = [match.span() for match in phrase("provision_act").finditer(joined)]
    regions = [region for begin, end, region in spans if any(begin < stop and end > start for start, stop in hits)]
    return [_issue(check["status"], check["reason"], regions, check["question"], searched="block")] if hits else []


def _check_items_reference(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """항목 칸이 다른 동의의 개인정보를 가리키기만 함(ITEMS-REFERENCE-ONLY, 2026-12-21 사용자 결정 A3 ⑦): 모든 절이 가리키는 말이거나 '추가 항목 없음'."""
    value = (view.slots.get("items") or {}).get("value", "")
    clauses = [clause for clause in re.split(r"[,.;()]", compact(value)) if clause]
    refers = [clause for clause in clauses if phrase("items_reference").search(clause)]
    if not refers or any(clause not in refers and not phrase("items_none").search(clause) for clause in clauses):
        return []
    return [_issue(check["status"], check["reason"].format(value=_clip(normalize(value))), _slot_value_regions(view, "items"), check["question"])]


def _check_law_retention(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    slot = view.slots.get("retention_period")
    if not slot:
        return []
    value = slot.get("value", "")
    regions = _slot_value_regions(view, "retention_period")
    issues: list[dict[str, Any]] = []
    gaps = retention_gaps(value)
    if gaps:
        reasons = check["reasons"]
        if gaps == ["기산점"] and not phrase("law_reference").search(compact(value)) and not phrase("specific_law").search(compact(value)):
            kind = "period_only"
        elif gaps == ["기산점"]:
            kind = "law_without_start"
        else:
            kind = "law_missing"
        # A형 안내문·안내문 전환 대상은 시행령 제17조제3항(동의 서면의 중요한 내용)이 아니라 점검 기준으로 인용하고 권고 문체로 쓴다(2026-12-02 사용자 결정)
        convert = context_of(view)["notice_kind"] == "convert"
        audience = "notice" if view.type == "A" or convert else "consent"
        why = reasons.get(f"{kind}_{audience}") or reasons[kind]
        cites = reasons.get("cites") or {}
        # B·C형 동의 블록 근거(외부 감사 S2-16·CMN-F05): 제3자 제공이면 법 제17조제2항제4호, 아니면 제15조제2항제3호
        basis = (cites.get("consent_basis") or {}).get("third_party" if context_of(view)["third_party"] else "default", "")
        if kind == "law_missing":
            why = why.format(missing=", ".join(GAP_LABELS[name] for name in gaps), basis=basis)
        reason = f"보유기간이 불명확합니다 — {why} {reasons['examples']}"
        # 안내문으로 바꿀 블록: 법령 보존은 수집 근거가 아니라 파기 예외(양호 HTML 보완 문구와 같은 조문, 2차 의견 10)
        storage = bool(reasons.get("notice_storage")) and convert and any(is_law_only(part) for part in re.split(r"\s*또는\s*", value))
        cite = (cites.get(audience) or {}).get(kind)
        if cite and audience == "consent":
            cite = cite.format(basis=basis)
        if cite and convert and kind != "period_only" and not storage and cites.get("convert_storage"):
            cite = f"{cite}, {cites['convert_storage']}"
        if cite:
            reason += f" (근거: {cite})"   # 2차 의견 20
        if storage:
            reason += " " + reasons["notice_storage"]
        issues.append(_issue(check["status"], reason, regions))
    unspecified = (check.get("reasons") or {}).get("unspecified")
    if unspecified:
        # 보유기간 판정 표의 두 유형(2026-12-12 사용자 결정 D). A형 안내는 처리방침 공개로 갈음할 수 있어 확인필요(S3-08과 같은 원리)
        reasons = check["reasons"]
        convert = context_of(view)["notice_kind"] == "convert"
        audience = "notice" if view.type == "A" or convert else "consent"
        basis = ((reasons.get("cites") or {}).get("consent_basis") or {}).get("third_party" if context_of(view)["third_party"] else "default", "")
        cite = ((reasons.get("cites") or {}).get(audience) or {}).get("period_only")
        for kind in dict.fromkeys(kind for _, kind in retention_unspecified_parts(value)):
            if kind == "no_sign":
                issues.append(_issue("needs_review", f"{unspecified[kind].format(value=_clip(normalize(value)))} {reasons['examples']}", regions, question=unspecified["no_sign_question"], code=kind))
                continue
            if kind == "open_ended":   # 영구·무기한 보관(permanent_retention)과 같은 등급·근거 — 모든 유형
                issues.append(_issue(check["status"], f"보유기간이 불명확합니다 — {unspecified[kind]} {reasons['examples']} (근거: {unspecified['open_ended_cite']})", regions, code=kind))
                continue
            reason = f"보유기간이 불명확합니다 — {unspecified[kind]} {reasons['examples']}"
            if cite:
                reason += f" (근거: {cite.format(basis=basis) if audience == 'consent' else cite})"
            if view.type == "A":
                issues.append(_issue(unspecified["notice_status"], reason, regions, question=unspecified["notice_question"], code=kind))
            else:
                issues.append(_issue(check["status"], reason, regions, code=kind))
    achieved = check.get("purpose_achieved")
    if achieved:
        found = {kind for _, kind in purpose_achieved_kinds(value)}
        # 'undetermined'('목적 달성 시 파기', 대등 나열의 목적 달성 부분)는 양호 — 2026-12-12 사용자 결정(2026-11-19 '확인필요'를 바꿈)
        if "extra_period" in found:
            extra = achieved["extra_period"]
            issues.append(_issue(achieved["status"], extra["reason"], regions, question=extra["question"]))
    return issues


def _check_promotion_use(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """필수 동의 목적에 들어 있는 프로모션 처리의 성격(검수 기준).

    - 운영에 직접 필요한 범위(참여 접수·추첨·혜택 지급·문의 대응)이고 보유가 프로모션 종료·지급 완료에 묶이면 문제 없음
    - 광고·혜택 안내 발송, 타깃팅·성향 분석, 다른 프로모션 기획에 쓰면 마케팅 → 선택 동의로 분리해야 함
    - 참여 이력 '관리'인데 보유기간이 프로모션과 무관(예: 회원 탈퇴 시까지)하면 장기 보관·재활용 여부 확인필요
    """
    purpose = compact(" ".join(view.slots.get(name, {}).get("value", "") for name in ("purpose", "provision_purpose")))
    if not phrase("promotion").search(purpose):
        return []
    regions = _slot_value_regions(view, "purpose") or ([view.header] if view.header else [])
    if phrase("promotion_marketing").search(_promoted(purpose)):
        return [_issue(check["status"], "필수 동의 목적에 프로모션 이력을 광고 발송·타깃팅·성향 분석 등 마케팅에 활용하는 내용이 들어 있습니다. 마케팅 목적은 필수 동의에서 빼고 별도의 선택 동의로 받아야 합니다.", regions)]
    if phrase("promotion_history").search(purpose) and not phrase("promotion_bounded_retention").search(compact(view.slots.get("retention_period", {}).get("value", ""))):
        return [_issue("needs_review", "필수 동의 목적에 '프로모션 참여 이력 관리'가 있으나 보유기간이 프로모션 종료·혜택 지급 완료에 묶여 있지 않습니다. 참여 접수·추첨·혜택 지급 등 운영에 필요한 범위면 문제없지만, 이력을 계속 쌓아 다른 마케팅에 재활용하면 선택 동의 대상입니다.",
                       regions, question="프로모션 참여 이력을 해당 프로모션 운영(접수·추첨·지급·분쟁 대응) 외에 맞춤형 안내·타깃팅·다른 프로모션 기획에 활용합니까? 프로모션 종료 후 언제 파기합니까?")]
    return []


def _promoted(text: str) -> str:
    """CMN-05-03 의 마케팅 판단에 쓰는 목적 글(압축): 광고를 하지 않는다고 적은 절을 뺀다(DENIED-PURPOSE, 2026-12-24 사용자 지시 A-3). CMN-04-01 과 같은 부정 처리이고,
    '마케팅 목적 외로는 이용하지 않습니다'의 '마케팅 목적'은 남는다."""
    return without_denied_purpose(compact(text), "promotion_contact")


def _purpose_marketing(view: BlockView) -> bool:
    """필수 동의 목적(purpose·provision_purpose 슬롯)에 마케팅(홍보·판매 권유) 표현이 있는가 — 맞춤형 추천은 지운 뒤 본다(CMN-05-03 mandatory_marketing 과 같은 패턴)."""
    purpose = _promoted(" ".join(view.slots.get(name, {}).get("value", "") for name in ("purpose", "provision_purpose")))
    if not purpose:
        return False
    rest = phrase("personalized_recommendation").sub(" ", purpose)
    return any(phrase(name).search(rest) for name in ("marketing_use", "important_marketing", "promotion_marketing"))


def _check_mandatory_marketing(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """필수 동의 목적에 마케팅(광고 발송·타깃팅 등 홍보·판매 권유)이 섞였는가(2026-11-20 사용자 결정 Q1).

    '프로모션' 단어에 한정하지 않는다. 맞춤형 추천처럼 서비스 본질일 수 있는 목적(personalized)은 지운 뒤 보고,
    그것만 있으면 마케팅으로 단정하지 않고 확인필요다. 프로모션 이력의 마케팅 활용은 promotion_use 가 본다(중복 방지).
    """
    if view.type != "B":
        return []
    purpose = _promoted(" ".join(view.slots.get(name, {}).get("value", "") for name in ("purpose", "provision_purpose")))
    if not purpose or transaction_notice_only(view) or (phrase("promotion").search(purpose) and phrase("promotion_marketing").search(purpose)):
        return []
    regions = _slot_value_regions(view, "purpose") or _slot_value_regions(view, "provision_purpose") or ([view.header] if view.header else [])
    personalized = check.get("personalized") or {}
    personal = phrase(personalized["pattern"]) if personalized else None
    rest = personal.sub(" ", purpose) if personal else purpose
    found = [match.group(0) for name in check["patterns"] for match in [phrase(name).search(rest)] if match]
    original = " ".join(view.slots.get(name, {}).get("value", "") for name in ("purpose", "provision_purpose"))
    found = [original_of(original, item) for item in found]  # 인용은 원문(R4-1)
    if found:
        if "C-5" in view.case_ids and check.get("c5_note"):
            # 같은 블록을 C-5 Case 가 보면 C5-08 이 판정한다(같은 사실을 두 번 세지 않음, 외부 감사 S2-12, 2026-12-06 결정)
            return [_note(check["c5_note"].format(found=", ".join(dict.fromkeys(found))))]
        return [_issue(check["status"], check["reason"].format(found=", ".join(dict.fromkeys(found))), regions)]
    personal_hits = [original_span(original, match.start(), match.end()) for match in personal.finditer(purpose)] if personal else []
    if personal_hits:
        return [_issue(personalized["status"], personalized["reason"].format(found=", ".join(dict.fromkeys(personal_hits))), regions, personalized.get("question"))]
    return []


def names_marketing(text: str) -> bool:
    """문구가 홍보·판매 권유(마케팅) 영역을 가리키는가. 블록의 처리 영역(C-5)을 정하는 표지와 같다."""
    return _area_label("marketing", compact(text))


def marketing_and_others(text: str, check: Mapping[str, Any]) -> tuple[str | None, list[str]]:
    """목적 문구에서 (홍보·판매 권유 표현, 그 밖의 목적들). check: optional_marketing 점검의 어휘(CMN-05-03). 문구는 압축 텍스트의 일부다."""
    packed = _promoted(text)
    rest = phrase("personalized_recommendation").sub(" ", packed)
    marketing = next((match.group(0) for name in check["marketing"] for match in [phrase(name).search(rest)] if match), None)
    rest = phrase("marketing_support").sub(" ", packed)
    return marketing, [match.group(0) for name in check["others"] for match in phrase(name).finditer(rest) if not phrase("purpose_means").match(rest, match.end())]


def _check_optional_marketing(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """선택(C형) 동의 하나에 홍보·판매 권유 목적과 다른 처리 목적이 섞였는가(OPT-MKT-BUNDLE, 2026-12-13 사용자 결정 — 법 제22조제1항제7호).

    - 마케팅: 목적·제공 목적 칸 또는 제목의 마케팅 표현(맞춤형 추천·콘텐츠는 마케팅으로 단정하지 않으므로 지운 뒤 본다).
    - 다른 목적: 목적·제공 목적 칸의 other_purpose·계약 이행·요청 응대·법령상 의무. 마케팅 자체의 분석·기획(marketing_support)과
      뒤 목적의 수단(purpose_means)은 세지 않는다. 어휘에 없는 목적은 판단하지 않는다(지적하지 않음).
    - 목적마다 그 목적만 가리키는 동의 단위가 따로 있으면 묶음이 아니다(CONSENT-COVER 와 같은 원리)."""
    if view.type != "C":
        return []
    slots = [slot for name in ("purpose", "provision_purpose") for _, slot in _table_slots(view, name)]
    original = " ".join(slot["value"] for slot in slots)

    def marketing_in(text: str) -> str | None:   # 필수 동의 속 마케팅(mandatory_marketing)과 같은 패턴 — '이벤트 안내' 단독은 홍보·판매 권유로 단정하지 않는다
        return marketing_and_others(text, check)[0]

    def others_in(text: str) -> list[str]:
        return marketing_and_others(text, check)[1]

    source = next((text for text in (original, view.header_text) if marketing_in(text)), None)
    others = others_in(original)
    if source is None or not others:
        return []

    def hits(label: str) -> set[str]:
        return {name for name, found in (("marketing", marketing_in(label)), ("other", others_in(label))) if found}

    if not _uncovered(view, ["marketing", "other"], hits):
        return []
    regions = [region for slot in slots for region in _regions_of(view, slot)] or ([view.header] if view.header else [])
    shown = ", ".join(dict.fromkeys(original_of(original, item) for item in others))  # 인용은 원문(R4-1)
    return [_issue(check["status"], check["reason"].format(marketing=original_of(source, marketing_in(source)), other=shown), regions)]


def _check_specific_law(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    slot = view.slots.get("legal_basis")
    if not slot or slot.get("blank") or phrase("specific_law").search(compact(slot.get("value", ""))):   # 빈 칸은 require_slots 가 확인필요로 적는다(BLANK-CELL)
        return []
    return [_issue(check["status"], "(권고) 법적 근거가 '관계 법령' 수준으로만 적혀 있습니다. 근거 조항과 구체적인 법률명(예: 전자상거래법, 근로기준법, 의료법)을 함께 적는 것을 권고합니다.", _slot_regions(view, "legal_basis"))]


def _small_bold_only(region: Region) -> bool:
    """기준선보다 분명히 작은 줄(크기비 ≤ emphasis.small_text_scale_max)인데 강조 신호가 굵기뿐(밑줄·색·크기 없음)인가.
    작은 글씨는 획 두께가 글자 크기만큼 줄지 않아 보통 굵기도 굵게 잡힐 수 있어(실측: web_cathay_partner_01 '제공하는 항목' 0.846·획 1.20,
    mobile_chanel_membership '제공받는 자'(굵음) 0.846·획 1.21 — 수치로 가를 수 없음) 과잉 강조 지적에는 세지 않는다(2026-11-25, SMALL-TEXT-BOLD).
    강조 누락 판정에서는 지금처럼 강조로 인정한다(두 방향 모두 계측이 불확실하면 미흡을 내지 않는다). 사람이 고친 영역은 고친 값을 따른다."""
    features = region.get("visual_features", {})
    if region.get("corrected"):
        return False
    scale = features.get("font_scale_ratio")
    limit = config.thresholds()["emphasis"].get("small_text_scale_max", 0.0)
    return scale is not None and scale <= limit and not (features.get("has_underline") or features.get("color_highlight") or features.get("is_larger"))


def purpose_may_be_emphasized(view: BlockView) -> bool:
    """목적 칸이 강조가 허용되는 칸인가: 홍보·판매 권유 목적(시행령 제17조제3항제1호), 제공받는 자의 이용 목적(제4호).
    과잉 강조 점검(over_emphasis)과 강조 기준선 표본(pipeline.baseline_prose, BASELINE-MARKETING-PURPOSE 2026-12-21)이 같은 판단을 쓴다."""
    return "marketing" in view.areas or bool(PURPOSE_ALIAS_AREAS & set(view.areas))


def _bold_beside_items(view: BlockView) -> list[Region]:
    """표에서 항목 칸은 보통 글씨인데 일반 목적 칸의 모든 줄이 항목 칸보다 굵으면 그 목적 칸 줄(VALUE-CELL-COMPARE, 2026-12-22).
    값이 한두 줄뿐인 표는 굵은 칸이 본문 기준선을 차지하므로 같은 표의 값 칸끼리 견준다. 글자 크기가 다르거나 계측할 수 없으면 보지 않는다."""
    from app.services.slot_detector import label_of

    cells = {}
    for name in ("purpose", "items"):
        members = _slot_regions(view, name)
        if len(members) < 2 or view.slots[name].get("layout") == "sentence" or view.slots[name].get("source") != "automatic" or not label_of(members[0]["text"]):
            return []   # 라벨 칸과 값 칸이 따로 있는 표만
        cells[name] = _slot_value_regions(view, name)
        if any(region.get("corrected") or not emphasis_measurable(region) or not region.get("visual_features", {}).get("stroke_density") for region in cells[name]):
            return []
    if any(value_emphasized([region]) for region in cells["items"]):
        return []
    height = statistics.median(region["visual_features"]["font_height_px"] for region in cells["items"])
    stroke = max(region["visual_features"]["stroke_density"] for region in cells["items"])
    limit = config.thresholds()["emphasis"]["stroke_density_ratio_min"]
    same_size = all(abs(region["visual_features"]["font_height_px"] - height) <= height * VALUE_CELL_SIZE_TOLERANCE for region in cells["purpose"])
    bold = all(round(region["visual_features"]["stroke_density"] / stroke, 4) >= limit for region in cells["purpose"])
    return cells["purpose"] if same_size and bold else []


def general_items(view: BlockView) -> list[Region]:
    """강조 대상이 아닌 일반 항목 칸의 영역. 민감정보·고유식별정보가 적힌 항목 칸은 강조 대상이라 빈 목록이다.
    과잉 강조 점검과 짧은 화면의 기준 색(layout_cluster.apply_unit_emphasis)이 같은 판단을 쓴다."""
    items = view.slots.get("items")
    if not items or phrase("important_identifiers").search(_special_text(compact(items.get("value", "")))):
        return []
    return _slot_value_regions(view, "items")


def _check_over_emphasis(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """강조 대상(시행령 제17조제3항)이 아닌 내용을 강조하면 중요한 내용이 구분되지 않는다."""
    candidates = []
    if not purpose_may_be_emphasized(view):
        candidates.append(("purpose", "수집·이용 목적"))
    if general_items(view):
        candidates.append(("items", "개인정보 항목"))
    flagged = []
    for name, label in candidates:
        regions = _slot_value_regions(view, name)
        regions = [region for region in regions if not _one_letter(region)] or regions
        if regions and all(value_emphasized([region]) and not _small_bold_only(region) for region in regions):
            flagged.append((label, regions))
    if not flagged and not purpose_may_be_emphasized(view):
        bold = _bold_beside_items(view)
        if bold:
            flagged.append(("수집·이용 목적(표의 항목 값 칸과 비교해 굵음)", bold))
    if not flagged:
        return []
    return [_issue(check["status"], "강조 대상이 아닌 내용이 강조 표시되어 있습니다: " + ", ".join(label for label, _ in flagged) + ". 일반 내용까지 강조하면 중요한 내용이 구분되지 않을 수 있어, 법정 중요 내용(보유기간, 제공받는 자와 그 이용 목적, 민감·고유식별정보 항목, 홍보·판매 권유 연락) 위주로 강조할 것을 권고합니다.", [region for _, regions in flagged for region in regions])]


def _check_recipient_retention_label(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    regions = _slot_regions(view, "retention_period")
    if not regions or view.slots["retention_period"].get("source") == "manual":
        return []
    label = compact(regions[0]["text"]).split(":")[0]
    if phrase("recipient_scope").search(label):
        return []
    # 외부 감사 S3-18(2026-12-06 결정): 미흡은 유지하되 의무 표현 대신 명확성 권고로 — 법 제17조제2항제4호는 알릴 내용을 정할 뿐 라벨 문구를 정하지 않는다
    return [_issue(check["status"], "제3자 제공 동의의 보유기간 라벨이 '제공받는 자의 보유·이용 기간'이 아니어서, 제공하는 회사의 보유기간인지 제공받는 자의 보유기간인지 분명하지 않습니다. "
                   "법 제17조제2항제4호가 알리게 하는 것은 제공받는 자의 보유·이용 기간이므로 라벨을 '제공받는 자의 보유·이용 기간'으로 바꿀 것을 권고합니다(명확성 권고(검수 기준)).", [regions[0]])]


def _notice_value_ids(view: BlockView) -> set[str]:
    """고지 칸(항목·목적·보유기간·제공받는 자·제공 목적, fragments.substantive_slots)의 값 영역 id. 표가 둘 이상이면 표마다."""
    names = config.patterns()["fragments"]["substantive_slots"]
    slots = [view.slots.get(name) for name in names] + [table.get(name) for table in view.tables for name in names]
    ids: set[str] = set()
    for slot in slots:
        if not slot:
            continue
        regions = _regions_of(view, slot)
        ids.update(region["id"] for region in (regions if slot.get("layout") == "sentence" or len(regions) < 2 else regions[1:]))   # 라벨 셀 제외(_slot_value_regions 와 같음)
    return ids


def _statement_lines(view: BlockView) -> list[tuple[Region, str]]:
    """제목과 동의 문구 줄('…에 동의합니다', '…동의'). C5-01 묶음 판단은 이 줄에서만 한다(배치 4 Q1).
    고지 칸 값 줄의 '동의' 표현('…수신 동의 여부')은 처리하는 정보·목적의 설명이지 동의 문구가 아니다(SLOT-VALUE-NOT-STATEMENT, 2026-12-20 사용자 지시).
    단 '…에 동의합니다.'처럼 동의 문장으로 끝나는 줄은 칸 값의 이어짐으로 묶였어도 동의 문구다(마지막 칸 아래 동의 문장이 값에 붙는 경우)."""
    statement = phrase("consent_statement")
    sentence = re.compile(config.patterns()["fragments"]["consent_statement"])
    values = _notice_value_ids(view)
    return [(region, text) for region, text in view.lines
            if region is view.header or (statement.search(text) and (region["id"] not in values or sentence.search(text)))]


def _marketing_in_statements(view: BlockView) -> bool:
    text = phrase("personalized_recommendation").sub(" ", "".join(text for _, text in _statement_lines(view)))
    return bool(phrase("marketing_use").search(text))


def _purpose_ad_transmission(view: BlockView) -> list[Region]:
    """처리(수집·이용) 동의 목적 칸의 광고 전송 문구가 있는 값 영역(PURPOSE-AD-TRANSMIT, 2026-12-19 사용자 결정 — C5-01 보완·C5-02 목적 칸).
    처리 동의 = 목적 칸과 항목·보유기간 칸 중 하나 이상이 있는 동의. 표가 둘 이상이면 표마다 본다."""
    if not any(name in view.slots for name in ("items", "retention_period")):
        return []
    found: list[Region] = []
    for _, slot in _table_slots(view, "purpose"):
        if phrase("ad_transmission").search(compact(slot.get("value", ""))):
            regions = _regions_of(view, slot)
            found.extend(regions if slot.get("layout") == "sentence" or len(regions) < 2 else regions[1:])
    return found


def _reception_only_items(view: BlockView) -> str:
    """항목 칸의 항목이 모두 광고 수신 동의 기록이면 그 값(원문), 아니면 ''(ITEMS-RECEPTION-ONLY, 2026-12-20 사용자 결정 A3).
    괄호 안 매체('(이메일)'·'(SMS/MMS, push)')와 항목 표지('(선택)')는 지우고 쉼표로 나눈 항목마다 광고 수신 표지(_ad_label)를 본다."""
    value = view.slots.get("items", {}).get("value", "")
    packed = re.sub(r"\([^)]*\)|\[[^\]]*\]", "", compact(value))
    parts = [part for part in re.split(r"[,·/]", packed) if part]
    return normalize(value) if parts and all(_ad_label("ad_reception", part) for part in parts) else ""


def _reception_separate(view: BlockView) -> bool:
    """광고 수신 동의를 이 동의와 따로 받는가: 같은 화면의 다른 광고 수신 동의 블록, 이 블록 안 동의 단위가 둘 이상이고 그중 수신 동의 라벨이 있음,
    또는 '수신 동의는 아래에서 따로 받습니다' 같은 안내 문장(배치 4 — 본문 설명은 묶음의 근거로 쓰지 않음이 남는 범위)."""
    if any(is_ad_reception(other) for other in _screen_views() if other is not view and not other.is_master):
        return True
    units = _consent_units(view)
    if len(units) >= 2 and any(_ad_label("ad_reception", label) for label in units):
        return True
    return any(phrase("reception_elsewhere").search(text) for _, text in view.lines)


def _check_bundled_marketing(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """개인정보 마케팅 활용 동의(법 제22조제1항제7호)와 광고성 정보 수신 동의(정보통신망법 제50조제1항)를 한 동의로 묶었는가(배치 4 Q1·Q2)."""
    if check.get("night_header"):
        if any(night_mention(compact(title), check["night_header"]) for title in [view.header_text, *view.context_titles] if title):
            return [_issue("not_applicable", check["night_reason"], [view.header] if view.header else [])]  # 야간 전용 동의(2차 의견 16)
    if check.get("transaction") and transaction_notice_only(view):
        return [_transaction_issue(view, check)]
    lines = _statement_lines(view)
    joined = "".join(text for _, text in lines)
    # 광고 수신 판정은 C5-02(is_ad_reception)와 같은 표지로 — '마케팅 정보 수신' 같은 넓은 표지 포함(외부 감사 S4-02, C5-01-TITLE)
    received = phrase("ad_reception").search(joined) or (phrase("ad_reception_broad").search(joined) and not _transaction_words_only(joined))
    regions = [region for region, _ in lines]
    single = bool(_uncovered(view, ["marketing_use", "ad_reception"], _hits_of(["marketing_use", "ad_reception"], _ad_label)))   # 각각 그것만 가리키는 단위(CONSENT-COVER, 재감사 R-02·NEW-03)
    if lines and received and _marketing_in_statements(view):
        return [_issue(check["status"], check["reason"], regions)] if single else []
    # C5-01 보완(PURPOSE-AD-TRANSMIT, 2026-12-19 사용자 결정): 처리 동의 목적 칸의 광고 전송 + 광고 수신 동의를 따로 받지 않음 → 한 동의로 받음
    transmit = _purpose_ad_transmission(view)
    if transmit and check.get("purpose_reason") and not _reception_separate(view):
        quote = " / ".join(normalize(region["text"]) for region in transmit)[:60]
        items = _reception_only_items(view)
        if items:   # 항목 칸이 수신 동의 기록뿐 — 수신 동의를 따로 받는지 캡처로 알 수 없다(ITEMS-RECEPTION-ONLY, 2026-12-20 사용자 결정 A3)
            return [_issue("needs_review", check["items_reception_reason"].format(quote=quote, items=items[:40]), transmit, check.get("items_reception_question"), code="bundled_marketing_items_reception")]
        return [_issue(check["status"], check["purpose_reason"].format(quote=quote), transmit, check.get("purpose_question"), code="bundled_marketing_purpose")]
    if not lines or not received:
        return []
    if phrase("personalized_recommendation").search(joined):
        if not single:
            return []
        return [_issue("needs_review", "'맞춤형 서비스' 안내와 광고성 정보 수신 동의가 하나의 동의로 묶여 있습니다. 맞춤형 서비스 안내가 홍보·판매 권유(마케팅)라면 개인정보 마케팅 활용 동의와 광고 수신 동의를 각각 받아야 합니다.",
                       regions, "맞춤형 서비스 안내가 재화·서비스의 홍보·판매 권유인지(그렇다면 마케팅 활용 동의와 광고 수신 동의를 구분하는지)")]
    if any(_marketing_in_statements(other) for other in _screen_views() if other is not view and not other.is_master):
        return []
    return [_issue("needs_review", "광고성 정보 수신 동의만 있고, 화면에서 홍보·판매 권유 목적의 개인정보 이용 동의(법 제22조제1항제7호)를 찾지 못했습니다. 두 동의는 근거 법률이 다른 별개의 동의입니다.",
                   regions, "홍보 목적의 개인정보 이용 동의(법 제22조제1항제7호)를 다른 곳에서 받는지", searched="screen", cause="marketing_consent_elsewhere")]


def _check_consignment_disclosure(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """위탁 업무 내용·수탁자의 공개(법 제26조제2항)와 홍보·판매 권유 위탁의 고지(같은 조 제3항)(배치 4 Q5)."""
    transfer = re.compile(config.patterns()["fragments"]["business_transfer"])
    if any(transfer.search(compact(text)) for _, text in view.lines) and not view.find(phrase("consign_task")):
        # 영업양도·합병 통지는 처리위탁이 아니다(법 제27조, 영 제29조 서면등) — A6-04 가 본다(외부 감사 S3-03)
        return [_issue("not_applicable", "영업양도·합병 등에 따른 개인정보 이전 통지 블록이라 처리위탁 공개 기준(법 제26조)을 적용하지 않습니다(이전 통지 사항은 A6-04가 점검).", [view.header] if view.header else [])]
    if view.find(phrase("consignee")) and view.find(phrase("consign_task")):
        return []
    header = [view.header] if view.header else []
    if "marketing" in view.areas or view.find(phrase("consign_promotion")):
        return [_issue(check["status"], "홍보·판매 권유 업무를 위탁하는 경우 위탁하는 업무의 내용과 수탁자를 정보주체에게 알려야 합니다(법 제26조제3항, 서면등의 방법). 화면에 수탁자 또는 위탁 업무 내용이 없습니다.",
                       header, "서면등의 방법(서면·전자우편·문자전송 등)으로 위탁하는 업무의 내용과 수탁자를 정보주체에게 알렸는지", missing=True)]
    return [_issue("not_applicable", "일반 처리위탁의 위탁 업무 내용과 수탁자는 개인정보 처리방침(홈페이지) 공개 사항이며, 동의·안내 화면에 적을 의무는 없습니다(법 제26조제2항, 영 제28조제2항).",
                   header, "홈페이지(개인정보 처리방침)에 위탁하는 업무의 내용과 수탁자(재수탁자 포함)를 지속적으로 게재하는지")]


def _recipient_fallback_lines(view: BlockView) -> list[tuple[Region, str]]:
    """제공받는 자 칸이 없을 때 대신 보는 '제공받는' 줄. 다른 슬롯 칸으로 잡힌 줄('제공받는 자의 보유 및 이용 기간: …' 같은 라벨)은 수령자가 아니다
    (RECIPIENT-ABSENT, 외부 감사 S6-03·S6-04, 2026-12-06)."""
    scope = phrase("recipient_scope")
    other = {region_id for name, slot in view.slots.items() if name != "recipient" for region_id in slot.get("region_ids", [])}
    return [(region, text) for region, text in view.lines if region is not view.header and region["id"] not in other and scope.search(text)]


def _recipient_value(view: BlockView) -> tuple[str, list[Region]]:
    """제공받는 자 칸의 값(없으면 '제공받는' 줄). C3-02 는 이 값에서만 본다(배치 4 Q6: 목적 줄의 '가맹점 등' 오탐 방지)."""
    slot = view.slots.get("recipient")
    if slot:
        return compact(slot.get("value", "")), _slot_regions(view, "recipient") or ([view.header] if view.header else [])
    lines = _recipient_fallback_lines(view)
    return "".join(text.split(":", 1)[-1] for _, text in lines), [region for region, _ in lines]


def _recipient_original(view: BlockView) -> str:
    """_recipient_value 의 원문(인용용, R4-1)."""
    slot = view.slots.get("recipient")
    if slot:
        return slot.get("value", "")
    return " ".join(region["text"].split(":", 1)[-1] for region, _ in _recipient_fallback_lines(view))


def _recipient_stripped(value: str) -> str:
    packed = compact(value)
    stripped = phrase("recipient_link").sub("", packed).strip(" .,:;·/()[]")
    return stripped if stripped == packed else re.sub(r"(?<=[가-힣]{2})(은|는)$", "", stripped)   # '제휴사는 홈페이지에서 확인'의 '제휴사는' → 유형만 적은 것(RECIPIENT-ELSEWHERE)


def subject_selected_recipient(value: str) -> bool:
    """제공받는 자가 정보주체가 고르는 대상인가(문의한 브랜드·신청한 제휴사 등, R2-c 2026-11-22). 양호 HTML 의 연락처 행 생략에도 쓴다(의견 14)."""
    return bool(phrase("recipient_subject_selected").search(_recipient_stripped(value)))


def _unnamed_recipients(value: str, kind: re.Pattern[str]) -> list[str]:
    """제공받는 자 칸에 나란히 적은 것 가운데 유형(kind)만 적힌 것(RECIPIENT-MIXED, 2026-12-27 사용자 지시).
    이름 뒤 괄호의 유형('늘봄카드(제휴사)')과 유형 뒤 괄호의 이름('제휴사(늘봄카드)')은 서로를 설명하는 말이라 특정된 것이다. 괄호 안이 주소·연락처뿐이면 이름이 아니다."""
    split = re.compile(r"(?:[,·/]|및|와|과|또는)(?![^()]*\))")
    unnamed = []
    for item in split.split(re.sub(r"\((주|유|재|사)\)", "㈜", value)):
        head, inner = re.fullmatch(r"(.*?)((?:\([^()]*\)?)*)", item.strip(" .:;)")).groups()
        names = [part for part in re.split(r"[(),·/]", inner) if part and not kind.search(part) and not phrase("recipient_contact").search(part)]
        if kind.search(head) and not names:
            unnamed.append(head)
    return unnamed


def _check_recipient_specificity(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """제공받는 자 특정(배치 4 Q6) + 외국 법인 표지면 국외 이전 확인 질의(2차 의견 18, 2026-12-01 결정).
    표지(check.foreign.pattern)가 제공받는 자 원문에 있으면: 미흡·위반은 그대로, 확인필요에는 질의를 붙이고, 지적이 없으면(적합) 확인필요로 둔다."""
    blank = _blank_issues(view, ["recipient"])
    if view.slots.get("recipient", {}).get("blank"):
        return blank   # 칸은 있으나 값이 비어 특정 여부를 볼 수 없다('찾지 못함'이 아니다, BLANK-CELL)
    issues = [*_recipient_specificity(view, check), *blank]
    foreign = check.get("foreign")
    if not foreign or not phrase(foreign["pattern"]).search(_recipient_original(view)):
        return issues
    if any(issue["status"] in ("violation", "deficient") for issue in issues):
        return issues
    if issues:
        return [{**issue, "question": [*as_list(issue.get("question")), foreign["question"]]} for issue in issues]
    _, regions = _recipient_value(view)
    return [_issue("needs_review", foreign["reason"], regions, foreign["question"], code="foreign_recipient")]


def _recipient_specificity(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    value, regions = _recipient_value(view)
    if not value:
        # 제공받는 자가 화면에 없으면 특정 여부를 볼 수 없다 — 빈 결과로 기본(적합·'특정되어 있습니다') 경로를 타지 않게 한다(RECIPIENT-ABSENT, S6-03·S6-04).
        absent = check.get("absent")
        if not absent:
            return []
        if view.has_detail_link:   # 목록 항목: 상세 화면에 있을 수 있다 — '찾지 못함'은 확인필요(목록 항목 원칙)
            elsewhere = " 상세 내용이 별도 화면('>'·'보기')에 있는 것으로 보입니다. 상세 화면 캡처를 함께 올려 점검하세요." if on_detail_screen(view) else ""
            return [_issue("needs_review", absent["reason"] + elsewhere,
                           [view.header] if view.header else [], absent.get("question"), code="recipient_absent", searched="block", cause=_detail_cause(view))]
        return [_issue(absent["status"], absent["reason"], [view.header] if view.header else [], absent.get("question"), code="recipient_absent", searched="block")]
    note = phrase("recipient_note")   # 표 아래의 '제휴사(주소)는 각 홈페이지에서 확인 …' — 표의 어느 칸 값에 붙어 읽혀도 받는 자를 다른 곳에서 확인하라는 안내다(RECIPIENT-MIXED)
    link, below = phrase("recipient_link"), phrase("recipient_address_below")
    has_note = bool(note.search("".join(text for _, text in view.lines)))
    has_link, value = bool(link.search(value)) or has_note, note.sub("", value)
    stripped = _recipient_stripped(value)
    if subject_selected_recipient(value):
        # 정보주체가 고르는 수령자(문의한 브랜드·신청한 제휴사 등)는 유형과 결정 기준만 적어도 양호(R2-c, 2026-11-22). '등'이 붙으면 범위가 넓어져 확인필요.
        if stripped.rstrip(" .").endswith("등"):
            return [_issue("needs_review", f"제공받는 자가 정보주체가 고르는 대상({original_of(_recipient_original(view), stripped)})으로 적혀 있으나 '등'이 붙어 범위가 넓어질 수 있습니다.", regions,
                           "제공받는 자가 정보주체가 선택한 대상에 한정되는지('등'에 다른 수령자가 포함되는지)")]
        return []
    vague = phrase("vague_recipient").search(stripped)
    parts = [part for part in re.split(r"[,·/()]|및|와|과|또는", stripped) if part]   # 유형 여러 개만 적은 것도 유형만 적은 것이다(RECIPIENT-TYPES, 2026-12-24)
    type_only = phrase("recipient_type_only").search(stripped) or (bool(parts) and all(phrase("recipient_type_only").search(part) for part in parts))
    unnamed = _unnamed_recipients(stripped, phrase("recipient_kind" if has_link else "recipient_type_only"))
    if has_link:   # 쉼표 없이 줄로 나눠 적은 것도 본다. 칸에 붙어 읽힌 다른 안내('제휴사 할인은 홈페이지에서 …')는 받는 자를 가리키는 말이 아니다
        rows = [(line, _recipient_stripped(line)) for line in (note.sub("", compact(region["text"])) for region in regions)]
        kinds = [kind for _, rest in rows for kind in _unnamed_recipients(rest, phrase("recipient_kind"))]
        if has_note or below.search(value) or any(link.search(line) and (not rest or rest in kinds) for line, rest in rows):
            unnamed += kinds
    if vague or type_only or unnamed or (has_link and not stripped):
        if has_link:
            return [_issue("needs_review", "제공받는 자를 링크·목록으로 안내하고 있습니다(통합 안내서: 제공받는 제3자를 확인할 수 있는 홈페이지 링크 등을 안내하는 것도 가능).",
                           regions, "링크·목록에 제공받는 자가 모두 이름(법인은 명칭)과 연락처로 특정되는지(목록 화면 캡처 첨부)")]
        original = _recipient_original(view)
        kinds = original_of(original, stripped) if type_only else ", ".join(original_of(original, kind) for kind in unnamed)   # 이름과 섞였으면 유형만 적힌 것
        reason = check["reason"] if vague else check["type_only_reason"].format(value=kinds)
        return [_issue(check["status"], reason, regions)]
    contact = phrase("recipient_contact")
    # 다른 슬롯(수집·제공 항목 등)의 값으로 쓰인 줄('연락처'·'주소'만 한 줄로 읽힌 항목)은 제공받는 자의 연락처 줄이 아니다(2026-11-25, CONTACT-LINE-ITEMS)
    other = {region_id for name, slot in view.slots.items() if name != "recipient" for region_id in slot.get("region_ids", [])}
    contact_lines = [region for region, text in view.lines if phrase("overseas_contact_line").search(text) and region["id"] not in other]
    if contact.search(below.sub("", value)) or contact_lines:   # '하단 주소에서 확인'의 '주소'는 연락처가 아니다
        return []
    return [_issue("needs_review", "제공받는 자의 연락처가 표시되지 않았습니다(표준 개인정보 보호지침 제7조제3항: \"그 성명(법인 또는 단체인 경우에는 그 명칭)과 연락처를 함께 알려야 한다\". 통합 안내서는 '바람직'으로 안내).",
                   regions, "제공받는 자의 연락처를 동의 화면 또는 처리방침 등에서 알리는지", searched="block")]


def _check_ad_message_labels(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """광고 메시지 자체의 표기(정보통신망법 제50조제4항, 시행령 별표6)(배치 4 Q7)."""
    header = [view.header] if view.header else []
    named = bool(view.find(phrase("sender_name"))) or any(phrase("ad_sender_after_mark").search(strip_carrier(text)) for _, text in view.lines)   # 통신사 표기 무시(R-09)
    unsubscribe = [(region, text) for region, text in view.lines if phrase("unsubscribe").search(text)]
    missing = [label for label, ok in (("전송자 명칭", named), ("수신거부 방법", bool(unsubscribe))) if not ok]
    issues = []
    if missing:
        issues.append(_issue(check["status"], "광고 메시지에 " + "·".join(missing) + "이(가) 없습니다(정보통신망법 제50조제4항, 시행령 별표6). 빠진 표기를 광고 메시지에 넣을 것을 권고합니다.", header, missing=True))
    if not view.find(phrase("ad_contact")):
        issues.append(_issue("needs_review", "전송자의 연락처(전화번호 또는 주소)가 보이지 않습니다. 발신번호가 연락처 기능을 하면 따로 적지 않아도 됩니다(불법스팸 방지 안내서 제8차 Q&A 06-04).",
                             header, "발신번호(회신번호)로 전송자에게 직접 연락이 닿는지", searched="block"))
    if unsubscribe:
        lines = [region for region, _ in unsubscribe]
        joined = "".join(text for _, text in unsubscribe)
        # 설정 메뉴 경로 안내뿐(전화번호·수신거부 버튼·링크 없음)이면 미흡(외부 감사 S4-06, 2026-12-07 — 배치 4 Q7 '확인필요'를 바꿈).
        if phrase("ad_unsubscribe_settings").search(joined) and not phrase("ad_unsubscribe_phone").search(joined) and not phrase("ad_unsubscribe_easy").search(joined):
            issues.append(_issue("deficient", "수신거부 방법이 앱·서비스 설정 메뉴 경로 안내뿐입니다. 광고에 수신거부 경로(설정 → 수신거부)만 안내하는 것은 수신거부를 어렵게 하는 행위에 해당합니다"
                                 "(불법스팸 방지 안내서 제8차 인쇄 54쪽). 문자 광고는 수신거부용 전화번호 또는 이를 갈음하는 쉬운 방식(53쪽), 전자우편은 본문의 [수신거부] 링크(50쪽), "
                                 "앱 푸시는 수신거부 버튼(54쪽)을 광고에 넣을 것을 권고합니다(정보통신망법 제50조제4항제2호, 시행령 별표6).", lines))
        email_only = view.find(phrase("media_email")) and not any(view.find(phrase(name)) for name in MEDIA if name != "media_email")
        if not view.find(phrase("ad_free")) and not email_only:
            issues.append(_issue("needs_review", "수신거부·수신동의 철회 시 수신자가 비용을 부담하지 않는다는 사실(무료)이 표시되지 않았습니다(시행령 별표6).",
                                 lines, "수신거부 방법이 무료이며 그 사실을 광고에 명시하는지", searched="block"))
    # 매체별 명시사항(시행령 별표6)은 캡처 한 장으로 제목·본문·끝부분을 모두 볼 수 없어 질의로만 남긴다(외부 감사 C-4-003 — 새 미흡 없음)
    asks = config.patterns().get("ad_media_questions") or {}
    if asks:
        email = view.find(phrase("ad_email_marker"))
        issues.append({**_note(asks["reason"]), "question": asks["email" if email else "other"]})   # 메모 + 질의: 판정·근거에 영향 없음
    return issues


def _statement_text(view: BlockView) -> str:
    """제목·동의 문구 줄과 팝업 제목(context_titles)의 압축 텍스트. '체크하는 줄·제목'의 범위(R2-c 기준 1)."""
    return compact("".join([*(text for _, text in _statement_lines(view)), *view.context_titles]))


def is_ad_reception(view: BlockView) -> bool:
    """광고성 정보 수신 동의 블록인가(R2-c, 2026-11-22). 제목·동의 문구 줄·팝업 제목에서만 본다.
    회원 등급 혜택·쿠폰 사용·구매 적립·이벤트 응모·주문·배송·재입고 알림 안내는 수신 동의가 아니다(사용자 지시 오탐 목록)."""
    if view.is_master or view.skip_reason or view.is_ad_only:
        return False
    text = _statement_text(view)
    if not (phrase("ad_reception").search(text) or phrase("ad_reception_broad").search(text)):
        return False
    return not _transaction_words_only(text) and not transaction_notice_only(view)


def transaction_notice_only(view: BlockView) -> bool:
    """받는 것이 거래·이용 알림뿐인 수신 동의인가. C-5 규칙과 CMN-04-01 이 모두 이 결과를 쓴다(TRANSACTION-ONLY, 2026-12-24 사용자 지시).
    동의 문구에서 거래 알림을 지우고 남은 글에 모호한 표현('정보'·'소식')도 없고 화면의 다른 줄에 광고 표지도 없어야 한다. 아니면 기존 기준(R2-c 기준 1)으로 본다."""
    text = _statement_text(view)
    if view.is_master or view.skip_reason or view.is_ad_only or not (phrase("ad_reception").search(text) and phrase("transaction_notice").search(text)):
        return False
    if phrase("ad_vague").search(phrase("transaction_notice").sub("", text)):
        return False
    lines = without_denied([(region, compact(line)) for region, line in view.lines], "marketing", view.wrapped_cells)   # 광고를 하지 않는다는 절은 광고 표지가 아니다(B-1)
    return not any(phrase("ad_sign").search(line) for _, line in lines)


def _transaction_issue(view: BlockView, check: dict[str, Any], hits: Sequence[Region] = ()) -> dict[str, Any]:
    """거래 알림뿐인 동의에서 광고 수신 동의를 전제로 한 지적 대신 내는 확인필요. 사유 앞부분과 질의는 모든 규칙이 같고 뒤(check.transaction)만 규칙마다 다르다."""
    cfg = config.patterns()["transaction_notice"]
    statements = [region for region, _ in _statement_lines(view)]
    quote = " / ".join(normalize(region["text"]) for region in statements)[:60] or view.header_text[:60]
    regions = list(hits) or statements or ([view.header] if view.header else [])
    return _issue("needs_review", cfg["reason"].format(quote=quote) + " " + check["transaction"], regions, cfg["question"], code="transaction_notice")


def _ad_reception_only(view: BlockView) -> bool:
    """광고성 정보 수신 동의(정보통신망법 제50조)만 받는 블록인가(AD-RECEPTION-CITE, 2026-12-13 사용자 결정).
    항목·보유기간·제공받는 자 칸이 있거나 제목·동의 문구에 마케팅 활용이 있으면 개인정보 처리 동의를 함께 받는 블록이라 법 제22조제2항이 그대로 근거다."""
    return is_ad_reception(view) and not _marketing_in_statements(view) and not any(name in view.slots for name in ("items", "retention_period", "recipient", "provision_purpose"))


def _named_sender(text: str) -> bool:
    if phrase("named_sender").search(text):
        return True
    generic = {"제휴사", "계열사", "파트너사", "당사", "회사", "제휴업체", "공동회원", "관계사", "그룹사", "고객님", "회원"}
    return any(match.group(1) not in generic for match in re.finditer(r"([가-힣A-Za-z0-9]{2,})의(행사|상품|광고|마케팅|프로모션|이벤트)", text))


def _check_ad_display(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """C5-02 기준 1·4(R2-c, 2026-11-22 사용자 결정)."""
    reasons = check["reasons"]
    statements = _statement_lines(view)
    regions = [region for region, _ in statements] or ([view.header] if view.header else [])
    if check.get("transaction") and transaction_notice_only(view):
        return [_transaction_issue(view, check)]
    if not is_ad_reception(view):
        # 처리(마케팅 활용) 동의만 있고 수신 동의 블록이 화면에 없으면 미흡 + 질의(위반은 단정하지 않음)
        if any(is_ad_reception(other) for other in _screen_views()):
            return []
        if _marketing_in_statements(view):
            return [_issue("deficient", reasons["processing_only"], regions, check["processing_question"], searched="screen")]
        # 목적 칸은 상세다(PURPOSE-AD-TRANSMIT, 2026-12-19 사용자 결정): 목적 칸에 광고 전송이 적힌 처리 동의는 광고 수신 사실을 담은 동의 —
        # 체크하는 줄·제목에 '광고'가 없고 상세에만 있으면 미흡(기준 1), 화면 어디에도 없으면 처리 동의만 있는 화면 미흡. 위반은 단정하지 않는다.
        if _purpose_ad_transmission(view) and not _reception_separate(view):
            word = phrase("ad_word")
            if not word.search(_statement_text(view)) and any(word.search(compact(text)) for _, text in view.lines):
                quote = " / ".join(normalize(region["text"]) for region, _ in statements)[:60] or view.header_text[:60]
                return [_issue("deficient", reasons["detail_only"].format(quote=quote), regions, check["processing_question"], code="ad_display_purpose")]
            return [_issue("deficient", reasons["processing_only"], regions, check["processing_question"], code="ad_display_purpose", searched="screen")]
        return []
    word = phrase("ad_word")
    # 사유 인용은 동의 문구 줄(수신 동의 표지·동의 문장)과 팝업 제목만(상태바 글자 등 블록 제목으로 잡힌 잡음 제외, 2026-11-22)
    consent_lines = [normalize(region["text"]) for region, text in statements if any(phrase(name).search(compact(text)) for name in ("consent_statement", "ad_reception", "ad_reception_broad"))]  # 인용은 원문(R4-1)
    quote = " / ".join([*consent_lines, *view.context_titles])[:60] or view.header_text[:60]
    issues: list[dict[str, Any]] = []
    if word.search(_statement_text(view)):
        pass  # 체크 줄·제목에 '광고' → 기준 1 적합
    elif any(word.search(compact(text)) for _, text in view.lines):
        issues.append(_issue("deficient", reasons["detail_only"].format(quote=quote), regions))
    else:
        on_screen = any(word.search(compact(text)) for other in _screen_views() if not other.is_master for _, text in other.lines)
        unseen = view.has_detail_link and not view.slots  # 목록 항목: 상세가 다른 화면에 있다
        if unseen:  # 목록 항목: 상세가 다른 화면이라 이 캡처로 확인할 수 없다
            issues.append(_issue("deficient", reasons["unseen_detail"].format(quote=quote), regions, searched="block"))
        elif on_screen:  # 같은 화면의 다른 항목(상세 펼침 등)에 '광고'가 있다
            issues.append(_issue("deficient", reasons["other_block"].format(quote=quote), regions, searched="block"))
        else:
            issues.append(_issue(check["status"], reasons["violation"].format(quote=quote), regions, missing=True))
    # 기준 4: 제휴사·계열사가 보내는 광고인데 전송자 명칭이 없음(상세가 보일 때만)
    body = compact("".join(text for _, text in view.lines))
    if view.slots and phrase("affiliate_sender").search(body) and not _named_sender(body):
        issues.append(_issue("deficient", reasons["sender"], regions, searched="block"))
    # 8차 안내서 14쪽·Q&A 02-08: 전송매체 유형도 알린 뒤 동의(2026-12-02 결정 D3 (a)). 매체 어휘가 하나도 없으면 확인필요 + 질의.
    media = check.get("media")
    if media and not _media_found(view):   # 항목 칸의 연락처는 매체 고지가 아니다(2026-12-22 사용자 결정, C5-03 과 같은 판단)
        unseen = view.has_detail_link and not view.slots
        issues.append(_issue("needs_review", media["unseen_reason" if unseen else "reason"], regions, media["question"], code="media_missing", searched="block", cause=DETAIL_SCREEN if unseen else None))
    return issues


def _unsubscribe_method(view: BlockView, index: int, text: str) -> str:
    """index 번째 줄이 수신거부·철회 방법을 말하면 그 글(줄 또는 이어진 문장, 압축), 아니면 ''. '언제든지 철회할 수 있습니다'처럼 할 수 있다는 사실만 말하는 절과
    '수신의 변경'처럼 거부라고 적지 않은 말은 같은 문장에 수단(경로·연락처·버튼)이 있을 때만 방법이다(WITHDRAW-FACT, 2026-12-24 · UNSUB-CHANGE, 2026-12-26
    사용자 지시). 문장은 고지 칸·라벨이 아닌 앞뒤 두 줄까지 이어 본다."""
    from app.services.slot_detector import _split_inline, label_of
    fact, unsubscribe, change = phrase("unsubscribe_fact"), phrase("unsubscribe"), phrase("unsubscribe_change")
    if unsubscribe.search(fact.sub("", text)):
        return text
    if not unsubscribe.search(text) and not change.search(text):
        return ""
    fields = _notice_value_ids(view)

    def prose(position: int) -> bool:
        region = view.lines[position][0]
        if region is view.header or label_of(region["text"]) or _split_inline(region["text"]):
            return False
        # 고지 칸 값의 이어짐으로 묶인 줄이라도 뒤로 이어지는 글('…링크를 누르면', '…누리집에서')이면 값이 아니라 문장의 앞부분이다
        return region["id"] not in fields or bool(re.search(r"(면|에서|으로|통해|하여)$", compact(region["text"])))

    ended = re.compile(r"([.?!。]|[다요음함])$")
    first = last = index
    while index - first < 2 and first > 0 and prose(first - 1) and not ended.search(compact(view.lines[first - 1][1])):
        first -= 1
    while last - index < 2 and last + 1 < len(view.lines) and prose(last + 1) and not ended.search(compact(view.lines[last][1])):
        last += 1
    joined = "".join(text if position == index else compact(view.lines[position][1]) for position in range(first, last + 1))
    return next((sentence for sentence in re.split(r"(?<!\d)[.?!。]", joined) if (fact.search(sentence) or change.search(sentence)) and phrase("unsubscribe_means").search(sentence)), "")


def _may_bring_ads(view: BlockView) -> bool:
    """광고를 받게 되는 동의인가, 또는 그럴 수 있는가(SCOPE-UNSUB, 2026-12-27 사용자 지시). 광고 수신 동의이거나, 알림·정보의 수신 동의라고 적었거나,
    목적 칸이나 본문에 광고를 보낸다고 적은 처리 동의이면 참이다. 항목 칸의 '문자'·'이메일'과 보내지 않는다고 적은 절은 세지 않는다."""
    if is_ad_reception(view) or phrase("ad_reception").search(_statement_text(view)) or _purpose_ad_transmission(view):
        return True
    items = {region_id for region_id in view.slots.get("items", {}).get("region_ids", [])}
    lines = [(region, compact(text)) for region, text in view.lines if region["id"] not in items]
    texts = [*(text for _, text in without_denied(lines, "marketing", view.wrapped_cells)), compact(view.slots.get("purpose", {}).get("value", ""))]
    return any(phrase(name).search(text) for text in texts for name in ("ad_sent", "ad_transmission"))


def _check_unsubscribe_ease(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """C5-05 기준 2(R2-c): 수신거부·철회 방법이 쉽고 무료인가."""
    # 철회의 결과만 적은 절('동의를 철회하시면 …')은 방법이 아니다 — 그 절을 지우고도 방법 표지가 남는 줄만 본다(UNSUB-FACT, 2026-12-21)
    methods = [(region, text, _unsubscribe_method(view, index, phrase("unsubscribe_result").sub("", compact(text)))) for index, (region, text) in enumerate(view.lines)]
    lines = [(region, text) for region, text, method in methods if method]
    if not lines:
        return [_issue("needs_review", check["missing_reason"], [view.header] if view.header else [], missing=True, code="unsubscribe_missing", cause=None if on_detail_screen(view) or _may_bring_ads(view) else "unsubscribe_not_needed")]
    issues = []
    cost_lines = [(region, text) for region, text in lines if phrase("unsubscribe_cost").search(compact(text))]
    if check.get("transaction") and transaction_notice_only(view) and any(phrase(name).search(compact(text)) for name in ("unsubscribe_cost", "unsubscribe_complex") for _, text in lines):
        return [_transaction_issue(view, check)]   # 비용 부담·쉬운 수신거부 의무는 광고성 정보에 관한 것이다
    if cost_lines and check.get("cost_reason"):   # 수신자 비용 부담(외부 감사 CS-F03, 정보통신망법 제50조제6항)
        quote = " / ".join(normalize(region["text"]) for region, _ in cost_lines)[:60]
        issues.append(_issue("deficient", check["cost_reason"].format(quote=quote), [region for region, _ in cost_lines], code="unsubscribe_cost"))
    # 로그인·본인인증이 같은 문장의 다른 줄에 있어도 그 방법에 필요한 절차다(UNSUB-CHANGE)
    sentences = [method for _, text, method in methods if method and phrase("unsubscribe_complex").search(compact(text) + method)]
    complex_lines = [(region, text) for region, text, method in methods if method in sentences or (phrase("unsubscribe_complex").search(compact(text)) and any(compact(text) in sentence for sentence in sentences))]
    if complex_lines:
        quote = " / ".join(normalize(region["text"]) for region, _ in complex_lines)[:60]
        issues.append(_issue("needs_review", check["complex_reason"].format(quote=quote) + check.get("complex_cite", ""), [region for region, _ in complex_lines], check["complex_question"]))
    return issues  # 없으면 쉽고 무료인 방법 → 적합(pass)


def coupon_notice_lines(view: BlockView, kind: str = "violation") -> list[tuple[Region, str]]:
    """A7-01 기준 3: 동의 없는 알림으로 설명하는 쿠폰·이용 촉구 줄 중 kind(case_router.coupon_notice_kind)인 것."""
    return [(region, text) for region, text in view.lines if coupon_notice_kind(compact(text)) == kind]


def _check_coupon_notice(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """일방 제공·이용 촉구 → check.status(위반). 그런 줄이 없으면 이벤트 참여 보상 쿠폰 check.event, 그 밖의 쿠폰 check.unrequested(확인필요 + 질의, 결정 D1·D2 (b))."""
    lines = coupon_notice_lines(view)
    if lines:
        quote = " / ".join(normalize(region["text"]) for region, _ in lines)[:80]
        return [_issue(check["status"], check["reason"].format(quote=quote), [region for region, _ in lines])]
    for kind in ("event", "unrequested"):   # 결정 D1 (b)·D2 (b): 위반 대신 확인필요 + 명시적 신청 질의
        found = coupon_notice_lines(view, kind)
        if found and check.get(kind):
            quote = " / ".join(normalize(region["text"]) for region, _ in found)[:80]
            return [_issue("needs_review", check[kind]["reason"].format(quote=quote), [region for region, _ in found], check[kind].get("question"), code=f"coupon_{kind}")]
    return []


def _check_refusal_disadvantage(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """CMN-02-02 화면 기준 적합(2026-11-24 사용자 결정 8).

    거부권·불이익 문장(슬롯 값 = 줄바꿈된 문장 전체, 패턴 1.0.31)에서 거부 조건(condition) 뒤의 결과 절을 찾는다.
    - B형: 결과 절에 불이익 서술어(consequence)가 있고 그 앞의 대상이 일반어(vague_object)뿐이 아니면 적합.
    - C형: 제한 대상을 이 동의의 목적으로 한정('위 목적의 서비스')하면 적합(REFUSAL-OWN-PURPOSE, 2026-12-13 사용자 결정).
    - C형: 위 조건 + 결과 절이 블록의 처리 영역(general 제외) 어휘(areas 패턴)에 걸리면 적합(그 동의 기능에 한정).
    - C형: '거부해도 서비스 이용에 제한이 없습니다'도 적합이고, 뒤에 다른 제한이 있으면 그 제한을 같은 기준으로 본다(REFUSAL-UNRESTRICTED, 2026-12-26 사용자 결정).
    - 대상 불분명·다른 범주는 사유를 적은 확인필요. 거부권이 없거나 결과 절이 없으면 점검하지 않는다(기본 판정).
    - 강제 문구(선택 동의 거부로 본래 서비스 제한)·목록 항목·안내문 전환 대상은 점검하지 않는다(기존 규칙이 본다).
    적합이어도 실제성 질의(question)를 남긴다.
    """
    cfg = config.patterns()["refusal_disadvantage"]
    if not has_slot(view, "refusal_right") or context_of(view)["notice_kind"] == "convert":
        return []
    if view.has_detail_link and not _refusal_case_stated(view) and not any(has_slot(view, name) for name in config.patterns()["fragments"]["substantive_slots"]):
        return []  # 목록 항목: 상세가 다른 화면에 있다. 거부하는 경우를 직접 말한 고지가 이 자리에 적혀 있으면 그 문장으로 본다(REFUSAL-CASE-STATED)
    if view.type == "C" and any(_find_restriction(view, name) for name in ("coercion_hard", "coercion_soft_core")):
        return []  # 본래 서비스 제한(강제 문구)은 C1-02·C5-08 등 Case 규칙과 CMN-02-01 이 본다
    regions = [*_slot_regions(view, "refusal_right"), *_slot_regions(view, "disadvantage")] or ([view.header] if view.header else [])
    reasons = cfg["reasons"]
    # 거부권 + '거부해도 불이익이 없다'(NO-DISADVANTAGE, 2026-12-19 사용자 결정) · '거부하셔도 서비스를 이용하실 수 있습니다'(2026-12-26 사용자 지시) ·
    # '거부해도 서비스 이용에 제한이 없습니다'(REFUSAL-UNRESTRICTED, 2026-12-26 사용자 결정). 어느 고지든 뒤에 덧붙인 제한이 있으면 그 제한을 본다(REFUSAL-NEXT-LINE)
    harmless = rx("|".join(cfg[name] for name in ("no_disadvantage", "no_disadvantage_optional")) if view.type == "C" else cfg["no_disadvantage"])
    notices = {"no_disadvantage": _no_disadvantage_clause(view, harmless),
               "service_open": _no_disadvantage_clause(view, phrase("refusal_service_open")), "unrestricted": _unrestricted_service(view)}
    limit = next((added for _, added in notices.values() if added), None)
    for name, (stated, _) in notices.items():
        if stated and limit is None:
            alone = " " + reasons["case_stated"] if _refusal_case_stated(view) and not _refusal_right_written(view) else ""
            return [_issue("conforming", reasons[name].format(target=stated) + alone, regions, cfg["question"], code=f"refusal_{name}")]
    found = limit or _refusal_clause(view)
    if found is None:
        return []
    result, target, quoted = found[:3]
    shown = quoted.rstrip(". ")[:50]  # 인용은 원문(R4-1)
    own_clause = _own_purpose_clause(view)
    if own_clause:
        return [_issue("conforming", reasons["own_purpose"].format(target=own_clause), regions, cfg["question"], code="refusal_own_purpose")]
    if re.compile(cfg["vague_object"]).fullmatch(target):
        return [_issue("needs_review", reasons["vague"].format(target=shown), regions, reasons["vague_question"], code="refusal_vague")]
    if view.type == "B":
        if transaction_notice_only(view):
            return []   # 광고라고 단정하지 않으므로 '마케팅이 섞여 있다'고 적지 않는다. 기본 확인필요 그대로(TRANSACTION-ONLY)
        if "marketing" in view.areas or _purpose_marketing(view):
            # 필수 동의에 마케팅이 섞이면 '거부 시 이용 불가 = 정당한 고지'로 보지 않는다(외부 감사 S2-06, 2026-12-06 결정): 메모 + 기본 확인필요
            return [_note(reasons["b_marketing"], cause="refusal_marketing_mixed")]
        return [_issue("conforming", reasons["b_ok"].format(target=shown), regions, cfg["question"], code="refusal_concrete")]
    own, limited = _limited_areas(view, result)
    label = ", ".join(AREA_LABELS.get(name, name) for name in (limited or own)) or AREA_LABELS["general"]
    if limited:
        return [_issue("conforming", reasons["c_ok"].format(area=label, target=shown), regions, cfg["question"], code="refusal_limited")]
    if not own:   # 일반 수집·이용(C-1): 판별하지 않는다는 사실을 적는다(외부 감사 S2-26·CMN-F04)
        return [_issue("needs_review", reasons["general_only"].format(target=shown), regions, reasons["other_question"], code="refusal_other_category")]
    return [_issue("needs_review", reasons["other_category"].format(area=label, target=shown), regions, reasons["other_question"], code="refusal_other_category")]


def _limited_areas(view: BlockView, result: str) -> tuple[list[str], list[str]]:
    """(블록의 처리 영역(general 제외), 그중 불이익 결과 절의 어휘가 걸리는 영역) — C형 불이익이 그 동의 기능에 한정되는지(2026-11-24 결정 8)."""
    areas = config.patterns()["areas"]
    own = [name for name in view.areas if name != "general"]
    return own, [name for name in own if any(re.search(pattern, result) for pattern in areas[name]["patterns"]) or (name == "marketing" and phrase("promotion_received").search(result))]


def _refusal_sentences(view: BlockView) -> tuple[list[str], list[str]]:
    """거부권·불이익 슬롯 값(압축 문장, 원문). 같은 문장은 한 번만."""
    sentences, originals = [], []
    for name in ("refusal_right", "disadvantage"):
        slot = view.slots.get(name) or view.shared_slots.get(name) or {}
        value = compact(slot.get("value", ""))
        if value and value not in sentences:
            sentences.append(value)
            originals.append(slot.get("value", ""))
    if not sentences and _refusal_case_stated(view):   # '동의를 하지 않으셔도 …'처럼 문장 슬롯이 읽지 않은 고지: 그 줄부터
        lines, position = [text for _, text in view.lines], _refusal_case_at("".join(text for _, text in view.lines))
        first = next(index for index in range(len(lines)) if position < len("".join(lines[: index + 1])))
        originals = [" ".join(region["text"] for region, _ in view.lines[first:])]
        sentences = [compact(originals[0])]
    return sentences, originals


def _refusal_case_at(text: str) -> int | None:
    """거부하는 경우를 직접 말하면서 불이익·서비스 제한이 없다고(또는 서비스를 이용할 수 있다고) 밝힌 고지의 자리(압축 텍스트). 없으면 None."""
    cfg = config.patterns()["refusal_disadvantage"]
    found = (item for pattern in (rx(cfg["no_disadvantage"]), rx(cfg["no_disadvantage_optional"]), phrase("refusal_service_open"), phrase("refusal_unrestricted"))
             for item in pattern.finditer(text) if phrase("refusal_case").search(text, item.start(), item.end()))
    return min((item.start() for item in found), default=None)


def states_refusal_case(text: str) -> bool:
    """글이 거부하는 경우를 직접 말하는 고지를 담고 있는가(양호 HTML 이 거부권 [입력 필요] 를 둘지 정할 때도 쓴다)."""
    return _refusal_case_at(compact(text)) is not None


def _refusal_case_stated(view: BlockView) -> bool:
    """선택 동의가 '거부하셔도'·'동의하지 않으셔도'처럼 거부하는 경우를 직접 말하면서 불이익이나 서비스 제한이 없다고 밝혔는가 — 거부할 수 있다는 사실을 알린 것이다
    (REFUSAL-CASE-STATED, 2026-12-27 사용자 결정). 거부권 고지를 보는 모든 규칙이 has_slot 으로 이 판단을 쓴다. 필수 동의는 아니다."""
    if view.type != "C":
        return False
    texts = ["".join(text for _, text in view.lines), *(compact(slot.get("value", "")) for slot in view.shared_slots.values())]
    return any(states_refusal_case(text) for text in texts)


def _refusal_right_written(view: BlockView) -> bool:
    """거부해도 괜찮다는 고지와 따로, 동의를 거부할 수 있다는 문장이 있는가. '동의를 거부하셔도 …'의 '동의를 거부'와 '동의하지 않으셔도 … 이용하실 수 있습니다'는
    고지 자체다. '동의는 선택이며 거부하셔도 …'는 거부할 수 있다는 말이다(REFUSAL-MEANING). 적합 사유에 적을 말을 고르는 데만 쓴다."""
    source = view if any(name in view.slots for name in ("refusal_right", "disadvantage")) else view.shared_source or view
    text = ".".join(["".join(line for _, line in source.lines), *_refusal_sentences(view)[0]])
    return bool(phrase("refusal_right_named").search(text)) or any(
        not phrase("refusal_notice_itself").fullmatch(match.group()) for match in rx(config.patterns()["slots"]["refusal_right"]["sentence"]).finditer(text))


def _negated_spans(text: str) -> list[tuple[int, int]]:
    """부정된 제한·불이익의 자리. 부정 서술어('없'·'않') 뒤 어미까지만 — 'negation' 의 [가-힣]* 꼬리가 '없으나 … 받으실 수 없습니다'의 뒤 불이익까지 삼키지 않게."""
    negated = []
    for item in rx(config.patterns()["refusal_disadvantage"]["negation"]).finditer(text):
        core = min((index for index in (item.group().find("없"), item.group().find("않")) if index >= 0), default=len(item.group()))
        negated.append((item.start(), min(item.end(), item.start() + core + 4)))
    return negated


def _unnegated(pattern: re.Pattern[str], text: str, start: int, end: int, negated: Sequence[tuple[int, int]]) -> re.Match[str] | None:
    """text[start:end] 에서 부정된 자리(_negated_spans) 밖의 첫 일치."""
    return next((item for item in pattern.finditer(text, start, end) if not any(first <= item.start() < last for first, last in negated)), None)


Limit = tuple[str, str, str]   # 거부해도 괜찮다는 고지 뒤에 덧붙인 제한: (결과 절, 서술어 앞 대상, 원문)


def _no_disadvantage_clause(view: BlockView, notice: re.Pattern[str]) -> tuple[str | None, Limit | None]:
    """(거부권 문장 + '거부해도 불이익이 없다' 고지의 원문 인용(NO-DISADVANTAGE, 2026-12-19 사용자 결정), 그 뒤에 덧붙인 제한) — 둘 중 하나만. notice: 불이익이 없다는 고지
    (refusal_disadvantage.no_disadvantage) 또는 거부해도 서비스를 이용할 수 있다는 고지(phrases.refusal_service_open, 2026-12-26 사용자 지시).

    거부권·불이익 문장(이어 붙임)에 거부권 문장(slots.refusal_right.sentence)이 있고, notice 가 있으며,
    그 뒤(다음 줄까지, _added_limit)에 부정되지 않은 불이익 서술어가 없고, 그 앞에 거부 조건 뒤 대상이 있는 불이익('거부하시면 사은품을 받으실 수 없으며')이 없을 때.
    '거부 시 불이익:' 같은 라벨(조건 바로 뒤 '불이익', 대상 없음)은 불이익 문장이 아니다."""
    cfg = config.patterns()["refusal_disadvantage"]
    sentences, originals = _refusal_sentences(view)
    text, original = ".".join(sentences), " ".join(originals)
    if not text or not (rx(config.patterns()["slots"]["refusal_right"]["sentence"]).search(text) or _refusal_case_stated(view)):
        return None, None
    found = notice.search(text)
    if found is None:
        return None, None
    negated = _negated_spans(text)
    conditions = list(rx(cfg["condition"]).finditer(text))
    label_ends = {condition.end() for condition in conditions}
    real = [item for item in rx(cfg["consequence"]).finditer(text)
            if not any(start <= item.start() < end for start, end in negated) and item.start() not in label_ends]   # '거부 시 불이익:' 라벨(조건 바로 뒤, 대상 없음)은 빼고
    for item in real:
        if item.start() >= found.start():
            continue
        before = [condition for condition in conditions if condition.end() <= item.start()]
        if before and text[before[-1].end(): item.start()].strip(",") and "." not in text[before[-1].end(): item.start()]:
            return None, None   # 앞에 대상이 있는 실제 불이익
    passage = _refusal_passage(view)
    packed = compact(passage)
    seen = notice.search(packed)
    if seen is None:   # 사람이 고친 칸처럼 화면의 줄과 칸의 값이 다르면 칸의 값에서 본다
        passage, packed, seen = original, compact(original), notice.search(compact(original)) or found
    limit = _added_limit(view, passage, packed, phrase("refusal_notice_ending").match(packed, seen.end()).end())
    if limit or any(item.start() >= found.end() for item in real):
        return None, limit   # 불이익 없음 뒤에 다른 불이익
    return original_span(original, found.start(), len(text)).rstrip(". ")[:50] if len(sentences) == 1 else normalize(original)[:50], None


def _refusal_passage(view: BlockView) -> str:
    """거부권·불이익 문장부터 그 동의의 끝까지의 원문(다른 고지 칸의 줄은 뺀다). 문장 슬롯은 처음 찾은 문장만 담으므로, 그 뒤에 이어지는 '다만 …'까지 보려고 쓴다."""
    names = ("refusal_right", "disadvantage")
    own = {region_id for name in names for region_id in view.slots.get(name, {}).get("region_ids", [])}
    source = view if own else view.shared_source
    own = own or {region_id for name in names for region_id in view.shared_slots.get(name, {}).get("region_ids", [])}
    lines = [(region["id"], region["text"]) for region, _ in source.reading_order] if source else []
    start = next((index for index, (region_id, _) in enumerate(lines) if region_id in own), None)
    if start is None:
        return " ".join(_refusal_sentences(view)[1])
    other = {region_id for name, slot in source.slots.items() if name not in names for region_id in slot.get("region_ids", [])} - own
    return " ".join(text for region_id, text in lines[start:] if region_id not in other)


def _added_limit(view: BlockView, original: str, text: str, start: int) -> Limit | None:
    """거부해도 괜찮다는 고지(text[:start]) 뒤에 덧붙인 제한. text = compact(original).

    같은 문장의 나머지, 바로 다음 문장, 또는 '다만'·거부 조건으로 이어지는 문장에서 찾는다. 제한이 여럿이면 이 동의의 기능에 한정되지 않은 것이 먼저다."""
    cfg = config.patterns()["refusal_disadvantage"]
    negated, found = _negated_spans(text), []
    same_sentence = not text[:start].endswith("니다") and not text.startswith(".", start)   # '제한이 없으나 …'
    start += 0 if same_sentence else len(text[start:]) - len(text[start:].lstrip("."))
    for index, sentence in enumerate(re.finditer(r".+?(?:니다(?!만)[.]?|[.?!]|$)", text[start:])):
        first, last = start + sentence.start(), start + sentence.end()
        then = phrase("refusal_then").match(sentence.group())
        full = (same_sentence and index == 0) or then or rx(cfg["condition"]).search(sentence.group())
        if not full and index > int(same_sentence):
            continue
        predicate = _unnegated(rx(cfg["consequence"]) if full else phrase("refusal_limits"), text, first, last, negated)
        if predicate:
            begin = first + re.match(cfg["negation_joint"], sentence.group()).end()
            begin = max([begin, *(item.end() + text.startswith(",", item.end()) for item in rx(cfg["condition"]).finditer(text, begin, predicate.start()))])   # '거부 시' 뒤가 결과 절이다
            found.append((text[begin: last], text[begin: predicate.start()], original_span(original, begin, last)))
    return next((limit for limit in found if not _limited_areas(view, limit[0])[1]), found[0] if found else None)


def _unrestricted_service(view: BlockView) -> tuple[str | None, Limit | None]:
    """(선택 동의의 '거부해도 서비스 이용에 제한이 없습니다' 고지 원문, 그 뒤에 덧붙인 다른 제한) — 둘 중 하나만(REFUSAL-UNRESTRICTED, 2026-12-26 사용자 결정).

    거부하는 경우를 말하지 않은 '제한이 없습니다'에는 거부권 문장이 따로 있어야 한다(REFUSAL-CASE-STATED). 앞에 거부의 불이익이 적혀 있으면 이 고지로 판정하지 않는다(기존 결과 절 점검이 본다)."""
    if view.type != "C":
        return None, None
    cfg = config.patterns()["refusal_disadvantage"]
    original = _refusal_passage(view)
    text = compact(original)
    notice = phrase("refusal_unrestricted").search(text)
    right = rx(config.patterns()["slots"]["refusal_right"]["sentence"])
    if notice is None or (notice["condition"] and not (right.search(text[: notice.start()]) or right.search(text[notice.end():]) or _refusal_case_stated(view))):
        return None, None
    negated = _negated_spans(text)
    if any(_unnegated(rx(cfg["consequence"]), text, item.end() + 1, notice.start(), negated) for item in rx(cfg["condition"]).finditer(text, 0, notice.start())):
        return None, None
    limit = _added_limit(view, original, text, notice.end())
    if limit:
        return None, limit
    end = notice.end() if text[: notice.end()].endswith("니다") else notice.end() + re.match(r"[^.]*?(니다|(?=[.])|$)", text[notice.end():]).end()   # 인용은 그 문장 끝까지
    return original_span(original, notice.start(), end).rstrip(". ")[:50], None


def _refusal_clause(view: BlockView) -> tuple[str, str, str, int, int] | None:
    """거부권·불이익 문장에서 거부 조건(condition) 뒤의 결과 절: (결과 절, 서술어 앞 대상, 원문 인용, 문장 번호, 문장 안 결과 절 시작 위치).
    부정 서술어('제한이 없으나')는 불이익이 아니고, 그 뒤에 불이익이 따로 오면 그 뒷부분만 대상이다(4단계 NEG-RESTRICT)."""
    cfg = config.patterns()["refusal_disadvantage"]
    sentences, originals = _refusal_sentences(view)
    condition, consequence = re.compile(cfg["condition"]), re.compile(cfg["consequence"])
    negation, joint = re.compile(cfg["negation"]), re.compile(cfg["negation_joint"])
    for index, sentence in enumerate(sentences):
        for match in reversed(list(condition.finditer(sentence))):
            offset = match.end() + (len(sentence[match.end():]) - len(sentence[match.end():].lstrip(",")))
            rest = sentence[offset:]
            # 부정 서술어('제한이 없으나', '제한되지 않습니다')는 불이익이 아니다 — 그 뒤에 불이익이 따로 오면 그 뒷부분만 대상(4단계 NEG-RESTRICT)
            negated = [(item.start(), item.end()) for item in negation.finditer(rest)]
            predicate = next((item for item in consequence.finditer(rest) if not any(start <= item.start() < end for start, end in negated)), None)
            if predicate:
                start = max([end for _, end in negated if end <= predicate.start()], default=0)
                start += joint.match(rest[start:]).end()
                return rest[start:], rest[start: predicate.start()], original_span(originals[index], offset + start, len(sentence)), index, offset + start
    # '동의하셔야 가입이 가능합니다' — 동의하지 않으면 할 수 없다는 말이다(REFUSAL-RESULT-FORMS)
    for index, sentence in enumerate(sentences):
        only = phrase("refusal_only_if").search(sentence)
        if only:
            return only["result"], only["target"], original_span(originals[index], only.start(), len(sentence)), index, only.start("result")
    # '거부하셔도 서비스를 이용하실 수 있는 것은 아닙니다' — 거부하면 제한된다는 말이다(NOT-THE-CASE)
    for index, sentence in enumerate(sentences):
        limited = phrase("refusal_not_so").search(sentence)
        if limited:
            return limited["result"], limited["target"], original_span(originals[index], limited.start("result"), len(sentence)), index, limited.start("result")
    return None


def _own_purpose_clause(view: BlockView) -> str | None:
    """선택 동의 거부 시 제한 대상을 이 동의의 목적으로 문면에 한정한 결과 절의 원문('위 목적의 서비스 이용이 제한될 수 있습니다'). 아니면 None
    (REFUSAL-OWN-PURPOSE, 2026-12-13 사용자 결정 — 배치 1을 다듬음).

    - 결과 절의 대상 전체가 own_purpose 여야 하고('… 및 일부 서비스'는 아님), 그 절 뒤에 다른 불이익이 더 없어야 한다.
    - 가리키는 목적이 화면(목적·제공 목적 칸)에 있어야 하고, 그 목적이 본래 서비스(core_purpose)가 아니어야 한다.
    - 그 절 밖에 강제·제한 문구(coercion_*)가 하나라도 있으면 아니다(기존 점검이 판정)."""
    if view.type != "C":
        return None
    cfg = config.patterns()["refusal_disadvantage"]
    purpose = compact(" ".join(view.slots.get(name, {}).get("value", "") for name in ("purpose", "provision_purpose")))
    found = _refusal_clause(view) if purpose and not rx(cfg["core_purpose"]).search(purpose) else None
    if found is None:
        return None
    result, target, quoted = found[:3]
    consequence = rx(cfg["consequence"])
    predicate = consequence.match(result, len(target))
    if predicate is None or not rx(cfg["own_purpose"]).fullmatch(target) or consequence.search(result, predicate.end()):
        return None
    own = rx(f"(?:{cfg['condition']}),?(?:{cfg['own_purpose']})(?:{cfg['consequence']})")
    if any(view.find(_Unnegated(phrase(name), own)) for name in cfg["negatable"]):
        return None
    return quoted.rstrip(". ")[:50]


def _check_own_purpose_limited(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """선택 동의 거부 불이익을 이 동의의 목적으로 한정하면 적합 + 실제성 질의(C1-02·C2-02·C3-03·C4-04·C5-08·C6-02, _own_purpose_clause)."""
    quoted = _own_purpose_clause(view)
    if not quoted:
        return []
    regions = [*_slot_regions(view, "refusal_right"), *_slot_regions(view, "disadvantage")] or ([view.header] if view.header else [])
    return [_issue("conforming", check["reason"].format(target=quoted), regions, check.get("question"), code="refusal_own_purpose")]


def _check_core_guaranteed(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """선택 동의 거부 고지가 본래 서비스 보장을 밝히고 불이익을 그 동의 기능에 한정하면 적합(REFUSAL-CORE-GUARANTEED, 2026-12-14 사용자 결정 —
    decisions.md 2026-12-13). 배치 1 질의 '회원가입 등 본래 서비스는 이용 가능하다는 사실도 알리는지'에 화면이 답한 경우다.

    - C형만. 강제·제한 문구(부정 절 밖의 coercion_*)가 하나라도 있으면 보지 않는다(기존 forbid 점검이 판정).
    - 거부권·불이익 문장에 '거부해도 서비스(회원가입·구매 등) 이용에는 제한이 없다'(phrases.core_guaranteed)가 있고, 그 뒤에 따로 오는
      불이익(CMN-02-02 와 같은 결과 절 — 같은 문장의 부정 서술어 뒤 또는 뒤 문장 '다만, 거부 시 …')이 블록의 처리 영역(general 제외) 어휘에 걸릴 때만 적합.
    - 부정만 있고 불이익이 없거나, 부정 대상이 서비스가 아니거나('불이익은 없으나'), 불이익이 다른 기능이면 기본 판정 그대로.
    적합이어도 실제성 질의를 남긴다."""
    if view.type != "C" or any(_find_restriction(view, name) for name in config.patterns()["refusal_disadvantage"]["negatable"]):
        return []
    found = _refusal_clause(view)
    if found is None:
        return []
    result, target, quoted, index, start = found
    sentences, _ = _refusal_sentences(view)
    guarantee = phrase("core_guaranteed")
    # 보장 문장이 불이익 결과 절보다 앞에 있어야 한다(앞 문장, 또는 같은 문장에서 결과 절 시작 전에 끝남)
    if not any(match.end() <= (start if number == index else len(sentence))
               for number, sentence in enumerate(sentences[: index + 1]) for match in guarantee.finditer(sentence)):
        return []
    if re.compile(config.patterns()["refusal_disadvantage"]["vague_object"]).fullmatch(target):
        return []
    _, limited = _limited_areas(view, result)
    if not limited:
        return []
    label = ", ".join(AREA_LABELS.get(name, name) for name in limited)
    regions = [*_slot_regions(view, "refusal_right"), *_slot_regions(view, "disadvantage")] or ([view.header] if view.header else [])
    return [_issue("conforming", check["reason"].format(area=label, target=quoted.rstrip(". ")[:50]), regions, check.get("question"), code="refusal_core_guaranteed")]


def suggests_notice_document(finding: Mapping[str, Any]) -> bool:
    """양호 HTML 이 A형(안내) 문서를 기본 제안할 블록인가: CMN-01-01 이 안내문 전환 대상(사유 코드 notice_conversion)으로 미흡을 낸 블록(R4-1).
    사유 코드가 없는 옛 분석(API 0.4.8 전 저장분)만 사유 문구로 본다."""
    if finding.get("rule_id") != "CMN-01-01" or finding.get("status") != "deficient":
        return False
    if "reason_codes" in finding:
        return "notice_conversion" in finding["reason_codes"]
    return "안내문 형태" in (finding.get("reason") or "")  # 옛 저장분 호환


CHECKS: dict[str, Callable[[BlockView, dict[str, Any]], list[dict[str, Any]]]] = {
    "require_slots": _check_require_slots,
    "blank_cells": _check_blank_cells,
    "forbid": _check_forbid,
    "require": _check_require,
    "emphasis": _check_emphasis,
    "small_text": _check_small_text,
    "checkbox": _check_checkbox,
    "consent_control": _check_consent_control,
    "no_control": _check_no_control,
    "multi_area": _check_multi_area,
    "transfer_notice": _check_transfer_notice,
    "emphasis_dup_note": _check_emphasis_dup_note,
    "multi_area_dup_note": _check_multi_area_dup_note,
    "terms_bundle": _check_terms_bundle,
    "item_choice": _check_item_choice,
    "provision_unclear": _check_provision_unclear,
    "items_reference": _check_items_reference,
    "mandatory_type": _check_mandatory_type,
    "both": _check_both,
    "multi_media": _check_multi_media,
    "if_present": _check_if_present,
    "nonconsent_basis": _check_nonconsent_basis,
    "specific_law": _check_specific_law,
    "promotion_use": _check_promotion_use,
    "mandatory_marketing": _check_mandatory_marketing,
    "law_retention": _check_law_retention,
    "over_emphasis": _check_over_emphasis,
    "recipient_retention_label": _check_recipient_retention_label,
    "night_ad": _check_night_ad,
    "overseas_notice": _check_overseas_notice,
    "bundled_marketing": _check_bundled_marketing,
    "consignment_disclosure": _check_consignment_disclosure,
    "recipient_specificity": _check_recipient_specificity,
    "ad_message_labels": _check_ad_message_labels,
    "ad_display": _check_ad_display,
    "unsubscribe_ease": _check_unsubscribe_ease,
    "coupon_notice": _check_coupon_notice,
    "refusal_disadvantage": _check_refusal_disadvantage,
    "core_guaranteed": _check_core_guaranteed,
    "own_purpose_limited": _check_own_purpose_limited,
    "optional_marketing": _check_optional_marketing,
    "refusal_dup_note": _check_refusal_dup_note,
}


def _applicable(rule: dict[str, Any], spec: dict[str, Any] | None, views: Sequence[BlockView], case_ids: set[str]) -> tuple[list[BlockView], str]:
    """규칙이 적용되는 블록과, 적용 대상이 없을 때의 사유."""
    candidates = [view for view in views if not view.is_master and not view.skip_reason]
    when = (spec or {}).get("when", {})
    parent = rule["parent_id"]
    if parent in case_ids:
        selected = [view for view in candidates if parent in view.case_ids or (when.get("also") and _context_matches(view, when["also"]))]
        reason = f"{parent} Case 에 해당하는 동의·고지 블록이 화면에 없습니다."
    elif parent.startswith("SPAM"):
        if when.get("ad_message"):
            selected = [view for view in candidates if view.is_ad_message]
            reason = "광고성 정보 전송 메시지(‘(광고)’ 표기 문구)가 화면에 없습니다."
        else:
            selected = [view for view in candidates if "marketing" in view.areas or view.is_ad_message]
            reason = "마케팅·광고성 정보와 관련된 블록이 화면에 없습니다."
    else:
        selected = candidates
        reason = "적용 조건에 해당하는 블록이 화면에 없습니다."
    if not parent.startswith("SPAM"):
        # 광고 메시지 블록은 개인정보 처리 안내가 아니므로 SPAM 규칙만 평가한다(배치 4 Q8).
        selected = [view for view in selected if not view.is_ad_only]
    # 해당없음 사유는 대상 블록을 마지막으로 비운 단계의 것(외부 감사 S2-25 — 앞 단계에서 이미 비었으면 뒤 단계 사유로 덮지 않음)
    def narrow(kept: list[BlockView], why: str) -> None:
        nonlocal selected, reason
        if selected and not kept:
            reason = why
        selected = kept
    if when.get("types"):
        narrow([view for view in selected if view.type in when["types"]], f"{'/'.join(when['types'])}형 블록이 화면에 없습니다.")
    if when.get("only_areas"):
        narrow([view for view in selected if view.areas and set(view.areas) <= set(when["only_areas"])], reason)
    if when.get("unless_context"):
        narrow([view for view in selected if not _context_matches(view, when["unless_context"])], "적용 조건에 해당하는 블록이 화면에 없습니다(제3자 제공 블록에는 적용하지 않음).")
    if when.get("requires_control"):
        narrow([view for view in selected if view.controls or consent_input_of(view).initial in ("on", "off")], "체크박스 등 동의 컨트롤이 화면에서 탐지되지 않았습니다.")
    if when.get("fragment"):
        # 블록 줄에 표지가 있어야 적용(A6-04 영업양도·합병 — 외부 감사 S3-01, A6-BIZ-TRANSFER)
        mark = re.compile(config.patterns()["fragments"][when["fragment"]])
        if selected:   # 대상 블록이 있는데 표지가 없을 때만 그 사유(대상 블록이 아예 없으면 원래 사유)
            reason = when.get("fragment_reason", reason)
        selected = [view for view in selected if any(mark.search(compact(text)) for _, text in view.lines)]
    if when.get("a8_kind"):
        # A-8 통지의 종류(S3-04): 처리결과 통지(제50조제7항)와 수신동의 여부 확인 안내(제50조제8항)를 가린다.
        kind = re.compile(config.patterns()["fragments"][f"a8_{when['a8_kind']}"])
        narrow([view for view in selected if any(kind.search(compact(text)) for _, text in view.lines)], A8_KIND_REASONS[when["a8_kind"]])   # 이 단계가 대상을 비웠을 때만 그 사유(재감사 NEW-07)
    return selected, reason


A8_KIND_REASONS = {
    "result": "수신동의·수신거부·수신동의 철회 처리결과 통지(처리결과·처리 완료 표지)가 화면에 없습니다(정보통신망법 제50조제7항).",
    "reconfirm": "수신동의 여부 확인 안내(수신동의 여부 확인 표지)가 화면에 없습니다(정보통신망법 제50조제8항).",
}


DETAIL_SCREEN = "detail_screen"   # 확인필요의 원인: 목록 항목이라 내용이 상세 화면에 있음(DOCUMENT-ONLY)


def on_detail_screen(view: BlockView) -> bool:
    """빠진 내용이 상세 화면에 있는 목록 항목인가. '>'·'보기' 표시가 있거나, 제목과 한두 줄뿐인 동의이거나, 제목뿐인 안내다.
    본문이 있는 짧은 안내·통지문(처리결과 통지 등)은 그 자체가 문서라, 상세 화면이 있다고 짐작하지 않는다(DOCUMENT-ONLY, 2026-12-26 사용자 지시 D-1)."""
    return view.has_detail_link and (detail_marked(view) or view.type != "A" or len(view.texts) <= 1)


def _detail_cause(view: BlockView, other: str | None = None) -> str | None:
    return DETAIL_SCREEN if on_detail_screen(view) else other


def _downgrade_low_confidence(issue: dict[str, Any]) -> dict[str, Any]:
    cfg = config.thresholds()["ocr"]
    texts = [region for region in issue["regions"] if region.get("kind", "text") == "text"]
    if issue.get("given"):
        return issue   # 근거가 읽은 글자가 아니라 사용자 입력이다(CONSENT-INPUT)
    if not cfg["low_confidence_requires_review"] or issue["status"] not in ("violation", "deficient") or not texts:
        return issue
    if all(region.get("confidence", 1.0) < cfg["minimum_confidence_for_auto_pattern"] and not region.get("text_corrected") for region in texts):   # 사람이 고친 글자만 확인된 것이다(LETTERS-CONFIRMED)
        return {**issue, "status": "needs_review", "cause": "letters", "reason": issue["reason"] + " (근거 문구의 OCR 신뢰도가 낮아 확인필요로 낮췄습니다. 텍스트를 확인·수정한 뒤 다시 점검하세요.)"}
    return issue


def _defer_to_detail(view: BlockView, issue: dict[str, Any]) -> dict[str, Any]:
    """목록 화면의 항목('>'·'보기'로 상세 화면이 따로 있음)에서 '찾지 못함'은 미흡이 아니라 확인필요다."""
    # 상세 내용이 화면에 없는 목록 항목(슬롯 없음)에서는 강조 여부도 판단할 수 없다.
    if issue.get("missing") and view.has_detail_link and not on_detail_screen(view):
        return {**issue, "status": "needs_review"} if issue["status"] in ("violation", "deficient") else issue   # 짧은 안내·통지문: 등급은 전과 같고 상세 화면을 짐작하지 않는다
    if issue.get("emphasis") and view.has_detail_link and not view.slots and issue["status"] in ("violation", "deficient"):
        return {**issue, "status": "needs_review", "cause": DETAIL_SCREEN, "reason": issue["reason"] + " 다만 상세 내용이 별도 화면에 있어 이 화면만으로는 강조 여부를 판단할 수 없습니다. 상세 화면 캡처를 함께 올려 점검하세요."}
    if issue.get("missing") and view.has_detail_link and issue["status"] == "needs_review":
        return {**issue, "cause": issue.get("cause") or DETAIL_SCREEN}   # 등급·사유는 그대로, 원인만 남긴다
    if issue.get("missing") and view.has_detail_link and issue["status"] in ("violation", "deficient"):
        return {**issue, "status": "needs_review", "cause": DETAIL_SCREEN, "reason": issue["reason"] + " 상세 내용이 별도 화면('>'·'보기')에 있는 것으로 보입니다. 상세 화면 캡처를 함께 올려 점검하세요."}
    return issue


def _defer_unknown_type(view: BlockView, rule_id: str, issue: dict[str, Any]) -> dict[str, Any]:
    """필수·선택 표시가 없는 동의(유형 미상)에서 유형에 따라 결론이 달라지는 규칙의 위반·미흡은 확인필요로 둔다(2026-11-22 사용자 결정 4-2)."""
    cfg = config.patterns()["third_party_consent"]
    if view.type_source != "unknown_type" or rule_id not in cfg["type_dependent_rules"] or issue["status"] not in ("violation", "deficient") or issue.get("type_independent"):
        return issue
    return {**issue, "status": "needs_review", "cause": "unknown_type", "reason": issue["reason"] + cfg["unknown_reason"], "question": [*as_list(issue.get("question")), cfg["unknown_question"]]}


def _settled(view: BlockView, rule_id: str, issue: dict[str, Any]) -> dict[str, Any]:
    """점검 결과의 최종 상태: 상세가 다른 화면에 있는 목록 항목 → 낮은 OCR 신뢰도 → 유형 미상 순서로 낮춘다."""
    return _defer_unknown_type(view, rule_id, _downgrade_low_confidence(_defer_to_detail(view, issue)))


def controls_for(rule: dict[str, Any], view: BlockView | None) -> list[str]:
    """조건부 ISMS-P 매핑: 위에서부터 처음 맞는 조건의 코드, 없으면(또는 블록이 없으면) 기본 코드(2026-11-21 사용자 결정 Q1·Q2).
    조건은 블록의 영역(모두 있음)·유형(이 중 하나)·정보 유형(모두 있음)만 본다."""
    if view is not None:
        for condition in rule.get("isms_p_conditions", []):
            when = condition["when"]
            if set(when.get("areas", [])) <= set(view.areas) and (not when.get("type") or view.type in when["type"]) and set(when.get("info_types", [])) <= set(view.info_types):
                return list(condition["codes"])
    return list(rule.get("isms_p_controls", []))


def _base(rule: dict[str, Any]) -> dict[str, Any]:
    return {
        "rule_id": rule["rule_id"],
        "parent_id": rule["parent_id"],
        "title": rule["title"],
        "rule_class": rule["rule_class"],
        "legal_basis": rule["legal_basis"],
        "automation_level": rule["automation_level"],
        "isms_p_controls": list(rule.get("isms_p_controls", [])),
        "audit_questions": as_list(rule.get("audit_questions")),
        "evidence_required": as_list(rule.get("evidence_required")),
    }


def _cited(view: BlockView, check: Mapping[str, Any], issue: dict[str, Any]) -> dict[str, Any]:
    """미흡·위반 사유에 조문 인용이 없으면 점검의 cite(CLAUDE.md·decisions.md·카탈로그에 확정된 조문, privacy-lawyer 대조)를 "(근거: …)"로 붙인다
    (2차 의견 20). cite 는 문자열 또는 [{when: {types, areas, context, reason_has}, text}] — 위에서부터 처음 맞는 것, text 가 null 이면 붙이지 않는다."""
    cite = check.get("cite")
    if not cite or issue["status"] not in ("violation", "deficient") or LAW_CITATION.search(issue["reason"] or ""):
        return issue
    for option in (cite if isinstance(cite, list) else [{"text": cite}]):
        when = option.get("when") or {}
        if (when.get("types") and view.type not in when["types"]) or (when.get("areas") and not set(when["areas"]) & set(view.areas)) \
                or (when.get("context") and not _context_matches(view, when["context"])) or (when.get("reason_has") and when["reason_has"] not in issue["reason"]):
            continue
        return {**issue, "reason": f"{issue['reason']} (근거: {option['text']})"} if option.get("text") else issue
    return issue


def _slot_quote(view: BlockView, name: str) -> str:
    """질의에 넣을 슬롯 원문. 블록 안 표가 여럿이면 '표 N: 값; …'(2차 의견 1)."""
    return "; ".join(f"표 {number}: {normalize(slot['value'])}" if number else normalize(slot["value"]) for number, slot in _table_slots(view, name))


def _unsure_letters(view: BlockView, checks: Sequence[Mapping[str, Any]], issues: Sequence[Mapping[str, Any]]) -> list[str]:
    """적합의 근거 중 신뢰도가 낮은 글자(ocr.minimum_confidence_for_auto_pattern 미만)로만 읽힌 내용의 이름(PAGE-READING, 2026-12-24 사용자 지시 묶음 5-4). 판정은 바꾸지 않는다.

    근거는 적합 사유가 든 문구, 그 규칙이 보는 고지 칸(칸마다), 강조 점검의 중요한 내용(종류마다) 순서로 정하고, 정해진 칸이 없는 규칙은 동의의 글 전체다.
    사람이 고친 글자와 사람이 지정한 칸은 확인된 것이다. 라벨만 읽혔는지는 값으로 본다."""
    from app.services.slot_detector import label_of
    cfg, limit = config.patterns()["unsure_letters"], config.thresholds()["ocr"]["minimum_confidence_for_auto_pattern"]

    def unsure(regions: Sequence[Region]) -> bool:
        texts = [region for region in regions if region.get("kind", "text") == "text"]
        values = [region for region in texts if not label_of(region["text"])] or texts
        return bool(values) and all(region.get("confidence", 1.0) < limit and not region.get("text_corrected") for region in values)

    header = view.header["id"] if view.header else None
    quoted = [region for issue in issues for region in issue["regions"] if region["id"] != header]
    if quoted:
        return [cfg["evidence"]] if unsure(quoted) else []
    names = list(dict.fromkeys(name for check in checks for name in [*(check.get("slots") or []), *(check.get("in_slots") or []), *cfg["check_slots"].get(check["type"], [])]))
    parts = [(config.patterns()["slot_labels"][name], _slot_regions(view, name)) for name in names if name in view.slots and view.slots[name].get("source") != "manual"]
    if any(check["type"] == "emphasis" for check in checks):
        parts += [(label, regions) for label, regions in important_regions(view)]
    parts = [(label, regions) for label, regions in parts if regions] or [(cfg["whole"], view.texts)]
    return list(dict.fromkeys(label for label, regions in parts if unsure(regions)))


def _rule_parent(rule_id: str) -> str | None:
    return next((rule["parent_id"] for rule in config.catalog_rules() if rule["rule_id"] == rule_id), None)


def _run_check(view: BlockView, check: dict[str, Any]) -> list[dict[str, Any]]:
    """점검 하나. 보유기간 값만 보는 점검(law_retention, in_slots 가 보유기간뿐인 점검)은 표의 행이 나뉘어 있으면 행마다 본다(RETENTION-ROWS, 2026-12-24 사용자 지시).
    같은 문제가 여러 행에 있으면 한 번만 쓰고 그 행들의 값을 함께 적는다."""
    run = CHECKS[check["type"]]
    slot = view.slots.get("retention_period") or {}
    if not (slot.get("rows") or slot.get("loose")) or not (check["type"] == "law_retention" or check.get("in_slots") == ["retention_period"]):
        return run(view, check)
    if not slot.get("rows"):
        joined = run(view, check)
        return [*joined, *_unsure_rows(view, check, joined)]
    merged: dict[tuple[str, str], dict[str, Any]] = {}
    where: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in slot["rows"]:
        for issue in run(_with_retention(view, row), check):
            key = (issue["status"], issue["reason"])
            if key in merged:
                merged[key]["regions"].extend(issue["regions"])
            else:
                merged[key] = {**issue, "regions": list(issue["regions"])}
            where.setdefault(key, []).append(row)
    label = TABLE_SLOT_LABELS["retention_period"]
    return [{**issue, "by_row": True, "reason": ", ".join(f"{row['row']}번째 행 {label}('{_clip(row['value'])}')" for row in where[key]) + f": {issue['reason']}"} for key, issue in merged.items()]


def _with_retention(view: BlockView, row: Mapping[str, Any]) -> BlockView:
    """보유기간이 그 행(줄)의 값뿐인 블록."""
    slot = view.slots["retention_period"]
    sub_view = copy.copy(view)
    sub_view.slots = {**view.slots, "retention_period": {**slot, "rows": [], "loose": [], "value": row["value"], "region_ids": [*slot["region_ids"][:1], *row["region_ids"]]}}
    return sub_view


def _loose_values(lines: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """행 경계를 모르는 보유기간 칸의 줄들을 값으로 묶은 것. 앞 줄이 끝나지 않았거나, 뒤 줄이 앞 줄에 딸린 글이거나, 혼자서는 기간·사유를 말하지 않는 줄은 한 값이다."""
    def says_nothing(value: str) -> bool:
        return any(kind == "no_sign" for _, kind in retention_unspecified_parts(value))

    values: list[dict[str, Any]] = []
    for line in lines:
        before = values[-1]["value"] if values else ""
        if before and (not phrase("retention_value_end").search(compact(before)) or phrase("retention_value_continues").match(compact(line["value"])) or says_nothing(before) or says_nothing(line["value"])):
            values[-1] = {"value": f"{before} {line['value']}", "region_ids": [*values[-1]["region_ids"], *line["region_ids"]]}
        else:
            values.append(dict(line))
    return values


def _unsure_rows(view: BlockView, check: dict[str, Any], joined: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """표 선이 없어 행 경계를 모르는 보유기간 값들(UNRULED-ROWS, 2026-12-24 사용자 결정). 값마다 따로 볼 때의 판정이 이어 읽은 판정(joined)보다 나쁘면 행 경계에 따라
    결과가 달라지므로 확인필요다. 어느 쪽이어도 같으면 []."""
    values = _loose_values(view.slots["retention_period"]["loose"])
    if len(values) < 2:
        return []
    each = [(value, run_issues) for value in values for run_issues in [CHECKS[check["type"]](_with_retention(view, value), check)]]
    rank = lambda issues: STATUS_PRIORITY.index(worst([issue["status"] for issue in issues] or ["conforming"]))
    poor = [(value, issues) for value, issues in each if rank(issues) < rank(joined)]
    if not poor:
        return []
    cfg = config.patterns()["unruled_rows"]
    quoted = ", ".join(f"'{_clip(value['value'])}'" for value in values)
    problem = " ".join(f"'{_clip(value['value'])}': {issue['reason']}" for value, issues in poor for issue in issues[:1])
    by_id = {region["id"]: region for region in view.texts}
    regions = [by_id[region_id] for value in values for region_id in value["region_ids"] if region_id in by_id]
    return [_issue("needs_review", cfg["reason"].format(values=quoted, problem=problem), regions, cfg["question"].format(values=quoted), code="unruled_rows")]


def _table_issues(view: BlockView, checks: Sequence[dict[str, Any]]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """블록 안 표마다 점검한다(table_rules 의 규칙, 2차 의견 1). 표의 목적·항목·보유기간은 그 표의 값으로, 표에 없는 슬롯은 블록 슬롯으로 본다.
    모든 표에 같은 결과(상태·사유)는 한 번만 쓰고(근거 영역은 합침), 일부 표에만 나온 결과는 사유 앞에 '표 N 보유 기간('…'): '처럼 표 번호와 값을 붙인다."""
    per_table = []
    for number, table in enumerate(view.tables, start=1):
        sub_view = copy.copy(view)
        sub_view.slots = {**view.slots, **table}
        per_table.append((number, sub_view, [(check, issue) for check in checks for issue in _run_check(sub_view, check)]))

    def signature(check: dict[str, Any], issue: dict[str, Any]) -> tuple[str, str, str]:
        return (check["type"], issue["status"], issue["reason"])

    common = set.intersection(*({signature(check, issue) for check, issue in pairs} for _, _, pairs in per_table))
    out: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for check, issue in per_table[0][2]:
        if signature(check, issue) in common:
            regions = [region for _, _, pairs in per_table for other_check, other in pairs if signature(other_check, other) == signature(check, issue) for region in other["regions"]]
            out.append((check, {**issue, "regions": list({id(region): region for region in regions}.values())}))
    for number, sub_view, pairs in per_table:
        for check, issue in pairs:
            if signature(check, issue) in common:
                continue
            slot_name = (check.get("in_slots") or [None])[0] or ("retention_period" if check["type"] == "law_retention" else None)
            value = normalize((sub_view.slots.get(slot_name) or {}).get("value", "")) if slot_name else ""
            label = f" {TABLE_SLOT_LABELS.get(slot_name, slot_name)}('{_clip(value)}')" if value and not issue.get("by_row") else ""   # 행마다 본 결과는 그 행의 값을 이미 적었다
            out.append((check, {**issue, "reason": f"표 {number}{label}: {issue['reason']}"}))
    return out


def evaluate(views: Sequence[BlockView], capture_states: Mapping[int, str] | None = None, consent_inputs: Mapping[str, ConsentInput] | None = None) -> list[dict[str, Any]]:
    """모든 규칙을 평가한다. 자동 규칙은 (규칙, 블록)마다, manual 규칙과 미적용 규칙은 규칙마다 finding 하나를 만든다.

    capture_states: page_index → 캡처 상태(unknown|initial|after_interaction). 없는 페이지는 unknown.
    consent_inputs: 블록 id → 사용자가 입력한 동의 수단. 없는 블록은 화면에서 본 것으로 판정한다.
    """
    states = MappingProxyType({int(page): str(state) for page, state in (capture_states or {}).items()})
    token = _EVAL.set(EvalContext(tuple(views), states, MappingProxyType(dict(consent_inputs or {}))))   # 이 평가의 화면만 보게 한다(S6-01)
    try:
        return _evaluate(views)
    finally:
        _EVAL.reset(token)


def _evaluate(views: Sequence[BlockView]) -> list[dict[str, Any]]:
    """evaluate 의 본체. 화면·캡처 상태는 _EVAL 컨텍스트에서 읽는다."""
    for view in views:
        view.context = block_context(view)  # 라우팅이 끝난 블록마다 한 번(예외는 이 값으로만 판단)
    specs = config.patterns()["rule_checks"]
    case_ids = {case["case_id"] for case in config.catalog()["cases"]}
    findings: list[dict[str, Any]] = []
    for rule in config.catalog_rules():
        spec = specs.get(rule["rule_id"])
        manual = rule["automation_level"] == "manual"
        base = _base(rule)
        selected, why_not = _applicable(rule, spec, views, case_ids)
        recommendation = "; ".join(as_list(rule.get("pass_conditions")))
        if not selected:
            findings.append({**base, "status": "not_applicable", "reason": why_not, "reason_codes": ["not_selected"], "recommendation": "", "evidence": [], "consent_block_id": None, "case_id": None})
            continue
        if manual or spec is None:
            headers = [view.header for view in selected if view.header]
            asks = (config.patterns().get("manual_questions") or {}).get(rule["rule_id"])
            if asks:
                # 대상 블록마다 화면에서 읽은 슬롯 원문을 인용한 질의(의견 10). 판정은 그대로다.
                # 블록 안 표가 여럿이면 모든 표의 값을 '표 N: 값; …' 으로 인용한다(2차 의견 1).
                def quoted(view: BlockView) -> str:
                    return _slot_quote(view, asks["slot"])

                def ask_for(view: BlockView) -> str | None:
                    # 제3자 제공 블록: 제공 항목의 최소성. 같은 블록을 합칠 규칙(B2-02)이 보면 그 규칙 질의로 합친다(2차 의견 13)
                    third = asks.get("third_party")
                    if third and context_of(view)["third_party"]:
                        merged = third.get("merged_into")
                        if merged and _rule_parent(merged) in view.case_ids:
                            return None
                        return third["question"]
                    return asks["question"]
                base = {**base, "audit_questions": [*base["audit_questions"], *(ask_for(view).format(block=view.index + 1, value=quoted(view)) for view in selected if quoted(view) and ask_for(view))]}
            findings.append({
                **base, "status": "needs_review", "isms_p_controls": controls_for(rule, selected[0] if len(selected) == 1 else None),
                "reason": "화면 캡처만으로 판단할 수 없는 규칙입니다. 아래 질의와 증빙으로 확인하세요. (대상 블록 " + ", ".join(f"#{view.index + 1}" for view in selected) + ")", "reason_codes": ["manual"], "review_causes": ["manual"],
                "recommendation": recommendation, "evidence": evidence_of(headers), "consent_block_id": selected[0].id if len(selected) == 1 else None,
                "case_id": rule["parent_id"] if rule["parent_id"] in case_ids else None,
            })
            continue
        for view in selected:
            checks = [check for check in spec.get("checks", []) if (check["type"] == "forbid" or not check.get("types") or view.type in check["types"]) and (not check.get("areas") or set(view.areas) & set(check["areas"])) and (not check.get("only_areas") or (view.areas and set(view.areas) <= set(check["only_areas"])))
                      and _context_matches(view, check.get("context")) and not (check.get("unless_context") and _context_matches(view, check["unless_context"]))]
            skip = spec.get("skip_context")
            if skip and _context_matches(view, skip["when"]):
                # 맥락상 이 규칙을 점검하지 않는 블록(안내문 전환 대상의 동의 수단): 해당없음 + 사유만 남긴다(2026-11-24 사용자 결정 2).
                issues = [_skipped(view, config.patterns()["notice_bound"][skip["reason"]])]
            else:
                pairs = _table_issues(view, checks) if view.tables and rule["rule_id"] in config.patterns().get("table_rules", []) else [(check, issue) for check in checks for issue in _run_check(view, check)]
                issues = [_cited(view, check, _settled(view, rule["rule_id"], {**issue, "code": issue.get("code") or check.get("code") or check["type"], "in_slots": check.get("in_slots") or [], "patterns": check.get("patterns") or [], **({"type_independent": True} if check.get("type_independent") else {}), **({"fallback": True} if check.get("fallback") else {})}))
                          for check, issue in pairs]
            # 기본 경로 점검(fallback: true)은 같은 규칙의 다른 점검이 더 높은 판정을 내면 뺀다(앞은 단정, 뒤는 확인 필요로 충돌 — 실사용 점검 의견 1, REASON-FALLBACK).
            decided = [issue["status"] for issue in issues if not issue.get("fallback") and not issue.get("note") and not issue.get("skipped")]
            if decided:
                top = STATUS_PRIORITY.index(worst(decided))
                issues = [issue for issue in issues if not issue.get("fallback") or STATUS_PRIORITY.index(issue["status"]) <= top]
            causes = sorted({issue.get("cause") or issue["code"] for issue in issues if issue["status"] == "needs_review" and not issue.get("note") and not issue.get("skipped")})
            # 메모(note)는 상태·근거에 넣지 않고 사유 끝에만 붙인다.
            notes = [issue["reason"] for issue in issues if issue.get("note")]
            note_causes = sorted({issue["cause"] for issue in issues if issue.get("note") and issue.get("cause")})
            note_asks = [question for issue in issues if issue.get("note") for question in as_list(issue.get("question"))]   # 메모에 실린 질의(C-4-003)
            issues = [issue for issue in issues if not issue.get("note")]
            # 안내문 전환 대상이라 건너뛴 점검(skipped)은 사유만 남긴다. 다른 문제가 없으면 해당없음이다(2026-11-19 사용자 결정).
            # 일부만 점검해 문제가 없던 기록(민감·고유식별 항목 강조 확인)은 적합으로 둔다.
            found = [issue for issue in issues if not issue.get("skipped")]
            view.issues[rule["rule_id"]] = found
            if issues:
                status = worst([issue["status"] for issue in (found or issues)])
                reason = " ".join(issue["reason"] for issue in [*found, *(issue for issue in issues if issue.get("skipped"))])
                regions = [region for issue in issues for region in issue["regions"]]
                searched = list(_screen_views()) if any(issue.get("searched") == "screen" for issue in issues) else [view] if any(issue.get("missing") or issue.get("searched") for issue in issues) else []
                codes = sorted({issue["code"] for issue in [*found, *(issue for issue in issues if issue.get("skipped"))] if issue.get("code")})
            elif spec.get("list_item_pass") and context_of(view)["list_item"] and on_detail_screen(view):
                # 목록 항목: 점검할 내용이 별도 화면에 있어 적합이 아니라 확인필요(의견 24). 판정표·지표에서 빼는 기본 확인필요(list_item_unseen).
                unseen = spec["list_item_pass"]
                status, reason, regions, searched, codes = unseen["status"], unseen["reason"], [view.header] if view.header else [], [], ["list_item_unseen"]
                causes = codes
                issues = [_issue(status, reason, regions, unseen.get("question"))]
            elif spec.get("no_slots_pass") and not any(has_slot(view, name) for name in spec["no_slots_pass"]["slots"]):
                # 고지 칸이 하나도 없으면 볼 대상이 없어 적합이 아니라 확인필요(외부 감사 S2-03, NO-SLOTS-REVIEW). 목록 항목은 위 list_item_pass
                unseen = spec["no_slots_pass"]
                status, reason, regions, searched, codes = unseen["status"], unseen["reason"], [view.header] if view.header else [], [view], ["slots_unseen"]
                causes = ["reception_fields"] if view.type != "A" and _ad_reception_only(view) else codes   # 광고 수신만 받는 동의에는 이 칸이 없어도 된다 — 상태는 그대로 두고 '점검 안 함'으로 보인다(SCOPE-AD-FIELDS)
                issues = [_issue(status, reason, regions, unseen.get("question"))]
            else:
                status = spec.get("pass", "needs_review")
                custom = PASS_REASONS[rule["rule_id"]](view) if status == "conforming" and rule["rule_id"] in PASS_REASONS else None
                reason = spec.get("pass_reason") or custom or ("화면에서 확인할 수 있는 요건을 충족합니다(화면 기준 판정)." if status == "conforming" else "화면에서 문제 문구는 발견되지 않았으나, 이 규칙은 운영 사실 확인이 필요합니다.")
                if custom and notes:
                    reason = spec.get("pass_reason") or ""   # 메모가 붙으면 적합 사실 문장('묶음 문제가 없습니다')은 쓰지 않는다 — 메모와 모순(재감사 R-17)
                if spec.get("list_item_note") and context_of(view)["list_item"]:
                    reason += " " + spec["list_item_note"]  # 목록 항목: 적합 유지 + 상세 확인 덧붙임(의견 24)
                regions = [view.header] if view.header else []
                searched = []
                codes = [PASS_CODES[rule["rule_id"]] if custom and rule["rule_id"] in PASS_CODES else "pass_reason" if spec.get("pass_reason") else "pass" if status == "conforming" else "pass_default"]
                causes = note_causes or codes
                if status == "conforming":   # 목록 항목에서 비교할 내용이 이 줄에 없어 비교하지 않은 적합(DOCUMENT-ONLY). 상태는 그대로 두고 원인만 남긴다
                    causes = [DETAIL_SCREEN] if rule["rule_id"] in PASS_NEEDS_IMPORTANT and context_of(view)["list_item"] and on_detail_screen(view) and not important_regions(view) else []
            if notes:
                reason = " ".join(part for part in [reason, *notes] if part)
            unsure = _unsure_letters(view, checks, [issue for issue in issues if issue["status"] == "conforming"]) if status == "conforming" else []
            if unsure:
                reason, codes = " ".join(part for part in [reason, config.patterns()["unsure_letters"]["reason"].format(labels=", ".join(unsure))] if part), [*codes, "text_check"]
            asked = base["audit_questions"]
            for ask in spec.get("context_questions", []):
                # 블록 맥락에 맞는 질의(2차 의견 13: 필수 제3자 제공의 CMN-02-01 은 거부되는 서비스 범위). replace 면 카탈로그 질의를 대신한다
                if _context_matches(view, ask.get("context")) and (not ask.get("types") or view.type in ask["types"]):
                    asked = [ask["question"]] if ask.get("replace") else [*asked, ask["question"]]
            asked = [*asked, *(ask["question"].format(value=_slot_quote(view, ask["slot"])) for ask in spec.get("slot_questions", []) if _slot_quote(view, ask["slot"]))]
            questions = asked + [question for issue in issues for question in as_list(issue.get("question"))] + note_asks
            requested = [item for issue in issues for item in issue.get("evidence_required", [])]
            evidence_required = list(dict.fromkeys([*requested, *base["evidence_required"]]))
            findings.append({
                **base, "isms_p_controls": controls_for(rule, view), "audit_questions": questions, "evidence_required": evidence_required, "status": status, "reason": reason, "reason_codes": codes, **({"review_causes": causes} if status == "needs_review" or (status == "conforming" and causes) else {}),
                "recommendation": recommendation if status in ("violation", "deficient", "needs_review") else "",
                "evidence": evidence_of(regions) + search_areas(searched), "consent_block_id": view.id,
                "case_id": rule["parent_id"] if rule["parent_id"] in view.case_ids else view.primary_case,
            })
    _distinguish_repeated(views, findings)
    return findings


def _pass_single_unit(view: BlockView) -> str | None:
    """CMN-05-03 적합 사유(외부 감사 S2-05 좁힌 대안, 2026-12-06 결정): 구분할 처리 행위가 하나이고 민감·고유식별·주민등록번호 항목이 없으면
    '묶음 문제 없음'이라고 사실대로 쓴다(판정은 적합 그대로)."""
    acts = set(view.areas) & (ACTIVITY_AREAS | {"out_of_purpose"})
    if "marketing" in acts:
        acts.discard("general")   # 마케팅 목적의 수집·이용은 하나다(multi_area 와 같은 처리)
    if len(acts) > 1 or {"sensitive", "rrn"} & set(view.areas) or view.info_types:
        return None
    return "구분해 받아야 할 동의 사항이 하나라 묶음 문제가 없습니다(화면 기준 판정)."


NOTHING_TO_COMPARE = "비교할 중요 내용(보유기간·제공받는 자·민감정보 항목 등)이 화면에 없어 글자 크기 비교를 하지 않았습니다."


def compared_nothing(finding: Mapping[str, Any]) -> bool:
    """비교할 내용이 화면에 없어 비교하지 않고 적합으로 둔 판정인가(CMN-03-02 중요한 내용 없음, C5-03 매체 없음). 보고서에서 세기만 하고 판정은 바꾸지 않는다(2026-12-24 사용자 지시, IA-155)."""
    return finding["status"] == "conforming" and ("media_none" in finding.get("reason_codes", []) or finding.get("reason", "").startswith(NOTHING_TO_COMPARE))


def _pass_size_only(view: BlockView) -> str | None:
    """CMN-03-02 적합 사유(외부 감사 S2-04 좁힌 대안, 2026-12-06 결정): 비교한 것만 말한다. 대비·배치는 점검하지 않는다.
    점검은 한 내용의 줄이 모두 작을 때만 지적하므로(_check_small_text), 작은 줄이나 재지 못한 줄이 있으면 있다고 적는다(SMALL-TEXT-FACT, 2026-12-24)."""
    groups = important_regions(view)
    if not groups:
        return NOTHING_TO_COMPARE + " 글자 대비·배치는 점검하지 않습니다(화면 기준 판정)."
    limit = config.thresholds()["readability"]["small_text_ratio_max"]
    small = [label for label, regions in groups if any(0 < region.get("visual_features", {}).get("font_scale_ratio", 1.0) < limit and not _one_letter(region) for region in regions)]
    failed = [label for label, regions in groups if any(unmeasured(region) for region in regions)]
    facts = ["중요 내용의 글자 크기만 확인했습니다."]
    if small:
        facts.append("본문보다 작은 글씨로 된 줄이 있으나(" + ", ".join(small) + ") 그 내용의 줄이 모두 작은 것은 아니어서 지적하지 않았습니다.")
    if failed:
        facts.append("글자 크기를 재지 못한 줄이 있습니다(" + ", ".join(failed) + ").")
    if not small:
        facts.append(("잰 줄 중 " if failed else "") + "본문보다 뚜렷하게 작은 줄은 없습니다.")
    return " ".join([*facts, "글자 대비·배치는 점검하지 않습니다(화면 기준 판정)."])


def _pass_consent_input(view: BlockView) -> str | None:
    """CMN-05-01 적합 사유: 사용자가 동의 체크박스가 있다고 입력함(CONSENT-INPUT)."""
    return CONSENT_INPUT_REASONS["present"] if consent_input_of(view).control == "present" else None


PASS_REASONS: dict[str, Callable[[BlockView], str | None]] = {"CMN-05-01": _pass_consent_input, "CMN-05-03": _pass_single_unit, "CMN-03-02": _pass_size_only}
PASS_NEEDS_IMPORTANT = frozenset({"CMN-03-02"})   # 중요한 내용끼리 비교하는 규칙(없으면 비교하지 않고 적합)
PASS_CODES = {"CMN-05-01": "input_present"}   # 적합 사유를 따로 적은 규칙의 사유 코드


def _deciding(finding: dict[str, Any], blocks: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    block = blocks.get(finding.get("consent_block_id") or "")
    pages = sorted({item["page_index"] + 1 for item in finding.get("evidence", []) if "page_index" in item})
    return {"rule_id": finding["rule_id"], "status": finding["status"], "block_number": block["number"] if block else None, "block_title": block["title"] if block else "", "pages": pages}


def rollup(findings: Sequence[dict[str, Any]], blocks: Mapping[str, Mapping[str, Any]] | None = None) -> list[dict[str, Any]]:
    """ISMS-P 세부점검항목별 집계. 상태는 위반 > 미흡 > 확인필요 > 적합 > 해당없음 우선순위로 정한다.
    표시용 판정(review_scope.shown)을 주면 '점검 안 함'은 적합 다음이고 finding_count 에 세지 않는다.

    blocks(블록 id → {number: 1부터 순번, title}) 를 주면 코드 상태를 결정한 판정(`deciding_findings`: 최종 상태와 같은 상태의
    (규칙, 블록, 페이지), (블록 번호, 규칙 ID) 순)과 결정에 쓰이지 않은 기여 규칙(`other_rule_ids`)을 덧붙인다.
    blocks 를 주지 않으면 기존 필드만 낸다(result_hash 에 들어가는 요약이 바뀌지 않도록).
    """
    definitions = config.catalog()["isms_p_definitions"]
    items: dict[str, dict[str, Any]] = {}
    members: dict[str, list[dict[str, Any]]] = {}
    for finding in findings:
        for code in finding.get("isms_p_controls", []):
            definition = definitions.get(code, {})
            entry = items.setdefault(code, {"control_id": code, "title": definition.get("title", ""), "check_item": definition.get("check_item", ""), "status": "not_applicable", "finding_count": 0, "rule_ids": [], "status_counts": {}})
            members.setdefault(code, []).append(finding)
            entry["status"] = worst([entry["status"], finding["status"]])
            entry["status_counts"][finding["status"]] = entry["status_counts"].get(finding["status"], 0) + 1
            if finding["status"] not in ("not_applicable", "not_checked"):
                entry["finding_count"] += 1
            if finding["rule_id"] not in entry["rule_ids"]:
                entry["rule_ids"].append(finding["rule_id"])
    for code, entry in items.items():
        entry["rule_ids"].sort()
        if blocks is not None:
            deciding = [_deciding(finding, blocks) for finding in members[code] if finding["status"] == entry["status"]]
            deciding.sort(key=lambda item: (item["block_number"] or 0, item["rule_id"]))
            entry["deciding_findings"] = deciding
            decided = {item["rule_id"] for item in deciding}
            entry["other_rule_ids"] = [rule_id for rule_id in entry["rule_ids"] if rule_id not in decided]
    return [items[code] for code in sorted(items, key=lambda code: [int(part) for part in code.replace("-", ".").split(".")])]
