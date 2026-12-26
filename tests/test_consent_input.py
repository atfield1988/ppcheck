"""동의 수단을 사용자가 입력한다(2026-12-26 사용자 지시 C, 결정). OCR 없음.

원리(CONSENT-INPUT): 동의 체크박스가 있는지와 처음 상태는 캡처로 알 수 없을 때가 많다. 사용자가 입력하면 그 입력으로 판정하고, 모두 모름이면 화면에서 본 것으로 전과 똑같이 판정한다.
- CMN-05-01: 있음 → 적합, 없음 → 동의를 받는 블록이면 미흡. 화면에서 체크박스를 찾았는데 '없음'이면 확인필요(입력과 화면이 다름).
- CMN-05-02: 켜짐 → 위반, 꺼짐 → 적합, 화면에 보이는 그대로 → 보이는 상태를 최초 진입 상태로 본다.
- 안내문 전환 대상·동의 간주·[동의] 단추의 기준은 그대로이고, 동의 수단을 보지 않는 블록에는 입력을 쓰지 않는다. 동의(블록) 입력이 캡처 입력보다 앞선다.
"""
from __future__ import annotations

import pytest

from app.schemas import dto
from app.services import pipeline, rule_engine
from pilot_screens import analyse, draw, finding, units
from test_agree_button import BODY, THIRD
from test_agree_button import assess as with_button

MEANS, STATE = "CMN-05-01", "CMN-05-02"
YES, NO = {"consent_control": "present"}, {"consent_control": "absent"}
ON, OFF, SHOWN = ({**YES, "initial_state": state} for state in ("on", "off", "as_shown"))

SURVEY = ["[필수] 관람 만족도 조사 정보 수집·이용 동의", "수집 목적: 관람 만족도 조사", "수집 항목: 이름, 관람 날짜", "보유 기간: 조사 종료일로부터 3개월",
          "동의를 거부할 권리가 있으며, 거부하시면 만족도 조사에 참여하실 수 없습니다."]
NEWS = ["[선택] 광고성 정보 수신 동의", "문자와 이메일로 새 전시 소식을 보내 드립니다.", "동의를 거부할 수 있으며, 거부하시면 전시 소식을 받아보실 수 없습니다."]
CONSENTS = {"선택 수집·이용": BODY, "필수 만족도 조사": SURVEY, "필수 제3자 제공": THIRD, "선택 광고 수신": NEWS}


def shown(lines, box=None):
    """동의 하나. box: 제목 앞에 그릴 체크박스(None 이면 그리지 않는다)."""
    return draw([(lines[0], {"box": box} if box else {}), *lines[1:]])


def judge(lines, tmp_path, monkeypatch, box=None, **options):
    result = analyse(shown(lines, box), tmp_path, monkeypatch, **options)
    view, = units(result)
    return {rule: finding(result, view, rule) for rule in (MEANS, STATE) if any(item["rule_id"] == rule and item["consent_block_id"] == view.id for item in result["findings"])}, result


def core(result) -> list:
    return [(item["rule_id"], item["consent_block_id"], item["status"], item["reason"], item["reason_codes"], item["audit_questions"], item["evidence"]) for item in result["findings"]]


# ----- CMN-05-01 -------------------------------------------------------------------------------
@pytest.mark.parametrize("lines", CONSENTS.values(), ids=list(CONSENTS))
def test_CONSENT_INPUT_present_conforms_and_absent_is_deficient(lines, tmp_path, monkeypatch):
    before, _ = judge(lines, tmp_path, monkeypatch)
    assert before[MEANS]["status"] == "needs_review"   # 화면에서 찾지 못함
    yes, _ = judge(lines, tmp_path, monkeypatch, page_inputs=[YES])
    assert yes[MEANS]["status"] == "conforming" and "사용자 입력" in yes[MEANS]["reason"] and yes[MEANS]["reason_codes"] == ["input_present"]
    no, _ = judge(lines, tmp_path, monkeypatch, page_inputs=[NO])
    assert no[MEANS]["status"] == "deficient" and "사용자 입력" in no[MEANS]["reason"] and no[MEANS]["reason_codes"] == ["input_absent"]


