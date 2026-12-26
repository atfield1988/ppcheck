"""점검 보고서(HTML)와 판정표(CSV) 생성. 저장된 분석 결과만 읽으며 OCR을 다시 돌리지 않는다."""
from __future__ import annotations

import csv
import io
import re
from functools import lru_cache
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import config
from app.models import domain as m
from app.services import pipeline, review_scope, rule_engine

LABELS = {"violation": "위반", "deficient": "미흡", "needs_review": "확인필요", "conforming": "적합", "not_checked": "점검 안 함", "not_applicable": "해당없음"}
ANALYSIS_LABELS = {"queued": "대기 중", "running": "분석 중", "needs_review": "검수 필요", "completed": "완료", "failed": "실패"}
UNCHECKED_TITLE = "도구가 점검하지 않는 확인사항"
UNCHECKED_SCOPE_NOTE = "ISMS-P 3장(개인정보 처리단계별 요구사항) 확인사항 중 매핑 파일의 어떤 규칙에도 연결되지 않은 것입니다. 위 표에 나오지 않은 코드는 적합이 아니라 도구가 보지 않은 것입니다. 1·2장(관리체계 수립·운영, 보호대책 요구사항)은 화면 점검 도구 범위 밖이라 다루지 않습니다."
UNCHECKED_DEFAULT_REASON = "매핑된 규칙 없음"
UNMAPPED_TITLE = "ISMS-P 대응 항목 없음(법령 점검만)"
UNMAPPED_NOTE = "아래 규칙은 법령 준수 여부를 점검하지만 대응하는 ISMS-P 세부점검항목이 없어 위 ISMS-P 상태 표에 반영되지 않습니다. 판정은 지적 사항·판정 목록에 그대로 나옵니다."
CSV_COLUMNS = ["판정", "규칙ID", "규칙명", "블록", "Case", "사유", "근거 위치", "근거 문구", "충족 조건", "법적 근거", "법적 근거(카탈로그 전체·내부용)", "ISMS-P", "자동화 수준", "확인할 내용", "요청 증빙",
               "ISMS-P 상태 결정", "ISMS-P 매핑 버전", "검수 판정", "검수 메모"]
# 판정 근거 조문(실사용 점검 의견 22): 확정 사유에 이미 인용된 조문을 그대로 뽑는다(새 조문을 배정하지 않는다). '법'·'영'은 개인정보 보호법·시행령의
# 도구 표기이며 앞 글자가 한글이면(소득세법 등 다른 법률) 뽑지 않는다. 보고서 출력에만 쓰고 finding·result_hash 는 바꾸지 않는다.
LAW_CITATION = rule_engine.LAW_CITATION   # '취지'까지 뽑는다(2차 의견 20)
INLINE_CRITERIA = re.compile(r"\(((?:검수|점검) 기준\([^()]*\) — [^()]*)\)")   # '(검수 기준(권고) — …)'(재감사 R-18)
NOTICE_BASIS = "법 제22조제3항(비동의 처리)"


CLIENT_REF_COLUMN = "참조(내부 사유 문장)"
CLIENT_REVIEW_COLUMN = "검수"
# 제출용 보고서 머리 안내(2차 의견 4): 도구 내부 상태(카탈로그·분석·매핑 검토 상태) 대신 이 문장 하나
# 제출용에서 미점검·대응없음 목록 대신 쓰는 범위 문장(2차 의견 5). {count}: 도구가 점검하지 않는 ISMS-P 3장 확인사항 수(매핑에서 계산)
CLIENT_SCOPE_LIST = "본 점검은 화면 캡처로 확인할 수 있는 항목에 한정되며, ISMS-P 3장 세부점검항목 중 {count}개는 점검 범위에 포함되지 않습니다. 실제 처리가 화면과 같은지는 점검 범위에 포함되지 않습니다. ISMS-P 1·2장(관리체계 수립 및 운영, 보호대책 요구사항)은 점검 범위가 아닙니다."
# 2026-12-24 사용자 지시(묶음 9, IA-08): 카탈로그가 법무·CPO 승인 전이면 제출용 첫머리에 적는다
CLIENT_DRAFT = "초안: 이 결과는 법무·CPO 승인 전 기준으로 작성되었습니다. 확정된 점검 결과로 사용할 수 없습니다."
CATALOG_APPROVED = "법무·CPO 승인 완료"   # 카탈로그 status 가 이 값일 때만 승인된 것이다(그 밖의 값과 빈 값은 모두 승인 전)
INTERNAL_MARK = "내부 검토용"
INTERNAL_NOTE = "내부 검토용입니다. 고객에게는 제출용을 내려받아 전달하세요."
UNCOMPARED = "비교하지 않은 적합 {count}건: 비교할 내용이 화면에 없어 비교하지 않고 적합으로 둔 판정입니다({where}). 위 적합 수에 들어 있습니다."
MAPPING_CHANGED = "이 분석은 ISMS-P 매핑 {then}(으)로 만들었고, 지금 도구의 매핑은 {now}입니다. 점검하지 않는 확인사항 목록은 지금 매핑 기준입니다. 지금 매핑으로 보려면 다시 분석하세요."
NO_RECORD = "기록 없음(이전 분석)"
# 2026-12-06(외부 감사 처리안 04 7절): 화면에 적힌 내용만 점검하고 실제 처리가 화면과 같은지는 점검하지 않는다는 뜻을 분명히 한다(판정 불변).
# 2026-12-26 사용자 지시 D-7: 내부용·제출용 모두 첫머리에 적는다
DOCUMENT_ONLY = "동의서에 적힌 내용만 점검했으며 실제 운영은 점검하지 않았습니다."
CLIENT_SCOPE_BODY = DOCUMENT_ONLY + " 실제 개인정보 처리(수집·제공·위탁·광고 전송 등)가 동의서에 적힌 내용과 같은지는 따로 확인해야 합니다."
CLIENT_SCOPE = "본 결과는 자동 점검 도구의 결과를 컨설턴트가 검토하여 작성한 것으로, " + CLIENT_SCOPE_BODY
# 2026-12-11 사용자 결정 ②(프로젝트 전체 감사 전 수정): 제출용 판정은 검수 판정을 따르고, 검수 전 판정이 남아 있으면 머리말을 상태에 맞게 바꾼다.
CLIENT_SCOPE_PARTIAL = "본 결과는 자동 점검 도구의 결과에 컨설턴트 검토를 반영한 것으로, 검수 전 도구 판정 {count}건이 포함되어 있습니다. " + CLIENT_SCOPE_BODY
CLIENT_SCOPE_NONE = "본 결과는 자동 점검 도구의 결과로, 컨설턴트 검토 전입니다(검수 전 도구 판정 {count}건). " + CLIENT_SCOPE_BODY
# 평가한 블록이 0개인 화면(2026-12-23 사용자 결정 Q4): 검수할 판정이 없는 것을 '모두 검토함'·'이상 없음'으로 읽히게 쓰지 않는다
CLIENT_SCOPE_UNASSESSED = "화면 캡처에서 점검할 개인정보 동의·고지 내용을 찾지 못해 이 화면을 점검하지 못했습니다. 적합하다는 뜻이 아니며, 동의 문구가 보이는 화면으로 다시 확인해야 합니다."
UNASSESSED_ISSUES = "점검한 동의가 없어 위반·미흡 여부를 판정하지 못했습니다."
UNASSESSED_REVIEWS = "점검한 동의가 없어 확인필요 사항을 정하지 못했습니다."
REVIEW_DECIDED = "컨설턴트 검토 결과 {label}{particle} 판정했습니다."
PENDING_MARK = "검수 전"
PENDING_SUMMARY = "검수 전 도구 판정 {count}건 포함 — {breakdown}."
CLIENT_REASON_MISSING = "제출용 사유 보완 필요"
ISSUE_STATUSES = ("violation", "deficient", "needs_review")
# '점검 안 함'(DOCUMENT-ONLY, 2026-12-26 사용자 지시 D): 건수에서 빼고 수만 알린다. 목록은 고르면 부록으로 붙는다
NOT_CHECKED_NOTE = "점검 안 함 {count}건은 판정 건수에 넣지 않았습니다({kinds}). 적합하다는 뜻이 아닙니다."
NOT_CHECKED_ATTACHED = "목록은 부록에 있습니다."
NOT_CHECKED_HOW = "목록은 결과 화면의 '점검 안 함'에 있고, 보고서를 받을 때 고르면 부록으로 붙습니다."


