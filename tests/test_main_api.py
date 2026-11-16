from __future__ import annotations

import io
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from PIL import Image

from app import main
from app.config import PATTERN_VERSION, RULE_VERSION, THRESHOLD_VERSION, UPLOAD_DIR
from app.services.pipeline import AnalysisPipeline

ROOT = Path(__file__).resolve().parent.parent
VERSIONS = {"rule_version": RULE_VERSION, "pattern_version": PATTERN_VERSION, "threshold_version": THRESHOLD_VERSION}
PROJECT = {"name": "커머스 회원가입", "service_name": "shop", "document_type": "auto"}


def png(color: str = "white") -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (320, 200), color).save(buffer, "PNG")
    return buffer.getvalue()


@pytest.fixture()
def client():
    for store in (main.projects, main.assets, main.analyses, main.regions, main.blocks, main.slots, main.findings):
        store.clear()
    main.corrections.clear()
    AnalysisPipeline.fail = False
    return TestClient(main.app, raise_server_exceptions=False)


def analysed(client: TestClient, pages: int = 1) -> str:
    project_id = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    for index in range(pages):
        response = client.post(f"/api/v1/projects/{project_id}/assets", files={"file": (f"p{index}.png", png(), "image/png")}, data={"sort_order": str(index)})
        assert response.status_code == 201, response.text
    response = client.post(f"/api/v1/projects/{project_id}/analyses", json=VERSIONS)
    assert response.status_code == 202, response.text
    return response.json()["id"]


def test_full_flow(client):
    analysis_id = analysed(client)
    analysis = client.get(f"/api/v1/analyses/{analysis_id}").json()
    assert analysis["status"] == "needs_review"
    assert set(analysis) == set(main.ANALYSIS_PUBLIC_KEYS)

    region_page = client.get(f"/api/v1/analyses/{analysis_id}/regions", params={"limit": 2}).json()
    assert len(region_page["data"]) == 2 and region_page["pagination"] == {"next_cursor": "2", "has_more": True}
    all_regions = client.get(f"/api/v1/analyses/{analysis_id}/regions").json()["data"]
    block_list = client.get(f"/api/v1/analyses/{analysis_id}/consent-blocks").json()
    assert [len(block["region_ids"]) for block in block_list] == [2, 1]
    twins = [region for region in all_regions if region["text"] == "제휴사 등"]
    assert twins[0]["consent_block_id"] != twins[1]["consent_block_id"]

    finding_list = client.get(f"/api/v1/analyses/{analysis_id}/findings").json()["data"]
    assert [item["status"] for item in finding_list] == ["deficient", "needs_review", "conforming"]
    assert finding_list[0]["evidence"][0]["quote"] == "제휴사 등"
    assert len(client.get(f"/api/v1/analyses/{analysis_id}/findings", params={"status": "deficient"}).json()["data"]) == 1

    summary = {item["control_id"]: item for item in client.get(f"/api/v1/analyses/{analysis_id}/isms-p-summary").json()["items"]}
    assert summary["3.1.1-2"]["status"] == "deficient" and summary["3.1.1-2"]["finding_count"] == 2
    assert summary["3.1.2-1"]["status"] == "needs_review"


def test_analyses_are_isolated_and_multi_page(client):
    first = analysed(client, pages=2)
    second = analysed(client)
    first_regions = client.get(f"/api/v1/analyses/{first}/regions").json()["data"]
    assert len(first_regions) == 6 and {region["page_index"] for region in first_regions} == {0, 1}
    assert len(client.get(f"/api/v1/analyses/{second}/regions").json()["data"]) == 3
    assert len(client.get(f"/api/v1/analyses/{second}/findings").json()["data"]) == 3


def test_correction_and_slot(client):
    analysis_id = analysed(client)
    region = client.get(f"/api/v1/analyses/{analysis_id}/regions").json()["data"][0]
    assert region["visual_features"]["checked"] is True
    response = client.post(f"/api/v1/analyses/{analysis_id}/corrections", json={"region_id": region["id"], "patch": {"checked": None, "is_bold": True, "text": "수정"}})
    assert response.status_code == 202
    updated = client.get(f"/api/v1/analyses/{analysis_id}/regions").json()["data"][0]
    assert updated["text"] == "수정" and updated["visual_features"] == {"checked": None, "is_bold": True, "is_emphasized": True}
    assert len(main.corrections) == 1

    other = analysed(client)
    assert client.post(f"/api/v1/analyses/{other}/corrections", json={"region_id": region["id"], "patch": {"text": "x"}}).status_code == 404
    assert client.post(f"/api/v1/analyses/{other}/slots", json={"slot_type": "recipient", "region_ids": [region["id"]]}).status_code == 400

    body = {"slot_type": "recipient", "region_ids": [region["id"]], "value": "A사"}
    first = client.post(f"/api/v1/analyses/{analysis_id}/slots", json=body).json()
    second = client.post(f"/api/v1/analyses/{analysis_id}/slots", json={**body, "value": "B사"}).json()
    assert first["id"] == second["id"] and second["value"] == "B사" and len(main.slots) == 1


