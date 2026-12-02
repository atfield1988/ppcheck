"""감사 묶음(scripts/build_audit_pack.py)의 포함·제외 규칙(2026-12-02 사용자 지시). OCR·git 없음.

원리(유형 ID AUDIT-PACK-SCOPE): 묶음에는 요청 목록의 규칙·근거·코드·테스트 코드·judgments.yaml 만 넣고, 이미지·업로드 저장소·OCR 원문 스냅숏·
판정 대기 캡처·내부 감사 문서(docs/audit, 독립성)·자격증명 형태의 파일은 넣지 않는다.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_audit_pack as pack  # noqa: E402

INCLUDED = [
    "CLAUDE.md", "TASKS.md", "docs/meetings/decisions.md", "docs/reviews/R2c_보고서대조.md", "seed_data/rule_isms_p_mapping.yaml",
    "seed_data/ISMS-P_인증기준_세부점검항목(2023.10.31).xlsx", "backend/data/regex_patterns.yaml", "backend/app/services/rule_engine.py",
    "tests/test_r2c.py", "tests/fixtures/real/judgments.yaml", "docs/metrics/history.md", "pyproject.toml", "backend/requirements.txt",
]
EXCLUDED = [
    "docs/audit/01_근거원천_스팸안내서8차.md", "backend/storage/app.db", "docs/metrics/snapshots/after46/general_consent.png.json",
    "tests/fixtures/real/general_consent.png", "tests/fixtures/real/README.md", "tests/fixtures/candidates/review_sheets/blind_x.csv",
    "tests/fixtures/candidates/web_cs_signup_01.png", "docs/collection/평가용_판정채우기안_2026-11-22.md", "frontend/src/App.tsx",
    "backend/.env", "seed_data/credentials.json", "docs/privacy_compliance_rulebook_v1.0.md", "backend/templates/logo.jpg", "tests/fixtures/sample.json",
]


@pytest.mark.parametrize("path", INCLUDED)
def test_AUDIT_PACK_SCOPE_included(path):
    chosen, _ = pack.select([path])
    assert [p for p, _ in chosen] == [path]


@pytest.mark.parametrize("path", EXCLUDED)
def test_AUDIT_PACK_SCOPE_excluded(path):
    chosen, _ = pack.select([path])
    assert chosen == []


def test_AUDIT_PACK_SCOPE_check_function_statuses_only_emitted():
    engine = '\ndef _check_a(view):\n    if x["status"] in ("violation",):\n        return [_issue("deficient", "r", [])]\n\ndef _check_b(view):\n    return []\n\nREG = {\n    "a": _check_a,\n    "b": _check_b,\n}\n'
    assert pack.check_function_statuses(engine) == {"a": {"deficient"}, "b": set()}
