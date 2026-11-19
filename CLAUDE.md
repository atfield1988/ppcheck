# CLAUDE.md — 개인정보 동의문 패턴 감지 자동 점검 도구

## 1. 프로젝트 정체성 및 절대 금지 사항
- **목적:** 모바일·웹 개인정보 동의 화면 캡처(PNG/JPG)를 분석해 「개인정보 보호법」 제22조·시행령 제17조·「개인정보 처리 방법에 관한 고시」 제4조 준수 여부와 ISMS-P 인증기준 세부점검항목(2023.10.31) 충족 상태를 점검하고, 표준 양호 HTML을 생성하는 내부 컨설팅·심사 도구.
- **지원 범위(사용자 결정 2026-11-18):** 라이트 테마만 지원한다. 다크 모드는 지원하지 않는다(수집·검증·로드맵에서 제외). 어두운 배경이 감지되면 분석 결과에 "지원 범위 밖(다크 모드) — 라이트 테마로 다시 캡처하세요" 안내만 표시하고 판정 로직은 바꾸지 않으며, 다크 모드 처리 코드는 남겨 둔다.
- **절대 금지 (STRICT NO-LLM):**
  - OpenAI, Anthropic, Gemini, Ollama, vLLM, HuggingFace VLM, 임베딩 모델, 외부 클라우드 OCR API를 **절대 사용하지 않는다.**
  - 모든 분류·슬롯 탐지·법령 판정·HTML 생성은 `RapidOCR(ONNX)` + `OpenCV` + `PyYAML` 정규식/키워드 + 결정론적 Python 규칙 엔진 + `Jinja2` 템플릿으로만 구현한다.
  - **런타임 네트워크 호출 금지:** OCR 모델은 `backend/models/`에 미리 내려받아 두고 경로를 고정한다. 분석 실행 중 모델 자동 다운로드·텔레메트리·CDN 요청이 발생하면 안 된다.
  - `tests/test_no_llm.py`가 `requirements.txt`·`package.json`·소스 import에서 금지 패키지(`openai`, `anthropic`, `google.generativeai`, `ollama`, `transformers`, `torch`, `sentence_transformers`, `langchain` 등)를 검사한다.
- **결정론 계약:** 동일 입력 바이트 + 동일 버전(`rule_version`, `pattern_version`, `threshold_version`, `ocr_model_version`)에서 **정규화 결과 JSON**이 100% 동일해야 한다.
  - 정규화 결과 JSON = 응답에서 `id`·`*_id`·`created_at`·`updated_at`·`duration_ms`를 제외하고 키 정렬한 것. 이 값의 SHA-256을 `result_hash`로 저장한다.
  - 모든 목록은 `(page_index, y, x)` 등 명시적 키로 정렬한다. `dict`/`set` 순회 순서, 현재 시각, 난수에 의존하지 않는다.
  - 부동소수 측정값(신뢰도·비율·밀도)은 소수 4자리로 반올림해 저장하고, 임계값 비교는 반올림한 값으로 한다.
  - 보장 범위는 **같은 PC·같은 패키지 버전**이다. CPU/onnxruntime 버전이 다른 PC 간 비트 단위 동일성은 보장하지 않으며, 결과에 `ocr_model_version`과 `onnxruntime` 버전을 기록한다.

## 2. 실행 환경 및 기술 스택
- **OS / 하드웨어:** Windows 11 · CPU 전용(외장 GPU 없음) · RAM 16GB 로컬 환경 (`127.0.0.1` 바인딩).
- **Backend:** Python **3.12 또는 3.13** (`backend/requirements.txt`의 numpy 2.5가 3.11을 지원하지 않음), FastAPI, Pydantic v2, SQLAlchemy 2.x (SQLite `backend/storage/app.db`), `BackgroundTasks` 비동기 처리(Redis/Celery 사용 금지), `python-multipart`, `openpyxl`.
- **Vision / OCR:** `rapidocr`(v3 계열, onnxruntime 엔진) — `OcrProvider` 추상 클래스로 래핑, `opencv-python-headless`(rapidocr가 요구하는 판 하나만 `==`로 고정 — `opencv-python`을 함께 깔면 같은 `cv2` 폴더에 두 버전이 겹친다), `numpy`, `pillow`.
  - **한국어 인식 모델을 명시적으로 지정한다.** RapidOCR 기본 인식 모델은 중국어·영어용이라 한글을 읽지 못한다(빈 문자열 반환). `Rec.lang_type=KOREAN`, `Rec.ocr_version=PP-OCRv5`, `Rec.model_type=mobile` 조합을 사용한다. PP-OCRv4 한국어 모델은 띄어쓰기를 제거하고, PP-OCRv6·server 계열은 한국어를 지원하지 않는다.
  - **방향 분류기(cls)는 끈다(`Global.use_cls=False`).** 중국어로 학습된 분류기가 한글 행을 180° 뒤집힌 것으로 오판해 인식 결과가 깨진다(실측). 화면 캡처는 정방향이고 사진 회전은 EXIF로 바로잡는다.
  - 구 패키지 `rapidocr_onnxruntime`는 사용하지 않는다(Python 3.13에서 구버전 1.2.3으로 설치되고, 한국어 모델·사전 파일을 수동 배치해야 함).
  - 모델 파일은 `scripts/fetch_ocr_models.py`로 1회 내려받아 `backend/models/`에 두고 `model_path`로 고정한다. 파일별 SHA-256을 `ocr_model_version`에 포함한다.
  - 정확한 파라미터 키는 설치된 `rapidocr` 버전의 설정을 확인해 맞춘다. `requirements.txt`의 모든 패키지는 `==`로 버전을 고정한다.
