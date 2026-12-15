# TASKS.md — 단계별 구현 및 검증 계획

## Phase -1: 입력 파일 점검 (없으면 여기서 중단)
- [x] 아래 파일이 모두 있는지 확인한다. 하나라도 없으면 **대체 내용을 만들지 말고** 없는 파일 목록을 보고하고 멈춘다.
  - `docs/openapi.yaml` (v0.3.0) — `docs/dev_plan.md`는 제공되지 않아 없이 진행함
  - `seed_data/privacy_compliance_rule_catalog_v1.0.json`
  - `seed_data/ISMS-P_인증기준_세부점검항목(2023.10.31).xlsx`
  - `seed_data/rule_isms_p_mapping.yaml` (규칙 ID → ISMS-P 세부점검항목 코드 목록)
  - `backend/data/regex_patterns.yaml` (v1.0.1, 이 저장소에서 작성), `backend/data/thresholds.yaml` (v1.0.1)
- [x] 카탈로그 구조 확인: `common_rules` 12 + `case_rules` 57 + `cross_cutting_rules` 3 = 72, 규칙 ID 중복 없음.
- [x] `CLAUDE.md` 3-5항의 Case 코드·3-3항의 임계값이 데이터 파일과 일치하는지 대조하고, 다르면 차이를 표로 보고한다(데이터 파일 우선).
- [x] `docs/openapi.yaml`의 경로·메서드가 `CLAUDE.md` 4항 목록과 일치하는지 대조한다.

## Phase 0: 환경 구성 및 ISMS-P 마스터 카탈로그 빌드
- [x] `.gitignore`, 루트 `pyproject.toml`(pytest 설정) 확인
- [x] `backend/requirements.txt` 생성(모든 패키지 `==` 고정) 및 Python 3.12/3.13 가상환경(`.venv`) 패키지 설치 확인
- [x] `scripts/fetch_ocr_models.py` 작성 및 실행: 검출·한국어 인식(PP-OCRv5 mobile) 모델을 `backend/models/`에 내려받고 SHA-256 목록(`backend/models/manifest.json`) 기록
- [x] `tests/fixtures/fonts/NanumGothic-Regular.ttf` 배치(OFL 라이선스 파일 포함)
- [x] `scripts/import_isms_p_xlsx.py` 작성 및 실행:
  - `seed_data/privacy_compliance_rule_catalog_v1.0.json` + `seed_data/rule_isms_p_mapping.yaml` + `seed_data/ISMS-P_인증기준_세부점검항목(2023.10.31).xlsx` 병합
  - `backend/data/privacy_compliance_rule_catalog_v1.1.json` 생성
- [x] **검증:** `tests/test_catalog_build.py` —
  - 72개 규칙 모두 `isms_p_controls`가 비어있지 않고, `isms_p_definitions`에 모든 매핑 코드의 `title`과 `check_item`이 정상 로드됨
  - 매핑된 코드가 모두 엑셀에 실제로 존재함(오타 코드 0건)
  - 빌드 스크립트를 2회 실행한 출력 파일의 SHA-256이 동일함
- [x] **검증:** `tests/test_no_llm.py` — 금지 패키지·import 0건
- [x] **검증(`@pytest.mark.ocr`):** 한글 합성 이미지 1장을 실제 `RapidOcrProvider`로 읽어 `개인정보`, `동의` 문자열이 인식되고, 소켓을 막은 상태(네트워크 차단 픽스처)에서도 동작함

## Phase 1: Vision/OCR & 레이아웃 분할 엔진 구현
- [x] `backend/app/services/ocr_provider.py`: `OcrProvider` 추상 인터페이스, `RapidOcrProvider`(한국어 모델·로컬 경로 고정·긴 이미지 타일링), `FakeOcrProvider`(테스트용)
- [x] `backend/app/services/image_features.py`: 4대 시각 강조 속성 정량 측정(블록 본문 기준선, Lab ΔE, 다크 모드 처리) 및 HSV+밀도 기반 컨트롤 탐지기(사각 체크박스·원형 체크·토글, 3상태)
- [x] `backend/app/services/layout_cluster.py`: 행(Row) 클러스터링 및 수평선·체크박스·헤더 기반 `ConsentBlock` 분할기, "전체 동의" `master_toggle` 분리
- [x] **검증:** `tests/test_vision_pipeline.py` — 번들 글꼴로 합성한 테스트 동의서 이미지(큰 파란색 강조 텍스트, 체크된 박스 1개, 미선택 박스 1개, 가로 구분선 포함)를 입력해 `ConsentBlock` 2개 분할, 강조 속성 `is_emphasized=True`, 체크박스 `checked=True/False` 판정을 `pytest`로 통과. 추가 케이스:
  - 강조 없는 본문 행은 `is_emphasized=False` (오탐 검사)
  - `으`·`그`가 포함된 일반 행과 표 테두리 바로 위 행은 `has_underline=False`
  - 흐릿하게 그린 박스는 `checked=None`
  - (다크 모드 합성 이미지 검사는 범위 제외 — 2026-11-18 사용자 결정, 아래 "범위 제외" 참고)
  - 2장 입력 시 두 번째 장의 evidence가 `page_index=1`과 해당 장 원본 좌표로 역추적됨
  - 높이 6000px 이상 합성 이미지에서 하단 텍스트가 인식됨(`@pytest.mark.ocr`)

## Phase 2: 슬롯·Case 라우터·72개 규칙 엔진·Jinja2 HTML 생성기
- [x] `backend/app/services/slot_detector.py`: 텍스트 정규화(NFC, 공백 통합, 동의어 치환 — 원문 `quote`는 정규화 전 문자열 보존), 표 Key-Value 매핑, 수동 슬롯 우선 병합
- [x] `backend/app/services/case_router.py`: 특수 범주 1~9순위 라우터(`primary_case` + `secondary_cases`) 및 오탐 필터(`건강한 서비스` 제외 등)
- [x] `backend/app/services/rule_engine.py`: 72개 규칙 평가기(`CMN-05-02`, `A3-02`, `CMN-04-01`, `anti_patterns`, `required_patterns`, `manual` 규칙 분기, 저신뢰 OCR 근거 강등) 및 ISMS-P 우선순위 Roll-up 집계기
- [x] `backend/templates/{base,type_a_notice,type_b_mandatory,type_c_optional}.html` 및 `backend/app/services/html_remediator.py` 구현
- [x] **검증:** `tests/test_rule_and_html.py` —
  - ① 주민번호+체크박스 입력 시 `A3-02` `violation` 판정
  - ② `'제휴사 등'` 입력 시 `C3-02` `deficient` 판정
  - ③ 결정론적 재현성: 2회 실행한 정규화 결과 JSON과 `result_hash`가 동일, 생성 HTML 바이트도 동일
  - ④ 생성된 HTML 내 `checked` 속성 부재 및 `.legal-emphasis` 클래스 존재, `<script>`·외부 URL 부재
  - ⑤ 72개 규칙 전부가 평가기에 등록됨(카탈로그 ID 집합 == 엔진이 처리한 ID 집합, 미구현 규칙 0건)
  - ⑥ `manual` 규칙은 어떤 입력에서도 `conforming`이 나오지 않고 `audit_questions`·`evidence_required`가 비어있지 않음
  - ⑦ `'건강한 서비스'`만 있는 블록은 민감정보 Case로 라우팅되지 않음
  - ⑧ 제3자 제공 + 국외이전 문구가 함께 있는 블록에서 두 Case의 규칙이 모두 평가됨
  - ⑨ 슬롯 값에 `<script>alert(1)</script>`를 넣어도 HTML에 이스케이프되어 출력됨
  - ⑩ Roll-up: 같은 ISMS-P 코드에 `conforming`과 `deficient`가 섞이면 `deficient`

## Phase 3: FastAPI 백엔드 및 SQLite 영속성 계층
- [x] `backend/app/database.py`(WAL, 외래키, 세션 팩토리), `backend/app/models/domain.py`, `backend/app/schemas/dto.py` 구현
- [x] `backend/app/services/pipeline.py`: `run_full_analysis`(자체 세션, 전역 락, 실패 기록) 및 `rerun_rules_only` 구현
- [x] `backend/app/main.py`: `docs/openapi.yaml` v0.2.1의 모든 REST 엔드포인트, `/uploads` 정적 서빙, RFC 7807 에러 핸들러, CORS, 시작 시 중단된 분석 정리
- [x] **검증:** `tests/test_api_e2e.py` — FastAPI `TestClient`로 프로젝트 생성 → 이미지 업로드 → 분석 실행 → 상태가 `needs_review`/`completed`가 될 때까지 폴링 → `consent-blocks`/`regions`/`isms-p-summary`/`findings` 조회 → `slots` 수동 태깅 및 `corrections` 재점검 → `html` 생성 및 다운로드까지 전체 E2E 흐름을 `pytest`로 통과. 추가 케이스:
  - `corrections`로 OCR 텍스트를 고친 뒤 `rerun_rules=true` 하면 해당 finding 상태가 바뀌고, OCR은 다시 호출되지 않음(호출 횟수 검사)
  - 없는 ID 404, 잘못된 본문 422, PNG가 아닌 파일 업로드 거부 — 모두 `application/problem+json`
  - 파이프라인에서 예외가 나면 분석이 `failed`로 끝나고 `error_code`가 채워짐
  - 파일명 `../../x.png` 업로드 시 저장 경로가 업로드 폴더 밖으로 나가지 않음
- [x] **검증:** `tests/test_api_e2e.py::test_meta_and_openapi_contract` — `app.openapi()`의 경로·메서드 집합이 `docs/openapi.yaml`과 일치

