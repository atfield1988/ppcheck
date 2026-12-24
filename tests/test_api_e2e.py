from __future__ import annotations

import hashlib
import io

import pytest
import yaml
from fastapi.testclient import TestClient
from PIL import Image

from app import config, main
from app.services import ocr_provider, pipeline
from app.services.ocr_provider import FakeOcrProvider, OcrLine
from screens import Screen, standard_screen

VERSIONS = {"rule_version": config.RULE_VERSION, "pattern_version": config.PATTERN_VERSION, "threshold_version": config.THRESHOLD_VERSION}
SATISFACTION = "고객 만족도 조사"  # 동의 블록(안내문 전환 대상 아님): 동의 수단 점검을 보는 테스트용(2026-11-24 사용자 결정)
PROJECT = {"name": "커머스 회원가입", "service_name": "shop", "document_type": "auto"}
MISSING = "00000000-0000-0000-0000-000000000000"


class ScreenOcr(FakeOcrProvider):
    """업로드된 이미지 픽셀이 등록된 합성 화면과 같으면 그 화면의 행을 돌려준다."""

    def __init__(self) -> None:
        self.known: dict[str, list[OcrLine]] = {}
        super().__init__(lambda image: self.known[hashlib.sha256(image.tobytes()).hexdigest()])

    def register(self, screen: Screen, confidence: float = 0.99) -> bytes:
        self.known[hashlib.sha256(screen.array().tobytes()).hexdigest()] = [OcrLine(text, bbox, confidence) for text, bbox in screen.lines]
        return screen.png()


@pytest.fixture()
def ocr():
    provider = ScreenOcr()
    ocr_provider.set_provider(provider)
    yield provider
    ocr_provider.set_provider(None)


@pytest.fixture()
def client(ocr):
    with TestClient(main.app, base_url="http://127.0.0.1", raise_server_exceptions=False) as test_client:
        yield test_client


def upload(client, project_id, data: bytes, order: int = 0, name: str = "capture.png", mime: str = "image/png", capture_state: str | None = None):
    form = {"sort_order": str(order), **({"capture_state": capture_state} if capture_state is not None else {})}
    return client.post(f"/api/v1/projects/{project_id}/assets", files={"file": (name, data, mime)}, data=form)


def analyse(client, ocr, screens, project=PROJECT, **options):
    project_id = client.post("/api/v1/projects", json=project).json()["id"]
    for order, screen in enumerate(screens):
        assert upload(client, project_id, ocr.register(screen), order).status_code == 201
    response = client.post(f"/api/v1/projects/{project_id}/analyses", json={**VERSIONS, **options})
    assert response.status_code == 202, response.text
    assert response.json()["status"] == "queued"
    analysis_id = response.json()["id"]
    analysis = client.get(f"/api/v1/analyses/{analysis_id}").json()  # TestClient 는 응답 뒤 백그라운드 작업을 끝낸다
    assert analysis["status"] in ("needs_review", "completed"), analysis
    return project_id, analysis_id


def all_pages(client, url, **params):
    items, cursor = [], None
    while True:
        page = client.get(url, params={**params, "limit": 100, **({"cursor": cursor} if cursor else {})}).json()
        items.extend(page["data"])
        if not page["pagination"]["has_more"]:
            return items
        cursor = page["pagination"]["next_cursor"]


def status_of(findings, rule_id):
    return [f["status"] for f in findings if f["rule_id"] == rule_id]


