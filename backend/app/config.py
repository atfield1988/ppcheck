from __future__ import annotations

import hashlib
import json
import os
import platform
import re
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
# 화면 개발 서버(Vite, 5173)의 요청은 개발용 환경 변수 PPCHECK_DEV_CORS=1 을 켰을 때만 허용한다(IA-53). 일반 실행은 화면과 API 가 같은 주소라 필요 없다.
CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"] if os.environ.get("PPCHECK_DEV_CORS") == "1" else []


@lru_cache(maxsize=None)
def thresholds() -> dict[str, Any]:
    return yaml.safe_load((DATA_DIR / "thresholds.yaml").read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def patterns() -> dict[str, Any]:
    """regex_patterns.yaml. phrases·refusal_disadvantage 안의 <<이름>> 은 phrase_parts 의 조각으로 바꾼다(없는 이름이면 KeyError). <<special_info>> 는 민감정보·고유식별정보·주민등록번호
    영역(areas)의 어휘다 — 영역 판정과 강조 대상 판정이 같은 어휘를 쓴다(SENSITIVE-VOCABULARY)."""
    data = yaml.safe_load((DATA_DIR / "regex_patterns.yaml").read_text(encoding="utf-8"))
    parts = {**data["phrase_parts"], "special_info": "|".join(pattern for name in ("rrn", "sensitive") for pattern in data["areas"][name]["patterns"])}
    for group in ("phrases", "refusal_disadvantage"):
        data[group] = {name: re.sub(r"<<(\w+)>>", lambda match: parts[match[1]], value) if isinstance(value, str) else value for name, value in data[group].items()}
    return data


@lru_cache(maxsize=None)
def review_scope() -> dict[str, Any]:
    """확인필요를 '동의서에서 확인할 것'과 '점검 안 함'으로 나누는 표(DOCUMENT-ONLY). 표시·집계에만 쓴다(services/review_scope.py)."""
    return yaml.safe_load((DATA_DIR / "review_scope.yaml").read_text(encoding="utf-8"))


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
TEMPLATE_VERSION = "consent-v6"

# 엔진 버전(외부 감사 S6-02, 2026-12-11 사용자 결정 ④): 판정을 만드는 코드 파일 내용의 해시. 기록만 하고 result_hash 에는 넣지 않는다
# (결정론 버전 5종은 그대로). 파일은 BACKEND_DIR 기준 상대 경로. services/ 의 모든 모듈은 두 목록 중 한쪽에 있어야 한다(tests/test_engine_version.py).
ENGINE_FILES: tuple[str, ...] = (
    "app/config.py",
    "app/services/case_router.py",
    "app/services/denial.py",
    "app/services/image_features.py",
    "app/services/layout_cluster.py",
    "app/services/ocr_provider.py",
    "app/services/pipeline.py",
    "app/services/rule_engine.py",
    "app/services/slot_detector.py",
    "app/services/textnorm.py",
)
# 판정을 바꾸지 않는 모듈(보고서·양호 HTML·지표·오프라인 실행 진입점)
NON_ENGINE_FILES: tuple[str, ...] = (
    "app/services/__init__.py",
    "app/services/accuracy.py",
    "app/services/html_remediator.py",
    "app/services/html_review.py",
    "app/services/offline.py",
    "app/services/report.py",
    "app/services/review_scope.py",
)
RUNTIME_PACKAGES: tuple[str, ...] = ("rapidocr", "onnxruntime", "opencv-python-headless", "numpy", "pillow")


def engine_version(base: Path | None = None, files: tuple[str, ...] = ENGINE_FILES, read=None) -> str:
    """`src-` + 엔진 파일(경로 + 내용)의 SHA-256 앞 12자리. 줄바꿈은 LF 로 맞춘 뒤 계산한다(Windows 체크아웃의 CRLF 차이를 없앰).
    read(rel) 를 주면 파일 대신 그 함수로 바이트를 읽는다(감사 묶음이 기준 커밋에서 계산할 때)."""
    base = base or BACKEND_DIR
    digest = hashlib.sha256()
    for rel in sorted(files):
        data = read(rel) if read else (base / rel).read_bytes()
        digest.update(rel.encode("utf-8") + b"\0" + data.replace(b"\r\n", b"\n") + b"\0")
    return "src-" + digest.hexdigest()[:12]


ENGINE_VERSION: str = engine_version()


def runtime_versions() -> dict[str, str | None]:
    """실제 설치된 패키지 버전(기록만, result_hash 미포함). 설치되지 않은 패키지는 None."""
    from importlib.metadata import PackageNotFoundError, version

    out: dict[str, str | None] = {"python": platform.python_version()}
    for name in RUNTIME_PACKAGES:
        try:
            out[name] = version(name)
        except PackageNotFoundError:
            out[name] = None
    return out
