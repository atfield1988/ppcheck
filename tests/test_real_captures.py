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
    with TestClient(main.app, raise_server_exceptions=False) as test_client:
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
    assert statuses(result, "A1-02") == {0: "deficient"}  # 법적 근거 미표시
    assert statuses(result, "CMN-04-01") == {None: "not_applicable"}


def test_unique_id_consent_with_label_column(analysed):
    result = analysed("unique_id_consent.png")
    assert [(b["block_type"], b["type_source"], b["case_ids"]) for b in result["blocks"]] == [("B", "inferred", ["B-1"])]
    slots = {key: squeeze(value) for key, value in result["slots"][0].items()}
    assert slots["purpose"].startswith("이용자식별및본인여부확인") and slots["purpose"].endswith("무준수")  # 두 줄 값
    assert slots["items"] == "여권번호" and slots["retention_period"].startswith("회원탈퇴/제명시") and "refusal_right" in slots
    assert statuses(result, "CMN-04-01") == {0: "conforming"} and statuses(result, "B1-02") == {0: "conforming"}
    assert statuses(result, "B1-01") == {0: "needs_review"}
    assert not [f for f in result["findings"] if f["status"] in ("violation", "deficient")]


def test_general_consent_without_checkbox(analysed):
    result = analysed("general_consent.png")
    assert [(b["block_type"], b["case_ids"]) for b in result["blocks"]] == [("B", ["A-1"])]
    slots = {key: squeeze(value) for key, value in result["slots"][0].items()}
    assert slots["items"] == "국적,영문이름,여권만료일" and slots["purpose"].startswith("물품구매계약이행") and "5일이내삭제" in slots["retention_period"]
    assert statuses(result, "CMN-01-01") == {0: "needs_review"}  # 일반 개인정보를 사실상 필수 동의로 받음
    assert statuses(result, "CMN-04-01") == {0: "conforming"} and statuses(result, "A1-02") == {None: "not_applicable"}
    assert not [f for f in result["findings"] if f["status"] in ("violation", "deficient")]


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
    assert statuses(result, "B2-01")[2] == "conforming"
    assert statuses(result, "CMN-04-01")[3] == "deficient" and statuses(result, "CMN-04-01")[2] == "conforming"  # 넷째 표의 고유식별정보 항목만 강조가 없다
