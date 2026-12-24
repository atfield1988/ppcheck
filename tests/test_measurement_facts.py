"""계측과 사유는 사실대로(2026-12-24 사용자 지시 묶음 6 e, 외부 감사 검증 IA-36·37·145·147). OCR 없음.

- UNMEASURED-LINE(IA-36): 글자의 크기·굵기·색을 재지 못한 줄은 '강조 없음'이 아니다 — 미흡이 아니라 확인필요다.
- ROUNDED-COMPARE(IA-37): 임계값은 저장하는 값(소수 4자리로 반올림한 값)으로 비교한다. 저장된 값과 판정이 어긋나지 않는다.
- SMALL-TEXT-FACT(IA-145): 작은 글씨 점검의 적합 사유는 잰 것만 말한다. 판정 조건은 바꾸지 않는다(값만 작고 라벨은 본문 크기인 칸은 적합 그대로 — 받아들인 한계).
- SEARCH-AREA(IA-147): '화면에 없다'는 판정에는 어디를 찾았는지(탐색 범위) 근거가 남는다.
"""
from __future__ import annotations

import cv2
import numpy as np
import pytest

from app import config
from app.services import image_features as features
from app.services.image_features import LineMetrics, r4
from screens import BLUE, Screen
from table_screens import consent_table
from test_table_blank_cells import analyse, found  # noqa: F401 (analyse 는 fixture)

REFUSAL = "동의를 거부할 권리가 있으며, 거부하셔도 불이익이 없습니다."
GREY = (120, 120, 120)


def hide(screen: Screen, how: str, bbox) -> None:
    """글자는 OCR 줄에 있으나 그 자리의 화소로는 잴 수 없게 만든다. covered: 불투명한 상자로 가림, blank: OCR 상자가 빈 곳을 가리킴."""
    x1, y1, x2, y2 = (int(v) for v in bbox)
    if how == "covered":
        screen.draw.rectangle([x1 - 14, y1 - 6, x2 + 14, y2 + 6], fill=(60, 60, 60))
    elif how == "blank":
        screen.draw.rectangle([x1 - 14, y1 - 2, x2 + 14, y2 + 2], fill=screen.bg)


def draw_value(screen: Screen, value: str, x: int, how: str, size: int = 24) -> None:
    """how: plain·bold·blue = 보통·강조, faint = 바탕과 거의 같은 색, covered·blank = hide."""
    color = {"blue": BLUE, "faint": (250, 250, 250)}.get(how)
    bbox = screen.text(value, x=x, size=size, color=color, bold=how == "bold", advance=False)
    if how in ("covered", "blank"):
        hide(screen, how, bbox)


def label_table(title: str, rows: list[tuple[str, list[str], list[str]]]) -> Screen:
    """라벨 열 표: (라벨, 값 줄들, 줄마다 그리는 방법)."""
    s = Screen(width=1000, height=760)
    s.labelled_checkbox("unchecked", title)
    for label, values, how in rows:
        s.text(label, x=40, size=24, advance=False)
        for value, way in zip(values, how):
            draw_value(s, value, 300, way)
            s.y += 32
        s.y += 26
    s.text(REFUSAL, size=24)
    return s


def retention_table(*how: str, values: tuple[str, ...] = ("강좌 수료일로부터 1년",)) -> Screen:
    return label_table("[선택] 강좌 만족도 조사 정보 수집·이용 동의", [
        ("수집 목적", ["강좌 만족도 조사와 통계 작성"], ["plain"]), ("보유 기간", list(values), list(how)), ("수집 항목", ["이름, 수강 과목"], ["plain"])])


def recipient_table(how: str) -> Screen:
    return label_table("[선택] 개인정보 제3자 제공 동의", [
        ("제공받는 자", ["주식회사 가람문화(02-000-0000)"], [how]), ("제공 목적", ["공동 강좌 운영"], ["bold"]), ("제공 항목", ["이름, 연락처"], ["plain"]),
        ("제공받는 자의 보유 기간", ["제공일로부터 1년"], ["bold"])])


