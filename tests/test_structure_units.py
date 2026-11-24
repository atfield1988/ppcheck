"""판정 단위·블록 맥락·보유기간 단서(구조 개선 2~4단계, 2026-11-23 회의록 ④ 2·3·4번, decisions.md 2026-11-23 Q1·Q2·Q5).

원리(유형 ID):
- frag_*: 값이 있는 고지 슬롯(목적·항목·보유기간·제공받는 자)도, 동의 수단(라벨이 붙은 컨트롤·글자 선택지·동의 문장)도, 개인정보 처리를
  가리키는 유형 표지 제목('[필수] 개인정보 …')도 없는 블록은 판정 단위가 아니다. 앞 판정 단위에 합쳐 슬롯 탐지·라우팅을 다시 하고,
  앞 단위가 없는 맨 앞 조각만 제외한다(짧은 제목이면 다음 블록의 맥락으로). 라벨 없는 컨트롤(스크롤바 화살표 등)은 동의 수단·유형 판정에 쓰지 않는다.
  frag_section_title(절 제목), frag_table_header(표 머리글만), frag_table_cell(표 칸 조각), frag_popup_title(팝업 제목·홍보 카드),
  frag_refusal_paragraph(거부·불이익 문단).
- ctx_*: 안내문·안내문 전환 대상·제3자 제공 같은 예외는 블록마다 한 번 계산한 context 로만 판단한다.
  ctx_notice_exempt(전환 대상 예외가 context 를 따름), ctx_third_party_notice(제3자 제공 블록은 CMN-01-02 거부권 기준 미적용,
  동의 수단 없음·동의 간주는 CMN-05-01 미흡, 위반 없음), ctx_required_notice_title(제목 '안내' + 동의 수단 없음 → '[필수]'가 있어도 A형, Q2),
  ctx_request_vocab('VOC'·'고객의 소리'는 요청 응대 명사, Q5).
- ctx_third_party_popup_dismiss(결정 4): 제3자 제공 블록에 화면만 닫는 버튼('확인'·닫기·×)만 있으면 CMN-05-01 확인필요, 처리를 실행하는 버튼이
  있거나 버튼 없이 안내뿐이면 미흡. 선택 동의 간주는 위반, 필수 제3자 제공 간주는 미흡, 필수 수집·이용 간주는 확인필요(결정 8).
  제3자 제공 블록은 CMN-01-02 전체가 해당없음(결정 7).
- masked_rrn_*(결정 6): 뒷자리를 가린 주민등록번호 증명서 항목은 CMN-05-03 의 고유식별정보 중복 판단과 안내문 전환 대상의 강조 예외에서
  고유식별정보로 보지 않는다(가리지 않은 주민등록번호는 그대로).
- proviso_*: 보유기간의 법령 보존 단서('단, 관계 법령에 … 보관', '법령상 보존 의무가 있는 경우를 제외하고')는 비동의 처리 문구·법적 근거가 아니다.
  proviso_not_nonconsent(CMN-01-02 의 비동의 처리 검색 전에 지우고, 줄이 이어지면 보유기간 슬롯에 붙임), proviso_retention_ok(단서는 CMN-03-01 양호,
  표 칸 속 단서 포함).

문구는 원래 캡처 문구와 겹치지 않게 지었다(OCR 없음, 영역 좌표를 직접 만든다).
"""
from __future__ import annotations

import pytest

from app.services import pipeline, rule_engine

LINE_H = 30
GAP = 20


def screen(blocks, start_y: float = 40.0):
    """blocks: 블록마다 행 목록. 행 = 문자열(x=80) 또는 칸 목록[(텍스트, x)]. 칸 텍스트가 '□' 이면 그 자리에 컨트롤, '▣' 이면 체크된 컨트롤.

    반환: (regions, block_defs). 블록 순서·행 순서대로 vy 가 커진다.
    """
    regions, defs, y = [], [], start_y
    for b_index, rows in enumerate(blocks):
        block_id = f"blk{b_index}"
        header_id = None
        for row in rows:
            cells = [(row, 80.0)] if isinstance(row, str) else row
            for text, x in cells:
                if text in ("□", "▣"):
                    regions.append({"id": f"r{len(regions)}", "asset_id": "asset-0", "page_index": 0, "kind": "control", "text": "", "confidence": 1.0,
                                    "bbox": [x, y, x + 24.0, y + 24.0], "vy1": y, "vy2": y + 24.0, "consent_block_id": block_id, "corrected": False,
                                    "visual_features": {"checked": text == "▣", "control_type": "checkbox"}})
                    continue
                region = {"id": f"r{len(regions)}", "asset_id": "asset-0", "page_index": 0, "kind": "text", "text": text, "confidence": 0.99,
                          "bbox": [x, y, x + len(text) * 18.0, y + LINE_H], "vy1": y, "vy2": y + LINE_H, "consent_block_id": block_id, "corrected": False,
                          "visual_features": {"is_emphasized": False, "font_scale_ratio": 1.0}}
                regions.append(region)
                header_id = header_id or region["id"]
            y += LINE_H + GAP
        y += GAP
        defs.append({"id": block_id, "index": b_index, "header_region_id": header_id, "is_master": False})
    return regions, defs, y


def run(blocks):
    regions, defs, height = screen(blocks)
    views, _, findings = pipeline.assess(regions, defs, [], {"document_type": "auto"}, height)
    return views, findings


