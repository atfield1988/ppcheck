"""앞뒤 낱말이 붙어 민감정보 낱말로 읽히는 것(유형 ID SENSITIVE-GLUED, 2026-12-26 사용자 지시 시범 적용 A-3).

원리: 민감정보 낱말은 그 낱말로 쓰였을 때만 센다. '제휴사 상품'의 '사상', '할인 종료'의 '인종', '여성 생활용품'의 '성생활'처럼 두 낱말의 끝과 처음이
이어진 것은 띄어 썼든 붙여 읽혔든 줄이나 칸이 갈렸든 민감정보가 아니다. '사상 최대 할인'은 다른 뜻의 낱말이다.
반례: 실제 항목('사상·신념', '인종', '중대질병')은 계속 민감정보다. 줄이나 칸이 갈린 항목('여권번' / '호')도 같다.
"""
from __future__ import annotations

import pytest

from app.services import rule_engine
from app.services.case_router import privacy_matters
from app.services.textnorm import compact
from pilot_screens import analyse, draw, units
from table_screens import consent_table
from test_rule_and_html import make_block

GLUED = {
    "사상": ["제휴사 상품 안내", "당사 상품 소개", "입점사 상담 예약", "행사 상품 증정", "협력사 상호", "역사상 최대 할인", "사상 최대 할인", "기사 상단 배너", "조사 상세 내용"],
    "인종": ["할인 종료 안내", "법인 종류", "승인 종료일", "본인 종합 정보"],
    "질병": ["품질 병행 관리", "물질 병합"],
    "지문정보": ["공지문 정보 확인", "고지문 정보"],
    "성생활": ["여성 생활용품 추천", "남성 생활 잡화", "감성 생활 소품"],
    "그 밖": ["분홍 채색 도구", "참여권 번호", "보유 전 정보", "공유 전 정보", "감성적 지향", "부정당 가입 방지"],
}
WORDS = [word for words in GLUED.values() for word in words]
REAL = ["사상·신념", "사상, 신념, 노동조합 가입 여부", "개인의 사상과 신념", "정치적 사상", "인종 및 민족", "사상", "인종", "종교, 인종", "질병 기록", "중대질병", "유전정보", "홍채", "지문정보", "성생활", "성적 지향", "여권번호", "정당 가입 여부", "병력"]


@pytest.mark.parametrize("word", WORDS)
def test_SENSITIVE_GLUED_everyday_words_are_not_sensitive(word):
    for text in (word, word.replace(" ", ""), f"{word} 및 배송 알림"):
        assert "sensitive" not in privacy_matters(compact(text)), text


@pytest.mark.parametrize("word", REAL)
def test_SENSITIVE_GLUED_real_items_stay_sensitive(word):
    for text in (word, f"이름, {word}", f"수집 항목: {word}", f"{word} 등 민감한 정보"):
        assert "sensitive" in privacy_matters(compact(text)), text


SPLIT = {
    "space": ["수집 목적: 할인 소식과 제휴사 상품 안내", "수집 항목: 이름, 이메일"],
    "line": ["수집 목적: 새 소식과 제휴사", "상품 안내", "수집 항목: 이름, 이메일"],
    "syllable": ["수집 목적: 새 소식과 당사 상", "품 안내", "수집 항목: 이름, 이메일"],
    "next_label": ["수집 목적: 이벤트 할인", "종료 알림", "수집 항목: 이름, 이메일"],
}


@pytest.mark.parametrize("name", sorted(SPLIT))
def test_SENSITIVE_GLUED_split_lines_do_not_make_a_sensitive_consent(name):
    view = make_block(["[선택] 도서관 소식 정보 수집·이용 동의", *SPLIT[name], "보유 기간: 동의 철회 시까지", "동의를 거부할 권리가 있으며, 거부하시면 소식을 받으실 수 없습니다."], checked=False)
    assert "sensitive" not in view.areas and not {"C-2", "B-1"} & set(view.case_ids), view.areas
    assert not rule_engine._special_items(view)


def test_SENSITIVE_GLUED_table_cell_split(tmp_path, monkeypatch):
    s = consent_table("[선택] 도서관 소식 수집·이용 동의", [40, 260, 480, 760], [["수집 목적", "수집 항목", "보유 기간"], ["새 소식과 제휴사\n상품 안내", "이름, 이메일", "동의 철회 시까지"]],
                      after=["동의를 거부할 권리가 있으며, 거부하시면 소식을 받으실 수 없습니다."])
    view, = units(analyse(s, tmp_path, monkeypatch))
    assert "sensitive" not in view.areas, view.areas


@pytest.mark.parametrize("lines", [["수집 항목: 이름, 사상", "신념, 노동조합 가입 여부"], ["수집 항목: 이름, 여권번", "호"], ["수집 항목", "인종"]], ids=["list", "word", "alone"])
def test_SENSITIVE_GLUED_real_items_on_split_lines(lines):
    view = make_block(["[선택] 연구 참여 정보 수집·이용 동의", "수집 목적: 연구 대상 분류", *lines, "보유 기간: 연구 종료일로부터 1년", "동의를 거부할 권리가 있으며, 거부하셔도 불이익이 없습니다."], checked=False)
    assert rule_engine._special_items(view), [region["text"] for region in view.texts]