def test_full_flow(client, ocr):
    project_id, analysis_id = analyse(client, ocr, [standard_screen(purpose=SATISFACTION)])
    base = f"/api/v1/analyses/{analysis_id}"
    analysis = client.get(base).json()
    assert analysis["status"] == "needs_review" and len(analysis["result_hash"]) == 64 and analysis["ocr_model_version"] == "fake-ocr-1"
    assert sum(analysis["finding_counts"].values()) >= 72

    assets = client.get(f"/api/v1/projects/{project_id}/assets").json()
    assert len(assets) == 1 and client.get(assets[0]["url"]).status_code == 200

    blocks = client.get(f"{base}/consent-blocks").json()
    assert [(b["block_type"], b["primary_case"]) for b in blocks] == [("B", "A-1"), ("C", "C-3")]
    assert all(len(b["checkbox_region_ids"]) == 1 for b in blocks)

    regions = all_pages(client, f"{base}/regions")
    region_by_id = {r["id"]: r for r in regions}
    assert set(blocks[1]["region_ids"]) <= set(region_by_id)
    assert region_by_id[blocks[0]["checkbox_region_ids"][0]]["visual_features"]["checked"] is True
    retention = next(r for r in regions if "회원 탈퇴 시까지" in r["text"])
    assert retention["visual_features"]["is_emphasized"] and retention["consent_block_id"] == blocks[0]["id"]
    page = client.get(f"{base}/regions", params={"limit": 3}).json()
    assert len(page["data"]) == 3 and page["pagination"] == {"next_cursor": "3", "has_more": True}

    slots = client.get(f"{base}/slots").json()
    recipient = next(s for s in slots if s["slot_type"] == "recipient")
    assert recipient["value"] == "제휴사 등" and recipient["consent_block_id"] == blocks[1]["id"] and recipient["source"] == "automatic"

    findings = all_pages(client, f"{base}/findings")
    assert {f["rule_id"] for f in findings} == {r["rule_id"] for r in config.catalog_rules()}
    assert status_of(findings, "C3-02") == ["deficient"]
    # 표시 없는(unknown) 캡처의 체크됨은 사전 선택 의심 → 확인필요(검수자 확정 2026-11-18). 위반은 최초 진입 표시가 있을 때만.
    assert "needs_review" in status_of(findings, "CMN-05-02") and "violation" not in status_of(findings, "CMN-05-02")
    assert assets[0]["capture_state"] == "unknown" and [page["capture_state"] for page in analysis["pages"]] == ["unknown"]
    vague = next(f for f in findings if f["rule_id"] == "C3-02")
    evidence = vague["evidence"][0]
    assert evidence["asset_id"] == assets[0]["id"] and evidence["quote"] == "제공받는 자: 제휴사 등" and region_by_id[evidence["region_id"]]["bbox"] == evidence["bbox"]
    assert vague["consent_block_id"] == blocks[1]["id"] and vague["isms_p_controls"] == ["3.3.1-2"] and vague["status_label"] == "미흡"
    statuses = [f["status"] for f in findings]
    assert statuses == sorted(statuses, key=["violation", "deficient", "needs_review", "conforming", "not_applicable"].index)
    assert all(f["status"] == "deficient" for f in all_pages(client, f"{base}/findings", status="deficient"))
    assert {f["consent_block_id"] for f in all_pages(client, f"{base}/findings", consent_block_id=blocks[1]["id"])} == {blocks[1]["id"]}

    summary = {item["control_id"]: item for item in client.get(f"{base}/isms-p-summary").json()["items"]}
    assert summary["3.3.1-2"]["status"] == "deficient" and summary["3.3.1-2"]["title"] == "개인정보 제3자 제공"
    assert summary["3.1.1-2"]["status"] == "needs_review" and summary["3.1.3-1"]["status"] == "not_applicable"
    assert {f["rule_id"] for f in all_pages(client, f"{base}/findings", control_id="3.3.1-2")} == set(summary["3.3.1-2"]["rule_ids"])


def test_corrections_and_slots_rerun_rules_without_ocr(client, ocr):
    _, analysis_id = analyse(client, ocr, [standard_screen(purpose=SATISFACTION)])
    base = f"/api/v1/analyses/{analysis_id}"
    first_hash = client.get(base).json()["result_hash"]
    calls = ocr.calls
    regions = all_pages(client, f"{base}/regions")
    blocks = client.get(f"{base}/consent-blocks").json()

    recipient_line = next(r for r in regions if r["text"] == "제공받는 자: 제휴사 등")
    response = client.post(f"{base}/corrections", json={"region_id": recipient_line["id"], "patch": {"text": "제공받는 자: 주식회사 가나다페이"}})
    assert response.status_code == 202
    findings = all_pages(client, f"{base}/findings")
    # 배치 4 Q6(2026-11-21): 수령자가 특정돼도 연락처가 없으면 확인필요(표준 개인정보 보호지침 제7조제3항)
    assert status_of(findings, "C3-02") == ["needs_review"]
    client.post(f"{base}/corrections", json={"region_id": recipient_line["id"], "patch": {"text": "제공받는 자: 주식회사 가나다페이(02-1234-5678)"}})
    assert status_of(all_pages(client, f"{base}/findings"), "C3-02") == ["conforming"]

    checkbox_id = blocks[0]["checkbox_region_ids"][0]
    client.post(f"{base}/corrections", json={"region_id": checkbox_id, "patch": {"checked": None}})
    assert "needs_review" in status_of(all_pages(client, f"{base}/findings"), "CMN-05-02") and "violation" not in status_of(all_pages(client, f"{base}/findings"), "CMN-05-02")
    client.post(f"{base}/corrections", json={"region_id": checkbox_id, "patch": {"checked": False}})
    assert set(status_of(all_pages(client, f"{base}/findings"), "CMN-05-02")) == {"conforming"}

    plain = next(r for r in regions if r["text"].startswith("제공받는 자의 보유 및 이용 기간"))
    before = [f for f in all_pages(client, f"{base}/findings") if f["rule_id"] == "CMN-04-01" and f["consent_block_id"] == blocks[1]["id"]]
    assert before[0]["status"] == "deficient"
    for region in (plain, recipient_line, next(r for r in regions if r["text"].startswith("제공 목적"))):
        client.post(f"{base}/corrections", json={"region_id": region["id"], "patch": {"is_bold": True}, "rerun_rules": False})
    assert [f for f in all_pages(client, f"{base}/findings") if f["rule_id"] == "CMN-04-01" and f["consent_block_id"] == blocks[1]["id"]][0]["status"] == "deficient"
    client.post(f"{base}/corrections", json={"region_id": plain["id"], "patch": {}})
    after = [f for f in all_pages(client, f"{base}/findings") if f["rule_id"] == "CMN-04-01" and f["consent_block_id"] == blocks[1]["id"]]
    assert after[0]["status"] == "conforming"
    updated = next(r for r in all_pages(client, f"{base}/regions") if r["id"] == plain["id"])
    assert updated["visual_features"]["is_bold"] and updated["visual_features"]["is_emphasized"] and updated["corrected"]

    assert "deficient" in status_of(all_pages(client, f"{base}/findings"), "C3-01")  # 거부권 고지 없음
    title = next(r for r in regions if r["text"].startswith("제공 항목"))
    slot = client.post(f"{base}/slots", json={"slot_type": "refusal_right", "region_ids": [title["id"]], "value": "동의를 거부할 수 있습니다."})
    assert slot.status_code == 201 and slot.json()["source"] == "manual" and slot.json()["consent_block_id"] == blocks[1]["id"]
    assert status_of(all_pages(client, f"{base}/findings"), "C3-01") == ["conforming"]
    again = client.post(f"{base}/slots", json={"slot_type": "refusal_right", "region_ids": [title["id"]], "value": "거부 가능"})
    assert again.json()["id"] == slot.json()["id"]
    assert [s["value"] for s in client.get(f"{base}/slots").json() if s["slot_type"] == "refusal_right" and s["consent_block_id"] == blocks[1]["id"]] == ["거부 가능"]

    client.post(f"{base}/corrections", json={"region_id": title["id"], "patch": {"case_id": "B-2"}})
    assert client.get(f"{base}/consent-blocks").json()[1]["primary_case"] == "B-2"
    assert ocr.calls == calls and client.get(base).json()["result_hash"] != first_hash

    assert client.post(f"{base}/corrections", json={"region_id": MISSING, "patch": {"text": "x"}}).status_code == 404
    assert client.post(f"{base}/corrections", json={"region_id": title["id"], "patch": {"case_id": "Z-9"}}).status_code == 400
    assert client.post(f"{base}/slots", json={"slot_type": "purpose", "region_ids": [MISSING]}).status_code == 400