def sentence_page(how: str) -> Screen:
    s = Screen(width=1000, height=520)
    s.labelled_checkbox("unchecked", "[선택] 새 강좌 소식 광고성 정보 수신 동의")
    draw_value(s, "새 강좌 홍보를 위해 문자로 연락드립니다.", 40, how)
    s.y += 46
    s.text("수신 번호는 회원 정보에 적은 번호입니다.", size=24)
    s.text("동의는 언제든지 철회할 수 있습니다.", size=24)
    return s


def inline_page(how: str) -> Screen:
    """'라벨: 값' 한 줄. 라벨은 보통 글씨로 잘 재어지고 값 부분만 how 로 그린다."""
    s = Screen(width=1000, height=560)
    s.labelled_checkbox("unchecked", "[선택] 강좌 만족도 조사 정보 수집·이용 동의")
    s.text("수집 목적: 강좌 만족도 조사와 통계 작성", size=24)
    s.text("수집 항목: 이름, 수강 과목", size=24)
    left = s.text("보유 기간: ", size=24, advance=False)
    draw_value(s, "강좌 수료일로부터 일 년 동안 보관", int(left[2]) + 6, how)
    (_, a), (_, b) = s.lines[-2:]
    s.lines[-2:] = [("보유 기간: 강좌 수료일로부터 일 년 동안 보관", (a[0], a[1], b[2], a[3]))]
    s.y += 46
    s.text(REFUSAL, size=24)
    return s


SCREENS = {"label-table": retention_table, "recipient": recipient_table, "sentence": sentence_page, "inline-value": inline_page}
LABELS = {"label-table": "보유 및 이용 기간", "recipient": "제공받는 자", "sentence": "홍보", "inline-value": "보유 및 이용 기간"}


@pytest.mark.parametrize("how", ["covered", "blank", "faint"])
@pytest.mark.parametrize("name", sorted(SCREENS))
def test_UNMEASURED_LINE_needs_review(name, how, analyse):  # noqa: F811
    """잴 수 없는 중요 내용: 가린 화면, 글자 상자가 어긋난 줄, 바탕과 거의 같은 색."""
    status, reason = found(analyse(SCREENS[name](how)), "CMN-04-01")
    assert status == "needs_review", (status, reason)
    assert "재지 못" in reason and LABELS[name] in reason and "강조(크기·색·굵기·밑줄)되어 있지 않습니다" not in reason, reason


@pytest.mark.parametrize("how,expected", [("plain", "deficient"), ("bold", "conforming"), ("blue", "conforming")])
@pytest.mark.parametrize("name", sorted(SCREENS))
def test_UNMEASURED_LINE_measured_lines_unchanged(name, how, expected, analyse):  # noqa: F811
    """대조: 잴 수 있는 줄은 전과 같다 — 보통 글씨는 미흡, 강조는 적합."""
    assert found(analyse(SCREENS[name](how)), "CMN-04-01")[0] == expected


@pytest.mark.parametrize("how,expected", [(("plain", "covered"), "needs_review"), (("covered", "plain"), "needs_review"), (("bold", "covered"), "conforming"), (("plain", "plain"), "deficient")])
def test_UNMEASURED_LINE_one_of_two_lines(how, expected, analyse):  # noqa: F811
    """값 두 줄 중 한 줄만 잴 수 없으면: 나머지가 강조면 적합, 보통 글씨면 못 잰 줄이 강조인지 몰라 확인필요."""
    status, reason = found(analyse(retention_table(*how, values=("강좌 수료일로부터 일 년 동안 보관하고", "기간이 끝나면 지체 없이 파기합니다"))), "CMN-04-01")
    assert status == expected, (status, reason)


@pytest.mark.parametrize("how", ["covered", "blank", "faint"])
def test_UNMEASURED_LINE_general_item_is_not_over_emphasis(how, analyse):  # noqa: F811
    """대조: 강조 대상이 아닌 항목 줄을 못 재어도 판정에 영향이 없다."""
    s = label_table("[선택] 강좌 만족도 조사 정보 수집·이용 동의", [
        ("수집 목적", ["강좌 만족도 조사와 통계 작성"], ["plain"]), ("수집 항목", ["이름, 수강 과목"], [how]), ("보유 기간", ["강좌 수료일로부터 1년"], ["bold"])])
    assert found(analyse(s), "CMN-04-01")[0] == "conforming"


# --- ROUNDED-COMPARE --------------------------------------------------------------------------------------------------

EMPHASIS = config.thresholds()["emphasis"]


