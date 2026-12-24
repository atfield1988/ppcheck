"""이 PC 의 화면에서만 쓰게 하는 접속 제한(2026-12-24 사용자 지시 묶음 10-1, 감사 IA-04·24·41·53).

원리:
- LOCAL-HOST: Host 가 127.0.0.1·localhost 가 아니면 어떤 경로든 400 이다. 다른 이름을 이 PC 의 주소로 바꿔치기한 웹페이지가 캡처와 판정을 읽지 못한다.
- NO-DOCS: 외부 사이트의 스크립트·글꼴을 부르는 /docs·/redoc 을 두지 않는다(런타임 네트워크 호출 금지).
- PATH-BEFORE-RESOLVE: 화면 제공 경로는 경로 계산(resolve) 전에 역슬래시·콜론·'/' 시작을 거른다. Windows 에서는 경로 계산만 해도 네트워크 공유에 접속한다.
  시험은 실제로 접속하지 않는다 — resolve·is_file 을 대역으로 바꿔 불리지 않는지 본다.
- DEV-CORS: 개발 서버(5173)의 요청은 개발용 환경 변수 PPCHECK_DEV_CORS=1 을 켰을 때만 허용한다.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import main

LOCAL = "http://127.0.0.1"
FOREIGN = ["attacker.example", "attacker.example:8000", "127.0.0.1.attacker.example", "localhost.attacker.example", "testserver", "192.168.0.10:8000", "[::1]:8000", ""]
PATHS = ["/healthz", "/api/v1/projects", "/api/v1/meta", "/", "/uploads/none.png", "/openapi.json"]


@pytest.fixture()
def web():
    with TestClient(main.app, base_url=LOCAL, raise_server_exceptions=False) as client:
        yield client


@pytest.mark.parametrize("host", FOREIGN)
def test_LOCAL_HOST_other_names_are_refused_everywhere(web, host):
    for path in PATHS:
        response = web.get(path, headers={"Host": host})
        assert response.status_code == 400, (host, path)
        assert response.headers["content-type"] == "application/problem+json" and response.json()["title"] == "invalid_host"
    assert web.post("/api/v1/projects", headers={"Host": host}, json={"name": "이름", "service_name": "", "document_type": "auto"}).status_code == 400


@pytest.mark.parametrize("host", ["127.0.0.1", "127.0.0.1:8000", "localhost", "localhost:5173", "LocalHost:8010"])
def test_LOCAL_HOST_this_pc_is_accepted(web, host):
    assert web.get("/healthz", headers={"Host": host}).status_code == 200


def test_LOCAL_HOST_test_name_is_not_allowed_in_the_app(repo_root):
    source = (repo_root / "backend" / "app" / "main.py").read_text(encoding="utf-8") + (repo_root / "backend" / "app" / "config.py").read_text(encoding="utf-8")
    assert "testserver" not in source


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/docs/oauth2-redirect"])
def test_NO_DOCS_pages_that_call_other_sites_are_gone(web, path):
    response = web.get(path)
    assert response.status_code == 404 and "cdn" not in response.text and "fonts.googleapis" not in response.text


def screen_app(tmp_path) -> TestClient:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>app</title>", encoding="utf-8")
    (dist / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    target = FastAPI(docs_url=None, redoc_url=None)
    main.mount_frontend(target, dist)
    return TestClient(target, base_url=LOCAL, raise_server_exceptions=False)


OUTSIDE = ["/%5C%5Cshare.example%5Cpublic%5Ca.png", "/%2F%2Fshare.example/public/a.png", "/x/%5C%5Cshare.example%5Cpublic", "/%5C%5C%3F%5CUNC%5Cshare.example%5Cpublic", "/C:/Windows/win.ini", "/C%3Aa.txt",
           "/%5Cshare.example", "/favicon.svg%3Astream"]


@pytest.mark.parametrize("path", OUTSIDE)
def test_PATH_BEFORE_RESOLVE_never_touches_the_path(tmp_path, monkeypatch, path):
    web, touched = screen_app(tmp_path), []
    monkeypatch.setattr(Path, "resolve", lambda self, strict=False: touched.append(str(self)) or self)
    monkeypatch.setattr(Path, "is_file", lambda self, **_: touched.append(str(self)) or False)
    response = web.get(path)
    assert touched == [], touched
    assert response.status_code == 404 and "<!doctype html>" not in response.text


def test_PATH_BEFORE_RESOLVE_screen_paths_still_work(tmp_path):
    web = screen_app(tmp_path)
    assert web.get("/").text.startswith("<!doctype html>") and web.get("/projects/abc").text.startswith("<!doctype html>")
    assert web.get("/favicon.svg").text == "<svg/>" and web.get("/assets/app.js").text == "console.log(1)"


@pytest.mark.parametrize("path", ["/uploads/%5C%5Cshare.example%5Cpublic%5Ca.png", "/uploads/x/%5C%5Cshare.example%5Cpublic", "/uploads/%2F%2Fshare.example/a.png"])
def test_PATH_BEFORE_RESOLVE_capture_folder_never_touches_a_share(web, monkeypatch, path):
    """대조: 캡처 제공(/uploads)은 웹 틀이 먼저 거른다. 버전을 올려 이 성질이 없어지면 알아채려고 둔다."""
    real, touched = os.path.realpath, []

    def watched(value, **kwargs):
        if "share.example" in str(value):
            touched.append(str(value))
            return str(value)
        return real(value, **kwargs)

    monkeypatch.setattr(os.path, "realpath", watched)
    assert web.get(path).status_code == 404
    assert not [value for value in touched if value.startswith(("\\\\", "//"))], touched


ASK = "from fastapi.testclient import TestClient; from app.main import app; c = TestClient(app, base_url='http://127.0.0.1'); print('허용', c.get('/healthz', headers={'Origin': '%s'}).headers.get('access-control-allow-origin'))"


@pytest.mark.parametrize("origin", ["http://localhost:5173", "http://127.0.0.1:5173", "http://attacker.example"])
def test_DEV_CORS_is_off_in_a_normal_run(web, origin):
    assert "access-control-allow-origin" not in web.get("/healthz", headers={"Origin": origin}).headers
    preflight = web.options("/api/v1/projects", headers={"Origin": origin, "Access-Control-Request-Method": "DELETE"})
    assert "access-control-allow-origin" not in preflight.headers


@pytest.mark.parametrize("value,origin,allowed", [("1", "http://localhost:5173", True), ("1", "http://attacker.example", False), ("", "http://localhost:5173", False), ("0", "http://localhost:5173", False)])
def test_DEV_CORS_needs_the_development_variable(repo_root, tmp_path, value, origin, allowed):
    env = {**os.environ, "PPCHECK_DEV_CORS": value, "PPCHECK_STORAGE_DIR": str(tmp_path), "PYTHONPATH": str(repo_root / "backend"), "PYTHONIOENCODING": "utf-8"}
    out = subprocess.run([sys.executable, "-c", ASK % origin], env=env, cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert out.stdout.strip() == f"허용 {origin if allowed else None}", out.stderr[-500:]
