"""강조 기준선 — 구조 개선 5단계 A+B(2026-11-24 사용자 승인, thresholds 1.0.10).

원리(유형 ID):
- emph_baseline_prose_*(A): 강조 여부는 판정 단위의 '본문 문장 행'과 비교한다. 제목·버튼·강조 판정 대상 줄, 컨트롤과 같은 줄,
  한글 4자 미만 행, 내용 범위 밖 행(푸터·상태바 — 문구가 아니라 위치로 판별)을 표본에서 뺀다.
  emph_baseline_prose_footer: 내용 아래 떨어진 회색 푸터가 표본을 차지하지 않는다(검은 일반 항목을 색 강조로 읽지 않음).
  emph_baseline_prose_control_line: 컨트롤 옆 굵은 라벨 줄이 표본을 차지하지 않는다.
- emph_baseline_min_rows_*(B): 본문 문장 행이 baseline_prose_min_rows(4) 미만이면 판정 단위 기준선을 쓰지 않고 1.0.9 방식(레이아웃 블록
  본문 중앙값)을 그대로 둔다. 3·4·5행 변형으로 경계를 보인다. 값의 근거는 thresholds.yaml 주석(41장 표본 흔들림 실측)에 있다.
- emph_value_cell_*(2026-11-24 결정 5): 강조 여부는 값으로 본다(표 = 값 셀, '라벨: 값' 한 줄 = 값 부분, 문장 = 그 줄). 라벨만 굵으면 강조 없음.
- emph_baseline_bold_majority(#27 재현): 강조된 중요 줄이 보통 글씨보다 많은 블록 — 보통 글씨 본문 문장 행이 4행 이상이면 강조로 잡는다.

화면은 저장소의 나눔고딕으로 그리고 고정 OCR 결과(그린 글자의 bbox)로 돌린다. 문구·회사명은 원래 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import offline, rule_engine
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen

GRAY = (110, 110, 110)
LIGHT = (160, 160, 160)
BLUE = (0, 82, 204)


def analyse(screen: Screen, tmp_path, monkeypatch):
    path = tmp_path / "synthetic.png"
    screen.image.save(path)
    provider = FakeOcrProvider([OcrLine(text, bbox, 0.99) for text, bbox in screen.lines])
    monkeypatch.setattr(offline, "get_provider", lambda: provider)
    return offline.analyse_files([path])


def unit_of(result, needle: str):
    for view in result["blocks"]:
        if not view.merged_into and any(needle.replace(" ", "") in region["text"].replace(" ", "") for region in view.texts):
            return view
    raise AssertionError(needle)


def row(view, needle: str):
    return next(region for region in view.texts if needle.replace(" ", "") in region["text"].replace(" ", ""))


def status(result, view, rule_id: str) -> str:
    matches = [item["status"] for item in result["findings"] if item["rule_id"] == rule_id and item["consent_block_id"] == view.id]
    return rule_engine.worst(matches) if matches else "not_applicable"


def paragraph(s: Screen, lines, spacing: float = 1.5, **style) -> None:
    """문단 줄 간격(행 높이 이하)으로 이어진 여러 줄. spacing 이 작으면 줄 bbox 가 맞닿거나 겹친다."""
    for line in lines:
        s.text(line, advance=False, **style)
        s.y += int(style.get("size", 26) * spacing)
    s.y += int(style.get("size", 26) * 0.6)


# ---- emph_baseline_bold_majority / emph_baseline_min_rows: 굵은 중요 줄이 다수, 보통 글씨 본문 문장 행 3·4·5행 --------------------
REFUSAL_LINES = ["고객님은 위 정보 제공에 관한 동의를 거부할 권리가",
                 "있으나, 동의를 거부하실 경우 시음회 참가 신청이",
                 "접수되지 않으며 참가 안내 문자도 받으실 수",
                 "없다는 점을 미리 알려 드립니다."]


def bold_majority_screen(prose_rows: int, bold_targets: bool = True, spacing: float = 1.5) -> Screen:
    """제공받는 자·목적·보유기간(여러 줄) 6줄이 굵고 크고 진하다. 보통 글씨 = 제공 항목 1줄 + 거부권 문단 (prose_rows - 1)줄."""
    s = Screen(height=900)
    s.text("개인정보 제3자 제공 동의", size=30, bold=True)
    big = dict(size=24, bold=bold_targets, color=(25, 25, 25) if bold_targets else GRAY)
    small = dict(size=21, color=GRAY)
    s.text("제공받는 자: 해담양조 주식회사", **big)
    s.text("목적: 전통주 시음회 참가자 확인 및 기념품 발송", **big)
    paragraph(s, ["제공받는 자의 보유·이용 기간: 시음회 종료 후", "2개월 보관 후 파기(단, 다른 법령에 보존 의무가",
                  "있으면 그 기간 동안 보관하며 기념품 발송", "완료 시 함께 파기합니다)"], **big)
    s.text("제공 항목: 이름, 휴대전화번호, 배송지 주소", **small)
    paragraph(s, REFUSAL_LINES[: prose_rows - 1], spacing=spacing, **small)
    s.y += 40
    s.text("확인", x=420, size=26, bold=True)
    return s


@pytest.mark.parametrize("prose_rows", [4, 5])
def test_emph_baseline_bold_majority_detected_with_enough_prose(prose_rows, tmp_path, monkeypatch):
    result = analyse(bold_majority_screen(prose_rows), tmp_path, monkeypatch)
    view = unit_of(result, "해담양조")
    assert row(view, "해담양조")["visual_features"]["is_emphasized"], row(view, "해담양조")["visual_features"]
    assert status(result, view, "CMN-04-01") == "conforming"


@pytest.mark.parametrize("overlap", [0.0, 3.0, -4.0])
def test_emph_baseline_prose_touching_paragraph_lines(overlap):
    """문단 줄의 bbox 가 앞 줄 끝에 맞닿거나(0) 겹치거나(3) 조금 떨어져도(-4, 행 높이 이하) 같은 문단으로 내용 범위에 넣는다."""
    from app.services import pipeline
    from test_structure_units import screen
    rows = ["[선택] 개인정보 제3자 제공 동의", "제공받는 자: 소담인쇄", "제공 목적: 청첩장 시안 발송", "제공 항목: 이름, 주소",
            "제공받는 자의 보유·이용 기간: 발송 후 1개월", "위 정보 제공에 관한 동의를 거부할 권리가",
            "있으며 거부하시면 시안을 우편으로 받으실", "수 없고 화면에서만 확인하실 수 있다는 점을", "미리 안내하여 드리오니 참고하시기 바랍니다"]
    regions, defs, height = screen([rows])
    tail = [region for region in regions if region["text"] in rows[6:]]
    previous = next(region for region in regions if region["text"] == rows[5])
    for region in tail:
        top = previous["vy2"] - overlap
        shift = top - region["vy1"]
        region["vy1"] += shift; region["vy2"] += shift; region["bbox"][1] += shift; region["bbox"][3] += shift
        previous = region
    views, _, _ = pipeline.assess(regions, defs, [], {"document_type": "auto"}, height)
    prose = {region["text"] for region in pipeline.baseline_prose(views[0])}
    assert set(rows[6:]) <= prose, (overlap, prose)


def test_emph_baseline_min_rows_three_keeps_block_baseline(tmp_path, monkeypatch):
    """경계: 본문 문장 행 3행이면 판정 단위 기준선을 쓰지 않는다(1.0.9 방식 — 굵은 줄이 다수라 강조로 못 잡는 한계가 남는다)."""
    result = analyse(bold_majority_screen(3), tmp_path, monkeypatch)
    view = unit_of(result, "해담양조")
    assert not row(view, "해담양조")["visual_features"]["is_emphasized"], row(view, "해담양조")["visual_features"]


def test_emph_baseline_bold_majority_counterexample_plain_targets(tmp_path, monkeypatch):
    """반례: 대상 줄이 보통 글씨와 같은 크기·굵기·색이면 표본이 충분해도 강조가 아니다."""
    s = bold_majority_screen(5, bold_targets=False)
    result = analyse(s, tmp_path, monkeypatch)
    view = unit_of(result, "해담양조")
    assert not row(view, "해담양조")["visual_features"]["is_emphasized"], row(view, "해담양조")["visual_features"]
    assert status(result, view, "CMN-04-01") == "deficient"


# ---- emph_baseline_prose_footer: 내용 범위 밖 푸터(위치로 판별, 문구 목록 없음) -----------------------------------------
FOOTERS = {
    "company_info": ["상호 다온상사 대표 김가람", "사업자등록번호 123-45-67890", "주소 세종시 한누리대로 100", "통신판매업 신고 제2026-세종-0001",
                     "호스팅 제공 다온클라우드", "대표 메일 상담 가능 시간 안내",
                     "개인정보 보호책임자 이나래", "분쟁 조정 기관 연락처 안내", "에스크로 서비스 가입 사실 확인"],
    "link_list": ["회사 소개 바로가기", "매장 찾기 바로가기", "자주 묻는 질문 보기", "공지사항 전체 보기", "채용 정보 바로가기", "제휴 문의 바로가기",
                  "이벤트 당첨자 발표 보기", "매장 행사 일정 보기", "고객 후기 모아 보기"],
    "copyright": ["모든 콘텐츠의 저작권은 다온상사에 있습니다", "무단 전재 및 재배포를 금지합니다", "고객 상담 평일 오전 아홉시부터",
                  "오후 여섯시까지 운영합니다", "주말 및 공휴일은 휴무입니다", "앱 버전 정보 확인하기",
                  "서비스 점검 일정은 공지로 안내", "이용 환경 권장 사양 안내", "접근성 도움말 바로 보기"],
}


def footer_screen(footer: list[str]) -> Screen:
    s = Screen(height=1300)
    s.text("[선택] 이벤트 소식 수신을 위한 정보 수집·이용 동의", size=26, bold=True)
    s.text("수집 목적: 신상품 출시 및 할인 행사 안내", size=24, color=BLUE, underline=True)
    s.text("수집 항목: 이름, 휴대전화번호", size=24)
    s.text("보유 기간: 동의 철회 시까지", size=24, color=BLUE, underline=True)
    paragraph(s, ["귀하는 위 정보의 수집·이용 동의를 거부할 권리가", "있으며, 거부하시더라도 회원 가입과 상품 구매는",
                  "그대로 이용하실 수 있고 행사 안내만 받지", "못하게 됩니다. 언제든 다시 동의할 수 있습니다."], size=24)
    s.labelled_checkbox("unchecked", "위 내용에 동의합니다.", size=24)
    s.y += 160  # 내용과 떨어진 푸터(본문 문장 행보다 많다 — 카카오 마케팅 화면의 표본 오염 재현)
    for line in footer:
        s.text(line, size=20, color=LIGHT)
    return s


@pytest.mark.parametrize("name", sorted(FOOTERS))
def test_emph_baseline_prose_footer_excluded(name, tmp_path, monkeypatch):
    result = analyse(footer_screen(FOOTERS[name]), tmp_path, monkeypatch)
    view = unit_of(result, "신상품 출시")
    items = row(view, "이름, 휴대전화번호")
    assert not items["visual_features"]["is_emphasized"], items["visual_features"]
    assert status(result, view, "CMN-04-01") == "conforming", [f["reason"] for f in result["findings"] if f["rule_id"] == "CMN-04-01"]


# ---- emph_baseline_prose_control_line: 컨트롤과 같은 줄(라벨·링크)은 표본이 아니다 ------------------------------------------
CONTROL_LABELS = {
    "choice_rows": ["문자 안내 수신 방법 선택하기", "전자우편 안내 수신 방법 선택하기", "앱 알림 안내 수신 방법 선택하기",
                    "우편 안내 수신 방법 선택하기", "전화 안내 수신 방법 선택하기"],
    "view_links": ["약정 내용 전체 펼쳐서 읽어 보기", "세부 안내 사항 펼쳐서 확인하기", "개인정보 보관 정책 자세히 보기",
                   "자주 묻는 질문 함께 살펴보기", "변경 이력 한눈에 확인하기"],
    "agree_rows": ["위 목적에 대한 동의 여부 선택", "위 기간에 대한 동의 여부 선택", "위 항목에 대한 동의 여부 선택",
                   "위 제공처에 대한 동의 여부 선택", "위 안내에 대한 동의 여부 선택"],
}


def control_line_screen(labels: list[str]) -> Screen:
    s = Screen(height=1300)
    s.text("[필수] 개인정보 제3자 제공 동의", size=26, bold=True)
    s.text("제공받는 자: 누리택배", size=24, color=BLUE, bold=True)
    s.text("제공 목적: 주문 상품 배송", size=24, color=BLUE, bold=True)
    s.text("제공받는 자의 보유·이용 기간: 배송 완료 후 3개월", size=24, color=BLUE, bold=True)
    s.text("제공 항목: 이름, 주소, 휴대전화번호", size=22, color=GRAY)
    paragraph(s, ["동의를 거부할 권리가 있으나 거부하시면 상품을", "받아보실 수 없어 주문 접수가 취소된다는 점을",
                  "미리 알려 드리니 확인하신 뒤 선택하여 주시기", "바랍니다. 선택 후 다음 단계로 이동합니다."], size=22, color=GRAY)
    for label in labels:
        s.labelled_checkbox("unchecked", label, size=24, bold=True, color=BLUE)
    return s


@pytest.mark.parametrize("name", sorted(CONTROL_LABELS))
def test_emph_baseline_prose_control_line_excluded(name, tmp_path, monkeypatch):
    result = analyse(control_line_screen(CONTROL_LABELS[name]), tmp_path, monkeypatch)
    view = unit_of(result, "누리택배")
    assert row(view, "누리택배")["visual_features"]["is_emphasized"], row(view, "누리택배")["visual_features"]
    assert status(result, view, "CMN-04-01") == "conforming"


# ---- emph_value_cell: 라벨 셀만 굵은 표는 강조가 아니다(검수자 확정 판정 web_beautypoint_partner_01 '라벨만 굵게, 내용은 강조 없음' 미흡) ----
# 원리(2026-11-24 결정 5 — 새 기준이 아니라 확정 판정과 'CLAUDE.md: 판정 가능 여부는 값 셀로 본다'에 맞춤): 강조 여부는 값으로 본다.
# 표(라벨 열·머리글 행)는 값 셀, '라벨: 값' 한 줄은 값 부분, 문장은 그 줄. 라벨만 굵고 값은 보통이면 강조 없음.
LABEL_TABLES = {
    "recipient_first": [("제공받는 자", "다솜보험중개"), ("제공 목적", "자동차 보험 견적 안내"), ("제공 항목", "이름, 생년월일"), ("제공받는 자의 보유·이용 기간", "견적 안내 후 3개월")],
    "purpose_first": [("제공 목적", "가전 설치 일정 조율"), ("제공받는 자", "바른설치서비스"), ("제공 항목", "이름, 주소"), ("제공받는 자의 보유·이용 기간", "설치 완료 후 1개월")],
    "long_values": [("제공받는 자", "한결여행 및 현지 협력 여행사"), ("제공 목적", "단체 여행 일정 안내와 숙소 배정"), ("제공 항목", "이름, 여권 영문명"),
                    ("제공받는 자의 보유·이용 기간", "여행 종료일로부터 6개월")],
}


def label_table_screen(table, bold_values: bool) -> Screen:
    s = Screen(height=1100)
    s.text("[선택] 개인정보 제3자 제공 동의", size=26, bold=True)
    for label, value in table:
        s.text(label, x=40, size=22, bold=True, advance=False)
        strong = bold_values and label != "제공 항목"  # 일반 항목은 강조 대상이 아니다
        s.text(value, x=420, size=22, bold=strong, color=BLUE if strong else None)
    paragraph(s, ["동의를 거부할 권리가 있으며 거부하셔도 본 서비스는", "그대로 이용하실 수 있고 해당 안내만 받으실 수",
                  "없습니다. 동의는 언제든지 철회할 수 있으며 철회 후", "에는 지체 없이 파기합니다. 문의는 고객센터로 해 주세요."], size=22, color=GRAY)
    s.labelled_checkbox("unchecked", "위 제공에 동의합니다.", size=22)
    return s


@pytest.mark.parametrize("name", sorted(LABEL_TABLES))
def test_emph_value_cell_label_only_bold_is_not_emphasis(name, tmp_path, monkeypatch):
    result = analyse(label_table_screen(LABEL_TABLES[name], bold_values=False), tmp_path, monkeypatch)
    view = unit_of(result, LABEL_TABLES[name][0][1])
    assert status(result, view, "CMN-04-01") == "deficient", [f["reason"] for f in result["findings"] if f["rule_id"] == "CMN-04-01"]


@pytest.mark.parametrize("name", sorted(LABEL_TABLES))
def test_emph_value_cell_bold_values_are_emphasis(name, tmp_path, monkeypatch):
    result = analyse(label_table_screen(LABEL_TABLES[name], bold_values=True), tmp_path, monkeypatch)
    view = unit_of(result, LABEL_TABLES[name][0][1])
    assert status(result, view, "CMN-04-01") == "conforming", [f["reason"] for f in result["findings"] if f["rule_id"] == "CMN-04-01"]


INLINE_PAIRS = {
    "inline_recipient": [("제공받는 자", "가온보험중개"), ("제공 목적", "여행자 보험 가입 안내"), ("제공 항목", "이름, 생년월일"),
                         ("제공받는 자의 보유·이용 기간", "안내 후 3개월")],
    "inline_purpose": [("제공 목적", "정기 배송 일정 안내"), ("제공받는 자", "새봄물류"), ("제공 항목", "이름, 주소"),
                       ("제공받는 자의 보유·이용 기간", "배송 종료 후 1개월")],
    "inline_long": [("제공받는 자", "하늘빛여행 및 현지 안내 협력사"), ("제공 목적", "단체 관광 일정 안내와 숙소 배정 확인"),
                    ("제공 항목", "이름, 영문 성명"), ("제공받는 자의 보유·이용 기간", "여행 종료일로부터 6개월")],
}


def inline_screen(pairs, bold_values: bool) -> Screen:
    """'라벨: 값' 한 줄(OCR 한 행). 라벨은 굵게, 값은 bold_values 일 때만 굵게."""
    s = Screen(height=1100)
    s.text("[선택] 개인정보 제3자 제공 동의", size=26, bold=True)
    for label, value in pairs:
        left = s.text(label + ": ", size=22, bold=True, advance=False)
        strong = bold_values and label != "제공 항목"
        right = s.text(value, x=int(left[2]) + 2, size=22, bold=strong, color=BLUE if strong else None)
        (_, box2), (_, box1) = s.lines.pop(), s.lines.pop()
        s.lines.append((label + ": " + value, (box1[0], min(box1[1], box2[1]), box2[2], max(box1[3], box2[3]))))
    paragraph(s, ["동의를 거부할 권리가 있으며 거부하셔도 본 서비스는", "그대로 이용하실 수 있고 해당 안내만 받으실 수",
                  "없습니다. 동의는 언제든지 철회할 수 있으며 철회 후", "에는 지체 없이 파기합니다. 문의는 고객센터로 해 주세요."], size=22, color=GRAY)
    s.labelled_checkbox("unchecked", "위 제공에 동의합니다.", size=22)
    return s


@pytest.mark.parametrize("name", sorted(INLINE_PAIRS))
def test_emph_value_cell_inline_label_only_bold_is_not_emphasis(name, tmp_path, monkeypatch):
    result = analyse(inline_screen(INLINE_PAIRS[name], bold_values=False), tmp_path, monkeypatch)
    view = unit_of(result, INLINE_PAIRS[name][0][1])
    assert status(result, view, "CMN-04-01") == "deficient", [f["reason"] for f in result["findings"] if f["rule_id"] == "CMN-04-01"]


@pytest.mark.parametrize("name", sorted(INLINE_PAIRS))
def test_emph_value_cell_inline_bold_value_is_emphasis(name, tmp_path, monkeypatch):
    result = analyse(inline_screen(INLINE_PAIRS[name], bold_values=True), tmp_path, monkeypatch)
    view = unit_of(result, INLINE_PAIRS[name][0][1])
    assert status(result, view, "CMN-04-01") == "conforming", [f["reason"] for f in result["findings"] if f["rule_id"] == "CMN-04-01"]


def test_emph_value_cell_corrected_region_follows_reviewer():
    """사람이 강조 속성을 고친 영역은 값 부분 자동 판정(value_emphasized)보다 고친 is_emphasized 를 따른다."""
    from app.services.rule_engine import value_emphasized
    region = {"id": "r1", "text": "제공받는 자: 가온보험중개", "visual_features": {"is_emphasized": True, "value_emphasized": False}}
    assert not value_emphasized([region])
    assert value_emphasized([{**region, "corrected": True}])
    label_only = [{"id": "r2", "text": "제공받는 자", "visual_features": {"is_emphasized": True}},
                  {"id": "r3", "text": "가온보험중개", "visual_features": {"is_emphasized": False}}]
    assert not value_emphasized(label_only)


@pytest.mark.parametrize("name", sorted(INLINE_PAIRS))
def test_emph_value_cell_inline_whole_row_underlined_is_emphasis(name, tmp_path, monkeypatch):
    """'라벨: 값' 줄 전체에 그은 밑줄(라벨부터 값까지 한 선)은 값 부분의 밑줄이기도 하다(값 부분만 잘라 재면 선이 라벨 쪽으로 이어져 놓친다)."""
    s = Screen(height=1100)
    s.text("[선택] 개인정보 제3자 제공 동의", size=26, bold=True)
    for label, value in INLINE_PAIRS[name]:
        plain = label == "제공 항목"
        s.text(label + ": " + value, size=22, color=GRAY if plain else None, underline=not plain)
    paragraph(s, ["동의를 거부할 권리가 있으며 거부하셔도 본 서비스는", "그대로 이용하실 수 있고 해당 안내만 받으실 수",
                  "없습니다. 동의는 언제든지 철회할 수 있으며 철회 후", "에는 지체 없이 파기합니다. 문의는 고객센터로 해 주세요."], size=22, color=GRAY)
    s.labelled_checkbox("unchecked", "위 제공에 동의합니다.", size=22)
    result = analyse(s, tmp_path, monkeypatch)
    view = unit_of(result, INLINE_PAIRS[name][0][1])
    assert status(result, view, "CMN-04-01") == "conforming", [f["reason"] for f in result["findings"] if f["rule_id"] == "CMN-04-01"]
