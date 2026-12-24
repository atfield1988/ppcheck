"""모호한 보유기간과 항목을 적합으로 두지 않는다(2026-12-24 사용자 지시 묶음 7 B-3, 외부 감사 검증 IA-137·N-09). OCR 없음.

원리:
- INDEFINITE-PERIOD: '일정 기간'은 만료 시점이 없는 추상 기간이다('서비스 이용 기간'과 같은 유형 → 미흡, A형 안내는 확인필요). 앞에 끝나는 일이 있어도
  그 뒤의 '일정 기간'이 언제 끝나는지는 모른다. 숫자로 적은 기간이 함께 있으면 추상 기간이 아니다.
- OPEN-ENDED: 끝나는 때 없이 '계속 보관'은 무기한과 같다(미흡, 법 제21조).
- STATUTORY-PERIOD: '법정 기간'은 법률명·기간·기산점이 없는 '법령 언급뿐'이다. 주 문장 뒤의 예외 단서('단, 법정 보존기간이 있는 경우 …')이면 지금처럼 양호다.
- NO-RETENTION-SIGN: 기간·기산점·끝나는 사유·법령 표지가 하나도 없는 값은 적합이 아니라 확인필요다. 목록에 있는 낱말만 지적하면 새 표현은 모두 적합이 된다.
- UNSPECIFIED-ITEMS: '필요한 정보'처럼 무엇인지 말하지 않는 항목은 '등'·'기타'와 같은 등급(미흡)이다. 뒤에 항목을 하나하나 적었으면 아니다.
문구는 감사 재현 화면·회귀 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from table_screens import consent_table
from test_processing_denial import screen
from test_table_blank_cells import HEAD, MANDATORY, OPTIONAL, REFUSAL, THREE, analyse, found  # noqa: F401 (fixture)

NOTICE = "공방 수강 계약 개인정보 처리 안내"


def notice(retention: str):
    return screen(NOTICE, "처리 항목: 이름, 연락처", "처리 목적: 수강 계약의 이행", f"보유 기간: {retention}", "법적 근거: 개인정보 보호법 제15조제1항제4호", control=False)


def with_retention(where: str, retention: str, title: str = OPTIONAL):
    if where == "line":
        return screen(title, "수집 목적: 수강 후기 분석", "수집 항목: 이름, 수강 과목", f"보유 기간: {retention}", REFUSAL)
    if where == "label-column":
        return consent_table(title, [40, 260, 900], [["수집 목적", "수강 후기 분석"], ["수집 항목", "이름, 수강 과목"], ["보유 기간", retention]], [REFUSAL])
    rows = [HEAD, ["수강 후기 분석", "이름, 수강 과목", retention]]
    if where == "second-row":
        rows.insert(1, ["수강 신청 통계", "연령대", "수강 종료일로부터 1년"])
    return consent_table(title, THREE, rows, [REFUSAL])


WHERE = ["line", "table", "second-row", "label-column"]


# ----- INDEFINITE-PERIOD ------------------------------------------------------------------------
@pytest.mark.parametrize("where", WHERE)
@pytest.mark.parametrize("retention", ["일정 기간 동안 보유", "수강이 끝난 뒤 일정한 기간 보관", "수강 종료 후 일정 기간 경과 시 삭제"])
def test_INDEFINITE_PERIOD_is_deficient(retention, where, analyse):  # noqa: F811
    status, reason = found(analyse(with_retention(where, retention)), "CMN-03-01")
    assert status == "deficient" and "만료 시점" in reason


@pytest.mark.parametrize("retention", ["일정 기간 보관", "수강 종료 후 일정 기간 보유"])
def test_INDEFINITE_PERIOD_in_a_notice_is_needs_review(retention, analyse):  # noqa: F811
    assert found(analyse(notice(retention)), "CMN-03-01")[0] == "needs_review"


@pytest.mark.parametrize("retention", ["수강 종료일로부터 일정 기간(6개월) 보관", "수강 일정 종료 시까지"])
def test_INDEFINITE_PERIOD_counterexamples(retention, analyse):  # noqa: F811
    assert found(analyse(with_retention("line", retention)), "CMN-03-01")[0] == "conforming"


# ----- OPEN-ENDED -------------------------------------------------------------------------------
@pytest.mark.parametrize("where", WHERE)
@pytest.mark.parametrize("retention", ["계속 보유", "수강 종료 후에도 계속하여 보관", "지속적으로 보관함"])
def test_OPEN_ENDED_is_deficient_like_permanent(retention, where, analyse):  # noqa: F811
    status, reason = found(analyse(with_retention(where, retention)), "CMN-03-01")
    assert status == "deficient" and "제21조" in reason


@pytest.mark.parametrize("retention", ["동의 철회 시까지 계속 보관", "수강생 자격을 유지하는 동안 계속 보관", "등록일로부터 2년간 계속 보관"])
def test_OPEN_ENDED_counterexamples(retention, analyse):  # noqa: F811
    assert found(analyse(with_retention("line", retention)), "CMN-03-01")[0] == "conforming"


# ----- STATUTORY-PERIOD -------------------------------------------------------------------------
@pytest.mark.parametrize("where", WHERE)
@pytest.mark.parametrize("retention", ["법정 보관 기간", "법정 기한까지 보유", "수강 종료 시까지 또는 법정 의무보존기간"])
def test_STATUTORY_PERIOD_is_a_bare_law_mention(retention, where, analyse):  # noqa: F811
    status, reason = found(analyse(with_retention(where, retention)), "CMN-03-01")
    assert status == "deficient" and "법률명" in reason


@pytest.mark.parametrize("retention", ["수강 종료 시까지(단, 법정 보존기간이 있는 경우 그 기간 동안 보관)", "동의 철회 시까지. 단, 법정 보관기간이 남은 경우 그 기간까지 보관",
                                       "법정대리인의 동의 철회 시까지"])
def test_STATUTORY_PERIOD_counterexamples(retention, analyse):  # noqa: F811
    assert found(analyse(with_retention("line", retention)), "CMN-03-01")[0] == "conforming"


# ----- NO-RETENTION-SIGN ------------------------------------------------------------------------
@pytest.mark.parametrize("where", WHERE)
@pytest.mark.parametrize("retention", ["공방 운영 방침에 맞춰 관리", "적절한 기간 보관 후 폐기", "담당자가 정함", "향후 공지", "해당 없음", "안전하게 보관합니다", "별도 공지 시까지"])
def test_NO_RETENTION_SIGN_is_needs_review(retention, where, analyse):  # noqa: F811
    result = analyse(with_retention(where, retention))
    status, reason = found(result, "CMN-03-01")
    assert status == "needs_review" and retention[:4] in reason
    question = next(item for item in result["findings"] if item["rule_id"] == "CMN-03-01")["audit_questions"]
    assert any("파기 시점" in text for text in question)


@pytest.mark.parametrize("title", [MANDATORY, OPTIONAL])
def test_NO_RETENTION_SIGN_for_each_type(title, analyse):  # noqa: F811
    assert found(analyse(with_retention("table", "공방 사정에 따라 관리", title)), "CMN-03-01")[0] in ("needs_review",)
    assert found(analyse(notice("공방 사정에 따라 관리")), "CMN-03-01")[0] == "needs_review"


@pytest.mark.parametrize("retention", ["수강 신청 완료 시", "삭제를 요청할 때까지", "본인 확인 즉시 파기", "수강 계약 기간 동안", "재직하는 동안 보관", "과정이 끝나는 날까지", "추첨 후 폐기",
                                       "이용 목적 달성 시 지체 없이 파기", "회원 탈퇴 시", "불만 처리 시 삭제", "until withdrawal of consent"])
def test_NO_RETENTION_SIGN_counterexamples(retention, analyse):  # noqa: F811
    assert found(analyse(with_retention("line", retention)), "CMN-03-01")[0] == "conforming"


def test_NO_RETENTION_SIGN_does_not_repeat_a_known_problem(analyse):  # noqa: F811
    """이미 미흡으로 지적하는 값('회사가 정한 기간')에 확인필요를 덧붙이지 않는다."""
    status, reason = found(analyse(with_retention("line", "회사가 정한 기간")), "CMN-03-01")
    assert status == "deficient" and "찾지 못했습니다" not in reason


# ----- UNSPECIFIED-ITEMS ------------------------------------------------------------------------
@pytest.mark.parametrize("where", ["line", "table"])
@pytest.mark.parametrize("items", ["수강 신청에 필요한 정보", "이름, 상담에 필요한 사항", "공방이 요구하는 자료", "연락처 및 그 밖의 정보"])
def test_UNSPECIFIED_ITEMS_is_deficient_like_etc(items, where, analyse):  # noqa: F811
    s = screen(OPTIONAL, "수집 목적: 수강 후기 분석", f"수집 항목: {items}", "보유 기간: 동의 철회 시까지", REFUSAL) if where == "line" else \
        consent_table(OPTIONAL, THREE, [HEAD, ["수강 후기 분석", items, "동의 철회 시까지"]], [REFUSAL])
    status, reason = found(analyse(s), "CMN-03-01")
    assert status == "deficient" and "항목" in reason


@pytest.mark.parametrize("items", ["배송에 필요한 정보(이름, 주소, 연락처)", "상담에 필요한 정보: 이름, 연락처", "이름, 연락처(추가로 필요한 정보 없음)", "이름, 상담 요청 사항", "건강 정보, 수강 정보"])
def test_UNSPECIFIED_ITEMS_counterexamples(items, analyse):  # noqa: F811
    s = screen(OPTIONAL, "수집 목적: 수강 후기 분석", f"수집 항목: {items}", "보유 기간: 동의 철회 시까지", REFUSAL)
    assert found(analyse(s), "CMN-03-01")[0] != "deficient"
