"""제공받는 자를 다른 곳에서 확인하라고만 적은 동의(유형 ID RECIPIENT-ELSEWHERE, 2026-12-26 사용자 지시 시범 적용 B-5).

원리: '홈페이지에서 확인'은 제공받는 자의 이름이 아니라 이름이 있는 곳을 가리키는 말이다. 화면에서 특정된 것이 아니므로 '특정되어 있습니다'라고 쓰지 않고,
링크·목록으로 안내한 것으로 적는다(배치 4 Q6 — 확인필요 그대로). 다른 줄에 고객센터 번호가 있어도 같다.
반례: 이름이 함께 있으면('늘봄문화재단 (홈페이지에서 확인)') 이름으로 판단한다.
"""
from __future__ import annotations

import pytest

from pilot_screens import analyse, draw, finding, units
from table_screens import consent_table

RULE = {"선택": "C3-02", "필수": "B2-02"}
REFUSAL = ["동의를 거부할 권리가 있으며, 거부 시 전시 관람권을 받으실 수 없습니다.", "고객센터 02-000-0000"]
ELSEWHERE = ["홈페이지에서 확인", "당사 홈페이지에서 확인 가능", "누리집에서 확인하실 수 있습니다", "별도 안내 페이지에서 확인", "홈페이지에 게시된 업체", "제휴사는 홈페이지에서 확인 바랍니다"]


def judged(mark, who, tmp_path, monkeypatch):
    rows = [f"제공받는 자: {who}", "제공 목적: 공동 전시 운영", "제공 항목: 이름", "제공받는 자의 보유·이용 기간: 전시 종료일로부터 1년", *REFUSAL]
    result = analyse(draw([(f"[{mark}] 개인정보 제3자 제공 동의", {"box": "unchecked"}), *rows]), tmp_path, monkeypatch)
    view, = units(result)
    return finding(result, view, RULE[mark])


@pytest.mark.parametrize("mark", sorted(RULE))
@pytest.mark.parametrize("who", ELSEWHERE)
def test_RECIPIENT_ELSEWHERE_is_not_specified(who, mark, tmp_path, monkeypatch):
    found = judged(mark, who, tmp_path, monkeypatch)
    assert found["status"] == "needs_review" and "링크·목록으로 안내" in found["reason"] and "특정되어 있" not in found["reason"], found["reason"]


@pytest.mark.parametrize("mark", sorted(RULE))
def test_RECIPIENT_ELSEWHERE_in_a_table(mark, tmp_path, monkeypatch):
    s = consent_table(f"[{mark}] 개인정보 제3자 제공 동의", [40, 220, 420, 600, 860],
                      [["제공받는 자", "제공 목적", "제공 항목", "제공받는 자의 보유 기간"], ["홈페이지에서\n확인", "공동 전시 운영", "이름", "전시 종료일로부터 1년"]], after=REFUSAL)
    result = analyse(s, tmp_path, monkeypatch)
    view, = units(result)
    found = finding(result, view, RULE[mark])
    assert found["status"] == "needs_review" and "링크·목록으로 안내" in found["reason"], found["reason"]


@pytest.mark.parametrize("mark", sorted(RULE))
def test_RECIPIENT_ELSEWHERE_counterexample_with_a_name(mark, tmp_path, monkeypatch):
    assert "링크·목록으로 안내" not in judged(mark, "늘봄문화재단 (홈페이지에서 확인)", tmp_path, monkeypatch)["reason"]
