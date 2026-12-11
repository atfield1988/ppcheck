"""동의 단위 — 컨트롤 개수로 동의 사항 수를 대신 판단하지 않는다(유형 ID CONSENT-UNITS, 외부 감사 S2-01·CMN-F09·ENG-F02·ENG-F03, 2026-12-06 사용자 승인).

원리: 같은 줄의 반대 선택지 쌍(동의함/동의하지 않음, 예/아니오, 동의/미동의)은 동의 수단 1개다. 컨트롤마다 대응하는 동의 사항(영역·매체·야간)은
그 컨트롤 줄의 라벨로 확인한다. 고치기 전에는 컨트롤이 2개 이상이면 '따로 동의받는다'고 보아 다섯 점검이 통과했다.

- multi_area(CMN-05-03): 수집·이용 + 제3자 제공을 한 동의로 묶어도 쌍 컨트롤이면 적합이었다.
- multi_media(C5-03): 여러 매체를 한 동의로 묶어도 쌍 컨트롤이면 매체별 선택 권고가 나오지 않았다.
- night_ad(C5-04): 야간 전송 문구 + 쌍 컨트롤이면 '야간 별도 동의 있음' 적합이었다.
- bundled_marketing(C5-01): 마케팅 활용 + 광고 수신을 한 동의로 묶어도 쌍 컨트롤이면 묶음 지적이 없었다.
- both(CMN-02-02 상충): '동의하지 않으면 이용 불가'와 '나중에 입력 가능'이 한 동의에 있어도 쌍 컨트롤이면 상충 지적이 없었다.
반례: 컨트롤마다 다른 동의 사항(영역·매체·야간·마케팅 활용/광고 수신) 라벨이 붙어 있으면 따로 동의받는 것이다.
"""
from __future__ import annotations

import pytest

from app.services import case_router, rule_engine, slot_detector
from app.services.case_router import BlockView

# 반대 선택지 쌍 변형(문구·컨트롤 모양·간격이 다름)
PAIRS = [("radio_agree_disagree", "동의함        동의하지 않음", "radio"), ("checkbox_yes_no", "예      아니오", "checkbox"), ("toggle_agree_refuse", "동의       미동의", "radio")]


def build(lines, control_rows, index=0):
    """control_rows: [(줄 번호, [x, ...], kind)] — 그 줄에 컨트롤을 놓는다(글자는 x=80 부터)."""
    texts = [{"id": f"b{index}-t{row}", "asset_id": "asset-0", "page_index": 0, "kind": "text", "text": text, "confidence": 0.99,
              "bbox": [80.0, 40.0 + row * 50, 80.0 + len(text) * 24, 70.0 + row * 50], "vy1": 40.0 + row * 50, "vy2": 70.0 + row * 50,
              "visual_features": {"is_emphasized": False, "font_scale_ratio": 1.0}} for row, text in enumerate(lines)]
    controls = []
    for row, xs, kind in control_rows:
        for x in xs:
            controls.append({"id": f"b{index}-c{len(controls)}", "asset_id": "asset-0", "page_index": 0, "kind": "control", "text": "", "confidence": 1.0,
                             "bbox": [x, 42.0 + row * 50, x + 26, 68.0 + row * 50], "vy1": 42.0 + row * 50, "vy2": 68.0 + row * 50,
                             "visual_features": {"checked": False, "control_type": kind}})
    view = BlockView(id=f"block-{index}", index=index, texts=texts, controls=controls, header=texts[0])
    view.slots = slot_detector.merge_manual(slot_detector.detect_slots(texts, 1000), [])
    return case_router.route(view)


def with_pair(lines, pair):
    _, text, kind = pair
    return build([*lines, text], [(len(lines), [40.0, 300.0], kind)])


def finding(view, rule_id):
    return next(f for f in rule_engine.evaluate([view]) if f["rule_id"] == rule_id and f["consent_block_id"] == view.id)


AREA = ["[선택] 개인정보 수집·이용 및 제3자 제공 동의", "수집 목적: 경품 배송 및 만족도 조사", "수집 항목: 이름, 휴대전화번호", "제공받는 자: 주식회사 다라마(02-555-0101)",
        "제공 목적: 경품 배송", "보유 및 이용 기간: 수집일로부터 6개월", "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다."]