def line(height: float = 20.0, stroke: float = 0.1, text=(20.0, 0.0, 0.0), background=(100.0, 0.0, 0.0)) -> LineMetrics:
    return LineMetrics(font_height_px=r4(height), stroke_ratio=r4(stroke), text_lab=text, background_lab=background)


def flags(metrics: LineMetrics, base: LineMetrics) -> dict:
    return features.emphasis_features(metrics, features.baseline_of([base]), EMPHASIS)


def test_ROUNDED_COMPARE_font_scale():
    """확대 배율 3으로 잰 글자 높이는 1/3px 단위다. 저장된 비율이 임계값이면 '큼'이다."""
    limit, checked = EMPHASIS["font_scale_ratio_min"], 0
    for base in range(36, 150):
        for height in range(base, base * 2):
            result = flags(line(height / 3), line(base / 3))
            if result["font_scale_ratio"] == limit and r4(height / 3 - base / 3) >= EMPHASIS["font_scale_min_delta_px"]:
                checked += 1
                assert result["is_larger"], (height / 3, base / 3)
    assert checked > 10


def test_ROUNDED_COMPARE_stroke():
    limit, checked = EMPHASIS["stroke_density_ratio_min"], 0
    for base in range(800, 1600):
        for stroke in (r4(base / 10000 * limit), r4(base / 10000 * limit - 0.0001)):
            result = flags(line(stroke=stroke), line(stroke=base / 10000))
            checked += result["stroke_density"] == limit
            assert result["is_bold"] == (result["stroke_density"] >= limit), (stroke, base)
    assert checked > 10


@pytest.mark.parametrize("gap", [0.0, 0.00002, 0.00004])
def test_ROUNDED_COMPARE_colour_and_background(gap):
    """색차 49.99998 은 50.0 으로 저장된다 — 저장된 값으로 비교하면 색 강조다. 배경 대비도 같다."""
    colour = EMPHASIS["color_distance_min"] - gap
    result = flags(line(text=(20.0, colour, 0.0)), line())
    assert result["color_distance"] == EMPHASIS["color_distance_min"] and result["color_highlight"]
    background = EMPHASIS["background_contrast_min"] * 100 - gap * 100
    assert flags(line(background=(100.0, background, 0.0)), line())["color_highlight"]


@pytest.mark.parametrize("gap", [0.0, 0.00002, 0.00004])
def test_ROUNDED_COMPARE_weak_signals(gap):
    """약한 신호 두 가지(굵기 + 색)도 저장된 값으로 센다."""
    result = flags(line(stroke=0.105, text=(20.0, EMPHASIS["soft_color_min"] - gap, 0.0)), line(stroke=0.1))
    assert result["color_distance"] == EMPHASIS["soft_color_min"] and result["stroke_density"] == EMPHASIS["soft_stroke_min"]
    assert result["combined_emphasis"]


def test_ROUNDED_COMPARE_below_the_limit_is_unchanged():
    """대조: 저장된 값이 임계값보다 작으면 그대로 강조가 아니다."""
    assert not flags(line(23.0), line(20.0))["is_larger"]
    assert not flags(line(stroke=0.1119), line(stroke=0.1))["is_bold"]
    assert not flags(line(text=(20.0, 49.999, 0.0)), line())["color_highlight"]


CHECKBOX = config.thresholds()["checkbox"]


def toggle(strong: int, weak: int, strong_share: float) -> np.ndarray:
    """채도(0~255)가 두 가지인 토글 모양 상자. 평균 채도를 임계값 바로 아래로 맞춘다."""
    body = np.zeros((50, 100), np.uint8)
    body.reshape(-1)[:] = weak
    body.reshape(-1)[:int(round(5000 * strong_share))] = strong
    hsv = np.full((70, 120, 3), (0, 0, 255), np.uint8)
    hsv[10:60, 10:110] = np.dstack([np.full_like(body, 60), body, np.full_like(body, 150)])
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)


def test_ROUNDED_COMPARE_control_saturation():
    """토글의 저장된 채도가 켜짐 임계값이면 켜짐이다(반올림 전 값이 아주 조금 작아도)."""
    limit, checked = CHECKBOX["checked_saturation_min"], 0
    for step in range(0, 1001):
        control = features.classify_control(toggle(90, 60, step / 1000), (10, 10, 110, 60), "toggle", CHECKBOX)
        checked += control.saturation == limit
        assert (control.checked is True) == (control.saturation >= limit), (step, control)
    assert checked


