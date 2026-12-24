"""민감정보와 고유식별정보를 한 동의로 받는 것(SPECIAL-PAIR-BUNDLE, 2026-12-24 사용자 결정). OCR 없음.

원리: 법 제22조제1항은 민감정보의 동의(제5호, 제23조제1항제1호)와 고유식별정보의 동의(제6호, 제24조제1항제1호)를 따로 든다. 한 동의가 제목이나 항목 칸에서 두 가지를 함께
받으면 CMN-05-03 미흡이다. 각각만 가리키는 동의 수단이 따로 있으면 묶음이 아니다. 주민등록번호는 동의로 처리할 수 없어 여기서 세지 않는다(A3-02).
"""
from __future__ import annotations

import pytest

from table_screens import consent_table
from test_processing_denial import screen
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

PURPOSE = "이용 목적: 해외 의료 봉사단 선발"
KEEP = "보유 기간: 선발 종료 시까지"
REFUSE = "동의를 거부하실 수 있으며, 거부 시 봉사단에 지원하실 수 없습니다."
WORDS = "민감정보와 고유식별정보의 처리를 하나의 동의로"
TITLES = ["민감정보 및 고유식별정보 이용 동의", "고유식별정보·민감정보 수집·이용 동의", "여권번호와 건강검진 결과 이용 동의", "민감정보(병력), 고유식별정보(운전면허번호) 제3자 제공 동의"]


@pytest.mark.parametrize("mark", ["[선택]", "[필수]"])
@pytest.mark.parametrize("title", TITLES)
def test_SPECIAL_PAIR_named_together_in_the_title(title, mark, analyse):  # noqa: F811
    status, reason = found(analyse(screen(f"{mark} {title}", PURPOSE, "이용 항목: 병력, 여권번호", KEEP, REFUSE)), "CMN-05-03")
    assert status == "deficient" and WORDS in reason and "제22조제1항제5호" in reason and "제6호" in reason, reason


@pytest.mark.parametrize("title,items", [("[선택] 민감정보 이용 동의", "예방접종 진료기록, 여권번호"), ("[필수] 고유식별정보 이용 동의", "운전면허번호, 장애등급"), ("[선택] 봉사단 지원 정보 이용 동의", "건강상태, 외국인등록번호"),
                                         ("[선택] 지원 정보 제3자 제공 동의", "여권번호, 건강상태")])
def test_SPECIAL_PAIR_named_together_in_the_items(title, items, analyse):  # noqa: F811
    status, reason = found(analyse(screen(title, PURPOSE, f"이용 항목: {items}", KEEP, REFUSE)), "CMN-05-03")
    assert status == "deficient" and WORDS in reason, reason


@pytest.mark.parametrize("columns,size", [([40, 340, 640, 960], 22), ([10, 120, 238, 350], 13)])
@pytest.mark.parametrize("borders", ["all", "none"])
def test_SPECIAL_PAIR_in_a_table(columns, size, borders, analyse):  # noqa: F811
    result = analyse(consent_table("[선택] 민감정보 이용 동의", columns, [["이용 목적", "이용 항목", "보유 기간"], ["봉사단 선발", "건강상태,\n여권번호", "선발 종료 시"]], borders=borders, size=size, pad=5))
    assert found(result, "CMN-05-03")[0] == "deficient" and WORDS in found(result, "CMN-05-03")[1]


# ----- 묶음이 아닌 것 -----------------------------------------------------------------------------
@pytest.mark.parametrize("title,items", [("민감정보 이용 동의", "병력, 건강상태"), ("고유식별정보 이용 동의", "여권번호, 운전면허번호"), ("민감정보 이용 동의", "병력, 주민등록번호"), ("고유식별정보 이용 동의", "주민등록번호")])
def test_SPECIAL_PAIR_counterexample_one_kind(title, items, analyse):  # noqa: F811
    assert WORDS not in found(analyse(screen(f"[선택] {title}", PURPOSE, f"이용 항목: {items}", KEEP, REFUSE)), "CMN-05-03")[1]


