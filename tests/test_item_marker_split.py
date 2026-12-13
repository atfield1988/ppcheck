"""2단계 — 항목 표지 오인과 블록 분할(2026-12-13 사용자 지시, 평가용 세트 4 원인 분석: new_01~04 블록 분할 이상 9블록·잘못된 위반 2건).

원리(유형 ID):
- ITEM-MARKER-CELL: '필수'·'선택' 표지가 표 칸 안(머리글 행 표의 본문 칸 — 같은 행에 다른 칸이 있거나 첫 열이 아닌 칸)에 있으면
  항목 표지다. 동의 헤더가 아니므로 블록 경계·유형 판정에 쓰지 않는다. 라벨 열 표의 값 칸(왼쪽 라벨 오른쪽 칸)도 같다 — 2단계에서
  보류했다가(회귀 세트 mobile_offlineqr_marketing_01 CMN-04-01 이 나빠짐) CMN-04-01 종류별 주 문장 판정과 함께 넣음(2026-12-13 사용자 결정).
- ITEM-MARKER-LIST: 항목 목록 줄 중간(쉼표·슬래시 뒤)의 표지도 항목 표지다 — 줄바꿈으로 줄 앞에 온 표지(윗줄이 쉼표·슬래시로 끝나거나
  윗줄이 표지 붙은 '라벨: 값' 목록 줄), 한 줄에 항목마다 붙은 표지 둘 이상.
  동의 헤더는 블록의 제목 줄이거나 컨트롤 옆 줄일 때만이다 — 컨트롤 옆 줄, 동의 이름('…동의')에 붙은 표지는 그대로 헤더다.
- ATTACH-REFUSAL: 거부권·불이익 문장은 단독 블록이 되지 않는다. 문장 앞의 '필수'를 헤더로 보지 않고, 구분선으로 떨어진 거부권 문단은 바로 위 동의 블록에 붙인다.
- ATTACH-HEADER-ROW: 표 머리글 행(목적·항목·보유기간 같은 라벨만 있는 줄)은 단독 블록이 되지 않는다. 바로 아래 블록(표 본문)에 붙인다.
- 반례(SPLIT-KEEP): 제목·컨트롤이 따로 있는 서로 다른 동의, 목록형 동의 항목, 예/아니오 쌍, 행마다 컨트롤이 있는 표, 표 뒤 새 동의 제목은 계속 나눈다.

모든 변형은 원리 3(포함·겹침 없음)도 함께 본다: 블록의 세로 범위가 다른 블록 범위 안에 들어가거나 겹치지 않는다.
화면은 저장소의 나눔고딕으로 그리고, 문구는 평가용·회귀 세트 캡처 문구와 겹치지 않게 새로 지었다.
"""
from __future__ import annotations

import pytest

from app.services import offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen

SIZE = 17
STEP = SIZE + 9


def analyse(screen: Screen, tmp_path, monkeypatch):
    path = tmp_path / "synthetic.png"
    screen.image.save(path)
    provider = FakeOcrProvider([OcrLine(text, bbox, 0.99) for text, bbox in screen.lines])
    monkeypatch.setattr(offline, "get_provider", lambda: provider)
    return offline.analyse_files([path])


def units(result):
    return [view for view in result["blocks"] if not view.is_master and not view.skip_reason]


def own_span(view, regions):
    """레이아웃 블록 자기 영역의 세로 범위(판정 단위 병합 전)."""
    members = [region for region in regions if region.get("consent_block_id") == view.id]
    return min(region["vy1"] for region in members), max(region["vy2"] for region in members)


def assert_no_contained(result):
    """원리 3: 레이아웃 블록끼리 세로 범위가 포함·겹침(줄 높이 절반 이상)이 없다."""
    views = result["blocks"]
    spans = [own_span(view, result["regions"]) for view in views]
    for i, (top_a, bottom_a) in enumerate(spans):
        for top_b, bottom_b in spans[i + 1:]:
            assert min(bottom_a, bottom_b) - max(top_a, top_b) < SIZE / 2, spans


def no_violation(result):
    return [(finding["rule_id"], finding["consent_block_id"]) for finding in result["findings"] if finding["status"] == "violation"]


