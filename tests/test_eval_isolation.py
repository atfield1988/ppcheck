"""평가 격리 — 요청(분석)마다 자기 화면만 본다(유형 ID EVAL-ISOLATION, 외부 감사 S6-01·ENG-F04·ENG-6-001, 2026-12-06 사용자 승인).

원리: 규칙 평가는 그 분석의 화면(블록 전체)과 캡처 상태만 근거로 삼는다. 같은 프로세스에서 두 분석이 동시에 돌아도(새 분석은
BackgroundTasks 스레드풀, 수정 뒤 재평가는 요청 처리 스레드) 결과는 한 스레드에서 차례로 돈 결과와 같아야 한다(결정론 계약 CLAUDE.md §1).
평가가 끝난 뒤에는 그 화면이 남아 다음 점검에 새지 않아야 한다.

변형은 화면 단위 점검마다 하나씩이다 — 같은 화면의 다른 블록을 보는 C5-01(마케팅 활용 동의 유무)·C5-02('광고'가 다른 블록에 있음)·
C5-04(야간 전용 동의 블록), 캡처 상태를 보는 CMN-05-02(최초 진입 표시). 감사 재현(2026-12-06): 두 스레드 400회씩에서 46·102회가 달랐다.
"""
from __future__ import annotations

import hashlib
import json
import sys
import threading

import pytest

from app import config
from app.services import rule_engine
from test_rule_and_html import make_block

CONSENT = {"checked": False}
RUNS = 300

AD_ALONE = ["[선택] 광고성 정보 수신 동의", "이벤트 광고를 문자로 보내드립니다.", "보유 기간: 동의 철회 시까지", "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다."]
MARKETING_USE = ["[선택] 마케팅 목적의 개인정보 활용 동의", "수집 목적: 마케팅 활용(이벤트 기획)", "수집 항목: 이름, 휴대전화번호", "보유 기간: 동의 철회 시까지",
                 "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다."]