MEDIA = ["[선택] 광고성 정보 수신 동의", "신상품 광고를 문자, 이메일, 앱 푸시로 보내드립니다.", "보유 기간: 동의 철회 시까지", "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다."]
NIGHT = ["[선택] 광고성 정보 수신 동의", "할인 광고를 문자로 보내드리며, 오후 9시 이후에도 발송될 수 있습니다.", "보유 기간: 동의 철회 시까지", "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다."]
BUNDLE = ["[선택] 마케팅 활용 및 광고성 정보 수신 동의", "이벤트 기획을 위해 개인정보를 마케팅에 활용하고 광고성 정보를 문자로 보내드립니다.", "보유 기간: 동의 철회 시까지",
          "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다."]
CONFLICT = ["[필수] 개인정보 수집·이용 동의", "수집 목적: 면세품 인도", "수집 항목: 여권번호, 출국일", "보유 및 이용 기간: 인도 완료일로부터 1년",
            "동의를 거부할 권리가 있습니다. 동의하지 않으면 서비스 이용이 불가합니다.", "여권번호는 주문 시에도 입력하실 수 있습니다."]


@pytest.mark.parametrize("pair", PAIRS, ids=[p[0] for p in PAIRS])
def test_CONSENT_UNITS_multi_area_pair_is_one_consent(pair):
    assert finding(with_pair(AREA, pair), "CMN-05-03")["status"] == "deficient"


def test_CONSENT_UNITS_multi_area_counterexample_labelled_per_area():
    view = build([*AREA, "개인정보 수집·이용 동의", "제3자 제공 동의"], [(len(AREA), [40.0], "checkbox"), (len(AREA) + 1, [40.0], "checkbox")])
    assert finding(view, "CMN-05-03")["status"] != "deficient"


@pytest.mark.parametrize("pair", PAIRS, ids=[p[0] for p in PAIRS])
def test_CONSENT_UNITS_multi_media_pair_is_one_consent(pair):
    result = finding(with_pair(MEDIA, pair), "C5-03")
    assert result["status"] == "needs_review" and "multi_media" in result["reason_codes"]


def test_CONSENT_UNITS_multi_media_counterexample_labelled_per_medium():
    view = build([*MEDIA, "문자", "이메일", "앱 푸시"], [(len(MEDIA) + n, [40.0], "checkbox") for n in range(3)])
    assert "multi_media" not in finding(view, "C5-03")["reason_codes"]


@pytest.mark.parametrize("pair", PAIRS, ids=[p[0] for p in PAIRS])
def test_CONSENT_UNITS_night_pair_is_not_a_night_consent(pair):
    assert finding(with_pair(NIGHT, pair), "C5-04")["status"] == "violation"


def test_CONSENT_UNITS_night_counterexample_labelled_night_control():
    view = build([*NIGHT, "광고성 정보 수신 동의", "야간(오후 9시~오전 8시) 광고 수신 동의"], [(len(NIGHT), [40.0], "checkbox"), (len(NIGHT) + 1, [40.0], "checkbox")])
    assert finding(view, "C5-04")["status"] == "conforming"


@pytest.mark.parametrize("pair", PAIRS, ids=[p[0] for p in PAIRS])
def test_CONSENT_UNITS_bundled_marketing_pair_is_one_consent(pair):
    assert finding(with_pair(BUNDLE, pair), "C5-01")["status"] == "deficient"


def test_CONSENT_UNITS_bundled_marketing_counterexample_labelled_separately():
    view = build([*BUNDLE, "마케팅 목적의 개인정보 활용 동의", "광고성 정보 수신 동의"], [(len(BUNDLE), [40.0], "checkbox"), (len(BUNDLE) + 1, [40.0], "checkbox")])
    assert finding(view, "C5-01")["status"] != "deficient"


@pytest.mark.parametrize("pair", PAIRS, ids=[p[0] for p in PAIRS])
def test_CONSENT_UNITS_conflict_pair_is_one_consent(pair):
    result = finding(with_pair(CONFLICT, pair), "CMN-02-02")
    assert result["status"] == "deficient" and "상충" in result["reason"], result["reason"]


