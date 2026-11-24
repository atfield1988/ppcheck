"""거부권·불이익 문장 슬롯의 범위 — R3 판독(2026-11-24).

원리(유형 ID refusal_span_*): 문장으로 찾은 동의 거부권(refusal_right)·불이익(disadvantage) 슬롯 값은 그 줄 하나가 아니라
줄바꿈으로 이어진 그 문장 전체다. 같은 문단의 줄(한 줄에 글자 영역 하나, 왼쪽 끝이 맞거나 글머리 들여쓰기만큼 들어감, 줄 간격이
행 높이 이하)을 위로는 앞 줄이 문장부호로 끝나거나 라벨·블록 표지·글머리로 시작하는 줄을 만날 때까지, 아래로는 문장부호로 끝날 때까지
붙인다. 문구 목록이 아니라 줄의 위치·문장부호로 판별한다.

실측(2026-11-24, 41장): 거부권·불이익 문장 슬롯 44개 중 32개 후보가 한 줄만 담았다. 카카오(mobile_kakao_marketing_01)는
'고객님은 동의를 거부할 권리가 있으며, 동의를 거부할 / 경우 …에서 제공하는 마케팅/홍보 / 안내를 받을 수 없습니다.' 한 문장이
거부권 = 1행, 불이익 = 3행으로 잘려, 양호 HTML 의 거부권 문구가 가운데 줄 없이 '…동의를 거부할 안내를 받을 수 없습니다.'가 됐다.

- refusal_span_wrapped_three_lines: 거부권과 불이익이 한 문장으로 세 줄에 걸침(가운데 줄에 불이익 대상)
- refusal_span_bullet_hanging: 글머리 '·'로 시작하고 다음 줄이 들여쓰기된 문장, 아래 다른 글머리 줄은 넣지 않음
- refusal_span_after_label: 바로 위가 '라벨: 값' 줄(보유기간)이면 위로 붙이지 않음, 두 줄 문장
- refusal_span_guard_*: 한 줄로 끝난 문장 다음 줄(다른 문장), 표 칸(한 줄에 영역 둘)은 붙이지 않음
문구·회사명은 원래 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

from app.services import html_remediator, slot_detector


def regions(lines, x=60.0, height=40.0, gap=12.0, top=100.0):
    """lines: 문자열 또는 (문자열, x) 또는 [(문자열, x), …](한 줄에 여러 영역)."""
    out, y = [], top
    for row, line in enumerate(lines):
        cells = line if isinstance(line, list) else [line if isinstance(line, tuple) else (line, x)]
        for col, (text, left) in enumerate(cells):
            out.append({"id": f"t{row}-{col}", "kind": "text", "text": text, "confidence": 0.99, "visual_features": {},
                        "bbox": [left, y, left + 22.0 * len(text), y + height], "vy1": y, "vy2": y + height})
        y += height + gap
    return out


def slots(lines, **kwargs):
    return {slot["slot_type"]: slot for slot in slot_detector.detect_slots(regions(lines, **kwargs), 2000)}


def compact(text: str) -> str:
    return "".join(text.split())


WRAPPED = ["[선택] 공연 소식 수신 동의",
           "목적: 정기 공연 일정 안내",
           "보유기간: 동의 철회 시까지",
           "회원님은 동의를 거부할 권리가 있으며, 동의를 거부하실",
           "경우 아트홀에서 보내 드리는 공연 일정과 할인",
           "소식을 받으실 수 없습니다."]


def test_refusal_span_wrapped_three_lines():
    found = slots(WRAPPED)
    refusal, disadvantage = compact(found["refusal_right"]["value"]), compact(found["disadvantage"]["value"])
    assert compact("경우 아트홀에서 보내 드리는 공연 일정과 할인") in refusal  # 가운데 줄
    assert refusal.endswith(compact("소식을 받으실 수 없습니다."))
    assert compact("공연 일정과 할인") in disadvantage  # 불이익의 대상(가운데 줄)
    assert set(found["refusal_right"]["region_ids"]) == {"t3-0", "t4-0", "t5-0"}


def test_refusal_span_html_has_sentence_once():
    found = slots(WRAPPED)
    detected = {name: slot["value"] for name, slot in found.items()}
    html = html_remediator.render("C-5", {}, detected)["html"]
    body = compact(html)
    assert body.count(compact("공연 일정과 할인")) == 1  # 가운데 줄이 빠지지도, 두 번 나오지도 않는다


def test_refusal_span_bullet_hanging():
    lines = ["[필수] 회원 정보 수집·이용 동의",
             "항목: 이름, 생년월일",
             ("· 이용자는 개인정보 수집에 대한 동의를 거부할 권리가", 40.0),
             ("있으나, 거부 시 정기권 발급 신청이 접수되지", 62.0),
             ("않습니다.", 62.0),
             ("· 문의: 고객지원실", 40.0)]
    found = slots(lines)
    refusal = compact(found["refusal_right"]["value"])
    assert refusal.endswith(compact("않습니다."))
    assert compact("정기권 발급 신청이 접수되지") in refusal
    assert "고객지원실" not in refusal


def test_refusal_span_after_label():
    lines = ["[선택] 설문 참여 정보 수집 동의",
             "목적: 만족도 설문 경품 발송",
             "보유기간: 경품 발송 완료 후 지체 없이 파기",
             "귀하는 동의를 거부하실 수 있으며 이 경우 경품 추첨",
             "대상에서 제외됩니다."]
    found = slots(lines)
    refusal = compact(found["refusal_right"]["value"])
    assert "경품발송완료후" not in refusal  # 위의 라벨 줄은 붙이지 않는다
    assert refusal.endswith(compact("대상에서 제외됩니다."))


def test_refusal_span_guard_finished_sentence():
    lines = ["[선택] 사진 활용 동의",
             "동의를 거부할 권리가 있습니다.",
             "촬영 사진은 행사 종료 후 1개월 내 삭제합니다."]
    found = slots(lines)
    assert compact(found["refusal_right"]["value"]) == compact("동의를 거부할 권리가 있습니다.")


def test_refusal_span_guard_table_row():
    lines = ["[선택] 시승 예약 정보 제공 동의",
             [("동의를 거부할 권리가 있으며", 60.0), ("거부 시 시승 예약 불가", 600.0)],
             "제공받는 자: 모빌리티랩"]
    found = slots(lines)
    assert compact(found["refusal_right"]["value"]) == compact("동의를 거부할 권리가 있으며")


def test_refusal_span_guard_sentence_starts_mid_line():
    """찾은 줄 안에서 앞 문장이 끝나고(마침표) 새 문장이 시작되면 위 줄(제목·앞 문장)을 붙이지 않는다(실측: 한 줄에 두 문장이 붙어 읽힌 OCR)."""
    lines = ["수집하는 개인정보의 항목과 목적 및 보유기간",
             "도서관이 처리하는 개인정보는 다음과 같습니다.선택 항목은 적지 않아도 대출 이용에 제한",
             "이 없습니다."]
    found = slots(lines)
    disadvantage = compact(found["disadvantage"]["value"])
    assert "보유기간" not in disadvantage and "도서관이처리하는" in disadvantage  # 줄 단위 값이라 찾은 줄 전체는 남는다
    assert disadvantage.endswith(compact("이 없습니다."))
    assert set(found["disadvantage"]["region_ids"]) == {"t1-0", "t2-0"}
