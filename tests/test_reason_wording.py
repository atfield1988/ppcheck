"""보고서 사유 문장: 결론 한 번, 해당하는 경우 하나, 권고 문장(실사용 점검 의견 18·20·21, 2026-11-27 사용자 승인). OCR 없음.

원리(유형 ID):
- REASON-ONE-GRADE(의견 18): 사유의 결론(등급)은 한 번만 쓴다. C5-02 에서 '광고' 표시가 없지만 위반으로 단정하지 못해 미흡이 되는 두 경우를
  사유로 구분한다 — ① 목록 항목이라 상세가 다른 화면(이 캡처로 확인 불가) ② 같은 화면의 다른 항목에 '광고'가 있음. '위반입니다'로 시작해
  '미흡으로 둡니다'로 끝나는 문장(등급 두 개)을 쓰지 않는다.
- REASON-ONE-CASE(의견 20): 제3자 제공 CMN-05-01 미흡 사유는 실제로 해당하는 경우 하나만 적는다 — 동의 간주 문구 / 동작 버튼만 있음 /
  제목이 '안내'라 안내로만 처리. 세 경우를 한 문장에 나열('안내·버튼 누름·동의 간주')하지 않는다.
- REASON-ADVICE(의견 21): 미흡·위반 사유는 무엇을 고치면 되는지 권고 문장을 담는다. rule_checks 의 미흡·위반 사유 문구 전부(설정 순회)와
  코드에서 만드는 사유(B2-01 라벨, 별도 동의 묶음, 필수 고지사항 누락, 중요 내용 강조 없음)를 합성 화면으로 본다.

합성 블록 문구는 실사용 캡처(신세계디에프 3화면) 문구와 겹치지 않게 지었다.
"""
from __future__ import annotations

import re

import pytest

from app import config
from test_r2c import CONSENT, _eval
from test_structure_units import TP_BODY, run, status

ADVICE = re.compile(r"권고|[해아어]야 합니다|필요합니다")
GRADES = ("위반", "미흡", "확인필요", "확인이 필요", "적합")


def _reason(findings, rule_id, view):
    rows = [f for f in findings if f["rule_id"] == rule_id and f["consent_block_id"] == view.id]
    assert len(rows) == 1, rows
    return rows[0]["reason"]


def _grade_count(text: str) -> int:
    return sum(text.count(word) for word in GRADES)


# ---- REASON-ONE-GRADE (의견 18) --------------------------------------------------------------------------

LIST_ITEMS = ["[선택] 이벤트 소식 받기 동의 >", "[선택] 혜택 알림 수신 동의 보기", "[선택] 마케팅 정보 문자 수신 동의 >"]


@pytest.mark.parametrize("title", LIST_ITEMS)
def test_REASON_ONE_GRADE_list_item_says_unseen_detail_once(title):
    views, findings = _eval(([title], CONSENT))
    assert status(findings, "C5-02", views[0]) == "deficient"
    reason = _reason(findings, "C5-02", views[0])
    assert "위반" not in reason and reason.count("미흡") == 1, reason
    assert "다른 화면" in reason or "별도 화면" in reason
    assert "다른 항목" not in reason  # 같은 화면 다른 항목의 '광고' 때문이 아니다


OTHER_BLOCK = [
    (["[선택] 혜택 알림 수신 동의", "목적: 기획전 안내", "항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"], ["안내 사항", "위 알림은 광고성 정보에 해당합니다."]),
    (["[선택] 쇼핑 소식 받기 동의", "· 목적 : 신상품 소개", "· 항목 : 이메일", "· 기간 : 회원 탈퇴 시까지"], ["참고", "쇼핑 소식은 (광고) 표시와 함께 발송됩니다."]),
    (["[선택] 이벤트 정보 수신 동의", "이벤트 정보를 문자로 보내 드립니다.", "보유 기간: 동의 철회 시까지"], ["유의 사항", "이벤트 정보 메시지는 광고 메시지입니다."]),
]


@pytest.mark.parametrize("consent,other", OTHER_BLOCK)
def test_REASON_ONE_GRADE_ad_on_other_block_says_so_once(consent, other):
    views, findings = _eval((consent, CONSENT), (other, {}))
    assert status(findings, "C5-02", views[0]) == "deficient"
    reason = _reason(findings, "C5-02", views[0])
    assert "위반" not in reason and reason.count("미흡") == 1, reason
    assert "다른 항목" in reason
    assert "다른 화면" not in reason and "별도 화면" not in reason


# ---- REASON-ONE-CASE (의견 20) ---------------------------------------------------------------------------

LISTED = "안내·버튼 누름·동의 간주"

DEEMED = ["신청 버튼을 누르시면 제공에 동의한 것으로 봅니다.", "다음 단계로 진행하면 위 제공에 동의한 것으로 간주합니다.", "등록 시 제3자 제공에 동의한 것으로 간주됩니다."]


@pytest.mark.parametrize("line", DEEMED)
def test_REASON_ONE_CASE_deemed_consent(line):
    views, findings = run([["[필수] 협력 숙소 정보 제공 동의", *TP_BODY, line]])
    assert status(findings, "CMN-05-01", views[0]) == "deficient"
    reason = _reason(findings, "CMN-05-01", views[0])
    assert LISTED not in reason and "간주" in reason and "버튼(" not in reason and "'안내'" not in reason, reason


BUTTONS = ["예약 신청", "가입하기", "등록"]