- **Template:** `Jinja2` (`autoescape=select_autoescape(["html", "xml"])` 필수).
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS **v3**(`tailwind.config.js` + PostCSS 방식), Zustand, Axios, Lucide-react. `package.json`에 `react`/`react-dom`을 `^18`로 명시한다(최신 Vite 템플릿은 React 19를 설치함). 개발 서버는 `/api`·`/uploads`를 `http://127.0.0.1:8000`으로 프록시한다. 배포 실행은 `npm run build` 결과(`frontend/dist`)를 FastAPI가 같은 포트에서 제공한다(`/api`·`/uploads`를 가리지 않고, 나머지 경로는 `index.html`로 돌려줌). Windows 사용자는 `scripts\windows\setup.cmd` → `start.cmd`(`run.py`)로 설치·실행한다.

## 3. 핵심 도메인 및 파이프라인 규칙
0. **단일 진실 원천:** 규칙 ID·Case 코드·패턴·임계값의 실제 값은 `seed_data/`의 카탈로그와 `backend/data/regex_patterns.yaml`·`thresholds.yaml`이 기준이다. 이 문서의 수치·코드와 데이터 파일이 다르면 **데이터 파일을 따르고**, 차이를 작업 보고에 적는다. 데이터 파일에 없는 규칙·패턴·임계값을 임의로 지어내지 않는다.
1. **데이터 빌드 (`scripts/import_isms_p_xlsx.py`):**
   - `seed_data/privacy_compliance_rule_catalog_v1.0.json`의 72개 규칙(`common_rules` 12 + `case_rules` 57 + `cross_cutting_rules` 3)에 ISMS-P 세부점검항목 코드(`3.1.1-1` 등)를 N:M 매핑하고 `seed_data/ISMS-P_인증기준_세부점검항목(2023.10.31).xlsx`의 제목·확인사항을 결합해 `backend/data/privacy_compliance_rule_catalog_v1.1.json`을 생성한다.
   - 규칙→ISMS-P 코드 매핑은 `seed_data/rule_isms_p_mapping.yaml`(사람이 검토하는 파일)에서 읽는다. 매핑 파일이 없거나 규칙이 빠져 있으면 추정으로 채우지 말고 실패시킨다.
   - 엑셀은 병합 셀을 위에서 아래로 채워(forward-fill) 읽고, 시트명·헤더 행은 문자열로 탐색한다(행 번호 하드코딩 금지). 출력은 키 정렬·`ensure_ascii=False`로 써서 재실행 시 바이트 단위로 동일해야 한다.
2. **다중 이미지 및 좌표 추적:**
   - 물리적 이미지 재인코딩 대신 `page_index` + 가상 Y좌표 오프셋(`virtual_offset`)을 유지하며, 모든 `Finding.evidence`는 원본 `{asset_id, bbox, quote}`로 역추적 가능해야 한다.
   - 로드 시 EXIF 회전을 적용(`ImageOps.exif_transpose`)하고, 좌표는 회전 적용 후 원본 픽셀 기준으로 통일한다.
   - 세로로 긴 스크롤 캡처(높이 > 폭×3)는 겹침(overlap)을 둔 타일로 나눠 OCR한 뒤 원본 좌표로 되돌리고 겹친 영역의 중복 행을 제거한다. 통째로 넣으면 검출기가 축소해 작은 글씨를 놓친다.
