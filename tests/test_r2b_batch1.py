"""R2-b 배치 1: 선택 동의 거부·동의 간주(검수자 확정, 2026-11-20, docs/meetings/decisions.md Q1~Q7).

- Q1 CMN-05-03: 필수 동의 목적에 마케팅(광고 발송·타깃팅 등)이 섞이면 미흡 + 선택 동의 분리 권고. 맞춤형 추천만 있으면 확인필요. C5-08 위반 유지.
- Q2 "서비스 이용 불가": 본래 서비스(회원가입·가입·본 서비스·기본 서비스·구매·결제)가 명시된 경우만 위반, 그 밖은 확인필요(7개 규칙 공통).
- Q3 "거부 시 서비스 이용이 제한될 수 있습니다": 확인필요 + "회원가입 등 본래 서비스는 이용 가능하다는 사실도 알리는지". 본래 서비스 제한 명시는 미흡.
- Q4 C2-02 대체수단: 확인필요 유지, 권고 사유. 위반 사유에 대체수단 문구를 섞지 않는다.
- Q5 CMN-02-01: 같은 블록에 해당 Case 규칙(C1-02·C2-02·C3-03·C4-04·C5-08·C6-02)이 있으면 거부 강제 문구를 다시 세지 않는다.
- Q6 동의 간주는 CMN-02-01 에서 보지 않는다. Q7 CMN-05-01 동의 간주: C형 위반, B형 확인필요.
"""
from __future__ import annotations

import pytest

from app.services import layout_cluster as layout
from app.services import pipeline, rule_engine
from app.services.ocr_provider import OcrLine
from screens import Screen
from test_rule_and_html import make_block, status_of

Q_SCOPE = "제한되는 서비스가 그 선택 정보로 제공되는 기능에 한정되는지"
Q_CORE = "회원가입 등 본래 서비스는 이용 가능하다는 사실도 알리는지"
Q_DEEMED_B = "계약 이행 정보뿐인지(그렇다면 CMN-01-01 안내문 대상), 제3자 제공·마케팅 같은 구분 동의 대상이 섞였는지"

# 선택 동의 Case 별 블록 본문(제목·내용)과 거부 강제 문구를 보는 Case 규칙
CASE_BLOCKS = {
    "C1-02": ("C-1", ["[선택] 개인정보 수집·이용 동의", "수집 목적: 맞춤 추천", "수집 항목: 관심 분야"]),
    "C2-02": ("C-2", ["[선택] 민감정보 수집·이용 동의", "수집 항목: 건강 상태", "수집 목적: 건강 상담"]),
    "C3-03": ("C-3", ["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 주식회사 가나다", "제공 항목: 이름"]),
    "C4-04": ("C-4", ["[선택] 개인정보 목적 외 이용 동의", "목적 외 이용: 신규 상품 개발 연구", "이용 항목: 구매 이력"]),
    "C5-08": ("C-5", ["[선택] 마케팅 정보 수신 동의", "광고성 정보를 문자로 전송합니다."]),
    "C6-02": ("C-6", ["[선택] 개인정보 국외 이전 동의", "이전되는 국가: 미국", "이전 항목: 이름"]),
}
CORE_SENTENCES = [
    "동의하지 않으시면 회원가입이 불가합니다.",
    "동의하지 않으면 가입할 수 없습니다.",
    "동의를 거부하시면 본 서비스를 이용하실 수 없습니다.",
    "동의하지 않으시면 기본 서비스 이용이 불가합니다.",
    "동의하지 않으시면 상품 구매가 불가합니다.",
    "미동의 시 결제를 진행할 수 없습니다.",
]
OTHER_SENTENCES = [
    "동의하지 않으시면 해당 서비스 이용이 불가합니다.",
    "동의하지 않으시면 관련 서비스 이용이 불가합니다.",
    "동의를 거부하시면 부가 서비스 이용이 불가합니다.",
    "동의하지 않으시면 맞춤 추천 서비스 이용이 불가합니다.",
    "동의하지 않으시면 서비스 이용이 불가합니다.",
]


def finding(findings, rule_id):
    return next(f for f in findings if f["rule_id"] == rule_id)


def case_block(rule_id, sentence):
    case, lines = CASE_BLOCKS[rule_id]
    block = make_block([*lines, sentence], checked=False)
    assert block.type == "C" and case in block.case_ids, (rule_id, block.case_ids)
    return block


# ---- Q2 -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("rule_id", sorted(CASE_BLOCKS))
@pytest.mark.parametrize("sentence", CORE_SENTENCES)
def test_refusal_blocking_the_core_service_is_a_violation(rule_id, sentence):
    found = finding(rule_engine.evaluate([case_block(rule_id, sentence)]), rule_id)
    assert found["status"] == "violation", found["reason"]
    assert "본래 서비스" in found["reason"]