@pytest.mark.parametrize("button", BUTTONS)
def test_REASON_ONE_CASE_action_button_only(button):
    views, findings = run([["[필수] 협력 숙소 정보 제공 동의", *TP_BODY, [(button, 300.0)]]])
    assert status(findings, "CMN-05-01", views[0]) == "deficient"
    reason = _reason(findings, "CMN-05-01", views[0])
    assert LISTED not in reason and f"'{button}'" in reason and "간주" not in reason, reason


NOTICE_TITLES = ["[필수] 협력 숙소 정보 제공 안내", "숙박 예약 정보 제3자 제공 안내", "제휴 렌터카 정보 제공 안내(필수)"]


@pytest.mark.parametrize("title", NOTICE_TITLES)
def test_REASON_ONE_CASE_notice_only(title):
    views, findings = run([[title, *TP_BODY]])
    assert status(findings, "CMN-05-01", views[0]) == "deficient"
    reason = _reason(findings, "CMN-05-01", views[0])
    assert LISTED not in reason and "'안내'" in reason and "간주" not in reason and "버튼(" not in reason, reason


# ---- REASON-ADVICE (의견 21) -----------------------------------------------------------------------------

# 코드가 상태를 정하는 하위 사유(해당없음·적합·확인필요로 나가는 것)와 앞 사유에 덧붙는 예시 조각은 보지 않는다.
NOT_ISSUE_KEYS = {"negated", "email_only", "none_reason", "dedicated_reason", "unseen_reason", "pass_reason", "missing_reason", "complex_reason", "examples"}


def _reasons(node, status=None, path=""):
    if isinstance(node, dict):
        status = node.get("status", status)
        for key, value in node.items():
            if key in NOT_ISSUE_KEYS:
                continue
            if key in ("reason", "type_only_reason") and isinstance(value, str):
                yield path, status, value
            elif key == "reasons" and isinstance(value, dict):
                for name, text in value.items():
                    if isinstance(text, str) and name not in NOT_ISSUE_KEYS:
                        yield f"{path}/reasons.{name}", name if name in ("violation", "deficient") else status, text
            else:
                yield from _reasons(value, status, f"{path}/{key}")
    elif isinstance(node, list):
        for index, item in enumerate(node):
            yield from _reasons(item, status, f"{path}[{index}]")


def test_REASON_ADVICE_every_configured_deficient_or_violation_reason_has_advice():
    missing = [f"{rule}{path}: {text}" for rule, cfg in sorted(config.patterns()["rule_checks"].items())
               for path, status_, text in _reasons(cfg) if status_ in ("deficient", "violation") and not ADVICE.search(text)]
    assert not missing, "\n".join(missing)


B2_LABELS = ["보유 기간: 제공일로부터 1년", "보유·이용기간: 제공일로부터 1년", "이용 기간: 제공일로부터 1년"]


@pytest.mark.parametrize("line", B2_LABELS)
def test_REASON_ADVICE_recipient_retention_label(line):
    body = ["제공받는 자: 주식회사 푸른숲캠핑(031-222-3333)", "제공 목적: 캠핑장 예약 확인", "제공 항목: 이름, 휴대전화번호", line,
            "동의를 거부할 수 있으며, 거부 시 캠핑장 예약이 제한됩니다."]
    views, findings = run([["[필수] 캠핑장 예약 정보 제3자 제공 동의", *body, "□"]])
    reason = _reason(findings, "B2-01", views[0])
    assert "제공받는 자의 보유·이용 기간" in reason and "권고" in reason, reason


BUNDLED = ["[선택] 개인정보 수집·이용 및 제3자 제공 동의", "[선택] 쇼핑 정보 수집·이용 및 국외 이전 동의", "[선택] 제3자 제공 및 마케팅 정보 수신 동의"]


@pytest.mark.parametrize("title", BUNDLED)
def test_REASON_ADVICE_bundled_consent(title):
    views, findings = _eval(([title, "목적: 서비스 안내", "항목: 이름", "보유 기간: 동의 철회 시까지"], CONSENT))
    rows = [f for f in findings if f["rule_id"] == "CMN-05-03" and f["consent_block_id"] == views[0].id and f["status"] == "deficient"]
    assert rows and "권고" in rows[0]["reason"], rows


MISSING_SLOTS = [
    ["[필수] 행사 참가 정보 수집·이용 동의", "수집 목적: 행사 참가 접수", "수집 항목: 이름, 소속", "□"],
    ["[필수] 시설 대관 신청 정보 수집 동의", "· 수집 항목 : 단체명, 대표자 연락처", "□"],
    ["[필수] 강연 신청 개인정보 수집 동의", "강연 신청 확인을 위해 연락처를 수집합니다.", "보유 기간: 강연 종료 후 1개월", "□"],
]


@pytest.mark.parametrize("lines", MISSING_SLOTS)
def test_REASON_ADVICE_missing_required_notice(lines):
    views, findings = run([lines])
    rows = [f for f in findings if f["consent_block_id"] == views[0].id and f["status"] in ("deficient", "violation") and "찾지 못했습니다" in f["reason"]]
    assert rows, [(f["rule_id"], f["status"], f["reason"]) for f in findings if f["consent_block_id"] == views[0].id]
    assert all(ADVICE.search(row["reason"]) for row in rows), [row["reason"] for row in rows]


def test_REASON_ADVICE_unemphasized_important_content():
    views, findings = _eval((["[선택] 공방 체험 신청 정보 수집 동의", "목적: 체험 일정 안내", "항목: 이름, 연락처", "보유 기간: 체험 종료일로부터 3개월",
                              "동의를 거부할 권리가 있으며, 거부 시 체험 일정 안내를 받을 수 없습니다."], CONSENT))
    reason = _reason(findings, "CMN-04-01", views[0])
    assert "강조" in reason and "권고" in reason, reason
