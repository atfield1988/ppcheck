# 개인정보 동의문 패턴 점검 도구

동의 화면 캡처(PNG/JPG)를 OCR과 픽셀 계측, 정규식 규칙으로 분석해 72개 점검 규칙과 ISMS-P 세부점검항목 상태를 보여 주고, 표준 양호 HTML 초안을 만든다. 생성형 AI와 외부 서비스를 쓰지 않으며 `127.0.0.1`에서만 동작한다.

판정 기준 카탈로그는 개발용 초안이다(법무·CPO 승인 전). 결과는 검토자의 판단을 돕는 후보이며 최종 판정이 아니다.

## 설치 (Windows PowerShell, Python 3.12 또는 3.13, Node 20 이상)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
python scripts\fetch_ocr_models.py
python scripts\import_isms_p_xlsx.py
```

`fetch_ocr_models.py`만 인터넷이 필요하다(OCR 모델 2개, 약 21MB). 폐쇄망 PC에는 다른 PC에서 받은 `backend\models` 폴더를 복사한다.

## 실행

백엔드:

```powershell
cd backend
..\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

프론트엔드(다른 창):

```powershell
cd frontend
npm install
npm run dev
```

브라우저에서 http://127.0.0.1:5173 을 연다.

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
| `docs/openapi.yaml` | API 명세 v0.3.0 |
| `CLAUDE.md`, `TASKS.md` | 설계 규칙과 단계별 체크리스트 |

업로드한 캡처와 DB는 `backend/storage/`에 저장되며 git에 올라가지 않는다. 프로젝트를 삭제하면 이미지와 생성 HTML도 함께 지워진다.