3. **4대 시각 강조 속성 및 체크박스 판정 (`backend/data/thresholds.yaml` 기준):**
   - 텍스트 강조: `font_scale_ratio >= 1.20` (`is_larger`), `stroke_density >= median * 1.12` (`is_bold`, 확대 후 잰 획 두께/글자 높이 — 일반 굵기 편차 4% 이내, 굵은 글꼴은 크기에 따라 1.13~1.58배로 실측되어 1.25에서 낮춤), `color_distance >= 50` (`color_highlight`, thresholds 1.0.5에서 65→50 — 실제 캡처 6·7의 회색 배경 위 파란 글씨가 ΔE 60이라 65에서는 강조로 잡히지 않았음. 근거가 1건뿐이라 여유가 10이며 R1 지표가 나온 뒤 재검토 대상), 하단 15% 가로선 검출 (`has_underline`). 4개 중 1개 이상 참이면 `is_emphasized = true`.
   - 기준선(baseline) 정의: 비교 대상은 **같은 `ConsentBlock`의 본문 행 중앙값**이다(블록 행이 3개 미만이면 페이지 중앙값). 제목·버튼 행은 기준선 계산에서 제외한다. 획 두께는 글자 높이로 나눈 값이라 크기가 다른 행끼리도 비교할 수 있다. 글자 계측은 OCR bbox의 세로 범위 안에서만 하고(다음 줄 혼입 방지), 라벨 옆 체크박스와 표 테두리는 계측에서 뺀다.
   - `color_distance`는 CIE Lab ΔE76(글자색 vs 블록 본문 글자색)로 계산한다. 글자색은 행 bbox 안에서 배경 최빈색을 뺀 전경 픽셀의 중앙값이다. 배경 명도 < 전경 명도이면 전경/배경을 뒤집어 계산한다(지원 범위 밖, 코드만 유지 — 검증 대상 아님).
   - `has_underline`은 가로선 길이가 행 bbox 폭의 80% 이상이고 글자 기준선 **아래**에 있을 때만 참이다(`으`, `그`, `ㅡ` 같은 글자 획과 표 테두리·구분선 오탐 방지).
   - **이 수치들은 법정 기준이 아니라 도구의 탐지 휴리스틱이다.** 현행 고시 제4조는 "글씨의 크기, 색깔, 굵기 또는 밑줄 등을 통하여 명확히 표시"를 요구할 뿐 수치를 정하지 않는다. 보고서·UI 문구에 "20% 이상이어야 적법"처럼 쓰지 않는다.
   - 강조 판정 대상은 시행령 제17조제3항의 **중요한 내용**이 들어 있는 행이다: ① 홍보·판매 권유 목적으로 연락할 수 있다는 사실, ② 민감정보·여권번호·운전면허번호·외국인등록번호 항목, ③ 보유 및 이용 기간(제공 시 제공받는 자의 기간), ④ 제공받는 자 및 그 이용 목적. 블록 안 아무 텍스트나 강조돼 있다고 적합으로 보지 않는다.
   - 체크박스 상태: 내부 픽셀 밀도와 HSV 채도를 결합하여 `true`(선택됨), `false`(미선택), `null`(판정불가·확인필요) 3가지 상태로 저장한다. 사각 체크박스 외에 원형 체크 아이콘·토글 스위치·라디오 버튼도 `control_type`으로 구분해 탐지하고, 판정 신뢰가 낮으면 `null`로 둔다. 컨트롤 후보는 **네 변이 모두 끊기지 않는 윤곽**(`frame_coverage_min`)만 인정한다 — 한글 글자 덩어리(`회`, `의` 등)가 체크박스로 오탐되는 것을 막는 핵심 조건이다.
   - 캡처에서 `true`로 보이는 것만으로는 "기본값 사전 선택"인지 사용자가 누른 것인지 알 수 없다. `true`이면 사전 선택 **의심**으로 기록하고 `audit_questions`에 "최초 진입 상태의 캡처인지"를 넣는다. 위반 확정은 카탈로그 규칙이 정한 조건을 따른다. 최초 진입 여부는 업로드할 때 캡처(Asset) 단위 `capture_state`(`unknown`(기본)·`initial`·`after_interaction`)로 받아 분석마다 `pages`에 복사한다(CMN-05-02 판정 표는 "검수자가 확정한 판정 기준" 참고).
   - "전체 동의" 컨트롤은 별도 `ConsentBlock`이 아닌 `master_toggle`로 표시하고 개별 블록 규칙 평가에서 제외한다(교차 규칙에서만 사용).