@pytest.mark.parametrize("lines", CONSENTS.values(), ids=list(CONSENTS))
@pytest.mark.parametrize("box", ["checked", "unchecked"])
def test_CONSENT_INPUT_absent_but_seen_on_the_screen_is_a_question(lines, box, tmp_path, monkeypatch):
    before, _ = judge(lines, tmp_path, monkeypatch, box)
    after, _ = judge(lines, tmp_path, monkeypatch, box, page_inputs=[NO])
    assert after[MEANS]["status"] == "needs_review" and after[MEANS]["reason_codes"] == ["input_mismatch"]
    assert "입력과 화면이 다릅니다" in after[MEANS]["reason"] and any(item["quote"] == "" or item["region_id"] for item in after[MEANS]["evidence"])
    assert after[STATE] == before[STATE]   # 처음 상태는 화면에서 본 대로


# ----- CMN-05-02 -------------------------------------------------------------------------------
@pytest.mark.parametrize("lines", CONSENTS.values(), ids=list(CONSENTS))
@pytest.mark.parametrize("box", [None, "checked", "unchecked"])
def test_CONSENT_INPUT_initial_state_decides(lines, box, tmp_path, monkeypatch):
    on, _ = judge(lines, tmp_path, monkeypatch, box, page_inputs=[ON])
    assert on[STATE]["status"] == "violation" and "사용자 입력" in on[STATE]["reason"] and on[STATE]["reason_codes"] == ["input_on"]
    off, _ = judge(lines, tmp_path, monkeypatch, box, page_inputs=[OFF])
    assert off[STATE]["status"] == "conforming" and "사용자 입력" in off[STATE]["reason"] and off[STATE]["reason_codes"] == ["input_off"]
    assert on[MEANS]["status"] == off[MEANS]["status"] == "conforming"


@pytest.mark.parametrize("lines", CONSENTS.values(), ids=list(CONSENTS))
def test_CONSENT_INPUT_unknown_state_and_as_shown_read_the_screen(lines, tmp_path, monkeypatch):
    expected = {("checked", "unknown"): "needs_review", ("unchecked", "unknown"): "conforming", ("checked", "as_shown"): "violation", ("unchecked", "as_shown"): "conforming"}
    for (box, state), status in expected.items():
        judged, _ = judge(lines, tmp_path, monkeypatch, box, page_inputs=[{**YES, "initial_state": state}])
        assert judged[STATE]["status"] == status, (box, state)
    for state in ("unknown", "as_shown"):   # 화면에 없으면 상태를 볼 수 없다
        assert STATE not in judge(lines, tmp_path, monkeypatch, page_inputs=[{**YES, "initial_state": state}])[0]


def two(first, second):
    """한 장에 동의 둘. 첫 동의와 둘째 동의의 체크박스 상태."""
    return draw([(BODY[0], {"box": first}), *BODY[1:], (NEWS[0], {"box": second, "line": True, "gap": 20}), *NEWS[1:]])


def test_CONSENT_INPUT_as_shown_looks_at_each_consent(tmp_path, monkeypatch):
    """'켜짐'은 그 캡처의 동의 모두이고, '화면에 보이는 그대로'는 켜져 보이는 동의만이다."""
    for given, statuses in ((SHOWN, ["conforming", "violation"]), (ON, ["violation", "violation"]), (OFF, ["conforming", "conforming"])):
        result = analyse(two("unchecked", "checked"), tmp_path, monkeypatch, page_inputs=[given])
        assert [finding(result, view, STATE)["status"] for view in units(result)] == statuses


# ----- 모두 모름이면 전과 같다 ---------------------------------------------------------------------
@pytest.mark.parametrize("box", [None, "checked", "unchecked"])
@pytest.mark.parametrize("lines", CONSENTS.values(), ids=list(CONSENTS))
def test_CONSENT_INPUT_unknown_changes_nothing(lines, box, tmp_path, monkeypatch):
    _, before = judge(lines, tmp_path, monkeypatch, box)
    _, after = judge(lines, tmp_path, monkeypatch, box, page_inputs=[{"consent_control": "unknown", "initial_state": "unknown"}])
    assert core(after) == core(before)