def test_same_input_gives_same_result_hash(client, ocr):
    hashes = []
    for _ in range(2):
        _, analysis_id = analyse(client, ocr, [standard_screen()])
        hashes.append(client.get(f"/api/v1/analyses/{analysis_id}").json()["result_hash"])
    assert hashes[0] == hashes[1]
    _, other = analyse(client, ocr, [standard_screen(dark=True)])
    assert client.get(f"/api/v1/analyses/{other}").json()["result_hash"] != hashes[0]


def test_multi_page_evidence_and_stitch_option(client, ocr):
    def pages():
        first, second = Screen(height=420), Screen(height=420)
        first.labelled_checkbox("unchecked", "[선택] 개인정보 제3자 제공 동의")
        first.text("제공 목적: 제휴 서비스 안내")
        second.text("제공받는 자: 제휴사 등")
        second.text("보유 및 이용 기간: 1년")
        return [first, second]

    _, analysis_id = analyse(client, ocr, pages())
    base = f"/api/v1/analyses/{analysis_id}"
    analysis = client.get(base).json()
    assert [page["virtual_offset"] for page in analysis["pages"]] == [0.0, 420.0]
    blocks = client.get(f"{base}/consent-blocks").json()
    assert len(blocks) == 1 and len(blocks[0]["region_ids"]) == 5
    finding = next(f for f in all_pages(client, f"{base}/findings") if f["rule_id"] == "C3-02")
    evidence = finding["evidence"][0]
    assert finding["status"] == "deficient" and evidence["page_index"] == 1 and evidence["asset_id"] == analysis["pages"][1]["asset_id"] and evidence["bbox"][1] < 100

    _, separate = analyse(client, ocr, pages(), stitch_images=False)
    assert len(client.get(f"/api/v1/analyses/{separate}/consent-blocks").json()) == 2


def test_low_confidence_evidence_is_downgraded(client, ocr):
    project_id = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    screen = standard_screen()
    upload(client, project_id, ocr.register(screen, confidence=0.41))
    analysis_id = client.post(f"/api/v1/projects/{project_id}/analyses", json=VERSIONS).json()["id"]
    finding = next(f for f in all_pages(client, f"/api/v1/analyses/{analysis_id}/findings") if f["rule_id"] == "C3-02")
    assert finding["status"] == "needs_review" and "OCR 신뢰도" in finding["reason"]


