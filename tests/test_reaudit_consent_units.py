"""재감사 1단계 — 동의 단위가 처리 사항을 나누는가(유형 ID CONSENT-COVER, 재감사 R-01~R-08·NEW-01~03·NEW-08·ENG-F02, 2026-12-08 사용자 결정).

원리 한 줄: 처리 사항(영역·전송 매체·마케팅 활용/광고 수신·야간)마다 **그 사항만 가리키는 동의 단위**가 있어야 따로 동의받는 것이다.
동의 단위는 컨트롤이다. 같은 줄에서 x 순서로 이웃한 두 컨트롤이 반대 선택지 쌍(동의함/동의하지 않음, 예/아니오)이면 하나로 묶고,
라벨은 컨트롤마다 그 컨트롤의 글자 구간(쌍은 쌍 앞의 주제 글)으로 자른다.

고치기 전(370e6aa)의 결함:
- R-01·NEW-01: 라벨이 둘 이상의 사항을 가리키는 단위가 2개 이상이면(또는 묶음 단위 + 다른 라벨 단위) '따로 받음'으로 보았다.
- R-02: C5-01 — '마케팅 활용 및 광고 수신' 단위 + '야간 광고 수신' 단위면 적합.
- R-03: C5-03 — '문자·이메일' 단위 + '앱 푸시' 단위면 적합. 같은 줄 '□ 문자·이메일 □ 앱 푸시'는 두 단위가 줄 전체 글자를 라벨로 나눠 가졌다.
- R-04·NEW-02: 같은 줄에 쌍이 둘이거나(쌍 2개 = 단위 2개) 쌍 + 다른 컨트롤이면 줄 전체를 단위 1개로 셌다.
- R-05: 영역 라벨 단위가 나뉘면 일반 항목 속 민감정보 혼재 점검을 건너뛰었다.
- R-06: CMN-02-02 상충 — 라벨이 동의 사항을 가리키지 않는 두 단위('위 내용을 확인했습니다'·'위 내용에 동의합니다')면 면제했다(결정 ④: 세로 배치 쌍은 그대로).
- R-07: C5-04 — 컨트롤이 하나뿐이어도 라벨에 '야간'이 있으면 '야간 별도 동의 있음' 적합(결정 ③: 단위가 하나뿐이면 라벨 문구와 관계없이 야간 묶음 미흡).
- NEW-03: C5-01 분리 판정이 광고 수신 표지에 넓은 표지('혜택 알림 수신' 등)를 쓰지 않았다.
- ENG-F02(매체 어휘 0개 → C5-03 해당없음, 결정 ⑥)는 평가용 정답 1행과 충돌해 보류 — 이 파일에 테스트 없음(docs/audit/07 측정 결과).
- NEW-08: if_present 의 require_separate_control 옵션이 컨트롤 개수로 통과했다(쓰는 규칙이 없어 옵션 삭제).
R-08: 아래 생성식 변형(처리 사항 분할 × 배치(행·열) × 쌍/단일 × 라벨 유무)은 기대값을 원리로 계산한다(문구 목록이 아니다).
"""
from __future__ import annotations

from itertools import product

import pytest

from app import config
from app.services import rule_engine
from test_consent_units import build, finding

CHAR = 24.0   # build() 의 글자 폭(x = 80 + 글자 위치 × 24)


def place(lines, units, layout, kind):
    """units: [(라벨, …)] 을 배치한 줄과 컨트롤을 lines 뒤에 붙인다.

    layout 'rows': 단위마다 한 줄. 'cols': 모든 단위를 한 줄에. kind 'single': 컨트롤 1개(라벨 앞), 'pair': 라벨 뒤 '동의함 동의하지 않음' 앞에 하나씩.
    컨트롤 x 는 그 글자 바로 앞(글자 x − 28).
    """
    def segment(label):
        if kind == "single":
            return label, [0]
        text = f"{label}   동의함   동의하지 않음"
        return text, [text.index("동의함"), text.index("동의하지")]

    rows = []
    if layout == "rows":
        for label in units:
            text, at = segment(label)
            rows.append((text, at))
    else:
        text, at = "", []
        for label in units:
            part, offsets = segment(label)
            start = len(text) + (6 if text else 0)
            text = (text + " " * 6 if text else "") + part
            at.extend(start + offset for offset in offsets)
        rows.append((text, at))
    out = list(lines)
    controls = []
    for text, at in rows:
        controls.append((len(out), [80.0 + index * CHAR - 28.0 for index in at], "radio" if kind == "pair" else "checkbox"))
        out.append(text)
    return build(out, controls)


def partitions(items):
    if not items:
        yield []
        return
    first, rest = items[0], items[1:]
    for part in partitions(rest):
        for index in range(len(part)):
            yield part[:index] + [[first, *part[index]]] + part[index + 1:]
        yield [[first], *part]


