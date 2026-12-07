"""외부 감사 C' 묶음 중 엔진·패턴 항목(처리안 04 10절 8단계; 2026-12-07 사용자 결정 ③④⑤와 처리안). OCR 없음.
문구는 감사 재현 입력·실제 캡처 문구와 겹치지 않게 지었다.

원리(유형 ID):
- UNSUB-QA0404(N3): C5-05 복잡 절차 사유는 8차 안내서 Q&A 04-04(인쇄 83쪽 — 앱 푸시도 수신거부에 로그인을 요구해서는 안 됨)를 인용한다.
  계정·연락처를 적어 신청하는 것은 복잡 절차(로그인·본인인증)가 아니다.
- UNSUB-COST(CS-F03, 사용자 결정 ④): 수신거부·철회 비용을 수신자가 부담하는 표기('발신자 부담', '통화료 고객 부담', '유료')는 C5-05 미흡
  (정보통신망법 제50조제6항). '무료'·'수신자 부담 없음'은 반례로 적합.
- OVERSEAS-VAGUE(CS-F06·AB-F06, 사용자 결정 ⑤): 국외 이전의 이전받는 자·이전 국가가 포괄적이면('해외 제휴사 등', '미국 등', '해외') 미흡,
  링크·목록 안내면 확인필요 — C3-02 배치 4 Q6 기준과 같은 표지(vague_recipient·recipient_type_only·recipient_link).
- AD-MEDIA-QUESTIONS(C-4-003): 광고 메시지(SPAM-OUT-02)는 매체별 명시사항(시행령 별표6)을 질의로 남긴다(전자우편: 전송자 정보 4요소·한글/영문 수신거부,
  그 밖의 매체: 끝 부분 수신거부·무료). 새 미흡은 만들지 않는다.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from test_rule_and_html import make_block


def by_rule(lines, checked=...):
    block = make_block(lines, checked) if checked is not ... else make_block(lines)
    findings = rule_engine.evaluate([block])
    return block, {f["rule_id"]: f for f in findings if f["consent_block_id"] in (block.id, None)}


def ad_consent(unsub):
    return ["[선택] 광고성 정보 수신 동의", "신상품 할인 소식을 문자로 보내드립니다.", unsub, "보유 기간: 동의 철회 시까지", "동의를 거부해도 회원가입이 가능합니다."]


# ---- UNSUB-QA0404 (N3) -------------------------------------------------------------------------------------
@pytest.mark.parametrize("unsub", ["수신거부는 로그인 후 마이페이지에서 하실 수 있습니다.", "수신 동의 철회는 본인인증 후 가능합니다.", "아이디와 비밀번호를 입력한 뒤 수신거부를 신청하세요."])
def test_UNSUB_QA0404_complex_cites_qa(unsub):
    _, rules = by_rule(ad_consent(unsub), checked=False)
    assert rules["C5-05"]["status"] == "needs_review" and "Q&A 04-04" in rules["C5-05"]["reason"], rules["C5-05"]["reason"]


@pytest.mark.parametrize("unsub", ["수신거부는 휴대전화번호를 적어 080-123-4567(무료)로 신청하세요.", "이메일 주소를 입력하면 바로 수신거부됩니다(무료).",
                                   "계정 아이디와 연락처를 적어 고객센터 080-222-3333(무료)으로 수신거부를 요청하세요."])
def test_UNSUB_QA0404_account_or_contact_is_not_complex(unsub):
    _, rules = by_rule(ad_consent(unsub), checked=False)
    assert rules["C5-05"]["status"] == "conforming", rules["C5-05"]["reason"]


# ---- UNSUB-COST (CS-F03) -----------------------------------------------------------------------------------
@pytest.mark.parametrize("unsub", ["수신거부: 고객센터 1588-0000(통화료 발신자 부담)", "수신 동의 철회는 고객센터 1600-1234로 하시며 통화료는 고객 부담입니다.",
                                   "수신거부는 유료 정보이용료가 부과되는 ARS(060-700-0000)로 신청하세요."])
def test_UNSUB_COST_recipient_pays_is_deficient(unsub):
    _, rules = by_rule(ad_consent(unsub), checked=False)
    finding = rules["C5-05"]
    assert finding["status"] == "deficient" and "제50조제6항" in finding["reason"], finding["reason"]


@pytest.mark.parametrize("unsub", ["무료 수신거부: 080-555-0000", "수신거부: 고객센터 1588-0000(수신자 부담 없음)", "수신거부는 앱 알림 설정에서 무료로 바로 하실 수 있습니다."])
def test_UNSUB_COST_counterexample_free(unsub):
    _, rules = by_rule(ad_consent(unsub), checked=False)
    assert rules["C5-05"]["status"] == "conforming", rules["C5-05"]["reason"]


# ---- OVERSEAS-VAGUE (CS-F06·AB-F06) ------------------------------------------------------------------------
REFUSAL = "국외 이전을 원하지 않으시면 고객센터로 요청해 주세요. 거부 시 해외 배송을 이용하실 수 없습니다."


def overseas(recipient, country, tag="[선택]"):
    return [f"{tag} 개인정보 국외 이전 동의", "이전 항목: 이름, 주소", f"이전되는 국가: {country}", "이전 일시 및 방법: 주문 시 네트워크 전송",
            f"이전받는 자: {recipient}", "이용 목적: 해외 배송", "보유 및 이용 기간: 배송 완료 후 1개월", REFUSAL]


@pytest.mark.parametrize("recipient, country, rule_id", [
    ("해외 제휴사 등 (cs@example.com)", "미국", "C6-01"),
    ("Example Inc. (privacy@example.com)", "미국 등", "C6-01"),
    ("해외 협력업체 (help@example.com)", "해외", "B3-02"),
], ids=["vague_recipient", "vague_country", "both_mandatory"])
def test_OVERSEAS_VAGUE_is_deficient(recipient, country, rule_id):
    tag = "[필수]" if rule_id == "B3-02" else "[선택]"
    _, rules = by_rule(overseas(recipient, country, tag), checked=False)
    finding = rules[rule_id]
    assert finding["status"] == "deficient" and "포괄" in finding["reason"], finding["reason"]


@pytest.mark.parametrize("recipient", ["해외 제휴사 목록(링크 참조)", "국외 이전받는 자 전체 보기", "https://example.com/partners 에서 확인"])
def test_OVERSEAS_VAGUE_link_is_review(recipient):
    _, rules = by_rule(overseas(recipient, "미국"), checked=False)
    finding = rules["C6-01"]
    assert finding["status"] == "needs_review" and "링크·목록" in finding["reason"] and finding["audit_questions"], (finding["status"], finding["reason"])


def test_OVERSEAS_VAGUE_counterexample_specific():
    _, rules = by_rule(overseas("Example Inc. (privacy@example.com)", "미국"), checked=False)
    assert rules["C6-01"]["status"] == "conforming", rules["C6-01"]["reason"]


# ---- AD-MEDIA-QUESTIONS (C-4-003) --------------------------------------------------------------------------
@pytest.mark.parametrize("lines, word", [
    (["(광고)하늘서점 겨울 할인 소식", "제목: 이번 주 할인 도서 안내", "보낸 사람: news@haneul.example", "수신을 원하지 않으시면 수신거부 링크를 눌러 주세요."], "전자우편"),
    (["(광고)하늘서점", "겨울 독서 주간 할인 행사 안내", "무료수신거부 080-123-4567"], "끝나는 부분"),
    (["(광고) 별빛여행 봄 특가", "앱에서 특가 상품을 확인하세요.", "알림 끄기: 설정 > 알림"], "끝나는 부분"),
], ids=["email", "sms", "push"])
def test_AD_MEDIA_QUESTIONS(lines, word):
    block, rules = by_rule(lines)
    assert block.is_ad_message
    finding = rules["SPAM-OUT-02"]
    assert any("별표6" in q and word in q for q in finding["audit_questions"]), finding["audit_questions"]