def test_html_generation_and_download(client, ocr):
    _, analysis_id = analyse(client, ocr, [standard_screen()])
    base = f"/api/v1/analyses/{analysis_id}"
    blocks = client.get(f"{base}/consent-blocks").json()
    plan = client.get(f"{base}/html-fields", params={"consent_block_id": blocks[1]["id"]}).json()
    assert plan["case_id"] == "C-3" and [f["key"] for f in plan["fields"]] == ["recipient", "recipient_contact", "provision_purpose", "items", "retention_period", "refusal_right"]
    assert {f["key"]: f["detected_value"] for f in plan["fields"]}["recipient"] == "제휴사 등"

    payload = {"template_version": config.TEMPLATE_VERSION, "consent_block_id": blocks[1]["id"], "fields": {"recipient": "<b>주식회사 가나다</b>"}}
    artifact = client.post(f"{base}/html", json=payload)
    assert artifact.status_code == 201
    body = artifact.json()
    assert body["case_id"] == "C-3" and body["template"] == "type_c_optional.html" and body["placeholders"] == ["recipient_contact", "refusal_right"]  # 이름만 있는 수령자 → 연락처 칸(의견 14)
    download = client.get(body["download_url"])
    html = download.text
    assert download.status_code == 200 and "attachment" in download.headers["content-disposition"] and "UTF-8''" in download.headers["content-disposition"]
    assert "&lt;b&gt;주식회사 가나다&lt;/b&gt;" in html and "<b>" not in html
    assert "제휴 서비스 안내" in html and 'class="legal-emphasis"' in html and " checked" not in html and "[입력 필요:" in html and "검토 후 사용" in html
    second = client.post(f"{base}/html", json=payload).json()
    assert client.get(second["download_url"]).content == download.content

    notice = client.post(f"{base}/html", json={"template_version": "consent-v1", "target_case_id": "A-3", "fields": {}}).json()
    assert notice["template"] == "type_a_notice.html" and 'type="checkbox"' not in client.get(notice["download_url"]).text
    assert client.post(f"{base}/html", json={"template_version": "consent-v1", "target_case_id": "Q-1", "fields": {}}).status_code == 400
    assert client.post(f"{base}/html", json={"template_version": "consent-v1", "fields": {}, "consent_block_id": MISSING}).status_code == 404


def test_errors_are_problem_json(client):
    for url in [f"/api/v1/analyses/{MISSING}", f"/api/v1/analyses/{MISSING}/findings", f"/api/v1/analyses/{MISSING}/regions", f"/api/v1/analyses/{MISSING}/consent-blocks", f"/api/v1/analyses/{MISSING}/slots", f"/api/v1/analyses/{MISSING}/isms-p-summary", f"/api/v1/html/{MISSING}/download", f"/api/v1/projects/{MISSING}/assets"]:
        response = client.get(url)
        assert response.status_code == 404 and response.headers["content-type"] == "application/problem+json", url
        assert {"type", "title", "status"} <= set(response.json())
    invalid = client.post("/api/v1/projects", json={"name": "", "service_name": "s", "document_type": "auto"})
    assert invalid.status_code == 422 and invalid.headers["content-type"] == "application/problem+json" and invalid.json()["errors"][0]["field"] == "body.name"
    assert client.post("/api/v1/projects", json={**PROJECT, "unknown": 1}).status_code == 422
    assert client.get("/api/v1/analyses/not-a-uuid").status_code == 422
    assert client.get("/api/v1/nope").headers["content-type"] == "application/problem+json"


def test_upload_validation_and_version_check(client, ocr):
    project_id = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    assert client.post(f"/api/v1/projects/{project_id}/analyses", json=VERSIONS).status_code == 400  # 자산 없음
    assert upload(client, project_id, b"<html>not an image</html>").status_code == 415
    gif = io.BytesIO()
    Image.new("RGB", (10, 10)).save(gif, "GIF")
    assert upload(client, project_id, gif.getvalue(), name="a.png").status_code == 415
    assert client.post(f"/api/v1/projects/{project_id}/assets", files={"file": ("a.png", standard_screen().png(), "image/png")}).status_code == 422
    asset = upload(client, project_id, ocr.register(standard_screen()), name="../../evil.html", mime="text/html").json()
    assert asset["mime_type"] == "image/png" and asset["filename"] == "evil.html" and (asset["width"], asset["height"]) == (900, 1100)
    stored = list(config.UPLOAD_DIR.glob(f"{asset['id']}*"))
    assert len(stored) == 1 and stored[0].suffix == ".png" and stored[0].parent == config.UPLOAD_DIR
    wrong = client.post(f"/api/v1/projects/{project_id}/analyses", json={**VERSIONS, "rule_version": "9.9.9"})
    assert wrong.status_code == 400 and config.RULE_VERSION in wrong.json()["title"]


def test_pipeline_failure_and_project_deletion(client, ocr, monkeypatch):
    project_id = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    asset = upload(client, project_id, standard_screen().png()).json()  # OCR 대역에 등록하지 않은 이미지 -> KeyError
    analysis_id = client.post(f"/api/v1/projects/{project_id}/analyses", json=VERSIONS).json()["id"]
    analysis = client.get(f"/api/v1/analyses/{analysis_id}").json()
    assert analysis["status"] == "failed" and analysis["error_code"] == "KeyError"
    assert client.post(f"/api/v1/analyses/{analysis_id}/html", json={"template_version": "consent-v1", "fields": {}}).status_code == 409
    assert client.get(f"/api/v1/projects/{project_id}/analyses").json()[0]["id"] == analysis_id

    stored = next(config.UPLOAD_DIR.glob(f"{asset['id']}*"))
    assert client.delete(f"/api/v1/projects/{project_id}").status_code == 204
    assert not stored.exists() and client.get(f"/api/v1/analyses/{analysis_id}").status_code == 404
    assert project_id not in [p["id"] for p in client.get("/api/v1/projects", params={"limit": 500}).json()["data"]]


