"""확인필요를 '동의서에서 확인할 것'과 '점검 안 함'으로 나눈다(DOCUMENT-ONLY, 2026-12-26 사용자 지시 D).

판정은 바꾸지 않는다. 저장된 상태는 그대로 확인필요(목록 항목에서 비교하지 않은 글자 크기는 적합)이고, 화면·보고서·ISMS-P 표가 결과를 낼 때 모두 이 모듈로 나눈다.
구분은 엔진이 남긴 원인 코드(finding.review_causes)와 data/review_scope.yaml 의 표로 한다. 사유 문구는 보지 않는다.
원인 코드가 없는 예전 분석은 사유 코드(reason_codes)로 나누고, 표에 없는 코드는 확인필요로 남긴다.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app import config


def _causes(finding: Mapping[str, Any]) -> list[str]:
    causes = finding.get("review_causes")
    return list(causes if causes is not None else finding.get("reason_codes") or [])


def _of(table: Mapping[str, Any], rule_id: str, cause: str) -> str | None:
    """규칙별 줄이 공통 줄보다 앞선다."""
    return (table["rules"].get(rule_id) or {}).get(cause) or table["common"].get(cause)


def _kind(rule_id: str, cause: str) -> str | None:
    return _of(config.review_scope()["not_checked"], rule_id, cause)


def not_checked(finding: Mapping[str, Any]) -> str | None:
    """'점검 안 함'이면 그 종류(kinds 의 열쇠), 확인필요로 남거나 다른 판정이면 None. 원인이 모두 동의서 밖의 것일 때만 '점검 안 함'이다."""
    status = finding.get("status")
    if status not in ("needs_review", "conforming"):
        return None
    # 적합은 엔진이 원인을 남긴 것만 본다(목록 항목에서 비교하지 않은 글자 크기). 사유 코드로는 나누지 않는다
    kinds = [_kind(finding["rule_id"], cause) for cause in (_causes(finding) if status == "needs_review" else finding.get("review_causes") or [])]
    if not kinds or not all(kinds):
        return None
    return next(kind for kind in config.review_scope()["kinds"] if kind in kinds)   # 종류가 여럿이면 표에 먼저 적힌 것


def kind_name(kind: str) -> str:
    return config.review_scope()["kinds"][kind]["name"]


def kind_reason(kind: str) -> str:
    return config.review_scope()["kinds"][kind]["reason"]


def mark(finding: Mapping[str, Any]) -> dict[str, Any]:
    """저장된 판정에 not_checked(종류 또는 None)를 붙인 사본."""
    return {**finding, "not_checked": not_checked(finding)}


def shown(findings: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """mark 한 판정의 표시·집계용 사본: '점검 안 함'은 상태가 not_checked 다(rule_engine.SHOWN_PRIORITY)."""
    return [{**finding, "status": "not_checked"} if finding["not_checked"] else dict(finding) for finding in findings]


def left_out(findings: Iterable[Mapping[str, Any]]) -> str:
    """'점검 안 함'의 종류별 건수(표에 적힌 순서). 없으면 빈 글."""
    kinds = [finding["not_checked"] for finding in findings]
    return " · ".join(f"{kind_name(kind)} {kinds.count(kind)}건" for kind in config.review_scope()["kinds"] if kind in kinds)


def look_at(finding: Mapping[str, Any]) -> list[str]:
    """남는 확인필요에서 동의서의 무엇을 볼지. 카탈로그의 운영·증빙 질의 대신 쓴다. 확인필요가 아니거나 '점검 안 함'이면 []."""
    if finding.get("status") != "needs_review" or not_checked(finding):
        return []
    table = config.review_scope()
    here = [cause for cause in _causes(finding) if not _kind(finding["rule_id"], cause)]
    return list(dict.fromkeys(_of(table["look_at"], finding["rule_id"], cause) or table["fallback"] for cause in here)) or [table["fallback"]]


def unknown_causes(finding: Mapping[str, Any]) -> list[str]:
    """표 어디에도 없는 원인 코드. 새 점검을 넣고 표에 적지 않으면 시험이 잡는다."""
    return [cause for cause in _causes(finding) if not _kind(finding["rule_id"], cause) and not _of(config.review_scope()["look_at"], finding["rule_id"], cause)]


def all_look_at() -> list[str]:
    table = config.review_scope()
    return [*table["look_at"]["common"].values(), *(text for causes in table["look_at"]["rules"].values() for text in causes.values()), table["fallback"]]