# ----- 기존 기준은 그대로 -------------------------------------------------------------------------
DEEMED = "가입하기를 누르시면 위 내용에 동의한 것으로 봅니다."


@pytest.mark.parametrize("lines, status", [(BODY, "violation"), (SURVEY, "needs_review"), (THIRD, "deficient")], ids=["선택", "필수 수집·이용", "필수 제3자 제공"])
@pytest.mark.parametrize("given", [YES, NO], ids=["있음", "없음"])
def test_CONSENT_INPUT_keeps_the_deemed_consent_criteria(lines, status, given, tmp_path, monkeypatch):
    before, _ = judge([*lines, DEEMED], tmp_path, monkeypatch)
    after, _ = judge([*lines, DEEMED], tmp_path, monkeypatch, page_inputs=[given])
    assert before[MEANS]["status"] == after[MEANS]["status"] == status and "input_absent" not in after[MEANS]["reason_codes"]


def buttoned(blocks, buttons, given):
    return with_button(blocks, buttons=buttons, page_inputs={0: given} if given else None)


@pytest.mark.parametrize("given", [None, NO], ids=["모름", "없음"])
def test_CONSENT_INPUT_keeps_the_agree_button(given):
    """[동의] 단추는 체크박스가 없어도 동의 수단이다. 두 동의가 단추 하나를 함께 쓰면 전처럼 확인필요다."""
    views, findings = buttoned([[*BODY, [("닫기", 120.0), ("동의", 640.0)]]], 1, given)
    assert [item["status"] for item in findings if item["rule_id"] == MEANS] == ["conforming"]
    views, findings = buttoned([SURVEY, [*BODY, [("동의", 640.0)]]], 1, given)
    assert [(item["status"], item["reason_codes"]) for item in findings if item["rule_id"] == MEANS] == [("needs_review", ["agree_button_shared"])] * 2


CONTRACT = ["[필수] 회원 가입 개인정보 수집·이용 동의", "수집 목적: 회원 가입 및 회원 관리", "수집 항목: 이름, 이메일", "보유 기간: 회원 탈퇴 시까지", "동의를 거부할 권리가 있으며, 거부하시면 회원 가입을 하실 수 없습니다."]
NOTICE = ["개인정보 수집·이용 안내", "수집 목적: 주문 상품의 배송", "수집 항목: 이름, 주소", "보유 기간: 배송 완료일로부터 3개월", "법적 근거: 개인정보 보호법 제15조제1항제4호"]
TERMS = ["[필수] 이용약관 동의", "제1조(목적) 이 약관은 서비스 이용 조건을 정합니다.", "제2조(정의) 회원은 이 약관에 동의한 사람입니다."]
AD = ["(광고) 들꽃미술관 새 전시 안내", "이번 주말 입장권을 절반 값에 드립니다.", "무료수신거부 080-555-0100"]
OUTSIDE = {"안내문 전환 대상": CONTRACT, "안내문": NOTICE, "이용약관": TERMS, "광고 메시지": AD}


@pytest.mark.parametrize("given", [NO, ON, OFF, YES], ids=["없음", "켜짐", "꺼짐", "있음"])
@pytest.mark.parametrize("lines", OUTSIDE.values(), ids=list(OUTSIDE))
def test_CONSENT_INPUT_is_not_used_where_consent_means_are_not_checked(lines, given, tmp_path, monkeypatch):
    before = analyse(shown(lines), tmp_path, monkeypatch)
    after = analyse(shown(lines), tmp_path, monkeypatch, page_inputs=[given])
    assert core(after) == core(before)