def row(s: Screen, cells: list[tuple[int, list[str]]], size: int = SIZE, center: bool = False) -> None:
    """표 한 행: (칸 x, 칸 안 줄들). center=True 면 칸을 세로 가운데 정렬(줄 수가 적은 칸은 아래로 내려간다)."""
    top = s.y
    tallest = max(len(lines) for _, lines in cells)
    for x, lines in cells:
        offset = (tallest - len(lines)) * STEP // 2 if center else 0
        for index, line in enumerate(lines):
            s.y = top + offset + index * STEP
            s.text(line, x=x, size=size, advance=False)
    s.y = top + tallest * STEP + 16


def title(s: Screen, text: str, control: bool = True) -> None:
    if control:
        s.checkbox("unchecked", size=24)
        s.text(text, x=80, size=20, bold=True)
    else:
        s.text(text, size=20, bold=True)


# ---- ITEM-MARKER-CELL · ITEM-MARKER-LIST: 항목 표지는 동의 헤더가 아니다 --------------------------------------------

def cell_first_column() -> Screen:
    """머리글 행 표, 첫 열 칸의 '[필수]'·'[선택]' 항목 표지(같은 행에 다른 칸이 있음)."""
    s = Screen(height=620)
    title(s, "[필수] 체험 수업 신청 정보 수집 동의")
    xs = [40, 340, 620]
    row(s, list(zip(xs, [["처리 항목"], ["처리 목적"], ["보관 기간"]])))
    row(s, list(zip(xs, [["[필수]보호자 이름, 연락처,", "학생 이름"], ["체험 수업 예약과", "일정 안내"], ["수업 종료 후", "3개월"]])))
    row(s, list(zip(xs, [["[선택]학생 학년, 관심 과목"], ["맞춤 수업 추천"], ["수업 종료 후", "3개월"]])))
    s.text("위 정보 수집을 거부하실 수 있으나, 거부하시면 체험 수업 신청이 어렵습니다.", size=SIZE)
    return s


def cell_middle_column() -> Screen:
    """머리글 행 표, 가운데 열 칸의 '(필수)' 표지가 그 행에 홀로 있음(다른 칸은 세로 가운데 정렬로 아래에서 시작) — 광고 목적 동의."""
    s = Screen(height=640)
    title(s, "신상품 소식 알림 동의", control=False)
    xs = [40, 170, 450, 700]
    row(s, list(zip(xs, [["구분"], ["이용 목적"], ["처리 항목"], ["보관 기간"]])))
    row(s, list(zip(xs, [["소식 알림"], ["신상품·할인 광고", "문자 발송"], ["(필수)성명", "휴대폰 번호,", "생년월일", "(선택) 거주 지역,", "관심 품목"], ["알림 해지 시까지"]])), center=True)
    s.text("동의를 거부하셔도 회원 서비스는 그대로 이용하실 수 있으며, 할인 소식만 받지 못합니다.", size=SIZE)
    return s


def wrapped_after_separator() -> Screen:
    """'라벨: 값' 항목 목록이 쉼표 뒤에서 줄바꿈되어 '(선택)'이 줄 앞에 옴. 그 줄에 처리 영역(14세 미만 아동)이 있어 따로 떼면 선택 동의
    판정 단위가 되고, 필수 동의의 '가입 불가' 문장이 선택 동의 강제 위반이 된다(잘못된 위반)."""
    s = Screen(height=560)
    title(s, "도서관 회원 정보 수집·이용 동의 (필수)")
    for line in ("수집 목적: 도서 대출·반납 관리, 연체 안내", "수집 항목: (필수)이름, 생년월일, 주소, 휴대전화번호,",
                 "(선택)직업, 관심 분야/14세 미만 회원은 보호자 연락처", "보유 기간: 회원 탈퇴 시까지",
                 "※ 동의하지 않으시면 도서관 회원으로 가입하실 수 없습니다."):
        s.text(line, size=SIZE)
    return s


def wrapped_after_labelled_list() -> Screen:
    """표지 붙은 '라벨: 값' 목록 줄 바로 아래 '(선택)' 줄(윗줄이 쉼표로 끝나지 않음)."""
    s = Screen(height=560)
    title(s, "[필수] 주차장 이용 정보 수집 동의")
    for line in ("수집 목적: 정기 주차권 발급과 출입 관리", "수집 항목: (필수) 차량 번호, 차주 이름", "(선택) 차량 색상, 보조 연락처",
                 "보관 기간: 정기권 만료일부터 1개월", "동의를 거부할 권리가 있으나, 거부 시 정기 주차권을 발급받을 수 없습니다."):
        s.text(line, size=SIZE)
    return s