def test_CONSENT_UNITS_conflict_counterexample_two_labelled_consents():
    view = build([*CONFLICT, "[필수] 개인정보 수집·이용 동의", "[선택] 여권정보 사전 등록 동의"], [(len(CONFLICT), [40.0], "checkbox"), (len(CONFLICT) + 1, [40.0], "checkbox")])
    assert "상충" not in finding(view, "CMN-02-02")["reason"]


# ---------------------------------------------------------------- 야간(C5-04) 통과 조건 (c)(2026-12-06 사용자 결정, 배치 3 Q9 (a) → (c))
# 야간 별도 동의 = 야간 라벨이 붙은 컨트롤 또는 야간 전용 동의 블록. 아래는 적합이 유지되어야 하는 반례다.
NIGHT_LABELS = ["야간 광고 수신 동의", "오후 9시~오전 8시 광고 수신에 동의합니다", "21시 이후 혜택 알림도 받겠습니다"]
NIGHT_TITLES = ["[선택] 야간 광고성 정보 수신 동의", "[선택] 오후 9시~오전 8시 광고 수신 동의", "[선택] 21시 이후 혜택 알림 수신 동의"]
NIGHT_PAIR_ROWS = ["야간 광고 수신   예   아니오", "오후 9시~오전 8시 수신   동의함   동의하지 않음", "밤 9시 이후 알림   동의   미동의"]


@pytest.mark.parametrize("label", NIGHT_LABELS)
def test_CONSENT_UNITS_night_own_label_row_is_separate_consent(label):
    view = build([*NIGHT, "광고성 정보 수신 동의", label], [(len(NIGHT), [40.0], "checkbox"), (len(NIGHT) + 1, [40.0], "checkbox")])
    assert finding(view, "C5-04")["status"] == "conforming"


@pytest.mark.parametrize("title", NIGHT_TITLES)
def test_CONSENT_UNITS_night_dedicated_block_on_screen(title):
    main = build(NIGHT, [(len(NIGHT) - 1, [40.0], "checkbox")], index=0)
    dedicated = build([title, "야간에도 광고성 정보를 받습니다."], [(0, [40.0], "checkbox")], index=1)
    findings = rule_engine.evaluate([main, dedicated])
    assert next(f for f in findings if f["rule_id"] == "C5-04" and f["consent_block_id"] == main.id)["status"] == "conforming"


@pytest.mark.parametrize("row", NIGHT_PAIR_ROWS)
def test_CONSENT_UNITS_night_pair_on_night_label_row(row):
    """기대값 변경(2026-12-08 사용자 결정 ③, 재감사 R-07): 블록의 동의 단위가 이 야간 쌍 하나뿐이면 일반 수신과 야간 수신을 한 수단으로 받는 것이다 →
    야간 묶음 미흡(이전 기대 '적합'). 쌍은 여전히 단위 하나이고, 라벨은 선택지 글자를 뺀 주제 글이다(이전 라벨은 줄 전체 글자).
    야간 쌍이 일반 수신 단위와 따로 있으면 적합 — tests/test_reaudit_consent_units.py::test_CONSENT_COVER_R07_night_unit_beside_general_unit(pair 배치)."""
    view = build([*NIGHT, row], [(len(NIGHT), [40.0, 300.0], "radio")])
    assert len(rule_engine._consent_units(view)) == 1   # 쌍은 하나
    result = finding(view, "C5-04")
    assert result["status"] == "deficient" and "야간 수신 동의를 별도로 받는지" in result["audit_questions"]


@pytest.mark.parametrize("pair", PAIRS, ids=[p[0] for p in PAIRS])
def test_CONSENT_UNITS_night_violation_keeps_r2c_list_gate(pair):
    """R2-c 게이트: 상세가 다른 화면인 목록 항목은 야간 라벨 컨트롤이 없어도 위반이 아니라 확인필요 상한."""
    view = with_pair(["[선택] 광고성 정보 수신 동의 >", "야간(21시~08시)에도 광고를 발송합니다."], pair)
    assert view.has_detail_link and finding(view, "C5-04")["status"] == "needs_review"