def status(findings, rule_id, view):
    matches = [f["status"] for f in findings if f["rule_id"] == rule_id and f["consent_block_id"] == view.id]
    return rule_engine.worst(matches) if matches else "not_applicable"


def block_findings(findings, view):
    return [f for f in findings if f["consent_block_id"] == view.id]


def texts_of(view) -> str:
    return " ".join(region["text"] for region in view.texts)


# ---- frag_section_title -------------------------------------------------------------------------------------

UNIT = [[("□", 40.0), ("[필수] 강좌 수강 신청 정보 수집·이용 동의", 80.0)], "수집 목적: 수강 신청 접수와 수강 안내", "수집 항목: 이름, 휴대전화번호", "보유 기간: 강좌 종료일로부터 6개월"]


@pytest.mark.parametrize("title", ["[야간반 수강 시]", "2. 기타 사항", "※ 단체 신청 해당"])
def test_frag_section_title_merges_into_previous_unit(title):
    views, findings = run([UNIT, [title]])
    unit, fragment = views
    assert fragment.skip_reason and not block_findings(findings, fragment)
    assert title in texts_of(unit)


@pytest.mark.parametrize("title", ["강좌 안내 센터", "수강 신청서 작성", "평생학습관 예약"])
def test_frag_leading_title_is_excluded_and_passed_as_context(title):
    views, findings = run([[title], UNIT])
    leading, unit = views
    assert leading.skip_reason and not block_findings(findings, leading)
    assert title in unit.context_titles


# ---- frag_table_header / frag_table_cell --------------------------------------------------------------------

TABLES = [
    (["처리 항목", "처리 목적", "보관 기간"], ["성명, 연락처", "도서 대출 관리", "반납일로부터 1년"]),
    (["수집 항목", "보유 기간"], ["차량 번호", "출차일로부터 3개월"]),
    (["항목", "목적", "보유·이용 기간", "수집 방법"], ["생년월일", "연령 확인", "확인 후 즉시 파기", "직접 입력"]),
]


def table_row(cells, x0: float = 80.0, step: float = 200.0):
    return [(cell, x0 + index * step) for index, cell in enumerate(cells)]


@pytest.mark.parametrize("columns,values", TABLES)
def test_frag_table_header_and_cells_merge_and_fill_slots(columns, values):
    title = [[("□", 40.0), ("[필수] 시설 이용 정보 처리 동의", 80.0)]]
    views, findings = run([title, [table_row(columns)], [table_row(values)]])
    unit = views[0]
    assert all(view.skip_reason for view in views[1:])
    assert all(not block_findings(findings, view) for view in views[1:])
    filled = {name: slot["value"] for name, slot in unit.slots.items()}
    assert any(values[0].split(",")[0] in value for value in filled.values()) and len(filled) >= 2, filled  # 표 칸 값이 머리글 블록의 슬롯으로 돌아온다


@pytest.mark.parametrize("cell", ["추가 보관 6개월", "(정산 완료 시 파기)", "1년 이내"])
def test_frag_table_cell_merges(cell):
    views, findings = run([UNIT, [[(cell, 480.0)]]])
    unit, fragment = views
    assert fragment.skip_reason and not block_findings(findings, fragment)
    assert cell in texts_of(unit)


# ---- frag_popup_title: 팝업 제목·홍보 카드 + 라벨 없는 컨트롤 --------------------------------------------------------

PROMO = [
    ["멤버십 연결하기", [("×", 520.0)], [("적립 혜택 안내", 120.0), ("□", 860.0)], "연결하시면 구매 금액의 1%가 적립됩니다."],
    ["포인트 통합 신청", [("닫기", 520.0)], [("통합 혜택", 120.0), ("□", 860.0)], "가맹점 어디서나 포인트를 쓰실 수 있습니다.", "적립 기준은 매장마다 다릅니다."],
    ["카드 등록", [("x", 520.0)], [("□", 860.0)], "등록하면 결제가 빨라집니다."],
]
THIRD = [[("□", 40.0), ("[필수] 제휴사 회원 정보 제공 동의", 80.0)], "제공받는 자: 주식회사 다온포인트(02-555-0101)", "제공 목적: 포인트 적립 연동",
         "제공 항목: 회원번호, 휴대전화번호", "제공받는 자의 보유·이용 기간: 연동 해지 시까지", "동의를 거부할 권리가 있으며, 거부 시 포인트 연동이 제한됩니다."]


@pytest.mark.parametrize("promo", PROMO)
def test_frag_popup_title_is_excluded_and_unlabelled_control_ignored(promo):
    views, findings = run([promo, THIRD])
    leading, unit = views
    assert leading.skip_reason and not block_findings(findings, leading)
    assert not any(control["kind"] == "control" for control in leading.controls)  # 라벨 없는 컨트롤은 동의 수단이 아니다
    assert unit.type == "B" and unit.primary_case == "B-2"


@pytest.mark.parametrize("promo", PROMO)
def test_unlabelled_control_does_not_make_consent_type(promo):
    """라벨 없는 컨트롤만 있는 안내 블록은 그 컨트롤 때문에 B형(assumed)이 되지 않는다."""
    rows = [promo[0], [("□", 860.0)], "목적: 포인트 적립 안내", "항목: 회원번호", "보유 기간: 탈퇴 시까지"]
    views, _ = run([rows])
    assert views[0].type_source != "assumed" and not views[0].controls