def inline_item_tags() -> Screen:
    """한 줄에 항목마다 붙은 표지 둘 이상(줄 끝 '(선택)'은 항목 표지)."""
    s = Screen(height=520)
    title(s, "체험단 모집 개인정보 수집·이용 동의(선택)")
    for line in ("이용 목적: 신제품 체험단 선정 및 결과 안내", "수집 항목: 이름(필수), 연락처(필수), 블로그 주소(선택)",
                 "보유 기간: 체험단 활동 종료 시까지", "동의하지 않아도 체험단 외 서비스 이용에는 제한이 없습니다."):
        s.text(line, size=SIZE)
    return s



def label_column_value() -> Screen:
    """라벨 열 표(왼쪽 라벨, 오른쪽 값 칸) — 값 칸 둘째 줄이 '(선택)'으로 시작(윗줄은 쉼표로 끝나지 않음). 2단계에서 보류했다가
    CMN-04-01 종류별 주 문장 판정과 함께 넣음(2026-12-13 사용자 결정)."""
    s = Screen(height=560)
    title(s, "[필수] 캠핑장 예약 정보 수집 동의")
    row(s, [(40, ["수집 항목"]), (260, ["예약자 이름, 휴대전화번호", "(선택) 차량 번호와 동반 인원"])])
    row(s, [(40, ["이용 목적"]), (260, ["캠핑장 예약 확인과 입실 안내"])])
    row(s, [(40, ["보관 기간"]), (260, ["퇴실일부터 3개월"])])
    s.text("동의를 거부할 수 있으나, 거부하시면 캠핑장을 예약하실 수 없습니다.", size=SIZE)
    return s

ITEM_MARKER = {
    "ITEM-MARKER-CELL-first-column": (cell_first_column, "[필수] 체험 수업 신청 정보 수집 동의", "B"),
    "ITEM-MARKER-CELL-middle-column": (cell_middle_column, "신상품 소식 알림 동의", None),
    "ITEM-MARKER-LIST-after-separator": (wrapped_after_separator, "도서관 회원 정보 수집·이용 동의 (필수)", "B"),
    "ITEM-MARKER-LIST-after-labelled-list": (wrapped_after_labelled_list, "[필수] 주차장 이용 정보 수집 동의", "B"),
    "ITEM-MARKER-LIST-inline-tags": (inline_item_tags, "체험단 모집 개인정보 수집·이용 동의(선택)", "C"),
    "ITEM-MARKER-CELL-label-column": (label_column_value, "[필수] 캠핑장 예약 정보 수집 동의", "B"),
}


@pytest.mark.parametrize("key", sorted(ITEM_MARKER))
def test_item_marker_is_not_consent_header(key, tmp_path, monkeypatch):
    make, header, block_type = ITEM_MARKER[key]
    result = analyse(make(), tmp_path, monkeypatch)
    views = result["blocks"]
    assert len(views) == 1, [(view.header_text, view.skip_code) for view in views]
    unit = units(result)
    assert len(unit) == 1 and unit[0].header_text == header, [view.header_text for view in unit]
    if block_type:
        assert unit[0].type == block_type, (unit[0].type, unit[0].type_source)
    assert_no_contained(result)


def test_item_marker_in_cell_does_not_type_the_consent(tmp_path, monkeypatch):
    """표 칸의 '(필수)' 항목 표지로 광고 목적 동의를 필수 동의(B형 header·body)로 보지 않는다 — 마케팅 필수 동의 위반(C5-08)이 생기지 않는다."""
    result = analyse(cell_middle_column(), tmp_path, monkeypatch)
    unit = units(result)
    assert len(unit) == 1
    assert unit[0].type_source not in ("header", "body"), (unit[0].type, unit[0].type_source)
    assert no_violation(result) == []