def test_CONSENT_INPUT_is_not_used_for_the_agree_to_all_row(tmp_path, monkeypatch):
    rows = [("전체 동의", {"box": "checked"}), (BODY[0], {"box": "unchecked", "line": True, "gap": 20}), *BODY[1:], (NEWS[0], {"box": "unchecked", "line": True, "gap": 20}), *NEWS[1:]]
    result = analyse(draw(rows), tmp_path, monkeypatch, page_inputs=[ON])
    master = [view.id for view in result["blocks"] if view.is_master]
    assert master and not [item for item in result["findings"] if item["consent_block_id"] in master]
    assert len([item for item in result["findings"] if item["rule_id"] == STATE and item["status"] == "violation"]) == 2


# ----- 캡처 입력과 동의 입력 ----------------------------------------------------------------------
def test_CONSENT_INPUT_block_goes_before_the_capture(tmp_path, monkeypatch):
    screen = two(None, None)
    first, second = units(analyse(screen, tmp_path, monkeypatch))
    result = analyse(screen, tmp_path, monkeypatch, page_inputs=[ON], block_inputs={second.id: NO})
    assert [finding(result, view, MEANS)["status"] for view in (first, second)] == ["conforming", "deficient"]
    assert finding(result, first, STATE)["status"] == "violation" and not [item for item in result["findings"] if item["rule_id"] == STATE and item["consent_block_id"] == second.id]
    # 동의를 '모름'으로 바꾸면 캡처 입력을 쓰지 않고 화면에서 본다
    result = analyse(screen, tmp_path, monkeypatch, page_inputs=[ON], block_inputs={second.id: {"consent_control": "unknown"}})
    assert [finding(result, view, MEANS)["status"] for view in (first, second)] == ["conforming", "needs_review"]


def test_CONSENT_INPUT_block_unknown_also_drops_as_shown(tmp_path, monkeypatch):
    screen = two("checked", "checked")
    first, second = units(analyse(screen, tmp_path, monkeypatch))
    result = analyse(screen, tmp_path, monkeypatch, page_inputs=[SHOWN], block_inputs={second.id: {"consent_control": "unknown"}})
    assert [finding(result, view, STATE)["status"] for view in (first, second)] == ["violation", "needs_review"]
    result = analyse(screen, tmp_path, monkeypatch, block_inputs={second.id: SHOWN})
    assert [finding(result, view, STATE)["status"] for view in (first, second)] == ["needs_review", "violation"]


@pytest.mark.parametrize("given, status", [([YES, NO], "conforming"), ([NO, YES], "conforming"), ([NO, NO], "deficient"), ([NO, {}], "needs_review"), ([{}, YES], "conforming")])
def test_CONSENT_INPUT_consent_over_two_captures(given, status):
    """한 동의가 두 장에 걸치면 한 장이라도 '있음'이면 있다. '없음'은 모든 장이 '없음'일 때만이다."""
    from test_structure_units import screen

    regions, defs, height = screen([BODY])
    for region in regions[3:]:
        region["page_index"] = 1
    _, _, findings = pipeline.assess(regions, defs, [], {"document_type": "auto"}, height, page_inputs=dict(enumerate(given)))
    assert [item["status"] for item in findings if item["rule_id"] == MEANS] == [status]


def test_CONSENT_INPUT_old_capture_state_is_still_read(tmp_path, monkeypatch):
    """예전 '캡처 상태'로 만든 분석은 예전 기준으로 읽는다. 새 입력이 있으면 새 입력이 앞선다."""
    status = lambda **options: judge(BODY, tmp_path, monkeypatch, "checked", **options)[0][STATE]["status"]
    assert status(capture_states=["initial"]) == "violation" and status(capture_states=["after_interaction"]) == "needs_review"
    assert status(capture_states=["initial"], page_inputs=[OFF]) == "conforming" and status(capture_states=["after_interaction"], page_inputs=[SHOWN]) == "violation"


def test_CONSENT_INPUT_values_match_the_api():
    assert rule_engine.CONSENT_CONTROLS == dto.ConsentControl.__args__ and rule_engine.INITIAL_STATES == dto.InitialState.__args__