# ---- frag_refusal_paragraph ---------------------------------------------------------------------------------

REFUSALS = [
    "회원 정보 처리(필수) 동의를 거부하실 수 있으나, 거부 시 상담 접수가 제한됩니다.",
    "상기 정보의 제공에 동의하지 않으실 수 있으며, 이 경우 예약을 진행하기 어렵습니다.",
    "고객님은 수집에 대한 동의를 거부할 권리가 있습니다. 다만 거부하시면 배송 조회를 하실 수 없습니다.",
]


@pytest.mark.parametrize("paragraph", REFUSALS)
def test_frag_refusal_paragraph_merges_into_previous_unit(paragraph):
    views, findings = run([UNIT, [paragraph]])
    unit, fragment = views
    assert fragment.skip_reason and not block_findings(findings, fragment)
    assert "refusal_right" in unit.slots or "refusal_right" in unit.shared_slots


# ---- ctx_required_notice_title (Q2) -------------------------------------------------------------------------

NOTICE_TITLES = ["[필수] 강좌 신청 정보 처리 안내", "개인정보 처리 안내 (필수)", "<필수> 예약자 정보 수집 안내"]
NOTICE_BODY = ["수집 항목: 이름, 연락처", "처리 목적: 강좌 예약 확인", "보유 기간: 예약일로부터 3개월", "위 정보의 수집을 거부하실 수 있으며, 거부 시 예약이 제한됩니다."]


@pytest.mark.parametrize("title", NOTICE_TITLES)
def test_ctx_required_notice_title_is_type_a(title):
    views, findings = run([[title, *NOTICE_BODY]])
    view = views[0]
    assert view.type == "A"
    assert status(findings, "CMN-01-02", view) == "deficient"  # 안내문 속 거부권 문구(2026-11-19 기준)


@pytest.mark.parametrize("title", NOTICE_TITLES)
def test_ctx_required_notice_with_control_or_consent_title_is_consent(title):
    views, _ = run([[[("□", 40.0), (title, 80.0)], *NOTICE_BODY]])
    assert views[0].type == "B"
    views, _ = run([[title.replace("안내", "동의 안내"), *NOTICE_BODY]])
    assert views[0].type != "A"


# ---- ctx_third_party_notice ---------------------------------------------------------------------------------

TP_BODY = ["제공받는 자: 주식회사 한빛여행(02-777-1234)", "제공 목적: 항공권 예약 대행", "제공 항목: 여권 영문명, 휴대전화번호",
           "제공받는 자의 보유·이용 기간: 여행 종료일로부터 6개월", "제공을 거부하실 수 있으나 거부 시 예약 대행이 제한됩니다."]


@pytest.mark.parametrize("rows", [
    ["[필수] 여행사 정보 제공 안내", *TP_BODY],                                        # 안내로만 제공(버튼 없음)
    ["[필수] 여행사 정보 제공 동의", *TP_BODY, [("신청하기", 300.0)]],                   # 처리를 실행하는 버튼만
    ["[필수] 여행사 정보 제공 동의", *TP_BODY, [("취소", 200.0), ("연결", 400.0)]],       # 보기 종료 + 실행 버튼
    ["[필수] 여행사 정보 제공 동의", *TP_BODY, "확인 버튼을 누르시면 제공에 동의한 것으로 봅니다."],  # 필수 + 동의 간주
])
def test_ctx_third_party_without_consent_means_is_deficient_not_violation(rows):
    views, findings = run([rows])
    view = views[0]
    assert view.context["third_party"]
    assert status(findings, "CMN-05-01", view) == "deficient"
    finding = next(f for f in findings if f["rule_id"] == "CMN-05-01" and f["consent_block_id"] == view.id)
    assert any("법적 근거" in question for question in finding["audit_questions"])
    assert status(findings, "CMN-01-02", view) == "not_applicable"  # 제3자 제공 블록에는 CMN-01-02 전체를 적용하지 않는다(결정 7)
    assert not [f for f in block_findings(findings, view) if f["status"] == "violation"]


# ctx_third_party_popup_dismiss(결정 4): '확인'·닫기처럼 화면만 닫고 처리를 실행하지 않는 버튼만 있는 상세 팝업은 동의 수단이 앞 화면에 있을 수 있다.
@pytest.mark.parametrize("buttons", [
    [[("확인", 300.0)]],
    [[("닫기", 300.0)]],
    [[("×", 600.0)], [("확인", 300.0)]],
    [[("돌아가기", 300.0)]],
])
def test_ctx_third_party_popup_with_dismiss_only_is_needs_review(buttons):
    views, findings = run([["[필수] 여행사 정보 제공 동의", *TP_BODY, *buttons]])
    view = views[0]
    assert status(findings, "CMN-05-01", view) == "needs_review"
    finding = next(f for f in findings if f["rule_id"] == "CMN-05-01" and f["consent_block_id"] == view.id)
    assert any("이전 화면" in question for question in finding["audit_questions"])