def test_item_marker_in_wrapped_list_does_not_make_optional_block(tmp_path, monkeypatch):
    """줄바꿈된 항목 목록의 '(선택)'을 선택 동의 블록으로 보지 않는다 — 필수 동의의 '가입 불가'가 선택 동의 강제 위반(CMN-02-01)이 되지 않는다."""
    result = analyse(wrapped_after_separator(), tmp_path, monkeypatch)
    assert no_violation(result) == []
    assert [view.type for view in units(result)] == ["B"]


@pytest.mark.parametrize("key", sorted(ITEM_MARKER))
def test_item_marker_table_keeps_slots(key, tmp_path, monkeypatch):
    """항목 표지가 든 칸에서 표·목록 읽기를 멈추지 않는다(항목 칸의 값을 잃지 않음)."""
    make, _, _ = ITEM_MARKER[key]
    result = analyse(make(), tmp_path, monkeypatch)
    unit = units(result)[0]
    items = unit.slots.get("items", {}).get("value", "").replace(" ", "")
    assert items, sorted(unit.slots)
    expected = {"ITEM-MARKER-CELL-first-column": "학생학년", "ITEM-MARKER-CELL-middle-column": "거주지역",
                "ITEM-MARKER-LIST-after-separator": "관심분야", "ITEM-MARKER-LIST-after-labelled-list": "차량색상", "ITEM-MARKER-LIST-inline-tags": "블로그주소",
                "ITEM-MARKER-CELL-label-column": "차량번호"}[key]
    assert expected in items, items


# ---- ATTACH-REFUSAL · ATTACH-HEADER-ROW: 거부권 문장·머리글 행은 단독 블록이 아니다 ----------------------------------------

def refusal_starting_with_marker_word() -> Screen:
    """거부권 문장이 '필수 정보 …'로 시작(줄 앞 '필수'를 헤더로 보면 거부권 문장만 따로 블록이 됨)."""
    s = Screen(height=640)
    title(s, "[필수] 숙소 예약 정보 제3자 제공 동의", control=False)
    for label, value in (("제공받는 자", "가온스테이 주식회사(02-345-6789)"), ("제공 목적", "숙소 예약 확인과 체크인 안내"),
                         ("제공 항목", "예약자 이름, 휴대폰 번호"), ("제공받는 자의 보유·이용 기간", "체크아웃 후 6개월")):
        s.text(label, size=SIZE, bold=True)
        s.text(value, size=SIZE)
    s.text("필수 정보 제공에 동의하지 않으실 수 있으나, 동의하지 않으시면 숙소", size=SIZE)
    s.text("예약 서비스를 이용하실 수 없습니다.", size=SIZE)
    return s


def refusal_after_separator() -> Screen:
    """표 아래 구분선 뒤의 거부권·불이익 문단(세 줄)."""
    s = Screen(height=640)
    title(s, "[필수] 캠핑장 예약 정보 수집 동의")
    xs = [40, 330, 620]
    row(s, list(zip(xs, [["수집 항목"], ["수집 목적"], ["보유 기간"]])))
    row(s, list(zip(xs, [["예약자 이름,", "차량 번호"], ["예약 확인과", "입실 안내"], ["퇴실일부터", "1년"]])))
    s.separator()
    s.text("예약 정보 수집에 대한 동의를 거부하실 수 있으며, 이 경우 캠핑장 예약 및", size=SIZE)
    s.text("입실 안내 문자 발송 등 일부 서비스 제공이 제한될 수 있으니 참고하여", size=SIZE)
    s.text("주시기 바랍니다.", size=SIZE)
    return s


def refusal_label_after_separator() -> Screen:
    """구분선 뒤 '동의 거부권 및 불이익' 라벨 줄 + 거부권 문장."""
    s = Screen(height=600)
    title(s, "[선택] 동네 소식지 발송 정보 수집 동의")
    for line in ("수집 목적: 동네 소식지 우편 발송", "수집 항목: 이름, 우편 주소", "보유 기간: 발송 중단 요청 시까지"):
        s.text(line, size=SIZE)
    s.separator()
    s.text("동의 거부권 및 불이익", size=SIZE, bold=True)
    s.text("위 수집을 거부할 권리가 있으며, 거부하셔도 소식지 외 서비스 이용에는 제한이 없습니다.", size=SIZE)
    return s