## Phase 4: React 18 + TypeScript 프론트엔드 구현
- [x] `frontend/` Vite + React 18 + TypeScript + Tailwind CSS v3 프로젝트 초기화, `vite.config.ts`에 `/api`·`/uploads` 프록시
- [x] `frontend/src/types/audit.ts`(`docs/openapi.yaml` 스키마와 필드명 일치), `frontend/src/api/client.ts`, `frontend/src/store/useAuditStore.ts` 구현
- [x] `frontend/src/components/editor/ImageOverlayCanvas.tsx`: 반응형 BBox 오버레이(원본 픽셀 좌표 → 표시 좌표 변환은 `ResizeObserver` 기반), `Shift+클릭` 다중 선택, 증거 좌표 하이라이트 펄스, 다중 페이지 전환
- [x] `frontend/src/components/editor/BlockInspectorList.tsx`: `ConsentBlock` 전환, 슬롯 태깅 툴바, OCR 텍스트 인라인 수정, 4대 강조 토글, 체크박스 상태 수정(선택/미선택/판정불가)
- [x] `frontend/src/components/audit/IsmsMatrixTable.tsx`: ISMS-P Roll-up 테이블, 개별 규칙 필터, 현장 인터뷰 질의서 뷰, `[좌표 근거 보기]` 연동
- [x] `frontend/src/components/remediation/HtmlRemediationPanel.tsx`: 누락 슬롯 보완 입력 폼, `sandbox=""` `iframe`(`srcDoc`) 미리보기, `.html` 다운로드
- [x] `frontend/src/App.tsx`: 4단계 탭 통합 워크스페이스 및 분석 상태 폴링(`needs_review`/`completed`/`failed`에서 중단, 언마운트 시 타이머 해제, `failed`면 오류 표시)
- [x] **검증:** `cd frontend && npm run build` 실행하여 TypeScript 타입 오류(`tsc --noEmit`, `strict: true`) 및 Vite 번들링 오류 0건 확인.
- [x] **검증:** 백엔드를 띄운 상태에서 합성 이미지 1장으로 업로드 → 분석 → 결과 표 표시 → HTML 다운로드까지 브라우저에서 1회 수동 확인하고 결과를 보고한다(빌드 통과만으로는 화면 동작이 확인되지 않음).

## 완료 보고
- [x] 루트에서 `pytest` 전체 실행 결과(통과·실패·skip 개수)와 `npm run build` 결과
- [x] Windows PowerShell 실행 명령(백엔드: `uvicorn app.main:app --host 127.0.0.1 --port 8000`, 프론트엔드: `npm run dev`)
- [x] 데이터 파일과 `CLAUDE.md`가 달랐던 항목, 구현하지 못했거나 `needs_review`로만 처리한 규칙 목록