@pytest.mark.parametrize("rule_id", sorted(CASE_BLOCKS))
@pytest.mark.parametrize("sentence", OTHER_SENTENCES)
def test_refusal_limiting_another_service_is_needs_review(rule_id, sentence):
    found = finding(rule_engine.evaluate([case_block(rule_id, sentence)]), rule_id)
    assert found["status"] == "needs_review", found["reason"]
    assert "명시되어 있지 않습니다" in found["reason"] and Q_SCOPE in found["audit_questions"]


# ---- Q3 -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("rule_id", ["C1-02", "C3-03"])
def test_vague_limitation_notice_is_needs_review_with_core_service_question(rule_id):
    found = finding(rule_engine.evaluate([case_block(rule_id, "동의를 거부할 수 있으며, 거부 시 서비스 이용이 제한될 수 있습니다.")]), rule_id)
    assert found["status"] == "needs_review", found["reason"]
    assert Q_CORE in found["audit_questions"] and Q_SCOPE in found["audit_questions"]


@pytest.mark.parametrize("rule_id", ["C1-02", "C3-03"])
@pytest.mark.parametrize("sentence", ["동의를 거부하시면 회원가입이 제한됩니다.", "동의하지 않으시면 본 서비스 이용이 제한됩니다."])
def test_limiting_the_core_service_is_deficient(rule_id, sentence):
    found = finding(rule_engine.evaluate([case_block(rule_id, sentence)]), rule_id)
    assert found["status"] == "deficient" and "제22조제5항" in found["reason"]
    assert Q_CORE not in found["audit_questions"]


def test_refusal_right_without_limitation_keeps_the_default_review():
    found = finding(rule_engine.evaluate([case_block("C1-02", "동의를 거부할 권리가 있으며 거부하셔도 회원가입이 가능합니다.")]), "C1-02")
    assert found["status"] == "needs_review" and "문제 문구는 발견되지 않았으나" in found["reason"]


# ---- Q4 -----------------------------------------------------------------------------------------------

def test_sensitive_alternative_means_is_a_recommendation_not_a_duty():
    found = finding(rule_engine.evaluate([case_block("C2-02", "동의를 거부할 권리가 있습니다.")]), "C2-02")
    assert found["status"] == "needs_review"
    assert "민감정보 없이도 서비스 제공이 가능하면 대체수단 마련을 권고" in found["reason"] and "128쪽" in found["reason"]
    assert "의무" not in found["reason"]
    offered = finding(rule_engine.evaluate([case_block("C2-02", "동의하지 않으시면 다른 방법으로 본인 확인을 하실 수 있습니다.")]), "C2-02")
    assert offered["status"] == "needs_review" and "대체수단" not in offered["reason"]  # 대체수단이 있으면 기본 확인필요


def test_sensitive_violation_reason_has_no_alternative_means_sentence():
    found = finding(rule_engine.evaluate([case_block("C2-02", "동의하지 않으시면 회원가입이 불가합니다.")]), "C2-02")
    assert found["status"] == "violation"
    assert "대체수단" not in found["reason"] and found["reason"].startswith("선택 동의를 거부하면 본래 서비스(회원가입·구매 등)를 이용할 수 없다고 안내합니다.")
    assert "권고" in found["reason"]  # 미흡·위반 사유의 권고 문장(실사용 점검 의견 21, 패턴 1.0.40)


# ---- Q5 -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("rule_id", sorted(CASE_BLOCKS))
def test_cmn_02_01_does_not_count_the_case_rule_sentence_again(rule_id):
    findings = rule_engine.evaluate([case_block(rule_id, "동의하지 않으시면 회원가입이 불가합니다.")])
    assert finding(findings, rule_id)["status"] == "violation"
    common = finding(findings, "CMN-02-01")
    assert common["status"] == "needs_review" and "규칙에서 판정합니다" in common["reason"] and rule_id in common["reason"]


CHILD = ["[선택] 만 14세 미만 아동의 법정대리인 동의", "법정대리인 성명, 연락처"]


def test_cmn_02_01_judges_refusal_when_no_case_rule_covers_the_block():
    core = make_block([*CHILD, "동의하지 않으시면 회원가입이 불가합니다."], checked=False)
    assert core.type == "C" and not set(core.case_ids) & {"C-1", "C-2", "C-3", "C-4", "C-5", "C-6"}, core.case_ids
    assert status_of(rule_engine.evaluate([core]), "CMN-02-01") == "violation"
    other = make_block([*CHILD, "동의하지 않으시면 해당 서비스 이용이 불가합니다."], checked=False)
    found = finding(rule_engine.evaluate([other]), "CMN-02-01")
    assert found["status"] == "needs_review" and Q_SCOPE in found["audit_questions"]


