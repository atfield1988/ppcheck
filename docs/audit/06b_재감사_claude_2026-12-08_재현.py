"""재감사(기준 370e6aa) 새 지적 R-01~R-19 재현. OCR 없음, 묶음 코드만 사용.

실행: python -I 재감사_새지적_재현.py <묶음 경로(pack_370e6aa)>
각 단언은 '현재 묶음의 실제 동작'이다(결함이 고쳐지면 해당 단언이 실패한다).
"""
from __future__ import annotations

import sys

PACK = sys.argv[1] if len(sys.argv) > 1 else "pack_370e6aa"
for sub in ("backend", "tests"):
    sys.path.insert(0, f"{PACK}/{sub}")

from app.services import case_router, report, rule_engine, slot_detector  # noqa: E402
from app.services.case_router import BlockView  # noqa: E402


def build(lines, controls=(), index=0):
    """lines: 글자 줄(줄 간격 50, x=80부터 — tests/test_rule_and_html.make_block 과 같은 좌표). controls: [(줄, x, checked, kind)]."""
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
results = {}

# R-01 CMN-05-03: 한 단위가 수집·이용+제3자 제공을 묶어도 다른 라벨 단위(마케팅)가 있으면 적합
v = build(["[선택] 개인정보 수집·이용, 제3자 제공 및 마케팅 활용 동의", *BODY, "개인정보 수집·이용 및 제3자 제공에 동의합니다", "마케팅 활용에 동의합니다"],
          [(7, 40.0, False, "checkbox"), (8, 40.0, False, "checkbox")])
one = build(["[선택] 개인정보 수집·이용, 제3자 제공 및 마케팅 활용 동의", *BODY, "위 내용에 모두 동의합니다"], [(7, 40.0, False, "checkbox")])
results["R-01"] = (get(v, "CMN-05-03")["status"] == "conforming") and (get(one, "CMN-05-03")["status"] == "deficient")

# R-02 C5-01: 마케팅 활용+광고 수신을 한 컨트롤로 묶어도 야간 컨트롤이 따로 있으면 적합
L = ["[선택] 마케팅 활용 및 광고성 정보 수신 동의", "이벤트 기획을 위해 개인정보를 마케팅에 활용하고 광고성 정보를 문자로 보내드립니다.", "보유 기간: 동의 철회 시까지",
     "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다.", "마케팅 활용 및 광고성 정보 수신에 동의합니다", "야간 광고성 정보 수신에 동의합니다"]
results["R-02"] = get(build(L, [(4, 40.0, False, "checkbox"), (5, 40.0, False, "checkbox")]), "C5-01")["status"] == "conforming"

# R-03 C5-03: '문자·이메일' 묶음 컨트롤 + '앱 푸시' 컨트롤(다른 줄·같은 줄) → 매체별 선택으로 보아 적합
M = ["[선택] 광고성 정보 수신 동의", "신상품 광고를 문자, 이메일, 앱 푸시로 보내드립니다.", "보유 기간: 동의 철회 시까지", "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다."]
a = build([*M, "문자·이메일 수신 동의", "앱 푸시 수신 동의"], [(4, 40.0, False, "checkbox"), (5, 40.0, False, "checkbox")])
b = build([*M, "문자·이메일          앱 푸시"], [(4, 40.0, False, "checkbox"), (4, 400.0, False, "checkbox")])
results["R-03"] = get(a, "C5-03")["status"] == "conforming" and get(b, "C5-03")["status"] == "conforming"

# R-04 CMN-05-03: 같은 줄의 두 쌍(수집·이용 동의함/동의하지않음, 제3자 제공 동의함/동의하지않음)을 한 단위로 합쳐 묶음 미흡. 두 줄로 나누면 적합
row = "수집·이용  동의함  동의하지 않음     제3자 제공  동의함  동의하지 않음"
v1 = build(["[선택] 개인정보 수집·이용 및 제3자 제공 동의", *BODY, row], [(7, x, False, "radio") for x in (200.0, 330.0, 700.0, 830.0)])
v2 = build(["[선택] 개인정보 수집·이용 및 제3자 제공 동의", *BODY, "수집·이용  동의함  동의하지 않음", "제3자 제공  동의함  동의하지 않음"],
           [(7, 200.0, False, "radio"), (7, 330.0, False, "radio"), (8, 200.0, False, "radio"), (8, 330.0, False, "radio")])
results["R-04"] = len(rule_engine._consent_units(v1)) == 1 and get(v1, "CMN-05-03")["status"] == "deficient" and get(v2, "CMN-05-03")["status"] == "conforming"

# R-05 CMN-05-03·B1-01: 영역 라벨 컨트롤 2개면 일반 항목 속 건강정보 혼재 점검을 건너뜀
S = ["[필수] 개인정보 수집·이용 및 제3자 제공 동의", "수집 목적: 보험 상담", "수집 항목: 이름, 휴대전화번호, 건강 정보(병력)", "제공받는 자: 주식회사 다라마(02-555-0101)", "제공 목적: 보험 심사",
     "보유 및 이용 기간: 상담 완료 후 1년", "동의를 거부할 권리가 있으나 거부 시 상담이 불가합니다."]
