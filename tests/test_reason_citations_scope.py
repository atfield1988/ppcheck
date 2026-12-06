"""사유의 조문 인용을 문서 유형(A형 안내문 / 안내문 전환 대상 / B·C형 동의)에 맞춘다(실사용 점검 2차 의견 20 후속, 2026-12-02 사용자 결정,
privacy-lawyer 현행 조문 대조). 판정은 그대로이고 사유 끝의 근거만 바뀐다. OCR 없음.

원리(유형 ID REASON-CITE-SCOPE):
- 시행령 제17조제3항(중요한 내용)은 법 제22조제2항(동의를 서면으로 받을 때)에 딸린 조항이라 A형 안내문과 안내문 전환 대상 블록의 보유기간 사유에는
  인용하지 않는다(2026-11-19 '안내문에는 강조 의무 없음'과 같은 논리). B·C형 동의 블록은 그대로 인용한다(반례).
  - 기간만·포괄 기간: "점검 기준(권고) — 법 제22조제3항은 항목과 처리의 법적 근거만 요구하며, 보유 기간은 개인정보 처리방침 기재 사항(법 제30조제1항제2호)"
  - 법령 보존(법률명·기간·기산점 누락): "점검 기준(표준 개인정보 보호지침 제11조제2항 취지)", 안내문 전환 대상이면 법 제21조제1항 단서·제3항을 함께.
    법적 의무처럼 '적어야 합니다'로 쓰지 않고 권고로 쓴다.
- CMN-02-02 '이용 불가'와 '나중에 입력 가능'의 상충: 수집·이용 "법 제15조제2항제4호·시행령 제17조제1항제2호 취지",
  제3자 제공 "법 제17조제2항제5호·시행령 제17조제1항제2호 취지".
- CMN-04-01 과잉 강조: "「개인정보 처리 방법에 관한 고시」 제4조·시행령 제17조제3항 취지".
- CMN-02-02 국외 이전 블록의 거부권 누락: "법 제28조의8제2항제5호".

합성 문구는 실사용 캡처 문구와 겹치지 않게 지었다(요가·도서관 강좌).
"""
from __future__ import annotations

import pytest

from app.services import report, rule_engine
from test_rule_and_html import make_block
from test_structure_units import run

CHECK = [("□", 40.0), ("위 내용에 동의합니다", 80.0)]
NOTICE_HEAD = ["[안내] 도서 대출 회원 정보 처리 안내", "처리 항목: 이름, 연락처", "처리 근거: 도서 대출 계약 이행(개인정보 보호법 제15조제1항제4호)"]
CONVERT_HEAD = ["[필수] 요가 수강 회원 가입 정보 수집·이용 동의", "수집 목적: 회원 가입 의사 확인 및 회원 관리", "수집 항목: 이름, 이메일"]
SURVEY_HEAD = ["[필수] 요가 수업 만족도 조사 정보 수집·이용 동의", "수집 목적: 수업 만족도 조사 및 통계 작성", "수집 항목: 이름, 휴대전화번호"]
REVIEW_HEAD = ["[선택] 요가 수강 후기 정보 수집·이용 동의", "수집 목적: 수강 후기 게시", "수집 항목: 이름, 후기"]
REFUSAL = "동의를 거부할 수 있으며 거부 시 해당 기능 이용이 제한됩니다."

NOTICE_BASIS = "법 제30조제1항제2호"
GUIDE_BASIS = "표준 개인정보 보호지침 제11조제2항 취지"
STORAGE_BASIS = "법 제21조제1항 단서·제3항"
CONSENT_BASIS = "시행령 제17조제3항"

