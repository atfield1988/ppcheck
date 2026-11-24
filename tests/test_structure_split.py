"""블록 분할 단계의 모양 일반 규칙(구조 개선 1단계, 2026-11-23 회의록 ④ 1번, decisions.md 2026-11-23 Q1 (a)).

원리(유형 ID):
- frag_table_rows: 세로 테두리 없이 가로줄만 있는 표에서, x 범위가 같은 가로선 사이의 행들이 머리글 칸과 칸 단위로 정렬되면
  그 선은 표의 행 구분선이지 블록 구분선이 아니다. 블록은 가로선 묶음의 맨 위·맨 아래(정렬이 끊기는 곳)에서만 자른다.
- frag_unlabeled_control: 같은 행에 라벨(텍스트)이 없는 컨트롤(스크롤바 화살표 등)은 동의 수단이 아니므로
  블록을 남길지 정하는 has_control·substantial 계산에 쓰지 않는다(컨트롤 탐지 결과 자체는 그대로 저장).
- frag_inline_header: '필수'·'선택' 표지는 줄 앞쪽(번호·기호 뒤) 또는 줄 끝의 괄호 표지일 때만 블록 헤더다.
  문장 중간의 '필수 동의'·'(필수)'·'[선택]'은 헤더가 아니다.
- frag_repeated_title: 제목 줄만 있는 조각 바로 뒤에 같은 제목이 '필수'·'선택' 표시만 붙어 다시 나오면 앞 제목의 상세다(새 블록 아님).

화면은 저장소의 나눔고딕으로 그리고, 문구는 원래 캡처 문구와 겹치지 않게 지었다. 실제 OCR 변형은 @pytest.mark.ocr.
"""
from __future__ import annotations

import numpy as np
import pytest
from PIL import Image

from app.services import layout_cluster as layout
from app.services.ocr_provider import OcrLine, get_provider
from screens import Screen, font

LINE = (175, 175, 175)


def blocks_of(screen: Screen, ocr: bool = False):
    image = screen.array()
    lines = get_provider().recognize(image) if ocr else [OcrLine(text, bbox, 0.99) for text, bbox in screen.lines]
    regions, separators = layout.extract_page(image, lines, "asset-0", 0)
    regions = layout.apply_virtual_coordinates([regions], [(0.0, 0.0)])
    blocks = layout.build_blocks(regions, separators, image.shape[0])
    return regions, blocks


def block_texts(block) -> str:
    return " ".join(region["text"] for region in block["regions"] if region["kind"] == "text").replace(" ", "")


def squash(text: str) -> str:
    return text.replace(" ", "")


# ---- frag_table_rows: 가로줄만 있는 표 ---------------------------------------------------------------------

def rule(s: Screen, x1: int = 40, x2: int = 860) -> None:
    s.draw.line([(x1, s.y), (x2, s.y)], fill=LINE, width=1)


