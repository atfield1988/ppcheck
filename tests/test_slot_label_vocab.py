"""슬롯 라벨 어휘 추가(2026-12-13 사용자 결정 E).

원리(SLOT-LABEL-VOCAB): 동의 화면에서 흔히 쓰는 라벨 '수집하는 개인정보'(항목)와 처리방침 서식 제목인 '개인정보의 처리 및 보유기간'(보유기간)도
슬롯 라벨이다. '라벨: 값' 한 줄·라벨 열 표 모두 같다. '개인정보의 처리 목적'처럼 '기간'이 없는 라벨은 보유기간이 아니다(목적).
변형은 원래 캡처 문구('수집하는 개인정보:성별,연령…', '·개인정보의 처리 및 보유기간:개인정보처리방침…')와 겹치지 않게 했다.
"""
from __future__ import annotations

import pytest

from app.services import case_router, slot_detector
from app.services.case_router import BlockView
from test_rule_and_html import make_block

ITEMS = [
    ("수집하는 개인정보: 이름, 이메일 주소", "이름, 이메일 주소"),
    ("▶ 수집되는 개인정보 : 휴대전화번호", "휴대전화번호"),
    ("수집할 개인정보: 생년월일, 성별", "생년월일, 성별"),
]
RETENTION = [
    ("개인정보의 처리 및 보유기간: 회원 탈퇴 시까지", "회원 탈퇴 시까지"),
    ("· 개인정보의 처리 및 보유 기간 : 동의일로부터 1년", "동의일로부터 1년"),
    ("개인정보 처리 및 보유기간: 구매 확정일로부터 3년", "구매 확정일로부터 3년"),
]


def block(line: str, first: bool = False):
    body = ["수집 목적: 맞춤 상품 안내"]
    return make_block(["[선택] 맞춤 상품 정보 수집·이용 동의", *([line] + body if first else body + [line])], checked=False)


def table(label: str, value: str):
    rows = [("[선택] 맞춤 상품 정보 수집·이용 동의", None), ("수집 목적", "맞춤 상품 안내"), (label, value)]
    texts = []
    for row, (left, right) in enumerate(rows):
        y = 40.0 + row * 50
        for col, (text, x) in enumerate(((left, 80.0), (right, 460.0))):
            if text is None:
                continue
            texts.append({"id": f"t{row}-{col}", "asset_id": "asset-0", "page_index": 0, "kind": "text", "text": text, "confidence": 0.99,
                          "bbox": [x, y, x + len(text) * 24, y + 30], "vy1": y, "vy2": y + 30, "visual_features": {"is_emphasized": False, "font_scale_ratio": 1.0}})
    view = BlockView(id="block-0", index=0, texts=texts, controls=[], header=texts[0])
    view.slots = slot_detector.merge_manual(slot_detector.detect_slots(texts, 1000), [])
    return case_router.route(view)


@pytest.mark.parametrize("first", [False, True])
@pytest.mark.parametrize("line, value", ITEMS)
def test_SLOT_LABEL_VOCAB_items_inline(line, value, first):
    view = block(line, first)
    assert view.slots.get("items", {}).get("value") == value, view.slots
    assert "맞춤 상품 안내" == view.slots["purpose"]["value"]


@pytest.mark.parametrize("first", [False, True])
@pytest.mark.parametrize("line, value", RETENTION)
def test_SLOT_LABEL_VOCAB_retention_inline(line, value, first):
    view = block(line, first)
    assert view.slots.get("retention_period", {}).get("value") == value, view.slots
    assert "맞춤 상품 안내" == view.slots["purpose"]["value"]   # 앞 줄 목적 값에 이어 붙지 않는다


@pytest.mark.parametrize("label, value, slot", [("수집하는 개인정보", "이름, 주소", "items"), ("개인정보의 처리 및 보유기간", "서비스 해지 시까지", "retention_period"),
                                                ("수집되는 개인정보", "연락처", "items")])
def test_SLOT_LABEL_VOCAB_table(label, value, slot):
    assert table(label, value).slots.get(slot, {}).get("value") == value


@pytest.mark.parametrize("text", ["개인정보의 처리 목적", "개인정보의 처리 목적: 상담 회신", "· 개인정보 처리 목적 : 본인 확인"])
def test_SLOT_LABEL_VOCAB_purpose_label_is_not_retention(text):
    assert slot_detector.label_of(text.split(":")[0]) == "purpose"
    view = block(text if ":" in text else text + ": 상담 회신")
    assert "retention_period" not in view.slots