BENEFIT = ["[선택] 혜택 알림 수신 동의", "목적: 쿠폰 안내", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"]
NIGHT_TEXT = ["[선택] 이벤트 소식 수신 동의", "이벤트 소식을 문자로 보내드립니다.", "광고성 정보는 야간(21시~08시)에도 발송될 수 있습니다.", "보유 기간: 동의 철회 시까지"]
NIGHT_BLOCK = ["[선택] 야간 광고성 정보 수신 동의", "야간(21시~08시)에도 광고성 정보를 받습니다."]
CHECKED = ["[선택] 개인정보 수집·이용 동의", "수집 목적: 고객 만족도 조사", "수집 항목: 이름", "보유 및 이용 기간: 수집일로부터 1년"]


def _screen(*blocks):
    return [make_block(lines, index=i, **kw) for i, (lines, kw) in enumerate(blocks)]


# 변형: (이름, 화면 A 만들기, A 의 캡처 상태, 화면 B 만들기, B 의 캡처 상태, 보는 규칙)
VARIANTS = {
    "c5_01_marketing_use_on_other_screen": (lambda: _screen((AD_ALONE, CONSENT)), {}, lambda: _screen((MARKETING_USE, CONSENT), (AD_ALONE, CONSENT)), {}, "C5-01"),
    "c5_02_ad_word_on_other_screen": (lambda: _screen((BENEFIT, CONSENT)), {}, lambda: _screen((BENEFIT, CONSENT), (["상세 안내", "위 혜택 알림은 광고성 정보 수신 동의입니다."], {})), {}, "C5-02"),
    "c5_04_night_block_on_other_screen": (lambda: _screen((NIGHT_TEXT, CONSENT)), {}, lambda: _screen((NIGHT_TEXT, CONSENT), (NIGHT_BLOCK, CONSENT)), {}, "C5-04"),
    "cmn_05_02_capture_state_of_other_screen": (lambda: _screen((CHECKED, {"checked": True})), {0: "initial"}, lambda: _screen((CHECKED, {"checked": True})), {0: "unknown"}, "CMN-05-02"),
}


def _digest(findings) -> str:
    keep = [{key: finding[key] for key in ("rule_id", "status", "reason", "consent_block_id")} for finding in findings]
    keep.sort(key=lambda item: (item["rule_id"], str(item["consent_block_id"]), item["status"], item["reason"]))
    return hashlib.sha256(json.dumps(keep, ensure_ascii=False).encode("utf-8")).hexdigest()


def _status(findings, rule_id) -> str:
    return rule_engine.worst([finding["status"] for finding in findings if finding["rule_id"] == rule_id and finding["consent_block_id"] == "block-0"] or ["not_applicable"])


@pytest.mark.parametrize("name", sorted(VARIANTS))
def test_EVAL_ISOLATION_variant_screens_differ_on_their_own(name):
    """전제: 두 화면은 한 스레드에서 따로 평가하면 그 규칙의 판정이 서로 다르다(다르지 않으면 격리를 시험할 수 없다)."""
    make_a, states_a, make_b, states_b, rule = VARIANTS[name]
    assert _status(rule_engine.evaluate(make_a(), states_a), rule) != _status(rule_engine.evaluate(make_b(), states_b), rule)


@pytest.mark.parametrize("name", sorted(VARIANTS))
def test_EVAL_ISOLATION_parallel_matches_sequential(name):
    make_a, states_a, make_b, states_b, rule = VARIANTS[name]
    expected = {"A": _digest(rule_engine.evaluate(make_a(), states_a)), "B": _digest(rule_engine.evaluate(make_b(), states_b))}
    differing = {"A": 0, "B": 0}
    start = threading.Barrier(2)

    def worker(key, make, states):
        start.wait()
        for _ in range(RUNS):
            if _digest(rule_engine.evaluate(make(), states)) != expected[key]:
                differing[key] += 1

    interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)   # 스레드 전환을 잦게 해 경합을 드러낸다
    try:
        threads = [threading.Thread(target=worker, args=("A", make_a, states_a)), threading.Thread(target=worker, args=("B", make_b, states_b))]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    finally:
        sys.setswitchinterval(interval)
    assert differing == {"A": 0, "B": 0}, f"{rule}: 동시 평가 결과가 한 스레드 결과와 다름 {differing}"


def test_EVAL_ISOLATION_reading_screen_outside_evaluate_is_an_error():
    """평가가 끝나면 컨텍스트를 되돌린다(token + finally). 밖에서 화면을 읽으면 빈 화면으로 조용히 판정하지 않고 오류가 난다."""
    rule_engine.evaluate(_screen((MARKETING_USE, CONSENT), (AD_ALONE, CONSENT)))
    alone = _screen((AD_ALONE, CONSENT))[0]
    check = next(c for c in config.patterns()["rule_checks"]["C5-01"]["checks"] if c["type"] == "bundled_marketing")
    with pytest.raises(RuntimeError, match="evaluate"):
        rule_engine.CHECKS["bundled_marketing"](alone, check)


def test_EVAL_ISOLATION_reading_capture_state_outside_evaluate_is_an_error():
    rule_engine.evaluate(_screen((CHECKED, {"checked": True})), {0: "initial"})
    with pytest.raises(RuntimeError, match="evaluate"):
        rule_engine.capture_state_of({"page_index": 0})


def test_EVAL_ISOLATION_context_restored_when_evaluation_fails(monkeypatch):
    """평가 중 예외가 나도 컨텍스트를 되돌린다(다음 평가·밖의 호출에 남지 않음)."""
    def boom(views):
        raise ValueError("boom")
    monkeypatch.setattr(rule_engine, "_evaluate", boom)
    with pytest.raises(ValueError):
        rule_engine.evaluate(_screen((AD_ALONE, CONSENT)))
    with pytest.raises(RuntimeError, match="evaluate"):
        rule_engine.capture_state_of({"page_index": 0})