v = build([*S, "개인정보 수집·이용 동의", "제3자 제공 동의"], [(7, 40.0, False, "checkbox"), (8, 40.0, False, "checkbox")])
results["R-05"] = get(v, "CMN-05-03")["status"] == "conforming" and get(v, "B1-01")["status"] == "needs_review" and get(box(S), "B1-01")["status"] == "deficient"

# R-06 CMN-02-02(both): 라벨이 동의 사항을 가리키지 않는 두 컨트롤(확인/동의)이면 상충 점검을 하지 않음
C = ["[필수] 개인정보 수집·이용 동의", "수집 목적: 면세품 인도", "수집 항목: 여권번호, 출국일", "보유 및 이용 기간: 인도 완료일로부터 1년",
     "동의를 거부할 권리가 있습니다. 동의하지 않으면 서비스 이용이 불가합니다.", "여권번호는 주문 시에도 입력하실 수 있습니다."]
v = build([*C, "위 내용을 확인했습니다", "위 내용에 동의합니다"], [(6, 40.0, False, "checkbox"), (7, 40.0, False, "checkbox")])
results["R-06"] = "상충" not in get(v, "CMN-02-02")["reason"] and "상충" in get(box(C), "CMN-02-02")["reason"]

# R-07 C5-04: 컨트롤이 하나뿐인 일반 광고 수신 동의라도 라벨에 '야간'이 있으면 '야간 별도 동의 있음' 적합
N = ["[선택] 광고성 정보 수신 동의", "문자로 광고를 보내드리며 야간(21시~08시)에도 발송될 수 있습니다.", "보유 기간: 동의 철회 시까지"]
labels = ["광고성 정보 수신 및 야간 수신에 동의합니다", "광고성 정보 수신에 동의합니다(야간 발송 가능)", "광고성 정보 수신 동의(야간 21시~08시 발송)"]
results["R-07"] = all(get(build([*N, lab], [(3, 40.0, False, "checkbox")]), "C5-04")["status"] == "conforming" for lab in labels)

# R-09 SPAM-OUT-02: '[Web발신]' 앞머리가 있으면 '(광고)' 뒤 상호를 전송자 명칭으로 못 읽어 미흡
ad = ["봄맞이 할인 행사 안내", "전 품목 20% 할인", "무료수신거부 080-123-4567"]
plain, pref = get(build(["(광고)KISA쇼핑", *ad]), "SPAM-OUT-02"), get(build(["[Web발신] (광고)KISA쇼핑", *ad]), "SPAM-OUT-02")
results["R-09"] = plain["status"] == "needs_review" and pref["status"] == "deficient" and "전송자 명칭" in pref["reason"]

# R-11 SPAM-OUT-02: 3줄 광고 메시지는 목록 항목으로 보아 '수신거부 방법 없음' 미흡이 확인필요 + '상세 화면' 사유
three = get(build(["(광고)KISA쇼핑", "봄맞이 할인 행사 안내", "문의 1588-0000"]), "SPAM-OUT-02")
four = get(build(["(광고)KISA쇼핑", "봄맞이 할인 행사 안내", "전 품목 20% 할인", "문의 1588-0000"]), "SPAM-OUT-02")
results["R-11"] = three["status"] == "needs_review" and "상세 내용이 별도 화면" in three["reason"] and four["status"] == "deficient"

# R-12 A7-01: '응모'가 쿠폰 예외어로 남아 있음
def a7(line):
    return get(build(["혜택 알림 안내", "회원님께 쇼핑 혜택 정보를 문자로 안내합니다.", line]), "A7-01")
e1 = a7("이벤트 응모로 받은 쿠폰의 소멸 안내는 수신동의와 관계없이 서비스 알림으로 발송됩니다.")
e2 = a7("이벤트 참여로 받은 쿠폰의 소멸 안내는 수신동의와 관계없이 서비스 알림으로 발송됩니다.")
e3 = a7("회원가입 쿠폰은 응모 이벤트와 별개로 수신동의와 관계없이 서비스 알림으로 발송됩니다.")
results["R-12"] = e1["reason_codes"] == ["pass_default"] and e2["reason_codes"] == ["coupon_event"] and e3["status"] == "needs_review" and e3["reason_codes"] == ["pass_default"]

# R-13 B3-02: '이전 목적' 라벨을 목적 칸으로 못 읽어 제4호 이용목적 누락 미흡
O = ["[필수] 개인정보 국외 이전 동의", "이전되는 개인정보 항목: 이름, 이메일", "이전되는 국가: 미국", "이전 일시 및 방법: 회원가입 시 네트워크를 통한 전송",
     "이전받는 자: Example Inc.(privacy@example.com)", "이전받는 자의 이용목적: 고객 지원", "보유 및 이용 기간: 회원 탈퇴 시까지",
     "국외 이전을 거부하시려면 고객센터(1588-0000)로 요청하시면 되며, 거부 시 해외 고객 지원 서비스 이용이 제한됩니다."]