def header_row_between_rules() -> Screen:
    """제목 / 구분선 / 표 머리글 행 / 머리글 아래 선 / 표 본문 — 머리글 행만 따로 떨어진 조각."""
    s = Screen(height=640)
    title(s, "[필수] 공방 수강생 정보 수집 동의")
    s.separator()
    xs = [40, 330, 620]
    row(s, list(zip(xs, [["수집 항목"], ["수집 목적"], ["보유 기간"]])))
    s.y += 2
    s.draw.line([(60, s.y), (840, s.y)], fill=(170, 170, 170), width=2)   # 머리글 아래 선(표 폭 — 위 구분선과 x 범위가 달라 표 행 구분선으로 묶이지 않음)
    s.y += 22
    row(s, list(zip(xs, [["수강생 이름,", "연락처"], ["수강 일정 안내"], ["수강 종료 후", "3개월"]])))
    row(s, list(zip(xs, [["재료 배송지"], ["재료 꾸러미 배송"], ["배송 완료 후", "1개월"]])))
    s.text("동의를 거부할 수 있으며, 거부 시 수강 신청이 제한됩니다.", size=SIZE)
    return s


ATTACH = {
    "ATTACH-REFUSAL-marker-word": (refusal_starting_with_marker_word, "[필수] 숙소 예약 정보 제3자 제공 동의"),
    "ATTACH-REFUSAL-after-separator": (refusal_after_separator, "[필수] 캠핑장 예약 정보 수집 동의"),
    "ATTACH-REFUSAL-label-after-separator": (refusal_label_after_separator, "[선택] 동네 소식지 발송 정보 수집 동의"),
    "ATTACH-HEADER-ROW-between-rules": (header_row_between_rules, "[필수] 공방 수강생 정보 수집 동의"),
}


@pytest.mark.parametrize("key", sorted(ATTACH))
def test_refusal_and_header_row_are_not_standalone_blocks(key, tmp_path, monkeypatch):
    make, header = ATTACH[key]
    result = analyse(make(), tmp_path, monkeypatch)
    views = result["blocks"]
    assert len(views) == 1, [(view.header_text, view.skip_code) for view in views]
    assert views[0].header_text == header
    assert "refusal_right" in views[0].slots or "disadvantage" in views[0].slots
    assert_no_contained(result)


def test_header_row_attaches_to_table_body(tmp_path, monkeypatch):
    """떨어진 머리글 행이 표 본문과 한 블록이 되어 머리글 행 표의 값을 읽는다."""
    result = analyse(header_row_between_rules(), tmp_path, monkeypatch)
    unit = units(result)[0]
    assert "재료배송지" in unit.slots.get("items", {}).get("value", "").replace(" ", "")
    assert "수강종료후3개월" in unit.slots.get("retention_period", {}).get("value", "").replace(" ", "")


# ---- SPLIT-KEEP: 정상 분할은 그대로 ----------------------------------------------------------------------------------

def two_titled_consents() -> Screen:
    s = Screen(height=720)
    title(s, "[필수] 개인정보 수집·이용 동의")
    for line in ("수집 목적: 상담 예약 확인", "수집 항목: 이름, 휴대폰 번호", "보유 기간: 상담 완료 후 1년", "동의를 거부할 수 있으며, 거부 시 상담 예약이 제한됩니다."):
        s.text(line, size=SIZE)
    title(s, "[선택] 이벤트 소식 받기 위한 정보 수집 동의")
    for line in ("수집 목적: 계절 이벤트 안내", "수집 항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지", "동의하지 않아도 상담 예약에는 제한이 없습니다."):
        s.text(line, size=SIZE)
    return s


def list_items() -> Screen:
    s = Screen(height=420)
    s.text("약관 동의", size=22, bold=True)
    for label in ("[필수] 개인정보 수집 및 이용 동의", "[필수] 개인정보 제3자 제공 동의", "[선택] 광고성 정보 수신 동의"):
        top = s.y
        s.checkbox("unchecked", size=24)
        s.text(label, x=80, size=SIZE, advance=False)
        s.text("보기", x=780, size=SIZE, advance=False)
        s.y = top + 52
    return s