@lru_cache(maxsize=None)   # 문장마다 부르므로 한 번만 읽는다(config 의 다른 YAML 과 같음)
def _client_spec() -> dict[str, Any]:
    import yaml

    return yaml.safe_load((config.DATA_DIR / "report_client.yaml").read_text(encoding="utf-8"))


def split_sentences(text: str) -> list[str]:
    """괄호 밖의 마침표 + 공백(또는 끝)에서 문장을 나눈다."""
    out, start, depth = [], 0, 0
    for index, char in enumerate(text):
        if char in "(「[":
            depth += 1
        elif char in ")」]":
            depth = max(0, depth - 1)
        elif char == "." and depth == 0 and (index + 1 == len(text) or text[index + 1].isspace()):
            out.append(text[start:index + 1].strip())
            start = index + 1
    if text[start:].strip():
        out.append(text[start:].strip())
    return [sentence for sentence in out if sentence]


def source_names(text: str) -> str:
    """안내서 약칭을 정식 명칭으로(내부용·제출용 모두, report_client.yaml names, 2차 의견 9). 분석 결과는 그대로 두고 보고서를 낼 때만 바꾼다."""
    for pattern, repl in _client_spec().get("names", []):
        text = re.sub(pattern, repl, text)
    return text


def client_sentences(text: str) -> list[tuple[str, int]]:
    """제출용 문장과 그 문장이 온 내부 사유의 문장 번호(1부터). 지운 문장은 빠지고, 바꾼 문장('추가 확인이 필요합니다.')은 한 번만 쓴다(실사용 점검 의견 23).
    문장은 정식 명칭으로 바꾼 뒤 나눈다 — 내부용 보고서에 보이는 사유와 문장 번호가 같도록."""
    text = source_names(text or "")
    spec = _client_spec()
    drops = [re.compile(pattern) for pattern in spec.get("drop", [])]
    replaces = [(re.compile(pattern), repl) for pattern, repl in spec.get("replace", [])]
    out = []
    for number, sentence in enumerate(split_sentences(text or ""), start=1):
        if any(pattern.search(sentence) for pattern in drops):
            continue
        converted = sentence
        for pattern, repl in replaces:
            converted = pattern.sub(repl, converted)
        if converted != sentence and any(converted == said for said, _ in out):
            continue
        out.append((converted, number))
    return out


def client_text(text: str) -> str:
    return " ".join(sentence for sentence, _ in client_sentences(text))


def convert_text(text: str, audience: str) -> str:
    return client_text(text) if audience == "client" else source_names(text)


def csv_columns(audience: str) -> list[str]:
    """보고서 CSV 열. 제출용은 내부 열을 숨기고 사유 뒤에 내부 사유 문장 번호(거꾸로 찾기)를 둔다."""
    if audience != "client":
        return list(CSV_COLUMNS)
    hidden = set(_client_spec().get("hide_columns", []))
    columns = [column for column in CSV_COLUMNS if column not in hidden]
    columns.insert(columns.index("사유") + 1, CLIENT_REF_COLUMN)
    columns.insert(columns.index("판정") + 1, CLIENT_REVIEW_COLUMN)   # 검수 완료·검수 전(2026-12-11 결정 ②)
    return columns


def judgment_basis(finding: dict[str, Any]) -> str:
    """보고서 '법적 근거' 칸: 위반·미흡·확인필요는 사유에 인용된 조문, 인용이 없거나 적합·해당없음이면 카탈로그 근거."""
    if finding.get("status") in ("violation", "deficient", "needs_review"):
        # 사유 끝 '(근거: …)'가 점검 기준·검수 기준이면 그 원문 전체를 쓴다(조문만 뽑으면 법정 근거처럼 읽힘 — 외부 감사 S2-18)
        tail = re.search(r"\(근거: ((?:[^()]|\([^()]*\))*)\)\s*$", finding.get("reason") or "")
        if tail and re.search(r"점검 기준|검수 기준", tail.group(1)):
            return tail.group(1)
        # 사유 안 '(검수 기준(…) — …)' 괄호도 같은 원리로 원문 전체를 쓴다(재감사 R-18 — A형 포괄 목적·보유기간 사유는 조문이 그 요소를 요구하지 않는다고 말함)
        inline = INLINE_CRITERIA.search(finding.get("reason") or "")
        if inline:
            return inline.group(1)
        cited = list(dict.fromkeys(match.group(0).strip().rstrip(",") for match in LAW_CITATION.finditer(finding.get("reason") or "")))
        if cited:
            return " / ".join(cited)
    if finding.get("rule_id") == "CMN-03-01" and finding.get("status") in ("conforming", "not_applicable") and str(finding.get("case_id") or "").startswith("A-"):
        return NOTICE_BASIS   # 안내(A형)는 동의 조문(카탈로그 근거)이 아니라 비동의 처리 고지(재감사 R-18)
    return finding.get("legal_basis", "")

