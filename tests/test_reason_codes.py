"""사유 코드 — R4-1(2026-11-24 사용자 지시: 사유 문자열로 판단하는 곳을 사유 코드 기반으로 바꾼 뒤 인용을 원문화).

원리(유형 ID reason_code_*): 판정표·지표 제외(기본 확인필요), 양호 HTML 의 안내문(A형) 제안, 블록 제외 표시 같은 판단은 사람이 읽는 사유
문구가 아니라 finding 의 `reason_codes`(블록은 `skip_code`)로 한다. 사유 문구를 바꾸거나 인용을 원문으로 바꿔도 판단이 같아야 한다.

고치기 전 사유 문자열로 판단하던 곳(2026-11-24 전수 조사):
- accuracy.is_default_review: GENERIC_REASONS('화면 캡처만으로 판단할 수 없는 규칙'·'화면에서 문제 문구는 발견되지 않았으나'),
  C5-05 '수신거부·동의 철회 방법이 화면에 없습니다', B2-02 pass_reason 문장 — review_sheet·snapshot_blocks·지표가 씀
- main._html_target: CMN-01-01 사유에 '안내문 형태'가 있으면 A형 문서 제안
- pipeline(블록 표시): skip_reason 이 '이용약관'으로 시작하면 '이용약관(개인정보 동의 아님)'
"""
from __future__ import annotations

from app.services import accuracy, rule_engine
from test_rule_and_html import make_block


def findings_of(lines, checked=False):
    view = make_block(lines, checked=checked)
    return view, rule_engine.evaluate([view])


def one(findings, rule_id, view=None):
    matches = [item for item in findings if item["rule_id"] == rule_id and (view is None or item["consent_block_id"] == view.id)]
    assert len(matches) == 1, [(item["rule_id"], item["status"]) for item in matches]
    return matches[0]


def reworded(finding):
    return {**finding, "reason": "다른 문구로 바꾼 사유"}


MARKETING = ["[선택] 광고성 정보 수신 동의", "목적: 신상품 광고성 정보 문자 발송", "항목: 휴대전화번호", "보유 및 이용기간: 동의 철회 시까지",
             "동의를 거부할 권리가 있으며, 거부하실 경우 광고성 정보를 받으실 수 없습니다."]


def test_reason_code_default_pass():
    """규칙 기본 판정(확인필요)은 pass_default 코드 — 사유 문구를 바꿔도 기본 확인필요다."""
    view, findings = findings_of(MARKETING)
    item = one(findings, "C5-08", view)
    assert item["status"] == "needs_review" and "pass_default" in item["reason_codes"]
    assert accuracy.is_default_review(reworded(item))


def test_reason_code_manual():
    view, findings = findings_of(MARKETING)
    item = one(findings, "C5-06")
    assert item["reason_codes"] == ["manual"] and accuracy.is_default_review(reworded(item))


def test_reason_code_c5_05_missing_and_complex():
    view, findings = findings_of(MARKETING)
    missing = one(findings, "C5-05", view)
    assert "unsubscribe_missing" in missing["reason_codes"] and accuracy.is_default_review(reworded(missing))
    view, findings = findings_of([*MARKETING, "수신거부는 로그인 후 [설정]에서 하실 수 있습니다."])
    complex_ = one(findings, "C5-05", view)
    assert complex_["status"] == "needs_review" and not accuracy.is_default_review(reworded(complex_))


def test_reason_code_specific_review_is_not_default():
    """구체적 지적이 있는 확인필요(대상 불분명 불이익)는 기본 확인필요가 아니다."""
    view, findings = findings_of(["[선택] 마케팅 정보 수신 동의", "목적: 신상품 할인 소식 안내", "항목: 휴대전화번호", "보유 및 이용기간: 동의 철회 시까지",
                                  "동의를 거부할 권리가 있으며, 거부하실 경우 서비스 이용이 제한될 수 있습니다."])
    item = one(findings, "CMN-02-02", view)
    assert item["status"] == "needs_review" and "refusal_vague" in item["reason_codes"] and not accuracy.is_default_review(reworded(item))


def test_reason_code_notice_conversion():
    """CMN-01-01 안내문 전환 대상은 notice_conversion 코드 — 양호 HTML 이 A형 문서를 제안하는 근거."""
    view, findings = findings_of(["[필수] 개인정보 수집·이용 동의", "목적: 회원 식별 및 회원제 서비스 제공", "항목: 이름, 휴대전화번호", "보유 및 이용기간: 회원 탈퇴 시까지"])
    item = one(findings, "CMN-01-01", view)
    assert item["status"] == "deficient" and "notice_conversion" in item["reason_codes"]
    assert rule_engine.suggests_notice_document(reworded(item))
    assert not rule_engine.suggests_notice_document({**item, "reason_codes": ["pass_default"]})


def test_reason_code_terms_block():
    """이용약관 블록 제외는 skip_code 'terms' — 사유 문구와 무관하게 표시한다."""
    view = make_block(["[필수] 서비스 이용약관 동의", "제1조(목적) 이 약관은 회사가 제공하는 서비스의 이용 조건을 정합니다."], checked=False)
    assert view.skip_code == "terms"