# ctx_third_party_no_button(결정 4 보완): 버튼도 간주 문구도 없고 제목이 '…안내'가 아니면 동의 수단이 앞 화면이나 캡처 밖(아래가 잘림)에 있을 수 있다.
@pytest.mark.parametrize("title", ["[필수] 여행사 정보 제공 동의", "제휴 보험사 가입 신청 동의내역", "3. 협력 업체에 대한 개인정보 제공에 관한 사항"])
def test_ctx_third_party_without_buttons_is_needs_review(title):
    views, findings = run([[title, *TP_BODY]])
    view = views[0]
    assert view.context["third_party"]
    assert status(findings, "CMN-05-01", view) == "needs_review"
    finding = next(f for f in findings if f["rule_id"] == "CMN-05-01" and f["consent_block_id"] == view.id)
    assert any("캡처 밖" in question for question in finding["audit_questions"])


@pytest.mark.parametrize("rows", [
    ["[필수] 여행사 정보 제공 안내", *TP_BODY],                         # 제목이 '안내' → 안내로만 처리
    ["제휴 보험사 정보 제공 안내(필수)", *TP_BODY],
    ["제휴 보험사 가입 신청 동의내역", *TP_BODY, [("가입 신청", 300.0)]],   # 동작 버튼
])
def test_ctx_third_party_notice_title_or_action_button_stays_deficient(rows):
    views, findings = run([rows])
    assert status(findings, "CMN-05-01", views[0]) == "deficient"


# 결정 8: 선택(C형) 동의 간주는 제3자 제공이어도 위반, 필수 수집·이용의 간주는 확인필요.
@pytest.mark.parametrize("title", ["[선택] 여행사 정보 제공 동의", "제휴 혜택 정보 제공 동의(선택)", "[선택] 협력사 회원 정보 제공에 대한 동의"])
def test_ctx_optional_third_party_deemed_consent_stays_violation(title):
    views, findings = run([[title, *TP_BODY, "다음 버튼을 누르면 제공에 동의하신 것으로 간주합니다."]])
    assert status(findings, "CMN-05-01", views[0]) == "violation"


def test_ctx_mandatory_collection_deemed_consent_stays_needs_review():
    rows = ["[필수] 강좌 신청 정보 수집·이용 동의", "수집 목적: 수강생 관리", "수집 항목: 이름, 연락처", "보유 기간: 강좌 종료일로부터 6개월",
            "신청하기를 누르시면 위 내용에 동의한 것으로 봅니다."]
    views, findings = run([rows])
    assert status(findings, "CMN-05-01", views[0]) == "needs_review"


# ctx_third_party_cmn0102(결정 7): 제3자 제공 블록에서는 CMN-01-02 전체(비동의 처리 혼재 포함)가 해당없음.
@pytest.mark.parametrize("extra", [
    "※ 주문 기록은 법령에 따라 보관하며 동의 대상이 아닙니다.",
    "본 제공과 별도로 계약의 이행을 위해 필요한 정보는 동의 없이 처리합니다.",
    "위 제공을 거부하실 수 있으나 거부 시 예약 대행이 제한됩니다.",
])
def test_ctx_third_party_block_has_no_cmn0102(extra):
    views, findings = run([[[("□", 40.0), ("[필수] 여행사 정보 제공 동의", 80.0)], *TP_BODY, extra]])
    assert status(findings, "CMN-01-02", views[0]) == "not_applicable"


def test_ctx_collection_block_keeps_cmn0102_mixed_nonconsent():
    rows = [[("□", 40.0), ("[필수] 회원 정보 수집·이용 동의", 80.0)], "수집 목적: 회원 관리", "수집 항목: 이름",
            "※ 본 동의와 별도로 계약의 이행을 위해 필요한 정보는 동의 없이 처리합니다.", "보유 기간: 탈퇴 시까지"]
    views, findings = run([rows])
    assert status(findings, "CMN-01-02", views[0]) == "deficient"


def test_ctx_third_party_notice_with_legal_basis_keeps_notice_without_refusal_rule():
    rows = ["[안내] 세관 자료 제공 안내", "제공받는 자: 관할 세관", "법적 근거: 「관세법」 제30조", "제공 항목: 구매자 성명, 구매 내역",
            "제공을 원하지 않으실 경우 거부하실 수 있습니다."]
    views, findings = run([rows])
    view = views[0]
    assert view.type == "A" and view.context["third_party"]
    assert status(findings, "CMN-01-02", view) == "not_applicable"  # 결정 7


def test_ctx_third_party_proviso_is_not_legal_basis():
    rows = ["[필수] 제휴 항공사 정보 제공 안내", "제공받는 자: 주식회사 푸른항공", "제공 목적: 마일리지 적립", "제공 항목: 회원번호",
            "보유·이용 기간: 연동 해지 시까지(단, 다른 관계 법령에 특별한 규정이 있으면 그 법령에 따라 보관)"]
    views, _ = run([rows])
    assert views[0].type == "B"  # 단서 속 '법령'은 제공의 법적 근거가 아니다 → 동의 문서


# ---- ctx_notice_exempt: 전환 대상 예외는 context 로만 판단 -------------------------------------------------------

CONVERT = [
    ["[필수] 회원 정보 수집·이용 동의", "수집 목적: 회원 가입 의사 확인 및 회원 관리", "수집 항목: 이름, 이메일", "보유 기간: 회원 탈퇴 시까지"],
    ["[필수] 문의 정보 수집·이용 동의", "수집 목적: 상담 접수 및 결과 회신", "수집 항목: 이름, 휴대전화번호", "보유 기간: 회신 완료 후 1년"],
    ["[필수] 증빙 정보 수집·이용 동의", "수집 목적: 관계 법령에 따른 세금계산서 발급", "수집 항목: 사업자등록번호", "보유 기간: 발급일로부터 5년"],
]