_env = Environment(loader=FileSystemLoader(str(config.TEMPLATE_DIR), encoding="utf-8"), autoescape=select_autoescape(["html", "xml"]), undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)


def mapping_meta() -> dict[str, str]:
    """카탈로그 빌드에 들어 있는 ISMS-P 매핑 파일의 version·status(seed_data/rule_isms_p_mapping.yaml)."""
    meta = config.catalog().get("isms_p_mapping", {})
    return {"version": str(meta.get("version", "")), "status": str(meta.get("status", "")), "status_label": str(meta.get("status_label", ""))}


def is_draft(analysis: m.Analysis) -> bool:
    """이 분석의 판정 기준(카탈로그)이 법무·CPO 승인 전인가. 승인된 카탈로그와 다른 버전으로 만든 분석도 승인 전 기준이다."""
    catalog = config.catalog()
    return str(catalog.get("status", "")).strip() != CATALOG_APPROVED or analysis.rule_version != catalog["catalog_version"]


def mapping_changed(analysis: m.Analysis) -> bool:
    return analysis.mapping_version != mapping_meta()["version"]


def mapping_label(analysis: m.Analysis) -> str:
    """보고서 버전 행·CSV 매핑 버전 열 표시: `1.1.0 / 사용자 검토 중(…, 인증심사원 검토 전) [user_review_in_progress]`.
    지금과 다른 매핑으로 만든 분석이면 그 버전만 적는다 — 검토 상태는 지금 매핑의 것이다(IA-67)."""
    if mapping_changed(analysis):
        return analysis.mapping_version or NO_RECORD
    meta = mapping_meta()
    if not (meta["version"] or meta["status"]):
        return ""
    readable = meta["status_label"] or meta["status"]
    return f"{meta['version']} / {readable}" + (f" [{meta['status']}]" if meta["status_label"] and meta["status"] else "")


def unchecked_items() -> list[dict[str, str]]:
    """매핑되지 않은 ISMS-P 3장 확인사항(카탈로그 빌드의 `isms_p_unchecked`). 코드 순."""
    return [{"code": item["code"], "control_id": item["control_id"], "title": item["title"], "check_item": item["check_item"], "reason": item.get("note") or UNCHECKED_DEFAULT_REASON}
            for item in config.catalog().get("isms_p_unchecked", [])]


def unmapped_rules() -> list[dict[str, str]]:
    """ISMS-P 확인사항에 대응하지 않는 규칙(빈 매핑, 카탈로그 빌드의 `isms_p_unmapped_rules`). 카탈로그 규칙 순."""
    return [{"rule_id": item["rule_id"], "title": item["title"], "legal_basis": item["legal_basis"], "reason": item["note"]}
            for item in config.catalog().get("isms_p_unmapped_rules", [])]


def _excluded_from_review(finding: dict[str, Any]) -> bool:
    """검수 전 건수에서 빼는 판정: '점검 안 함'과 블록 없는 해당없음(규칙 자체가 적용되지 않음)."""
    return bool(finding["not_checked"]) or (finding["status"] == "not_applicable" and not finding.get("consent_block_id"))


def flagged_by_tool(finding: dict[str, Any]) -> bool:
    """도구가 동의서에서 지적하거나 확인필요로 둔 판정인가. '점검 안 함'의 사유('찾지 못했습니다')는 검수자의 지적을 설명하지 못한다."""
    return finding.get("tool_status", finding["status"]) in ISSUE_STATUSES and not finding.get("tool_not_checked", finding["not_checked"])


def final_findings(findings: list[dict[str, Any]], reviews: dict[tuple[str, str | None], Any]) -> list[dict[str, Any]]:
    """검수 판정을 반영한 최종 판정(2026-12-11 사용자 결정 ②). finding 마다 tool_status(도구 판정)·status(최종 판정)·review_state 를 붙인다.

    - 검수자가 판정을 적었으면(expected_status) 그 판정, '동의'(expected_status 없음)는 검수 뒤 도구 판정이 바뀌지 않았을 때만 검수로 센다.
    - review_state: reviewed(검수) · pending(검수 전) · excluded(점검 안 함·블록 없는 해당없음 — 검수 전 건수에서 뺌).
    - not_checked: 검수자가 판정을 바꾼 행은 그 판정으로 세므로 None(tool_not_checked 는 도구 판정의 것).
    저장된 finding·result_hash 는 바꾸지 않는다(보고서를 낼 때만 계산)."""
    out = []
    for finding in findings:
        row = reviews.get((finding["rule_id"], finding.get("consent_block_id")))
        tool = finding["status"]
        if row is not None and row.expected_status:
            final, reviewed = row.expected_status, True
        else:
            final, reviewed = tool, row is not None and row.tool_status == tool
        item = {**finding, "tool_status": tool, "status": final, "tool_not_checked": finding["not_checked"], "not_checked": finding["not_checked"] if final == tool else None, "client_reason": row.client_reason if row is not None else ""}
        item["review_state"] = "excluded" if _excluded_from_review(item) else ("reviewed" if reviewed else "pending")
        out.append(item)
    return out


def review_coverage(final: list[dict[str, Any]]) -> dict[str, Any]:
    """검수 전 건수와 최종 판정 상태별 내역."""
    pending = [finding for finding in final if finding["review_state"] == "pending"]
    by_status = {status: sum(1 for finding in pending if finding["status"] == status) for status in rule_engine.STATUS_PRIORITY}
    return {"pending": len(pending), "reviewed": sum(1 for finding in final if finding["review_state"] == "reviewed"), "by_status": by_status,
            "breakdown": " · ".join(f"{LABELS[status]} {count}" for status, count in by_status.items())}