# ---- Q6·Q7 --------------------------------------------------------------------------------------------

def test_deemed_consent_in_optional_block_is_a_cmn_05_01_violation_only():
    block = make_block(["[선택] 개인정보 수집·이용 동의", "수집 목적: 이벤트 응모", "다음 버튼을 누르시면 동의한 것으로 간주합니다."])
    findings = rule_engine.evaluate([block])
    assert block.type == "C"
    assert finding(findings, "CMN-05-01")["status"] == "violation"
    assert finding(findings, "CMN-02-01")["status"] == "needs_review" and "간주" not in finding(findings, "CMN-02-01")["reason"]


def test_deemed_consent_in_mandatory_block_is_needs_review_with_question():
    block = make_block(["[필수] 개인정보 수집·이용 동의", "수집 목적: 고객 만족도 조사", "가입하기 버튼을 누르시면 위 내용에 동의하는 것으로 봅니다."])
    findings = rule_engine.evaluate([block])
    assert block.type == "B"
    found = finding(findings, "CMN-05-01")
    assert found["status"] == "needs_review" and Q_DEEMED_B in found["audit_questions"] and "간주" in found["reason"]
    assert finding(findings, "CMN-02-01")["status"] == "needs_review" and "간주" not in finding(findings, "CMN-02-01")["reason"]


# ---- Q1 -----------------------------------------------------------------------------------------------

def mandatory(purpose, retention="회원 탈퇴 시까지"):
    return make_block(["[필수] 개인정보 수집·이용 동의", f"수집 목적: {purpose}", "수집 항목: 이름, 휴대전화번호", f"보유 및 이용 기간: {retention}"], checked=False)


@pytest.mark.parametrize("purpose", [
    "회원 관리, 신규 서비스 및 이벤트 안내 등 마케팅 활용",
    "회원 관리 및 광고 발송",
    "본인 확인, 맞춤형 광고 제공",
    "서비스 제공 및 홍보 목적",
])
def test_marketing_mixed_into_mandatory_consent_is_deficient(purpose):
    # 기대값 변경(2026-12-06 결정, 외부 감사 S2-12): 같은 블록을 C-5 Case 가 보면 CMN-05-03 은 메모 'C5-08에서 판정'(같은 사실을 두 번 세지 않음).
    # C-5 가 없는 블록('광고 발송'·'맞춤형 광고' — 마케팅 영역 표지 없음)은 미흡 + 선택 동의 분리 그대로.
    block = mandatory(purpose)
    found = finding(rule_engine.evaluate([block]), "CMN-05-03")
    if "C-5" in block.case_ids:
        assert found["status"] != "deficient" and "C5-08에서 판정" in found["reason"], found["reason"]
    else:
        assert found["status"] == "deficient", found["reason"]
        assert "선택 동의로 분리" in found["reason"] and "법 제22조제1항제7호" in found["reason"]


def test_marketing_in_mandatory_consent_keeps_c5_08_violation():
    # 기대값 변경(2026-12-06 결정, 외부 감사 S2-12): C5-08 위반은 유지, CMN-05-03 미흡 → 메모(C5-08에서 판정)
    block = mandatory("회원 관리, 신규 서비스 및 이벤트 안내 등 마케팅 활용")
    findings = rule_engine.evaluate([block])
    assert "C-5" in block.case_ids
    assert status_of(findings, "C5-08") == "violation" and status_of(findings, "CMN-05-03") != "deficient"
    assert "C5-08에서 판정" in finding(findings, "CMN-05-03")["reason"]


@pytest.mark.parametrize("purpose", ["회원 관리, 맞춤 추천", "서비스 제공 및 맞춤형 콘텐츠 추천", "개인화 추천 서비스 제공"])
def test_personalized_recommendation_alone_is_needs_review(purpose):
    found = finding(rule_engine.evaluate([mandatory(purpose)]), "CMN-05-03")
    assert found["status"] == "needs_review", found["reason"]
    assert "단정하지 않습니다" in found["reason"] and any("본질적 기능" in q for q in found["audit_questions"])