good = get(box(O), "B3-02")
bad = get(box([line.replace("이전받는 자의 이용목적", "이전 목적") for line in O]), "B3-02")
results["R-13"] = good["status"] == "conforming" and bad["status"] == "deficient" and "제4호 이전받는 자의 이용목적" in bad["reason"]

# R-14 B3-02: 국가 '전 세계'·'아시아 지역'·'서비스 이용 국가'는 적합
results["R-14"] = all(get(box([line.replace("이전되는 국가: 미국", "이전되는 국가: " + c) for line in O]), "B3-02")["status"] == "conforming"
                      for c in ("전 세계", "아시아 지역", "서비스 이용 국가"))

# R-15 A3-02: 법률명+조항이 목적 줄 괄호에만 있고 '동의합니다'가 명시돼도 위반 → 확인필요
r = build(["[필수] 주민등록번호 수집·이용 동의", "수집 목적: 본인 확인 및 회원 관리(전자상거래법 제6조 거래기록 보존 포함)", "수집 항목: 주민등록번호",
           "보유 기간: 회원 탈퇴 시까지", "위 주민등록번호 수집·이용에 동의합니다."], [(4, 40.0, False, "checkbox")])
results["R-15"] = get(r, "A3-02")["status"] == "needs_review"

# R-16 CMN-05-03 매핑: 국외 이전 묶음 미흡이 3.3.4-1 에 연결되지 않음(3.3.4-1 롤업은 확인필요)
G = ["[필수] 개인정보 수집·이용 및 국외 이전 동의", "수집 목적: 회원 관리", "수집 항목: 이름, 이메일", "이전되는 국가: 미국", "이전받는 자: Example Inc.(privacy@example.com)",
     "이전 일시 및 방법: 가입 시 네트워크 전송", "이전받는 자의 이용목적: 고객 지원", "보유 및 이용 기간: 회원 탈퇴 시까지",
     "국외 이전을 거부하시려면 고객센터(1588-0000)로 요청하시면 되며, 거부 시 회원가입이 불가합니다."]
g = box(G)
fs = rule_engine.evaluate([g])
c = next(x for x in fs if x["rule_id"] == "CMN-05-03")
roll = {i["control_id"]: i["status"] for i in rule_engine.rollup(fs)}
results["R-16"] = c["status"] == "deficient" and "3.3.4-1" not in c["isms_p_controls"] and roll["3.3.4-1"] == "needs_review"

# R-17 CMN-05-03: '묶음 문제가 없습니다' 사유 + '필수 동의 목적의 마케팅 섞임' 메모가 한 사유에
m = get(box(["[필수] 개인정보 수집·이용 동의", "수집 목적: 회원 관리 및 신상품 홍보 문자 발송", "수집 항목: 이름, 휴대전화번호", "보유 및 이용 기간: 회원 탈퇴 시까지", "동의를 거부할 권리가 있습니다."]), "CMN-05-03")
results["R-17"] = "묶음 문제가 없습니다" in m["reason"] and "마케팅 섞임" in m["reason"]

# R-18 보고서 '법적 근거' 칸: A형 포괄 목적 확인필요 → '법 제22조제3항'만(사유는 그 조문이 목적을 요구하지 않는다고 말함)
n = get(build(["개인정보 수집·이용 안내", "수집 목적: 회원 관리, 서비스 제공 등", "수집 항목: 이름, 휴대전화번호", "보유 및 이용 기간: 회원 탈퇴 시까지",
               "법적 근거: 법 제15조제1항제4호(계약 이행)"]), "CMN-03-01")
results["R-18"] = n["status"] == "needs_review" and report.judgment_basis(n) == "법 제22조제3항"

# R-19 CMN-05-03·C2-01: 같은 민감정보 혼재를 같은 사유로 두 규칙이 미흡(메모 없음)
s = build(["[선택] 개인정보 수집·이용 동의", "수집 목적: 맞춤 상담", "수집 항목: 이름, 건강 정보(병력)", "보유 및 이용 기간: 수집일로부터 1년", "동의를 거부할 권리가 있습니다.", "□ 동의함 □ 동의하지 않음"],
          [(5, 40.0, False, "checkbox"), (5, 200.0, False, "checkbox")])
fs = rule_engine.evaluate([s])
x, y = (next(f for f in fs if f["rule_id"] == rid and f["consent_block_id"] == s.id) for rid in ("CMN-05-03", "C2-01"))
results["R-19"] = x["status"] == y["status"] == "deficient" and x["reason"] == y["reason"]

for key in sorted(results):
    print(key, "재현됨" if results[key] else "재현 안 됨")
assert all(results.values()), results