def _saved(session: Session, analysis: m.Analysis) -> tuple[list[dict[str, Any]], list[m.Review]]:
    findings = [review_scope.mark(row.data) for row in session.scalars(select(m.Finding).where(m.Finding.analysis_id == analysis.id).order_by(m.Finding.order_index)).all()]
    reviews = session.scalars(select(m.Review).where(m.Review.analysis_id == analysis.id).order_by(m.Review.rule_id, m.Review.consent_block_id)).all()
    return findings, list(reviews)


def unmatched_reviews(findings: list[dict[str, Any]], reviews: list[m.Review]) -> list[m.Review]:
    """짝이 되는 판정이 없는 검수 판정(글자 수정이나 Case 변경으로 그 규칙이 더 적용되지 않음). 보고서 본문에 나올 곳이 없어 따로 보인다(IA-62)."""
    keys = {(finding["rule_id"], finding.get("consent_block_id")) for finding in findings}
    return [row for row in reviews if (row.rule_id, row.consent_block_id) not in keys]


def review_summary(session: Session, analysis: m.Analysis) -> dict[str, Any]:
    """제출용을 받기 전에 알릴 수. 보고서와 같은 계산을 쓴다."""
    findings, reviews = _saved(session, analysis)
    final = final_findings(findings, {(row.rule_id, row.consent_block_id): row for row in reviews})
    coverage = review_coverage(final)
    missing = [item for item in final if not flagged_by_tool(item) and item["review_state"] == "reviewed" and item["status"] in ISSUE_STATUSES and not item["client_reason"]]
    return {"pending": coverage["pending"], "reviewed": coverage["reviewed"], "pending_by_status": coverage["by_status"], "unmatched": len(unmatched_reviews(findings, reviews)), "reason_missing": len(missing)}


def client_scope(coverage: dict[str, Any], assessed: int) -> str:
    """제출용 머리말: 평가한 블록(assessed)이 0개 → 점검하지 못함, 검수 0건 → 검토 전, 모두 검수 → 기존 문장, 일부 검수 → 검수 전 건수 포함.
    검수 건수를 먼저 본다 — 검수할 판정이 0건인 것은 '모두 검수함'이 아니다."""
    if not assessed:
        return CLIENT_SCOPE_UNASSESSED
    if not coverage["reviewed"]:
        return CLIENT_SCOPE_NONE.format(count=coverage["pending"])
    if not coverage["pending"]:
        return CLIENT_SCOPE
    return CLIENT_SCOPE_PARTIAL.format(count=coverage["pending"])


def review_decided(status: str) -> str:
    label = LABELS[status]
    return REVIEW_DECIDED.format(label=label, particle="로" if label.endswith(("요",)) or label == "확인필요" else "으로")


def client_reviewed_text(item: dict[str, Any]) -> dict[str, Any]:
    """검수자가 판정을 바꾼 행의 제출용 사유. 지적 계열끼리 → 고정 문장 + 도구 사유, 그 밖 → 고정 문장만(도구 사유·충족 조건·질의 빼기).
    검수 메모는 쓰지 않는다. 적합·해당없음 → 지적이면 검수자가 적은 제출용 사유를 붙이고, 적지 않았으면 내부 보고서에 '제출용 사유 보완 필요'(CLIENT-REASON)."""
    tool, final = item["tool_status"], item["status"]
    if tool == final:
        return item
    head = review_decided(final)
    if flagged_by_tool(item) and final in ISSUE_STATUSES:
        return {**item, "reason": f"{head} {item.get('reason', '')}".strip()}
    if final in ISSUE_STATUSES:
        head = f"{head} {item.get('client_reason', '')}".strip()
    return {**item, "reason": head, "reason_sources": [], "recommendation": "", "audit_questions": [], "evidence_required": []}


def block_index(blocks: list[m.ConsentBlock]) -> dict[str, dict[str, Any]]:
    """블록 id → 사람이 보는 순번(1부터)과 제목 요지."""
    index = {}
    for block in blocks:
        title = ((block.data or {}).get("header_text") or "").strip()
        index[block.id] = {"number": block.order_index + 1, "title": title if len(title) <= 24 else title[:24] + "…"}
    return index


def summary_items(session: Session, analysis_id: str) -> list[dict[str, Any]]:
    """저장된 finding 에서 즉석 계산하는 ISMS-P 요약(저장하지 않으므로 result_hash 와 무관하다)."""
    blocks = session.scalars(select(m.ConsentBlock).where(m.ConsentBlock.analysis_id == analysis_id).order_by(m.ConsentBlock.order_index)).all()
    findings = [review_scope.mark(row.data) for row in session.scalars(select(m.Finding).where(m.Finding.analysis_id == analysis_id).order_by(m.Finding.order_index)).all()]
    return rule_engine.rollup(review_scope.shown(findings), block_index(list(blocks)))