@pytest.mark.parametrize("rows", CONVERT)
def test_ctx_notice_exempt_from_context(rows):
    views, findings = run([[[("□", 40.0), (rows[0], 80.0)], *rows[1:]]])
    view = views[0]
    assert view.context["notice_kind"] == "convert"
    assert status(findings, "CMN-01-01", view) == "deficient"
    for rule_id in ("CMN-02-02", "CMN-04-01", "B1-02"):
        if any(f["rule_id"] == rule_id and f["consent_block_id"] == view.id for f in findings):
            assert status(findings, rule_id, view) in ("not_applicable", "conforming", "needs_review"), rule_id


def test_ctx_notice_exempt_rules_read_context_only(monkeypatch):
    """예외 판단은 context 한 곳에서만: context 를 '동의'로 바꾸면 전환 대상 블록이어도 거부권 누락을 지적한다."""
    rows = CONVERT[0]
    original = rule_engine.block_context

    def as_consent(view):
        return {**original(view), "notice_kind": "consent"}

    monkeypatch.setattr(rule_engine, "block_context", as_consent)
    views, findings = run([[[("□", 40.0), (rows[0], 80.0)], *rows[1:]]])
    assert status(findings, "CMN-02-02", views[0]) == "deficient"


# ---- ctx_request_vocab (Q5) ---------------------------------------------------------------------------------

@pytest.mark.parametrize("purpose", [
    "VOC 접수 및 처리 결과 회신",
    "고객의 소리 접수 내용 답변",
    "고객의소리(VOC) 처리 결과 안내",
    "매장 VOC 응대",               # 다른 회사 표현 예
    "온라인 고객의 소리 신청 건 처리",  # 다른 회사 표현 예
])
def test_ctx_request_vocab_is_request_response(purpose):
    rows = ["접수 정보 수집·이용 동의", "수집 항목: 이름, 이메일", f"수집 목적: {purpose}", "보유 기간: 수집일로부터 3년"]
    views, findings = run([rows])
    assert views[0].context["notice_kind"] == "convert"
    assert status(findings, "CMN-01-01", views[0]) == "deficient"


@pytest.mark.parametrize("purpose", ["VOC 분석을 통한 서비스 개선", "고객의 소리 데이터 통계 작성"])
def test_ctx_request_vocab_without_response_is_not_request(purpose):
    rows = ["접수 정보 수집·이용 동의", "수집 항목: 이름, 이메일", f"수집 목적: {purpose}", "보유 기간: 수집일로부터 3년"]
    views, _ = run([rows])
    assert views[0].context["notice_kind"] != "convert"


# ---- proviso_not_nonconsent / proviso_retention_ok ----------------------------------------------------------

PROVISO_ROWS = [
    # 줄바꿈으로 잘린 괄호 단서(라벨: 값 형식)
    ["보유·이용 기간: 체험 종료 후 2개월 보관(단, 다른 관계 법령에", "특별한 규정이 있으면 해당 법령에 따라 보관)"],
    # 앞에 붙는 예외 단서
    ["보유 기간: 관계 법령에 따라 보존할 의무가 있는 경우를 제외하고 신청일로부터 2년"],
    # 별표 단서 + '의무 기간 동안'
    ["보유 기간: 참여 종료일로부터 1년 *단, 관련 법률상 보존 의무가 생기면 그 의무 기간 동안"],
]


@pytest.mark.parametrize("retention", PROVISO_ROWS)
def test_proviso_not_nonconsent(retention):
    rows = [[("□", 40.0), ("[필수] 체험 신청 정보 제공 동의", 80.0)], "제공받는 자: 주식회사 새봄화장품(02-321-4567)", "제공 목적: 체험 제품 발송",
            "제공 항목: 이름, 주소", *retention, "동의를 거부할 권리가 있으며, 거부 시 체험 신청이 제한됩니다."]
    views, findings = run([rows])
    view = views[0]
    assert status(findings, "CMN-01-02", view) != "deficient"
    assert "legal_basis" not in view.slots
    assert compact_of(view.slots["retention_period"]["value"]).endswith(compact_of(retention[-1])[-6:])


def test_proviso_split_label_not_taken_by_legal_basis():
    """보유기간 라벨이 OCR로 갈라져 단서 줄이 홀로 남아도 비동의 처리·법적 근거로 읽지 않는다."""
    rows = [[("□", 40.0), ("[필수] 체험 신청 정보 제공 동의", 80.0)], "제공받는 자: 주식회사 새봄화장품(02-321-4567)", "제공 목적: 체험 제품 발송",
            "제공 항목: 이름, 주소", "보", "관 기간: 체험 종료 후 2개월(단, 다른 관계법령에 특별한", "규정이 있을 경우 해당 법령에 따라 보관)"]
    views, findings = run([rows])
    assert status(findings, "CMN-01-02", views[0]) != "deficient"
    assert "legal_basis" not in views[0].slots


def test_proviso_real_nonconsent_still_flagged():
    rows = [[("□", 40.0), ("[필수] 회원 정보 수집·이용 동의", 80.0)], "수집 목적: 회원 관리", "수집 항목: 이름, 연락처", "보유 기간: 탈퇴 시까지",
            "※ 주문 기록은 법령에 따라 수집하며 동의 대상이 아닙니다."]
    views, findings = run([rows])
    assert status(findings, "CMN-01-02", views[0]) == "deficient"