@pytest.mark.parametrize("title,items", [("민감정보 이용 동의", "병력 (여권번호는 수집하지 않습니다)"), ("고유식별정보 이용 동의", "운전면허번호 ※ 건강상태는 요구하지 않음"), ("봉사단 지원 정보 이용 동의", "장애등급, 연락처. 고유식별정보는 처리하지 않습니다.")])
def test_SPECIAL_PAIR_counterexample_denied_kind(title, items, analyse):  # noqa: F811
    """받지 않는다고 적은 정보는 세지 않는다(PROCESSING-DENIAL)"""
    assert WORDS not in found(analyse(screen(f"[선택] {title}", PURPOSE, f"이용 항목: {items}", KEEP, REFUSE)), "CMN-05-03")[1]


@pytest.mark.parametrize("labels", [("[선택] 민감정보 이용에 동의합니다.", "[선택] 고유식별정보 이용에 동의합니다."), ("병력 이용 동의(선택)", "여권번호 이용 동의(선택)")])
@pytest.mark.parametrize("fields_first", [True, False])
def test_SPECIAL_PAIR_counterexample_separate_checkboxes(labels, fields_first, analyse):  # noqa: F811
    fields = (PURPOSE, "이용 항목: 병력, 여권번호", KEEP)
    s = screen("민감정보 및 고유식별정보 이용 동의", *(fields if fields_first else ()), control=False)
    for label in labels:
        s.checkbox("unchecked", size=24)
        s.text(label, x=86, size=22)
    for line in (() if fields_first else fields):
        s.text(line, size=22)
    assert all(WORDS not in finding["reason"] for finding in analyse(s)["findings"])


def test_SPECIAL_PAIR_counterexample_two_consents_with_their_own_fields(analyse):  # noqa: F811
    s = screen("[선택] 민감정보 이용 동의", PURPOSE, "이용 항목: 병력", KEEP)
    s.separator()
    s.checkbox("unchecked", size=24)
    s.text("[선택] 고유식별정보 이용 동의", x=86, size=24)
    for line in (PURPOSE, "이용 항목: 여권번호", KEEP):
        s.text(line, size=22)
    assert all(WORDS not in finding["reason"] for finding in analyse(s)["findings"])


def test_SPECIAL_PAIR_only_one_kind_has_its_own_checkbox(analyse):  # noqa: F811
    """민감정보만 따로 받고 고유식별정보는 둘을 함께 적은 체크박스로 받는다"""
    s = screen("민감정보 및 고유식별정보 이용 동의", PURPOSE, "이용 항목: 병력, 여권번호", KEEP, control=False)
    for label in ("[선택] 민감정보 및 고유식별정보 이용에 동의합니다.", "[선택] 병력 이용에 동의합니다."):
        s.checkbox("unchecked", size=24)
        s.text(label, x=86, size=22)
    assert any(WORDS in finding["reason"] for finding in analyse(s)["findings"])


def test_SPECIAL_PAIR_counterexample_item_received_by_another_consent(analyse):  # noqa: F811
    """다른 동의를 거친 뒤 입력한다고 적은 정보는 이 동의의 항목이 아니다(2026-11-25 결정 A)"""
    reason = found(analyse(screen("[선택] 민감정보 이용 동의", PURPOSE, "이용 항목: 병력, (고유식별정보 수집·이용 동의 후 여권번호 입력 시) 국적", KEEP, REFUSE)), "CMN-05-03")[1]
    assert WORDS not in reason


def test_SPECIAL_PAIR_counterexample_notice(analyse):  # noqa: F811
    result = analyse(screen("[안내] 민감정보 및 고유식별정보 처리 안내", PURPOSE, "이용 항목: 병력, 여권번호", KEEP, "근거: 의료법 제22조", control=False))
    assert result["blocks"][0].type == "A" and found(result, "CMN-05-03")[0] != "deficient"


def test_SPECIAL_PAIR_general_consent_keeps_its_own_reason(analyse):  # noqa: F811
    """일반 개인정보 동의에 섞인 것은 기존 지적 하나로 적는다"""
    result = analyse(screen("[선택] 개인정보 수집·이용 동의", PURPOSE, "이용 항목: 이름, 병력, 여권번호", KEEP, REFUSE))
    status, reason = found(result, "CMN-05-03")
    assert status == "deficient" and "일반 개인정보 수집·이용 동의 안에 포함" in reason and WORDS not in reason
    assert next(finding for finding in result["findings"] if finding["rule_id"] == "CMN-05-03" and finding["status"] == "deficient")["reason_codes"] == ["multi_area"]