def test_meta_and_openapi_contract(client, repo_root):
    meta = client.get("/api/v1/meta").json()
    assert {key: meta[key] for key in VERSIONS} == VERSIONS and len(meta["cases"]) == 21
    spec = yaml.safe_load((repo_root / "docs" / "openapi.yaml").read_text(encoding="utf-8"))
    methods = {"get", "post", "put", "patch", "delete"}
    expected = {(method.upper(), path) for path, item in spec["paths"].items() for method in item if method in methods}
    actual = {(method.upper(), path.removeprefix("/api/v1")) for path, item in main.app.openapi()["paths"].items() if path.startswith("/api/v1") for method in item}
    assert actual == expected
    assert spec["info"]["version"] == main.app.version


def test_audit_report_and_csv(client, ocr):
    _, analysis_id = analyse(client, ocr, [standard_screen()])
    base = f"/api/v1/analyses/{analysis_id}"
    html = client.get(f"{base}/report")
    assert html.status_code == 200 and html.headers["content-type"].startswith("text/html") and "attachment" in html.headers["content-disposition"] and "UTF-8''" in html.headers["content-disposition"]
    body = html.text
    for text in ("개인정보 동의문 점검 보고서", "커머스 회원가입", "C3-02", "제공받는 자: 제휴사 등", "3.3.1-2", "현장 확인 질의서", "검토 후 사용", client.get(base).json()["result_hash"]):
        assert text in body, text
    assert "<script" not in body and "http" not in body.replace("http-equiv", "")
    # 2026-11-19 사용자 결정: ISMS-P 요약에 매핑 파일 버전과 코드 상태를 결정한 규칙·블록을 보인다(0.4.3).
    mapping = config.catalog()["isms_p_mapping"]
    # 2026-11-20 사용자 결정(0.4.4): 상태는 사람이 읽는 라벨로 보이고(인증심사원 검토 전 구분), 기계 값도 함께 남긴다.
    assert f"ISMS-P 매핑 {mapping['version']} / {mapping['status_label']} [{mapping['status']}]" in body
    assert "인증심사원 검토 전" in mapping["status_label"] and "상태를 결정한 판정" in body
    summary = client.get(f"{base}/isms-p-summary").json()
    assert summary["isms_p_mapping"] == {"version": mapping["version"], "status": mapping["status"], "status_label": mapping["status_label"]}
    assert client.get("/api/v1/meta").json()["isms_p_mapping"]["status_label"] == mapping["status_label"]
    # 도구가 점검하지 않는 확인사항(0.4.4): API·보고서 HTML·CSV 모두에 사유와 함께 있다.
    # 2026-11-21 사용자 결정(배치 6·7 Q2): 3.1.3-3 은 A3-01 질의에 들어가 이 목록에서 빠졌다. 개별 사유가 없는 코드는 기본 사유로 보인다.
    unchecked = summary["isms_p_unchecked"]
    assert len(unchecked) == len(config.catalog()["isms_p_unchecked"]) > 0 and "1·2장" in summary["isms_p_unchecked_note"]
    codes = [entry["code"] for entry in unchecked]
    assert "3.1.3-3" not in codes and not set(codes) & {entry["control_id"] for entry in summary["items"]}
    # 기대값 변경(매핑 1.7.0, 2026-12-07 사용자 승인 — 외부 감사 S5-04): 3.1.4-3·3.2.3-1~3 에 개별 사유가 생겨 첫 항목(3.1.4-3)은 기본 사유가 아니다.
    # 원리(개별 사유가 없는 코드는 기본 사유)는 개별 사유가 없는 첫 항목으로 본다.
    first = next(entry for entry in unchecked if entry["code"] not in {"3.1.4-3", "3.2.3-1", "3.2.3-2", "3.2.3-3"})
    noted = next(entry for entry in unchecked if entry["code"] == "3.1.4-3")
    assert "법 제23조제3항" in noted["reason"]
    assert set(first) == {"code", "control_id", "title", "check_item", "reason"} and first["reason"] == "매핑된 규칙 없음"
    assert all(entry["reason"] for entry in unchecked)
    assert "도구가 점검하지 않는 확인사항" in body and f"({len(unchecked)}건)" in body and first["code"] in body and "매핑된 규칙 없음" in body
    # 2026-11-21 사용자 결정(배치 5 Q0, 0.4.5): ISMS-P 대응 항목이 없는 규칙(빈 매핑)은 사유와 함께 API·보고서 HTML·CSV 에 목록으로 보인다.
    unmapped = summary["isms_p_unmapped_rules"]
    # 기대값 변경(매핑 1.6.0, 2026-12-07 사용자 확인 — 외부 감사 S5-03): A8-01 빈 매핑 추가
    assert [entry["rule_id"] for entry in unmapped] == ["A8-01", "C8-01", "C8-02", "SPAM-OUT-01"] and summary["isms_p_unmapped_note"]
    assert all(set(entry) == {"rule_id", "title", "legal_basis", "reason"} and entry["reason"] for entry in unmapped)
    assert "ISMS-P 대응 항목 없음(법령 점검만) (4건)" in body and "제50조의5" in body
    import csv as csv_module
    csv_rows = list(csv_module.reader(client.get(f"{base}/report", params={"format": "csv"}).content.decode("utf-8-sig").splitlines()))
    assert [row[1] for row in csv_rows if row and row[0] == "대응없음"] == ["A8-01", "C8-01", "C8-02", "SPAM-OUT-01"]
    item = next(entry for entry in summary["items"] if entry["control_id"] == "3.3.1-2")
    assert item["status"] != "not_applicable" and item["deciding_findings"] and all(d["status"] == item["status"] for d in item["deciding_findings"])
    decided = next(d for d in item["deciding_findings"] if d["rule_id"] == "C3-02")
    assert decided["block_number"] == 2 and decided["pages"] and f"C3-02 (블록 2 {decided['block_title']}, {decided['pages'][0]}장" in body
    keys = [(d["block_number"] or 0, d["rule_id"]) for d in item["deciding_findings"]]
    assert keys == sorted(keys)

    sheet = client.get(f"{base}/report", params={"format": "csv"})
    assert sheet.status_code == 200 and sheet.content.startswith("\ufeff".encode("utf-8"))
    import csv as csv_module
    rows = list(csv_module.reader(sheet.content.decode("utf-8-sig").splitlines()))
    assert rows[0][:3] == ["판정", "규칙ID", "규칙명"] and rows[0][-4:-2] == ["ISMS-P 상태 결정", "ISMS-P 매핑 버전"]
    label = f"{mapping['version']} / {mapping['status_label']} [{mapping['status']}]"
    section = rows.index(next(row for row in rows if row and row[0] == "구간"))
    judged = [row for row in rows[1:section - 1] if row[0] != "안내"]
    assert judged and all(row[-3] == label for row in judged)
    # 미점검 구간: 판정 행 뒤에 별도 구간(열 순서 유지, 규칙ID 열=코드, 사유 열=사유).
    assert rows[section][1] == "도구가 점검하지 않는 확인사항" and rows[section - 1] == []
    codes_in_csv = [row[1] for row in rows[section + 2:] if row and row[0] == "미점검"]
    assert codes_in_csv == [entry["code"] for entry in unchecked] and len(codes_in_csv) == len(unchecked)
    first_row = next(row for row in rows[section + 2:] if row[1] == first["code"])
    assert first_row[5] == "매핑된 규칙 없음"
    assert "3.3.1-2(미흡)" in next(row for row in rows if row[1] == "C3-02")[-4]
    statuses = [row[0] for row in judged]  # 미점검 구간(빈 줄 뒤)은 판정 정렬 대상이 아니다.
    assert statuses == sorted(statuses, key=["위반", "미흡", "확인필요", "적합", "해당없음"].index)
    vague = next(row for row in rows if row[1] == "C3-02")
    assert vague[0] == "미흡" and vague[3] == "블록 2" and "제휴사 등" in vague[7]
    # 2026-11-19 사용자 결정: 블록 1('회원 가입 및 본인 확인' 필수 동의)은 안내문 전환 대상이라 강조를 점검하지 않는다.
    # 사유 있는 블록 해당없음은 기본 판정표에도 싣고, 규칙 전체 해당없음(블록 없음)은 include_not_applicable 일 때만 싣는다.
    # 표준 화면의 보유기간은 강조(크게·파란색)돼 있어 건너뛴 사유는 "동의를 유지해도 … 충족"이다(2026-11-27 실사용 점검 의견 3).
    skipped_reason = config.patterns()["notice_bound"]["emphasis_skipped_met"].format(labels="보유 및 이용 기간")
    not_applicable = [row for row in judged if row[0] == "해당없음"]
    assert not_applicable and all(row[3] and row[5] for row in not_applicable)
    assert ["해당없음", skipped_reason] == [next(row for row in rows if row[1] == "CMN-04-01" and row[3] == "블록 1")[index] for index in (0, 5)]
    assert "점검하지 않은 항목 (해당없음, 사유 있음)" in body and skipped_reason in body
    # 2026-11-19 사용자 결정: CMN-02-02 도 안내문 대상이라 거부권 점검을 건너뛴 사유를 보고서·판정표에 보인다.
    refusal_reason = config.patterns()["notice_bound"]["skipped_slots"]["refusal_right"]
    assert ["해당없음", refusal_reason] == [next(row for row in rows if row[1] == "CMN-02-02" and row[3] == "블록 1")[index] for index in (0, 5)]
    assert refusal_reason in body
    full = client.get(f"{base}/report", params={"format": "csv", "include_not_applicable": "true"})
    full_rows = list(csv_module.reader(full.content.decode("utf-8-sig").splitlines()))
    assert any(row and row[0] == "해당없음" and not row[3] for row in full_rows[1:]) and len(full_rows) > len(rows)
    assert client.get(f"{base}/report", params={"format": "pdf"}).status_code == 422
    assert client.get(f"/api/v1/analyses/{MISSING}/report").status_code == 404


