#!/usr/bin/env python3
"""검수 도구 실행기. 준비 상태를 점검하고 서버를 띄운 뒤 브라우저를 연다.

    python run.py            # http://127.0.0.1:8000
    python run.py --port 8010 --no-browser

필요한 준비(처음 한 번): pip install -r backend/requirements.txt, python scripts/fetch_ocr_models.py,
python scripts/import_isms_p_xlsx.py, (화면) cd frontend && npm ci && npm run build
"""
from __future__ import annotations

import argparse
import http.client
import json
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / "backend" / "models"
CATALOG = ROOT / "backend" / "data" / "privacy_compliance_rule_catalog_v1.1.json"
DIST = ROOT / "frontend" / "dist" / "index.html"
HOST = "127.0.0.1"
HEALTH_TIMEOUT = 10.0   # 분석 중에는 답이 늦을 수 있다


def is_this_tool(port: int, timeout: float) -> bool:
    """그 포트에서 이 도구가 답하는가. 프록시 설정을 타지 않게 직접 연결한다."""
    connection = http.client.HTTPConnection(HOST, port, timeout=timeout)
    try:
        connection.request("GET", "/healthz")
        body = json.loads(connection.getresponse().read(1000))
        return isinstance(body, dict) and body.get("status") == "ok" and body.get("mode") == "pattern-only"
    except (OSError, http.client.HTTPException, ValueError):
        return False
    finally:
        connection.close()


def port_state(port: int) -> str:
    """free(비어 있음) · ours(이 도구가 실행 중) · other(다른 프로그램이 씀)."""
    try:
        socket.create_connection((HOST, port), timeout=0.5).close()
    except OSError:
        try:
            with socket.socket() as probe:   # 듣고 있지 않아도 잡아 둔 포트가 있다
                probe.bind((HOST, port))
            return "free"
        except OSError:
            return "other"
    return "ours" if is_this_tool(port, HEALTH_TIMEOUT) else "other"


def check() -> list[str]:
    problems = []
    if sys.version_info < (3, 12):
        problems.append(f"Python 3.12 이상이 필요합니다(현재 {sys.version.split()[0]}).")
    try:
        import fastapi, rapidocr, uvicorn  # noqa: F401
    except ImportError as error:
        problems.append(f"패키지가 설치되지 않았습니다({error.name}). pip install -r backend/requirements.txt")
    manifest = MODELS / "manifest.json"
    if not manifest.is_file() or any(not (MODELS / name).is_file() for name in json.loads(manifest.read_text(encoding="utf-8")).get("files", {})):
        problems.append("OCR 모델이 없습니다. python scripts/fetch_ocr_models.py (인터넷이 없는 PC에는 다른 PC의 backend/models 폴더를 복사)")
    if not CATALOG.is_file():
        problems.append("규칙 카탈로그 v1.1이 없습니다. python scripts/import_isms_p_xlsx.py")
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    url = f"http://{HOST}:{args.port}"
    state = port_state(args.port)
    if state == "ours":   # 서버를 또 띄우지 않는다: 두 번째 서버는 진행 중인 분석을 중단된 것으로 본다(IA-82)
        print(f"검수 도구가 이미 실행 중입니다: {url}")
        if not args.no_browser:
            webbrowser.open(url)
        return
    if state == "other":
        print(f"{args.port}번 포트를 다른 프로그램이 쓰고 있어 실행하지 않았습니다. 그 프로그램을 끄거나 다른 포트로 실행하세요. 예: python run.py --port {args.port + 10}")
        sys.exit(1)
    problems = check()
    if problems:
        print("실행 준비가 끝나지 않았습니다:")
        for problem in problems:
            print(" -", problem)
        sys.exit(1)
    if not DIST.is_file():
        print("화면 빌드(frontend/dist)가 없어 API만 실행합니다. 화면: cd frontend && npm ci && npm run build")
    if not args.no_browser and DIST.is_file():
        def open_when_ready() -> None:
            for _ in range(60):
                if is_this_tool(args.port, 1):
                    webbrowser.open(url)
                    return
                time.sleep(0.5)
        threading.Thread(target=open_when_ready, daemon=True).start()
    print(f"검수 도구: {url}  (종료: Ctrl+C)")
    subprocess.run([sys.executable, "-m", "uvicorn", "app.main:app", "--host", HOST, "--port", str(args.port)], cwd=ROOT / "backend", check=False)


if __name__ == "__main__":
    main()
