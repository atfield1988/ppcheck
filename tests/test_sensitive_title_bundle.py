"""제목에서 일반 개인정보와 민감·고유식별정보를 묶은 동의(TITLE-SENSITIVE-BUNDLE, 2026-12-24 사용자 지시 묶음 8-2, 외부 감사 검증 IA-150). OCR 없음.

원리: 민감정보(법 제23조)와 고유식별정보(제24조)의 동의는 다른 개인정보의 동의와 구분해 받아야 한다(제22조제1항). 제목이 '개인정보'와 민감·고유식별정보를
나란히 적거나 포함한다고 적은 동의는 두 사항을 한 번에 받는 것이다 — CMN-05-03 과 그 Case 규칙(B1-01·C2-01)에서 미흡.
- 민감정보만, 고유식별정보만 받는 동의는 묶음이 아니다. '개인정보'가 그 정보를 꾸미거나 법률 이름일 뿐이면 나란히 적은 것이 아니다.
- 민감·고유식별정보만 가리키는 동의 수단이 따로 있으면 묶음이 아니다.
- 주민등록번호는 동의로 처리할 수 없어(제24조의2) 따로 동의받으라고 권하지 않는다(A3-02 가 본다).
문구는 감사 재현 화면·회귀 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from table_screens import consent_table
from test_processing_denial import screen
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

PURPOSE = "이용 목적: 맞춤 식단 구성"
ITEMS = "이용 항목: 이름, 알레르기 병력"
KEEP = "보유 기간: 동의 철회 시까지"
REFUSE = "동의를 거부하실 수 있으며, 거부 시 맞춤 식단을 받으실 수 없습니다."
BUNDLED = ["개인정보·민감정보 이용 동의", "민감정보 및 개인정보 이용 동의", "개인정보 수집·이용 및 진료정보 처리 동의", "개인정보(장애정보 포함) 수집·이용 동의", "일반 개인정보, 여권번호 수집·이용 동의",
           "개인정보와 고유식별정보 수집·이용 동의", "개인정보 및 병력 제3자 제공 동의", "생체정보를 포함한 개인정보 이용 동의"]
SINGLE = ["민감정보 이용 동의", "고유식별정보 이용 동의", "개인정보(민감정보) 이용 동의", "개인정보 중 진료정보 수집·이용 동의", "민감한 개인정보(진료기록) 이용 동의",
          "개인정보 보호법 제23조에 따른 병력 이용 동의", "개인정보 보호법 및 의료법에 따른 진료기록 이용 동의", "개인 진료정보 수집·이용 동의"]


@pytest.mark.parametrize("mark,rule", [("[선택]", "C2-01"), ("[필수]", "B1-01")])
@pytest.mark.parametrize("title", BUNDLED)
def test_TITLE_SENSITIVE_BUNDLE_is_deficient(title, mark, rule, analyse):  # noqa: F811
    result = analyse(screen(f"{mark} {title}", PURPOSE, ITEMS, KEEP, REFUSE))
    for name in ("CMN-05-03", rule):
        status, reason = found(result, name)
        assert status == "deficient" and "제22조제1항" in reason, (name, status, reason)


@pytest.mark.parametrize("mark,rule", [("[선택]", "C2-01"), ("[필수]", "B1-01")])
@pytest.mark.parametrize("title", SINGLE)
def test_TITLE_SENSITIVE_BUNDLE_single_matter_is_not_a_bundle(title, mark, rule, analyse):  # noqa: F811
    result = analyse(screen(f"{mark} {title}", PURPOSE, "이용 항목: 알레르기 병력", KEEP, REFUSE))
    assert found(result, "CMN-05-03")[0] == "conforming", found(result, "CMN-05-03")
    assert found(result, rule)[0] in ("conforming", "needs_review"), found(result, rule)


def test_TITLE_SENSITIVE_BUNDLE_cites_the_law_of_the_named_information(analyse):  # noqa: F811
    health = found(analyse(screen("[선택] 개인정보·민감정보 이용 동의", PURPOSE, ITEMS, KEEP)), "CMN-05-03")[1]
    passport = found(analyse(screen("[선택] 일반 개인정보, 여권번호 이용 동의", PURPOSE, "이용 항목: 이름, 여권번호", KEEP)), "CMN-05-03")[1]
    assert "제23조" in health and "제24조" not in health and "제24조" in passport and "제23조" not in passport


def test_TITLE_SENSITIVE_BUNDLE_in_a_table(analyse):  # noqa: F811
    result = analyse(consent_table("[선택] 개인정보 및 진료정보 이용 동의", [40, 340, 640, 960], [["이용 목적", "이용 항목", "보유 기간"], ["맞춤 식단 구성", "이름, 진료기록", "동의 철회 시까지"]], [REFUSE]))
    assert found(result, "CMN-05-03")[0] == "deficient"


def test_TITLE_SENSITIVE_BUNDLE_statement_beside_the_checkbox(analyse):  # noqa: F811
    result = analyse(screen("개인정보 및 진료정보 이용에 동의합니다.(선택)", PURPOSE, ITEMS, KEEP, REFUSE))
    assert found(result, "CMN-05-03")[0] == "deficient"


# ----- 따로 받는 화면 -----------------------------------------------------------------------------
@pytest.mark.parametrize("first,second", [("[선택] 개인정보 이용에 동의합니다.", "[선택] 진료정보 이용에 동의합니다."), ("[필수] 개인정보 수집·이용 동의", "[선택] 민감정보 수집·이용 동의")])
@pytest.mark.parametrize("fields_first", [True, False])
def test_TITLE_SENSITIVE_BUNDLE_separate_controls(first, second, fields_first, analyse):  # noqa: F811
    """제목은 함께 적었어도 민감정보 동의 수단이 따로 있다."""
    s = screen("개인정보 및 진료정보 이용 동의", *((PURPOSE, ITEMS, KEEP) if fields_first else ()), control=False)
    for label in (first, second):
        s.checkbox("unchecked", size=24)
        s.text(label, x=86, size=22)
    if not fields_first:
        for line in (PURPOSE, ITEMS, KEEP):
            s.text(line, size=22)
    result = analyse(s)
    assert "나란히" not in found(result, "CMN-05-03")[1] and "일반 개인정보와" not in found(result, "CMN-05-03")[1], found(result, "CMN-05-03")


def test_TITLE_SENSITIVE_BUNDLE_notice_is_not_a_consent(analyse):  # noqa: F811
    result = analyse(screen("[안내] 개인정보 및 진료정보 처리 안내", PURPOSE, ITEMS, KEEP, "근거: 의료법 제22조", control=False))
    assert result["blocks"][0].type == "A" and found(result, "CMN-05-03")[0] != "deficient"


def test_TITLE_SENSITIVE_BUNDLE_resident_number_is_left_to_its_own_rule(analyse):  # noqa: F811
    result = analyse(screen("[선택] 개인정보 및 주민등록번호 이용 동의", PURPOSE, "이용 항목: 이름, 주민등록번호", KEEP, REFUSE))
    assert found(result, "A3-02")[0] == "violation" and found(result, "CMN-05-03")[0] != "deficient"


@pytest.mark.parametrize("extra", [("이용 목적: 해외 연수 등록", "이용 항목: 여권번호"), ("이용 항목: 여권번호", "보유 기간: 연수 종료 시까지")])
def test_TITLE_SENSITIVE_BUNDLE_another_consent_with_its_own_fields_does_not_cover_it(extra, analyse):  # noqa: F811
    """아래에 자기 고지 칸이 있는 다른 고유식별정보 동의가 있어도, 위 제목에서 묶은 정보를 따로 받는 것은 아니다."""
    s = screen("[선택] 개인정보 및 진료정보 이용 동의", PURPOSE, ITEMS, KEEP)
    s.separator()
    s.checkbox("unchecked", size=24)
    s.text("[선택] 고유식별정보 이용 동의", x=86, size=24)
    for line in extra:
        s.text(line, size=22)
    assert found(analyse(s), "CMN-05-03")[0] == "deficient"


def test_TITLE_SENSITIVE_BUNDLE_only_the_uncovered_kind_is_named(analyse):  # noqa: F811
    """민감정보만 따로 받고 고유식별정보는 제목에서 묶은 채면 고유식별정보만 지적한다."""
    s = screen("개인정보, 진료정보 및 여권번호 이용 동의", PURPOSE, KEEP, control=False)
    for label in ("[선택] 개인정보 및 여권번호 이용에 동의합니다.", "[선택] 진료정보 이용에 동의합니다."):
        s.checkbox("unchecked", size=24)
        s.text(label, x=86, size=22)
    status, reason = found(analyse(s), "CMN-05-03")
    assert status == "deficient" and "고유식별정보" in reason and "민감정보" not in reason