@pytest.mark.parametrize("retention", PROVISO_ROWS)
def test_proviso_retention_ok(retention):
    rows = [[("□", 40.0), ("[선택] 체험 후기 정보 수집·이용 동의", 80.0)], "수집 목적: 체험 후기 이벤트 경품 발송", "수집 항목: 이름, 주소", *retention,
            "동의를 거부할 권리가 있으며, 거부해도 체험 신청은 가능합니다."]
    views, findings = run([rows])
    assert status(findings, "CMN-03-01", views[0]) == "conforming"


def test_proviso_retention_ok_in_table_cell():
    rows = [[("□", 40.0), ("[필수] 출입 정보 수집·이용 동의", 80.0)],
            table_row(["항목", "목적", "보유·이용 기간"]),
            table_row(["성명", "출입 관리", "퇴사일로부터 6개월"]),
            [("*단, 관련 법령상 보존 의무가 있으면", 480.0)],
            [("그 의무 기간 동안", 480.0)]]
    views, findings = run([rows])
    assert status(findings, "CMN-03-01", views[0]) == "conforming"


def test_proviso_only_law_reference_still_deficient():
    rows = [[("□", 40.0), ("[선택] 체험 후기 정보 수집·이용 동의", 80.0)], "수집 목적: 체험 후기 이벤트 경품 발송", "수집 항목: 이름, 주소",
            "보유 기간: 관련 법령에 따라 보관", "동의를 거부할 권리가 있으며, 거부해도 체험 신청은 가능합니다."]
    views, findings = run([rows])
    assert status(findings, "CMN-03-01", views[0]) == "deficient"


def compact_of(text: str) -> str:
    from app.services.textnorm import compact

    return compact(text)


# ---- masked_rrn (결정 6) ------------------------------------------------------------------------------------

MASKED_ITEMS = [
    ["수집 항목: 이름, 휴대전화번호, 건강보험료 납부확인서(주민등록번호 뒤 7자리 가림)"],
    ["수집 항목: 이름, 휴대전화번호, 건강보험증 사본(주민번호 뒷자리 비공개)"],
    ["수집 항목: 이름, 휴대전화번호, 건강보험 자격 증명서(발급일, 주민등록번호", "뒷자리 *** 처리)"],   # 칸 안 줄바꿈
]


def _collection(items):
    return [[("□", 40.0), ("[필수] 입사 서류 정보 수집·이용 동의", 80.0)], "수집 목적: 입사 서류 확인", *items, "보유 기간: 입사일로부터 1년",
            "동의를 거부할 권리가 있으며, 거부 시 입사 절차 진행이 어렵습니다."]


@pytest.mark.parametrize("items", MASKED_ITEMS)
def test_masked_rrn_certificate_is_not_unique_id_in_cmn0503(items):
    views, findings = run([_collection(items)])
    assert status(findings, "CMN-05-03", views[0]) == "conforming"


def test_masked_rrn_certificate_in_table_cell_with_interleaved_columns():
    """표 칸 안 줄바꿈 사이에 옆 칸 값이 끼어 읽히는 표(줄 순서 ≠ 칸 순서)에서도 칸 값(슬롯) 순서로 항목 범위를 본다."""
    rows = [[("□", 40.0), ("[필수] 입사 서류 정보 수집·이용 동의", 80.0)],
            table_row(["수집 항목", "수집 목적", "보유 기간"]),
            table_row(["이름, 건강보험증 사본(이름,", "자격 확인", "입사일로부터 1년"]),
            table_row(["주민번호 뒷자리", "및 제출 서류 원본 대조"]),
            [("가림)", 80.0)]]
    views, findings = run([rows])
    assert status(findings, "CMN-05-03", views[0]) == "conforming"


@pytest.mark.parametrize("items", [
    ["수집 항목: 이름, 휴대전화번호, 건강보험증 사본(주민등록번호 포함)"],   # 가리지 않음
    ["수집 항목: 이름, 주민등록번호, 건강검진 결과"],
])
def test_unmasked_rrn_or_health_item_still_flagged_in_cmn0503(items):
    views, findings = run([_collection(items)])
    assert status(findings, "CMN-05-03", views[0]) == "deficient"


@pytest.mark.parametrize("items", MASKED_ITEMS)
def test_masked_rrn_certificate_is_not_identifier_emphasis_exception(items):
    rows = [[("□", 40.0), ("[필수] 회원 정보 수집·이용 동의", 80.0)], "수집 목적: 관계 법령에 따른 보험 자격 확인", *items, "보유 기간: 회원 탈퇴 시까지"]
    views, findings = run([rows])
    assert views[0].context["notice_kind"] == "convert" and not views[0].context["identifier_items"]
    assert status(findings, "CMN-04-01", views[0]) != "deficient"


def test_unmasked_rrn_keeps_identifier_emphasis_exception():
    rows = [[("□", 40.0), ("[필수] 회원 정보 수집·이용 동의", 80.0)], "수집 목적: 관계 법령에 따른 보험 자격 확인", "수집 항목: 이름, 주민등록번호", "보유 기간: 회원 탈퇴 시까지"]
    views, findings = run([rows])
    assert views[0].context["identifier_items"]


