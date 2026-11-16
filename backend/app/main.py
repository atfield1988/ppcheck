from __future__ import annotations

import hashlib
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.config import GENERATED_DIR, PATTERN_VERSION, RULE_VERSION, THRESHOLD_VERSION, UPLOAD_DIR
from app.schemas.domain import AnalysisCreate, AnalysisState, CorrectionCreate, ProjectCreate, SlotCreate
from app.services.pipeline import AnalysisPipeline

app = FastAPI(title="Privacy Consent Pattern Auditor", version="0.2.1")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"], allow_methods=["*"], allow_headers=["*"])

projects: dict[UUID, dict[str, Any]] = {}
assets: dict[UUID, dict[str, Any]] = {}
analyses: dict[UUID, dict[str, Any]] = {}
regions: dict[UUID, dict[str, Any]] = {}
blocks: dict[UUID, dict[str, Any]] = {}
slots: dict[UUID, dict[str, Any]] = {}
findings: dict[UUID, dict[str, Any]] = {}


def now() -> datetime:
    return datetime.now(timezone.utc)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_analysis(analysis_id: UUID, asset_id: UUID) -> None:
    record = analyses[analysis_id]
    record["status"] = "running"
    try:
        result = AnalysisPipeline().run(Path(assets[asset_id]["path"]), str(asset_id))
        for region in result["regions"]:
            region.consent_block_id = next((block["id"] for block in result["blocks"] if region in block["regions"]), None)
            regions[region.id] = region.model_dump(mode="json") if hasattr(region, "model_dump") else region.__dict__
        for block in result["blocks"]:
            block_id = block["id"]
            blocks[block_id] = {"id": block_id, "analysis_id": analysis_id, "region_ids": [region.id for region in block["regions"]], "document_type": "auto", "header_text": block.get("header_text"), "case_ids": block.get("case_ids", [])}
        for item in result["findings"]:
            finding_id = uuid4()
            findings[finding_id] = {"id": finding_id, **item, "isms_p_controls": [], "evidence": [], "audit_questions": [], "evidence_required": []}
        record["status"] = "needs_review" if result["regions"] else "completed"
        record["result"] = result
    except Exception as exc:
        record["status"] = "failed"
        record["error_code"] = str(exc)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "mode": "pattern-only"}


@app.post("/api/v1/projects", status_code=201)
def create_project(payload: ProjectCreate) -> dict[str, Any]:
    project_id = uuid4()
    record = {"id": project_id, **payload.model_dump(), "created_at": now()}
    projects[project_id] = record
    return record


@app.post("/api/v1/projects/{project_id}/assets", status_code=201)
async def upload_asset(project_id: UUID, file: UploadFile = File(...), sort_order: int = 0) -> dict[str, Any]:
    if project_id not in projects:
        raise HTTPException(404, "project_not_found")
    if file.content_type not in {"image/png", "image/jpeg"}:
        raise HTTPException(415, "unsupported_image_type")
    asset_id = uuid4()
    target = UPLOAD_DIR / f"{asset_id}{Path(file.filename or 'upload').suffix.lower()}"
    with target.open("wb") as output:
        shutil.copyfileobj(file.file, output)
    record = {"id": asset_id, "project_id": project_id, "filename": file.filename, "path": str(target), "sha256": sha256_file(target), "mime_type": file.content_type, "sort_order": sort_order}
    assets[asset_id] = record
    return {key: value for key, value in record.items() if key != "path"}


@app.post("/api/v1/projects/{project_id}/analyses", status_code=202)
def start_analysis(project_id: UUID, payload: AnalysisCreate, background_tasks: BackgroundTasks) -> dict[str, Any]:
    if project_id not in projects:
        raise HTTPException(404, "project_not_found")
    project_assets = sorted((item for item in assets.values() if item["project_id"] == project_id), key=lambda item: item["sort_order"])
    if not project_assets:
        raise HTTPException(400, "asset_required")
    analysis_id = uuid4()
    record = {"id": analysis_id, "project_id": project_id, "status": "queued", "created_at": now(), **payload.model_dump()}
    analyses[analysis_id] = record
    background_tasks.add_task(run_analysis, analysis_id, project_assets[0]["id"])
    return record


