"""야간 수신을 일반 광고 수신과 한 동의 수단으로 함께 받으면 별도 동의가 아니다(유형 ID NIGHT-BUNDLED, 2026-12-06 사용자 결정).

원리: 정보통신망법 제50조제3항은 야간(오후 9시~다음 날 오전 8시) 광고 전송에 '별도의' 사전 동의를 요구한다. 배치 3 Q9 (c)(2026-12-06)의
취지대로 야간 전용 수단(야간 라벨이 붙은 컨트롤, 야간 전용 동의 블록)이 있어야 적합이다. 컨트롤 하나의 라벨이 '광고 수신(야간 포함)'처럼
일반 수신과 야간 수신을 함께 받으면 야간 라벨이 있어도 별도 동의가 아니다 → 미흡 + 질의 "야간 수신 동의를 별도로 받는지".
(위반이 아니라 미흡: 동의 수단 자체는 있으나 구분되지 않음 — 사용자 결정.) 반례: 야간 전용 라벨 줄('야간 광고 수신 예/아니오')은 적합 유지
(tests/test_consent_units.py 의 야간 반례 ①~③). 변형: '(야간 포함)'·'주간·야간'·'오후 9시 이후를 포함한'.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_consent_units import NIGHT, build, finding

QUESTION = "야간 수신 동의를 별도로 받는지"
BUNDLED = ["광고 수신(야간 포함)에 동의합니다", "주간·야간 광고성 정보 수신에 동의", "오후 9시 이후를 포함한 광고 알림 수신 동의"]


@pytest.mark.parametrize("label", BUNDLED)
def test_NIGHT_BUNDLED_one_control_for_day_and_night_is_deficient(label):
    result = finding(build([*NIGHT, label], [(len(NIGHT), [40.0], "checkbox")]), "C5-04")
    assert result["status"] == "deficient", result["reason"]
    assert QUESTION in result["audit_questions"] and "제50조제3항" in result["reason"]


@pytest.mark.parametrize("label", BUNDLED)
def test_NIGHT_BUNDLED_with_separate_night_control_is_conforming(label):
    """같은 블록에 야간 전용 컨트롤이 따로 있으면 적합(묶음 라벨이 있어도)."""
    view = build([*NIGHT, label, "야간(오후 9시~오전 8시) 광고 수신 동의"], [(len(NIGHT), [40.0], "checkbox"), (len(NIGHT) + 1, [40.0], "checkbox")])
    assert finding(view, "C5-04")["status"] == "conforming"


@pytest.mark.parametrize("label", BUNDLED)
def test_NIGHT_BUNDLED_list_item_keeps_r2c_gate(label):
    """목록 항목(상세가 다른 화면)은 확인필요 상한(R2-c 게이트)."""
    view = build(["[선택] 광고성 정보 수신 동의 >", label], [(1, [40.0], "checkbox")])
    assert view.has_detail_link and finding(view, "C5-04")["status"] == "needs_review"


# 제목 '[선택] 광고 수신 동의'(광고성 '정보' 없음)는 이 변경과 별개로 C-5 가 아니라 C-1 로 라우팅된다(2026-12-06 발견, 보고·TASKS) — 여기서는 C-5 로 가는 제목으로 묶음 원리만 본다.
BUNDLED_TITLES = ["[선택] 광고성 정보 수신 동의(야간 포함)", "[선택] 주간·야간 광고성 정보 수신 동의", "[선택] 오후 9시 이후를 포함한 혜택 알림 수신 동의"]


@pytest.mark.parametrize("title", BUNDLED_TITLES)
def test_NIGHT_BUNDLED_bundled_title_is_not_a_dedicated_night_block(title):
    """제목이 일반 수신과 야간 수신을 함께 받는 블록은 야간 전용 동의 블록이 아니다(같은 원리)."""
    view = build([title, *NIGHT[1:], "위 내용에 동의합니다"], [(len(NIGHT), [40.0], "checkbox")])
    result = finding(view, "C5-04")
    assert result["status"] == "deficient" and QUESTION in result["audit_questions"], result["reason"]
