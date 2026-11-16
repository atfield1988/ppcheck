"""app.config / app.schemas.domain / app.services.pipeline 이 아직 저장소에 없을 때만
docs/openapi.yaml 기준의 대역(stub)을 주입한다. 실제 모듈이 들어오면 그쪽이 쓰인다."""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import types
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


def _missing(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is None
    except ModuleNotFoundError:
        return True


if _missing("app.config"):
    root = Path(tempfile.mkdtemp(prefix="ppcheck-"))
    config = types.ModuleType("app.config")
    config.UPLOAD_DIR, config.GENERATED_DIR = root / "uploads", root / "generated"
    config.RULE_VERSION, config.PATTERN_VERSION, config.THRESHOLD_VERSION = "1.1.0", "1.0.1", "1.0.0"
    sys.modules["app.config"] = config

if _missing("app.schemas.domain"):
    class ProjectCreate(BaseModel):
        name: str = Field(min_length=1, max_length=200)
        service_name: str = Field(max_length=200)
        document_type: Literal["collection_use", "third_party", "marketing", "sensitive", "child", "notice", "overseas", "consignment", "auto"]
        actor_role: Literal["controller", "processor", "third_party", "unknown"] = "unknown"
        age_group: Literal["adult", "includes_under_14", "unknown"] = "unknown"

    class AnalysisCreate(BaseModel):
        rule_version: str
        pattern_version: str
        threshold_version: str
        stitch_images: bool = True

    class CorrectionPatch(BaseModel):
        text: str | None = None
        is_bold: bool | None = None
        is_larger: bool | None = None
        has_underline: bool | None = None
        color_highlight: bool | None = None
        checked: bool | None = None
        case_id: str | None = None
        consent_block_id: UUID | None = None

    class CorrectionCreate(BaseModel):
        region_id: UUID
        patch: CorrectionPatch
        rerun_rules: bool = True

    class SlotCreate(BaseModel):
        slot_type: Literal["purpose", "items", "retention_period", "recipient", "provision_purpose", "refusal_right", "disadvantage", "legal_basis", "overseas_country", "overseas_method", "consent_scope"]
        region_ids: list[UUID] = Field(min_length=1)
        value: str | None = None
        source: Literal["automatic", "manual"] = "manual"
        consent_block_id: UUID | None = None

    schemas = types.ModuleType("app.schemas.domain")
    for model in (ProjectCreate, AnalysisCreate, CorrectionPatch, CorrectionCreate, SlotCreate):
        setattr(schemas, model.__name__, model)
    sys.modules.setdefault("app.schemas", types.ModuleType("app.schemas"))
    sys.modules["app.schemas.domain"] = schemas

if _missing("app.services.pipeline"):
    class Region(BaseModel):
        id: UUID
        asset_id: str
        consent_block_id: UUID | None = None
        page_index: int = 0
        bbox: list[float]
        text: str
        confidence: float
        visual_features: dict = {}

    class AnalysisPipeline:
        calls = 0
        fail = False

        def run(self, path: Path, asset_id: str) -> dict:
            type(self).calls += 1
            if type(self).fail:
                raise RuntimeError("secret internal detail")
            first = Region(id=uuid4(), asset_id=asset_id, bbox=[10, 10, 200, 40], text="[선택] 제3자 제공 동의", confidence=0.98, visual_features={"checked": True})
            # 내용이 완전히 같은 영역 2개: 서로 다른 블록에 속해야 한다.
            twin_a = Region(id=uuid4(), asset_id=asset_id, bbox=[10, 60, 200, 90], text="제휴사 등", confidence=0.9)
            twin_b = twin_a.model_copy(update={"id": uuid4()})
            block_a, block_b = uuid4(), uuid4()
            return {
                "regions": [first, twin_a, twin_b],
                "blocks": [
                    {"id": block_a, "regions": [first, twin_a], "header_text": "[선택] 제3자 제공 동의", "case_ids": ["C-3"]},
                    {"id": block_b, "regions": [twin_b], "case_ids": ["C-1"]},
                ],
                "findings": [
                    {"rule_id": "C3-02", "status": "deficient", "isms_p_controls": ["3.1.1-2", "3.3.1-1"], "evidence": [{"asset_id": asset_id, "bbox": [10, 60, 200, 90], "quote": "제휴사 등"}]},
                    {"rule_id": "CMN-04-01", "status": "conforming", "isms_p_controls": ["3.1.1-2"]},
                    {"rule_id": "CMN-05-02", "status": "needs_review", "isms_p_controls": ["3.1.2-1"], "audit_questions": ["최초 진입 상태의 캡처입니까?"]},
                ],
            }

    pipeline = types.ModuleType("app.services.pipeline")
    pipeline.AnalysisPipeline = AnalysisPipeline
    sys.modules.setdefault("app.services", types.ModuleType("app.services"))
    sys.modules["app.services.pipeline"] = pipeline