# (블록 행, 들어가야 할 조문, 들어가면 안 되는 조문)
RETENTION = {
    "A_period_only": ([*NOTICE_HEAD, "보유 기간: 2년"], [NOTICE_BASIS, "점검 기준(권고)"], [CONSENT_BASIS]),
    "A_law_without_start": ([*NOTICE_HEAD, "보유 기간: 전자상거래법에 따라 5년 보관"], [GUIDE_BASIS], [CONSENT_BASIS]),
    "A_law_missing": ([*NOTICE_HEAD, "보유 기간: 관계 법령에 따른 보존기간"], [GUIDE_BASIS], [CONSENT_BASIS, "적어야 합니다"]),
    # A_vague(포괄 보유기간)는 2026-12-06 결정(외부 감사 S2-10)으로 미흡 → 확인필요가 되어 아래 별도 테스트로 옮김
    "convert_period_only": ([*CONVERT_HEAD, "보유 기간: 3년", CHECK], [NOTICE_BASIS], [CONSENT_BASIS, STORAGE_BASIS]),
    "convert_law_without_start": ([*CONVERT_HEAD, "보유 기간: 전자상거래법에 따라 5년 보관", CHECK], [GUIDE_BASIS, STORAGE_BASIS], [CONSENT_BASIS]),
    "convert_law_missing": ([*CONVERT_HEAD, "보유 기간: 관계 법령에 따른 보존기간", CHECK], [GUIDE_BASIS, STORAGE_BASIS], [CONSENT_BASIS, "적어야 합니다"]),
    # 반례: B·C형 동의 블록은 시행령 제17조제3항을 그대로 인용한다
    "B_law_missing": ([*SURVEY_HEAD, "보유 기간: 관계 법령에 따른 보존기간", REFUSAL, CHECK], [CONSENT_BASIS], [NOTICE_BASIS, STORAGE_BASIS]),
    "C_law_without_start": ([*REVIEW_HEAD, "보유 기간: 전자상거래법에 따라 5년 보관", REFUSAL, CHECK], [CONSENT_BASIS], [NOTICE_BASIS, STORAGE_BASIS]),
    "C_period_only": ([*REVIEW_HEAD, "보유 기간: 4년", REFUSAL, CHECK], [CONSENT_BASIS], [NOTICE_BASIS]),
}


def _rows(findings, view, rule_id, status=("deficient", "violation")):
    return [f for f in findings if f["rule_id"] == rule_id and f["consent_block_id"] == view.id and f["status"] in status]


@pytest.mark.parametrize("case", sorted(RETENTION))
def test_REASON_CITE_SCOPE_retention_by_document_type(case):
    lines, present, absent = RETENTION[case]
    views, findings = run([lines])
    if case.startswith("convert"):
        assert _rows(findings, views[0], "CMN-01-01"), "안내문 전환 대상이어야 함"
    rows = _rows(findings, views[0], "CMN-03-01")
    assert rows, [(f["rule_id"], f["status"], f["reason"]) for f in findings if f["consent_block_id"] == views[0].id]
    reason = " ".join(f["reason"] for f in rows)
    for text in present:
        assert text in reason, reason
    for text in absent:
        assert text not in reason, reason
    basis = " ".join(report.judgment_basis(f) for f in rows)
    assert CONSENT_BASIS not in basis if CONSENT_BASIS in absent else CONSENT_BASIS in basis, basis


def test_REASON_CITE_SCOPE_A_vague_is_needs_review_without_consent_basis():
    """기대값 변경(2026-12-06 결정, 외부 감사 S2-10): A형 포괄 보유기간은 확인필요(권고), 근거 '검수 기준(파기 시점 특정)'. 시행령 제17조제3항은 그대로 인용하지 않는다."""
    views, findings = run([[*NOTICE_HEAD, "보유 기간: 회사가 정한 기간"]])
    rows = _rows(findings, views[0], "CMN-03-01", status=("needs_review",))
    assert rows and "검수 기준(파기 시점 특정)" in rows[0]["reason"] and CONSENT_BASIS not in rows[0]["reason"], [(f["rule_id"], f["status"], f["reason"]) for f in findings if f["consent_block_id"] == views[0].id]


CONFLICT = {
    "B_collect": ([*SURVEY_HEAD, "보유 기간: 조사 종료일로부터 6개월", "동의를 거부할 수 있으나 동의하지 않으면 수강 신청 서비스 이용이 불가합니다.",
                   "휴대전화번호는 가입 이후 마이페이지에서 입력할 수 있습니다.", CHECK], "법 제15조제2항제4호·시행령 제17조제1항제2호 취지"),
    "C_collect": ([*REVIEW_HEAD, "보유 기간: 게시일로부터 1년", "동의를 거부할 수 있으나 동의하지 않으면 후기 게시판 이용이 불가합니다.",
                   "후기는 나중에 입력하실 수 있습니다.", CHECK], "법 제15조제2항제4호·시행령 제17조제1항제2호 취지"),
    "C_provide": (["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 푸른숲요가 주식회사", "제공 목적: 제휴 요가원 수강권 발송", "제공 항목: 이름, 휴대전화번호",
                   "제공받는 자의 보유 및 이용 기간: 발송 완료 후 3개월", "동의를 거부할 수 있으나 동의하지 않으면 제휴 수강권 이용이 불가합니다.",
                   "휴대전화번호는 추후 마이페이지에서 입력할 수 있습니다.", CHECK], "법 제17조제2항제5호·시행령 제17조제1항제2호 취지"),
}