@app.get("/api/v1/analyses/{analysis_id}")
def get_analysis(analysis_id: UUID) -> dict[str, Any]:
    if analysis_id not in analyses:
        raise HTTPException(404, "analysis_not_found")
    return analyses[analysis_id]


@app.get("/api/v1/analyses/{analysis_id}/regions")
def list_regions(analysis_id: UUID) -> dict[str, Any]:
    if analysis_id not in analyses:
        raise HTTPException(404, "analysis_not_found")
    return {"data": list(regions.values()), "pagination": {"next_cursor": None, "has_more": False}}


@app.get("/api/v1/analyses/{analysis_id}/consent-blocks")
def list_consent_blocks(analysis_id: UUID) -> list[dict[str, Any]]:
    return [item for item in blocks.values() if item["analysis_id"] == analysis_id]


@app.post("/api/v1/analyses/{analysis_id}/slots", status_code=201)
def create_slot(analysis_id: UUID, payload: SlotCreate) -> dict[str, Any]:
    if analysis_id not in analyses:
        raise HTTPException(404, "analysis_not_found")
    slot_id = uuid4()
    record = {"id": slot_id, "analysis_id": analysis_id, **payload.model_dump()}
    slots[slot_id] = record
    return record


@app.get("/api/v1/analyses/{analysis_id}/findings")
def list_findings(analysis_id: UUID) -> dict[str, Any]:
    return {"data": list(findings.values()), "pagination": {"next_cursor": None, "has_more": False}}


@app.get("/api/v1/analyses/{analysis_id}/isms-p-summary")
def isms_summary(analysis_id: UUID) -> dict[str, Any]:
    items: dict[str, dict[str, Any]] = {}
    for finding in findings.values():
        for control in finding.get("isms_p_controls", []):
            items.setdefault(control, {"control_id": control, "status": finding["status"], "finding_count": 0, "rule_ids": []})
            items[control]["finding_count"] += 1
            items[control]["rule_ids"].append(finding["rule_id"])
    return {"analysis_id": analysis_id, "items": list(items.values())}


@app.post("/api/v1/analyses/{analysis_id}/corrections", status_code=202)
def save_correction(analysis_id: UUID, payload: CorrectionCreate) -> dict[str, Any]:
    if payload.region_id not in regions:
        raise HTTPException(404, "region_not_found")
    record = regions[payload.region_id]
    patch = payload.patch.model_dump(exclude_none=True)
    if "text" in patch:
        record["text"] = patch.pop("text")
    record.setdefault("visual_features", {}).update({key: value for key, value in patch.items() if key in {"is_bold", "is_larger", "has_underline", "color_highlight", "checked"}})
    if payload.patch.consent_block_id:
        record["consent_block_id"] = payload.patch.consent_block_id
    return analyses[analysis_id]


@app.post("/api/v1/analyses/{analysis_id}/html", status_code=201)
def generate_html(analysis_id: UUID, payload: dict[str, Any]) -> dict[str, Any]:
    if analysis_id not in analyses:
        raise HTTPException(404, "analysis_not_found")
    artifact_id = uuid4()
    fields = payload.get("fields", {})
    html = "<!doctype html><html lang='ko'><meta charset='utf-8'><title>개인정보 동의문</title><body><h1>개인정보 처리 동의</h1>"
    for key in ("purpose", "items", "retention_period", "recipient", "provision_purpose", "legal_basis", "refusal_right"):
        value = fields.get(key) or f"[입력 필요: {key}]"
        html += f"<section><strong>{key}</strong><p>{value}</p></section>"
    html += "<label><input type='checkbox'> 동의합니다</label></body></html>"
    target = GENERATED_DIR / f"{artifact_id}.html"
    target.write_text(html, encoding="utf-8")
    return {"id": artifact_id, "analysis_id": analysis_id, "template_version": payload.get("template_version", "consent-v1"), "download_url": f"/api/v1/html/{artifact_id}/download", "placeholders": [key for key in ("purpose", "items", "retention_period", "recipient", "provision_purpose", "legal_basis", "refusal_right") if not fields.get(key)]}


@app.get("/api/v1/html/{artifact_id}/download")
def download_html(artifact_id: UUID):
    path = GENERATED_DIR / f"{artifact_id}.html"
    if not path.exists():
        raise HTTPException(404, "html_not_found")
    return FileResponse(path, media_type="text/html", filename=path.name)