def _collect(session: Session, analysis: m.Analysis, audience: str = "internal") -> dict[str, Any]:
    project = session.get(m.Project, analysis.project_id)
    assets = session.scalars(select(m.Asset).where(m.Asset.project_id == analysis.project_id).order_by(m.Asset.sort_order, m.Asset.created_at, m.Asset.id)).all()
    used = {page["asset_id"] for page in analysis.pages}
    blocks = session.scalars(select(m.ConsentBlock).where(m.ConsentBlock.analysis_id == analysis.id).order_by(m.ConsentBlock.order_index)).all()
    findings, saved_reviews = _saved(session, analysis)
    block_label = {block.id: f"블록 {block.order_index + 1}" for block in blocks}
    block_number = {block.id: block.order_index + 1 for block in blocks}
    block_title = {block.id: ((block.data or {}).get("header_text") or "").strip().rstrip(" >").strip() for block in blocks}
    block_rows = []
    for block in blocks:
        statuses = [finding["status"] for finding in review_scope.shown(findings) if finding.get("consent_block_id") == block.id]
        data = block.data or {}
        block_rows.append({"order_index": block.order_index, "header_text": data.get("header_text", ""), "document_type": data.get("document_type", ""), "case_ids": data.get("case_ids", []), "worst": rule_engine.worst(statuses) if statuses else None})
    reviews = {(row.rule_id, row.consent_block_id): row for row in saved_reviews}
    final = final_findings(findings, reviews)
    coverage = review_coverage(final)
    final_by_key = {(item["rule_id"], item.get("consent_block_id")): item for item in final}

    def review_of(finding: dict[str, Any]) -> dict[str, Any] | None:
        row = reviews.get((finding["rule_id"], finding.get("consent_block_id")))
        if row is None:
            return None
        expected = row.expected_status or row.tool_status
        stale = row.expected_status is None and row.tool_status != finding["status"]   # '동의' 뒤 도구 판정이 바뀜 → 검수 전으로 센다
        added = not flagged_by_tool(finding) and expected in ISSUE_STATUSES and row.expected_status is not None
        return {"expected": expected, "corrected": row.expected_status is not None, "agrees": expected == finding["status"], "note": row.note, "stale": stale, "client_reason": row.client_reason if added else "", "client_reason_missing": added and not row.client_reason}

    titles = {rule["rule_id"]: rule["title"] for rule in config.catalog_rules()}
    slot_of = slot_regions(session, analysis.id)
    enriched = [{**finding, "block_label": block_label.get(finding.get("consent_block_id")), "block_number": block_number.get(finding.get("consent_block_id")),
                 "block_title_full": block_title.get(finding.get("consent_block_id"), ""), "review": review_of(finding),
                 "locations": evidence_locations(finding.get("evidence", []), slot_of), "judgment_basis": judgment_basis(finding)} for finding in findings]
    # 남는 확인필요에는 카탈로그의 운영·증빙 질의 대신 동의서에서 볼 내용을 적는다. '점검 안 함'의 질의·증빙은 부록에 쓴다
    enriched = [{**finding, "audit_questions": looks, "evidence_required": []} if (looks := review_scope.look_at(finding)) else finding for finding in enriched]
    if audience != "client":
        # 내부용: 안내서 약칭만 정식 명칭으로(2차 의견 9). 제출용은 아래 문장 변환이 같은 일을 한다
        enriched = [{**finding, "reason": source_names(finding.get("reason", "")), "recommendation": source_names(finding.get("recommendation", "")),
                     "audit_questions": [source_names(item) for item in finding.get("audit_questions", [])],
                     "evidence_required": [source_names(item) for item in finding.get("evidence_required", [])]} for finding in enriched]
    if audience == "client":
        # 제출용: 사유·충족 조건·질의·요청 증빙을 문장 단위로 변환한다(분석 결과는 그대로, 의견 23). 내부 사유 문장 번호를 남긴다.
        enriched = [{**finding, "reason": client_text(finding.get("reason", "")), "reason_sources": [number for _, number in client_sentences(finding.get("reason", ""))],
                     "recommendation": client_text(finding.get("recommendation", "")), "audit_questions": [client_text(item) for item in finding.get("audit_questions", [])],
                     "evidence_required": [client_text(item) for item in finding.get("evidence_required", [])]} for finding in enriched]
        # 제출용 판정은 검수 판정(2026-12-11 사용자 결정 ②): 상태·검수 상태를 최종 판정으로 바꾸고, 판정이 바뀐 행은 사유를 고친다
        enriched = [client_reviewed_text({**finding, **{key: final_by_key[(finding["rule_id"], finding.get("consent_block_id"))][key] for key in ("status", "tool_status", "review_state", "client_reason", "not_checked", "tool_not_checked")}})
                    for finding in enriched]
        block_rows = [{**row, "worst": rule_engine.worst(statuses) if (statuses := [item["status"] for item in review_scope.shown(final) if item.get("consent_block_id") == block.id]) else None}
                      for row, block in zip(block_rows, blocks)]
    order = rule_engine.STATUS_PRIORITY
    assessed = sum(1 for block in blocks if pipeline.is_assessed({"is_master": block.is_master, "data": block.data}))
    index = block_index(list(blocks))
    basis = review_scope.shown(final if audience == "client" else findings)
    summary = [item for item in rule_engine.rollup(basis, index) if item["status"] != "not_applicable"]
    if audience == "client":
        for item in summary:
            item["has_pending"] = any(finding["review_state"] == "pending" and finding["status"] == item["status"] and item["control_id"] in finding.get("isms_p_controls", []) for finding in final)
    left_out = [finding for finding in basis if finding["not_checked"]]
    final_summary = {item["control_id"]: item["status"] for item in rule_engine.rollup(review_scope.shown(final))} if reviews and audience != "client" else {}
    return {
        "project": project,
        "analysis": analysis,
        "assets": [asset for asset in assets if asset.id in used] or list(assets),
        "blocks": block_rows,
        "findings": sorted(enriched, key=lambda item: order.index(item["status"])),
        "summary": summary,
        "counts": {status: sum(1 for finding in basis if finding["status"] == status) for status in order},
        "left_out_note": NOT_CHECKED_NOTE.format(count=len(left_out), kinds=review_scope.left_out(left_out)) if left_out else "",
        # 내부용: 검수 기록이 있을 때만 검수 반영 개수·ISMS-P 검수 반영 상태를 덧붙인다(없으면 지금 보고서와 같다)
        "final_counts": {status: sum(1 for finding in review_scope.shown(final) if finding["status"] == status) for status in order} if reviews and audience != "client" else None,
        "final_summary": final_summary,
        "coverage": coverage,
        "client_scope": client_scope(coverage, assessed),
        "client_draft": CLIENT_DRAFT if audience == "client" and is_draft(analysis) else "",
        "uncompared": uncompared_text([item for item in basis if rule_engine.compared_nothing(item)], block_label),
        "assessed_count": assessed,
        # OCR 모델 파일 불일치 안내는 도구 실행 환경 문제라 내부 보고서에만(S6-02, 2026-12-11 결정 ④)
        "notices": [{**notice, "message": convert_text(notice["message"], audience)} for notice in pipeline.load_notices(session, analysis)
                    if audience != "client" or notice["code"] != "ocr_model_mismatch"],
        "runtime_label": " · ".join(f"{name} {value}" for name, value in (analysis.runtime_versions or {}).items() if value is not None),
        "audience": audience,
        "review_count": len(reviews),
        "unmatched": [{"rule_id": row.rule_id, "title": titles.get(row.rule_id, ""), "block_label": block_label.get(row.consent_block_id) or "-", "tool": row.tool_status, "expected": row.expected_status or row.tool_status, "note": row.note}
                      for row in unmatched_reviews(findings, saved_reviews)] if audience != "client" else [],
        # '맞음' 확인과 그 취소(LETTERS-BUTTON), 동의 수단 입력(CONSENT-INPUT)은 고친 것이 아니라 따로 적는다
        "correction_count": sum("text_confirmed" not in patch for patch in session.scalars(select(m.Correction.patch).where(m.Correction.analysis_id == analysis.id, m.Correction.consent_block_id.is_(None)))),
        "consent_input": consent_input_text(analysis.pages or [], list(blocks)),
        "confirmed_letters": confirmed_letters_text(list(pipeline.letters_states(session, analysis).values())),
        "manual_slot_count": session.scalar(select(func.count()).select_from(m.Slot).where(m.Slot.analysis_id == analysis.id, m.Slot.source == "manual")) or 0,
    }