4. **독립 동의 블록 분할 (`ConsentBlock`):**
   - `[필수]`·`[선택]` 헤더, 체크박스 위치, 수평 구분선(이미지 폭 55% 이상, 단 세로선과 맞닿은 표·상자 테두리는 제외)을 기준으로 화면을 독립된 `ConsentBlock`으로 분할하고, 슬롯 탐지·Case 라우팅·규칙 평가를 블록별로 독립 실행한다.
5. **특수 범주 우선 라우팅 (`backend/data/regex_patterns.yaml`):**
   - 우선순위: ① 주민등록번호(`A-3`) → ② 민감·고유식별(`A-2, B-1, C-2`, 단 `'건강한 서비스'` 등 일반 수식어 오탐 제외) → ③ 국외이전(`B-3, C-6`) → ④ 제3자 제공(`B-2, C-3`) → ⑤ 처리위탁(`A-6`) → ⑥ 14세 미만 아동(`B-4, C-7`) → ⑦ 마케팅·광고(`C-5, A-7, A-8, C-8`) → ⑧ 일반 수집·이용(`B-1, C-1`) → ⑨ 비동의 고지(`A-1`).
   - 위 Case 코드 목록은 요약이다. 실제 연결은 카탈로그 `classification_matrix`와 같은 `regex_patterns.yaml`의 `case_matrix`를 따른다(테스트가 둘을 대조). 매트릭스에 해당 유형 칸이 없으면 `fallback` Case로 심사하고 `routing_notes`에 남긴다(예: 일반 개인정보의 '필수 동의' → A-1 기준 + CMN-01-01 확인필요).
   - 카탈로그에는 기계가 읽는 패턴이 없다(자연어 조건만 있음). 화면에서 자동으로 볼 수 있는 점검은 `regex_patterns.yaml`의 `rule_checks`에 규칙별로 정의하며, manual 22개 규칙은 정의하지 않는다(적용 시 항상 `needs_review`).
   - 한 블록이 여러 범주에 해당할 수 있다(예: 제3자 제공 + 국외이전). 우선순위가 가장 높은 것을 `primary_case`로, 나머지 매칭을 `secondary_cases`로 모두 저장하고, **두 목록의 Case 규칙을 모두 평가한다.** 우선순위는 표시·HTML 템플릿 선택에만 쓰고 규칙을 탈락시키는 데 쓰지 않는다.
   - 유형(A 고지 / B 필수 / C 선택)은 헤더 텍스트와 체크박스 유무로 범주와 별개로 판정한다.
6. **판정 상태 및 ISMS-P Roll-up:**
   - 우선순위: `violation(위반) > deficient(미흡) > needs_review(확인필요) > conforming(적합) > not_applicable(해당없음)`.
   - `automation_level == "manual"` 규칙은 캡처만으로 적합 판정하지 않고 `needs_review`로 분류해 `audit_questions`와 `evidence_required`를 반환한다.
   - OCR 신뢰도가 임계값 미만인 행에만 근거한 `violation`/`deficient`는 `needs_review`로 낮추고 사유를 남긴다(오인식으로 인한 위반 오판 방지).
   - "패턴이 없음"을 근거로 하는 판정(`required_patterns` 누락)은 캡처가 화면 전체를 담지 못했을 수 있으므로 evidence에 탐색 범위(블록 bbox)를 기록한다. 탐색 범위 항목은 `kind: "search_area"`, `region_id: null`이며 페이지마다 하나다. 일반 근거는 `kind: "region"`.
   - 글자가 아주 작고 짧은 값(`emphasis.reliable_min_font_px` 미만이면서 폭이 글자 높이의 `reliable_min_width_ratio`배 미만, 예: 저해상도 표의 '2년')은 밑줄·굵기를 계측할 수 없으므로 '강조 없음'을 미흡이 아니라 확인필요로 둔다. 판정 가능 여부는 라벨 셀이 아니라 값 셀로 본다. 검수자가 수정한 영역은 판정 가능으로 본다.