# ---- recipient_subject_affiliation(2026-11-22 정보주체 선택형 수령자 기준의 범위) -------------------------------------
# 원리: 수령자가 정보주체 자신의 소속·근무처 관계로 정해지면('신청자가 소속된 회사', '회원이 근무하는 협력사') 정보주체 쪽에서 정해지는 수령자다.
# 유형과 결정 기준만 적어도 C3-02 양호이고 '등'이 붙으면 확인필요. 표 머리글과 값이 다른 블록으로 갈렸다가 합쳐져도 같다(구조 개선 2단계 병합 뒤 회귀).
AFFILIATED = ["신청자가 소속된 회사", "회원이 근무하는 협력사", "본인이 속한 입점 업체"]


def _tp_table(recipient: str, split: bool):
    header = [[("□", 40.0), ("[선택] 근무 정보 제공 동의", 80.0)], table_row(["제공받는 자", "제공 항목", "제공 목적", "보유·이용 기간"])]
    values = [table_row([recipient, "성명", "출입 확인", "퇴근 처리 완료 시까지"])]
    refusal = ["동의를 거부할 권리가 있으며, 거부해도 근무 신청은 가능합니다."]
    return [header, values + refusal] if split else [header + values + refusal]


@pytest.mark.parametrize("recipient", AFFILIATED)
@pytest.mark.parametrize("split", [False, True])
def test_recipient_subject_affiliation_is_conforming(recipient, split):
    views, findings = run(_tp_table(recipient, split))
    unit = views[0]
    assert unit.slots["recipient"]["value"].replace(" ", "") == recipient.replace(" ", "")
    assert status(findings, "C3-02", unit) == "conforming"


@pytest.mark.parametrize("recipient, expected", [
    ("신청자가 소속된 회사 등", "needs_review"),   # '등'이 붙으면 범위가 넓어질 수 있음
    ("협력사", "deficient"),                     # 유형만(회사가 정하는 불특정 집단)
    ("주식회사 가온상사", "needs_review"),         # 특정됐지만 연락처 없음
])
def test_recipient_not_affiliation_keeps_status(recipient, expected):
    views, findings = run(_tp_table(recipient, False))
    assert status(findings, "C3-02", views[0]) == expected


# ---- ctx_notice_consent_means: 안내문 전환 대상은 동의 수단(CMN-05-01·05-02)을 점검하지 않는다 -----------------------
# 원리(2026-11-23 기준, 2026-11-24 사용자 결정 2): 동의를 받지 않아야 하는 블록(안내문 전환 대상, CMN-01-01 미흡)에서는 동의 수단의 유무·
# 사전 선택을 보지 않는다 — 거부권·강조 예외와 같은 원리. 해당없음 + notice_bound.consent_means_skipped 사유. 변형: 컨트롤 위치(제목 옆·맨 아래),
# 체크 상태(선택됨·선택 안 됨), 컨트롤 없음, 라벨 열 표 구조, 목적 유형(계약 이행·요청 응대·법령상 의무).

CONSENT_MEANS_SKIPPED = "안내문 전환 대상이라 동의 수단을 점검하지 않음. 동의를 유지한다면 명시적 동의 수단 필요"

NOTICE_MEANS_VARIANTS = {
    # 제목 옆 체크된 칸 + 계약 이행(배송)
    "checked_title": [[("▣", 40.0), ("[필수] 배송 정보 수집·이용 동의", 80.0)], "수집 목적: 주문 처리 및 배송 안내",
                      "수집 항목: 수령인 이름, 배송지 주소, 연락처", "보유 기간: 배송 완료일로부터 3개월"],
    # 맨 아래 동의 문장 옆 빈 칸 + 요청 응대(수리 접수·회신)
    "bottom_control": ["[필수] 수리 접수 정보 수집·이용 동의", "수집 목적: A/S 신청 접수 및 처리 결과 회신", "수집 항목: 이름, 휴대전화번호, 제품 일련번호",
                       "보유 기간: 회신 완료일로부터 6개월", [("□", 40.0), ("위 내용에 동의합니다.", 80.0)]],
    # 컨트롤 없음 + 법령상 의무(세금계산서)
    "no_control": ["[필수] 거래 증빙 정보 수집·이용 동의", "수집 목적: 관계 법령에 따른 세금계산서 발급", "수집 항목: 상호, 사업자등록번호",
                   "보유 기간: 발급일로부터 5년"],
    # 라벨 열 표 구조 + 체크된 칸 + 계약 이행(예약 이행)
    "label_table": [[("▣", 40.0), ("[필수] 예약 정보 수집·이용 동의", 80.0)], [("수집 목적", 80.0), ("숙박 계약 이행(객실 예약 확인)", 320.0)],
                    [("수집 항목", 80.0), ("투숙객 이름, 연락처", 320.0)], [("보유 기간", 80.0), ("퇴실일로부터 1년", 320.0)]],
}


@pytest.mark.parametrize("name", sorted(NOTICE_MEANS_VARIANTS))
def test_ctx_notice_consent_means_not_checked(name):
    views, findings = run([NOTICE_MEANS_VARIANTS[name]])
    view = views[0]
    assert view.context["notice_kind"] == "convert", name
    assert status(findings, "CMN-01-01", view) == "deficient"
    for rule_id in ("CMN-05-01", "CMN-05-02"):
        rows = [f for f in findings if f["rule_id"] == rule_id and f["consent_block_id"] == view.id]
        if rule_id == "CMN-05-02" and not view.controls:
            assert not rows  # 컨트롤이 없으면 원래 적용 대상이 아니다(requires_control)
            continue
        assert [f["status"] for f in rows] == ["not_applicable"], (name, rule_id, rows)
        assert CONSENT_MEANS_SKIPPED in rows[0]["reason"], rows[0]["reason"]