def test_initial_capture_mark_makes_preselected_checkbox_a_violation(client, ocr):
    """업로드 시 '최초 진입' 표시(capture_state=initial)가 있을 때만 체크됨이 위반이다. 표시는 Asset 에 남아 다시 분석해도 유지된다."""
    project_id = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    bad = upload(client, project_id, ocr.register(standard_screen(purpose=SATISFACTION)), capture_state="first")
    assert bad.status_code == 422 and bad.headers["content-type"].startswith("application/problem+json")
    assert any(error["field"].endswith("capture_state") for error in bad.json()["errors"])
    assert client.get(f"/api/v1/projects/{project_id}/assets").json() == []  # 거부된 업로드는 저장하지 않는다
    asset = upload(client, project_id, ocr.register(standard_screen(purpose=SATISFACTION)), capture_state="initial")
    assert asset.status_code == 201 and asset.json()["capture_state"] == "initial"
    assert [row["capture_state"] for row in client.get(f"/api/v1/projects/{project_id}/assets").json()] == ["initial"]

    hashes = []
    for _ in range(2):  # 두 번째는 전체 재분석: Asset 표시를 다시 복사한다
        response = client.post(f"/api/v1/projects/{project_id}/analyses", json=VERSIONS)
        base = f"/api/v1/analyses/{response.json()['id']}"
        analysis = client.get(base).json()
        assert [page["capture_state"] for page in analysis["pages"]] == ["initial"]
        hashes.append(analysis["result_hash"])
        findings = all_pages(client, f"{base}/findings")
        preselected = [f for f in findings if f["rule_id"] == "CMN-05-02" and f["status"] == "violation"]
        assert len(preselected) == 1 and "검수자가 최초 진입 상태로 표시함" in preselected[0]["reason"]
        summary = {item["control_id"]: item for item in client.get(f"{base}/isms-p-summary").json()["items"]}
        assert summary["3.1.1-2"]["status"] == "violation"
        # 규칙만 다시 평가해도(수정) 분석의 복사본을 쓴다.
        region = next(r for r in all_pages(client, f"{base}/regions") if r["text"] == "제공받는 자: 제휴사 등")
        client.post(f"{base}/corrections", json={"region_id": region["id"], "patch": {"text": "제공받는 자: 주식회사 가나다"}})
        assert "violation" in status_of(all_pages(client, f"{base}/findings"), "CMN-05-02")
    assert hashes[0] == hashes[1]

    # 표시가 결과에 들어가므로 같은 화면이라도 unknown 과 해시가 다르다.
    other = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    upload(client, other, ocr.register(standard_screen(purpose=SATISFACTION)))
    unknown = client.get(f"/api/v1/analyses/{client.post(f'/api/v1/projects/{other}/analyses', json=VERSIONS).json()['id']}").json()
    assert unknown["result_hash"] != hashes[0]


