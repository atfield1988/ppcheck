# 처음 한 번 실행: 가상환경, 패키지, OCR 모델, 규칙 카탈로그, 화면 빌드를 준비한다.
# 사용: 탐색기에서 scripts\windows\setup.cmd 더블클릭, 또는 PowerShell에서 .\scripts\windows\setup.ps1
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $Root

function Get-PythonCommand {
    # py 런처(3.12 → 3.13)를 먼저, 없으면 PATH 의 python 을 쓴다. 반환: @(실행파일, 앞 인자...)
    $candidates = @(@("py", "-3.12"), @("py", "-3.13"), @("python"))
    foreach ($candidate in $candidates) {
        $exe = $candidate[0]
        $pre = @($candidate | Select-Object -Skip 1)
        if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
        $version = & $exe @pre -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
        if ($LASTEXITCODE -eq 0 -and @("3.12", "3.13") -contains "$version".Trim()) { return ,$candidate }
    }
    return $null
}

$py = Get-PythonCommand
if (-not $py) { throw "Python 3.12 또는 3.13이 필요합니다. https://www.python.org 에서 설치(설치 화면에서 'Add python.exe to PATH' 선택)한 뒤 다시 실행하세요." }
$pyExe = $py[0]
$pyPre = @($py | Select-Object -Skip 1)

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "[1/5] 가상환경 만드는 중"
    & $pyExe @pyPre -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "가상환경을 만들지 못했습니다." }
}
$venvPy = Join-Path $Root ".venv\Scripts\python.exe"
$env:PYTHONUTF8 = "1"

Write-Host "[2/5] 패키지 설치"
& $venvPy -m pip install --upgrade pip
& $venvPy -m pip install -r backend\requirements.txt
if ($LASTEXITCODE -ne 0) { throw "패키지 설치에 실패했습니다." }

Write-Host "[3/5] OCR 모델 내려받기(인터넷 필요, 약 21MB)"
& $venvPy scripts\fetch_ocr_models.py
if ($LASTEXITCODE -ne 0) { throw "OCR 모델을 내려받지 못했습니다. 인터넷이 없는 PC라면 다른 PC의 backend\models 폴더를 복사하세요." }

Write-Host "[4/5] 규칙 카탈로그 생성"
& $venvPy scripts\import_isms_p_xlsx.py
if ($LASTEXITCODE -ne 0) { throw "규칙 카탈로그를 만들지 못했습니다." }

Write-Host "[5/5] 화면 빌드"
if (Get-Command npm -ErrorAction SilentlyContinue) {
    Push-Location frontend
    try {
        npm ci
        if ($LASTEXITCODE -ne 0) { throw "npm ci 실패" }
        npm run build
        if ($LASTEXITCODE -ne 0) { throw "화면 빌드 실패" }
    } finally { Pop-Location }
} else {
    Write-Warning "Node.js(npm)가 없어 화면 빌드를 건너뜁니다. https://nodejs.org 에서 LTS를 설치한 뒤 이 스크립트를 다시 실행하세요."
}
Write-Host "준비 완료. 실행: scripts\windows\start.cmd 더블클릭"