@pytest.mark.parametrize("rows", [
    [[("▣", 40.0), ("[선택] 맞춤 혜택 안내를 위한 정보 수집·이용 동의", 80.0)], "수집 목적: 구매 성향 분석 및 맞춤 상품 추천", "수집 항목: 구매 이력",
     "보유 기간: 동의 철회 시까지", "동의를 거부할 권리가 있으며 거부 시 맞춤 추천을 받을 수 없습니다."],
    [[("▣", 40.0), ("[선택] 설문 참여 정보 수집·이용 동의", 80.0)], "수집 목적: 고객 만족도 설문 및 통계 분석", "수집 항목: 연령대, 성별",
     "보유 기간: 설문 종료일로부터 6개월", "동의를 거부할 권리가 있으며 거부해도 서비스 이용에 제한이 없습니다."],
])
def test_ctx_notice_consent_means_consent_block_still_checked(rows):
    """반례: 동의를 받아야 하는 블록(선택 동의)은 그대로 동의 수단을 점검한다(사전 선택 의심 → 확인필요)."""
    views, findings = run([rows])
    view = views[0]
    assert view.context["notice_kind"] == "consent"
    assert status(findings, "CMN-05-02", view) == "needs_review"
    assert CONSENT_MEANS_SKIPPED not in " ".join(f["reason"] for f in block_findings(findings, view))


# ctx_notice_consent_means 예외(2026-11-24 사용자 결정): 민감정보·고유식별정보·주민등록번호 항목이 있는 전환 대상 블록은 동의 수단을 계속 점검한다
# (법령상 근거가 없으면 별도 동의를 유지해야 하므로 — 강조 예외와 같은 이유). 체크된 칸 → CMN-05-02 사전 선택 의심(확인필요).
@pytest.mark.parametrize("rows", [
    [[("▣", 40.0), ("[필수] 출국 수속 정보 수집·이용 동의", 80.0)], "수집 목적: 관계 법령에 따른 탑승객 신원 확인", "수집 항목: 이름, 여권번호, 여권 만료일",
     "보유 기간: 탑승일로부터 1년"],
    [[("▣", 40.0), ("[필수] 차량 대여 정보 수집·이용 동의", 80.0)], "수집 목적: 차량 대여 계약 이행 및 관계 법령에 따른 운전 자격 확인", "수집 항목: 이름, 운전면허번호",
     "보유 기간: 반납일로부터 6개월"],
    [[("▣", 40.0), ("[필수] 진료 예약 정보 수집·이용 동의", 80.0)], "수집 목적: 관계 법령에 따른 진료 기록 작성 및 보존", "수집 항목: 이름, 연락처, 건강정보(복용 약물)",
     "보유 기간: 진료일로부터 1년"],
])
def test_ctx_notice_consent_means_identifier_items_still_checked(rows):
    views, findings = run([rows])
    view = views[0]
    assert view.context["notice_kind"] == "convert" and view.context["identifier_items"]
    assert not view.context["consent_means_exempt"]
    assert status(findings, "CMN-05-02", view) == "needs_review"
    assert CONSENT_MEANS_SKIPPED not in " ".join(f["reason"] for f in block_findings(findings, view))


# ctx_notice_consent_means: 전환 대상 블록의 동의 간주(배치 1 '필수 + 간주 → 확인필요')와 최초 진입 체크(CMN-05-02 표 '위반')도 해당없음이다.
def test_ctx_notice_consent_means_deemed_consent_not_checked():
    views, findings = run([["[필수] 쿠폰 발송 정보 수집·이용 동의", "수집 목적: 주문 처리 및 배송 안내", "수집 항목: 이름, 휴대전화번호",
                            "보유 기간: 배송 완료일로부터 3개월", "신청하기 버튼을 누르시면 위 내용에 동의하는 것으로 봅니다."]])
    view = views[0]
    assert view.context["notice_kind"] == "convert"
    rows = [f for f in findings if f["rule_id"] == "CMN-05-01" and f["consent_block_id"] == view.id]
    assert [f["status"] for f in rows] == ["not_applicable"] and CONSENT_MEANS_SKIPPED in rows[0]["reason"]


def test_ctx_notice_consent_means_initial_checked_not_violation():
    rows = NOTICE_MEANS_VARIANTS["checked_title"]
    regions, defs, height = screen([rows])
    views, _, findings = pipeline.assess(regions, defs, [], {"document_type": "auto"}, height, {0: "initial"})
    view = views[0]
    assert view.context["notice_kind"] == "convert"
    assert status(findings, "CMN-05-02", view) == "not_applicable"
    # 반례: 같은 체크·최초 진입이어도 동의 블록(고객 만족도 조사)이면 위반
    consent_rows = [rows[0], "수집 목적: 고객 만족도 조사", *rows[2:]]
    regions, defs, height = screen([consent_rows])
    views, _, findings = pipeline.assess(regions, defs, [], {"document_type": "auto"}, height, {0: "initial"})
    assert views[0].context["notice_kind"] == "consent" and status(findings, "CMN-05-02", views[0]) == "violation"