def test_old_analysis_pages_without_capture_state_read_as_unknown(client, ocr):
    _, analysis_id = analyse(client, ocr, [standard_screen(purpose=SATISFACTION)])
    from app.database import SessionLocal
    from app.models import domain as m

    with SessionLocal() as session:  # capture_state 가 생기기 전에 끝난 분석
        row = session.get(m.Analysis, analysis_id)
        row.pages = [{key: value for key, value in page.items() if key != "capture_state"} for page in row.pages]
        session.commit()
    base = f"/api/v1/analyses/{analysis_id}"
    assert [page["capture_state"] for page in client.get(base).json()["pages"]] == ["unknown"]
    region = next(r for r in all_pages(client, f"{base}/regions") if r["text"] == "제공받는 자: 제휴사 등")
    client.post(f"{base}/corrections", json={"region_id": region["id"], "patch": {"text": "제공받는 자: 주식회사 가나다"}})
    statuses = status_of(all_pages(client, f"{base}/findings"), "CMN-05-02")
    assert "needs_review" in statuses and "violation" not in statuses


def test_reviewer_verdicts_survive_reruns_and_export(client, ocr):
    _, analysis_id = analyse(client, ocr, [standard_screen(purpose=SATISFACTION)])
    base = f"/api/v1/analyses/{analysis_id}"
    blocks = client.get(f"{base}/consent-blocks").json()
    vague = next(f for f in all_pages(client, f"{base}/findings") if f["rule_id"] == "C3-02")
    agree = client.put(f"{base}/reviews", json={"rule_id": "C3-02", "consent_block_id": blocks[1]["id"], "note": "포괄 표현"})
    assert agree.status_code == 200 and agree.json()["agrees"] and agree.json()["tool_status"] == vague["status"] == "deficient"
    other = client.put(f"{base}/reviews", json={"rule_id": "CMN-05-02", "consent_block_id": blocks[0]["id"], "expected_status": "needs_review", "note": "최초 화면 아님"})
    assert other.status_code == 200 and other.json()["agrees"] and other.json()["tool_status"] == "needs_review"  # 표시 없는 캡처의 체크됨 = 확인필요
    again = client.put(f"{base}/reviews", json={"rule_id": "C3-02", "consent_block_id": blocks[1]["id"], "expected_status": "violation"})
    assert again.json()["id"] == agree.json()["id"] and len(client.get(f"{base}/reviews").json()) == 2
    assert client.put(f"{base}/reviews", json={"rule_id": "C3-02", "consent_block_id": blocks[0]["id"]}).status_code == 404
    assert client.put(f"{base}/reviews", json={"rule_id": "C3-02", "expected_status": "maybe"}).status_code == 422

    # 수정 후 규칙을 다시 돌려도 판정 기록은 남고, 현재 도구 판정과 비교된다.
    region = next(r for r in all_pages(client, f"{base}/regions") if r["text"] == "제공받는 자: 제휴사 등")
    client.post(f"{base}/corrections", json={"region_id": region["id"], "patch": {"text": "제공받는 자: 주식회사 가나다(02-1234-5678)"}})
    review = next(r for r in client.get(f"{base}/reviews").json() if r["rule_id"] == "C3-02")
    assert review["current_status"] == "conforming" and review["expected_status"] == "violation" and not review["agrees"]

    sheet = client.get(f"{base}/reviews/export")
    import csv as csv_module
    rows = list(csv_module.reader(sheet.content.decode("utf-8-sig").splitlines()))
    assert rows[0] == ["파일", "블록", "블록 제목", "규칙", "규칙명", "도구 판정", "사유", "검수 판정", "메모"]
    assert [row[3] for row in rows[1:]] == ["CMN-05-02", "C3-02"] and rows[1][0] == "capture.png" and rows[1][7] == "확인필요" and rows[2][7] == "위반"
    assert client.delete(f"{base}/reviews/{review['id']}").status_code == 204 and len(client.get(f"{base}/reviews").json()) == 1