def test_operating_promotion_and_plain_mandatory_purposes_stay_conforming():
    # 기존 기준 유지: 운영 범위의 프로모션 + 프로모션 종료에 묶인 보유는 문제없음
    operating = mandatory("프로모션 참여 접수, 경품 추첨 및 발송", retention="프로모션 종료 후 지체 없이 파기")
    assert status_of(rule_engine.evaluate([operating]), "CMN-05-03") == "conforming"
    assert status_of(rule_engine.evaluate([mandatory("회원 관리, 본인 확인")]), "CMN-05-03") == "conforming"
    # 선택(C형) 동의 목적의 마케팅은 이 점검 대상이 아니다
    optional = make_block(["[선택] 개인정보 수집·이용 동의", "수집 목적: 마케팅 활용", "수집 항목: 이름"], checked=False)
    assert optional.type == "C" and status_of(rule_engine.evaluate([optional]), "CMN-05-03") == "conforming"


def test_promotion_marketing_is_reported_once():
    block = mandatory("프로모션 참여 이력 분석을 통한 맞춤형 광고 발송")
    found = finding(rule_engine.evaluate([block]), "CMN-05-03")
    assert found["status"] == "deficient" and found["reason"].count("선택 동의로") == 1


# ---- 합성 화면(나눔고딕) → 레이아웃 → 파이프라인 ---------------------------------------------------------

def _screen_findings(lines: list[str], checkbox: bool = True) -> dict[str, dict]:
    s = Screen()
    s.text(lines[0], bold=True)
    for line in lines[1:]:
        s.text(line)
    if checkbox:
        s.labelled_checkbox("unchecked", "위 내용에 동의합니다.")
    image = s.array()
    regions, separators = layout.extract_page(image, [OcrLine(text, bbox, 0.99) for text, bbox in s.lines], "asset-0", 0)
    regions = layout.apply_virtual_coordinates([regions], [(0.0, 0.0)])
    blocks = layout.build_blocks(regions, separators, image.shape[0])
    layout.apply_emphasis(regions, blocks)
    for index, region in enumerate(regions):
        region["id"] = f"r{index}"
    definitions = []
    for block in blocks:
        for region in block["regions"]:
            region["consent_block_id"] = f"b{block['index']}"
        definitions.append({"id": f"b{block['index']}", "index": block["index"], "header_region_id": block["header"]["id"], "is_master": block["is_master"]})
    clean = [{key: value for key, value in region.items() if not key.startswith("_")} for region in regions]
    for region in clean:
        region.setdefault("consent_block_id", None)
        region.setdefault("corrected", False)
    _, _, findings = pipeline.assess(clean, definitions, [], {"document_type": "auto"}, image.shape[0])
    assert len(definitions) == 1
    return {f["rule_id"]: f for f in findings if f["consent_block_id"] == "b0"}


OPTIONAL_SCREEN = ["[선택] 맞춤 추천 개인정보 수집·이용 동의", "수집 목적: 관심 상품 추천", "수집 항목: 관심 분야, 구매 이력", "보유 및 이용 기간: 회원 탈퇴 시까지"]


def test_synthetic_screen_refusal_scope_end_to_end():
    core = _screen_findings([*OPTIONAL_SCREEN, "동의하지 않으시면 회원가입이 불가합니다."])
    assert core["C1-02"]["status"] == "violation"
    assert core["CMN-02-01"]["status"] == "needs_review" and "C1-02 규칙에서 판정" in core["CMN-02-01"]["reason"]
    scoped = _screen_findings([*OPTIONAL_SCREEN, "동의하지 않으시면 해당 서비스 이용이 불가합니다."])
    assert scoped["C1-02"]["status"] == "needs_review" and Q_SCOPE in scoped["C1-02"]["audit_questions"]
    vague = _screen_findings([*OPTIONAL_SCREEN, "동의를 거부할 수 있으며, 거부 시 서비스 이용이 제한될 수 있습니다."])
    assert vague["C1-02"]["status"] == "needs_review" and Q_CORE in vague["C1-02"]["audit_questions"]


def test_synthetic_screen_mandatory_marketing_and_deemed_consent_end_to_end():
    lines = ["[필수] 개인정보 수집·이용 동의", "수집 목적: 고객 만족도 조사 및 광고 발송", "수집 항목: 이름, 휴대전화번호", "보유 및 이용 기간: 회원 탈퇴 시까지",
             "동의를 거부할 권리가 있으며, 동의하지 않으면 가입이 제한됩니다."]
    findings = _screen_findings(lines)
    assert findings["CMN-05-03"]["status"] == "deficient" and "선택 동의로 분리" in findings["CMN-05-03"]["reason"]
    deemed = _screen_findings([*lines[:4], "가입하기 버튼을 누르시면 위 내용에 동의하는 것으로 봅니다."], checkbox=False)
    assert deemed["CMN-05-01"]["status"] == "needs_review" and Q_DEEMED_B in deemed["CMN-05-01"]["audit_questions"]
    assert deemed["CMN-02-01"]["status"] == "needs_review"