7. **결정론적 HTML 생성 (`Jinja2`):**
   - A형(`type_a_notice.html`), B형(`type_b_mandatory.html`), C형(`type_c_optional.html`) 템플릿 사용.
   - 모든 체크박스는 `unchecked` 강제, 법정 중요 고지사항은 `.legal-emphasis`(`font-size: 1.2em; font-weight: 700; color: #0052cc; text-decoration: underline`) 적용, 누락 슬롯은 `[입력 필요: ...]` 플레이스홀더 유지, 하단에 버전 및 `"검토 후 사용"` 문구 포함.
   - 생성 HTML에는 `<script>`·외부 리소스(`http`/`https` 링크, 웹폰트, 이미지)를 넣지 않고 CSS는 인라인 `<style>`로만 넣는다. 생성 시각은 본문에 넣지 않는다(결정론 유지). 사용자 입력값은 autoescape로만 출력하고 `|safe`를 쓰지 않는다.

## 4. API 계약 (`docs/openapi.yaml` v0.4.1 준수)
- Prefix: `/api/v1`, 에러 응답: RFC 7807 `application/problem+json` (검증 오류 422 포함 — FastAPI 기본 `RequestValidationError`·`HTTPException` 핸들러를 모두 교체).
- 필수 엔드포인트:
  - `POST /projects`, `GET /projects`
  - `POST /projects/{project_id}/assets`, `GET /projects/{project_id}/assets`
  - `POST /projects/{project_id}/analyses` (202 Accepted + `BackgroundTasks`), `GET /analyses/{analysis_id}`
  - `GET /analyses/{analysis_id}/consent-blocks`
  - `GET /analyses/{analysis_id}/regions`
  - `POST /analyses/{analysis_id}/slots`
  - `GET /analyses/{analysis_id}/isms-p-summary`
  - `GET /analyses/{analysis_id}/findings`
  - `POST /analyses/{analysis_id}/corrections` (수정 이력 `corrections` 저장 후 `rerun_rules=true` 시 규칙만 재평가)
  - `POST /analyses/{analysis_id}/html`, `GET /html/{artifact_id}/download`
- v0.3.0에서 추가: `GET /meta`, `DELETE /projects/{project_id}`(업로드 이미지·생성 HTML 함께 삭제), `GET /projects/{project_id}/analyses`, `GET /analyses/{analysis_id}/slots`, `GET /analyses/{analysis_id}/html-fields`, (0.3.1) `GET /analyses/{analysis_id}/report?format=html|csv`(점검 보고서·판정표, CSV는 엑셀용 UTF-8 BOM), (0.4.0) 검수 판정 `GET|PUT /analyses/{analysis_id}/reviews`, `DELETE /analyses/{analysis_id}/reviews/{review_id}`, `GET /analyses/{analysis_id}/reviews/export`(판정표 CSV). 판정은 (규칙, 블록)으로 묶어 규칙 재평가 뒤에도 유지하고, 현재 도구 판정과의 일치 여부(`agrees`)를 돌려준다. (0.4.1) 자산 업로드의 `capture_state`(최초 진입 여부)와 `Asset.capture_state`·`Analysis.pages[].capture_state`, 다크 모드 안내 `Analysis.notices`·`pages[].dark_background`. `bearerAuth`는 제거했다(127.0.0.1 전용 도구, 인증 없음).
- `docs/openapi.yaml`과 이 목록이 다르면 `openapi.yaml`을 따른다. `tests/test_api_e2e.py`가 앱의 `app.openapi()` 경로·메서드 집합을 `docs/openapi.yaml`과 비교한다.
- **백그라운드 작업 규칙:**
  - 작업 함수는 요청 세션을 넘겨받지 않고 **자체 DB 세션**을 연다. SQLite는 `check_same_thread=False` + `PRAGMA journal_mode=WAL` + `PRAGMA foreign_keys=ON`.
  - 분석 함수는 `def`(동기)로 작성해 스레드풀에서 돌리고, 전역 락으로 **동시 OCR 1건**만 허용한다(16GB RAM·CPU 전용).
  - 상태는 `docs/openapi.yaml`의 `Analysis.status`를 따른다: `queued → running → needs_review | completed | failed`. `needs_review`는 확인필요 finding이 있거나 OCR 영역이 0개일 때다. 예외는 잡아 `failed` + `error_code`(예외 클래스명·오류 코드만, 내부 메시지·경로 노출 금지)에 기록한다. 서버 시작 시 `running`/`queued`로 남은 분석은 `failed`(`error_code=interrupted`)로 정리한다.