def test_EVAL_ISOLATION_capture_state_does_not_carry_over():
    """앞 평가의 캡처 상태(최초 진입)가 다음 평가(캡처 상태 없음)에 남지 않는다."""
    rule_engine.evaluate(_screen((CHECKED, {"checked": True})), {0: "initial"})
    findings = rule_engine.evaluate(_screen((CHECKED, {"checked": True})))
    assert _status(findings, "CMN-05-02") == "needs_review"


# ---------------------------------------------------------------- 실제 실행 경로 두 가지(API)
# 새 분석: POST /analyses → BackgroundTasks(run_full_analysis, 스레드풀). 수정 뒤 재평가: POST /corrections(rerun_rules) → 요청 처리 스레드.
# 두 경로 모두 평가 도중(C5-01 점검 직전)에 다른 스레드가 다른 화면(마케팅 활용 동의 + 광고 수신 동의)을 끝까지 평가하게 끼워 넣는다.
# 화면이 섞이면 이 경로의 C5-01 이 확인필요(마케팅 활용 동의를 다른 곳에서 받는지) 대신 적합이 된다 — 경합을 운에 맡기지 않고 결정적으로 재현한다.
from screens import Screen  # noqa: E402
from test_api_e2e import all_pages, analyse, client, ocr  # noqa: E402,F401 (client·ocr 는 fixture)


def _ad_screen() -> Screen:
    s = Screen()
    s.text("[선택] 광고성 정보 수신 동의", bold=True)
    s.text("이벤트 광고를 문자로 보내드립니다.")
    s.text("보유 기간: 동의 철회 시까지")
    s.text("동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다.")
    s.labelled_checkbox("unchecked", "위 내용에 동의합니다.")
    return s


def _interleave_other_screen(monkeypatch) -> list:
    original = rule_engine.CHECKS["bundled_marketing"]
    fired: list = []

    def wrapped(view, check):
        if not fired:
            fired.append(threading.current_thread().name)
            other = threading.Thread(target=rule_engine.evaluate, args=(_screen((MARKETING_USE, CONSENT), (AD_ALONE, CONSENT)),))
            other.start()
            other.join()
        return original(view, check)

    monkeypatch.setitem(rule_engine.CHECKS, "bundled_marketing", wrapped)
    return fired


def _statuses(client, analysis_id) -> dict:
    return {(f["rule_id"], f.get("consent_block_id") is not None): f["status"] for f in all_pages(client, f"/api/v1/analyses/{analysis_id}/findings")}


def test_EVAL_ISOLATION_background_analysis_path(client, ocr, monkeypatch):
    _, plain = analyse(client, ocr, [_ad_screen()])
    expected = _statuses(client, plain)
    assert expected[("C5-01", True)] == "needs_review"
    fired = _interleave_other_screen(monkeypatch)
    _, mixed = analyse(client, ocr, [_ad_screen()])
    assert fired, "끼워 넣기가 일어나지 않음(C5-01 점검이 돌지 않았다)"
    assert _statuses(client, mixed) == expected


def test_EVAL_ISOLATION_rerun_after_correction_path(client, ocr, monkeypatch):
    _, analysis_id = analyse(client, ocr, [_ad_screen()])
    base = f"/api/v1/analyses/{analysis_id}"
    expected = _statuses(client, analysis_id)
    line = next(r for r in all_pages(client, f"{base}/regions") if r["text"] == "이벤트 광고를 문자로 보내드립니다.")
    fired = _interleave_other_screen(monkeypatch)
    response = client.post(f"{base}/corrections", json={"region_id": line["id"], "patch": {"text": "이벤트 광고를 문자로 보내드립니다."}, "rerun_rules": True})
    assert response.status_code == 202, response.text
    assert fired, "끼워 넣기가 일어나지 않음(재평가가 돌지 않았다)"
    assert _statuses(client, analysis_id) == expected
