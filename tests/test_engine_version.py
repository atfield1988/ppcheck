"""결정론 버전 기록 보강(외부 감사 S6-02, 2026-12-11 사용자 결정 ④, 설계안 2 승인 2026-12-12). OCR 없음.

원리(유형 ID ENG-VER):
- ENG-VER-01 engine_version 은 엔진 파일(판정을 만드는 코드) 내용의 해시다 — 같은 내용이면 같은 값, 줄바꿈(CRLF/LF)만 다르면 같은 값, 1바이트라도 바뀌면 다른 값.
- ENG-VER-02 backend/app/services 의 모든 모듈은 엔진·비엔진 중 한쪽으로 분류돼 있어야 한다(새 모듈이 조용히 빠지지 않게).
- ENG-VER-03 규칙만 다시 평가하면(corrections·수동 슬롯) 버전 칸은 실제 계산에 쓴 서버 버전으로 바뀐다(OCR 을 다시 하지 않으므로 ocr_model_version 은 그대로).
- ENG-VER-04 engine_version·runtime_versions 는 기록만 하고 result_hash 에 넣지 않는다(정규화 제외 목록에 명시). 이 값만 다른 두 분석의 해시는 같다.
- ENG-VER-05 실제 설치 패키지 버전(runtime_versions)과 OCR 모델 파일 대조를 기록한다. 모델 파일이 manifest 와 다르면 실패시키지 않고
  Analysis.notices 에 'OCR 모델 파일이 manifest와 다름 — 결정론 보장 안 됨'을 남기고 내부 보고서에 표시한다.
- ENG-VER-06 /meta·openapi·DB 마이그레이션·감사 묶음 매니페스트에 engine_version 이 있다.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import config, main
from app.services import ocr_provider, pipeline
from screens import standard_screen
from test_api_e2e import MISSING, ScreenOcr, analyse  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent
MISMATCH = "OCR 모델 파일이 manifest와 다름 — 결정론 보장 안 됨"


def write_engine(base: Path, files, text: str = "x = 1\n") -> None:
    for index, rel in enumerate(files):
        path = base / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((f"# {index}\n" + text).encode("utf-8"))


def test_ENG_VER_01_content_hash(tmp_path):
    files = config.ENGINE_FILES
    a, b, c = tmp_path / "a", tmp_path / "b", tmp_path / "c"
    write_engine(a, files)
    write_engine(b, files)
    for rel in files:  # b: 줄바꿈만 CRLF
        path = b / rel
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    write_engine(c, files)
    (c / files[-1]).write_bytes((c / files[-1]).read_bytes() + b" ")
    first = config.engine_version(a)
    assert first.startswith("src-") and len(first) == 16
    assert first == config.engine_version(a) == config.engine_version(b)
    assert config.engine_version(c) != first
    assert config.ENGINE_VERSION == config.engine_version()


def test_ENG_VER_02_every_service_module_classified():
    services = {path.relative_to(config.BACKEND_DIR).as_posix() for path in (config.BACKEND_DIR / "app" / "services").glob("*.py")}
    engine, other = set(config.ENGINE_FILES), set(config.NON_ENGINE_FILES)
    assert not engine & other
    assert services <= engine | other, sorted(services - engine - other)
    assert all((config.BACKEND_DIR / rel).is_file() for rel in engine | other)
    assert {"app/services/rule_engine.py", "app/services/case_router.py", "app/services/slot_detector.py", "app/services/layout_cluster.py", "app/services/image_features.py"} <= engine
    assert "app/services/report.py" in other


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


def first_text_region(client, analysis_id):
    return next(r for r in client.get(f"/api/v1/analyses/{analysis_id}/regions", params={"limit": 500}).json()["data"] if r["kind"] == "text")


def test_ENG_VER_03_rerun_records_versions_used(client, ocr):
    from app.database import SessionLocal
    from app.models import domain as m

    _, fresh = analyse(client, ocr, [standard_screen()])
    _, stale = analyse(client, ocr, [standard_screen()])
    with SessionLocal() as session:
        row = session.get(m.Analysis, stale)
        row.rule_version, row.pattern_version, row.threshold_version, row.mapping_version, row.engine_version = "0.0.1", "0.0.2", "0.0.3", "0.0.4", "src-000000000000"
        session.commit()
    for analysis_id in (fresh, stale):
        region = first_text_region(client, analysis_id)
        response = client.post(f"/api/v1/analyses/{analysis_id}/corrections", json={"region_id": region["id"], "patch": {"text": region["text"]}, "rerun_rules": True})
        assert response.status_code == 202, response.text
    a, b = (client.get(f"/api/v1/analyses/{analysis_id}").json() for analysis_id in (fresh, stale))
    assert (b["rule_version"], b["pattern_version"], b["threshold_version"], b["mapping_version"], b["engine_version"]) == (
        config.RULE_VERSION, config.PATTERN_VERSION, config.THRESHOLD_VERSION, config.MAPPING_VERSION, config.ENGINE_VERSION)
    assert b["ocr_model_version"] == a["ocr_model_version"] == ocr.version
    assert a["result_hash"] == b["result_hash"]


def test_ENG_VER_04_recorded_but_not_hashed(client, ocr, monkeypatch):
    _, first = analyse(client, ocr, [standard_screen()])
    monkeypatch.setattr(config, "ENGINE_VERSION", "src-ffffffffffff")
    monkeypatch.setattr(config, "runtime_versions", lambda: {"python": "0.0.0", "numpy": "0.0.0"})
    _, second = analyse(client, ocr, [standard_screen()])
    a, b = (client.get(f"/api/v1/analyses/{analysis_id}").json() for analysis_id in (first, second))
    assert a["engine_version"] != b["engine_version"] == "src-ffffffffffff"
    assert a["runtime_versions"] != b["runtime_versions"]
    assert a["result_hash"] == b["result_hash"]
    assert {"engine_version", "runtime_versions"} <= pipeline.EXCLUDED_FROM_HASH
    # engine_version 만 다른 두 분석(runtime 은 같음)
    same_runtime = {key: value for key, value in a["runtime_versions"].items() if key != "model_files"}
    monkeypatch.setattr(config, "runtime_versions", lambda: dict(same_runtime))
    _, third = analyse(client, ocr, [standard_screen()])
    c = client.get(f"/api/v1/analyses/{third}").json()
    assert c["engine_version"] != a["engine_version"] and c["runtime_versions"] == a["runtime_versions"] and c["result_hash"] == a["result_hash"]


def test_ENG_VER_05_runtime_versions_recorded(client, ocr):
    _, analysis_id = analyse(client, ocr, [standard_screen()])
    runtime = client.get(f"/api/v1/analyses/{analysis_id}").json()["runtime_versions"]
    from importlib.metadata import version
    assert runtime["python"] and runtime["numpy"] == version("numpy") and runtime["onnxruntime"] == version("onnxruntime") and runtime["rapidocr"] == version("rapidocr")
    assert set(runtime) >= {"python", "rapidocr", "onnxruntime", "opencv-python-headless", "numpy", "pillow", "model_files"}
    assert runtime["model_files"] is None  # 가짜 OCR 은 모델 파일이 없다
    assert not client.get(f"/api/v1/analyses/{analysis_id}").json()["notices"]


def fake_models(tmp_path: Path, tamper: bool) -> Path:
    models = tmp_path / "models"
    models.mkdir()
    files = {}
    for name in ocr_provider.MODEL_FILES.values():
        (models / name).write_bytes(name.encode("utf-8"))
        files[name] = hashlib.sha256(name.encode("utf-8")).hexdigest()
    if tamper:
        (models / next(iter(files))).write_bytes(b"changed")
    (models / "manifest.json").write_text(json.dumps({"files": files, "rapidocr": "3.10.0", "onnxruntime": "1.32.0"}), encoding="utf-8")
    return models


@pytest.mark.parametrize("tamper,expected", [(False, "match"), (True, "mismatch")])
def test_ENG_VER_05_model_files_checked_against_manifest(tmp_path, tamper, expected):
    provider = ocr_provider.RapidOcrProvider(models_dir=fake_models(tmp_path, tamper))
    assert provider.model_files_status() == expected


def test_ENG_VER_05_model_mismatch_notice(client, ocr, monkeypatch):
    monkeypatch.setattr(type(ocr), "model_files_status", lambda self: "mismatch", raising=False)
    _, analysis_id = analyse(client, ocr, [standard_screen()])
    analysis = client.get(f"/api/v1/analyses/{analysis_id}").json()
    assert analysis["runtime_versions"]["model_files"] == "mismatch"
    notices = [n for n in analysis["notices"] if n["code"] == "ocr_model_mismatch"]
    assert len(notices) == 1 and notices[0]["message"] == MISMATCH and notices[0]["page_index"] is None
    assert MISMATCH in client.get(f"/api/v1/analyses/{analysis_id}/report").text
    monkeypatch.setattr(type(ocr), "model_files_status", lambda self: "match", raising=False)
    _, ok = analyse(client, ocr, [standard_screen()])
    assert not client.get(f"/api/v1/analyses/{ok}").json()["notices"] and MISMATCH not in client.get(f"/api/v1/analyses/{ok}/report").text


def test_ENG_VER_06_meta_openapi_migration(client, tmp_path):
    meta = client.get("/api/v1/meta").json()
    assert meta["engine_version"] == config.ENGINE_VERSION and meta["runtime_versions"]["python"]
    import yaml
    spec = yaml.safe_load((ROOT / "docs" / "openapi.yaml").read_text(encoding="utf-8"))
    analysis = spec["components"]["schemas"]["Analysis"]["properties"]
    assert {"engine_version", "runtime_versions"} <= set(analysis)
    # DB 마이그레이션: 예전 DB 에는 두 컬럼이 없다 → NULL 로 추가
    from test_db_migration import columns, make_old_db
    from app.database import migrate_database
    db = tmp_path / "app.db"
    make_old_db(db)
    connection = sqlite3.connect(db)
    connection.execute("ALTER TABLE analyses DROP COLUMN engine_version")
    connection.execute("ALTER TABLE analyses DROP COLUMN runtime_versions")
    connection.commit()
    connection.close()
    assert migrate_database(db, tmp_path / "backups") is not None
    assert {"engine_version", "runtime_versions"} <= set(columns(db, "analyses"))


def test_ENG_VER_06_audit_pack_manifest_engine_version():
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_audit_pack

    def read(path: str) -> bytes:
        return (ROOT / path).read_bytes()
    assert build_audit_pack.versions(read)["(기록) engine_version"] == config.ENGINE_VERSION
