"""실제 서비스 화면 캡처 회귀 테스트. 실제 OCR 모델(backend/models)이 필요하다."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import config, main
from app.services import ocr_provider

REAL = Path(__file__).resolve().parent / "fixtures" / "real"
VERSIONS = {"rule_version": config.RULE_VERSION, "pattern_version": config.PATTERN_VERSION, "threshold_version": config.THRESHOLD_VERSION}
pytestmark = pytest.mark.ocr


@pytest.fixture(scope="module")
def client():
    ocr_provider.set_provider(None)
    with TestClient(main.app, base_url="http://127.0.0.1", raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def analysed(client):
    cache: dict[str, dict] = {}

    def run(name: str) -> dict:
        if name not in cache:
            project_id = client.post("/api/v1/projects", json={"name": name, "service_name": "real", "document_type": "auto"}).json()["id"]
            upload = client.post(f"/api/v1/projects/{project_id}/assets", files={"file": (name, (REAL / name).read_bytes(), "image/png")}, data={"sort_order": "0"})
            assert upload.status_code == 201, upload.text
            analysis_id = client.post(f"/api/v1/projects/{project_id}/analyses", json=VERSIONS).json()["id"]
            base = f"/api/v1/analyses/{analysis_id}"
            analysis = client.get(base).json()
            assert analysis["status"] in ("needs_review", "completed"), analysis
            blocks = client.get(f"{base}/consent-blocks").json()
            cache[name] = {
                "analysis": analysis,
                "blocks": blocks,
                "regions": {r["id"]: r for r in client.get(f"{base}/regions", params={"limit": 500}).json()["data"]},
                "slots": [{s["slot_type"]: s["value"] for s in client.get(f"{base}/slots").json() if s["consent_block_id"] == block["id"]} for block in blocks],
                "findings": client.get(f"{base}/findings", params={"limit": 500}).json()["data"],
            }
        return cache[name]

    return run


def statuses(result, rule_id):
    order = {block["id"]: block["order_index"] for block in result["blocks"]}
    return {order.get(f["consent_block_id"]): f["status"] for f in result["findings"] if f["rule_id"] == rule_id}


def squeeze(text: str) -> str:
    return text.replace(" ", "")


def test_list_screen(analysed):
    result = analysed("list_screen.png")
    blocks = result["blocks"]
    assert [(b["block_type"], b["case_ids"]) for b in blocks] == [("A", ["A-1"]), ("B", []), ("C", ["C-5"]), ("C", ["C-5"])]
    assert blocks[1]["document_type"].startswith("이용약관")  # 개인정보 동의가 아니므로 규칙 평가 제외
    checked = [[result["regions"][i]["visual_features"]["checked"] for i in b["checkbox_region_ids"]] for b in blocks]
    assert checked == [[], [False], [False], [False]]
    assert all(result["regions"][i]["visual_features"]["control_type"] == "round" for b in blocks for i in b["checkbox_region_ids"])
    assert statuses(result, "CMN-05-02") == {2: "conforming", 3: "conforming"}
    assert statuses(result, "C5-02") == {2: "deficient", 3: "deficient"}  # '마케팅 수신 동의': 광고성 정보임이 명칭에 없음
    # 상세가 '>' 뒤 화면에 있는 목록 항목: 고지사항 누락은 미흡이 아니라 확인필요
    assert set(statuses(result, "CMN-02-02").values()) == {"needs_review"} and statuses(result, "A1-02") == {0: "needs_review"}
    assert "deficient" not in statuses(result, "C5-04").values()  # 야간 수신 동의가 별도 항목으로 있다
    assert not [f for f in result["findings"] if f["consent_block_id"] == blocks[1]["id"]]


def test_notice_modal_with_wrapped_header_table(analysed):
    result = analysed("notice_modal_table.png")
    assert [(b["block_type"], b["case_ids"]) for b in result["blocks"]] == [("A", ["A-1"])]  # '만 14세 미만 아동 여부 확인'은 아동 Case 가 아니다
    slots = {key: squeeze(value) for key, value in result["slots"][0].items()}
    assert slots["purpose"].startswith("이용자식별및본인여부확인") and "민원업무처리" in slots["purpose"]
    assert slots["items"].startswith("회원아이디,비밀번호,한글이름") and "이메일" in slots["items"] and "회원탈퇴" not in slots["items"]
    assert slots["retention_period"].startswith("회원탈퇴/제명시(5일이내삭제)") and "아이디" not in slots["retention_period"]
    underlined = [r for r in result["regions"].values() if r["visual_features"].get("has_underline")]
    assert len(underlined) >= 8 and all(r["bbox"][0] > 400 for r in underlined)  # 밑줄은 보유기간 열에만 있다
    assert statuses(result, "CMN-01-02") == {0: "deficient"}  # 안내 문서인데 "동의를 해주셔야 서비스를 이용"
    # 법적 근거 미표시: 2026-12-06 외부 감사 S3-08(사용자 결정) — 법 제22조제3항은 처리방침(제30조제2항) 공개로도 이행 가능해 미흡 → 확인필요 + 질의
    assert statuses(result, "A1-02") == {0: "needs_review"}
    assert statuses(result, "CMN-04-01") == {None: "not_applicable"}


def test_unique_id_consent_with_label_column(analysed):
    result = analysed("unique_id_consent.png")
    assert [(b["block_type"], b["type_source"], b["case_ids"]) for b in result["blocks"]] == [("B", "inferred", ["B-1"])]
    slots = {key: squeeze(value) for key, value in result["slots"][0].items()}
    assert slots["purpose"].startswith("이용자식별및본인여부확인") and slots["purpose"].endswith("무준수")  # 두 줄 값
    assert slots["items"] == "여권번호" and slots["retention_period"].startswith("회원탈퇴/제명시") and "refusal_right" in slots
    assert statuses(result, "CMN-04-01") == {0: "conforming"} and statuses(result, "B1-02") == {0: "conforming"}
    assert statuses(result, "B1-01") == {0: "needs_review"}
    by_rule = {f["rule_id"]: f for f in result["findings"] if f["consent_block_id"]}
    # 검수 의견 ①: 계약 이행과 법령상 의무에 따른 처리인데 동의문 형태 → '안내'로 변경, 거부권 문구 삭제
    basis = by_rule["CMN-01-01"]
    assert basis["status"] == "deficient" and "계약 이행과 법령상 의무" in basis["reason"] and "'안내'로 바꾸고" in basis["reason"] and "동의 거부권 문구는 삭제" in basis["reason"]
    # 검수 의견 ②: 보유기간이 명확하지 않음("관계 법령에 따른 보존기간")
    assert by_rule["CMN-03-01"]["status"] == "deficient" and "보존기간" in squeeze(by_rule["CMN-03-01"]["evidence"][-1]["quote"])
    # 검수 의견 ③: '회원 서비스 이용 불가'와 '가입 이후·구매 시에도 입력 가능'이 상충
    assert by_rule["CMN-02-02"]["status"] == "deficient" and "상충" in by_rule["CMN-02-02"]["reason"]
    assert {f["rule_id"] for f in result["findings"] if f["status"] in ("violation", "deficient")} == {"CMN-01-01", "CMN-02-02", "CMN-03-01"}


def test_general_consent_without_checkbox(analysed):
    result = analysed("general_consent.png")
    assert [(b["block_type"], b["case_ids"]) for b in result["blocks"]] == [("B", ["A-1"])]
    slots = {key: squeeze(value) for key, value in result["slots"][0].items()}
    assert slots["items"] == "국적,영문이름,여권만료일" and slots["purpose"].startswith("물품구매계약이행") and "5일이내삭제" in slots["retention_period"]
    # 검수 의견: 목적이 계약 이행이므로 수집·이용 동의가 아니라 안내문 형태로 제공해야 한다.
    basis = next(f for f in result["findings"] if f["rule_id"] == "CMN-01-01")
    assert basis["status"] == "deficient" and "계약 이행" in basis["reason"] and "안내문" in basis["reason"]
    assert "물품구매계약" in squeeze(" ".join(item["quote"] for item in basis["evidence"]))
    # 2026-11-19 사용자 결정: 안내문 전환 대상이라 강조를 점검하지 않는다(항목에 민감·고유식별정보 없음) → 해당없음 + 사유.
    # 보관기간은 파란 굵은 밑줄로 강조돼 있어 사유는 "동의를 유지해도 … 충족"(2026-11-27 실사용 점검 의견 3, 이미지 확인).
    emphasis = next(f for f in result["findings"] if f["rule_id"] == "CMN-04-01")
    assert statuses(result, "CMN-04-01") == {0: "not_applicable"} and emphasis["reason"] == config.patterns()["notice_bound"]["emphasis_skipped_met"].format(labels="보유 및 이용 기간")
    assert statuses(result, "A1-02") == {None: "not_applicable"}
    assert {f["rule_id"] for f in result["findings"] if f["status"] in ("violation", "deficient")} == {"CMN-01-01", "CMN-03-01"}  # 보유기간 '법령에 따른 보존기간'도 불명확


def test_paper_form_with_four_tables(analysed):
    result = analysed("paper_form.png")
    blocks = result["blocks"]
    assert [b["case_ids"] for b in blocks] == [["A-1"], ["A-3", "B-1"], ["B-2"], ["A-3", "B-1", "B-2", "B-4"]]
    assert all(b["block_type"] == "B" for b in blocks)
    slots = [{key: squeeze(value) for key, value in block.items()} for block in result["slots"]]
    assert slots[0]["purpose"].startswith("자진신고상품취소관련보관") and slots[0]["items"].endswith("계좌번호") and slots[0]["retention_period"] == "2년"
    assert slots[1]["items"].endswith("여권번호,주민등록번호")
    assert slots[2]["recipient"] == "관세청" and slots[2]["provision_purpose"].startswith("환급처리") and slots[2]["items"].endswith("계좌번호")
    assert slots[3]["recipient"] == "관세청" and slots[3]["items"] == "여권번호,주민등록번호"
    assert statuses(result, "A3-02") == {1: "violation", 3: "violation"}  # 주민등록번호를 동의로 수집·제공
    assert "deficient" not in statuses(result, "CMN-02-02").values()  # 하단 공통 거부권 문구가 네 동의 모두에 적용된다
    assert "deficient" not in statuses(result, "CMN-05-03").values()
    # 검수 의견 ①: 법령상 의무 이행(자료제출 요구 포함)이 목적이면 동의가 아니라 안내문으로 제공해야 한다.
    assert statuses(result, "CMN-01-01") == {0: "deficient", 1: "deficient", 2: "deficient", 3: "deficient"}
    # 검수 의견 ②: 제3자 제공의 보유기간은 '제공받는 자의 보유·이용 기간'으로 표시해야 한다.
    by_block = {(f["rule_id"], next(b["order_index"] for b in blocks if b["id"] == f["consent_block_id"])): f for f in result["findings"] if f["consent_block_id"]}
    for index in (2, 3):
        assert by_block[("B2-01", index)]["status"] == "deficient" and "제공받는 자의 보유·이용 기간" in by_block[("B2-01", index)]["reason"]
    # 검수 의견 ③: 둘째 표의 수집 목적은 강조 대상이 아닌데 강조돼 있다.
    assert "강조 대상이 아닌 내용이 강조 표시되어 있습니다: 수집·이용 목적" in by_block[("CMN-04-01", 1)]["reason"]
    # 둘째 표의 '2년'(글자 높이 약 9px)은 밑줄이 글자와 붙어 계측할 수 없지만, 2026-11-19 사용자 결정으로 안내문 전환 대상 블록에서는
    # 일반 항목(보유기간)의 강조를 점검하지 않는다(종전 '판정할 수 없습니다: 보유 및 이용 기간' 확인필요는 해당없음으로 바뀜).
    # 여권번호·주민등록번호 항목은 예외로 점검하며 강조돼 있다.
    notice = config.patterns()["notice_bound"]
    second = by_block[("CMN-04-01", 1)]
    assert "강조(크기·색·굵기·밑줄)되어 있지 않습니다" not in second["reason"] and "판정할 수 없습니다" not in second["reason"] and notice["identifier_emphasis_ok"] in second["reason"]
    assert by_block[("B1-02", 1)]["status"] == "conforming" and by_block[("B1-02", 1)]["reason"] == notice["skipped_slots"]["refusal_right"] + " " + notice["identifier_emphasis_ok"]
    # 검수 의견 ④: 넷째 표의 여권번호·주민등록번호 항목이 강조돼 있지 않다(관세청·제공 목적·기간은 강조돼 있다).
    fourth = by_block[("CMN-04-01", 3)]
    # 기대 문구 변경(2026-12-07 사용자 결정, 외부 감사 S3-16): 같은 강조 누락을 B1-02 도 지적한다는 메모가 사유 끝에 붙는다(판정 그대로)
    dup_memo = " 같은 강조 누락을 이 블록의 Case 규칙 B1-02도 지적합니다(판정은 그대로 두며 판정표·건수에서는 두 행으로 셉니다)."
    assert fourth["status"] == "deficient" and fourth["reason"].endswith("민감정보·고유식별정보 항목 (근거: 시행령 제17조제3항제2호, 주민등록번호는 검수 기준)" + dup_memo)
    # 2026-11-19 사용자 결정: 안내문 전환 대상 블록이어도 민감·고유식별·주민번호 항목의 강조 누락은 사유를 바꿔 계속 미흡이다.
    assert fourth["reason"] == notice["identifier_emphasis"].format(labels="민감정보·고유식별정보 항목") + dup_memo
    assert "여권번호,주민등록번호" in squeeze(" ".join(item["quote"] for item in fourth["evidence"]))
    # 첫째·셋째 표(민감·고유식별 항목 없음)는 안내문 전환 대상이라 강조를 점검하지 않는다 → 해당없음 + 사유(종전 적합, 2026-11-19 사용자 결정).
    # 첫째 표 '2년', 셋째 표 관세청·제공 목적·'2년'은 굵은 밑줄로 강조돼 있어 사유는 "동의를 유지해도 … 충족"(2026-11-27 의견 3, 이미지 확인).
    met = {0: "보유 및 이용 기간", 2: "보유 및 이용 기간, 제공받는 자, 제공받는 자의 이용 목적"}
    for index in (0, 2):
        assert by_block[("CMN-04-01", index)]["status"] == "not_applicable" and by_block[("CMN-04-01", index)]["reason"] == notice["emphasis_skipped_met"].format(labels=met[index])
    # 검수 기준: 표의 보유기간 '2년'은 기산점이 없어 미흡. 하단 '수집일로부터 2년간 보유 후 파기' 문구는 표의 기간을 대신하지 않는다.
    assert statuses(result, "CMN-03-01") == {0: "deficient", 1: "deficient", 2: "deficient", 3: "deficient"}
    assert all("기산점이 없어" in f["reason"] for f in result["findings"] if f["rule_id"] == "CMN-03-01")