@pytest.mark.parametrize("case", sorted(CONFLICT))
def test_REASON_CITE_SCOPE_refusal_conflict(case):
    lines, cite = CONFLICT[case]
    views, findings = run([lines])
    rows = [f for f in _rows(findings, views[0], "CMN-02-02") if "상충" in f["reason"]]
    assert len(rows) == 1, [(f["rule_id"], f["status"], f["reason"]) for f in findings if f["consent_block_id"] == views[0].id]
    assert f"(근거: {cite})" in rows[0]["reason"], rows[0]["reason"]
    assert "시행령 제17조제1항제2호" in report.judgment_basis(rows[0])


OVER = {
    "B_purpose": (["[필수] 요가 수업 만족도 조사 정보 수집·이용 동의", "수집 목적: 수업 만족도 조사 및 통계 작성", "수집 항목: 이름, 휴대전화번호",
                   "보유 및 이용 기간: 조사 종료일로부터 6개월", REFUSAL], {1: {"is_emphasized": True}, 3: {"is_emphasized": True}}),
    "C_items": (["[선택] 요가 수강 후기 정보 수집·이용 동의", "수집 목적: 수강 후기 게시", "수집 항목: 이름, 후기 사진",
                 "보유 및 이용 기간: 게시일로부터 1년", REFUSAL], {2: {"is_emphasized": True}, 3: {"is_emphasized": True}}),
    "C_both": (["[선택] 도서관 독서 모임 정보 수집·이용 동의", "수집 목적: 독서 모임 일정 안내", "수집 항목: 이름, 이메일",
                "보유 및 이용 기간: 모임 종료일로부터 3개월", REFUSAL], {1: {"is_emphasized": True}, 2: {"is_emphasized": True}, 3: {"is_emphasized": True}}),
}


@pytest.mark.parametrize("case", sorted(OVER))
def test_REASON_CITE_SCOPE_over_emphasis(case):
    lines, features = OVER[case]
    block = make_block(lines, checked=False, features=features)
    rows = [f for f in rule_engine.evaluate([block]) if f["rule_id"] == "CMN-04-01" and "강조 대상이 아닌" in f["reason"]]
    assert len(rows) == 1 and rows[0]["status"] == "deficient", rows
    assert "강조 표시되어 있습니다" in rows[0]["reason"] and rows[0]["reason"].endswith("(근거: 「개인정보 처리 방법에 관한 고시」 제4조·시행령 제17조제3항 취지)"), rows[0]["reason"]


@pytest.mark.parametrize("kind", ["B", "C"])
def test_REASON_CITE_SCOPE_overseas_refusal_missing(kind):
    tag = "[필수]" if kind == "B" else "[선택]"
    lines = [f"{tag} 개인정보 국외 이전 동의", "이전받는 자: Bluegrove Cloud Pte. Ltd. (privacy@bluegrove.example)", "이전되는 국가, 시기 및 방법: 싱가포르, 가입 시 네트워크 전송",
             "이전 항목: 이름, 이메일", "이전 목적 및 보유·이용 기간: 수업 영상 보관, 이전일로부터 1년", CHECK]
    views, findings = run([lines])
    assert "overseas" in views[0].areas, views[0].areas
    rows = [f for f in _rows(findings, views[0], "CMN-02-02") if "상충" not in f["reason"]]
    assert rows, [(f["rule_id"], f["status"], f["reason"]) for f in findings if f["consent_block_id"] == views[0].id]
    assert all(f["reason"].endswith("(근거: 법 제28조의8제2항제5호)") for f in rows), [f["reason"] for f in rows]