def test_ROUNDED_COMPARE_control_density():
    """채움 비율도 저장된 값으로 비교한다: 하한(= checked_fill_density_min - ambiguous_margin)은 '선택 안 됨'이 아니라 판정 불가다."""
    low = r4(CHECKBOX["checked_fill_density_min"] - CHECKBOX["ambiguous_margin"])
    seen = set()
    for inked in range(0, 1400, 2):
        image = np.full((106, 106, 3), 255, np.uint8)
        inner = np.full((52, 52, 3), 255, np.uint8)   # classify_control 이 보는 안쪽(100px 상자의 24% 안)
        inner.reshape(-1, 3)[:inked] = (40, 40, 40)
        image[27:79, 27:79] = inner
        control = features.classify_control(image, (3, 3, 103, 103), "checkbox", CHECKBOX)
        if control.fill_density <= CHECKBOX["checked_fill_density_min"]:
            seen.add(control.fill_density >= low)
            assert (control.checked is False) == (control.fill_density < low), (inked, control)
    assert seen == {True, False}


# --- SMALL-TEXT-FACT --------------------------------------------------------------------------------------------------

def small_value(name: str, size: int) -> Screen:
    title = "[선택] 강좌 만족도 조사 정보 수집·이용 동의"
    if name == "header-table":
        s = Screen(width=1000, height=560)
        s.labelled_checkbox("unchecked", title)
        for x, value in ((40, "수집 목적"), (380, "수집 항목"), (640, "보유 기간")):
            s.text(value, x=x, size=24, advance=False)
        s.y += 48
        for x, value, px in ((40, "강좌 만족도 조사와 통계", 24), (380, "이름, 수강 과목", 24), (640, "강좌 수료일로부터 1년", size)):
            s.text(value, x=x, size=px, bold=px != 24, advance=False)
        s.y += 60
    else:
        s = Screen(width=1000, height=760)
        s.labelled_checkbox("unchecked", title if name == "label-table" else "[선택] 개인정보 제3자 제공 동의")
        rows = [("수집 목적", "강좌 만족도 조사와 통계 작성", 24), ("수집 항목", "이름, 수강 과목", 24), ("보유 기간", "강좌 수료일로부터 1년", size)]
        if name == "recipient":
            rows = [("제공받는 자", "주식회사 가람문화(02-000-0000)", size), ("제공 목적", "공동 강좌 운영", 24), ("제공 항목", "이름, 연락처", 24), ("제공받는 자의 보유 기간", "제공일로부터 1년", 24)]
        for label, value, px in rows:
            s.text(label, x=40, size=24, advance=False)
            s.text(value, x=360, size=px, bold=px != 24)
            s.y += 14
    s.text(REFUSAL, size=24)
    s.text("궁금한 점은 고객센터로 문의해 주세요.", size=24)
    return s


SMALL = {"label-table": "보유 및 이용 기간", "header-table": "보유 및 이용 기간", "recipient": "제공받는 자"}


@pytest.mark.parametrize("name", sorted(SMALL))
def test_SMALL_TEXT_FACT_small_value_is_said(name, analyse):  # noqa: F811
    """값만 작은 화면: 판정(적합)은 그대로 두고, 사유는 작은 줄이 있다는 것과 어느 내용인지를 말한다."""
    status, reason = found(analyse(small_value(name, 14)), "CMN-03-02")
    assert status == "conforming", (status, reason)
    assert "본문보다 작지 않음" not in reason and "작은 글씨로 된 줄이 있" in reason and SMALL[name] in reason, reason


@pytest.mark.parametrize("name", sorted(SMALL))
def test_SMALL_TEXT_FACT_no_small_line(name, analyse):  # noqa: F811
    """작은 줄이 없으면 없다고만 말한다. '작지 않다'고 넓게 말하지 않는다(조금 작은 글씨는 지적하지 않으므로)."""
    status, reason = found(analyse(small_value(name, 24)), "CMN-03-02")
    assert status == "conforming" and "뚜렷하게 작은 줄은 없" in reason and "본문보다 작지 않음" not in reason, reason