def line_table(s: Screen, columns: list[str], rows: list[list[list[str]]], size: int = 18, x1: int = 40, x2: int = 860) -> None:
    """세로 테두리 없는 표: 머리글 위·아래와 행마다 가로줄만 긋는다. 칸 글자는 가운데 정렬, 칸 안 줄바꿈은 여러 줄."""
    width = (x2 - x1) / len(columns)
    face = font(size)

    def cell(text: str, index: int, top: int) -> None:
        s.y = top
        s.text(text, x=int(x1 + width * index + width / 2 - face.getlength(text) / 2), size=size, advance=False)

    rule(s, x1, x2)
    top = s.y + 12
    for index, label in enumerate(columns):
        cell(label, index, top)
    s.y = top + size + 14
    rule(s, x1, x2)
    for row in rows:
        top = s.y + 12
        for index, lines in enumerate(row):
            height = len(lines) * (size + 9)
            tallest = max(len(item) for item in row) * (size + 9)
            for k, text in enumerate(lines):
                cell(text, index, top + (tallest - height) // 2 + k * (size + 9))
        s.y = top + max(len(item) for item in row) * (size + 9) + 6
        rule(s, x1, x2)
    s.y += 22


TABLES = {
    "2cols": ("[필수] 강좌 수강 신청 정보 처리 동의", ["처리하는 항목", "보관하는 기간"], [
        [["수강생 이름, 연락처", "수강생 번호"], ["강좌가 끝난 날부터", "6개월 보관"]],
        [["결제 카드 회사명", "승인 번호"], ["결제한 날부터", "5년 보관"]],
    ], "위 처리를 거절할 수 있으며, 거절하시면 수강 신청이 제한됩니다."),
    "3cols": ("1.[필수] 캠핑장 예약 정보에 관한 사항", ["쓰는 목적", "받는 정보", "보관하는 기간"], [
        [["예약 확인과", "입실 안내"], ["예약자 이름,", "차량 번호"], ["퇴실한 날부터", "1년 이내"]],
        [["이용 요금 정산"], ["입금 계좌", "은행 이름"], ["정산이 끝난 날부터", "5년 이내"]],
        [["분실물 연락"], ["휴대폰 번호"], ["분실물 반환 후", "즉시 삭제"]],
    ], "예약 정보 처리를 거절하실 수 있으나, 이 경우 캠핑장 예약이 어렵습니다."),
    "4cols": ("[필수] 동호회 행사 참가자 정보 전달 안내", ["받는 곳", "전달 항목", "받는 곳의 목적", "받는 곳의 보관 기간"], [
        [["행사 대행사", "(가람기획)"], ["참가자 이름,", "생년월일"], ["행사장 출입", "명단 작성"], ["행사 종료일부터", "3개월"]],
        [["단체 보험사", "(누리손해보험)"], ["참가자 이름,", "휴대폰 번호"], ["단체 상해", "보험 가입"], ["보험 기간", "만료 시까지"]],
    ], "정보 전달을 거절하실 수 있으나, 거절하시면 행사에 참가할 수 없습니다."),
}


def table_screen(key: str) -> Screen:
    title, columns, rows, closing = TABLES[key]
    s = Screen(height=760)
    s.text("모임 신청서 작성", size=24, bold=True)
    s.text(title, size=20, bold=True)
    line_table(s, columns, rows)
    s.text(closing, size=17)
    return s


@pytest.mark.parametrize("key", sorted(TABLES))
def test_frag_table_rows_line_only_table_is_one_block(key):
    title, columns, rows, closing = TABLES[key]
    _, blocks = blocks_of(table_screen(key))
    assert len(blocks) == 1, [block["header"]["text"] for block in blocks]
    assert blocks[0]["header"]["text"] == title
    text = block_texts(blocks[0])
    assert all(squash(value) in text for row in rows for cell in row for value in cell)
    assert all(squash(label) in text for label in columns)


@pytest.mark.ocr
@pytest.mark.parametrize("key", sorted(TABLES))
def test_frag_table_rows_line_only_table_is_one_block_real_ocr(key):
    title, columns, rows, closing = TABLES[key]
    _, blocks = blocks_of(table_screen(key), ocr=True)
    assert len(blocks) == 1, [block["header"]["text"] for block in blocks]
    text = block_texts(blocks[0])
    assert squash(rows[-1][-1][-1]) in text and squash(columns[0]) in text


def test_frag_table_rows_guard_tables_split_by_sentence_stay_apart():
    """정렬된 행이 아닌 문장 줄이 두 표 사이에 있으면(가로선 x 범위가 같아도) 표는 따로다."""
    s = Screen(height=900)
    s.text("[필수] 사진 인화 주문 정보 처리 안내", size=20, bold=True)
    line_table(s, ["처리하는 항목", "쓰는 목적", "보관하는 기간"], [[["주문자 이름", "배송지"], ["인화 사진 배송"], ["배송 완료 후", "3개월"]]])
    s.text("위 정보 처리를 거절하시면 인화 주문을 받을 수 없습니다.", size=17)
    s.y += 30
    line_table(s, ["받는 곳", "전달 항목", "받는 곳의 목적"], [[["택배 회사"], ["받는 분 이름", "배송지"], ["사진 상자 배송"]]])
    s.text("택배 회사 전달을 거절하시면 매장에서 직접 받으셔야 합니다.", size=17)
    _, blocks = blocks_of(s)
    assert len(blocks) == 2, [block["header"]["text"] for block in blocks]
    assert "택배회사" not in block_texts(blocks[0]) and "택배회사" in block_texts(blocks[1])


def test_frag_table_rows_guard_full_width_separators_between_paragraph_blocks():
    """한 열짜리 문단 블록 사이의 구분선은 그대로 블록 구분선이다(x 범위가 같아도 칸 정렬이 없다)."""
    s = Screen(height=700)
    s.text("도서관 회원 정보 안내", size=22, bold=True)
    s.separator()
    s.text("대출 기록은 반납일부터 1년 동안 보관한 뒤 지웁니다.", size=18)
    s.text("연체 안내를 위해 휴대폰 번호를 씁니다.", size=18)
    s.text("주소는 상호대차 도서 배송에만 씁니다.", size=18)
    s.separator()
    s.text("희망 도서 신청 기록은 신청 처리 후 6개월 동안 보관합니다.", size=18)
    s.text("신청자 이름과 연락처는 입고 알림에만 씁니다.", size=18)
    s.text("신청 내역은 마이페이지에서 지울 수 있습니다.", size=18)
    _, blocks = blocks_of(s)
    assert len(blocks) == 2


# ---- frag_unlabeled_control: 스크롤바가 있는 모달 ---------------------------------------------------------------

ARROW = np.array([  # 스크롤바 위쪽 화살표: 연한 회색 삼각형 6×6 화소(테두리 없음, 가장자리 안티에일리어싱). 글자 크기 13px 화면 기준.
    [255, 255, 243, 243, 255, 255],
    [255, 243, 226, 226, 243, 255],
    [255, 229, 226, 226, 229, 255],
    [233, 226, 226, 226, 226, 233],
    [226, 226, 226, 226, 226, 226],
    [241, 239, 239, 239, 239, 241],
], dtype=np.uint8)


def scroll_arrow(s: Screen, top: int, style: str) -> None:
    """모달 오른쪽 끝 스크롤바 부품(같은 줄에 라벨 없음). arrow: 삼각형 화살표, box: 연한 테두리 사각 단추."""
    if style == "arrow":
        s.image.paste(Image.fromarray(ARROW).convert("RGB"), (s.image.width - 18, top))
    else:
        s.draw.rectangle([s.image.width - 24, top, s.image.width - 8, top + 16], outline=(205, 205, 205), width=1)


# (모달 제목, 홍보 문구, 스크롤바 부품 [(y, 모양)], 본문 글자 크기, 동의 블록 제목)
MODALS = {
    "promo3_top_arrow": ("포인트 카드 연결하기", ["카드를 연결하면 결제 금액의 1%가 쌓입니다.", "쌓인 금액은 다음 결제 때 바로 쓸 수 있습니다.", "가맹 매장: 서점, 문구점, 꽃집"],
                         [(70, "arrow")], 13, "[필수] 포인트 연결 정보 처리 안내"),
    "promo2_both_box": ("구독 서비스 연동", ["연동하면 매달 쿠폰 두 장을 드립니다.", "쿠폰은 30일 안에 써야 합니다."], [(70, "box"), (600, "box")], 15, "[필수] 구독 연동 정보 전달 안내"),
    "title_only_arrow": ("식당 예약 알림 설정", [], [(66, "arrow")], 13, "[선택] 예약 알림 연락처 처리 안내"),
}


def modal_screen(key: str) -> Screen:
    title, promo, parts, size, header = MODALS[key]
    s = Screen(height=640)
    s.y = 16
    s.text(title, x=300, size=20, bold=True, advance=False)
    s.text("×", x=850, size=20)
    s.y += 30
    for line in promo:
        s.text(line, x=60, size=size)
    s.y += 30
    s.text(header, size=size + 1)
    s.text("· 처리 목적: 연결한 카드의 적립 내역 조회", x=60, size=size)
    s.text("· 처리 항목: 카드 번호 뒤 네 자리, 이름", x=60, size=size)
    s.text("· 보관 기간: 연결을 해제할 때까지", x=60, size=size)
    s.text("· 처리를 거절하시면 카드 연결을 할 수 없습니다.", x=60, size=size)
    for top, style in parts:
        scroll_arrow(s, top, style)
    return s


def unlabeled_controls(regions):
    return [region for region in regions if region["kind"] == "control" and region.get("_label") is None]


@pytest.mark.parametrize("key", sorted(MODALS))
def test_frag_unlabeled_control_scrollbar_does_not_make_a_block(key):
    title, promo, parts, size, header = MODALS[key]
    regions, blocks = blocks_of(modal_screen(key))
    assert unlabeled_controls(regions), "합성 스크롤바 화살표가 컨트롤로 탐지돼야 이 테스트가 의미가 있다"
    assert len(blocks) == 1, [block["header"]["text"] for block in blocks]
    assert blocks[0]["header"]["text"] == header


@pytest.mark.ocr
@pytest.mark.parametrize("key", sorted(MODALS))
def test_frag_unlabeled_control_scrollbar_does_not_make_a_block_real_ocr(key):
    title, promo, parts, size, header = MODALS[key]
    regions, blocks = blocks_of(modal_screen(key), ocr=True)
    assert unlabeled_controls(regions)
    assert len(blocks) == 1, [block["header"]["text"] for block in blocks]
    assert squash(title) not in squash(blocks[0]["header"]["text"])


def test_frag_unlabeled_control_guard_labelled_checkbox_still_counts():
    """라벨이 붙은 체크박스는 그대로 동의 수단이다: 체크박스 + '…동의' 줄은 블록 제목이 된다."""
    s = Screen(height=500)
    s.text("가입 정보 입력", size=24, bold=True)
    s.y += 20
    s.labelled_checkbox("unchecked", "개인정보 수집 및 이용 동의", size=20)
    s.text("이름과 휴대폰 번호를 회원 확인에 씁니다.", size=17)
    _, blocks = blocks_of(s)
    assert len(blocks) == 1 and squash(blocks[0]["header"]["text"]) == "개인정보수집및이용동의"
    assert any(region["kind"] == "control" for region in blocks[0]["regions"])


# ---- frag_inline_header: 문장 속 '필수'·'선택' ------------------------------------------------------------------

INLINE = {
    "bare_mandatory": ("배송 정보 처리에 필수 동의가 필요하며, 거절하시면 주문 접수가 어렵습니다.", "배송 정보 처리 안내"),
    "paren_mandatory": ("아래 (필수) 표시 항목을 쓰지 않으면 진료 예약이 완료되지 않습니다.", "진료 예약 정보 안내"),
    "bracket_optional": ("이벤트 응모 시 [선택] 항목은 비워 두셔도 응모할 수 있습니다.", "경품 응모 정보 안내"),
}


def inline_screen(key: str) -> Screen:
    sentence, title = INLINE[key]
    s = Screen(height=520)
    s.text(title, x=300, size=22, bold=True)
    s.text("처리 목적", size=17, advance=False)
    s.text("요청하신 업무의 접수와 회신", x=220, size=17)
    s.text("처리 항목", size=17, advance=False)
    s.text("이름, 휴대폰 번호", x=220, size=17)
    s.text("보관 기간", size=17, advance=False)
    s.text("회신을 마친 날부터 3개월", x=220, size=17)
    s.y += 20
    s.text(sentence, size=16)
    return s


@pytest.mark.parametrize("key", sorted(INLINE))
def test_frag_inline_header_sentence_marker_is_not_a_header(key):
    sentence, title = INLINE[key]
    regions, blocks = blocks_of(inline_screen(key))
    line = next(region for region in regions if region["text"] == sentence)
    assert not line["_flags"]["header"]
    assert len(blocks) == 1, [block["header"]["text"] for block in blocks]
    assert squash(sentence) in block_texts(blocks[0])


@pytest.mark.ocr
@pytest.mark.parametrize("key", sorted(INLINE))
def test_frag_inline_header_sentence_marker_is_not_a_header_real_ocr(key):
    _, blocks = blocks_of(inline_screen(key), ocr=True)
    assert len(blocks) == 1, [block["header"]["text"] for block in blocks]


def test_frag_inline_header_guard_leading_and_trailing_markers_stay_headers():
    """줄 앞(번호 뒤 포함)·줄 끝 괄호 표지는 그대로 헤더다."""
    s = Screen(height=700)
    s.text("1.[필수] 숙소 예약 정보 처리 안내", size=20, bold=True)
    s.text("처리 목적: 객실 배정과 체크인 확인", size=17)
    s.text("보관 기간: 퇴실한 날부터 1년", size=17)
    s.y += 20
    s.text("숙소 소식 문자 받기 동의 (선택)", size=20, bold=True)
    s.text("처리 목적: 할인 객실 소식 문자 발송", size=17)
    s.text("보관 기간: 동의를 철회할 때까지", size=17)
    s.y += 20
    s.text("필수 정보 수집 안내", size=20, bold=True)
    s.text("처리 항목: 이름, 휴대폰 번호", size=17)
    s.text("보관 기간: 퇴실한 날부터 1년", size=17)
    _, blocks = blocks_of(s)
    assert [squash(block["header"]["text"]) for block in blocks] == ["1.[필수]숙소예약정보처리안내", "숙소소식문자받기동의(선택)", "필수정보수집안내"]


# ---- frag_repeated_title: 제목 줄 뒤에 같은 제목이 표시만 붙어 반복 -------------------------------------------------

REPEATED = {
    "trailing_paren": ("제휴 카드 발급 정보 제공 동의", "· 제휴 카드 발급 정보 제공 동의 (필수)"),
    "leading_bracket": ("맞춤 쿠폰 발송 정보 이용 동의", "[선택] 맞춤 쿠폰 발송 정보 이용 동의"),
    "numbered": ("여행자 보험 가입 정보 제공 동의", "1.[필수] 여행자 보험 가입 정보 제공 동의"),
}


def repeated_screen(first: str, second: str) -> Screen:
    s = Screen(height=520)
    s.labelled_checkbox("unchecked", first, size=22)
    s.y += 20
    s.text(second, x=60, size=17)
    s.text("· 제공받는 자: 누리손해보험", x=60, size=17)
    s.text("· 제공 항목: 이름, 생년월일", x=60, size=17)
    s.text("· 제공받는 자의 보유·이용 기간: 계약 만료 시까지", x=60, size=17)
    return s


@pytest.mark.parametrize("key", sorted(REPEATED))
def test_frag_repeated_title_detail_of_title_row_is_one_block(key):
    first, second = REPEATED[key]
    _, blocks = blocks_of(repeated_screen(first, second))
    assert len(blocks) == 1, [block["header"]["text"] for block in blocks]
    assert squash(first) in squash(blocks[0]["header"]["text"])
    assert any(region["kind"] == "control" for region in blocks[0]["regions"])


@pytest.mark.ocr
@pytest.mark.parametrize("key", sorted(REPEATED))
def test_frag_repeated_title_detail_of_title_row_is_one_block_real_ocr(key):
    first, second = REPEATED[key]
    _, blocks = blocks_of(repeated_screen(first, second), ocr=True)
    assert len(blocks) == 1, [block["header"]["text"] for block in blocks]


def test_frag_repeated_title_guard_different_titles_stay_apart():
    """제목 줄 뒤의 헤더가 다른 동의면(제목이 다르면) 따로 블록이다."""
    s = repeated_screen("개인정보 수집 및 이용 동의", "[선택] 광고 문자 수신 동의")
    _, blocks = blocks_of(s)
    assert len(blocks) == 2
