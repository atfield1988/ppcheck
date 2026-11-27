"""안내문 전환 대상 블록의 CMN-04-01 해당없음 사유가 실제 강조 여부를 따른다(실사용 점검 의견 3, 2026-11-27 사용자 승인).

원리(유형 ID):
- NOTICE-EMPH-MET: 안내문 전환 대상(CMN-01-01 미흡) 블록은 강조를 점검하지 않는다(해당없음, 2026-11-19 결정). 그 사유는 계측 결과를 보고
  쓴다 — 중요한 내용(보유기간 등)이 모두 강조돼 있으면 "동의를 유지해도 강조는 충족", 하나라도 강조되지 않았으면 지금처럼
  "동의를 유지한다면 강조 필요". 판정(해당없음)은 바꾸지 않는다. 강조 여부는 값으로 본다(2026-11-24 결정 5).

합성 블록 문구는 실사용 캡처(카카오 회원가입) 문구와 겹치지 않게 지었다(OCR 없음).
"""
from __future__ import annotations

import pytest

from app.services import pipeline
from test_structure_units import screen

MET = "동의를 유지해도"
NEED = "동의를 유지한다면 강조 필요"


def _run(blocks, emphasized: dict[str, dict]):
    """emphasized: 영역 글자 → visual_features 덮어쓰기."""
    regions, defs, height = screen(blocks)
    for region in regions:
        if region["kind"] == "text" and region["text"] in emphasized:
            region["visual_features"] = {**region["visual_features"], **emphasized[region["text"]]}
    views, _, findings = pipeline.assess(regions, defs, [], {"document_type": "auto"}, height)
    view = views[0]
    row = next(f for f in findings if f["rule_id"] == "CMN-04-01" and f["consent_block_id"] == view.id)
    basis = next(f for f in findings if f["rule_id"] == "CMN-01-01" and f["consent_block_id"] == view.id)
    assert basis["status"] == "deficient"  # 안내문 전환 대상
    return row


BOLD = {"is_emphasized": True, "is_bold": True}
UNDERLINE = {"is_emphasized": True, "has_underline": True}
COLOR = {"is_emphasized": True, "color_highlight": True}

VARIANTS = {
    # 표 칸: 값 셀이 굵은 글씨
    "table_bold": (["[필수] 회원 정보 수집·이용 동의", [("목적", 80.0), ("회원 식별 및 회원제 서비스 제공", 320.0)], [("항목", 80.0), ("아이디, 이메일", 320.0)],
                    [("보유 기간", 80.0), ("회원 탈퇴 후 7일 이내 파기", 320.0)], "□"], {"회원 탈퇴 후 7일 이내 파기": BOLD}),
    # '라벨: 값' 한 줄: 값 부분이 밑줄
    "label_value_underline": (["[필수] 주문 정보 수집 동의", "이용 목적: 주문 상품 배송 처리", "항목: 수령인 연락처", "보유기간: 배송 완료일로부터 3개월", "□"],
                              {"보유기간: 배송 완료일로부터 3개월": {**UNDERLINE, "value_emphasized": True}}),
    # 글머리 기호 '라벨 : 값': 값 부분이 색 강조
    "bullet_color": (["[필수] 상담 개인정보 수집 동의", "· 목적 : 상담 문의 접수 및 답변 회신", "· 항목 : 휴대전화번호", "· 보유·이용 기간 : 상담 종료 후 1개월", "□"],
                     {"· 보유·이용 기간 : 상담 종료 후 1개월": {**COLOR, "value_emphasized": True}}),
}


@pytest.mark.parametrize("variant", sorted(VARIANTS))
def test_NOTICE_EMPH_MET_reason_says_emphasis_met(variant):
    blocks, emphasized = VARIANTS[variant]
    row = _run([blocks], emphasized)
    assert row["status"] == "not_applicable"
    assert MET in row["reason"] and NEED not in row["reason"], row["reason"]
    assert "보유" in row["reason"]  # 충족한 중요한 내용을 밝힌다


def test_NOTICE_EMPH_MET_plain_keeps_current_reason():
    blocks, _ = VARIANTS["table_bold"]
    row = _run([blocks], {})
    assert row["status"] == "not_applicable"
    assert NEED in row["reason"] and MET not in row["reason"]


def test_NOTICE_EMPH_MET_label_only_bold_is_not_met():
    # 라벨만 굵고 값은 보통이면 강조 없음(결정 5)
    blocks, _ = VARIANTS["label_value_underline"]
    row = _run([blocks], {"보유기간: 배송 완료일로부터 3개월": {**BOLD, "value_emphasized": False}})
    assert NEED in row["reason"] and MET not in row["reason"]


def test_NOTICE_EMPH_MET_identifier_path_reports_other_content():
    # 고유식별정보 항목(따로 점검)과 그 밖의 중요한 내용(보유기간)이 모두 강조 → 적합 + "동의를 유지해도 … 충족"
    blocks = ["[필수] 고유식별정보 수집·이용 동의", "수집 목적: 관계법령상 의무 준수", "수집 항목: 운전면허번호", "보유 기간: 처리 완료일로부터 6개월", "□"]
    regions, defs, height = screen([blocks])
    for region in regions:
        if region["kind"] == "text" and region["text"] in blocks[2:4]:
            region["visual_features"] = {**region["visual_features"], **BOLD, "value_emphasized": True}
    views, _, findings = pipeline.assess(regions, defs, [], {"document_type": "auto"}, height)
    row = next(f for f in findings if f["rule_id"] == "CMN-04-01" and f["consent_block_id"] == views[0].id)
    assert row["status"] == "conforming"
    assert MET in row["reason"] and "보유" in row["reason"], row["reason"]
