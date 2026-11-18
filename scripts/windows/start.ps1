# 검수 도구 실행: http://127.0.0.1:8000 을 브라우저로 연다. 종료는 이 창에서 Ctrl+C.
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$venvPy = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) { throw "먼저 scripts\windows\setup.cmd 를 실행하세요." }
$env:PYTHONUTF8 = "1"
& $venvPy (Join-Path $Root "run.py") @args
