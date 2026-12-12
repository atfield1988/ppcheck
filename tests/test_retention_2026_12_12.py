"""보유기간 판정 기준 변경(2026-12-12 사용자 결정, 반영 2026-12-13) — CMN-03-01.

원리 한 줄씩(유형 ID):
- RET-PURPOSE-ACHIEVED-OK: '목적 달성 시 파기'(만료 이벤트 없이 목적 달성을 파기 시점으로 삼음)는 양호다(통합 안내서 2025.7. 고지 양식 예시 문구).
- RET-PARALLEL-OK: '또는'으로 이어진 부분마다 판단하므로, 목적 달성 부분과 만료 이벤트 부분이 대등하게 나열되면 두 부분 모두 양호라 양호다.
- RET-EXTRA-PERIOD-KEEP: '목적 달성 후 N년'(추상적 기산점 + 추가 기간)은 확인필요 그대로다.
- RET-PROVISO-LIST-OK: 주 문장 뒤에 '단, 다음(아래) … 보존합니다'처럼 해당할 때 적용되는 법령 보존 예외 단서가 목록으로 붙으면
  단서 목록은 보유기간 판정에서 뺀다(2026-11-22 결정의 단서 원리 — 법령 나열은 해당 시 적용이라는 뜻). 법령을 언급하지 않는 목록이나
  주 문장이 없는 경우는 빼지 않는다.
변형 문구는 평가용 캡처 문구와 겹치지 않게 새로 지었다.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_rule_and_html import make_block


def _finding(retention):
    block = make_block(["[선택] 개인정보 수집·이용 동의", "수집 목적: 이벤트 안내", "수집 항목: 이름", f"보유 및 이용 기간: {retention}"], checked=False)
    return next(f for f in rule_engine.evaluate([block]) if f["rule_id"] == "CMN-03-01")


@pytest.mark.parametrize("retention", [
    "처리 목적이 달성되면 즉시 파기",
    "이용목적 달성 시 지체없이 삭제",
    "수집·이용 목적 달성 시까지 보관",
    "목적을 모두 달성한 후 지체 없이 파기합니다",
])
def test_RET_PURPOSE_ACHIEVED_OK(retention):
    finding = _finding(retention)
    assert finding["status"] == "conforming", (retention, finding["reason"])


@pytest.mark.parametrize("retention", [
    "이용 목적 달성 시 또는 멤버십 해지 시까지",
    "서비스 탈퇴 시 또는 처리 목적이 달성된 때 파기",
    "동의 철회 시까지 또는 수집 목적 달성 시 지체 없이 파기",
])
def test_RET_PARALLEL_OK(retention):
    finding = _finding(retention)
    assert finding["status"] == "conforming", (retention, finding["reason"])


@pytest.mark.parametrize("retention", ["목적 달성 후 2년", "이용 목적을 달성한 날부터 90일간 보관", "처리 목적 달성 후 6개월 보관 후 파기"])
def test_RET_EXTRA_PERIOD_KEEP(retention):
    finding = _finding(retention)
    assert finding["status"] == "needs_review", (retention, finding["reason"])


PROVISO_OK = [
    "회원 탈퇴 시까지 보관합니다. 단, 아래 기록은 관계 법령에 따라 정해진 기간 동안 보관합니다. 표시·광고에 관한 기록 6개월(전자상거래법), 접속 로그 3개월(통신비밀보호법)",
    "수집 목적이 달성되면 지체 없이 파기합니다. 단, 다음 항목은 법령에서 정한 기간 동안 보존합니다. - 세금계산서 기록: 국세기본법, 5년",
    "동의 철회 시까지 *단, 다음의 경우에는 해당 기간 동안 보존합니다: 대금 결제 기록(전자상거래 등에서의 소비자보호에 관한 법률) 5년",
]


@pytest.mark.parametrize("retention", PROVISO_OK)
def test_RET_PROVISO_LIST_OK(retention):
    assert rule_engine.retention_gaps(retention) == []
    finding = _finding(retention)
    assert finding["status"] == "conforming", (retention, finding["reason"])


@pytest.mark.parametrize("retention, gaps", [
    # 법령을 언급하지 않는 목록은 법령 보존 단서가 아니다(기간 단독 → 기산점)
    ("회원 탈퇴 시까지. 단, 다음 정보는 1년간 보관합니다: 재가입 방지용 아이디", ["기산점"]),
    # 주 문장이 없으면(법령 보존이 보유기간의 전부) 빼지 않는다
    ("단, 다음 기록은 전자상거래법에 따라 5년 보존합니다", ["기산점"]),
])
def test_RET_PROVISO_LIST_counterexamples(retention, gaps):
    assert rule_engine.retention_gaps(retention) == gaps