def yes_no_pairs() -> Screen:
    s = Screen(height=560)
    for heading, body in (("[선택] 행사 안내 문자 수신 동의", "수집 목적: 동네 행사 일정 문자 안내"), ("[선택] 설문 참여 정보 수집 동의", "수집 목적: 시설 만족도 설문 참여")):
        s.text(heading, size=20, bold=True)
        s.text(body, size=SIZE)
        s.text("수집 항목: 휴대폰 번호 / 보유 기간: 동의 철회 시까지", size=SIZE)
        top = s.y
        s.checkbox("unchecked", x=40, size=24)
        s.text("동의함", x=74, size=SIZE, advance=False)
        s.checkbox("unchecked", x=200, size=24)
        s.text("동의하지 않음", x=234, size=SIZE, advance=False)
        s.y = top + 60
    return s


def table_then_new_consent() -> Screen:
    """표가 끝난 뒤 구분선 없이 새 동의 제목(왼쪽 끝, 동의 이름)이 오면 새 블록이다."""
    s = Screen(height=720)
    title(s, "[필수] 강좌 수강 신청 정보 수집 동의")
    xs = [40, 330, 620]
    row(s, list(zip(xs, [["수집 항목"], ["수집 목적"], ["보유 기간"]])))
    row(s, list(zip(xs, [["[필수]수강생 이름, 연락처"], ["수강 신청 확인"], ["종강 후 6개월"]])))
    s.text("[선택] 맞춤 강좌 추천을 위한 정보 수집 동의", size=20, bold=True)
    for line in ("수집 목적: 관심 강좌 추천 안내", "수집 항목: 관심 분야", "보유 기간: 동의 철회 시까지"):
        s.text(line, size=SIZE)
    return s


def per_row_controls() -> Screen:
    """행마다 컨트롤이 있는 표: 컨트롤 옆 줄의 표지는 헤더다(행마다 다른 동의)."""
    s = Screen(height=600)
    xs = [80, 360, 620]
    row(s, list(zip([40, 330, 620], [["수집 목적"], ["수집 항목"], ["보유 기간"]])))
    for label, items, keep in (("[필수] 회원 식별", "이름, 아이디", "탈퇴 시까지"), ("[선택] 맞춤 추천", "관심 분야", "철회 시까지")):
        top = s.y
        s.checkbox("unchecked", x=40, size=24)
        s.y = top
        row(s, list(zip(xs, [[label], [items], [keep]])))
        s.y += 10
    return s


SPLIT_KEEP = {
    "SPLIT-KEEP-two-titled-consents": (two_titled_consents, 2),
    "SPLIT-KEEP-list-items": (list_items, 3),
    "SPLIT-KEEP-yes-no-pairs": (yes_no_pairs, 2),
    "SPLIT-KEEP-table-then-new-consent": (table_then_new_consent, 2),
    "SPLIT-KEEP-per-row-controls": (per_row_controls, 2),
}


@pytest.mark.parametrize("key", sorted(SPLIT_KEEP))
def test_distinct_consents_stay_split(key, tmp_path, monkeypatch):
    make, count = SPLIT_KEEP[key]
    result = analyse(make(), tmp_path, monkeypatch)
    assert len(units(result)) == count, [(view.header_text, view.type, view.skip_code) for view in result["blocks"]]
    assert_no_contained(result)


def test_trailing_common_refusal_after_separator_still_applies_to_all(tmp_path, monkeypatch):
    """반례: 두 동의 아래 구분선 뒤의 공통 거부권('위 동의')은 앞 블록들에도 적용된다(문서 하단 공통 거부권 기준 유지)."""
    s2 = Screen(height=760)
    title(s2, "[선택] 개인정보 수집·이용 동의")
    for line in ("수집 목적: 상담 예약 확인", "수집 항목: 이름, 휴대폰 번호", "보유 기간: 상담 완료 후 1년"):
        s2.text(line, size=SIZE)
    title(s2, "[선택] 이벤트 소식 받기 위한 정보 수집 동의")
    for line in ("수집 목적: 계절 이벤트 안내", "수집 항목: 휴대폰 번호", "보유 기간: 동의 철회 시까지"):
        s2.text(line, size=SIZE)
    s2.separator()
    s2.text("위 동의를 거부할 권리가 있으며, 거부하셔도 상담 예약에는 제한이 없습니다.", size=SIZE)
    result = analyse(s2, tmp_path, monkeypatch)
    unit = units(result)
    assert len(unit) == 2
    for view in unit:
        assert "refusal_right" in view.slots or "refusal_right" in view.shared_slots, view.header_text
