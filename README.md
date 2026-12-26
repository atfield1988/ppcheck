# 개인정보 동의문 패턴 점검 도구

동의 화면 캡처(PNG/JPG)를 OCR과 픽셀 계측, 정규식 규칙으로 분석해 72개 점검 규칙과 ISMS-P 세부점검항목 상태를 보여 주고, 표준 양호 HTML 초안을 만든다. 생성형 AI와 외부 서비스를 쓰지 않으며 `127.0.0.1`에서만 동작한다.

판정 기준 카탈로그는 개발용 초안이다(법무·CPO 승인 전). 결과는 검토자의 판단을 돕는 후보이며 최종 판정이 아니다.

## 설치와 실행 (Windows 11)

준비물: Python 3.12 또는 3.13(python.org 설치본, `py` 런처 포함), Node.js 20 이상(화면 빌드용).

1. 저장소 폴더의 `scripts\windows\setup.cmd`를 더블클릭한다. 가상환경(`.venv`)을 만들고 패키지 설치, OCR 모델 다운로드, 규칙 카탈로그 빌드, 화면 빌드를 차례로 한다. 처음 한 번만 하면 된다.
2. `scripts\windows\start.cmd`를 더블클릭하면 필요한 파일을 점검한 뒤 서버를 띄우고 브라우저에서 http://127.0.0.1:8000 을 연다. 끝낼 때는 창에서 Ctrl+C.

OCR 모델 다운로드(약 21MB)만 인터넷이 필요하다. 폐쇄망 PC에는 다른 PC에서 받은 `backend\models` 폴더와 `frontend\dist` 폴더를 복사한다(이 경우 Node.js가 없어도 된다). 포트를 바꾸려면 `start.cmd --port 8080`, 브라우저를 자동으로 열지 않으려면 `--no-browser`.

`.gitattributes`(줄바꿈 LF 고정)가 들어오기 전에 clone한 PC는 받아 둔 파일이 CRLF로 남아 있어 카탈로그가 커밋본과 달라진다. 저장소 폴더에서 `git rm --cached -r -q .` 후 `git reset --hard`로 다시 받는다(커밋하지 않은 수정은 사라지니 먼저 커밋하거나 백업한다).

### 캡처 올리기

원본 PNG 캡처를 그대로 올리세요. 메신저로 받은 이미지, JPG로 다시 저장하거나 크기를 줄인 이미지는 판정이 달라질 수 있습니다.

