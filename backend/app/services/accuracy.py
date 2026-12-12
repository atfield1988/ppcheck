"""검수 판정 대비 도구 정확도 지표(R1). 순수 계산 모듈 — OCR·파일 접근 없음.

단위는 (캡처, 블록, 규칙). 판정 목록(judgments.yaml)에 기대 상태가 있는 쌍만 오류를 센다.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Iterable, Mapping, Sequence

from app.services import textnorm
from app.services.rule_engine import CAPTURE_STATES

DEFINITE_BAD = ("violation", "deficient")
GOOD = ("conforming", "not_applicable")
# review_to_violation: 검수 확인필요 / 도구 위반(확정 근거 없이 위반을 낸 것). 잘못된 위반에 포함한다.
CATEGORIES = ("match", "false_positive", "over_severity", "review_to_violation", "false_negative", "deferred", "other")
ERROR_CATEGORIES = ("false_positive", "over_severity", "review_to_violation", "false_negative", "other")
# 데이터셋·화면 속성(결정 3). judgments.yaml 의 캡처마다 필수이며, 이 집합 밖의 값은 import·테스트가 실패한다. 테마 속성은 두지 않는다.
SPLITS = ("dev", "holdout")
DEVICES = ("web", "mobile", "paper")
CONTROLS = ("checkbox", "toggle", "radio", "none")
LAYOUTS = ("page", "modal", "list")
ATTRIBUTES = {"device": DEVICES, "control": CONTROLS, "layout": LAYOUTS}
MISSED_STATUSES = ("violation", "deficient", "needs_review")
# 평가용 캡처로 도구 오류 원인을 분석한 적이 있으면 analysed: true (holdout 에만 허용). 분석에 쓴 평가용은 더 이상 미사용 평가용이 아니다.
DATASETS = ("dev", "holdout_analysed", "holdout_unused")
DATASET_LABELS = {"dev": "개발용", "holdout_analysed": "회귀 세트(원인 분석·재검토·수정에 사용된 평가용)", "holdout_unused": "평가용(미사용)"}
DEV_NOTE = "튜닝에 쓴 데이터라 정확도를 뜻하지 않음"
DEV_ONLY_NOTICE = "개발용(튜닝에 쓴 데이터)이라 일치율은 정확도를 뜻하지 않음, 평가용 측정 전"


def validate_capture_entry(name: str, entry: Mapping[str, Any]) -> None:
    """캡처 항목의 split·device·control·layout 값 검사. 허용되지 않은 값이나 옛 `kind` 키가 있으면 ValueError. 선택 필드 capture_state 는 있으면 CAPTURE_STATES 중 하나여야 한다."""
    if "kind" in entry:
        raise ValueError(f"{name}: 옛 속성 kind 는 쓰지 않는다. device·control·layout 으로 바꾼다")
    if entry.get("split") not in SPLITS:
        raise ValueError(f"{name}: split 은 {'|'.join(SPLITS)} 중 하나여야 한다(현재 {entry.get('split')!r})")
    for key, allowed in ATTRIBUTES.items():
        if entry.get(key) not in allowed:
            raise ValueError(f"{name}: {key} 는 {'|'.join(allowed)} 중 하나여야 한다(현재 {entry.get(key)!r})")
    if "analysed" in entry:
        if entry["analysed"] is not True:
            raise ValueError(f"{name}: analysed 는 true 만 허용한다(현재 {entry['analysed']!r}). 표시하지 않으려면 필드를 지운다")
        if entry["split"] != "holdout":
            raise ValueError(f"{name}: analysed 는 split: holdout 캡처에만 쓸 수 있다(현재 split {entry['split']})")
    if "capture_state" in entry and entry["capture_state"] not in CAPTURE_STATES:
        raise ValueError(f"{name}: capture_state 는 {'|'.join(CAPTURE_STATES)} 중 하나여야 한다(현재 {entry['capture_state']!r})")
    if "pages" in entry:
        validate_pages(name, entry)
    items = entry.get("expect", []) or []
    for item in items:
        validate_adjudication(name, item)
        validate_reclassification(name, item, items)


IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg")


def validate_pages(name: str, entry: Mapping[str, Any]) -> None:
    """여러 장 판정 단위(R4-3)의 pages 검사: 2장 이상, 키는 묶음 이름(이미지 확장자 아님), 최상위 sha256·capture_state 금지(장마다 적는다),
    장 파일은 이미지 확장자·서로 다름, 장 capture_state 는 허용 값, 평가용은 장마다 sha256."""
    pages = entry["pages"]
    if not isinstance(pages, list) or len(pages) < 2:
        raise ValueError(f"{name}: pages 는 2장 이상이어야 한다(1장이면 pages 없이 파일 이름을 키로 쓴다)")
    if name.lower().endswith(IMAGE_SUFFIXES):
        raise ValueError(f"{name}: pages 가 있는 항목의 키는 묶음 이름이다(이미지 확장자로 끝나면 안 된다)")
    for key in ("sha256", "capture_state"):
        if key in entry:
            raise ValueError(f"{name}: pages 가 있으면 최상위 {key} 를 쓰지 않는다(장마다 적는다)")
    files = [page.get("file", "") for page in pages]
    if len(set(files)) != len(files):
        raise ValueError(f"{name}: pages 에 같은 파일이 두 번 있다")
    for page in pages:
        if not str(page.get("file", "")).lower().endswith(IMAGE_SUFFIXES):
            raise ValueError(f"{name}: 장 파일 {page.get('file')!r} 은 이미지 파일이어야 한다")
        if "capture_state" in page and page["capture_state"] not in CAPTURE_STATES:
            raise ValueError(f"{name}: {page['file']} 의 capture_state 는 {'|'.join(CAPTURE_STATES)} 중 하나여야 한다(현재 {page['capture_state']!r})")
        if entry.get("split") == "holdout" and not page.get("sha256"):
            raise ValueError(f"{name}: 평가용 묶음은 장마다 sha256 이 필요하다({page['file']})")


def page_files(name: str, entry: Mapping[str, Any]) -> list[dict[str, Any]]:
    """판정 단위의 장 목록 [{file, sha256, capture_state}] (yaml 순서). pages 가 없으면 키 파일 1장(기존 항목)."""
    if "pages" in entry:
        return [{"file": page["file"], "sha256": page.get("sha256"), "capture_state": page.get("capture_state", "unknown")} for page in entry["pages"]]
    return [{"file": name, "sha256": entry.get("sha256"), "capture_state": capture_state_of(entry)}]


def capture_states_of(name: str, entry: Mapping[str, Any]) -> list[str]:
    return [page["capture_state"] for page in page_files(name, entry)]


def capture_state_label(name: str, entry: Mapping[str, Any]) -> str:
    """판정표·보고서에 적는 capture_state: 1장은 값 그대로, 묶음은 장 순서대로 '/'로 잇는다."""
    return "/".join(capture_states_of(name, entry))


def validate_unique_files(captures: Mapping[str, Mapping[str, Any]]) -> None:
    """한 이미지 파일은 한 판정 단위에만 나온다(개발용·평가용 사이 누수 방지, R4-3)."""
    seen: dict[str, str] = {}
    for name, entry in captures.items():
        for page in page_files(name, entry):
            if page["file"] in seen and seen[page["file"]] != name:
                raise ValueError(f"{page['file']}: 두 판정 단위({seen[page['file']]}, {name})에 나온다")
            seen[page["file"]] = name


def validate_reclassification(name: str, item: Mapping[str, Any], items: Sequence[Mapping[str, Any]]) -> None:
    """규칙 ID 재분류 표시 검사(2026-11-24 결정 7, 2026-11-25 수정). 규칙 ID가 바뀐 행은 reclassified_from(원래 규칙)과
    reclassified_status 를 적는다. 원래 규칙이 카탈로그에 있어야 하고, 지금 규칙과 달라야 하며, 같은 블록에 원래 규칙 행이 남아 있으면 안 된다.
    reclassified_status 는 지금 상태(status)와 같아야 한다 — 재분류만이면 원래 상태 = 지금 상태, 재검토 후 재분류(adjudicated: true 와 함께,
    2026-11-25 결정 7 수정)면 재검토 후 상태다. 처음 블라인드 판정은 blind_status 에 남는다(validate_adjudication 이 본다)."""
    if "reclassified_from" not in item and "reclassified_status" not in item:
        return
    where = f"{name} 블록 {item.get('block')} {item.get('rule')}"
    from app import config
    original = item.get("reclassified_from")
    if original not in {rule["rule_id"] for rule in config.catalog_rules()}:
        raise ValueError(f"{where}: reclassified_from({original!r})이 카탈로그 규칙 ID가 아니다")
    if original == item.get("rule"):
        raise ValueError(f"{where}: reclassified_from 이 지금 규칙과 같다. 재분류가 아니면 필드를 지운다")
    if item.get("reclassified_status") not in STATUS_ORDER:
        raise ValueError(f"{where}: 재분류 행에는 원래 상태 reclassified_status({'|'.join(STATUS_ORDER)})가 필요하다")
    if item["reclassified_status"] != item.get("status"):
        raise ValueError(f"{where}: 재분류 행의 상태(reclassified_status {item['reclassified_status']})가 지금 상태({item.get('status')})와 다르다. "
                         "판정이 바뀌었으면 adjudicated: true + blind_status(처음 판정)로 적고 reclassified_status 는 재검토 후 상태로 둔다")
    if any(other is not item and other.get("block") == item.get("block") and other.get("rule") == original for other in items):
        raise ValueError(f"{where}: 같은 블록에 원래 규칙 {original} 행이 남아 있다")


def reclassified_rows(captures: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    """규칙 ID 재분류 행(재검토 행과 따로 센다). 재검토 후 재분류한 행은 blind_status(처음 판정)도 싣는다 — 재검토 표에도 함께 나온다."""
    return sorted(({"capture": name, "block": item["block"], "rule": item["rule"], "reclassified_from": item["reclassified_from"], "status": item["status"],
                    **({"blind_status": item["blind_status"]} if item.get("adjudicated") else {})}
                   for name, entry in captures.items() for item in entry.get("expect", []) or [] if "reclassified_from" in item),
                  key=lambda row: (row["capture"], row["block"], row["rule"]))


def validate_adjudication(name: str, item: Mapping[str, Any]) -> None:
    """재검토 표시 검사. adjudicated: true(첫 측정 뒤 검수자가 재검토로 바꾼 판정)이면 blind_status(처음 블라인드 판정)가 있어야 하고
    status 와 달라야 한다. blind_status 만 있거나 adjudicated 가 true 가 아니면 ValueError."""
    where = f"{name} 블록 {item.get('block')} {item.get('rule')}"
    if "adjudicated" in item:
        if item["adjudicated"] is not True:
            raise ValueError(f"{where}: adjudicated 는 true 만 허용한다(현재 {item['adjudicated']!r})")
        if item.get("blind_status") not in STATUS_ORDER:
            raise ValueError(f"{where}: adjudicated 판정에는 blind_status({'|'.join(STATUS_ORDER)})가 필요하다(현재 {item.get('blind_status')!r})")
        if item["blind_status"] == item["status"]:
            raise ValueError(f"{where}: blind_status 가 status 와 같다. 바뀌지 않았으면 adjudicated 를 지운다")
    elif "blind_status" in item:
        raise ValueError(f"{where}: blind_status 는 adjudicated: true 와 함께만 쓴다")


def dataset_of(entry: Mapping[str, Any]) -> str:
    """judgments.yaml 캡처 항목의 데이터셋 구분: dev | holdout_analysed(analysed: true) | holdout_unused."""
    if entry.get("split") != "holdout":
        return "dev"
    return "holdout_analysed" if entry.get("analysed") is True else "holdout_unused"


def capture_state_of(entry: Mapping[str, Any]) -> str:
    """judgments.yaml 캡처 항목의 capture_state. 없으면 unknown."""
    return entry.get("capture_state", "unknown")


_BRACKETS = re.compile(r"[\[\](){}<>〈〉《》「」『』【】〔〕［］（）]")
_SEPARATORS = re.compile(r"[·,，、]")


def normalise_title(text: str) -> str:
    """블록 제목 비교용 정규화. ① 헤더 인식과 같은 textnorm.compact(backend/data/regex_patterns.yaml 의 normalize: 기호 통일 char_map
    (ㆍ‧∙・• -> ·, 전각 괄호 -> 반각 등) + OCR 오독 보정 ocr_corrections(기인정보->개인정보, 특의->동의, 결우->경우, 엠버십->멤버십 등) + 동의어 synonyms(제삼자->제3자 등) + 공백 제거)
    ② NFKC ③ 괄호류([] () {} <> 【】 「」 〈〉 등) 제거 ④ 구분 기호(가운뎃점 ·, 쉼표 , ，, 모점 、) 제거. 조사·그 밖의 글자는 바꾸지 않는다."""
    text = unicodedata.normalize("NFKC", textnorm.compact(text or ""))
    return _SEPARATORS.sub("", _BRACKETS.sub("", text))

STATUS_ORDER = ("violation", "deficient", "needs_review", "conforming", "not_applicable")
SMALL_SAMPLE_MAX = 3
# 판정표 제외 기준(scripts/review_sheet.py 와 공유): 수동 확인 규칙·구체적 지적 없는 기본 확인필요. 사유 문구가 아니라 사유 코드로 판단한다(R4-1).
GENERIC_CODES = ({"manual"}, {"pass_default"})


# 거의 모든 광고 수신 동의 화면에서 나오는 확인필요라 판정표에서만 빼는 규칙(보고서에는 남긴다, 배치 4 Q9 2026-11-21 사용자 결정)
# R2-c 기준 2(2026-11-22): C5-05 는 규칙 단위가 아니라 사유 단위로 뺀다. '방법 없음'(unsubscribe_missing)만 빼고 로그인·본인인증 등 복잡한 절차 사유는 남긴다.
# 2026-11-24 결정 7: B2-02 는 '제공의 불가피성' 기본 질의(rule_checks.B2-02.pass_reason → 코드 pass_reason)뿐이면 뺀다(사유 단위).
# 포괄 수령자 미흡, 링크·목록·연락처 확인필요 사유는 남는다. 판정이 기록된 행도 지표에서 빼고 따로 센다(JUDGED_DEFAULT_EXCLUDE).
# 2026-11-27(의견 24): 목록 항목에서 볼 내용이 없어 생긴 CMN-03-01·C5-03 확인필요(list_item_unseen)도 기본 확인필요로 뺀다.
DEFAULT_REVIEW_CODES = {"C5-05": {"unsubscribe_missing"}, "B2-02": {"pass_reason"}, "CMN-03-01": {"list_item_unseen"}, "C5-03": {"list_item_unseen"}}
# 판정표 가져오기에서 빈 판정을 오류 없이 빼는 규칙(규칙 단위). 목록 항목 확인필요(list_item_unseen)는 판정표에 나오지 않으므로 넣지 않는다
# (넣으면 CMN-03-01·C5-03 전체의 빈 판정 검사가 꺼진다).
DEFAULT_REVIEW_RULES = ("C5-05", "B2-02")
JUDGED_DEFAULT_EXCLUDE = ("B2-02",)


def is_default_review(finding: Mapping[str, Any]) -> bool:
    """판정표·지표에서 빼는 기본 확인필요인가. finding 의 status·rule_id·reason_codes 로만 판단한다(사유 문구를 바꿔도 같다)."""
    if finding.get("status") != "needs_review":
        return False
    codes = set(finding.get("reason_codes") or ())
    rule_id = finding.get("rule_id", "")
    if rule_id in DEFAULT_REVIEW_CODES:
        return bool(codes) and codes <= DEFAULT_REVIEW_CODES[rule_id]
    return codes in GENERIC_CODES


def classify(expected: str, got: str) -> str:
    """검수 상태(expected)와 도구 상태(got)의 조합을 분류한다."""
    if expected == got:
        return "match"
    if expected in GOOD and got in DEFINITE_BAD:
        return "false_positive"
    if expected == "deficient" and got == "violation":
        return "over_severity"
    if expected == "needs_review" and got == "violation":
        return "review_to_violation"
    if expected in DEFINITE_BAD and got in GOOD:
        return "false_negative"
    if expected != "needs_review" and got == "needs_review":
        return "deferred"
    return "other"


def is_substantive_match(expected: str, got: str) -> bool:
    """실질 일치(2026-12-12 사용자 결정 C): 엄격 일치이거나, 적합과 해당없음처럼 둘 다 '문제 없음'(GOOD)이면 같은 것으로 본다.
    분류(classify)·엄격 일치는 바꾸지 않고 지표에 나란히 낸다. 확인필요·미흡·위반은 여기서도 서로 다르다."""
    return expected == got or (expected in GOOD and got in GOOD)


def is_wrong_violation(expected: str, got: str) -> bool:
    """잘못된 위반 = 오탐 중 도구 violation + 과대 판정 + 검수 확인필요 / 도구 위반."""
    category = classify(expected, got)
    return category in ("over_severity", "review_to_violation") or (category == "false_positive" and got == "violation")


def ocr_signal(finding: Mapping[str, Any] | None, regions_by_id: Mapping[str, Mapping[str, Any]], low_threshold: float) -> dict[str, Any]:
    """OCR 의심 신호(확정 원인이 아님): 근거 영역 중 신뢰도가 임계값 미만인 것이 있는지, 최저 신뢰도, 근거 quote."""
    confidences, quotes = [], []
    for item in (finding or {}).get("evidence", []):
        if item.get("kind") != "region":
            continue
        region = regions_by_id.get(item.get("region_id"))
        if region is None:
            continue
        confidences.append(round(float(region.get("confidence", 1.0)), 4))
        quotes.append(str(item.get("quote", "")))
    lowest = min(confidences) if confidences else None
    return {"suspect": bool(confidences) and lowest < low_threshold, "min_confidence": lowest, "quotes": quotes, "has_evidence": bool(confidences)}


def _zero() -> dict[str, int]:
    return {"total": 0, **{category: 0 for category in CATEGORIES}, "wrong_violation": 0, "substantive_match": 0}


def _rate(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 4) if denominator else 0.0


def summarise(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    counts = _zero()
    states = {status: {"expected": 0, "tool": 0} for status in STATUS_ORDER}
    for row in rows:
        counts["total"] += 1
        counts[row["category"]] += 1
        counts["wrong_violation"] += int(row["wrong_violation"])
        counts["substantive_match"] += int(is_substantive_match(row["expected"], row["got"]))
        states[row["expected"]]["expected"] += 1
        states[row["got"]]["tool"] += 1
    counts["deferred_rate"] = _rate(counts["deferred"], counts["total"])
    counts["match_rate"] = _rate(counts["match"], counts["total"])
    counts["substantive_match_rate"] = _rate(counts["substantive_match"], counts["total"])
    counts["small_sample"] = 0 < counts["total"] <= SMALL_SAMPLE_MAX
    counts["states"] = states
    return counts


def _title_matches(item: Mapping[str, Any], analysis: Mapping[str, Any]) -> bool:
    """판정의 title 과 도구 블록 제목이 정규화(normalise_title) 후 같은지. 판정에 title 이 없으면 비교하지 않는다. 도구에 그 블록이 없으면 불일치."""
    if not item.get("title"):
        return True
    tool_title = analysis.get("titles", {}).get(item["block"])
    return tool_title is not None and normalise_title(tool_title) == normalise_title(item["title"])


def block_mismatches(captures: Mapping[str, Mapping[str, Any]], analyses: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    """판정의 블록 제목과 도구 블록 제목이 다른 (캡처, 블록, 규칙). 일치·오탐 등 분류에서 제외하고 따로 낸다."""
    out = []
    for name in sorted(captures):
        analysis = analyses[name]
        for item in captures[name]["expect"]:
            if not _title_matches(item, analysis):
                out.append({"capture": name, "block": item["block"], "rule": item["rule"], "judgment_title": item.get("title", ""),
                            "tool_title": analysis.get("titles", {}).get(item["block"])})
    return sorted(out, key=lambda row: (row["capture"], row["block"], row["rule"]))


def judged_rows(captures: Mapping[str, Mapping[str, Any]], analyses: Mapping[str, Mapping[str, Any]], low_threshold: float) -> list[dict[str, Any]]:
    """captures: judgments.yaml 의 captures. analyses[이름]: {'order': {block_id: 번호}, 'titles': {번호: 블록 제목}, 'findings': [...], 'regions': [...]}.
    블록 제목이 다른 판정(block_mismatches)은 행에서 뺀다."""
    rows: list[dict[str, Any]] = []
    for name in sorted(captures):
        analysis = analyses[name]
        regions_by_id = {region["id"]: region for region in analysis["regions"]}
        actual = {(analysis["order"].get(finding.get("consent_block_id")), finding["rule_id"]): finding for finding in analysis["findings"]}
        for item in captures[name]["expect"]:
            if not _title_matches(item, analysis):
                continue  # C5-05 는 사유 단위로 판정표에서 빼므로(R2-c 기준 2) 기록된 판정은 지표에 넣는다
            finding = actual.get((item["block"], item["rule"]))
            got = finding["status"] if finding else "not_applicable"
            if _judged_default(item, finding):
                continue  # 기본 확인필요(B2-02 불가피성 기본 질의)는 판정이 기록돼 있어도 지표에서 뺀다(결정 7) — default_review_rows 로 따로 센다
            category = classify(item["status"], got)
            row = {
                "capture": name, "split": captures[name].get("split", ""), "dataset": dataset_of(captures[name]), "device": captures[name].get("device", ""), "control": captures[name].get("control", ""),
                "layout": captures[name].get("layout", ""), "block": item["block"], "title": item.get("title", ""),
                "rule": item["rule"], "expected": item["status"], "got": got, "category": category, "wrong_violation": is_wrong_violation(item["status"], got),
                "reason": (finding or {}).get("reason", ""), "adjudicated": item.get("adjudicated") is True,
            }
            if row["adjudicated"]:
                row["blind_expected"] = item["blind_status"]
            if category in ERROR_CATEGORIES:
                row["ocr_suspect"] = ocr_signal(finding, regions_by_id, low_threshold)
                if "ocr_cause" in item:
                    row["ocr_cause"] = item["ocr_cause"]
            rows.append(row)
    return sorted(rows, key=lambda row: (row["capture"], row["block"], row["rule"]))


def _judged_default(item: Mapping[str, Any], finding: Mapping[str, Any] | None) -> bool:
    return item["rule"] in JUDGED_DEFAULT_EXCLUDE and finding is not None and is_default_review({**finding, "rule_id": item["rule"]})


def default_review_rows(captures: Mapping[str, Mapping[str, Any]], analyses: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    """판정이 기록됐지만 도구 사유가 기본 질의뿐이라 지표에서 뺀 행(결정 7). 분모 변화로 따로 보고한다."""
    out = []
    for name in sorted(captures):
        analysis = analyses[name]
        actual = {(analysis["order"].get(finding.get("consent_block_id")), finding["rule_id"]): finding for finding in analysis["findings"]}
        for item in captures[name]["expect"]:
            if _title_matches(item, analysis) and _judged_default(item, actual.get((item["block"], item["rule"]))):
                out.append({"capture": name, "block": item["block"], "rule": item["rule"], "expected": item["status"]})
    return sorted(out, key=lambda row: (row["capture"], row["block"], row["rule"]))


def missed_candidates(captures: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    """검수자가 판정표에 '도구 목록에 없는 문제'로 적은 것(judgments.yaml 의 missed). 일치율 분모에 넣지 않고 따로 센다."""
    out = []
    for name in sorted(captures):
        for item in captures[name].get("missed", []) or []:
            out.append({"capture": name, "split": captures[name].get("split", ""), "block": item.get("block"), "rule": item.get("rule", ""),
                        "status": item["status"], "note": item.get("note", "")})
    return sorted(out, key=lambda row: (row["capture"], row["block"] if row["block"] is not None else 0, row["rule"], row["status"], row["note"]))


def unlisted_findings(captures: Mapping[str, Mapping[str, Any]], analyses: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    """판정 목록 밖 지적. 판정표 제외 기준(수동 확인 규칙·기본 확인필요)은 뺀다. 블록이 없는 finding 도 판정표에 없으므로 뺀다."""
    out: list[dict[str, Any]] = []
    for name in sorted(analyses):
        analysis = analyses[name]
        listed = {(item["block"], item["rule"]) for item in captures.get(name, {}).get("expect", [])}
        for finding in analysis["findings"]:
            block = analysis["order"].get(finding.get("consent_block_id"))
            if block is None or (block, finding["rule_id"]) in listed or is_default_review(finding):
                continue
            out.append({"capture": name, "block": block, "rule": finding["rule_id"], "title": finding.get("title", ""), "status": finding["status"], "reason": finding.get("reason", "")})
    return sorted(out, key=lambda row: (row["capture"], row["block"], row["rule"]))


def before_adjudication(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """재검토 전(처음 블라인드 판정) 기준으로 다시 분류한 행. 재검토하지 않은 행은 그대로."""
    out = []
    for row in rows:
        if not row.get("adjudicated"):
            out.append(dict(row))
            continue
        expected = row["blind_expected"]
        out.append({**row, "expected": expected, "category": classify(expected, row["got"]), "wrong_violation": is_wrong_violation(expected, row["got"])})
    return out


def build_metrics(rows: Sequence[Mapping[str, Any]], unlisted: Sequence[Mapping[str, Any]], mismatches: Sequence[Mapping[str, Any]] = (),
                  missed: Sequence[Mapping[str, Any]] = (), holdout_captures: int = 0) -> dict[str, Any]:
    def group(key: str) -> dict[str, Any]:
        return {value: summarise([row for row in rows if row[key] == value]) for value in sorted({row[key] for row in rows})}

    def dataset(row: Mapping[str, Any]) -> str:
        return row.get("dataset") or ("dev" if row["split"] == "dev" else "holdout_unused")

    by_dataset = {key: summarise([row for row in rows if dataset(row) == key]) for key in DATASETS}  # 세 구분을 항상 낸다(없으면 0건)
    unlisted_counts = {status: sum(1 for row in unlisted if row["status"] == status) for status in STATUS_ORDER}
    return {
        "notice": DEV_ONLY_NOTICE if holdout_captures == 0 else "", "holdout_captures": holdout_captures,
        "overall": summarise(rows), "by_split": group("split"), "by_dataset": by_dataset, "by_device": group("device"), "by_control": group("control"), "by_layout": group("layout"),
        "by_rule": group("rule"), "by_capture": group("capture"),
        "wrong_violations": [row for row in rows if row["wrong_violation"]],
        "errors": [row for row in rows if row["category"] in ERROR_CATEGORIES],
        "block_mismatches": list(mismatches), "missed_candidates": list(missed),
        "unlisted": {"counts": unlisted_counts, "items": list(unlisted)},
        "before_adjudication": _before_adjudication_metrics(rows),
    }


def _match_count(rows: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    """판정 단위별 재검토 전·후 표에 쓰는 일치 수·판정 수(지표와 같은 분류)."""
    summary = summarise(rows)
    return {"match": summary["match"], "total": summary["total"], "wrong_violation": summary["wrong_violation"]}


def _before_adjudication_metrics(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """재검토 전·후를 함께 남기기 위한 재검토 전 지표와 재검토한 행 목록."""
    before = before_adjudication(rows)
    dataset = lambda row: row.get("dataset") or ("dev" if row["split"] == "dev" else "holdout_unused")  # noqa: E731
    changed = [{"capture": row["capture"], "dataset": dataset(row), "block": row["block"], "rule": row["rule"], "blind_status": row["blind_expected"],
                "status": row["expected"], "got": row["got"]} for row in rows if row.get("adjudicated")]
    captures = sorted({row["capture"] for row in changed})  # 재검토한 판정이 있는 판정 단위만(전·후 일치 수를 단위별로 남긴다)
    by_capture = {name: {"dataset": next(r["dataset"] for r in changed if r["capture"] == name),
                         "before": _match_count([row for row in before if row["capture"] == name]),
                         "after": _match_count([row for row in rows if row["capture"] == name])} for name in captures}
    return {"overall": summarise(before), "by_dataset": {key: summarise([row for row in before if dataset(row) == key]) for key in DATASETS},
            "by_capture": by_capture, "adjudicated": sorted(changed, key=lambda row: (row["capture"], row["block"], row["rule"]))}
