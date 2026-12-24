"""도구를 한 번 더 실행했을 때(2026-12-24 사용자 지시 묶음 10-4, 감사 IA-82).

원리(SECOND-START):
- 이미 이 도구가 실행 중이면 브라우저만 열고 끝낸다. 다른 프로그램이 포트를 쓰면 서버를 띄우지 않고 따로 안내한다.
- 한 저장 폴더는 서버 하나만 쓴다. 서버는 저장 폴더를 잠그고, 잠그지 못하면 분석 기록을 건드리기 전에 멈춘다 — 다른 포트나 다른 명령으로 띄워도 같다.
  서버가 갑자기 꺼지면 운영체제가 잠금을 풀어, 다음 실행이 중단된 분석을 정리한다.
"""
from __future__ import annotations

import importlib.util
import json
import os
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@pytest.fixture()
def launcher(repo_root, monkeypatch):
    """run.py 를 불러오고 서버 실행·브라우저 열기를 대역으로 바꾼다."""
    spec = importlib.util.spec_from_file_location("ppcheck_run", repo_root / "run.py")
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)
    seen = SimpleNamespace(run=run, started=[], opened=[])
    monkeypatch.setattr(run, "check", lambda: [])
    monkeypatch.setattr(run.subprocess, "run", lambda args, **_: seen.started.append(args))
    monkeypatch.setattr(run.webbrowser, "open", lambda url: seen.opened.append(url))

    def start(port: int, *extra: str) -> int:
        monkeypatch.setattr(sys, "argv", ["run.py", "--port", str(port), *extra])
        try:
            run.main()
        except SystemExit as stop:
            return int(stop.code or 0)
        return 0

    seen.start = start
    return seen


@pytest.fixture()
def server_on_port():
    """server_on_port(응답 상태, 본문): 127.0.0.1 의 빈 포트에서 그대로 답하는 HTTP 서버를 띄우고 포트를 돌려준다."""
    servers = []

    def begin(status: int, body: bytes) -> int:
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return server.server_port

    yield begin
    for server in servers:
        server.shutdown()
        server.server_close()


OURS = json.dumps({"status": "ok", "mode": "pattern-only"}).encode()


def test_SECOND_START_opens_the_browser_only(launcher, server_on_port, capsys):
    port = server_on_port(200, OURS)
    assert launcher.start(port) == 0
    assert launcher.opened == [f"http://127.0.0.1:{port}"] and launcher.started == [] and "이미 실행 중" in capsys.readouterr().out


def test_SECOND_START_without_browser_option(launcher, server_on_port):
    assert launcher.start(server_on_port(200, OURS), "--no-browser") == 0
    assert launcher.opened == [] and launcher.started == []


OTHERS = {"없는 주소라고 답함": (404, b"not found"), "다른 도구의 상태": (200, b'{"status": "ok"}'), "글자만 답함": (200, b"OK"), "목록으로 답함": (200, b"[]")}


@pytest.mark.parametrize("name", OTHERS)
def test_SECOND_START_other_program_on_the_port_is_explained(launcher, server_on_port, capsys, name):
    port = server_on_port(*OTHERS[name])
    assert launcher.start(port) == 1
    out = capsys.readouterr().out
    assert launcher.opened == [] and launcher.started == [] and f"{port}번 포트" in out and "다른 프로그램" in out and "--port" in out


def test_SECOND_START_silent_program_on_the_port(launcher, monkeypatch, capsys):
    monkeypatch.setattr(launcher.run, "HEALTH_TIMEOUT", 0.3, raising=False)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        assert launcher.start(listener.getsockname()[1]) == 1
    assert launcher.started == [] and "다른 프로그램" in capsys.readouterr().out


def test_SECOND_START_free_port_starts_the_server(launcher):
    port = free_port()
    assert launcher.start(port, "--no-browser") == 0
    assert len(launcher.started) == 1 and launcher.started[0][-1] == str(port) and "uvicorn" in launcher.started[0]


# ---- 실제 프로세스 ------------------------------------------------------------------------------------------

class Tool:
    def __init__(self, root, storage) -> None:
        self.root, self.running = root, []
        self.db = storage / "app.db"
        self.env = {**os.environ, "PPCHECK_STORAGE_DIR": str(storage), "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}

    def uvicorn(self, port: int) -> subprocess.Popen:
        process = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)], cwd=self.root / "backend", env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.running.append(process)
        return process

    def serve(self) -> tuple[subprocess.Popen, int]:
        port = free_port()
        process = self.uvicorn(port)
        for _ in range(240):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=1).read()
                return process, port
            except OSError:
                assert process.poll() is None, process.stdout.read().decode("utf-8", "replace")[-1500:]
                time.sleep(0.25)
        raise AssertionError("서버가 뜨지 않음")

    def begin_analysis(self) -> None:
        with sqlite3.connect(self.db, timeout=10) as db:
            db.execute("INSERT INTO projects (id, name, service_name, document_type, actor_role, age_group, created_at) VALUES ('p', '이름', '', 'auto', 'unknown', 'unknown', '2026-12-24')")
            db.execute("INSERT INTO analyses (id, project_id, status, rule_version, pattern_version, threshold_version, stitch_images, pages, created_at) VALUES ('a', 'p', 'running', '1', '1', '1', 1, '[]', '2026-12-24')")
        db.close()

    def status(self) -> str:
        db = sqlite3.connect(self.db, timeout=10)
        try:
            return db.execute("SELECT status || ':' || coalesce(error_code, '') FROM analyses").fetchone()[0]
        finally:
            db.close()


@pytest.fixture()
def tool(repo_root, tmp_path):
    made = Tool(repo_root, tmp_path)
    yield made
    for process in made.running:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=20)
        process.stdout.close()


def test_SECOND_START_does_not_touch_the_running_analysis(tool, repo_root):
    _, port = tool.serve()
    tool.begin_analysis()
    again = subprocess.run([sys.executable, str(repo_root / "run.py"), "--port", str(port), "--no-browser"], env=tool.env, capture_output=True, timeout=90)
    assert again.returncode == 0 and "이미 실행 중" in again.stdout.decode("utf-8", "replace")
    assert tool.status() == "running:"
    urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=5).read()   # 먼저 띄운 서버는 그대로다


@pytest.mark.parametrize("same_port", [True, False], ids=["같은 포트", "다른 포트"])
def test_SECOND_START_server_command_does_not_touch_it_either(tool, same_port):
    _, port = tool.serve()
    tool.begin_analysis()
    second = tool.uvicorn(port if same_port else free_port())
    out = second.communicate(timeout=90)[0].decode("utf-8", "replace")
    assert second.returncode != 0 and "이미 실행 중" in out
    assert tool.status() == "running:"


def test_SECOND_START_after_a_crash_cleans_up(tool):
    first, _ = tool.serve()
    tool.begin_analysis()
    first.kill()
    first.wait(timeout=20)
    tool.serve()
    assert tool.status() == "failed:interrupted"