- **업로드 보안:** 확장자가 아닌 매직 바이트로 PNG/JPEG 확인, 파일 20MB·픽셀 수 상한(`Image.MAX_IMAGE_PIXELS`) 적용, 저장 파일명은 서버가 생성한 ID(원본 파일명은 DB 컬럼에만 저장 — 경로 조작 방지). CORS는 `http://127.0.0.1:5173`·`http://localhost:5173`만 허용. 다운로드의 한글 파일명은 `Content-Disposition: filename*=UTF-8''...`로 인코딩한다.
- 캡처에는 실제 개인정보가 찍혀 있을 수 있다. `backend/storage/`는 `.gitignore`에 넣고 외부로 전송하지 않는다.

## 5. 코딩 및 검증 규칙
- 모든 파일 입출력은 `encoding="utf-8"`을 명시한다 (Windows CP949 인코딩 오류 방지). 경로는 `pathlib.Path`로 다루고 저장소 루트 기준 상대 경로를 쓴다(작업 디렉터리 의존 금지).
- 테스트는 저장소 루트의 `tests/`에 두고 루트 `pyproject.toml`에 `[tool.pytest.ini_options] pythonpath = ["backend"]`, `testpaths = ["tests"]`를 설정한다. 루트에서 `pytest` 한 번으로 전체가 돈다.
- 단위 테스트는 `FakeOcrProvider`(고정 결과 반환)를 써서 OCR 모델 없이도 통과해야 한다. 실제 모델을 쓰는 테스트는 `@pytest.mark.ocr`로 표시하고, 모델 파일이 없으면 skip이 아니라 **실패**시킨다(조용히 건너뛰어 통과한 것으로 보이면 안 됨).
- 합성 테스트 이미지는 저장소에 포함한 한글 글꼴(`tests/fixtures/fonts/NanumGothic-Regular.ttf`, OFL)로 그린다. 시스템 글꼴(`malgun.ttf` 등)에 의존하지 않는다.
- 각 마일스톤 완료 시 반드시 테스트 스크립트 또는 빌드 명령을 실행해 에러 0건을 확인한 뒤 다음 단계로 넘어간다. 테스트를 통과시키려고 테스트를 skip·삭제·완화하지 않는다.
- 수정(`corrections`)·수동 슬롯 지정 후의 규칙 재평가는 OCR 없이 빠르므로 요청 안에서 동기로 실행한다(응답 시점에 판정이 이미 갱신돼 있다).
- 합성 이미지 테스트만 믿지 않는다. 브라우저로 렌더링한 실제 형태의 화면(표, 기본 체크박스, 줄바꿈된 셀)을 실제 OCR로 돌려 보면 합성 이미지에서 안 보이던 오탐이 나온다.
- `tests/fixtures/real/`의 실제 캡처 5종(`tests/test_real_captures.py`, 실제 OCR)이 회귀 기준이다. 패턴·임계값·레이아웃 로직을 바꾸면 반드시 이 테스트를 돌린다. 실제 화면에서 배운 것:
  - 슬롯 배치는 머리글 행 표(가운데 정렬 머리글 + 셀 안 줄바꿈), 라벨 열 표(값이 여러 줄), `라벨: 값`, 문장 네 가지를 모두 지원해야 한다. 열 배정은 머리글과의 가운데 또는 왼쪽 끝 거리로 한다.
  - `[안내]`는 A형 헤더다. 이용약관 블록은 개인정보 동의가 아니므로 규칙 평가에서 뺀다. 체크박스가 없어도 '…동의' 소제목이나 거부권 문장이 있으면 동의 문서이고, "동의하지 않으면 이용 불가"가 있으면 사실상 필수(B형)로 본다.
  - 목록 화면의 항목(`>`·`보기`, 또는 제목과 한두 줄뿐)에서 고지사항을 "찾지 못함"은 미흡이 아니라 확인필요다(상세가 다른 화면에 있다).
  - 문서 하단의 공통 거부권 문구는 앞의 모든 동의 블록에 적용한다. '고유식별정보 수집·이용 동의'의 '수집·이용'은 일반 수집·이용 Case가 아니다.
  - 밑줄은 글자 사이에서 끊기지 않는 선만 인정한다(받침 가로획과 구분). 배경색은 최빈색으로 잡는다(줄 간격이 좁으면 테두리 화소가 이웃 줄에 걸린다). 글자 높이는 문장부호·괄호를 뺀 본체로 잰다.