def bundled(parts, matters):
    """원리: 모든 처리 사항에 그 사항만 가리키는 단위가 있는가. parts=None 은 라벨이 사항을 가리키지 않는 단위들."""
    if parts is None:
        return len(matters) >= 2
    covered = {matter for part in parts if len(part) == 1 for matter in part}
    return any(matter not in covered for matter in matters)


def cases(matters, join):
    out = []
    for parts in [*partitions(list(matters)), None]:
        labels = ["위 내용에 동의합니다", "위 내용을 확인했습니다"] if parts is None else [join(part) for part in parts]
        for layout, kind in product(("rows", "cols"), ("single", "pair")):
            name = "labelless" if parts is None else "|".join("+".join(part) for part in parts)
            out.append(pytest.param(labels, layout, kind, bundled(parts, matters), id=f"{name}-{layout}-{kind}"))
    return out


# ---------------------------------------------------------------- CMN-05-03 영역(R-01·NEW-01·R-04·R-08)
AREA_WORDS = {"general": "개인정보 수집·이용", "third_party": "제3자 제공", "overseas": "국외 이전"}
AREA_BODY = ["수집 목적: 경품 배송", "수집 항목: 이름, 휴대전화번호", "보유 및 이용 기간: 수집일로부터 6개월", "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다."]


def area_join(part):
    return " 및 ".join(AREA_WORDS[name] for name in part)


@pytest.mark.parametrize("labels,layout,kind,expect_bundled", cases(["general", "third_party", "overseas"], area_join))
def test_CONSENT_COVER_area_three(labels, layout, kind, expect_bundled):
    view = place(["[선택] 개인정보 수집·이용, 제3자 제공 및 국외 이전 동의", *AREA_BODY], labels, layout, kind)
    assert (finding(view, "CMN-05-03")["status"] == "deficient") == expect_bundled, (labels, rule_engine._consent_units(view))


@pytest.mark.parametrize("labels,layout,kind,expect_bundled", cases(["general", "third_party"], area_join))
def test_CONSENT_COVER_area_two(labels, layout, kind, expect_bundled):
    view = place(["[선택] 개인정보 수집·이용 및 제3자 제공 동의", *AREA_BODY], labels, layout, kind)
    assert (finding(view, "CMN-05-03")["status"] == "deficient") == expect_bundled, (labels, rule_engine._consent_units(view))


def test_CONSENT_COVER_R01_bundled_unit_beside_other_unit():
    """R-01 변형: 묶음 단위(수집·이용+제3자 제공) + 마케팅 단위 — 다른 단위가 있어도 묶음이 남는다."""
    view = build(["[선택] 개인정보 수집·이용, 제3자 제공 및 마케팅 활용 동의", *AREA_BODY, "개인정보 수집·이용 및 제3자 제공에 동의합니다", "마케팅 활용에 동의합니다"],
                 [(5, [40.0], "checkbox"), (6, [40.0], "checkbox")])
    assert finding(view, "CMN-05-03")["status"] == "deficient"


def test_CONSENT_COVER_NEW01_same_bundle_on_every_unit():
    """NEW-01: 모든 단위가 같은 복수 영역 라벨이면 따로 받는 것이 아니다."""
    view = build(["[선택] 개인정보 수집·이용 및 제3자 제공 동의", *AREA_BODY, "이벤트 개인정보 수집·이용 및 제3자 제공 동의", "프로모션 개인정보 수집·이용 및 제3자 제공 동의"],
                 [(5, [40.0], "checkbox"), (6, [40.0], "checkbox")])
    assert finding(view, "CMN-05-03")["status"] == "deficient"


# ---------------------------------------------------------------- 같은 줄의 쌍(R-04·NEW-02)
def test_CONSENT_COVER_R04_two_pairs_on_one_row_are_two_units():
    row = "수집·이용   동의함   동의하지 않음      제3자 제공   동의함   동의하지 않음"
    xs = [80.0 + row.index(word, start) * CHAR - 28.0 for word, start in (("동의함", 0), ("동의하지", 0), ("동의함", 20), ("동의하지", 30))]
    view = build(["[선택] 개인정보 수집·이용 및 제3자 제공 동의", *AREA_BODY, row], [(5, xs, "radio")])
    assert rule_engine._consent_units(view) == [rule_engine.compact("수집·이용"), rule_engine.compact("제3자 제공")]
    assert finding(view, "CMN-05-03")["status"] != "deficient"