def test_report_includes_reviewer_verdicts(client, ocr):
    _, analysis_id = analyse(client, ocr, [standard_screen()])
    base = f"/api/v1/analyses/{analysis_id}"
    blocks = client.get(f"{base}/consent-blocks").json()
    client.put(f"{base}/reviews", json={"rule_id": "C3-02", "consent_block_id": blocks[1]["id"], "expected_status": "violation", "note": "수령자 불특정은 위반으로 봄"})
    html = client.get(f"{base}/report").text
    assert "4-1. 검수 판정이 도구 판정과 다른 항목" in html and "수령자 불특정은 위반으로 봄" in html and "도구 판정과 다름 1건" in html
    import csv as csv_module
    rows = list(csv_module.reader(client.get(f"{base}/report", params={"format": "csv"}).content.decode("utf-8-sig").splitlines()))
    assert rows[0][-2:] == ["검수 판정", "검수 메모"]
    row = next(r for r in rows if r[1] == "C3-02")
    assert row[-2] == "위반 (도구와 다름)" and row[-1] == "수령자 불특정은 위반으로 봄"


def test_frontend_dist_served_without_shadowing_api(tmp_path):
    from fastapi import FastAPI

    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>app</title>", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    (dist / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    target = FastAPI()

    @target.get("/api/v1/ping")
    def ping() -> dict:
        return {"ok": True}

    main.mount_frontend(target, dist)
    web = TestClient(target)
    assert web.get("/").text.startswith("<!doctype html>")
    assert web.get("/projects/abc").text.startswith("<!doctype html>")  # SPA 경로는 index.html
    assert web.get("/assets/app.js").text == "console.log(1)"
    assert web.get("/favicon.svg").text == "<svg/>"
    assert web.get("/api/v1/ping").json() == {"ok": True}
    assert web.get("/api/v1/missing").status_code == 404
    assert web.get("/uploads/x.png").status_code == 404
    assert "secret" not in web.get("/%2e%2e/secret.txt").text
    assert "/{full_path}" not in target.openapi()["paths"]


def test_dark_background_gets_unsupported_notice_only(client, ocr):
    """다크 모드는 지원 범위 밖: 어두운 배경이면 안내만 붙고, 라이트 화면에는 안내·표시가 없다."""
    _, light_id = analyse(client, ocr, [standard_screen()])
    light = client.get(f"/api/v1/analyses/{light_id}").json()
    assert light["notices"] == [] and all("dark_background" not in page for page in light["pages"])
    assert pipeline.DARK_MODE_NOTICE not in client.get(f"/api/v1/analyses/{light_id}/report").text
    assert pipeline.DARK_MODE_NOTICE not in client.get(f"/api/v1/analyses/{light_id}/report", params={"format": "csv"}).content.decode("utf-8-sig")

    _, dark_id = analyse(client, ocr, [standard_screen(), standard_screen(dark=True)], stitch_images=False)
    dark = client.get(f"/api/v1/analyses/{dark_id}").json()
    assert dark["notices"] == [{"code": "dark_mode_unsupported", "page_index": 1, "asset_id": dark["pages"][1]["asset_id"], "message": pipeline.DARK_MODE_NOTICE}]
    assert dark["pages"][1]["dark_background"] is True and "dark_background" not in dark["pages"][0]
    assert f"2장: {pipeline.DARK_MODE_NOTICE}" in client.get(f"/api/v1/analyses/{dark_id}/report").text
    import csv as csv_module
    rows = list(csv_module.reader(client.get(f"/api/v1/analyses/{dark_id}/report", params={"format": "csv"}).content.decode("utf-8-sig").splitlines()))
    assert rows[1][0] == "안내" and "내부 검토용" in rows[1][5]   # 2026-12-24 사용자 지시(묶음 9 C-2): 내부용 첫 행
    assert rows[2][0] == "안내" and pipeline.DARK_MODE_NOTICE in rows[2][5] and len(rows[2]) == len(rows[0])


def test_page_theme_detects_dark_background_only():
    from app.services import image_features

    cfg = config.thresholds()["page_theme"]
    light = image_features.page_theme(standard_screen().array(), cfg)
    dark = image_features.page_theme(standard_screen(dark=True).array(), cfg)
    assert light["dark_background"] is False and light["background_lightness"] > 90
    assert dark["dark_background"] is True and dark["background_lightness"] < dark["foreground_lightness"]