- **검수자가 확정한 판정 기준**(실제 캡처 검수 의견, `tests/test_real_captures.py`·`tests/test_rule_and_html.py`가 고정):
  - **동의 체크박스 사전 선택(검수자 확정, `CMN-05-02`):** 체크된 것만으로는 위반이 아니다. 캡처의 `capture_state`와 함께 판단한다.
    | 체크 상태 \ 캡처 | 최초 진입(`initial`) | 표시 없음(`unknown`) | 조작 후(`after_interaction`) |
    | --- | --- | --- | --- |
    | 체크됨 | 위반 — 사유에 "검수자가 최초 진입 상태로 표시함" | 확인필요 — 사전 선택 의심, "최초 진입 상태인지" 질의 | 확인필요 — 최초 진입 캡처 요청 |
    | 체크 안 됨 | 적합 | 적합 | 확인필요 — 처음 체크돼 있던 것을 해제했을 수 있어 최초 상태를 알 수 없음 |
    | 판정 불가 | 확인필요 | 확인필요 | 확인필요 |
  - 처리 목적이 **계약 이행** 또는 **법령상 의무 이행**(자료제출 요구에 따른 제공 포함)이면 동의가 아니라 **안내문** 형태로 제공해야 한다 → `CMN-01-01` 미흡. 고유식별정보·민감정보도 목적에 법령상 의무가 있으면(계약 이행과 함께 적혀 있어도) 미흡이다. 계약 이행만 적힌 고유식별·민감정보는 별도 동의가 필요하므로 지적하지 않는다(확인필요로 근거 유무만 묻는다).
  - **계약 이행 예외의 적용 범위(검수자 확정):** 일반 개인정보는 계약의 체결·이행에 불가피하면 동의 없이 수집·이용한다(법 제15조제1항제4호, 처리방침 등으로 공개). 민감정보(법 제23조제1항)와 고유식별정보(여권·운전면허·외국인등록번호, 법 제24조제1항)는 계약 이행만으로는 처리할 수 없고 법령상 근거가 없으면 별도 고지와 별도 동의가 필수다. 주민등록번호(법 제24조의2)는 계약 이행으로도 동의로도 수집할 수 없으며 법률·대통령령 등이 구체적으로 요구·허용한 경우에만 처리한다 → 동의로 받으면 `A3-02` **위반 유지**(안내문 전환 미흡과 별개로 표시).
  - 안내문으로 바꿀 때: 제목을 '동의'가 아닌 '안내'로, **동의 거부권 문구는 삭제**, **법적 근거 열을 추가해 조항과 구체적인 법률명**(예: 전자상거래법, 근로기준법, 의료법)을 함께 적도록 권고한다. 근거 조항: 계약의 체결·이행(법 제15조제1항제4호), 관계 법령상 의무 준수(제15조제1항제2호), 관계 법령에 따른 처리·보유(개별 법령 명시). 양호 HTML은 이런 블록에 A형(안내) 문서를 기본 제안하고, 조항은 채우되 **개별 법률명은 지어내지 않고 `[입력 필요]`로 남긴다.** 법적 근거가 '관계 법령' 수준이면 `A1-02`/`A2-02` 확인필요(권고).
  - **보유기간의 명확성(검수자 확정, `CMN-03-01`):** '또는'으로 이어진 부분마다 판단한다.
    | 기재 유형 | 예시 | 판정 |
    | --- | --- | --- |
    | 기간만 단독 | 2년 / 5년간 보유 후 파기 | 미흡 — 기산점이 없어 파기 시점 특정 불가 |
    | 법령명 + 기간 | 관세법에 따라 2년 보관 | 미흡(보완 필요) — 법령을 찾아보지 않으면 기산점(신고일·인도일 등)을 알 수 없음 |
    | 법령 언급뿐 | 법령에 따른 보존기간 / 전자상거래법에 따른 보존기간 / 관계 법령에 따라 거래 종료일로부터 5년 | 미흡 — 법률명·기간·기산점 중 빠진 것 |
    | 기산점 + 기간 | 수집·이용 동의일로부터 2년 / 물품 인도일로부터 2년 / 거래 종료일로부터 5년 / 회원 탈퇴 후 30일 | 양호 |
    | 사유 종료 시점 | 회원 탈퇴 시까지 / 동의 철회 시까지 | 양호 — 파기 트리거가 특정됨 |
    | 목적 달성 시 파기 | 이용 목적이 달성된 경우 지체 없이 파기 | 확인필요 — 통합 안내서(2025.7.) 고지 양식 예시가 쓰는 문구라 미흡은 아니나, 파기 시점이 목적에 따라 달라 글자만으로 특정되는지 알 수 없음. 질의 "이용 목적이 달성되는 시점(파기 시점)이 특정되는지" |
    근거: 시행령 제17조제3항(보유·이용 기간은 중요한 내용) + 표준 개인정보 보호지침 제11조제2항 취지 + 검수자 기준. 지침 제11조제2항(2025.4.11. 개정)은 법령에 따라 보관한다는 사실을 알리라는 것까지만 요구하며, 법률명·기간·기산점을 직접 요구하지는 않는다(그 요소는 검수자 기준이다).
    법령 보존은 법률명·기간·기산점이 모두 있어야 양호다. "회원탈퇴 시(5일 이내 삭제)"는 탈퇴가 기산점이므로 양호. 양호 HTML은 빠진 요소를 `[입력 필요: 구체적인 법률명, 보존 기간, 기산점(언제부터인지)]` 형식으로 붙인다.
  - **회원가입 단계 = 계약 이행(검수자 확정):** 회원가입 의사 확인·회원 관리·회원제 서비스 제공·본인 확인 목적의 일반 개인정보를 필수 동의로 받으면 안내문 대상 → `CMN-01-01` 미흡. 항목마다 [필수]/[선택]이 붙은 상세 표는 그 동의의 상세(B/C형, `type_source=item_tags`)로 본다. 안내문 대상 블록에서는 동의 거부권 문구 누락을 지적하지 않는다(삭제 대상이므로).
  - **고유식별정보 중복(검수자 확정):** 같은 화면에 고유식별정보 별도 동의가 있어도 일반 동의 항목에 같은 정보가 있으면 미흡(`B1-01`, `CMN-05-03`) — 일반 항목에서 빼고 별도로 분리해 동의 또는 안내.
  - **필수 동의 속 프로모션(검수자 기준, `CMN-05-03`):** '프로모션' 단어만으로 마케팅이 아니다. 운영 범위(참여 접수·중복 참여 제한·추첨·혜택 지급·문의·분쟁 대응)이고 보유가 프로모션 종료·지급 완료에 묶이면 문제없음. 광고·혜택 안내 발송, 타깃팅·성향 분석, 다른 프로모션 기획에 활용하면 마케팅 → 미흡(선택 동의로 분리). '참여 이력 관리'인데 보유기간이 프로모션과 무관(회원 탈퇴 시까지 등)하면 장기 보관·재활용 여부 확인필요.
  - "동의하지 않으면 이용 불가"라고 하면서 같은 화면에서 "가입 이후·구매 시에도 입력 가능"이라고 안내하면 상충 → `CMN-02-02` 미흡.
  - 강조 대상은 시행령 제17조제3항의 중요한 내용뿐이다. **일반 수집 목적·일반 항목을 강조하면 미흡**(`CMN-04-01`). 제3자 제공의 제공 목적, 마케팅 목적, 고유식별·민감 항목은 강조 대상이다. **주민등록번호 항목도 강조 대상**으로 본다.
  - 제3자 제공 동의의 보유기간 라벨은 **"제공받는 자의 보유·이용 기간"**이어야 한다. "보유 기간"만 쓰면 미흡(`B2-01`, `C3-01`). 생성 HTML도 이 라벨을 쓴다.