CONTROL_LABELS = {"present": "있음", "absent": "없음", "unknown": "모름"}
STATE_LABELS = {"on": "처음 켜짐", "off": "처음 꺼짐", "as_shown": "처음 상태는 화면에 보이는 그대로"}


def consent_input_text(pages: list[dict[str, Any]], blocks: list[m.ConsentBlock]) -> str:
    """사용자가 입력한 동의 체크박스: 모름이 아닌 장과, 따로 입력한 동의(내부용에만, CONSENT-INPUT)."""
    def said(control: str, state: str | None) -> str:
        return CONTROL_LABELS[control] + (f"({STATE_LABELS[state]})" if state in STATE_LABELS else "")

    parts = [f"{page['page_index'] + 1}장 {said(page['consent_control'], page.get('initial_state'))}" for page in pages if page.get("consent_control")]
    parts += [f"블록 {block.order_index + 1} {said(block.consent_control, block.initial_state)}" for block in blocks if block.consent_control is not None]
    return " · ".join(parts) or "모두 모름"


def confirmed_letters_text(states: list[str | None]) -> str:
    """사람이 확인한 글자 줄 수: '읽은 글자가 맞음'으로 확인한 줄과 글자를 고친 줄(LETTERS-BUTTON, 내부용에만)."""
    confirmed, edited = states.count("confirmed"), states.count("edited")
    return f"{confirmed + edited}줄" + (f"(맞음 확인 {confirmed}줄 · 글자 고침 {edited}줄)" if confirmed + edited else "")


def uncompared_text(findings: list[dict[str, Any]], block_label: dict[str, str]) -> str:
    """'비교하지 않은 적합 N건'과 그 규칙·블록(없으면 빈 글). 판정과 집계는 바꾸지 않는다(IA-155)."""
    if not findings:
        return ""
    rules: dict[str, list[str]] = {}
    for finding in findings:
        rules.setdefault(finding["rule_id"], []).append(block_label.get(finding.get("consent_block_id"), ""))
    return UNCOMPARED.format(count=len(findings), where=", ".join(" ".join([rule, "·".join(label for label in labels if label)]).strip() for rule, labels in sorted(rules.items())))


SCOPE_CONFORMING_MARK = "화면으로 확인한 범위에서 적합"


def scope_conforming(item: dict[str, Any]) -> bool:
    """ISMS-P 항목이 적합이지만 연결 규칙 일부가 해당없음(화면에서 점검하지 않음)이나 '점검 안 함'인가(2차 의견 8, 내부용·제출용 모두). 상태는 그대로 둔다."""
    counts = item.get("status_counts", {})
    return item["status"] == "conforming" and bool(counts.get("not_applicable") or counts.get("not_checked"))


def control_status_label(item: dict[str, Any]) -> str:
    """CSV 'ISMS-P 상태 결정' 칸의 상태 표기 — 범위 한정 적합은 '적합, 화면으로 확인한 범위'(2차 의견 8)."""
    return f"{LABELS[item['status']]}, 화면으로 확인한 범위" if scope_conforming(item) else LABELS[item["status"]]


def is_open(finding: dict[str, Any]) -> bool:
    """남는 확인필요(점검 안 함이 아닌 것)."""
    return finding["status"] == "needs_review" and not finding["not_checked"]


def questionnaire(findings: list[dict[str, Any]], audience: str) -> list[dict[str, Any]]:
    """확인필요 사항(5절)과 '점검 안 함' 부록의 행. 내부용은 판정마다 한 행. 제출용은 같은 (규칙, 확인할 내용)을 한 행으로 합쳐 대상 블록을 적는다(2차 의견 6)."""
    def row(finding: dict[str, Any]) -> dict[str, Any]:
        kind = finding["not_checked"]
        return {"rule_id": finding["rule_id"], "title": finding["title"], "blocks": [finding["block_number"]] if finding.get("block_number") else [], "block_label": finding.get("block_label"),
                "audit_questions": list(finding.get("audit_questions", [])), "evidence_required": list(finding.get("evidence_required", [])),
                "reasons": [review_scope.kind_reason(kind) if kind else finding.get("reason", "")]}

    if audience != "client":
        return [row(finding) for finding in findings]
    rows: list[dict[str, Any]] = []
    merged: dict[tuple[str, tuple[str, ...]], dict[str, Any]] = {}
    for finding in findings:
        key, own = (finding["rule_id"], tuple(finding.get("audit_questions", []))), row(finding)
        if key not in merged:
            merged[key] = {**own, "_reasons": [(finding.get("block_number"), own["reasons"][0])]}
            rows.append(merged[key])
            continue
        target = merged[key]
        target["blocks"] = sorted({*target["blocks"], *own["blocks"]})
        target["evidence_required"] = list(dict.fromkeys([*target["evidence_required"], *own["evidence_required"]]))
        target["_reasons"].append((finding.get("block_number"), own["reasons"][0]))
    for target in rows:
        reasons = target.pop("_reasons")
        texts = list(dict.fromkeys(text for _, text in reasons))
        target["reasons"] = texts if len(texts) == 1 else [f"#{number}: {text}" if number else text for number, text in reasons]
    return rows


def is_explained_not_applicable(finding: dict[str, Any]) -> bool:
    """블록에 붙은 해당없음(안내문 전환 대상이라 건너뛴 점검 등, 사유가 있음). 규칙 전체가 적용되지 않는 해당없음(블록 없음)과 달리 보고서·판정표·화면에 보인다."""
    return finding["status"] == "not_applicable" and bool(finding.get("consent_block_id")) and bool(finding.get("reason"))


