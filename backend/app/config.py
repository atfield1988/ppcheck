from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIST = Path(os.environ.get("PPCHECK_FRONTEND_DIST", ROOT / "frontend" / "dist"))
BACKEND_DIR = ROOT / "backend"
DATA_DIR = BACKEND_DIR / "data"
TEMPLATE_DIR = BACKEND_DIR / "templates"
MODELS_DIR = Path(os.environ.get("PPCHECK_MODELS_DIR", BACKEND_DIR / "models"))
STORAGE_DIR = Path(os.environ.get("PPCHECK_STORAGE_DIR", BACKEND_DIR / "storage"))
UPLOAD_DIR = STORAGE_DIR / "uploads"
GENERATED_DIR = STORAGE_DIR / "generated"
DB_PATH = STORAGE_DIR / "app.db"
CATALOG_PATH = DATA_DIR / "privacy_compliance_rule_catalog_v1.1.json"

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_IMAGE_PIXELS = 60_000_000
CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]


@lru_cache(maxsize=None)
def thresholds() -> dict[str, Any]:
    return yaml.safe_load((DATA_DIR / "thresholds.yaml").read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def patterns() -> dict[str, Any]:
    return yaml.safe_load((DATA_DIR / "regex_patterns.yaml").read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def catalog() -> dict[str, Any]:
    if not CATALOG_PATH.is_file():
        raise RuntimeError(f"{CATALOG_PATH.name} 이 없습니다. 먼저 `python scripts/import_isms_p_xlsx.py` 를 실행하세요.")
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def catalog_rules() -> list[dict[str, Any]]:
    data = catalog()
    return [*data["common_rules"], *data["case_rules"], *data["cross_cutting_rules"]]


RULE_VERSION: str = catalog()["catalog_version"]
# ISMS-P 매핑 파일 버전. 결정론 버전 5종(rule·pattern·threshold·ocr_model·mapping)의 하나(2026-11-21 사용자 결정 Q6).
MAPPING_VERSION: str = str(catalog().get("isms_p_mapping", {}).get("version", ""))
PATTERN_VERSION: str = patterns()["version"]
THRESHOLD_VERSION: str = thresholds()["version"]
TEMPLATE_VERSION = "consent-v1"