- **검수 판정 회귀 루프:** 웹 화면의 판정 카드에서 '검수 판정 기록' → '검수 판정 내보내기'(CSV)로도 같은 판정표를 만든다. 판정 대기 캡처는 `tests/fixtures/candidates/`(출처·수집일은 그 폴더 README), 판정이 끝난 캡처와 기대 판정은 `tests/fixtures/real/` + `judgments.yaml`. `scripts/review_sheet.py`(판정표 CSV) → 검수자 기입 → `scripts/import_review_sheet.py` → `tests/test_judgments.py`. 판정과 도구가 다르면 테스트를 고치지 말고 규칙·패턴·임계값을 고친다. 판정표에서는 수동 확인 규칙과 구체적 지적이 없는 기본 확인필요 행을 뺀다.
- 공개 웹 화면 수집: 이 클라우드 세션에서는 데스크톱 앱의 내장 브라우저가 연결되지 않으므로 컨테이너의 헤드리스 Chromium(프록시 경유)으로 로그인 없는 가입 화면만 캡처한다. 봇 차단(올리브영 등)·로그인 필요 화면은 사용자에게 캡처를 요청한다.
- 필요한 입력 파일이 없으면 내용을 지어내 대체하지 말고 멈춰서 무엇이 없는지 보고한다.
- 고도화 회의 체계: .claude/agents/, /meeting, docs/meetings/decisions.md. 판정 기준은 사용자가 확정한 것만 반영한다.
