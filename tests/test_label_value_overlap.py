"""라벨과 값의 글자 상자가 조금 겹쳐 나뉜 줄(LABEL-VALUE-OVERLAP, 2026-12-24 — 묶음 8-1 을 넣으며 드러난 놓침). OCR 없음.

원리: OCR 은 글자 상자를 글자보다 조금 크게 잡아, '목적:' 과 바로 뒤의 값을 두 상자로 나누면 두 상자가 가로로 조금 겹칠 수 있다. 같은 줄에서 글자
하나(글자 높이)보다 적게 겹치고 라벨 밖으로 이어지는 글은 그 라벨의 값이다. 그보다 많이 겹친 글이나 라벨 안에서 끝나는 글은 라벨 옆의 값이 아니다.
"""
from __future__ import annotations

import pytest

from screens import Screen
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

REFUSE = "동의를 거부하실 수 있으며, 거부 시 강습 안내를 받으실 수 없습니다."
FIELDS = [("이용 목적:", "수영 강습 만족도 조사"), ("이용 항목:", "이름, 휴대전화번호"), ("보유 기간:", "동의 철회 시까지")]


def overlapped(split: str, overlap: float, size: int = 22) -> Screen:
    """split 라벨의 줄만 라벨과 값을 두 상자로 나누고, 값 상자의 왼쪽 끝을 글자 높이의 overlap 배만큼 라벨 쪽으로 넓힌다."""
    s = Screen(width=1000, height=700)
    s.checkbox("unchecked", size=24)
    s.text("[선택] 개인정보 수집·이용 동의", x=86, size=24)
    for label, value in FIELDS:
        if label != split:
            s.text(f"{label} {value}", size=size)
            continue
        box = s.text(label, size=size, advance=False)
        s.text(value, x=int(box[2]) + 4, size=size)
        text, (x1, y1, x2, y2) = s.lines[-1]
        s.lines[-1] = (text, (box[2] - (box[3] - box[1]) * overlap, y1, x2, y2))
    s.text(REFUSE, size=size)
    return s


@pytest.mark.parametrize("label", [name for name, _ in FIELDS])
@pytest.mark.parametrize("overlap,size", [(0.2, 22), (0.5, 16), (0.8, 30)])
def test_LABEL_VALUE_OVERLAP_value_belongs_to_the_label(label, overlap, size, analyse):  # noqa: F811
    result = analyse(overlapped(label, overlap, size))
    value = dict(FIELDS)[label]
    assert any(slot.get("value") == value for slot in result["blocks"][0].slots.values()), result["blocks"][0].slots
    assert found(result, "C1-01")[0] == "conforming"


@pytest.mark.parametrize("label", [name for name, _ in FIELDS])
def test_LABEL_VALUE_OVERLAP_text_over_more_than_one_letter_is_not_its_value(label, analyse):  # noqa: F811
    """글자 하나보다 많이 겹친 글은 상자가 커서 겹친 것이 아니다."""
    result = analyse(overlapped(label, 1.6))
    assert not any(slot.get("value") == dict(FIELDS)[label] for slot in result["blocks"][0].slots.values())


@pytest.mark.parametrize("label", [name for name, _ in FIELDS])
def test_LABEL_VALUE_OVERLAP_mark_inside_the_label_is_not_its_value(label, analyse):  # noqa: F811
    """라벨 상자 안에서 끝나는 작은 글(표지)은 라벨 밖으로 이어지는 값이 아니다."""
    s = overlapped(label, 0.4)
    x1, y1, x2, y2 = next(box for text, box in s.lines if text == label)
    s.lines.append(("필수", (x2 - (y2 - y1) * 0.8, y1, x2 - 1, y2)))
    assert any(slot.get("value") == dict(FIELDS)[label] for slot in analyse(s)["blocks"][0].slots.values())