@pytest.mark.parametrize("row,words", [
    ("동의함   동의하지 않음   제3자 제공 동의", ("동의함", "동의하지", "제3자")),
    ("예   아니오   마케팅 정보 수신 동의", ("예", "아니오", "마케팅")),
    ("개인정보 수집·이용 동의   동의   미동의", ("개인정보", "동의   미", "미동의")),
])
def test_CONSENT_COVER_NEW02_pair_plus_single_on_one_row(row, words):
    """NEW-02: 쌍(이웃한 두 컨트롤) + 다른 컨트롤 하나 = 단위 2개."""
    xs = [80.0 + row.index(word) * CHAR - 28.0 for word in words]
    view = build(["[선택] 개인정보 수집·이용 및 제3자 제공 동의", *AREA_BODY, row], [(5, xs, "checkbox")])
    assert len(rule_engine._consent_units(view)) == 2, rule_engine._consent_units(view)


# ---------------------------------------------------------------- 민감정보 혼재(R-05)
SENSITIVE = ["[필수] 개인정보 수집·이용 및 제3자 제공 동의", "수집 목적: 보험 상담", "수집 항목: 이름, 휴대전화번호, {item}", "제공받는 자: 주식회사 다라마(02-555-0101)", "제공 목적: 보험 심사",
             "보유 및 이용 기간: 상담 완료 후 1년", "동의를 거부할 권리가 있으나 거부 시 상담이 불가합니다."]


@pytest.mark.parametrize("item", ["건강 정보(병력)", "진료 기록", "운전면허번호"])
def test_CONSENT_COVER_R05_area_units_do_not_hide_sensitive_mix(item):
    lines = [line.format(item=item) for line in SENSITIVE]
    view = build([*lines, "개인정보 수집·이용 동의", "제3자 제공 동의"], [(7, [40.0], "checkbox"), (8, [40.0], "checkbox")])
    assert finding(view, "CMN-05-03")["status"] == "deficient"


def test_CONSENT_COVER_R05_counterexample_sensitive_has_own_unit():
    lines = [line.format(item="건강 정보(병력)") for line in SENSITIVE]
    view = build([*lines, "개인정보 수집·이용 동의", "제3자 제공 동의", "민감정보(건강 정보) 수집·이용 동의"], [(7, [40.0], "checkbox"), (8, [40.0], "checkbox"), (9, [40.0], "checkbox")])
    assert finding(view, "CMN-05-03")["status"] != "deficient"


# ---------------------------------------------------------------- C5-03 매체(R-03·R-08), 매체 0개(ENG-F02)
MEDIA_WORDS = {"media_sms": "문자", "media_email": "이메일", "media_push": "앱 푸시"}
MEDIA_BODY = ["[선택] 광고성 정보 수신 동의", "신상품 광고를 문자, 이메일, 앱 푸시로 보내드립니다.", "보유 기간: 동의 철회 시까지", "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다."]


@pytest.mark.parametrize("labels,layout,kind,expect_bundled", cases(["media_sms", "media_email", "media_push"], lambda part: "·".join(MEDIA_WORDS[n] for n in part) + " 수신"))
def test_CONSENT_COVER_media(labels, layout, kind, expect_bundled):
    result = finding(place(MEDIA_BODY, labels, layout, kind), "C5-03")
    assert ("multi_media" in result["reason_codes"]) == expect_bundled, (labels, result["reason"])


# ---------------------------------------------------------------- C5-01 마케팅 활용 / 광고 수신(R-02·NEW-03·R-08)
BUNDLE_BODY = ["[선택] 마케팅 활용 및 광고성 정보 수신 동의", "이벤트 기획을 위해 개인정보를 마케팅에 활용하고 광고성 정보를 문자로 보내드립니다.", "보유 기간: 동의 철회 시까지",
               "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다."]
MARKETING_WORDS = {"marketing_use": "마케팅 목적의 개인정보 활용", "ad_reception": "광고성 정보 수신"}


@pytest.mark.parametrize("labels,layout,kind,expect_bundled", cases(["marketing_use", "ad_reception"], lambda part: " 및 ".join(MARKETING_WORDS[n] for n in part)))
def test_CONSENT_COVER_marketing(labels, layout, kind, expect_bundled):
    result = finding(place(BUNDLE_BODY, labels, layout, kind), "C5-01")
    assert (result["status"] == "deficient") == expect_bundled, (labels, result["reason"])


@pytest.mark.parametrize("other", ["야간 광고성 정보 수신에 동의합니다", "앱 푸시 광고성 정보 수신 동의", "이메일 광고 수신 동의"])
def test_CONSENT_COVER_R02_bundled_unit_beside_ad_unit(other):
    view = build([*BUNDLE_BODY, "마케팅 활용 및 광고성 정보 수신에 동의합니다", other], [(4, [40.0], "checkbox"), (5, [40.0], "checkbox")])
    assert finding(view, "C5-01")["status"] == "deficient"