@pytest.mark.parametrize("how", ["covered", "blank", "faint"])
def test_SMALL_TEXT_FACT_unmeasured_line_is_said(how, analyse):  # noqa: F811
    status, reason = found(analyse(retention_table(how)), "CMN-03-02")
    assert status == "conforming" and "재지 못한 줄" in reason and "보유 및 이용 기간" in reason, reason


def test_SMALL_TEXT_FACT_rule_is_unchanged(analyse):  # noqa: F811
    """대조: 라벨까지 모두 작으면 전처럼 지적한다."""
    s = Screen(width=1000, height=560)
    s.labelled_checkbox("unchecked", "[선택] 강좌 만족도 조사 정보 수집·이용 동의")
    for value, px in (("수집 목적: 강좌 만족도 조사와 통계 작성", 24), ("수집 항목: 이름, 수강 과목", 24), ("보유 기간: 강좌 수료일로부터 1년", 14), (REFUSAL, 24), ("궁금한 점은 고객센터로 문의해 주세요.", 24)):
        s.text(value, size=px)
    status, reason = found(analyse(s), "CMN-03-02")
    assert status == "deficient" and "본문보다 작은 글씨로 표시" in reason, (status, reason)


# --- SEARCH-AREA ------------------------------------------------------------------------------------------------------

def page(*rows: str, box: bool = False) -> Screen:
    s = Screen(width=1000, height=80 + 50 * len(rows))
    if box:
        s.labelled_checkbox("unchecked", rows[0])
        rows = rows[1:]
    for value in rows:
        s.text(value, size=24)
    return s


BODY = ("수집 목적: 강좌 만족도 조사", "수집 항목: 이름, 수강 과목", "보유 기간: 강좌 수료일로부터 1년", REFUSAL)
MARKETING = ("수집 목적: 새 강좌 홍보 및 마케팅 활용", "수집 항목: 이름, 휴대전화번호", "보유 기간: 동의 철회 시까지")
NEWS = ("수집 목적: 새 강좌 소식 안내", "수집 항목: 이름, 회원 번호", "보유 기간: 동의 철회 시까지", "동의는 언제든지 철회할 수 있습니다.")
PROVISION = ("제공 목적: 공동 강좌 운영", "제공 항목: 이름, 연락처", "제공받는 자의 보유·이용 기간: 제공일로부터 1년", REFUSAL)
ABSENT = {
    "no-control": ("CMN-05-01", page("[선택] 강좌 만족도 조사 정보 수집·이용 동의", *BODY), "찾지 못했습니다"),
    "no-control-provision": ("CMN-05-01", page("[필수] 개인정보 제3자 제공 안내", "제공받는 자: 주식회사 가람문화(02-000-0000)", *PROVISION[:3]), "안내로만 처리"),
    "dismiss-only": ("CMN-05-01", page("[필수] 개인정보 제3자 제공 동의", "제공받는 자: 주식회사 가람문화(02-000-0000)", *PROVISION, "확인"), "닫는 버튼"),
    "reception-only": ("C5-01", page("[선택] 광고성 정보 수신 동의(문자)", "새 강좌 소식을 문자로 보내 드립니다.", "동의는 언제든지 철회할 수 있습니다.", box=True), "찾지 못했습니다"),
    "processing-only": ("C5-02", page("[선택] 마케팅 활용 동의", *MARKETING, "동의하지 않으시면 새 강좌 혜택 안내를 받으실 수 없습니다.", box=True), "수신 동의가 화면에 없습니다"),
    "no-media": ("C5-03", page("[선택] 광고성 정보 수신 동의", *NEWS, box=True), "적혀 있지 않"),
    "no-media-explicit": ("C5-02", page("[선택] 광고성 정보 수신 동의", *NEWS, box=True), "적혀 있지 않"),
    "no-recipient": ("C3-02", page("[선택] 개인정보 제3자 제공 동의", *PROVISION, box=True), "화면에 없어"),
    "no-contact": ("C3-02", page("[선택] 개인정보 제3자 제공 동의", "제공받는 자: 주식회사 가람문화", *PROVISION, box=True), "연락처가 표시되지 않았습니다"),
    "night": ("C5-04", page("[선택] 광고성 정보 수신 동의(문자)", *NEWS, "야간(오후 9시 이후)에도 광고 문자를 보내 드립니다.", box=True), "별도 동의 수단이 없습니다"),
    "ad-message": ("SPAM-OUT-02", page("(광고) 가람문화 새 강좌 안내", "이번 주말 새 강좌를 열어요.", "무료수신거부 080-000-0000"), "보이지 않습니다"),
    "provision-word": ("CMN-03-01", page("[선택] 개인정보 수집·이용·제공 동의", *BODY, "회사는 위 개인정보를 수집·이용·제공합니다.", box=True), "제공받는 자를 화면에서 찾지 못했습니다"),
}


