"""하지 않는다는 문장을 한다로 읽지 않는다(2026-12-24 사용자 지시 묶음 7 B-1, 외부 감사 검증 IA-131·135·151·153). OCR 없음.

원리:
- PROCESSING-DENIAL(IA-131): 처리(수집·이용·제공·발송·이전·위탁·게시) 자체를 부정한 절은 처리 영역 판정에서 뺀다. 부정한 처리만 빠지고 같은 절의 다른
  내용은 남는다. 부정이 아닌 것: 목적 밖 이용만 부정한 앞부분('홍보 목적 외로는'), 뒤에 예외가 붙은 부정('다만 다음의 경우 제공합니다'),
  조건이 붙은 결과('동의하지 않으면 … 발송되지 않습니다'), 저장·보관만 부정한 것(처리는 함).
- TYPE-DENIAL(IA-135): '필수 동의가 아닙니다'는 필수 표시가 아니라 선택이라는 말이고, '선택 동의가 아닙니다'는 선택 표시가 아니다.
- PROVIDED-TO-SUBJECT(IA-151): '…정보 제공 동의'의 정보가 정보주체의 정보가 아니면(마케팅·쇼핑·할인 정보) 정보주체에게 보내는 안내다. 제공받는 자나
  제3자 표지가 있을 때만 제3자 제공이다.
- AD-PROGRAM(IA-153): 광고 프로그램 규칙(C8-01)은 설치·게시하는 것이 광고일 때만 적용한다.
문구는 감사 재현 화면·회귀 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from screens import Screen
from table_screens import consent_table
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

TITLE = "[선택] 공방 이용 후기 수집·이용 동의"
FIELDS = ("수집 목적: 공방 이용 후기 분석", "수집 항목: 이름, 이용 날짜", "보유 기간: 후기 등록일로부터 6개월")
REFUSAL = "동의를 거부할 권리가 있으며, 거부하셔도 불이익이 없습니다."


def screen(title: str, *lines: str, control: bool = True, size: int = 22) -> Screen:
    s = Screen(width=1000, height=700)
    if control:
        s.checkbox("unchecked", size=24)
    s.text(title, x=86 if control else 40, size=24)
    for value in lines:
        s.text(value, size=size)
    return s


def only(result):
    blocks = [view for view in result["blocks"] if not view.skip_code]
    assert len(blocks) == 1
    return blocks[0]


def verdicts(result) -> list[tuple[str, str]]:
    return sorted((item["rule_id"], item["status"]) for item in result["findings"])


# ----- PROCESSING-DENIAL ------------------------------------------------------------------------
DENIED = {
    "marketing-use": "받은 정보는 홍보 목적으로 활용하지 않습니다.",
    "marketing-send": "할인 쿠폰 안내는 발송하지 않습니다.",
    "marketing-send-to-you": "할인 쿠폰 안내를 보내지 않습니다.",
    "marketing-send-polite": "홍보 메일은 보내 드리지 않습니다.",
    "marketing-none": "마케팅 목적의 이용은 없습니다.",
    "third-party": "회원의 동의 없이 제3자에게 제공하지 않으며, 안전하게 관리합니다.",
    "third-party-passive": "이 정보는 제3자에게 제공되지 않습니다.",
    "rrn": "주민등록번호는 요구하지 않습니다.",
    "identifiers": "여권번호와 건강정보는 수집하지 않음",
    "overseas": "수집한 정보를 국외로 이전하지 않습니다.",
    "consign": "개인정보 처리위탁은 하지 않습니다.",
    "two-matters": "마케팅 활용이나 제3자 제공은 하지 않습니다.",
    "other-purpose": "수집 목적 외의 용도로 이용하지 않습니다.",
}


@pytest.mark.parametrize("where", ["after-title", "last", "table-note", "item-cell"])
@pytest.mark.parametrize("sentence", DENIED.values(), ids=DENIED)
def test_PROCESSING_DENIAL_is_judged_like_the_screen_without_it(sentence, where, analyse):  # noqa: F811
    def build(extra: str | None) -> Screen:
        added = [extra] if extra else []
        if where in ("after-title", "last"):
            return screen(TITLE, *(added if where == "after-title" else []), *FIELDS, REFUSAL, *(added if where == "last" else []))
        cells = [value.split(": ", 1)[1] for value in FIELDS]
        items = f"{cells[1]} ({extra.rstrip('.')})" if extra and where == "item-cell" else cells[1]
        rows = [["수집 목적", "수집 항목", "보유 기간"], [cells[0], items, cells[2]]]
        return consent_table(TITLE, (40, 340, 1180, 1500), rows, [REFUSAL, *(added if where == "table-note" else [])])
    plain, denied = analyse(build(None)), analyse(build(sentence))
    assert only(denied).areas == only(plain).areas and only(denied).info_types == only(plain).info_types
    assert verdicts(denied) == verdicts(plain)


@pytest.mark.parametrize("retention", ["보유 기간: 공방 회원 탈퇴 시까지", "보유 기간: 동의 철회 시까지 보관 후 파기", "보유 기간: 후기 삭제를 신청하거나 회원 자격을 해지할 때까지"])
@pytest.mark.parametrize("sentence", [DENIED["marketing-use"], DENIED["rrn"], DENIED["third-party-passive"]])
def test_PROCESSING_DENIAL_right_below_a_field(sentence, retention, analyse):  # noqa: F811
    """고지 칸의 값('… 탈퇴 시까지') 바로 아래에 붙은 문장은 그 값의 이어짐이 아니다."""
    assert only(analyse(screen(TITLE, *FIELDS[:2], retention, sentence))).areas == ["general"]


def test_PROCESSING_DENIAL_wrapped_over_two_lines(analyse):  # noqa: F811
    lines = ("공방은 후기 작성에 쓰는 정보 말고는 아무것도 받지 않으며 이렇게 모은 회원의 정보를 홍보나 판매 권유", "목적으로 이용하지 않습니다.")
    assert only(analyse(screen(TITLE, *FIELDS, REFUSAL, *lines))).areas == ["general"]


def test_PROCESSING_DENIAL_unmarked_and_mandatory(analyse):  # noqa: F811
    """필수 동의에 적힌 '홍보 목적으로 이용하지 않습니다'는 필수 동의에 마케팅이 섞인 것이 아니다."""
    result = analyse(screen("[필수] 공방 이용 후기 수집·이용 동의", *FIELDS, "모은 정보를 광고 발송에 이용하거나 제3자에게 제공하지 않습니다."))
    assert only(result).areas == ["general"] and found(result, "CMN-05-03")[0] == "conforming"


AFFIRMED = {
    "outside-purpose": (("홍보 목적 외로는 이용하지 않습니다.",), "marketing"),
    "outside-purpose-2": (("판매 권유 이외의 용도로 활용하지 않습니다.",), "marketing"),
    "exception-same-line": (("제3자에게 제공하지 않습니다. 다만 다음의 경우 제공합니다.",), "third_party"),
    "exception-next-line": (("회원 정보를 제3자에게 제공하지 않습니다.", "단, 아래의 경우에는 예외로 합니다."), "third_party"),
    "exception-listed": (("다음의 경우 외에는 제3자에게 제공하지 않습니다.",), "third_party"),
    "refusal-result": (("동의하지 않으면 혜택 안내를 받을 수 없습니다.",), "marketing"),
    "refusal-result-2": (("동의하지 않으시면 할인 쿠폰 안내가 발송되지 않습니다.",), "marketing"),
    "first-clause": (("홍보 목적으로 이용하며 다른 목적으로는 이용하지 않습니다.",), "marketing"),
    "relative-clause": (("마케팅 목적으로 수집한 정보는 국외로 이전하지 않습니다.",), "marketing"),
    "other-use-only": (("여권번호는 다른 목적으로 이용하지 않습니다.",), "sensitive"),
    "topic-item": (("건강정보는 홍보 목적으로 이용하지 않습니다.",), "sensitive"),
    "storage-only": (("주민등록번호는 본인 확인 뒤 저장하지 않습니다.",), "rrn"),
    "not-wanting": (("이벤트 소식 수신을 원하지 않으시면 알려 주세요.",), "marketing"),
}


@pytest.mark.parametrize("control", [True, False])
@pytest.mark.parametrize("case", AFFIRMED)
def test_PROCESSING_DENIAL_counterexamples_keep_the_area(case, control, analyse):  # noqa: F811
    lines, area = AFFIRMED[case]
    assert area in only(analyse(screen(TITLE, *FIELDS, REFUSAL, *lines, control=control))).areas


def test_PROCESSING_DENIAL_relative_clause_drops_only_the_denied_matter(analyse):  # noqa: F811
    areas = only(analyse(screen(TITLE, *FIELDS, REFUSAL, AFFIRMED["relative-clause"][0][0]))).areas
    assert "overseas" not in areas


# ----- TYPE-DENIAL ------------------------------------------------------------------------------
AD_FIELDS = ("이용 목적: 신제품 홍보", "이용 항목: 이름, 연락처", "보유 기간: 동의 철회 시까지")


@pytest.mark.parametrize("sentence", ["이 동의는 필수 동의가 아닙니다.", "필수 동의 항목이 아니며, 원하실 때 철회하실 수 있습니다.", "(필수 동의 아님)", "필수동의는 아니므로 건너뛰셔도 됩니다."])
@pytest.mark.parametrize("last", [True, False])
def test_TYPE_DENIAL_not_mandatory_is_optional(sentence, last, analyse):  # noqa: F811
    lines = (*AD_FIELDS, sentence) if last else (sentence, *AD_FIELDS)
    result = analyse(screen("홍보 목적 개인정보 이용 동의", *lines))
    assert only(result).type == "C" and found(result, "C5-08")[0] != "violation"


@pytest.mark.parametrize("sentence", ["이 동의는 필수 동의 항목입니다.", "필수 동의를 하지 않으시면 가입하실 수 없습니다."])
def test_TYPE_DENIAL_mandatory_stays_mandatory(sentence, analyse):  # noqa: F811
    result = analyse(screen("홍보 목적 개인정보 이용 동의", *AD_FIELDS, sentence))
    assert only(result).type == "B" and found(result, "C5-08")[0] == "violation"


def test_TYPE_DENIAL_not_optional_is_not_an_optional_mark(analyse):  # noqa: F811
    assert only(analyse(screen("홍보 목적 개인정보 이용 동의", *AD_FIELDS, "이 동의는 선택 동의가 아닙니다."))).type == "B"


# ----- PROVIDED-TO-SUBJECT -----------------------------------------------------------------------
@pytest.mark.parametrize("title", ["[선택] 홍보 정보 제공 동의", "신상품 및 기획전 정보 제공 동의(선택)", "[선택] 생활 정보 제공에 동의", "[선택] 전시·공연 정보의 제공 동의"])
def test_PROVIDED_TO_SUBJECT_is_not_a_third_party_provision(title, analyse):  # noqa: F811
    result = analyse(screen(title, "이용 항목: 연락처", "보유 기간: 동의 철회 시까지"))
    assert "third_party" not in only(result).areas and not [item for item in result["findings"] if item["rule_id"].startswith("C3-") and item["status"] != "not_applicable"]


@pytest.mark.parametrize("title,lines", [
    ("[선택] 개인정보 제공 동의", ("제공 항목: 연락처",)),
    ("[선택] 고객 정보 제공 동의", ("제공 항목: 연락처",)),
    ("[선택] 건강 정보 제공 동의", ("제공 항목: 병력",)),
    ("[선택] 협력업체 정보 제공 동의", ("제공 항목: 연락처",)),
    ("[선택] 계열사에 정보 제공 동의", ("제공 항목: 연락처",)),
    ("[선택] 가맹점으로의 정보 제공에 동의", ("제공 항목: 연락처",)),
    ("[선택] 홍보 정보 제공 동의", ("제공받는 자: 주식회사 가온공방", "제공 목적: 홍보 안내문 발송")),
    ("[선택] 홍보 정보 제공 동의", ("모은 연락처를 제3자에게 제공합니다.",)),
])
def test_PROVIDED_TO_SUBJECT_counterexamples_are_third_party(title, lines, analyse):  # noqa: F811
    assert "third_party" in only(analyse(screen(title, *lines, "보유 기간: 동의 철회 시까지"))).areas


# ----- AD-PROGRAM --------------------------------------------------------------------------------
@pytest.mark.parametrize("sentence", ["선정된 후기는 공방 게시판에 게시합니다.", "화면 공유 프로그램 설치 여부를 확인합니다.", "결과는 공지 게시판 게시로 갈음합니다.", "예약용 프로그램을 설치하셔야 합니다."])
@pytest.mark.parametrize("title", [TITLE, "[선택] 공방 광고성 정보 수신 동의"])
def test_AD_PROGRAM_posting_or_installing_alone_is_not_an_ad_program(sentence, title, analyse):  # noqa: F811
    result = analyse(screen(title, *FIELDS, sentence))
    assert "special_media" not in only(result).areas and found(result, "C8-01")[0] == "not_applicable"


@pytest.mark.parametrize("sentence", ["광고를 보여 주는 프로그램을 설치합니다.", "홍보용 프로그램 설치에 동의합니다.", "공방 광고를 회원님의 게시판에 게시합니다.", "애드웨어가 함께 설치됩니다."])
def test_AD_PROGRAM_ads_are_still_checked(sentence, analyse):  # noqa: F811
    result = analyse(screen(TITLE, *FIELDS, sentence))
    assert "special_media" in only(result).areas and found(result, "C8-01")[0] == "deficient"