## 남은 일 (다음 단계)
- [x] 실제 서비스 캡처 5종으로 임계값·패턴·레이아웃 검증·조정 (`tests/test_real_captures.py`, thresholds/pattern 1.0.2)
- [x] 검수 의견 반영: 계약 이행·법령상 의무 근거는 안내문(CMN-01-01), 비대상 내용 강조(CMN-04-01), 제공받는 자의 보유·이용 기간 라벨(B2-01/C3-01), 주민등록번호 항목 강조 (pattern/threshold 1.0.3)
- [x] 저해상도 서면 동의서의 '2년' 밑줄 오판: 밑줄이 글자와 붙어 계측 불가 → 작고 짧은 값은 '강조 없음'을 확인필요로 처리 (threshold 1.0.4)
- [ ] 글자로 그린 작은 체크박스(□, 8×11px)는 OCR 글자 영역 안에 있어 '글자 일부' 방지 조건에 걸림 — 조건 완화는 한글 ㅁ·ㅇ 오탐 위험이 커서 보류. 검수 화면에서 수동 지정
- [ ] 모바일 앱·토글 스위치·서면 동의서 등 다른 유형의 실제 캡처로 추가 검증 (R1 수집 계획 참고)
- 범위 제외(2026-11-18 사용자 결정): 다크 모드 검증·수집·로드맵. 라이트 테마만 지원하며, 다크 처리 코드는 유지하고 어두운 배경 감지 시 "지원 범위 밖(다크 모드) — 라이트 테마로 다시 캡처하세요" 안내만 표시한다(판정 로직 변경 없음).
- [ ] `seed_data/rule_isms_p_mapping.yaml`(초안)의 심사원 검토
- [ ] 카탈로그 `status`가 "법무/CPO 최종 승인 전 운영판정 금지"이므로 승인 절차
- [ ] 토글 스위치 상태 판정의 실측 검증(2026-11-24 합성 36개로 점검·꺼짐 확신 조건 강화. 실제 토글 화면은 아직 없음)
- [x] Windows 실행 편의: `scripts\windows\setup.cmd`(가상환경·패키지·모델·카탈로그·프론트 빌드)와 `start.cmd`(`run.py`: 사전 점검 후 http://127.0.0.1:8000 한 프로세스로 실행, 빌드된 화면을 FastAPI가 제공)
- [x] 점검 보고서·판정표 CSV에 검수 판정 열과 '도구 판정과 다른 항목' 절 추가
- [ ] Windows 11 실기에서 `setup.cmd`·`start.cmd` 실행 확인(PowerShell 스크립트는 Linux 컨테이너에서 실행해 보지 못함)
- [x] '찾지 못함' 판정에 탐색 범위(블록 영역) 근거 기록, 검수 화면에 점선 상자로 표시
- [x] 점검 보고서(HTML) · 판정표(CSV) 내보내기 (`GET /analyses/{id}/report`, API 0.3.1)
- [x] 검수 판정 회귀 루프(판정표 CSV 내보내기·가져오기, `tests/test_judgments.py`), 기존 확정 판정 기록(현재 기대 판정 32건: deficient 26, conforming 3, violation 2, needs_review 1 — 실제 캡처 7장, `tests/fixtures/real/judgments.yaml`)
- [x] 판정 대기 캡처: 2종 판정 완료로 이동, 나머지 6종은 판정하지 않기로 하여 삭제
- [x] 규칙 점검표 작성(`docs/reviews/rule_coverage.md`): 확정 기준 8종 모두 구현·테스트 고정 확인
- [x] 연회색 체크 아이콘·16px 체크박스 탐지, 거부 문구로 선택 동의 추정
- [x] 웹 화면 검수 판정 기록·불일치 표시·판정표 내보내기 (API 0.4.0)
- [x] 검수 기준 반영: 회원가입=계약 이행, 고유식별정보 중복 미흡, 필수 동의 속 프로모션 3분류, 항목 태그 상세 표, 안내문 대상의 거부권 누락 비지적 (pattern 1.0.9)
- [ ] 색 강조 임계값 50 재검토 — R1 지표가 나온 뒤 (2026-12-12 정합: 근거는 41장 실측 167줄·사용자 확인 6줄, 간격 41.05~60.06. `backend/data/thresholds.yaml:77-81`, `docs/architecture/임계값_근거목록.md`)
- [ ] (기록만, 2026-11-25 사용자 지시) 불이익 문장으로 B형(사실상 필수)이 된 블록의 `type_source`가 `assumed`로 남는 문제 — 보고서에 '유형 추정'으로 보일 수 있음. `case_router.detect_type`은 `coercion_other`·`consent_demand`에 걸리면 `inferred`, 아무것도 안 걸리면 마지막 줄에서 `B`/`assumed`를 돌려준다 — 불이익 문장이 B형 근거인데 출처는 '추정'으로 남는다. `type_source`는 블록 API 응답(`main.py` 블록 직렬화)으로 나가고, `rule_engine`은 `assumed`이면 `allow_assumed` 없는 B형 점검을 건너뛴다 — 고칠 때 판정 변화(행 단위 diff)를 함께 본다
- [ ] (남은 과제, 2026-12-06 사용자 결정 — 외부 감사 S2-10 '수용한 한계') A형 안내문 CMN-03-01 등급 역전: '법령 언급뿐'·'기간만'·'법령명+기간' 보유기간은 미흡인데 목적·보유기간을 아예 적지 않으면 A1-02 확인필요(권고)라 적은 쪽이 더 나쁜 판정을 받는다(안내문 전환 대상 블록도 같음). 법 제22조제3항은 목적·보유기간을 요구하지 않는다. 2026-11-19 보유기간 판정 표와 함께 재검토(`docs/audit/05_판단자료_보류건_2026-12-06.md` S2-10, 정답 11행·실제 캡처 테스트 3개 관련)
- [ ] (TASKS 후보, 외부 감사 MANUS CMN-2-001·Claude S2-04 후반) CMN-03-02 가독성 — 중요 내용과 배경의 명도 대비(본문보다 낮은 회색 글씨) 점검. 임계값은 실측 뒤 사용자 결정(small_text_ratio_max 0.80 결정 기록 S2-22와 함께). DOM·CSS 은닉은 범위 밖
- [ ] (쟁점, 2026-12-12 CMN-2-001 내부 실측 — 이번 감사에서 고치지 않음, 사용자 지시) **색 강조 줄과 대비 점검의 충돌**: 대비가 낮은 중요 줄의 다수가 색 강조 줄이다(user_signup_form 회색 배경 위 연파랑, 대비비 2.6, color_highlight 참 ΔE 60~62). 명도 대비 점검을 넣으면 같은 줄이 '강조함'(CMN-04-01 근거)과 '대비 낮음'(CMN-03-02 지적)이 된다. 대비 기준을 정할 때 함께 다룬다(`docs/metrics/cmn_2_001_contrast_2026-12-12.md` 관찰 1).
- [ ] (쟁점, 2026-12-12 CMN-2-001 내부 실측 — S2-22 재측정 때, 사용자 지시) **CMN-03-02 는 항목의 모든 줄이 0.80 미만일 때만 지적한다**(`rule_engine._check_small_text` 의 all). 글자 높이 비율 0.66·0.72 인 중요 줄 2줄이 같은 항목의 다른 줄 때문에 적합이다(mobile_employee_spouse_01 블록 1 보유기간, web_vendor_worker_thirdparty_01 블록 1 제공받는 자). 줄 조각·괄호 주석을 위한 의도인지 함께 본다(같은 문서 관찰 3).
- [ ] (판정 기준 쟁점, 2026-12-12 사용자 지시 — 평가용 세트 4 첫 측정) **플랫폼 내 맞춤형 광고 노출이 정보통신망법 제50조 광고 전송인지 — new_06·07·12 C5-02.** 정답은 R2-c 기준 1('처리 동의만 있고 광고 수신 동의 블록 없음 → 미흡')로 미흡이고, 도구는 new_06·12 적합, new_07 은 C-1(일반)로 라우팅돼 C5-02 를 평가하지 않음(`docs/metrics/eval4/first_measurement.md`). 자사·제휴 지면에 노출하는 맞춤형 광고(행태정보 기반)가 전송자가 수신자에게 보내는 '광고성 정보 전송'인지 정해야 기준 1의 적용 범위가 정해진다
- [x] (2단계 보류, 2026-12-13 — 평가용 세트 4 원인 분석) **라벨 열 표 값 칸의 '필수'·'선택' 항목 표지.** 원리 1(표 칸 안의 표지는 헤더가 아님)을 라벨 열 표(왼쪽 라벨 오른쪽 값 칸)까지 넓히면 회귀 세트 mobile_offlineqr_marketing_01 의 보유기간 값 둘째 줄 '선택동의철회 시까지'가 블록 1에 돌아와 보유기간 강조(굵게·밑줄, 육안 확인)가 인식되고 CMN-04-01 이 미흡 → 적합(정답 미흡)으로 나빠진다. 고치기 전 미흡은 '보유기간 강조 없음'이라는 틀린 이유로 맞았던 것이고, 정답 미흡의 근거는 홍보 연락 사실 미강조(보고서 슬라이드 22 ⓑ)다. CMN-04-01 의 중요 내용 묶음 판정(한 줄이라도 강조면 충족)과 함께 다뤄야 한다 — 사용자 결정 필요. 2026-12-13 결정(종류마다 강조) 뒤 측정: 라벨 열 표 + 결정대로(종류 안 모든 값 줄)면 offlineqr 는 미흡 유지(나빠짐은 결정 쪽 8행), 라벨 열 표 + 줄 모으기 한정이면 회귀 세트 나빠짐 0(offlineqr 미흡 사유 '홍보·판매 권유 목적의 연락'), 평가용 세트 4 는 라벨 열 표로 바뀌는 행 없음 — CMN-04-01 구현과 함께 넣는다 — **완료(2026-12-13, CMN-04-01 주 문장 구현과 함께)**: 회귀 세트 나빠짐 0, offlineqr CMN-04-01 미흡 유지(사유 '홍보·판매 권유 목적의 연락').
- [x] (2단계 남은 것, 2026-12-13 → 2026-12-15 6단계, 패턴 1.0.89, `tests/test_preamble_title.py`) **구분선 위의 동의 제목이 화면 머리말로 빠짐(new_03·new_04).** 맨 앞 조각(헤더·컨트롤·슬롯 없음)은 화면 제목으로 보고 블록에서 뺀다(`build_blocks` leading preamble). '…동의'로 끝나는 동의 이름 제목까지 빼므로 new_04 는 제목 '마케팅 수신 동의' 없이 판정되고, new_03 은 제목이 빠진 데다 '…이용동의에 거부할수있습니다'를 거부권 문장으로 읽지 못해(`slots.refusal_right.sentence` 에 '동의에 거부할 수' 문형 없음) A형으로 분류된다(CMN-01-02 미흡이 새로 남 — 정답은 [필수] 동의). 제목을 붙이면 회귀 세트에서 블록 제목·유형이 바뀔 수 있어 행 단위 diff 가 필요하다
- [ ] (2단계 남은 것, 2026-12-13) **번호 붙은 라벨의 슬롯 미탐(new_02).** '1.개인정보 수집목적 및 이용목적'·'2.수집하는개인정보 항목: …'처럼 번호가 붙은 라벨을 라벨로 읽지 못해 목적·항목·보유기간 슬롯이 0개 → CMN-03-01 '찾지 못함' 미흡(정답 적합), 안내문 전환 대상(CMN-01-01) 미인식
- [ ] (2단계 원리 3 보고, 2026-12-13) **조각 블록이 판정 단위와 따로 목록에 남음.** 레이아웃 블록은 세로 위치로 잘려 서로 포함·겹칠 수 없다. 평가용 세트 4에서 본 포함·겹침(new_01 블록 2, new_04 블록 3·4)은 판정 단위 병합(`pipeline.resolve_units`)이 조각을 앞 단위에 합쳐 평가하면서 조각 블록을 따로 남긴 것이고, 원리 1·2로 이 셋은 사라졌다. 남는 조각 블록(간주 문장·제목 조각 등)을 목록에서 없애려면 블록 API 목록·번호, judgments.yaml 블록 번호, 보고서가 바뀐다 — system-architect 검토 필요
- [x] (2026-12-13 사용자 결정 — 3단계 B 영향 측정 `docs/metrics/history.md`) **CMN-04-01 종류마다 강조.** 중요한 내용 종류(①~④)마다 강조가 있어야 충족, '한 줄이라도 강조면 충족' 안 씀. 측정: '종류 안 모든 값 줄 강조'로 읽으면 회귀 세트 나빠짐 8행(CMN-04-01 7·B1-02 1)·평가용 세트 4 new_06 나빠짐 — 원인은 종류에 든 줄 모으기(라벨 조각을 값으로 셈, 칸 경계 오류, 줄 이어 찾기가 다른 칸·각주까지 묶음, 보유기간 법령 보존 단서 줄, 여권번호 재언급 설명 문장). 구현 전 사용자 확인 필요: 한 종류 안에서 어느 줄이 강조돼야 하는지(값 칸의 주 문장만인지, 단서·각주·재언급까지인지). 줄 모으기를 같은 칸·같은 문단으로 한정하면 회귀 세트 나빠짐 0이지만 new_06 은 슬롯 탐지 결함('활용①'이 항목 칸)으로 나빠짐. 정답 메모 점검: offlineqr CMN-04-01 메모 '목적 줄 강조 안 됨'은 캡처(목적 줄 굵게·밑줄)와 다름, sgi '제공받는자' 줄 강조 계측 누락. — **완료(2026-12-13 두 번째 결정 '값 칸의 주 문장', `tests/test_emphasis_main_sentence.py`)**: 회귀 세트 나빠짐 0, offlineqr 정답 메모 정정.
- [ ] (비전 과제, 2026-12-13 사용자 지시 — 이번에는 고치지 않음) **강조 계측 누락.** 실제로 굵게·밑줄인 줄을 강조 아님으로 잰다: 회귀 세트 mobile_offlineqr_marketing_01 보유기간 첫 줄 '회원탈퇴/제명시(5일 이내 삭제) 또는'(둘째 줄 '선택동의철회 시까지'는 강조로 잼), mobile_sgi_insurance_01 '제공받는자:(주)서울보증보험, (주)유세이프' 줄. 지금 판정은 다른 줄 덕에 맞는다(offlineqr 보유기간은 같은 칸 둘째 줄, sgi 제공받는 자는 그 칸에 잘못 묶인 '제공 목적' 줄 — 칸 경계 결함도 함께 볼 것). 굵기(stroke_density)·밑줄(has_underline) 계측을 이 줄들로 실측해 원인을 본다(임계값 변경은 사용자 결정 후).
- [ ] (TASKS 후보, 2026-12-07 사용자 결정 ⑨ — 외부 감사 S2-20) CMN-04-01 고시 제4조제2호 점검: "동의 사항이 많아 중요한 내용이 명확히 구분되기 어려운 경우" 중요한 내용을 그 밖의 내용과 별도로 구분해 표시했는지(별도 구분 표시 — 지금은 제1호 강조 4속성만 본다). 판정 기준·임계값은 사용자 결정 후
- [ ] (2차 감사 범위 — 프런트엔드, 2026-12-12 사용자 지시) 검수자가 적합·해당없음을 지적(위반·미흡·확인필요)으로 바꾼 행은 제출용 보고서에 '컨설턴트 검토 결과 …(으)로 판정했습니다.' 고정 문장만 나가고 내부 보고서 4-1절에 「제출용 사유 보완 필요」가 붙는다(2026-12-11 결정 ②, `backend/app/services/report.py` `client_reviewed_text`). 같은 표시를 검수 화면의 판정 카드에도 보이게 한다(지금은 보고서에만 있음).
- [x] (2026-12-12 기록 방식으로 처리 — 2026-12-11 사용자 결정 ④: engine_version·runtime_versions 기록(result_hash 미포함), 재평가 때 버전 칸 갱신, 모델 파일 불일치 안내. 버전을 해시에 넣는 것은 프로젝트 전체 감사 안건) (재감사 후 system-architect 검토, 2026-12-07 사용자 결정 ⑧ — 외부 감사 S6-02) 결정론 버전 5종이 엔진 코드(rule_engine·case_router·slot_detector 등) 변경을 반영하지 않는다 — 같은 입력·같은 버전 5종인데 코드만 바뀌어 result_hash 가 달라질 수 있음. 엔진 버전(또는 코드 해시)을 결정론 계약에 넣을지는 결정론 계약 변경이라 이번에는 하지 않음
- [x] (2026-12-07 패턴 1.0.67 ROUTE-AD-RECEIVE로 해결 — 제목 '광고'+'수신' + 본문 광고 발송 문장이면 마케팅 영역, 47단위 판정 변화 0) (2026-12-06 발견, 야간 묶음 동의 구현 중) 제목이 '[선택] 광고 수신 동의'·'[선택] 야간 광고 수신 동의'처럼 '광고성 정보'가 아닌 '광고 수신'이면, 본문에 광고 발송 문장이 있어도 블록이 C-5(마케팅)가 아니라 C-1(일반 수집)로 라우팅되어 C5-02·C5-04 등 광고 규칙이 적용되지 않는다(이번 변경 전부터, `case_router` 영역 판정). '[선택] 광고성 정보 수신 동의'는 C-5. 고칠 때 영역 패턴 변경의 판정 변화(행 단위 diff)를 함께 본다 — 사용자 결정 필요

## R1: 측정 기반 (사용자 확정 2026-11-18, `docs/meetings/decisions.md`)

근거 회의록: `docs/meetings/2026-11-18-가장큰약점과-R1-측정기반.md`

**확정 범위:** 판정 지표 + 틀린 건마다 OCR 오인식 원인 여부 표시.

**지표 정의 (단위: (캡처, 블록, 규칙))**
- 오탐: 검수 적합·해당없음 / 도구 위반·미흡
- 과대 판정: 검수 미흡 / 도구 위반 (잘못된 위반으로 별도 집계)
- 미탐: 검수 위반·미흡 / 도구 적합·해당없음
- 보류: 검수가 확정했는데 도구가 확인필요 — 오류가 아니라 보류율로 따로 집계

**게이트:** 판정 목록 안의 잘못된 위반(오탐 중 도구 위반 + 과대 판정)이 0건이 아니면 테스트 실패.

**목록 밖 지적:** 건수만 집계. 도구가 낸 위반은 전부, 미흡은 새 캡처분만 판정표로 사용자가 맞음/틀림을 판정하고, 판정한 것은 목록에 넣어 게이트 감시 대상으로 옮긴다.

**데이터셋:** 개발용(dev)/평가용(holdout) 구분과 화면 유형(kind)을 둔다. 기존 실제 캡처 7장은 dev. holdout은 판정 후 고정하고 규칙 튜닝에 쓰지 않는다. Case 유형 칸별로 고르게 모으고, 양호 화면은 도구가 생성한 양호 HTML만으로 채우지 않고 실제·수작업 화면을 섞는다.

**수집 목표(확정):** 평가용 20장 + 개발용 10장. 테마는 라이트만(다크 모드 제외).

| 유형 | 평가용 | 개발용 |
| --- | --- | --- |
| 양호해 보이는 웹 가입·동의 | 5 | 2 |
| 모바일 앱 | 5 | 2 |
| 토글 화면(웹 또는 모바일) | 3 | 2 |
| 서면 동의서(스캔본과 휴대폰 촬영본 섞기) | 3 | 2 |
| 제3자 제공·국외 이전·마케팅 선택 동의 | 4 | 2 |
| 합계 | 20 | 10 |

화면 속성은 `device`(web|mobile|paper)·`control`(checkbox|toggle|radio|none)·`layout`(page|modal|list) 세 가지(테마 속성 없음). 웹은 브라우저 전체 페이지 캡처 1장. 수집 목록·캡처 방법은 `docs/collection/r1_capture_plan.md`.

**판정 주체:** 검수 책임자(사용자) 1인.

**할 일**
- [x] 지표 스크립트·보고서 (`scripts/measure_accuracy.py`, `backend/app/services/accuracy.py`, `docs/metrics/accuracy_report.{json,md}`)
- [x] 잘못된 위반 0건 게이트 테스트 (`tests/test_accuracy.py::test_no_wrong_violations_in_judged_list`)
- [x] 판정 대상 CSV (`scripts/review_sheet.py --unjudged`, 첫 결과 `docs/metrics/review_sheet_unjudged_violation.csv` 1건)
- [x] 데이터셋 구분(dev/holdout, device·control·layout) — 기존 7장 dev
- [x] 수집 계획서 (`docs/collection/r1_capture_plan.md`)
- [ ] 캡처 수집 (사용자)
- [ ] holdout 판정 (사용자)
- [x] 목록 밖 도구 위반 1건 판정 (사용자, `user_signup_form.png` 블록 3 `CMN-05-02` → 확인필요, judgments.yaml 반영)
- [x] CMN-05-02 "최초 진입 상태" 반영 — 업로드 시 캡처 단위 `capture_state`, 패턴 1.0.10, API 0.4.1, DB 마이그레이션(자동 백업·실패 시 중단)
- [x] 블록 불일치 4건 — 헤더 인식의 OCR 오타 보정·문장부호 정규화를 제목 비교에 적용
- [x] 통합 안내서(2025.7.) PDF 134쪽(인쇄 132쪽) 한 쌍 캡처·원문 대조 — 고지 양식(미흡 기대, 2026-11-19 용도 변경)·동의 양식(대조, 미흡 기대) (`tests/fixtures/candidates/paper_guide2025_*`)
- [x] 위 2장 블라인드 판정·고정 (2026-11-19, holdout 판정 10건 → `tests/fixtures/real/`)
- [x] 평가용 첫 측정(10건: 일치 5, 오탐 3, 보류 2, 잘못된 위반 0)의 틀린 건을 개발용·합성 화면으로 재현해 고침(패턴 1.0.16): 문장형 안내문 슬롯(A1-02), 머리글 장식 기호 제거(CMN-03-01), 요청 응대 = 계약 이행(CMN-01-01, 법 제15조제1항제4호 후단), 글자 선택지 쌍 = 동의 수단(CMN-05-01, 상태 null). 원인 분석에 쓴 2장은 `analysed: true`로 표시, 재측정 10/10 — 일반화 성능 아님(`docs/metrics/history.md`)
- [x] `tests/test_judgments.py`는 dev만 대조, holdout은 지표 보고서·history로 봄. 잘못된 위반·블록 불일치 게이트는 holdout 포함 (2026-11-19)
- [ ] 양호 화면: 수집 중 실제 양호 화면, 없으면 사용자 제작 3장(고지 양식 1, 마케팅 1, 제3자 제공 1) — 체크리스트 `docs/collection/optional_consent_checklist.md`
- [x] 안내문(A형) 강조 의무 없음, 안내문 대상 블록 강조 누락 미지적(민감·고유식별·주민번호 예외), 보유기간 업무 행위 + 등 + 목적 달성 양호, 안내문 속 거부권·불이익 문구 → CMN-01-02 미흡 (2026-11-19)
- [ ] 실제 데이터가 있는 DB로 마이그레이션 재확인 (2026-11-18 실제 PC DB는 모든 테이블 0행이었음)
- [x] 지표 수정(개발용 안내 문구, 확인필요→위반 집계, 블록 제목 확인, 블라인드 판정표·미탐 후보)
- [x] `scripts/sanitize_capture.py` (보안 검토 반영: 알파·투명·16bit·CMYK·다중 프레임 거부, 임시 파일 저장)
- [x] 다크 모드 "지원 범위 밖" 안내 (판정 로직 변경 없음)

## 다음 세션 시작점 (2026-11-25 마감 기준, HEAD는 이 커밋)

**현재 상태(2026-11-25):** 카탈로그 1.3.0, 패턴 1.0.37, 임계값 1.0.13, ISMS-P 매핑 1.4.0, API 0.4.8, 템플릿 consent-v1. 개발용 후보 5개 판정 단위(6장: 카카오 묶음·여권·웨딩·배우자·캐세이, 채우기안 `docs/collection/개발용_판정채우기안_2026-11-25.md` 9절)를 모두 가져왔다 — **개발용 89행 전부 일치**(튜닝 데이터라 정확도 아님), **전체 358/401 일치, 잘못된 위반 0**(회귀 세트 수치는 일반화 지표 아님). pytest 전체 1139 통과(실제 OCR 포함). 후보 폴더에 남은 캡처는 `web_cs_signup_01.png`(평가용 제외 — `user_signup_form.png`와 같은 화면)뿐이다.

**2026-11-25 마감 작업:** OCR 오독 보정 절 `normalize.ocr_corrections` 분리·'엠버십→멤버십'(패턴 1.0.37, 넣는 조건 3가지는 decisions.md), 웨딩 가져오기, 카카오 표 분할 안 함(`docs/metrics/kakao_table_split_2026-11-25.md`), 실사용 점검 서버 준비(127.0.0.1:8010, 임시 저장소 `C:\Users\user\ppcheck_trial\storage`, 결과 `C:\Users\user\ppcheck_trial\results`, 실행 스크립트 `C:\Users\user\ppcheck_trial\run_trial.py` — 저장소 밖).

**바로 할 일(2026-11-25 이후):**
1. 사용자 실사용 점검 의견(신세계디에프 3화면: 카카오 회원가입 묶음 / 캐세이 제3자 제공 / 마케팅 수신 목록) 받기 → 판정 기준 질문은 decisions.md, 도구 결함은 원리 테스트(변형 3종 + 고치기 전 실패 확인)로 고친다.
2. [x] (2026-11-25 사용자 결정) OCR 보정 '결우→경우' 유지 — 넣는 조건 (2)를 '도메인 용어 또는 판정 패턴이 기대는 말'로 수정(decisions.md)
3. 아래 '다음 작업'에서 남은 항목: 카카오 검은 푸터를 기준선 표본에서 빼기(결정 9 후속), 묶음 둘째 장 앱 제목줄, 서로 다른 동의가 같은 구조 표로 이어지는 화면(재검토 조건).
4. 일반화 측정은 새 캡처가 생길 때까지 보류한다(방침 그대로).

**실사용 점검 의견 처리(2026-11-27 승인, decisions.md 2026-11-27):** 순서 11 → 15 → 1 → 3 → 13 → 18·20·21 → 답 받은 항목(2·16·17·14·7·4·24) → 5·19·10 → 6 → 설계 8·22·23. 항목마다 원리 테스트 고치기 전 실패 확인·단계별 커밋.
- [x] 11 C-5 양호 HTML 체크박스 분리(consent-v2) — [x] 15 제3자 제공 '목적' → 제공받는 자의 이용 목적
- [x] 1 기본 경로 확인필요 문장 생략(패턴 1.0.38) — [x] 3 강조 건너뜀 사유가 계측을 따름(패턴 1.0.39, 스냅숏 after29)
- [x] 12·13 C-5 전송 매체·수신거부 행, 야간 수신 동의 양식(consent-v2, `tests/test_html_marketing_night.py`)
- [x] 18·20·21 사유 문장(패턴 1.0.40, 스냅숏 after30, `tests/test_reason_wording.py`)
- [x] 2 줄바꿈 이음 확인 표시(양호 HTML, `tests/test_html_line_join.py`) · 실사용 재분석 스크립트 `scripts/trial_analysis.py`
- [x] 16 띄어쓰기 확인 표시(패턴 1.0.41 html_hints.spacing, 스냅숏 after31, `tests/test_html_spacing_check.py`, '이내삭제'처럼 짧게 붙은 낱말은 못 잡음)
- [x] 17 목록 항목 양호 HTML 안내 + 빈 양식(패턴 1.0.42 블록 데이터 list_item, 스냅숏 after32, `tests/test_html_list_item.py`)
- [x] 14 제3자 제공 양호 HTML 연락처 행(선택형 수령자·연락처 있음은 생략, `tests/test_html_recipient_contact.py`)
- [x] 7·4 법령 보존 보유기간 행(제21조 분리 보관)·법적 근거 A안(`tests/test_html_retention_law.py`, CLAUDE.md 반영)
- [x] 24 목록 항목 CMN-03-01·C5-03 확인필요(패턴 1.0.43, 스냅숏 after33, 회귀 세트 9행 정정 — 2026-11-28 결정 (나))
- [x] 5·19 사유 구분(목적 원문·블록 제목 인용, 패턴 1.0.44, 스냅숏 after34, `tests/test_reason_distinct.py`)
- [x] 10 CMN-01-03 질의에 블록 수집 항목 인용(패턴 1.0.45 manual_questions, 스냅숏 after35)
- [x] 6 보고서 근거 위치 1단계(행 라벨 + 셀 합친 좌표, `tests/test_report_locations.py`; '표 N'은 구조 과제)
- [x] 8 안내문 블록 합치기(API 0.4.9 consent_block_ids, `tests/test_html_combined.py`, 카카오 표 3·4 누락 해결)
- [x] 22 보고서 판정 근거 조문(사유에 인용된 조문, 카탈로그 전체는 내부용 열, 패턴 1.0.46 CMN-01-01 조항 인용)
- [x] 23 고객 제출용 보고서(API 0.4.10 audience=client, `backend/data/report_client.yaml`)
- [x] (2026-11-28) 실사용 3화면 재분석(저장소 밖 ppcheck_trial/results2, `scripts/trial_analysis.py`) — 판정 변화는 목록 화면 CMN-03-01 3행·C5-03 2행(적합→확인필요, 의견 24)뿐. 실사용 점검 의견 24건 처리 완료(버전: 카탈로그 1.3.0, 패턴 1.0.46, 임계값 1.0.13, 매핑 1.4.0, API 0.4.10, 템플릿 consent-v2)
- [ ] (다음 후보) 카카오 표 3 목적 칸의 OCR 잡음 'K'(오른쪽 아이콘)가 합친 양호 HTML 에 들어감, '이내삭제'처럼 짧게 붙은 띄어쓰기 누락은 표시 못 함(확대 재인식 조사 과제와 함께), 검수 화면(프론트엔드)에 제출용 보고서 내려받기 버튼 없음(API 만). 점검용 스크립트(실사용 3화면 재분석·HTML 출력)는 저장소 밖 scratchpad 에 있었으므로 필요하면 `scripts/` 에 다시 만든다(offline.analyse_files → 블록별 render)
- [ ] (조사 과제, 의견 16) 작은 글씨 확대 재인식으로 OCR 띄어쓰기가 돌아오는지 실측(ocr-vision-engineer). 바뀌면 전체 OCR 결과가 바뀌므로 회귀 전부 재확인
- [ ] (구조 과제, 의견 6) 근거 위치에 '표 N' 번호 — 블록 안 표 경계 정보 필요
- [ ] (확인만) privacy-lawyer 의 로컬 law-own 조회 실패 — PATH 에 `%APPDATA%\fnm\aliases\default` 가 빠진 문제인지 확인. 참고: 2026-11-21 기록상 연결된 상태에서도 `get_law_text` 만 NOT_FOUND 였다(아래 6번) — 이번 증상(조문 조회 NOT_FOUND)과 같을 수 있음

**실사용 점검 2차 의견 처리(2026-12-01 승인, decisions.md 2026-12-01):** 순서 1 → 10·11·12·13 → 20 → 4~9 → 14·15 → 16·17·18 → 19 → 3, 끝나면 실사용 3화면 results3 재분석·results2 대비 요약. 항목마다 원리 테스트(고치기 전 실패 확인)·따로 커밋·푸시.
- [x] 1 블록 안 여러 표 — 판정 로직까지 모든 표(CMN-01-01 목적 판단·인용, CMN-03-01 표마다, CMN-01-03 질의 항목 인용), 머리글 행 표 경계 수정(패턴 1.0.47, `tests/test_block_tables.py`, 스냅숏 after37)
- [x] 10 안내문 전환 대상 CMN-03-01 '법령 언급뿐' 사유에 법 제21조제1항 단서·제3항(패턴 1.0.48)
- [x] 11 CMN-01-01 사유 끝 분리 단서(패턴 1.0.49)
- [x] 12 다른 동의 구절에서 뺀 정보 유형을 CMN-01-01 사유에(결정 A, 패턴 1.0.50)
- [x] 13 제3자 블록 질의(제공 항목 최소성은 B2-02 로 합침, 필수 블록 CMN-02-01 거부되는 서비스 범위, 패턴 1.0.51)
- [x] 20 법적 근거 칸이 카탈로그로 돌아가는 미흡·위반 사유에 확정 조문 인용(패턴 1.0.52, privacy-lawyer 대조, 확정 근거 없는 4유형은 history.md 목록 — 사용자 확정 필요, A형 law_missing 의 시행령 인용 쟁점 포함) → [x] 후속(2026-12-02 사용자 결정, 패턴 1.0.53, `tests/test_reason_citations_scope.py`) 4유형 인용·A형·전환 대상의 시행령 제17조제3항 제외
- [x] 4~9 제출용 보고서([x] 4 범위 문장, [x] 5 목록 대신 범위 한 줄, [x] 6 질의서 합치기·상세 화면 제출 요청, [x] 7 현장 확인 항목 구분, [x] 8 '화면으로 확인한 범위에서 적합'(내부·제출 모두), [x] 9 안내서 명칭 통일(report_client.yaml names), 범위 문장, 목록 대신 범위 한 줄, 질의서 합치기·상세 화면 제출 요청, 현장 확인 항목 구분, '화면으로 확인한 범위에서 적합'(내부·제출 모두), 명칭 표기 통일)
- [x] 14 양호 HTML 검토 사항 상자(`tests/test_html_review_box.py`) · [x] 15 야간 수신 동의 양식 단순화(`tests/test_html_night_attach.py`)
- [x] 16 야간 전용 블록 C5-01 해당없음(정답 2행 재검토, 패턴 1.0.54) · [x] 17 CMN-01-02 C형 제외(패턴 1.0.55) · [x] 18 외국 법인 표지 질의(B2-02·C3-02, 패턴 1.0.56)
- [x] 19 매핑 1.5.0 — 2026-12-02 범위 축소: CMN-02-02 만 제3자 블록 3.3.1-2 추가(CMN-02-01 제외, 항상 붙는 질의라 코드 상태를 의미 없이 낮춤). 코드 상태 변화는 회귀 세트 3장 3.3.1-2 미흡뿐(sgi·inquiry·shinhan, `tests/test_mapping_third_party_refusal.py`)
- [x] 3 색인 CSV 71행 SPAM-OUT-01 문구(`tests/test_rule_index_csv.py`, 빌드 입력 아님) · [x] trial_analysis review_sheet.csv 전체 판정표(`tests/test_trial_review_sheet.py`)
- [x] (감사 결과 합칠 때 처리, 의견 3 범위 밖) 색인 CSV 의 나머지 차이 11행 — 법적 근거 10행(A3-01·A6-03·A7-03·A7-04·C3-02·C5-05·C8-01·CMN-05-01·CMN-06-01·SPAM-OUT-02), B2-02 자동화 수준(partial) 1행. 감사가 끝날 때까지 고치지 않음(2026-12-02) — **2026-12-07 해소**(사용자 결정 ⑩, 외부 감사 S5-05·S5-06·MD-F01·F02·D-5-001·002): 카탈로그 원본 기준으로 19행(원래 11행 + 2026-12-07 카탈로그 1.3.2~1.3.4 변경 8행) 동기화, `tests/test_rule_index_csv.py` 72개 전체 대조
- [x] (2026-12-02) 실사용 3화면 재분석(저장소 밖 ppcheck_trial/results3) — results2 대비 판정 변화는 목록 화면 C5-01 블록 4 확인필요→해당없음(야간 전용, 의견 16)과 CMN-01-02 블록 3·4 행 빠짐(C형 제외, 의견 17)뿐, ISMS-P 코드 상태 변화 0(캐세이 3.3.1-2 는 CMN-05-01 미흡으로 그대로, CMN-02-02 적합이 기여만 추가). 나머지는 사유·질의·법적 근거 문구와 '화면으로 확인한 범위에서 적합' 표시. review_sheet.csv 는 전체 판정표(18·12·36행). 버전: 카탈로그 1.3.0, 패턴 1.0.56, 임계값 1.0.13, 매핑 1.5.0, 템플릿 consent-v2

**감사(2026-12-02):**
- [x] 1단계 스팸 안내서 8차 조사(`docs/audit/01_근거원천_스팸안내서8차.md`) — 결정 대기: D1 쿠폰 예외 삭제(④), D2 Q&A 01-01 '명시적 신청'(③), D3 전송매체 유형 고지(신설), 질의 보강 N2~N4, ①·② 쪽수·출처명 갱신
- [x] 감사 묶음 `scripts/build_audit_pack.py`(태그 audit-base-2026-12 = c6489ca, 저장소 밖 ppcheck_audit/pack_c6489ca.zip, `tests/test_build_audit_pack.py`)
- [x] 외부 전송 승인(2026-12-02 사내 컴플라이언스 승인, 가명화 없음) — security-engineer 점검(개인정보 값·자격증명 0건)을 AUDIT_MANIFEST.md 에 적고 다시 만듦(매니페스트만 바뀜)
- [x] (감사 결과 합칠 때 처리) 색인 CSV 나머지 11행(법적 근거 10·B2-02 자동화 수준 1) — 감사자 발견 여부 확인용으로 감사가 끝날 때까지 고치지 않음 — **2026-12-07 해소**(사용자 결정 ⑩, 외부 감사 S5-05·S5-06·MD-F01·F02·D-5-001·002): 카탈로그 원본 기준으로 19행(원래 11행 + 2026-12-07 카탈로그 1.3.2~1.3.4 변경 8행) 동기화, `tests/test_rule_index_csv.py` 72개 전체 대조

### 이전 시작점 (2026-11-24 마감 기준)

**사용자 방침(2026-11-24):** 새 캡처 없이 기존 신세계디에프 동의문으로 계속 진행한다. **일반화 점수 측정은 새 캡처가 생길 때까지 보류**한다(회귀 세트 수치는 일반화 지표로 보고하지 않는다). 합격선 다섯 가지·멈춤 조건·사례별 패치 방지 테스트 원칙(변형 3종 이상, 고치기 전 실패 확인, 특정 캡처 문구 금지)은 그대로다. 단계마다 따로 커밋·푸시하고 같은 판정 행 before → after를 `docs/metrics/history.md`에 남긴다.

**다음 작업(이 순서):**
1. R3 판독 — 항목마다 원인 실측 → 합성 재현(고치기 전 실패 확인) → 수정
   - [x] (2026-11-24, thresholds 1.0.11, `tests/test_system_bars.py`, history.md R3-1) 휴대폰 상태바·브라우저 주소창 영역을 컨트롤·본문·강조 기준선 표본에서 제외(위치·구조로 판별, 문구 목록 금지) — 가장자리·폭 전체 한 색·화면보다 어두움·폭 16% 이하·한글 없음. 내비게이션 바 포함
   - [x] (2026-11-24, 패턴 1.0.31, `tests/test_sentence_slot_span.py`, history.md R3-2) 카카오형 거부권 문장 — 실측: 인식은 됨, 확인필요는 CMN-02-02 기본 판정(pass) 때문. 판독 결함(문장 슬롯이 한 줄만 담음, 44개 중 31개)을 고침. **CMN-02-02 적합 기준은 사용자 결정 대기**
   - [x] (2026-11-24, thresholds 1.0.12, `tests/test_toggle_state.py`, history.md R3-3) 토글 스위치 판독 신뢰도 점검 — 실제 토글 0개, 합성 36개 중 9개 '꺼짐' 확신 오류 → 꺼짐은 연한 무채색일 때만, 그 밖 null
2. [실측 완료 2026-11-24, `docs/metrics/color_threshold_review_2026-11-24.md` — 아닌 줄 최대 41.05·색 줄 최소 60.06, 50 유지 권고, **승인 대기**] 색 강조 임계값(`color_distance` 50) 재검토 — 41장 전체에서 강조 판정 대상 줄의 ΔE 분포 실측(검수 판정상 강조인 줄 / 아닌 줄, 50 근처 여유 포함). 임계값 변경은 실측 결과와 수정안만 내고 **구현은 사용자 승인 후**
   - [ ] (후속, 2026-11-24 결정 9) 카카오 검은 하단 푸터 행(이용약관·개인정보처리방침·Copyright)이 레이아웃 블록 기준선 표본에 들어가 배경색을 끌어내림 → 거부 문장 2줄이 배경 분기(background_contrast_min)로 색 강조가 됨(판정 영향 없음). 푸터를 레이아웃 기준선 표본에서 빼는 것을 위치·구조로 설계(R3-1 시스템 띠와 같은 계열)
3. 1·2가 끝나면 R4(사유 인용을 원문 띄어쓰기로, 검수 화면의 글자 선택지 상태 표시, 여러 이미지 판정) **작업 계획만** 먼저 보인다
   - [x] (2026-11-24) 결정 8 CMN-02-02 화면 기준 적합(패턴 1.0.32), 결정 9 색 임계값 50 유지(주석 갱신)
   - [x] R4-1 사유 코드로 판단 전환 → 인용 원문화(패턴 1.0.33·API 0.4.8)
   - [x] R4-2 검수 화면 글자 체크·글자 선택지 상태 지정(브라우저 확인)
   - [x] R4-3(1) 여러 장 판정 단위 스키마 `pages: [...]`(system-architect 검토 반영, `tests/test_bundle_judgments.py`)
   - [x] (2026-11-24 결정 10) R4-3(2) 샤넬 묶음 정답 확정 → 가져오기 → 첫 측정(미사용 평가용 참고치: 7행 일치 6, 보류 1 B2-02, 잘못된 위반 0) → `analysed: true`. 미사용 평가 후보는 이제 없음(일반화 측정은 새 캡처가 생길 때까지 보류)
   - [ ] (아키텍트 위험) 묶음 둘째 장 위에 앱 제목줄이 다시 나오는 경우의 블록 분할 — 실제 묶음에서 확인
   - [ ] (2026-11-25 결정, 카카오 표 분할 안 함) 서로 다른 동의가 같은 구조 표로 이어지는 화면이 나오면 '새 동의 제목·컨트롤 = 새 블록' 원칙으로 재검토 — 표 사이 간격은 보조 신호로만, 문구 목록 금지. 실측·판단 `docs/metrics/kakao_table_split_2026-11-25.md`

**2026-11-22 작업(요약):** 첫 미사용 평가용 측정에서 나온 오류 27건을 보고 유형별로 고쳤다. 그래서 평가용 15장(1차 묶음 13 + 통합 안내서 2)을 전부 `analysed`로 돌려 **회귀 세트**로 집계한다(패턴 1.0.22·1.0.23, thresholds 1.0.8, 재검토 49건). 이어 **R2-c 명시적 사전 동의**를 구현했다(패턴 1.0.24, 카탈로그 1.2.0, `seed_data/catalog_version_ledger.yaml` 버전 장부, `tests/test_r2c.py`). 회귀 세트는 재검토 후 일치 152/200, 잘못된 위반 0이다.

**2026-11-23 미사용 평가용 2차(신세계디에프 미사용 화면) 첫 측정:** 새 캡처를 수집하지 않고 기존 신세계디에프 동의문 중 아직 쓰지 않은 것으로 평가용 19장을 만들었다(배정 `docs/collection/holdout2_배정안_2026-11-23.md`, 정답 `docs/collection/평가용2_판정채우기안_2026-11-23.md`, decisions.md 2026-11-23). 결과는 판정 203행에 일치 88(0.4335), 오탐 27, 미탐 4, 기타 30, 보류 54, 잘못된 위반 0이다(`docs/metrics/history.md`). 한계: 같은 고객사, R2-c 기준이 같은 보고서에서 나옴, 유형 쏠림(control none 15, web 13).

**바로 할 일:**
1. 사용자가 오탐 27행("도구 위반·미흡 / 정답 적합·해당없음")을 (가) 판정 수정 / (나) 도구 오탐으로 재검토한다. (가)는 `adjudicated: true` + `blind_status`로 고치고, 지표는 재검토 전·후를 모두 기록한다. (나)는 개발용·합성 화면으로 재현해 고친 뒤 해당 평가용을 `analysed`로 표시한다.
2. A1-02 재검토 대상 목록: 지난번 평가용에서 '보고서 무지적 → 적합'으로 고정한 행이 2026-11-23 기준(안내문은 항목과 처리의 법적 근거 필요, 누락은 미흡)과 어긋나는지 사용자에게 보인 뒤 바꾼다. 행: `mobile_beauty_trial_apply_01` 블록 1, `web_ssgpoint_signup_01` 블록 1(목록), `mobile_smilepay_thirdparty_01` 블록 1(참고).
3. 측정 뒤 구현할 기준: 제3자 제공의 동의 간주·동의 수단 없음은 필수·선택 구분 없이 `CMN-05-01` 미흡이다(CLAUDE.md R2-c 기준, 2026-11-23). 개발용·합성 화면으로 구현한다.
4. 평가용 사본 14장(제휴 같은 서식)은 "평가용 사본 — 사용 안 함"이다. 샤넬 C16·C17 같은 여러 장 묶음 판정은 R4 과제다.

**2026-11-24 구조 개선 0~4단계 커밋(패턴 1.0.25, thresholds 1.0.9):** 5단계는 되돌림(아래). 안내문 전환 대상 블록은 CMN-05-01·05-02 해당없음(민감·고유식별·주민번호 항목이 있으면 계속 점검). 회귀 세트(일반화 지표 아님) 같은 판정 행 309개 기준 일치 198 → 249, 나빠짐 0, 개발용 33/33, 잘못된 위반 0. 평가용 2차 오탐 27 → 5(`docs/metrics/history.md` 유형별 표).
- [x] (2026-11-24, 패턴 1.0.26) 남은 오탐: web_vendor_signup_01·web_vendor_worker_collect_01 블록 1을 도구가 안내문 전환 대상으로 보지 못함 → 거래 제안 협의·상담(계약 체결 과정), '법규'·'고시에 따른'(법령상 의무), 밑줄 OCR '고식'→'고시' 정규화. web_vendor_worker_thirdparty_01 블록 1 CMN-02-02도 해소. 같은 판정 행 309개 기준 일치 249 → 260, 나빠짐 0, 평가용 2차 오탐 5 → 1(#27만 남음). `tests/test_notice_basis_vocab.py`, history.md.
- [x] (2026-11-24 결정 6·7) B형 제3자 제공 수령자 특정 결함 → B2-02 partial(카탈로그 1.3.0). 거부권 문장 패턴(1.0.30) 재적용, web_vendor_worker_thirdparty_01 블록 2 판정 행 재분류(C3-01→B2-01, C3-02→B2-02, `reclassified_from`), B2-02 불가피성 기본 질의는 사유 단위로 판정표·지표 제외. 회귀 세트 308행 일치 261, 나빠짐 0.

**구조 개선 5단계(강조 기준선) — 2026-11-24 재구현 완료(사용자 승인, C → A+B, 단계별 커밋):** 조사 메모 `docs/metrics/stage5_baseline_조사_2026-11-24.md`, 단계별 수치 `docs/metrics/history.md`.
- [x] C-1(패턴 1.0.27): 제3자 제공·국외 이전 블록의 '목적' = 강조 판정 대상(제공받는 자의 이용 목적). finding 변경 0.
- [x] C-2(패턴 1.0.28): OCR이 떼어 읽은 라벨 첫 글자('보' / '유/이용기간') 합치기 — 정확 일치만. split_headers 부작용 수정. finding 변경 0.
- [x] A+B(thresholds 1.0.10): 판정 단위 본문 문장 행 기준선(푸터는 위치로 판별), 4행 미만이면 기존 방식. #27 CMN-04-01 미흡 → 적합(평가용 2차 오탐 27 → 0), 나빠짐 0, 개발용 강조 변경 0. 카카오(본문 3행)·user_signup_form(2행)은 기존 방식 유지.
- [x] (2026-11-24 결정 5, 패턴 1.0.29·API 0.4.7) 강조 여부를 값으로 판단(표는 값 셀, '라벨: 값' 한 줄은 값 부분, 문장은 그 줄). fashion CMN-04-01 좋아짐, 나빠짐 0.

**R2 완료(2026-11-21):** R2-a 배치 6·7 반영으로 72개 규칙 모두 매핑 판단이 기록됐다(매핑 1.4.0, `user_reviewed_pending_auditor`). 결과 요약 `docs/reviews/R2_결과요약.md`.

**law-own 세션 연결(2026-11-21 해결, 일부 도구 문제 남음):** 사용자가 PATH에 fnm 기본 버전 폴더를 넣고 재시작한 뒤 이 세션에서 law-own 도구가 붙었다(search_law·compare_old_new·get_article_history 정상). 다만 `get_law_text`(조문 본문)는 MST 291731·283839 모두 NOT_FOUND만 돌려줘, 본문은 원격 커넥터로 조회했다. 원인(서버 버전·DRF 본문 API 응답) 확인 필요 — 아래 6번.

상태(2026-11-23): 패턴 1.0.24, 임계값 1.0.8, 카탈로그 1.2.0. 판정·정확도 게이트(test_judgments·test_accuracy) 42개 통과. 아래는 2026-11-21 기록 — pytest 전체(실제 OCR 포함) 통과, 프론트엔드 빌드 에러 0. 패턴 1.0.21, 임계값 1.0.7, ISMS-P 매핑 1.4.0(사용자 검토 완료, 인증심사원 검토 전), API 0.4.6, 결정론 버전 5종. 개인정보 보호법 시행령 2026-11-10 개정(타법개정, 제53조제2항만)은 카탈로그 인용 조문과 무관 — 대조 완료, 고칠 인용 없음. 지표: 개발용 33/33(튜닝 데이터라 정확도 아님), 평가용(원인 분석에 사용됨) 10/10, 평가용(미사용) 0건(1차 수집 묶음 판정 전), 잘못된 위반 0. 결정 기록은 `docs/meetings/decisions.md`, 판정 기준은 CLAUDE.md "검수자가 확정한 판정 기준", 검토 자료는 `docs/reviews/`.

**1. 법령 OPEN API 개인 키 연결 → 보류 2건 처리**
- [x] (2026-11-21, 로컬 서버 `law-own` 사용자 범위, http, 개인 키 동작 확인 — decisions.md) 사용자가 open.law.go.kr 개인 키(OC)를 받아 환경 변수 `LAW_OC`에 저장했다(2026-11-20, 값은 대화·문서에 적지 않음). 법령 조회 MCP를 이 키로 다시 연결한다: claude.ai 커넥터 "law mcp"의 서버 URL을 사용자에게 받아(claude.ai 설정 → 커넥터) 사용자가 별도 터미널에서 `claude mcp add --transport http law-own <URL> --header "apiKey: <OC>" -s user` 형태로 추가(키를 대화에 붙여 넣지 않게. 환경 변수 확장을 쓸 수 있으면 그 방법). `/mcp`에서 연결 확인 후 `.claude/agents/privacy-lawyer.md` 도구 목록에 새 도구 이름 추가
- [x] (2026-11-21, 항 번호는 현행과 맞음, 시행일·법률 번호만 고침, 카탈로그 재빌드) 보류 ① 인용 수정 2번 — 정보통신망법 제50조의3 연혁: 구 "영리목적의 광고성 정보 전송의 위탁 등"(①관리·감독 ②소속 직원 간주, 스팸 안내서 7차 PDF 29쪽)과 2026.3.31. 개정(법률 제21500호, 전송자격인증 위탁 의무)의 관계, 카탈로그 SPAM-OUT-01(`seed_data/privacy_compliance_rule_catalog_v1.0.json` 약 2114행)·규칙집(`docs/privacy_compliance_rulebook_v1.0.md` 16·21·650·691행) 인용 항 번호. 판단 불필요한 인용 수정이면 사용자 승인 후 반영, 질의·조건이 바뀌면 배치 5 또는 7 안건으로
- [x] (2026-11-21, '제공' 포함 → Q10 유지) 보류 ② 배치 2 Q10 조건 — 법 제2조제2호 '처리' 정의에 '제공'이 포함되는지 원문 확인·decisions.md 기록. 포함되지 않으면 Q10(A4-02 → 3.3.1-1 + 3.1.1-8)을 사용자에게 다시 묻는다
- [x] (2026-11-21, 일치 — 고칠 것 없음) 같은 연결로 배치 3 조문 원문 대조(법 제28조의8제2항, 제22조의2, 시행령 제17조의2 — 이번에는 안내서 인용본·11-19 조회 기록으로만 봄)

**2. 가림 4장 반입 + 평가용 2장 블라인드 판정표**
- [x] **(2026-11-21 완료: 가림 없이 원본 반입 — 사용자 결정 예외, C68 layout list. 커밋·푸시)** ~~사용자가 그림판으로 가린 뒤~~ `C:\Users\user\Desktop\Toolkit\02. masked`에 저장(대기). 대상: POSQR회원가입_1(평가용, 상단 주소창 전체 → `mobile_posqr_signup_01.png`), 카카오 ssgdf-04_1(평가용, 상단 상태바 → `mobile_kakao_marketing_01.png`), 카카오 ssgdf-03_2·03_3(개발용, 상단 상태바 → `mobile_kakao_signup_01.png`·`mobile_kakao_signup_02.png`). 이름은 제안
- [x] (2026-11-21, 가림 대신 원본 해상도 확인 → sanitize → README 4줄 갱신) 가린 곳을 이미지로 확인 → 알파가 있으면 모든 픽셀 불투명(255)인지 확인 후 저장소 밖에서 RGB로 평면화 → `scripts/sanitize_capture.py --name …` → `tests/fixtures/candidates/` → README 수집 기록의 "(사용자 가림 대기)" 4줄을 실제 파일명으로 바꿈
- [x] (2026-11-21, blind_mobile_posqr_signup_01.csv·blind_mobile_kakao_marketing_01.csv) 평가용 2장은 도구 결과를 보지 않고 `scripts/review_sheet.py --blind <파일> --output tests/fixtures/candidates/review_sheets/blind_<파일>.csv`만. 개발용 2장은 도구를 돌려도 됨(카카오 하단 검은 푸터 다크 모드 오탐은 03_2·03_3로 확인했고 오탐 아님)

**3. 저장소 공개 여부 확인 → 캡처 PNG 커밋·푸시**
- [x] (2026-11-21 비공개 확인) 사용자가 GitHub 설정(Settings → General → Danger Zone → Visibility)에서 공개 여부를 확인해 알려 줌. **그 전까지 캡처 PNG는 커밋·푸시하지 않는다**
- [x] (2026-11-21, 16장 전수 확인·sha256 기록 후 커밋·푸시. 회의 `docs/meetings/2026-11-21-캡처푸시전-육안확인.md`. 원본 4장은 아래 2번에서) 비공개로 확인되면 `tests/fixtures/candidates/`의 1차 묶음 PNG(지금 로컬에만 있는 16장: 평가용 12 — web_josun_member_01, web_restock_alert_01, web_cs_signup_01, web_hotline_report_01, web_ssgpoint_signup_01, mobile_special_order_01, mobile_beauty_trial_apply_01, mobile_voc_event_01, web_inquiry_thirdparty_01, mobile_smilepay_thirdparty_01, mobile_beauty_trial_marketing_01, mobile_offlineqr_marketing_01 / 개발용 4 — web_wedding_member_01, web_passport_info_01, mobile_employee_spouse_01, web_cathay_partner_01)와 가림 4장을 한 장씩 육안 확인한 것만 커밋·푸시(CLAUDE.md 4장 "GitHub 푸시 = 외부 전송"). README "가림 처리" 칸의 "커밋·푸시 보류"를 고친다. 공개 저장소로 확인되면 푸시하지 않고 사용자와 대책(새 비공개 저장소 등)을 정한다

**4. 평가용 블라인드 판정(사용자)**
- [ ] 평가용 14장(1차 묶음 12장 판정표 준비됨, 가림 2장은 2번 뒤) 블라인드 판정 → `scripts/import_review_sheet.py --split holdout --device … --control … --layout …`(속성은 README 수집 기록) → `tests/fixtures/real/` + judgments.yaml(SHA-256 고정). 판정 전에는 도구 결과를 보지 않는다
- [ ] 판정 뒤 `scripts/measure_accuracy.py` 재측정, `docs/metrics/history.md`에 평가용(미사용) 첫 줄(첫 일반화 지표). 틀린 건은 평가용으로 튜닝하지 않고 개발용·합성 화면으로 재현해 고친 뒤 `analysed: true` 표시
- [ ] 개발용 6장도 판정표(`scripts/review_sheet.py`, 블라인드 아님)로 판정 → `--split dev`

**5. 부족분 수집(다음 수집 묶음, 2026-11-20 결정)**
- [ ] 토글 화면 5장(평가용 3, 개발용 2) — 후보 폴더에 스위치형 화면 0장
- [ ] 국외 이전 화면(제28조의8제2항 5개 호가 보이는 동의·안내)
- [ ] 서면 동의서 촬영·스캔본 개발용 2장(평가용 서면 칸 1장도 남음 — 환급신청 서식은 paper_form.png와 같아 개발용 예비로 돌림)
- 수집 원칙: 판정할 동의 블록이 한 이미지 안에 잘리지 않고 다 들어 있으면 된다(웹 "전체 페이지 1장" 원칙의 적용, 2026-11-20). 모바일 칸은 앱 또는 모바일 웹. 평가용과 동의문이 같은 사본은 개발용에도 쓰지 않는다. 다크 모드는 제외

**6. 그 밖에 이어서 할 일**
- [x] (2026-11-21, 패턴 1.0.20, `docs/reviews/R2b_batch4_마케팅분리_안내문_위탁_제3자.md`) R2-b 배치 4(마케팅 분리·안내문·위탁·제3자 미흡) 검토 자료 → 사용자 답 → 구현
- [x] (2026-11-21, 매핑 1.2.0) 배치 5(R2-a 매핑: 특수 범주·임의 연결 C8-01·C8-02·SPAM-OUT-01)
- [x] (2026-11-21, 매핑 1.3.0·mapping_version, 커밋 907fd39) 조건부 매핑 결정·구현
- [x] (2026-11-21, 매핑 1.4.0, `tests/test_r2a_batch6_7.py`) 배치 6·7(manual 22개 질의·매핑, 3.1.3-3 → A3-01, AI 특례 질의 Q1 (a))
- [ ] (Q1 (a)로 질의는 이미 들어감) 2027.3.9. 시행 뒤: 질의의 "(2027.3.9. 시행)" 표기를 걷어 낼지, 제28조의12제1항제2호 대통령령(안전장치 기준)이 공포되면 질의에 반영할지 재확인 — 날짜로 켜고 끄지 않고 카탈로그 버전으로 바꾼다
- [x] (2026-11-21, 타법개정 제53조제2항만 — 인용 조문 제14조의2·제17조·제17조의2·제28조·제29조 무관, 고칠 인용 없음, decisions.md) 개인정보 보호법 시행령 2026-11-10 개정(MST 291731) 카탈로그 시행령 인용 대조
- [ ] law-own `get_law_text`가 NOT_FOUND만 돌려주는 원인 확인(검색·이력·신구대비는 정상, 원격 커넥터는 같은 MST 본문 조회 성공). 원인이 서버 버전이면 korean-law-mcp 갱신 검토
- [ ] (R4) A7-03 `pass_conditions`·`violation_conditions`의 "사전 출처 고지"·"출처 고지 전 권유" 문구를 질의(망법 제50조제1항제2호 법문)와 맞춤 — 판정 영향 없음
- [ ] 양호 화면 3장 제작(고지 양식 1, 마케팅 1, 제3자 제공 1 — `docs/collection/optional_consent_checklist.md`), 실제 양호 화면을 찾으면 그것을 우선
- [ ] 업로드 화면의 최초 진입 표시(capture_state)·다크 모드 안내를 브라우저로 직접 확인
- [ ] 실제 데이터가 있는 DB로 마이그레이션 재확인
- [ ] (기록) 다크 모드 판정의 남은 위험: 검은 푸터가 화면 절반 이상인 캡처는 배경 최빈색이 검은색이 되어 다크로 잘못 잡힐 수 있음 — 실측 사례가 생기면 개발용으로 재현해 고침
- [ ] 색 강조 임계값 50 재검토(평가용(미사용) 지표가 나온 뒤)

## R2: 판정 기준 확정 (사용자 결정 2026-11-19, `docs/meetings/2026-11-19-R2-판정기준확정-착수.md`) — **완료 2026-11-21**, 결과 요약 `docs/reviews/R2_결과요약.md`
진행: 회의록 ④ 통합안의 배치 1 → 7을 표 순서대로 번갈아 진행(배치 1부터). 배치 1을 마친 뒤 실제 걸린 시간으로 나머지를 다시 나눈다.

**R2-a 매핑 검토**
- 범위: `seed_data/rule_isms_p_mapping.yaml`의 72개 규칙 전부(확정 기준으로 덮인 13개 규칙과 manual 22개 포함). 배치 2(롤업 오염), 배치 5(특수 범주·임의 연결·나머지), 배치 6·7(manual 질의 문구와 함께).
- 고정 매핑 유지. 조건부 매핑(Case·정보 유형별)은 배치 5 뒤 결정(2026-11-20 변경). C8-01·C8-02(빈 매핑 또는 근사 매핑 표시)는 배치 5에서 결정.
- 완료 기준: 72개 규칙마다 사용자 판단(승인/수정/보류)이 decisions.md에 기록됨 → 매핑 파일 version 올림·`status`를 "사용자 검토 완료(인증심사원 검토 전)"(user_reviewed_pending_auditor)로 변경 → 카탈로그 재빌드(바이트 동일 재현) → `pytest` 전체(실제 OCR 포함) 통과·잘못된 위반 0건.
- [x] (배치 2 전, 2026-11-20, API 0.4.3) 보고서 ISMS-P 요약에 코드별로 상태를 만든 규칙·블록과 매핑 파일 버전 표시(보고서 HTML·CSV·화면·summary API)
- [x] 배치 2 매핑 — 롤업 오염(2026-11-20, 매핑 1.1.0: CMN-01-02·A1-02 → 3.1.1-8만, CMN-03-01 → 3.1.1-3+3.3.1-3, B2-01·C3-01 → 3.3.1-3, A4-02 → 3.3.1-1+3.1.1-8, CMN-02-01 → 3.1.2-3, C3-03 → 3.3.1-2)
- [x] (2026-11-20, API 0.4.4) "도구가 점검하지 않는 확인사항" 목록(3장 55건, 3.1.3-3 포함)을 보고서 HTML·CSV·화면·summary API에 표시, 매핑 status 3종(draft_needs_auditor_review · user_review_in_progress · user_reviewed_pending_auditor)과 status_label 표시
- [x] (2026-11-21, '제공' 포함 → Q10 유지) (법령 조회 한도가 풀리면) 배치 2 Q10 조건 — 법 제2조제2호 '처리'에 '제공'이 포함되는지 원문 확인·기록. 포함되지 않으면 Q10을 다시 묻는다
- [x] (2026-11-21, 매핑 1.3.0, 패턴 1.0.21, API 0.4.6, `docs/reviews/R2a_조건부매핑_결정.md`) 조건부 매핑 채택(조건 3종, 처음 맞는 줄, 마지막 줄 기본) + 결정론 버전에 mapping_version 추가(5종)
- [x] (2026-11-21, 매핑 1.2.0, API 0.4.5, `docs/reviews/R2a_batch5_매핑_특수범주_임의연결.md`) 배치 5 매핑 — 특수 범주·임의 연결·나머지(C8-01·C8-02·SPAM-OUT-01 빈 매핑 + 사유, A2-02 +3.1.1-8, C1-01·C6-02 교차 코드 제거, A6-02 +3.3.2-2, 나머지 29개 승인)
- [x] (2026-11-21, 매핑 1.4.0, `docs/reviews/R2a_batch6_7_수동규칙_질의_매핑.md`) 배치 6·7 manual 22개 질의 문구 + 매핑(3.1.3-3 → A3-01, B3-01 조건부, SPAM-OUT-03 질의만). **R2-a 완료** — status `user_reviewed_pending_auditor`

**R2-b 판정 기준 확정**
- 범위: 자동 판정 규칙 중 확정 기준이 없는 규칙(배치 1·3·4)과 C5-08 ↔ CMN-05-03 상충 1건. 확정 기준으로 덮인 13개 규칙은 판정 기준 재확인에서 뺀다.
- 완료 기준: 배치마다 사용자 답이 decisions.md·CLAUDE.md "검수자가 확정한 판정 기준"에 반영 → rule-engine-dev 구현 + 합성 화면 테스트 → `tests/test_real_captures.py`·`tests/test_judgments.py` 포함 `pytest` 전체 통과, 잘못된 위반 0건.
- [x] 배치 전 법령 점검 (가) 인용 수정 1·3~9번 반영(2026-11-20, 카탈로그 재빌드 바이트 동일). 2번(SPAM-OUT-01 제50조의3)도 2026-11-21 연혁 대조 후 반영(항 번호는 현행과 맞음, 시행일·법률 번호만 고침)
- [x] 배치 전 법령 점검 (나) 시행예정 개정 영향 정리 — 화면 판정 영향 없음(`docs/reviews/R2_법령점검_인용수정_시행예정.md`). 2027.3.9. AI 특례 질의 분기는 배치 6·7에서
- [x] (2026-11-20, 패턴 1.0.18, `docs/reviews/R2b_batch1_근거.md`) 배치 1 위반을 낼 수 있는 미검증 규칙(C5-08+CMN-05-03 상충, C1-02, C4-04, C3-03, C6-02, C2-02, CMN-02-01, CMN-05-01 동의 간주 경로)
- [x] (2026-11-20, 패턴 1.0.19) 배치 3 국외 이전·14세 미만·야간(누락 항목: 수령자 연락처, 거부 방법·불이익 / C5-04 전자우편 예외 포함)
- [x] (2026-11-21, 패턴 1.0.20) 배치 4 마케팅 분리·안내문·위탁·제3자 미흡(C5-01 묶음 범위, A1-02·A2-02 권고, A4-02, A6-02 위탁 공개, C3-02 수령자·연락처, SPAM-OUT-02 표기, 광고 메시지 블록 제외, C5-05 판정표 제외)
- [x] (2026-11-21 승인·반영) 카탈로그 C3-02 법적 근거에 표준지침 제7조제3항 현행 원문(명칭과 연락처). 카탈로그 A2-02 `legal_basis`의 제29조는 안전조치 질의의 근거로 읽음
- [x] (2026-11-21, 세션 도구 연결 확인) (사용자) law-own: 사용자 PATH에 `%APPDATA%\fnm\aliases\default` 추가 후 Claude 앱 재시작, `/mcp`에서 연결 확인(진단 decisions.md 2026-11-21)

## R4: 검수 생산성·보고서 품질 (사용자 결정 2026-11-19, 2026-11-20)
- [x] (2026-11-24 R4-1, 패턴 1.0.33·API 0.4.8: 사유 코드로 판단 전환 후 인용 원문화) 사유 속 인용 문구가 압축 텍스트(띄어쓰기 없음, 예 "마케팅활용")로 보이는 문제 — 보고서·화면에는 OCR 원문(띄어쓰기 포함)을 보여준다(2026-11-20)
- [x] (2026-11-24 R4-2, `tests/test_glyph_correction.py`, 브라우저 확인: 실제 OCR로 읽은 '예/아니오' 글자 선택지에 '미선택' 지정 → CMN-05-02 확인필요 → 적합) 검수 화면에서 글자 선택지·글자 체크(text 영역의 `checked`, `control_type` `glyph`·`glyph_choice`) 상태를 지정 — 지금은 `kind=control`에만 선택칸이 나옴(`frontend/src/components/editor/BlockInspectorList.tsx:23-28`). API corrections는 동작함

## 보류 (사용자 결정 2026-11-19)
- 세로 배치 선택지(□ 동의함 / 다음 줄 □ 동의하지 않음) 지원 — 개발용 실제 캡처에 나타나면 그때 재현해 고친다

## R1 범위 밖 (사용자 결정 2026-11-18)
- 웹 여러 장 묶음 판정(R1 범위 밖, 웹은 전체 페이지 캡처 1장)

## 다음 고도화 과제 (사용자 결정 2026-11-19)
- [ ] 보유 사유·기간 길이 적정성(E): 지금은 '기산점 + 기간'이 있으면 양호로 통과. 3단계 기준의 '불가피한 사유가 있을 때만 합리적 최소 기간' 검증은 문맥 확인 방식으로 설계 필요
- [ ] 1단계 법령별 기산점 데이터화·교차 검증(F): 전자상거래법·통신비밀보호법·소득세법 등 기록별 보존 기간·기산점을 데이터 파일로 두고, 적힌 기산점이 법령과 다르면(예: 분쟁처리 기록 3년을 수집일로부터) 지적. 출처 확인 후 진행
- [x] (2026-11-20 배치 2 Q2·Q3에서 해소 — CMN-01-02·A1-02 → 3.1.1-8만) (R2 매핑 검토) 화면 문구 문제가 처리방침(3.5.1-1) 미흡으로도 올라가는 문제 — `CMN-01-02`·`A1-02`가 `seed_data/rule_isms_p_mapping.yaml`에서 3.1.1-8과 3.5.1-1에 함께 매핑돼, 안내문 화면의 거부권 문구 지적이 처리방침 미흡으로도 롤업된다. 매핑은 2026-11-19 결정으로 그대로 두었다

## R3로 미룬 항목 (사용자 확정 2026-11-18)
- [x] (2026-11-24 R3-1, thresholds 1.0.11) 휴대폰 상태바 영역(시각 '4:33'·알림 아이콘)을 블록 제목 후보에서 뺀다 — 회귀 세트 `mobile_kakao_marketing_01` 블록 1 제목이 상태바로 잡힘(사유 인용은 동의 문구 줄로 한정해 우회, 1.0.24)
- [x] (2026-11-24 R3-2: 인식은 됨 — 확인필요는 CMN-02-02 기본 판정, 적합 기준은 사용자 결정 대기) (2026-11-22, 판독 고도화) 카카오 마케팅 상세의 거부권 문장(표 아래 큰 글씨 "동의를 거부할 권리가 있으며…")을 도구가 아직 확인필요로 둠 — 거부권 문장 인식 보완 필요(회귀 세트 `mobile_kakao_marketing_01`, 블록 1 CMN-02-02)
- [ ] 판정 핵심 행 OCR 오류율(CER)
- [ ] 강조 4속성·체크박스 정답 라벨
- [x] (2026-12-14) 5단계 라벨 인식 — 합격선 5개 확인 후 커밋(history.md 5단계 절).
- [x] (2026-12-14) 본래 서비스 보장 명시 → 선택 동의 거부 불이익 규칙 적합(패턴 1.0.88, history.md 같은 날 절)
- [ ] (2026-12-14, 4단계 후속) 거부 시 불이익 문장 슬롯(`slots.disadvantage.sentence`)이 '…알림이 발송되지 않습니다'·'제공되지 않습니다'처럼 '받을 수 없'·'제한'·'불가'가 없는 불이익 문장을 잡지 못함 — 결과 절을 못 찾아 CMN-02-02·본래 서비스 보장 판정이 기본 확인필요로 남음(합성 변형으로 재현 후 판단)
- [ ] (2026-12-15, 6단계 후속) 강제·제한 문구(`phrases.coercion_*`)는 '동의(를)? 거부'만 봄 — '동의에 거부할 경우 회원가입이 불가' 같은 조사 변형을 놓침. 넓히면 새 위반이 생길 수 있어 회귀 diff 와 함께 판단
- [x] (2026-12-15) 7단계 — 선택 동의 속 마케팅 묶음(CMN-05-03)·거부 불이익의 목적 한정·광고 수신 블록 강조 근거 표기(패턴 1.0.90, history.md 같은 날 절)
- [ ] (2026-12-15, 7단계 후속) CMN-05-03 선택 동의 묶음은 어휘(`phrases.other_purpose` 등)에 있는 목적만 봄 — 어휘 밖 목적이 섞이면 적합으로 남음. 목적 칸 구조(번호·쉼표 항목)로 판별할 수 있는지 새 회사 화면으로 검토