def left_out_note(data: dict[str, Any], attached: bool) -> str:
    """'점검 안 함' 건수 한 줄(없으면 빈 글). 도구 조작 안내는 내부용에만."""
    if not data["left_out_note"]:
        return ""
    return " ".join([data["left_out_note"], *([NOT_CHECKED_ATTACHED] if attached else [NOT_CHECKED_HOW] if data["audience"] != "client" else [])])


def render_html(session: Session, analysis: m.Analysis, audience: str = "internal", include_not_checked: bool = False) -> str:
    data = _collect(session, analysis, audience)
    catalog = config.catalog()
    return _env.get_template("audit_report.html").render(
        **data,
        issues=[finding for finding in data["findings"] if finding["status"] in ("violation", "deficient")],
        questionnaire=questionnaire([finding for finding in data["findings"] if is_open(finding)], audience),
        left_out_line=left_out_note(data, include_not_checked),
        left_out=questionnaire([finding for finding in data["findings"] if finding["not_checked"]], audience) if include_not_checked else [],
        document_only=DOCUMENT_ONLY,
        scope_conforming_mark=SCOPE_CONFORMING_MARK,
        skipped=[finding for finding in data["findings"] if is_explained_not_applicable(finding)],
        disagreements=[finding for finding in data["findings"] if finding.get("review") and not finding["review"]["agrees"]],
        labels=LABELS,
        status_order=rule_engine.STATUS_PRIORITY,
        analysis_status=ANALYSIS_LABELS.get(analysis.status, analysis.status),
        catalog_status=catalog.get("status", ""),
        mapping_status=mapping_meta()["status_label"] or mapping_meta()["status"],
        mapping_version=analysis.mapping_version or NO_RECORD,
        mapping_label=mapping_label(analysis),
        mapping_changed=MAPPING_CHANGED.format(then=analysis.mapping_version or NO_RECORD, now=mapping_meta()["version"]) if mapping_changed(analysis) else "",
        internal_mark=INTERNAL_MARK,
        internal_note=INTERNAL_NOTE,
        unchecked=unchecked_items(),
        unchecked_title=UNCHECKED_TITLE,
        unchecked_scope_note=UNCHECKED_SCOPE_NOTE,
        unmapped=unmapped_rules(),
        unmapped_title=UNMAPPED_TITLE,
        unmapped_note=UNMAPPED_NOTE,
        pending_mark=PENDING_MARK,
        pending_summary=PENDING_SUMMARY.format(count=data["coverage"]["pending"], breakdown=data["coverage"]["breakdown"]),
        client_reason_missing=CLIENT_REASON_MISSING,
        unassessed_issues=UNASSESSED_ISSUES,
        unassessed_reviews=UNASSESSED_REVIEWS,
        client_scope_list=CLIENT_SCOPE_LIST.format(count=len(unchecked_items())),
    )


def _location(item: dict[str, Any]) -> str:
    box = ", ".join(str(int(round(value))) for value in item["bbox"])
    prefix = "탐색 범위 " if item.get("kind") == "search_area" else ""
    return f"{prefix}{item['page_index'] + 1}장 [{box}]"


def evidence_locations(evidence: list[dict[str, Any]], slot_of: dict[str, str]) -> list[dict[str, Any]]:
    """보고서 '근거 위치'(실사용 점검 의견 6 — 1단계). 같은 슬롯·같은 장의 근거 영역(줄바꿈으로 갈라진 값 줄)을 셀 하나로 합치고 행 라벨을 붙인다.
    라벨 칸(줄 전체가 라벨)은 값 칸이 있으면 합치지 않는다. 슬롯 밖 영역·탐색 범위는 그대로 둔다. finding(result_hash)은 바꾸지 않는다.
    slot_of: 영역 id → 슬롯 이름."""
    from app.services.slot_detector import label_of

    labels = config.patterns()["slot_labels"]
    out: list[dict[str, Any]] = []
    groups: dict[tuple[str, int], int] = {}
    label_only: set[int] = set()
    for item in evidence:
        slot = slot_of.get(item.get("region_id") or "")
        if item.get("kind") == "search_area" or not slot:
            out.append({**item, "label": ""})
            continue
        is_label = bool(label_of(item.get("quote") or ""))
        key = (slot, item["page_index"])
        if key not in groups:
            groups[key] = len(out)
            out.append({**item, "bbox": list(item["bbox"]), "label": labels.get(slot, slot)})
            if is_label:
                label_only.add(groups[key])
            continue
        index = groups[key]
        group = out[index]
        if is_label:
            continue  # 값 칸이 이미 있거나 라벨 칸끼리다
        if index in label_only:
            out[index] = {**item, "bbox": list(item["bbox"]), "label": group["label"]}  # 라벨 칸 대신 값 칸
            label_only.discard(index)
            continue
        box = group["bbox"]
        group["bbox"] = [min(box[0], item["bbox"][0]), min(box[1], item["bbox"][1]), max(box[2], item["bbox"][2]), max(box[3], item["bbox"][3])]
        group["quote"] = " ".join(part for part in (group.get("quote") or "", item.get("quote") or "") if part)
    return out


def location_text(item: dict[str, Any]) -> str:
    return (f"{item['label']}: " if item.get("label") else "") + _location(item)


def slot_regions(session: Session, analysis_id: str) -> dict[str, str]:
    """영역 id → 슬롯 이름(자동 슬롯 먼저, 같은 영역은 처음 것)."""
    out: dict[str, str] = {}
    for row in session.scalars(select(m.Slot).where(m.Slot.analysis_id == analysis_id).order_by(m.Slot.source, m.Slot.order_index)).all():
        for region_id in row.region_ids or []:
            out.setdefault(region_id, row.slot_type)
    return out


REVIEW_COLUMNS = ["파일", "블록", "블록 제목", "규칙", "규칙명", "도구 판정", "사유", "검수 판정", "메모"]