@pytest.mark.parametrize("ad_label", ["혜택 알림 받기", "이벤트 소식 받기", "쇼핑 소식 받기"])
def test_CONSENT_COVER_NEW03_broad_ad_label_counts_as_ad_unit(ad_label):
    view = build([*BUNDLE_BODY, "마케팅 목적의 개인정보 활용 동의", ad_label], [(4, [40.0], "checkbox"), (5, [40.0], "checkbox")])
    assert finding(view, "C5-01")["status"] != "deficient"


# ---------------------------------------------------------------- C5-04 야간(R-07·R-08)
NIGHT_BODY = ["[선택] 광고성 정보 수신 동의", "문자로 광고를 보내드리며 야간(21시~08시)에도 발송될 수 있습니다.", "보유 기간: 동의 철회 시까지"]
NIGHT_SINGLE = ["광고성 정보 수신 및 야간 수신에 동의합니다", "광고성 정보 수신에 동의합니다(야간 발송 가능)", "광고성 정보 수신 동의(야간 21시~08시 발송)", "야간 광고 수신"]


@pytest.mark.parametrize("kind", ["single", "pair"])
@pytest.mark.parametrize("label", NIGHT_SINGLE)
def test_CONSENT_COVER_R07_single_unit_with_night_label_is_bundled(label, kind):
    result = finding(place(NIGHT_BODY, [label], "rows", kind), "C5-04")
    assert result["status"] == "deficient" and "야간 수신 동의를 별도로 받는지" in result["audit_questions"], result["reason"]


@pytest.mark.parametrize("layout,kind", list(product(("rows", "cols"), ("single", "pair"))))
@pytest.mark.parametrize("night", ["야간 광고 수신", "오후 9시~오전 8시 광고 수신", "21시 이후 광고 알림 수신"])
def test_CONSENT_COVER_R07_night_unit_beside_general_unit(night, layout, kind):
    assert finding(place(NIGHT_BODY, ["광고성 정보 수신", night], layout, kind), "C5-04")["status"] == "conforming"


@pytest.mark.parametrize("kind", ["single", "pair"])
def test_CONSENT_COVER_R07_single_unit_without_night_label_stays_violation(kind):
    assert finding(place(NIGHT_BODY, ["광고성 정보 수신"], "rows", kind), "C5-04")["status"] == "violation"


def test_CONSENT_COVER_R07_list_item_gate():
    view = build(["[선택] 광고성 정보 수신 동의 >", "광고성 정보 수신 및 야간 수신에 동의합니다"], [(1, [40.0], "checkbox")])
    assert view.has_detail_link and finding(view, "C5-04")["status"] == "needs_review"


# ---------------------------------------------------------------- CMN-02-02 상충(R-06)
CONFLICT = ["[필수] 개인정보 수집·이용 동의", "수집 목적: 면세품 인도", "수집 항목: 여권번호, 출국일", "보유 및 이용 기간: 인도 완료일로부터 1년",
            "동의를 거부할 권리가 있습니다. 동의하지 않으면 서비스 이용이 불가합니다.", "여권번호는 주문 시에도 입력하실 수 있습니다."]


@pytest.mark.parametrize("labels", [("위 내용을 확인했습니다", "위 내용에 동의합니다"), ("확인", "동의"), ("내용을 읽었습니다", "동의합니다")])
def test_CONSENT_COVER_R06_units_without_matter_count_as_one(labels):
    view = build([*CONFLICT, *labels], [(6, [40.0], "checkbox"), (7, [40.0], "checkbox")])
    assert "상충" in finding(view, "CMN-02-02")["reason"]


def test_CONSENT_COVER_R06_vertical_pair_unchanged():
    """결정 ④: 세로 배치 쌍(2026-11-19 보류)은 바꾸지 않는다 — '동의함'·'동의하지 않음'이 다른 줄이면 지금처럼 단위 2개."""
    view = build([*CONFLICT, "동의함", "동의하지 않음"], [(6, [40.0], "radio"), (7, [40.0], "radio")])
    assert "상충" not in finding(view, "CMN-02-02")["reason"]


# ---------------------------------------------------------------- NEW-08 옵션 삭제
def test_CONSENT_COVER_NEW08_no_control_count_option():
    used = [rule for rule, spec in config.patterns()["rule_checks"].items() for check in spec.get("checks", []) if "require_separate_control" in check]
    assert used == []
    view = build(["[선택] 광고성 정보 수신 동의", "광고를 보내드립니다.", "동의함   동의하지 않음"], [(2, [52.0, 196.0], "radio")])
    check = {"type": "if_present", "patterns": ["ad_reception"], "require_separate_control": True, "status": "deficient", "reason": "x"}
    assert rule_engine._check_if_present(view, check), "옵션이 남아 있으면 쌍 컨트롤 2개로 통과한다"
