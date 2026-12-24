"""동의 화면을 잘못 빼지 않는다(2026-12-23 사용자 지시 묶음 2·결정 Q6, 외부 감사 검증 IA-134·156, N-01·02·03). OCR 없음.

원리: 제외 표지(연령 확인·이용약관·전체 동의·앞머리 조각)는 낱말이 아니라 그 줄이 받는 것으로 판단한다.
- EXCLUDE-JOINT: 연령 확인·이용약관 표지가 있어도 같은 줄이 개인정보 처리 동의를 함께 받거나 블록에 고지 칸이 있으면 빼지 않는다.
  판정은 그 표지를 뺀 같은 화면(쌍둥이)과 같다.
- TERMS-PRIVACY-BUNDLE(Q6): 이용약관과 개인정보 처리(방침)를 묶은 동의는 묶음 자체를 확인필요(CMN-05-03)로 두고, 목적·항목·보유기간이 있으면
  일반 동의와 같은 규칙으로 모두 평가한다.
- TERMS-AD-BUNDLE(2026-12-24 사용자 결정): 그 묶음에 홍보·판매 권유(광고)까지 섞였으면, 섞인 사실을 C5-08·C5-01 이 위반·미흡으로 지적할 때만
  CMN-05-03 을 확인필요로 두고 사유에 그 규칙을 적는다. 아무 규칙도 지적하지 않으면(선택 동의, 필수·선택 표시 없음) CMN-05-03 이 미흡이다.
- TOGGLE-OWN-CONSENT: '모두·전체'가 있어도 처리 사항을 함께 적었고 그 사항을 따로 고르는 동의가 화면에 없으면 전체 동의가 아니라 그 동의 자체다.
  처리 사항을 적지 않은 '모두 동의'도 화면의 유일한 동의 수단이고 고지 칸이 있으면 그 고지에 대한 동의다.
- RULED-NOTICE-UNIT: 광고 메시지, 수신동의 처리결과·여부 확인 안내, 처리위탁 공개는 동의도 고지 칸도 없지만 전용 규칙이 있으므로 앞머리 조각으로 빼지 않는다.
  광고 메시지는 광고 전송 규칙(SPAM-OUT)만 본다.
대조(계속 빠져야 함): '만 14세 이상입니다', '서비스 이용약관 동의', '약관 전체 동의', 고지 칸이 없는 '모두 동의합니다', 항목마다 따로 고르는 동의가 있는 요약 줄.
문구는 감사 재현 화면·회귀 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from app.services import offline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen


@pytest.fixture()
def analyse(tmp_path, monkeypatch):
    def run(screen: Screen):
        path = tmp_path / "synthetic.png"
        screen.image.save(path)
        monkeypatch.setattr(offline, "get_provider", lambda: FakeOcrProvider([OcrLine(text, bbox, 0.99) for text, bbox in screen.lines]))
        return offline.analyse_files([path])
    return run


def row(s: Screen, *cells: tuple[int, str], **style) -> None:
    for x, value in cells[:-1]:
        s.text(value, x=x, size=22, advance=False, **style)
    s.text(cells[-1][1], x=cells[-1][0], size=22, **style)


def lines(s: Screen) -> None:
    for value in ("이용 목적: 도서 대여 예약, 신간 광고 발송", "이용 항목: 이름, 연락처, 생년월일", "보유 기간: 3년"):
        s.text(value, size=22)


def label_table(s: Screen) -> None:
    row(s, (40, "수집 목적"), (300, "수강 후기 분석"))
    row(s, (40, "수집 항목"), (300, "이름, 수강 과목"))
    row(s, (40, "보유 기간"), (300, "무기한 보관"))


def recipient_table(s: Screen) -> None:
    row(s, (40, "제공받는 자"), (240, "제공 목적"), (460, "제공 항목"), (660, "보유 기간"))
    row(s, (40, "협력사 등"), (240, "상품 권유"), (460, "이름, 연락처"), (660, "2년"))


def consent(label: str | tuple[str, ...], body=None, below: bool = False, control: bool = True) -> Screen:
    """동의 줄(여러 줄이면 이어짐)과 고지 칸. below: 고지 칸 아래에 동의 줄."""
    s = Screen(width=900, height=700)
    s.y = 60
    if below and body:
        body(s)
    first, *rest = (label,) if isinstance(label, str) else label
    if control:
        s.checkbox("unchecked", size=24)
    s.text(first, x=86, size=24)
    for value in rest:
        s.text(value, x=86, size=24)
    if body and not below:
        body(s)
    return s


def verdicts(result, skip: tuple[str, ...] = ()) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for finding in result["findings"]:
        if finding["status"] != "not_applicable" and finding["rule_id"] not in skip:
            out.setdefault(finding["rule_id"], []).append(finding["status"])
    return {key: sorted(value) for key, value in sorted(out.items())}


def assessed(result) -> list:
    return [view for view in result["blocks"] if not view.is_master and not view.skip_reason]


JOINT_AGE = {
    "EXCLUDE-JOINT-age-lines": ("[필수] 만 14세 이상이며 개인정보 수집·이용에 동의합니다", "[필수] 개인정보 수집·이용에 동의합니다", lines),
    "EXCLUDE-JOINT-age-label-table": ("(선택) 만 14세 이상 확인 및 개인정보 수집·이용 동의", "(선택) 개인정보 수집·이용 동의", label_table),
    "EXCLUDE-JOINT-age-header-table": ("[선택] 만14세 이상이고 개인정보 제3자 제공에 동의합니다", "[선택] 개인정보 제3자 제공에 동의합니다", recipient_table),
    "EXCLUDE-JOINT-age-marketing": ("[선택] 만 14세 이상으로서 마케팅 활용에 동의합니다", "[선택] 마케팅 활용에 동의합니다", lines),
}


@pytest.mark.parametrize("case", sorted(JOINT_AGE))
def test_EXCLUDE_JOINT_age_line_with_consent_is_assessed_like_its_twin(case, analyse):
    joint, plain, body = JOINT_AGE[case]
    result, twin = analyse(consent(joint, body)), analyse(consent(plain, body))
    assert assessed(result) and verdicts(result) == verdicts(twin), case
    assert any(status == "deficient" for statuses in verdicts(result).values() for status in statuses)


def test_EXCLUDE_JOINT_age_line_wrapped_before_the_consent(analyse):
    """'…이상이며,' 뒤에서 줄이 바뀐 동의 줄도 한 줄로 본다(고지 칸이 없어 앞줄만 보면 연령 확인으로 읽힌다)."""
    result = analyse(consent(("[필수] 만 14세 이상이며,", "개인정보 수집·이용에 동의합니다")))
    assert assessed(result)


@pytest.mark.parametrize("label", ["[필수] 만 14세 이상입니다", "[필수] 도서관 이용약관 동의", "(필수) 만 14세 이상 및 회원약관 확인"])
@pytest.mark.parametrize("body", [lines, label_table])
def test_EXCLUDE_JOINT_block_with_notice_fields_is_assessed(label, body, analyse):
    """줄 자체는 연령 확인·약관뿐이어도 같은 블록에 개인정보 고지 칸이 있으면 뺄 수 없다."""
    result = analyse(consent(label, body))
    assert assessed(result) and "deficient" in {status for statuses in verdicts(result).values() for status in statuses}


BUNDLES = {
    "TERMS-PRIVACY-BUNDLE-lines": ("[필수] 이용약관 및 개인정보 처리방침 동의", "[필수] 개인정보 수집·이용 동의", lines),
    "TERMS-PRIVACY-BUNDLE-label-table": ("(선택) 회원약관·개인정보처리방침에 동의합니다", "(선택) 개인정보 수집·이용에 동의합니다", label_table),
    "TERMS-PRIVACY-BUNDLE-order": ("[필수] 개인정보 취급방침과 서비스 이용약관에 동의합니다", "[필수] 개인정보 수집·이용에 동의합니다", lines),
}


@pytest.mark.parametrize("case", sorted(BUNDLES))
def test_TERMS_PRIVACY_BUNDLE_with_fields_uses_the_same_rules(case, analyse):
    bundle, plain, body = BUNDLES[case]
    result, twin = analyse(consent(bundle, body)), analyse(consent(plain, body))
    assert verdicts(result, ("CMN-05-03",)) == verdicts(twin, ("CMN-05-03",)), case
    finding = next(f for f in result["findings"] if f["rule_id"] == "CMN-05-03" and f["status"] != "not_applicable")
    assert finding["status"] in ("needs_review", "deficient") and "이용약관" in finding["reason"], finding["reason"]


@pytest.mark.parametrize("label", ["[필수] 이용약관 및 개인정보처리방침 동의", "[선택] 멤버십 이용약관, 개인정보 처리방침에 동의합니다", "이용약관과 개인정보 취급방침에 모두 동의합니다"])
def test_TERMS_PRIVACY_BUNDLE_without_fields_is_needs_review(label, analyse):
    result = analyse(consent(label))
    assert len(assessed(result)) == 1
    finding = next(f for f in result["findings"] if f["rule_id"] == "CMN-05-03" and f["status"] != "not_applicable")
    assert finding["status"] == "needs_review" and "이용약관" in finding["reason"] and any("따로" in question for question in finding["audit_questions"])
    assert not {f["rule_id"] for f in result["findings"] if f["status"] == "violation"}


def ad_lines(s: Screen) -> None:
    for value in ("이용 목적: 강좌 예약 접수, 할인 광고 발송", "이용 항목: 이름, 연락처", "보유 기간: 회원 탈퇴 시까지"):
        s.text(value, size=22)


def plain_table(s: Screen) -> None:
    row(s, (40, "수집 목적"), (300, "강좌 예약 접수"))
    row(s, (40, "수집 항목"), (300, "이름, 연락처"))
    row(s, (40, "보유 기간"), (300, "회원 탈퇴 시까지"))


AD_BUNDLES = {   # 광고가 든 곳: 동의 줄(고지 칸 없음), 동의 줄(라벨 열 표 아래), 목적 칸
    "TERMS-AD-BUNDLE-line": ("이용약관, 개인정보 수집·이용 및 광고성 정보 수신에 동의합니다", None, False),
    "TERMS-AD-BUNDLE-line-below-table": ("서비스 이용약관·개인정보 처리방침·마케팅 활용 동의", plain_table, True),
    "TERMS-AD-BUNDLE-purpose": ("회원약관 및 개인정보 수집·이용 동의", ad_lines, False),
    "TERMS-AD-BUNDLE-all-of": ("개인정보 처리방침, 이용약관, 마케팅 정보 활용에 모두 동의합니다", None, False),
}


def bundle_finding(result) -> dict:
    """약관을 묶은 동의 줄이 제목인 블록의 CMN-05-03."""
    block = next(view for view in assessed(result) if "약관" in view.header_text)
    return next(f for f in result["findings"] if f["rule_id"] == "CMN-05-03" and f["consent_block_id"] == block.id)


@pytest.mark.parametrize("tag", ["[선택] ", ""])
@pytest.mark.parametrize("case", sorted(AD_BUNDLES))
def test_TERMS_AD_BUNDLE_not_flagged_elsewhere_is_deficient(case, tag, analyse):
    label, body, below = AD_BUNDLES[case]
    finding = bundle_finding(analyse(consent(tag + label, body, below)))
    assert finding["status"] == "deficient" and "이용약관" in finding["reason"] and "홍보·판매 권유" in finding["reason"], finding["reason"]
    assert "에서 판정" not in finding["reason"], finding["reason"]   # 다른 규칙이 지적한다고 쓰지 않는다


@pytest.mark.parametrize("case", sorted(set(AD_BUNDLES) - {"TERMS-AD-BUNDLE-purpose"}))
def test_TERMS_AD_BUNDLE_mandatory_is_judged_by_C5_08(case, analyse):
    label, body, below = AD_BUNDLES[case]
    result = analyse(consent("[필수] " + label, body, below))
    assert verdicts(result).get("C5-08") == ["violation"]
    finding = bundle_finding(result)
    assert finding["status"] == "needs_review" and "C5-08에서" in finding["reason"], finding["reason"]


def test_TERMS_AD_BUNDLE_mandatory_purpose_keeps_existing_deficient(analyse):
    """대조: 광고가 필수 동의의 목적 칸에만 있으면 CMN-05-03 의 기존 점검(필수 동의 속 마케팅)이 미흡으로 지적한다 — 같은 사실을 한 번만 적는다."""
    label, body, below = AD_BUNDLES["TERMS-AD-BUNDLE-purpose"]
    finding = bundle_finding(analyse(consent("[필수] " + label, body, below)))
    assert finding["status"] == "deficient" and finding["reason"].count("홍보·판매 권유") == 1, finding["reason"]


@pytest.mark.parametrize("label,body,below", [("[선택] 이용약관, 개인정보 마케팅 활용 및 광고성 정보 수신에 동의합니다", None, False),
                                              ("서비스약관·개인정보 처리방침·마케팅 활용·광고성 정보 수신 동의", plain_table, False),
                                              ("(선택) 광고성 정보 수신 및 마케팅 활용, 개인정보 수집·이용, 회원약관 동의", plain_table, True)])
def test_TERMS_AD_BUNDLE_judged_by_C5_01(label, body, below, analyse):
    """마케팅 활용과 광고 수신을 한 동의로 받은 사실은 C5-01 이 지적하므로 CMN-05-03 은 확인필요 그대로다."""
    result = analyse(consent(label, body, below))
    assert verdicts(result).get("C5-01") == ["deficient"]
    finding = bundle_finding(result)
    assert finding["status"] == "needs_review" and "C5-01에서" in finding["reason"], finding["reason"]


@pytest.mark.parametrize("label,body", [("[선택] 이용약관 및 개인정보 처리방침 동의", plain_table), ("이용약관, 개인정보 수집·이용 및 맞춤형 추천 서비스에 동의합니다", None),
                                        ("[선택] 이용약관 및 개인정보 수집·이용 동의 (이벤트 안내)", plain_table)])
def test_TERMS_AD_BUNDLE_without_marketing_stays_needs_review(label, body, analyse):
    """대조: 광고가 없거나 맞춤형 추천·'이벤트 안내'뿐이면(홍보·판매 권유로 단정하지 않음) 확인필요 그대로다."""
    finding = bundle_finding(analyse(consent(label, body)))
    assert finding["status"] == "needs_review" and "홍보·판매 권유" not in finding["reason"], finding["reason"]


def test_TERMS_AD_BUNDLE_separate_ad_consent_stays_needs_review(analyse):
    """대조: 광고 수신 동의를 같은 화면에서 따로 받으면 약관 묶음에는 광고가 없다."""
    result = analyse(listing("[필수] 이용약관 및 개인정보 처리방침 동의", "[선택] 광고성 정보 수신 동의"))
    first = next(f for f in result["findings"] if f["rule_id"] == "CMN-05-03" and f["consent_block_id"] == assessed(result)[0].id)
    assert first["status"] == "needs_review" and "홍보·판매 권유" not in first["reason"]


TOGGLES = {
    "TOGGLE-OWN-CONSENT-top": ("개인정보 수집·이용 및 마케팅 활용에 모두 동의합니다", "개인정보 수집·이용 및 마케팅 활용에 동의합니다", lines, False),
    "TOGGLE-OWN-CONSENT-below": ("위 개인정보 수집·이용, 제3자 제공에 모두 동의합니다", "위 개인정보 수집·이용, 제3자 제공에 동의합니다", recipient_table, True),
    "TOGGLE-OWN-CONSENT-tagged": ("[필수] 개인정보 수집·이용 및 국외 이전 전체 동의", "[필수] 개인정보 수집·이용 및 국외 이전 동의", label_table, False),
    "TOGGLE-OWN-CONSENT-only-control": ("위 사항에 모두 동의합니다", "위 사항에 동의합니다", label_table, True),
    "TOGGLE-OWN-CONSENT-only-control-top": ("아래 사항에 모두 동의", "아래 사항에 동의", lines, False),
}


@pytest.mark.parametrize("case", sorted(TOGGLES))
def test_TOGGLE_OWN_CONSENT_is_assessed_like_its_twin(case, analyse):
    all_of, plain, body, below = TOGGLES[case]
    result, twin = analyse(consent(all_of, body, below)), analyse(consent(plain, body, below))
    assert not any(view.is_master for view in result["blocks"])
    assert verdicts(result) == verdicts(twin), case


def message(*texts: str, x: int = 60) -> Screen:
    s = Screen(width=760, height=520)
    s.y = 60
    for value in texts:
        s.text(value, x=x, size=23)
    return s


ADS = {
    "RULED-NOTICE-UNIT-ad-sender": ["(광고) 달빛공방", "주말 도자기 체험 30% 할인", "이번 주말에 만나요."],
    "RULED-NOTICE-UNIT-ad-no-sender": ["(광고) 여름맞이 특가, 캠핑용품 반값", "오늘 자정에 끝납니다."],
    "RULED-NOTICE-UNIT-ad-carrier": ["[Web발신]", "(광고)산들농원 사과 예약 판매", "한 상자 2만원", "문의 054-111-2222"],
}


@pytest.mark.parametrize("case", sorted(ADS))
def test_RULED_NOTICE_UNIT_ad_message_alone_uses_only_spam_rules(case, analyse):
    result = analyse(message(*ADS[case]))
    found = verdicts(result)
    assert found.get("SPAM-OUT-02") == ["deficient"], found
    assert all(rule_id.startswith("SPAM") for rule_id in found), found


NOTICES = {
    "RULED-NOTICE-UNIT-result": (["광고성 정보 수신거부 처리결과 안내", "안녕하세요, 회원님.", "요청하신 수신거부가 완료되었습니다.", "이용해 주셔서 고맙습니다."], "A8-01"),
    "RULED-NOTICE-UNIT-result-logo": (["달빛공방", "마케팅 정보 수신동의 처리결과를 알려드립니다", "처리 내용: 수신 동의 완료", "궁금한 점은 고객센터로 문의해 주세요."], "A8-01"),
    "RULED-NOTICE-UNIT-reconfirm": (["마케팅 정보 수신동의 여부 확인 안내", "고객님은 광고성 정보 수신에 동의하셨습니다.", "계속 받으시려면 따로 하실 일은 없습니다.", "늘 이용해 주셔서 고맙습니다."], "A8-02"),
}


@pytest.mark.parametrize("case", sorted(NOTICES))
def test_RULED_NOTICE_UNIT_reception_notice_alone_is_assessed(case, analyse):
    """네 줄 이상으로 적는다 — 세 줄 이하는 목록 항목 원칙(상세가 다른 화면)으로 확인필요다."""
    texts, rule_id = NOTICES[case]
    found = verdicts(analyse(message(*texts)))
    assert found.get(rule_id) == ["deficient"], found


def consignment(kind: str) -> Screen:
    s = Screen(width=900, height=520)
    s.y = 60
    if kind == "table":
        s.text("서비스 운영을 위해 다음과 같이 개인정보 처리업무를 위탁합니다.", size=22)
        row(s, (40, "수탁업체"), (420, "위탁 업무 내용"))
        row(s, (40, "한빛택배"), (420, "주문 도서 배송"))
    elif kind == "columns":
        s.text("당사는 아래 업체에 개인정보 처리를 맡기고 있습니다.", size=22)
        row(s, (40, "위탁받는 자"), (420, "위탁하는 업무"))
        row(s, (40, "푸른전산"), (420, "전산 시스템 운영"))
        row(s, (40, "다온상담"), (420, "고객 상담"))
    else:
        s.text("고객 문의 응대를 위해 업무 일부를 위탁하고 있습니다.", size=22)
        row(s, (40, "수탁사"), (300, "다온상담"))
        row(s, (40, "위탁업무"), (300, "전화 상담, 문의 접수"))
    return s


@pytest.mark.parametrize("kind", ["table", "columns", "labels"])
def test_RULED_NOTICE_UNIT_consignment_disclosure_alone_is_assessed(kind, analyse):
    result = analyse(consignment(kind))
    assert len(assessed(result)) == 1 and "A6-02" in verdicts(result), verdicts(result)


def listing(*labels: str) -> Screen:
    s = Screen(width=900, height=700)
    s.y = 50
    for label in labels:
        s.checkbox("unchecked", size=24)
        s.text(label, x=86, size=24)
        s.y += 14
    return s


# ---- 대조: 계속 빠져야 하는 것 -----------------------------------------------------------------------

@pytest.mark.parametrize("label", ["만 14세 이상입니다", "[필수] 만 14세 이상입니다", "서비스 이용약관 동의", "약관 전체 동의", "모두 동의합니다", "(필수) 만 14세 이상이며 서비스 이용약관에 동의합니다"])
def test_KEEP_EXCLUDED_lines_without_privacy_consent(label, analyse):
    assert not assessed(analyse(consent(label)))


def test_KEEP_EXCLUDED_terms_with_article_text(analyse):
    """약관 조문의 '(목적)'은 개인정보 고지 칸이 아니다."""
    def articles(s: Screen) -> None:
        s.text("제1조 (목적) 이 약관은 공방 예약 서비스의 이용 조건을 정합니다.", size=22)
        s.text("제2조 (이용 기간) 예약한 시간 동안 이용할 수 있습니다.", size=22)
    assert not assessed(analyse(consent("[필수] 공방 이용약관 동의", articles)))


def test_KEEP_EXCLUDED_footer_links(analyse):
    """동의 문구도 동의 수단도 없는 '이용약관 | 개인정보처리방침' 바닥글 링크는 동의가 아니다."""
    assert not assessed(analyse(message("이용약관 | 개인정보처리방침 | 고객센터")))


SUMMARIES = ["이용약관, 개인정보 수집·이용, 광고성 정보 수신에 모두 동의합니다", "전체 동의 (개인정보 수집·이용, 광고성 정보 수신 포함)", "아래 약관에 모두 동의합니다"]


@pytest.mark.parametrize("label", SUMMARIES)
def test_KEEP_EXCLUDED_summary_line_with_individual_consents(label, analyse):
    """적은 사항마다 따로 고르는 동의가 같은 화면에 있으면 요약 줄은 전체 동의 그대로다."""
    result = analyse(listing(label, "[필수] 서비스 이용약관 동의", "[필수] 개인정보 수집·이용 동의", "[선택] 광고성 정보 수신 동의"))
    masters = [view for view in result["blocks"] if view.is_master]
    assert [view.header_text for view in masters] == [label]
    assert len(assessed(result)) == 2


def titled(toggle: str, title: str, body, below: bool) -> Screen:
    """표지도 컨트롤도 없는 '…동의' 제목과 고지 칸, 그리고 '모두·전체' 줄(제목 위 또는 고지 칸 아래)."""
    s = Screen(width=900, height=700)
    s.y = 60
    if not below:
        s.labelled_checkbox("unchecked", toggle, size=22)
    s.text(title, size=26, bold=True)
    body(s)
    if below:
        s.labelled_checkbox("unchecked", toggle, size=22)
    return s


TITLED = [("전체 동의", "수강 후기 활용 동의", lines), ("모두 동의합니다", "개인정보 제3자 제공 동의", recipient_table), ("아래 내용에 모두 동의", "도서 대여 정보 이용 동의", label_table)]


@pytest.mark.parametrize("toggle,title,body", TITLED)
def test_KEEP_EXCLUDED_toggle_above_a_titled_consent(toggle, title, body, analyse):
    """전체 동의 줄 아래에 '…동의' 제목이 따로 있으면(항목 표지가 없어도) 그 제목이 개별 동의이고 위 줄은 전체 동의다."""
    result = analyse(titled(toggle, title, body, below=False))
    assert [view.header_text for view in result["blocks"] if view.is_master] == [toggle]
    assert [view.header_text for view in assessed(result)] == [title]


@pytest.mark.parametrize("toggle,title,body", TITLED)
def test_TOGGLE_OWN_CONSENT_below_a_titled_notice(toggle, title, body, analyse):
    """같은 줄이 고지 칸 아래에 있고 화면의 유일한 동의 수단이면 그 고지에 대한 동의다."""
    result = analyse(titled(toggle, title, body, below=True))
    assert not any(view.is_master for view in result["blocks"])


def test_TOGGLE_OWN_CONSENT_summary_with_a_matter_not_offered_separately(analyse):
    """요약 줄에 적은 사항 중 따로 고르는 동의가 없는 것(제3자 제공)이 있으면 그 줄이 그 사항을 받는 동의다."""
    result = analyse(listing("개인정보 수집·이용, 제3자 제공에 모두 동의합니다", "[필수] 개인정보 수집·이용 동의", "[필수] 서비스 이용약관 동의"))
    assert not any(view.is_master for view in result["blocks"])