def render_review_csv(session: Session, analysis: m.Analysis) -> bytes:
    """검수 판정을 scripts/import_review_sheet.py 가 읽는 판정표 형식으로 내보낸다. 파일 열은 첫 캡처의 원래 파일명이다."""
    assets = {asset.id: asset for asset in session.scalars(select(m.Asset).where(m.Asset.project_id == analysis.project_id)).all()}
    first = assets.get(analysis.pages[0]["asset_id"]) if analysis.pages else None
    filename = first.filename if first else ""
    blocks = {block.id: block for block in session.scalars(select(m.ConsentBlock).where(m.ConsentBlock.analysis_id == analysis.id)).all()}
    findings = {(row.rule_id, row.consent_block_id): row for row in session.scalars(select(m.Finding).where(m.Finding.analysis_id == analysis.id)).all()}
    reviews = session.scalars(select(m.Review).where(m.Review.analysis_id == analysis.id)).all()
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(REVIEW_COLUMNS)
    rows = []
    for review in reviews:
        block = blocks.get(review.consent_block_id)
        finding = findings.get((review.rule_id, review.consent_block_id))
        data = finding.data if finding else {}
        rows.append([filename, str(block.order_index + 1) if block else "", (block.data or {}).get("header_text", "") if block else "", review.rule_id, data.get("title", ""),
                     LABELS[review.tool_status], data.get("reason", ""), LABELS[review.expected_status] if review.expected_status else "", review.note])
    rows.sort(key=lambda row: (int(row[1] or 0), row[3]))
    writer.writerows(rows)
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def render_csv(session: Session, analysis: m.Analysis, include_not_applicable: bool = False, audience: str = "internal", include_not_checked: bool = False) -> bytes:
    """엑셀에서 바로 열리도록 UTF-8 BOM 을 붙인 CSV. audience=client 는 제출용(내부 열 숨김, 문장 변환, 의견 23)."""
    data = _collect(session, analysis, audience)
    columns = csv_columns(audience)
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(columns)

    def emit(values: dict[str, str]) -> None:
        writer.writerow([values.get(column, "") for column in columns])

    version = mapping_label(analysis)
    if audience != "client":
        emit({"판정": "안내", "사유": f"{INTERNAL_NOTE} {DOCUMENT_ONLY}"})
    if audience == "client":
        emit({"판정": "안내", "사유": f"{data['client_draft']} {data['client_scope']}".strip()})   # 제출용 머리 안내(2차 의견 4, 검수 상태에 맞게 — 2026-12-11 결정 ②)
    for notice in data["notices"]:  # 판정이 아닌 안내 행(라이트 화면에는 없음)
        emit({"판정": "안내", "사유": (f"{notice['page_index'] + 1}장: " if notice["page_index"] is not None else "") + notice["message"]})
    if data["left_out_note"]:
        emit({"판정": "안내", "사유": left_out_note(data, include_not_checked)})
    ordered = [finding for finding in data["findings"] if not finding["not_checked"]] + [finding for finding in data["findings"] if finding["not_checked"] and include_not_checked]
    for finding in ordered:
        if finding["status"] == "not_applicable" and not include_not_applicable and not is_explained_not_applicable(finding):
            continue
        evidence = finding["locations"]
        emit({
            "판정": LABELS["not_checked" if finding["not_checked"] else finding["status"]], "규칙ID": finding["rule_id"], "규칙명": finding["title"], "블록": finding.get("block_label") or "", "Case": finding.get("case_id") or "",
            "사유": review_scope.kind_reason(finding["not_checked"]) if finding["not_checked"] else finding.get("reason", ""),
            CLIENT_REF_COLUMN: "" if finding["not_checked"] else ",".join(str(number) for number in finding.get("reason_sources", [])),
            "근거 위치": " / ".join(location_text(item) for item in evidence), "근거 문구": " / ".join(item.get("quote", "") for item in evidence if item.get("quote")),
            "충족 조건": finding.get("recommendation", ""), "법적 근거": finding["judgment_basis"], "법적 근거(카탈로그 전체·내부용)": finding.get("legal_basis", ""),
            "ISMS-P": ", ".join(finding.get("isms_p_controls", [])), "자동화 수준": finding.get("automation_level", ""),
            "확인할 내용": " / ".join(finding.get("audit_questions", [])), "요청 증빙": " / ".join(finding.get("evidence_required", [])),
            "ISMS-P 상태 결정": ", ".join(f"{item['control_id']}({control_status_label(item)})" for item in data["summary"] if any(d["rule_id"] == finding["rule_id"] and (f"블록 {d['block_number']}" if d["block_number"] else None) == finding.get("block_label") and d["status"] == finding["status"] for d in item["deciding_findings"])),
            "ISMS-P 매핑 버전": version,
            "검수 판정": (LABELS[finding["review"]["expected"]] + ("" if finding["review"]["agrees"] else " (도구와 다름)") + (" (검수 후 도구 판정 바뀜)" if finding["review"]["stale"] else "")) if finding.get("review") else "",
            CLIENT_REVIEW_COLUMN: {"reviewed": "검수 완료", "pending": PENDING_MARK}.get(finding.get("review_state", ""), ""),
            "검수 메모": finding["review"]["note"] if finding.get("review") else "",
        })
    if audience == "client":
        # 제출용: 미점검·대응없음 목록 대신 범위 문장 한 줄(2차 의견 5)
        writer.writerow([])
        emit({"판정": "구간", "사유": CLIENT_SCOPE_LIST.format(count=len(unchecked_items()))})
        return ("\ufeff" + buffer.getvalue()).encode("utf-8")
    # 판정 행 뒤에 빈 줄과 구간 제목을 두고 같은 열 폭으로 미점검 목록을 붙인다(기존 열 순서 유지). 열: 규칙ID=코드, 규칙명=확인사항, 사유=사유.
    writer.writerow([])
    emit({"판정": "구간", "규칙ID": UNCHECKED_TITLE, "사유": UNCHECKED_SCOPE_NOTE})
    emit({"판정": "미점검", "규칙ID": "ISMS-P 코드", "규칙명": "인증기준 / 확인사항", "사유": "사유"})
    for item in unchecked_items():
        emit({"판정": "미점검", "규칙ID": item["code"], "규칙명": f"{item['title']} / {item['check_item']}", "사유": item["reason"]})
    # 같은 방식으로 ISMS-P 대응 항목이 없는 규칙(빈 매핑) 목록. 열: 규칙ID=규칙, 규칙명=규칙명, 사유=사유, 법적 근거=법적 근거.
    writer.writerow([])
    emit({"판정": "구간", "규칙ID": UNMAPPED_TITLE, "사유": UNMAPPED_NOTE})
    for item in unmapped_rules():
        emit({"판정": "대응없음", "규칙ID": item["rule_id"], "규칙명": item["title"], "사유": item["reason"], "법적 근거": item["legal_basis"]})
    return ("﻿" + buffer.getvalue()).encode("utf-8")
