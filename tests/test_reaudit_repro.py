"""재감사 Claude 챗 재현 스크립트(docs/audit/06b_재감사_claude_2026-12-08_재현.py)를 회귀 테스트로(유형 ID REAUDIT-REPRO, 2026-12-08 사용자 지시 8단계).

원본 스크립트의 단언 17개는 '기준 묶음(370e6aa)의 결함 동작'이다. 여기서는 같은 입력으로 **고친 동작**을 단언한다(결함 조건의 부정 + 원리대로의 기대값).
원본 스크립트를 지금 코드에 돌리면 17개 모두 '재현 안 됨'이어야 한다(test_REAUDIT_REPRO_original_script_reproduces_nothing).
R-16 은 매핑 1.8.0(2026-12-11 사용자 승인)으로 고쳤다.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from app.services import case_router, report, rule_engine, slot_detector
from app.services.case_router import BlockView

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "docs" / "audit" / "06b_재감사_claude_2026-12-08_재현.py"


def build(lines, controls=(), index=0):
    """원본 스크립트와 같은 좌표(줄 간격 50, 글자 x=80 부터, 글자 폭 24). controls: [(줄, x, checked, kind)]."""
    texts = [{"id": f"b{index}-t{r}", "asset_id": "a", "page_index": 0, "kind": "text", "text": t, "confidence": 0.99,
              "bbox": [80.0, 40.0 + r * 50, 80.0 + len(t) * 24, 70.0 + r * 50], "vy1": 40.0 + r * 50, "vy2": 70.0 + r * 50,
              "visual_features": {"is_emphasized": False, "font_scale_ratio": 1.0}} for r, t in enumerate(lines)]
    ctrls = [{"id": f"b{index}-c{n}", "asset_id": "a", "page_index": 0, "kind": "control", "text": "", "confidence": 1.0,
              "bbox": [x, 42.0 + r * 50, x + 26, 68.0 + r * 50], "vy1": 42.0 + r * 50, "vy2": 68.0 + r * 50,
              "visual_features": {"checked": c, "control_type": k}} for n, (r, x, c, k) in enumerate(controls)]
    view = BlockView(id=f"block-{index}", index=index, texts=texts, controls=ctrls, header=texts[0])
    view.slots = slot_detector.merge_manual(slot_detector.detect_slots(texts, 1000), [])
    return case_router.route(view)


def box(lines):
    return build(lines, [(0, 40.0, False, "checkbox")])


def get(view, rule):
    return next(f for f in rule_engine.evaluate([view]) if f["rule_id"] == rule and f["consent_block_id"] in (view.id, None))


BODY = ["수집 목적: 이벤트 안내 및 경품 배송", "수집 항목: 이름, 휴대전화번호", "제공받는 자: 주식회사 다라마(02-555-0101)", "제공 목적: 경품 배송",
        "보유 및 이용 기간: 수집일로부터 6개월", "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다."]


def test_REAUDIT_REPRO_R01_bundled_unit_stays_bundled():
    v = build(["[선택] 개인정보 수집·이용, 제3자 제공 및 마케팅 활용 동의", *BODY, "개인정보 수집·이용 및 제3자 제공에 동의합니다", "마케팅 활용에 동의합니다"],
              [(7, 40.0, False, "checkbox"), (8, 40.0, False, "checkbox")])
    one = build(["[선택] 개인정보 수집·이용, 제3자 제공 및 마케팅 활용 동의", *BODY, "위 내용에 모두 동의합니다"], [(7, 40.0, False, "checkbox")])
    assert get(v, "CMN-05-03")["status"] == get(one, "CMN-05-03")["status"] == "deficient"


def test_REAUDIT_REPRO_R02_marketing_ad_bundle_beside_night_unit():
    lines = ["[선택] 마케팅 활용 및 광고성 정보 수신 동의", "이벤트 기획을 위해 개인정보를 마케팅에 활용하고 광고성 정보를 문자로 보내드립니다.", "보유 기간: 동의 철회 시까지",
             "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다.", "마케팅 활용 및 광고성 정보 수신에 동의합니다", "야간 광고성 정보 수신에 동의합니다"]
    assert get(build(lines, [(4, 40.0, False, "checkbox"), (5, 40.0, False, "checkbox")]), "C5-01")["status"] == "deficient"


M = ["[선택] 광고성 정보 수신 동의", "신상품 광고를 문자, 이메일, 앱 푸시로 보내드립니다.", "보유 기간: 동의 철회 시까지", "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다."]


def test_REAUDIT_REPRO_R03_media_bundle_unit():
    a = build([*M, "문자·이메일 수신 동의", "앱 푸시 수신 동의"], [(4, 40.0, False, "checkbox"), (5, 40.0, False, "checkbox")])
    b = build([*M, "문자·이메일          앱 푸시"], [(4, 40.0, False, "checkbox"), (4, 400.0, False, "checkbox")])
    for view in (a, b):
        result = get(view, "C5-03")
        assert result["status"] == "needs_review" and "multi_media" in result["reason_codes"], result["reason"]


def test_REAUDIT_REPRO_R04_two_pairs_on_one_row():
    row = "수집·이용  동의함  동의하지 않음     제3자 제공  동의함  동의하지 않음"
    v1 = build(["[선택] 개인정보 수집·이용 및 제3자 제공 동의", *BODY, row], [(7, x, False, "radio") for x in (200.0, 330.0, 700.0, 830.0)])
    v2 = build(["[선택] 개인정보 수집·이용 및 제3자 제공 동의", *BODY, "수집·이용  동의함  동의하지 않음", "제3자 제공  동의함  동의하지 않음"],
               [(7, 200.0, False, "radio"), (7, 330.0, False, "radio"), (8, 200.0, False, "radio"), (8, 330.0, False, "radio")])
    assert len(rule_engine._consent_units(v1)) == 2
    assert get(v1, "CMN-05-03")["status"] == get(v2, "CMN-05-03")["status"] == "conforming"


def test_REAUDIT_REPRO_R05_sensitive_mix_with_area_units():
    s = ["[필수] 개인정보 수집·이용 및 제3자 제공 동의", "수집 목적: 보험 상담", "수집 항목: 이름, 휴대전화번호, 건강 정보(병력)", "제공받는 자: 주식회사 다라마(02-555-0101)", "제공 목적: 보험 심사",
         "보유 및 이용 기간: 상담 완료 후 1년", "동의를 거부할 권리가 있으나 거부 시 상담이 불가합니다."]
    v = build([*s, "개인정보 수집·이용 동의", "제3자 제공 동의"], [(7, 40.0, False, "checkbox"), (8, 40.0, False, "checkbox")])
    assert get(v, "CMN-05-03")["status"] == "deficient"
    assert get(v, "B1-01")["status"] == get(box(s), "B1-01")["status"] == "deficient"


def test_REAUDIT_REPRO_R06_labels_without_matter_are_one_consent():
    c = ["[필수] 개인정보 수집·이용 동의", "수집 목적: 면세품 인도", "수집 항목: 여권번호, 출국일", "보유 및 이용 기간: 인도 완료일로부터 1년",
         "동의를 거부할 권리가 있습니다. 동의하지 않으면 서비스 이용이 불가합니다.", "여권번호는 주문 시에도 입력하실 수 있습니다."]
    v = build([*c, "위 내용을 확인했습니다", "위 내용에 동의합니다"], [(6, 40.0, False, "checkbox"), (7, 40.0, False, "checkbox")])
    assert "상충" in get(v, "CMN-02-02")["reason"] and "상충" in get(box(c), "CMN-02-02")["reason"]


def test_REAUDIT_REPRO_R07_single_unit_with_night_label_is_bundled():
    n = ["[선택] 광고성 정보 수신 동의", "문자로 광고를 보내드리며 야간(21시~08시)에도 발송될 수 있습니다.", "보유 기간: 동의 철회 시까지"]
    for label in ["광고성 정보 수신 및 야간 수신에 동의합니다", "광고성 정보 수신에 동의합니다(야간 발송 가능)", "광고성 정보 수신 동의(야간 21시~08시 발송)"]:
        assert get(build([*n, label], [(3, 40.0, False, "checkbox")]), "C5-04")["status"] == "deficient", label


AD = ["봄맞이 할인 행사 안내", "전 품목 20% 할인", "무료수신거부 080-123-4567"]


def test_REAUDIT_REPRO_R09_carrier_prefix_same_verdict():
    plain, pref = get(build(["(광고)KISA쇼핑", *AD]), "SPAM-OUT-02"), get(build(["[Web발신] (광고)KISA쇼핑", *AD]), "SPAM-OUT-02")
    assert (pref["status"], pref["reason"]) == (plain["status"], plain["reason"]) and "전송자 명칭" not in pref["reason"]


def test_REAUDIT_REPRO_R11_short_ad_message_not_list_item():
    three = get(build(["(광고)KISA쇼핑", "봄맞이 할인 행사 안내", "문의 1588-0000"]), "SPAM-OUT-02")
    four = get(build(["(광고)KISA쇼핑", "봄맞이 할인 행사 안내", "전 품목 20% 할인", "문의 1588-0000"]), "SPAM-OUT-02")
    assert three["status"] == four["status"] == "deficient" and "상세 내용이 별도 화면" not in three["reason"]


def a7(line):
    return get(build(["혜택 알림 안내", "회원님께 쇼핑 혜택 정보를 문자로 안내합니다.", line]), "A7-01")


def test_REAUDIT_REPRO_R12_entry_coupon():
    assert a7("이벤트 응모로 받은 쿠폰의 소멸 안내는 수신동의와 관계없이 서비스 알림으로 발송됩니다.")["reason_codes"] == ["coupon_event"]
    assert a7("이벤트 참여로 받은 쿠폰의 소멸 안내는 수신동의와 관계없이 서비스 알림으로 발송됩니다.")["reason_codes"] == ["coupon_event"]
    assert a7("회원가입 쿠폰은 응모 이벤트와 별개로 수신동의와 관계없이 서비스 알림으로 발송됩니다.")["status"] == "violation"


O = ["[필수] 개인정보 국외 이전 동의", "이전되는 개인정보 항목: 이름, 이메일", "이전되는 국가: 미국", "이전 일시 및 방법: 회원가입 시 네트워크를 통한 전송",
     "이전받는 자: Example Inc.(privacy@example.com)", "이전받는 자의 이용목적: 고객 지원", "보유 및 이용 기간: 회원 탈퇴 시까지",
     "국외 이전을 거부하시려면 고객센터(1588-0000)로 요청하시면 되며, 거부 시 해외 고객 지원 서비스 이용이 제한됩니다."]


def test_REAUDIT_REPRO_R13_transfer_purpose_label():
    good = get(box(O), "B3-02")
    bad = get(box([line.replace("이전받는 자의 이용목적", "이전 목적") for line in O]), "B3-02")
    assert good["status"] == bad["status"] == "conforming" and "제4호" not in bad["reason"]


def test_REAUDIT_REPRO_R14_country_without_name():
    for country in ("전 세계", "아시아 지역", "서비스 이용 국가"):
        result = get(box([line.replace("이전되는 국가: 미국", "이전되는 국가: " + country) for line in O]), "B3-02")
        assert result["status"] == "deficient" and "overseas_country_vague" in result["reason_codes"], (country, result["reason"])


def test_REAUDIT_REPRO_R15_law_in_purpose_line_is_not_basis():
    r = build(["[필수] 주민등록번호 수집·이용 동의", "수집 목적: 본인 확인 및 회원 관리(전자상거래법 제6조 거래기록 보존 포함)", "수집 항목: 주민등록번호",
               "보유 기간: 회원 탈퇴 시까지", "위 주민등록번호 수집·이용에 동의합니다."], [(4, 40.0, False, "checkbox")])
    assert get(r, "A3-02")["status"] == "violation"


def test_REAUDIT_REPRO_R16_overseas_bundle_links_3_3_4_1():
    g = box(["[필수] 개인정보 수집·이용 및 국외 이전 동의", "수집 목적: 회원 관리", "수집 항목: 이름, 이메일", "이전되는 국가: 미국", "이전받는 자: Example Inc.(privacy@example.com)",
             "이전 일시 및 방법: 가입 시 네트워크 전송", "이전받는 자의 이용목적: 고객 지원", "보유 및 이용 기간: 회원 탈퇴 시까지",
             "국외 이전을 거부하시려면 고객센터(1588-0000)로 요청하시면 되며, 거부 시 회원가입이 불가합니다."])
    fs = rule_engine.evaluate([g])
    c = next(x for x in fs if x["rule_id"] == "CMN-05-03")
    roll = {i["control_id"]: i["status"] for i in rule_engine.rollup(fs)}
    assert c["status"] == "deficient" and "3.3.4-1" in c["isms_p_controls"] and roll["3.3.4-1"] == "deficient"


def test_REAUDIT_REPRO_R17_no_contradicting_pass_sentence():
    m = get(box(["[필수] 개인정보 수집·이용 동의", "수집 목적: 회원 관리 및 신상품 홍보 문자 발송", "수집 항목: 이름, 휴대전화번호", "보유 및 이용 기간: 회원 탈퇴 시까지", "동의를 거부할 권리가 있습니다."]), "CMN-05-03")
    assert "마케팅 섞임" in m["reason"] and "묶음 문제가 없습니다" not in m["reason"]


def test_REAUDIT_REPRO_R18_report_basis_is_criteria_text():
    n = get(build(["개인정보 수집·이용 안내", "수집 목적: 회원 관리, 서비스 제공 등", "수집 항목: 이름, 휴대전화번호", "보유 및 이용 기간: 회원 탈퇴 시까지",
                   "법적 근거: 법 제15조제1항제4호(계약 이행)"]), "CMN-03-01")
    assert n["status"] == "needs_review" and report.judgment_basis(n).startswith("검수 기준(권고)")


def test_REAUDIT_REPRO_R19_multi_area_dup_memo():
    s = build(["[선택] 개인정보 수집·이용 동의", "수집 목적: 맞춤 상담", "수집 항목: 이름, 건강 정보(병력)", "보유 및 이용 기간: 수집일로부터 1년", "동의를 거부할 권리가 있습니다.", "□ 동의함 □ 동의하지 않음"],
              [(5, 40.0, False, "checkbox"), (5, 200.0, False, "checkbox")])
    fs = rule_engine.evaluate([s])
    x, y = (next(f for f in fs if f["rule_id"] == rid and f["consent_block_id"] == s.id) for rid in ("CMN-05-03", "C2-01"))
    assert x["status"] == y["status"] == "deficient" and x["reason"] != y["reason"] and "C2-01" in x["reason"]


def test_REAUDIT_REPRO_original_script_reproduces_nothing():
    """원본 스크립트(원문 보관본, 수정하지 않음)를 지금 코드로 돌리면 17개 모두 '재현 안 됨'이어야 한다(마무리 조건, 2026-12-08 지시 8단계)."""
    out = subprocess.run([sys.executable, "-I", "-X", "utf8", str(SCRIPT), str(ROOT)], capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    lines = dict(line.split(" ", 1) for line in out.stdout.splitlines() if line.startswith("R-"))
    assert len(lines) == 17, out.stdout + out.stderr
    reproduced = sorted(key for key, value in lines.items() if value.strip() == "재현됨")
    assert reproduced == [], reproduced