def test_html_is_escaped_and_unchecked(client):
    analysis_id = analysed(client)
    payload = {"template_version": "consent-v1", "fields": {"purpose": "<script>alert(1)</script>", "retention_period": "회원 탈퇴 시까지"}}
    artifact = client.post(f"/api/v1/analyses/{analysis_id}/html", json=payload).json()
    assert "purpose" not in artifact["placeholders"] and "recipient" in artifact["placeholders"]
    download = client.get(artifact["download_url"])
    html = download.text
    assert download.status_code == 200 and "attachment" in download.headers["content-disposition"]
    assert "<script" not in html and "&lt;script&gt;" in html
    assert " checked" not in html and 'class="legal-emphasis"' in html
    assert "[입력 필요: 제공받는 자]" in html and "검토 후 사용" in html and "http" not in html
    assert client.post(f"/api/v1/analyses/{analysis_id}/html", json=payload).status_code == 201
    files = sorted(main.GENERATED_DIR.glob("*.html"))[-2:]
    assert files[0].read_bytes() == files[1].read_bytes()


def test_errors_are_problem_json(client):
    missing = "00000000-0000-0000-0000-000000000000"
    for method, url in [("get", f"/api/v1/analyses/{missing}"), ("get", f"/api/v1/analyses/{missing}/findings"), ("get", f"/api/v1/analyses/{missing}/consent-blocks"), ("get", f"/api/v1/analyses/{missing}/isms-p-summary"), ("get", f"/api/v1/html/{missing}/download")]:
        response = getattr(client, method)(url)
        assert response.status_code == 404 and response.headers["content-type"] == "application/problem+json", url
        assert {"type", "title", "status"} <= set(response.json())
    response = client.post("/api/v1/projects", json={"name": ""})
    assert response.status_code == 422 and response.headers["content-type"] == "application/problem+json" and response.json()["errors"]
    assert client.post(f"/api/v1/analyses/{missing}/corrections", json={"region_id": missing, "patch": {}}).status_code == 404


def test_upload_validation(client):
    project_id = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    url = f"/api/v1/projects/{project_id}/assets"
    assert client.post(url, files={"file": ("a.png", b"<html>not an image</html>", "image/png")}, data={"sort_order": "0"}).status_code == 415
    assert client.post(url, files={"file": ("a.png", png(), "image/png")}).status_code == 422
    asset = client.post(url, files={"file": ("../../evil.html", png(), "text/html")}, data={"sort_order": "0"}).json()
    assert asset["mime_type"] == "image/png" and asset["width"] == 320 and "path" not in asset
    stored = [path for path in UPLOAD_DIR.iterdir() if asset["id"] in path.name]
    assert len(stored) == 1 and stored[0].suffix == ".png" and stored[0].parent == UPLOAD_DIR
    assert client.post(f"/api/v1/projects/{project_id}/analyses", json={**VERSIONS, "rule_version": "9.9.9"}).status_code == 400


def test_pipeline_failure_is_recorded_without_leaking(client):
    project_id = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    client.post(f"/api/v1/projects/{project_id}/assets", files={"file": ("a.png", png(), "image/png")}, data={"sort_order": "0"})
    AnalysisPipeline.fail = True
    analysis_id = client.post(f"/api/v1/projects/{project_id}/analyses", json=VERSIONS).json()["id"]
    analysis = client.get(f"/api/v1/analyses/{analysis_id}").json()
    assert analysis["status"] == "failed" and analysis["error_code"] == "RuntimeError"


def test_routes_match_openapi_contract(client):
    spec = yaml.safe_load((ROOT / "docs" / "openapi.yaml").read_text(encoding="utf-8"))
    expected = {(method.upper(), path) for path, item in spec["paths"].items() for method in item if method in {"get", "post", "put", "patch", "delete"}}
    actual = {(method.upper(), path.removeprefix("/api/v1")) for path, item in main.app.openapi()["paths"].items() if path.startswith("/api/v1") for method in item}
    assert actual == expected
