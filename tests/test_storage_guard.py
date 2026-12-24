"""저장 폴더를 정하지 않은 디버그·측정 스크립트는 실행을 거부한다(2026-12-24 사용자 지시). 앱 서버(run.py → uvicorn)는 그대로 실제 저장 폴더를 쓴다.

원리(STORAGE-GUARD): 저장 폴더를 여는 곳(app/database.py) 하나에서 막는다 — 저장소 밖에서 임시로 쓴 스크립트도 app 을 불러오는 순간 걸린다.
배경: 디버그 스크립트가 PPCHECK_STORAGE_DIR 없이 app.main 을 불러와 실제 DB 의 칸을 늘리고 시험 프로젝트 60개를 만들었다.
이 시험은 backend·scripts 를 임시 폴더에 복사해 돌린다 — 막는 코드가 없어져도 실제 backend/storage 를 건드리지 않는다.
"""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

import pytest

MEASURES = ["measure_accuracy.py", "measure_contrast.py", "review_sheet.py", "score_eval4.py", "score_eval5.py", "snapshot_blocks.py", "build_measurement_table.py"]


@pytest.fixture(scope="module")
def copy(repo_root, tmp_path_factory):
    root = tmp_path_factory.mktemp("guard")
    for name in ("backend/app", "backend/data", "backend/templates", "scripts"):   # 실제 저장 폴더와 OCR 모델은 복사하지 않는다
        shutil.copytree(repo_root / name, root / name, ignore=shutil.ignore_patterns("__pycache__"))
    return root


def run(copy, args, storage=None):
    env = {key: value for key, value in os.environ.items() if key != "PPCHECK_STORAGE_DIR"}
    env |= {"PYTHONPATH": str(copy / "backend"), "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"} | ({"PPCHECK_STORAGE_DIR": str(storage)} if storage else {})
    return subprocess.run([sys.executable, *args], cwd=copy, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)


@pytest.mark.parametrize("module", ["app.main", "app.database", "app.services.pipeline", "app.services.offline"])
def test_STORAGE_GUARD_ad_hoc_script_is_refused(copy, module):
    result = run(copy, ["-c", f"import {module}; print('loaded')"])
    assert result.returncode != 0 and "loaded" not in result.stdout and "PPCHECK_STORAGE_DIR" in result.stderr
    assert not (copy / "backend" / "storage").exists()


@pytest.mark.parametrize("script", MEASURES)
def test_STORAGE_GUARD_measuring_script_is_refused(copy, script):
    result = run(copy, [f"scripts/{script}", "--help"])
    assert result.returncode != 0 and "usage" not in result.stdout and "PPCHECK_STORAGE_DIR" in result.stderr
    assert not (copy / "backend" / "storage").exists()


@pytest.mark.parametrize("script", MEASURES)
def test_STORAGE_GUARD_measuring_script_runs_with_its_own_folder(copy, script, tmp_path):
    result = run(copy, [f"scripts/{script}", "--help"], storage=tmp_path / "own")
    assert result.returncode == 0 and "usage" in result.stdout, result.stderr[-500:]
    assert not (copy / "backend" / "storage").exists()


def test_STORAGE_GUARD_app_server_keeps_the_real_folder(repo_root, copy, tmp_path):
    """run.py 가 띄우는 명령(python -m uvicorn app.main:app, backend 폴더에서)은 환경 변수 없이 backend/storage 를 쓴다."""
    launcher = (repo_root / "run.py").read_text(encoding="utf-8")
    assert '"-m", "uvicorn", "app.main:app"' in launcher and "PPCHECK_STORAGE_DIR" not in launcher
    app = tmp_path / "app"
    shutil.copytree(copy / "backend", app / "backend", ignore=shutil.ignore_patterns("storage"))
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = {key: value for key, value in os.environ.items() if key != "PPCHECK_STORAGE_DIR"} | {"PYTHONDONTWRITEBYTECODE": "1"}
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)], cwd=app / "backend", env=env,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(120):
            assert server.poll() is None, "서버가 시작하지 못함"
            try:
                assert urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=1).status == 200
                break
            except OSError:
                time.sleep(0.25)
        else:
            pytest.fail("서버가 응답하지 않음")
        assert (app / "backend" / "storage" / "app.db").is_file()
    finally:
        server.terminate()
        server.wait(timeout=20)