### 직접 실행 (PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
python scripts\fetch_ocr_models.py
python scripts\import_isms_p_xlsx.py
cd frontend; npm ci; npm run build; cd ..
python run.py
```

`run.py`는 Python 버전, 패키지, OCR 모델, 카탈로그, 화면 빌드를 확인하고 빠진 것이 있으면 무엇을 실행해야 하는지 알려 준 뒤 멈춘다. 도구가 이미 실행 중이면 브라우저만 열고 끝나고, 다른 프로그램이 8000번 포트를 쓰고 있으면 알려 주고 멈춘다(`python run.py --port 8010`처럼 포트를 바꿀 수 있다).

### 화면 개발

화면을 고치는 중이라면 백엔드(`cd backend; ..\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`)와 Vite 개발 서버(`cd frontend; npm run dev`, http://127.0.0.1:5173)를 따로 띄운다. 개발 서버는 `/api`·`/uploads`를 8000번으로 넘긴다. 5173번 화면에서 8000번을 직접 부르려면 백엔드를 띄우는 창에 `$env:PPCHECK_DEV_CORS = "1"`을 정한다(일반 실행에서는 허용하지 않는다).

## 저장된 내용 지우기

캡처와 판정은 이 PC의 `backend\storage` 폴더에만 있다. 화면에서 프로젝트를 삭제하면 캡처, 생성 HTML, 읽은 글자와 판정을 지운다. 다른 프로그램이 열어 둔 파일은 지우지 못할 수 있는데, 몇 개인지 화면에 알리고 다음에 도구를 시작할 때 다시 지운다. 분석 중인 프로젝트는 분석이 끝난 뒤에 지울 수 있다.

예전 DB 백업(`backend\storage\backups`)에는 지운 프로젝트의 내용이 남아 있을 수 있다. 백업은 도구가 DB의 구조를 바꾸기 전에 만든다. 도구를 끈 뒤 저장소 폴더에서 정리한다.

```powershell
.venv\Scripts\python scripts\clean_storage.py                    # 백업 목록만 보기
.venv\Scripts\python scripts\clean_storage.py --delete-backups   # 백업 지우기(확인을 받음)
.venv\Scripts\python scripts\clean_storage.py --vacuum           # DB의 빈 공간과 예전에 지운 글자의 흔적 정리(확인을 받음)
```

## 시범 적용

실제 화면으로 시험해 볼 때의 순서, 기록 방법, 멈추는 기준은 `docs/pilot/시범적용_안내.md`에 있다.

## 결과 내보내기

검수 화면의 'ISMS-P 결과' 탭에서 보고서(HTML)와 판정표(CSV)를 내려받는다. 두 가지가 있다.

- **내부 검토용**: 도구 판정에 검수 판정과 메모를 함께 적는다. 고객에게 보내지 않는다.
- **제출용**: 고객에게 전달하는 것이다. 검수 판정을 반영하고 내부 메모는 넣지 않는다. 검수 전 판정이 남아 있으면 받기 전에 건수를 알리고, 보고서에도 '검수 전'으로 표시한다. 판정 기준이 법무·CPO 승인 전이면 첫머리에 초안이라고 적는다.

보고서는 분석 정보(버전·결과 해시), 판정 요약, ISMS-P 항목별 상태, 위반·미흡 지적 사항(근거 좌표와 문구), 확인필요 사항(동의서에서 확인할 내용)을 담고 인쇄용 서식을 포함한다. CSV는 엑셀에서 한글이 깨지지 않도록 UTF-8 BOM으로 저장한다. 검수 판정을 기록했다면 보고서의 각 지적 사항과 CSV의 '검수 판정'·'검수 메모' 열에 함께 나오고, 도구 판정과 다른 항목은 보고서 4-1절에 따로 모인다. 글자나 Case를 고쳐 짝이 되는 판정이 없어진 검수 기록은 4-2절과 화면에 목록으로 나온다.

도구가 지적하지 않은 것을 새로 지적할 때는 판정 카드의 '제출용 사유'에 고객에게 보일 이유를 적는다. 비워 두면 제출용에는 판정만 나간다.

OCR이 자신 없게 읽은 줄은 '검수 작업면' 탭의 줄 목록에 'OCR 신뢰도 낮음'으로 표시되고, 원본 캡처의 그 자리가 함께 보인다. 글자가 같으면 **읽은 글자가 맞음**을 누르고, 다르면 고친다. 누르면 규칙을 다시 평가해 바뀐 판정을 알린다. 확인필요가 위반이나 미흡으로 바뀔 수도 있다. '확인 취소'로 되돌릴 수 있고, 강조와 체크 상태는 확인한 것으로 보지 않는다.

다시 분석하면 새 분석이 만들어지고, 검수 판정과 수정은 옮겨지지 않는다. 필요하면 먼저 내려받는다.

## 검수 판정으로 도구 보정하기

도구는 학습하지 않는다(생성형 AI·기계학습 미사용). 검수자의 판정은 **회귀 테스트의 기대값**으로 쌓이고, 도구가 그 판정과 다르면 테스트가 실패해 고칠 규칙이 드러난다. 규칙 수정은 사람(개발자)이 `regex_patterns.yaml`·`thresholds.yaml`·규칙 엔진에 반영한다.

웹 화면에서: 'ISMS-P 결과' 탭의 판정 카드마다 **검수 판정 기록**(도구 판정에 동의 또는 정정 + 근거)을 남기고, **검수 판정 내보내기**로 판정표 CSV를 받는다. 이후 3번부터 같다(캡처 이미지는 같은 파일명으로 `tests/fixtures/candidates/`에 둔다).

명령으로:

0. 저장 폴더 정하기(PowerShell 창마다 한 번): `$env:PPCHECK_STORAGE_DIR = "$env:TEMP\ppcheck-scripts"`. 분석·측정 스크립트는 이 값이 없으면 실행을 거부한다. 실제 저장 폴더(`backend/storage`)는 앱 서버(`start.cmd`, `run.py`)만 쓴다. 앱 서버를 띄울 창에는 이 값을 정하지 않는다.
1. 판정표 만들기: `python scripts/review_sheet.py tests/fixtures/candidates/*.png --output review.csv`
2. 엑셀에서 '검수 판정' 열을 채운다. 비우면 도구 판정에 동의, 다르면 위반/미흡/확인필요/적합/해당없음 중 하나. '메모'에 근거를 적는다.
3. 가져오기: `python scripts/import_review_sheet.py review.csv` → `tests/fixtures/real/judgments.yaml`에 기록되고 캡처가 `tests/fixtures/real/`로 옮겨진다.
4. `python -m pytest tests/test_judgments.py` — 실패한 줄이 도구와 판정이 다른 지점이다.

## 테스트

```powershell
python -m pytest
cd frontend; npm run build
```

## 구성

| 경로 | 내용 |
| --- | --- |
| `seed_data/` | 규칙 카탈로그 v1.0, ISMS-P 엑셀, 규칙→ISMS-P 매핑(초안) |
| `backend/data/` | 병합 카탈로그 v1.1, 패턴 사전·규칙 점검 정의, 임계값 |
| `backend/app/services/` | OCR, 픽셀 계측, 블록 분할, 슬롯, Case 라우팅, 규칙 엔진, HTML 생성, 파이프라인 |
| `backend/templates/` | A(안내)·B(필수)·C(선택) HTML 템플릿 |
| `frontend/` | React 18 검수 화면 |
| `docs/openapi.yaml` | API 명세 v0.4.0 |
| `CLAUDE.md`, `TASKS.md` | 설계 규칙과 단계별 체크리스트 |

업로드한 캡처와 DB는 `backend/storage/`에 저장되며 git에 올라가지 않는다. 프로젝트를 삭제하면 이미지와 생성 HTML도 함께 지워진다.