@pytest.mark.parametrize("name", sorted(ABSENT))
def test_SEARCH_AREA_absence_says_where_it_looked(name, analyse):  # noqa: F811
    rule, screen, words = ABSENT[name]
    result = analyse(screen)
    hits = [item for item in result["findings"] if item["rule_id"] == rule and words in item["reason"]]
    assert hits, [(item["rule_id"], item["status"], item["reason"]) for item in result["findings"] if item["rule_id"] == rule]
    for item in hits:
        areas = [part for part in item["evidence"] if part["kind"] == "search_area"]
        assert len(areas) == 1 and areas[0]["region_id"] is None, item["evidence"]
        x1, y1, x2, y2 = areas[0]["bbox"]
        block = next(view for view in result["blocks"] if view.id == item["consent_block_id"])
        assert all(x1 <= text["bbox"][0] and y1 <= text["bbox"][1] and x2 >= text["bbox"][2] and y2 >= text["bbox"][3] for text in block.texts)


def test_SEARCH_AREA_screen_wide_search(analyse):  # noqa: F811
    """화면 전체에서 찾은 것(다른 블록의 마케팅 동의)은 탐색 범위도 화면의 글자 전체다."""
    s = page("[선택] 광고성 정보 수신 동의(문자)", "새 강좌 소식을 문자로 보내 드립니다.", box=True)
    big = Screen(width=1000, height=620)
    big.image.paste(s.image, (0, 0))
    big.lines, big.y = list(s.lines), s.y
    big.separator()
    big.labelled_checkbox("unchecked", "[선택] 강좌 만족도 조사 정보 수집·이용 동의")
    for value in BODY:
        big.text(value, size=24)
    result = analyse(big)
    item = next(item for item in result["findings"] if item["rule_id"] == "C5-01" and "찾지 못했습니다" in item["reason"])
    area = next(part["bbox"] for part in item["evidence"] if part["kind"] == "search_area")
    assert area[1] <= min(bbox[1] for _, bbox in big.lines) and area[3] >= max(bbox[3] for _, bbox in big.lines)


@pytest.mark.parametrize("rule", ["CMN-05-01", "CMN-05-02", "C1-01"])
def test_SEARCH_AREA_not_for_things_that_are_there(rule, analyse):  # noqa: F811
    """대조: 있는 것을 근거로 한 판정에는 탐색 범위를 붙이지 않는다."""
    result = analyse(page("[선택] 강좌 만족도 조사 정보 수집·이용 동의", *BODY, box=True))
    items = [item for item in result["findings"] if item["rule_id"] == rule]
    assert items and all(part["kind"] != "search_area" for item in items for part in item["evidence"])


def test_SEARCH_AREA_does_not_change_the_list_item_verdict(analyse):  # noqa: F811
    """탐색 범위는 근거만 더한다. 상세가 다른 화면인 목록 항목의 '광고 표시 없음' 미흡은 그대로 미흡이다."""
    s = page("[선택] 마케팅 정보 수신 동의 >", box=True)
    status, reason = found(analyse(s), "C5-02")
    assert status == "deficient" and "별도 화면" in reason, (status, reason)


@pytest.mark.parametrize("name", ["unknown_reason", "unclear_choice_reason"])
def test_client_report_drops_the_tool_instruction(name):
    """상태를 읽지 못한 사유의 도구 조작 안내('상태를 직접 지정해 주세요')는 제출용 보고서에 남지 않는다(6-d 에서 더한 사유 포함)."""
    from app.services import report

    check = next(check for check in config.patterns()["rule_checks"]["CMN-05-02"]["checks"] if name in check)
    assert "지정해 주세요" in check[name] and "지정해 주세요" not in report.client_text(check[name])
