# 실제 동의 화면 캡처 (회귀 테스트용)

사용자가 제공한 공개 서비스 화면 캡처다. 입력란이 비어 있는 화면이며 개인정보는 들어 있지 않다.
`tests/test_real_captures.py`가 실제 OCR 모델로 이 화면들을 분석해 블록·슬롯·판정을 고정한다.

| 파일 | 화면 유형 |
| --- | --- |
| `list_screen.png` | 약관 목록(원형 체크, `[안내]`/`[필수]`/`[선택]`, 상세는 `>` 뒤 화면) |
| `notice_modal_table.png` | 머리글 행 표(가운데 정렬 머리글, 셀 안 줄바꿈, 밑줄 강조) |
| `unique_id_consent.png` | 라벨 열 표(값이 두 줄), 체크박스 없이 확인 버튼 |
| `general_consent.png` | 라벨 열 표, 제목에 '동의'가 없고 거부 문장만 있음 |
| `user_signup_form.png` | 회원가입 동의 양식(사용자 제공) — 필수·고유식별·선택 마케팅·통신사, 글자로 읽힌 `√동의` |
| `web_aladin_table_required.png` | 알라딘 가입 화면의 필수 동의 상세 표(2026-11-18 공개 페이지 수집) — 항목별 [필수] 표시, 합친 셀 |
| `paper_form.png` | 서면 동의서(저해상도, 표 4개, 하단 공통 거부권 문구) |
| `paper_guide2025_consent_01.png` | **평가용(holdout)** 「개인정보 처리 통합 안내서」(개인정보보호위원회, 2025.7.) PDF 134쪽(인쇄 132쪽) "(기존) 동의 양식"을 원문 그대로 HTML로 옮겨 캡처(2026-11-19, 사용자 원문 대조·블라인드 판정) |
| `paper_guide2025_notice_01.png` | **평가용(holdout)** 같은 쪽 "(변경) 고지 양식"(안내문 속 제공 선택·불이익 문구 → 미흡 기대). 작성 방법·HTML 원본은 `tests/fixtures/candidates/README.md`, `candidates/source/` |

## 데이터셋 구분 (`judgments.yaml`)

캡처마다 `split`(`dev` 개발용 | `holdout` 평가용)과 화면 속성 세 가지를 적는다(값 집합은 `backend/app/services/accuracy.py` 상수이며, 다른 값이면 가져오기와 `tests/test_accuracy.py`가 실패한다). 테마 속성은 두지 않는다.

- `device`: web | mobile | paper (캡처한 기기·매체)
- `control`: checkbox | toggle | radio | none (판정 대상 블록의 주된 컨트롤. 섞여 있으면 주된 것)
- `layout`: page | modal | list (화면 형태)

기존 7장은 `dev`, 통합 안내서 134쪽 2장(`paper_guide2025_*`)은 `holdout`(paper / none / page, 2026-11-19 블라인드 판정 후 고정 — 규칙 튜닝에 쓰지 않음)이다. dev 7장의 속성은 다음과 같다(이미지를 직접 보고 정함).

| 파일 | device | control | layout | 근거 |
| --- | --- | --- | --- | --- |
| `general_consent.png` | web | none | modal | 웹 팝업 표 + 확인 버튼, 선택 컨트롤 없음 |
| `list_screen.png` | web | checkbox | list | 원형 체크 아이콘이 붙은 약관 목록(원형 체크는 checkbox로 분류) |
| `notice_modal_table.png` | web | none | modal | 웹 팝업 안내 표, 컨트롤 없음 |
| `paper_form.png` | paper | checkbox | page | 서면 동의서, 각 동의 블록에 □ 칸 |
| `unique_id_consent.png` | web | none | modal | 웹 팝업 라벨 열 표 + 확인 버튼 |
| `user_signup_form.png` | web | checkbox | page | 블록마다 '동의' 사각 체크박스(√) |
| `web_aladin_table_required.png` | web | none | page | 전체 페이지 안내 표, 컨트롤 없음 |

- 평가용(holdout)은 판정 후 고정하고 규칙·패턴·임계값 튜닝에 쓰지 않는다. holdout은 `sha256`(이미지 바이트)을 함께 기록하며, 이미지가 바뀌면 `tests/test_accuracy.py`가 실패한다.
- 양호 화면은 도구가 만든 양호 HTML만으로 채우지 않고 실제·수작업 화면을 섞는다.
- 선택 필드 `capture_state: unknown|initial|after_interaction`은 검수자만 적는다(캡처가 최초 진입 상태인지 조작 후인지, CMN-05-02 판정에 쓰임). 없으면 `unknown`이고 값을 추정해 넣지 않는다. 가져오기는 새 캡처에 `--capture-state`로 적을 수 있고 기존 값은 보존한다. 허용 값은 `rule_engine.CAPTURE_STATES`다.
- 선택 필드 `analysed: true`는 평가용(holdout) 캡처가 도구 오류의 **원인 분석에 쓰였다**는 표시다(사람이 적는다). holdout에만 쓸 수 있고 값은 `true`만 허용하며(`accuracy.validate_capture_entry`), 가져오기(`import_review_sheet.py`)는 이 필드를 보존한다. 분석에 쓰인 평가용은 이후 튜닝 압력을 받을 수 있으므로 보고서가 "평가용(원인 분석에 사용됨)"과 "평가용(미사용)"으로 나눠 센다. 기대 판정 값과는 무관하다. 현재 `paper_guide2025_*` 2장에 표시돼 있다.
- 개발용(dev) 캡처만 `tests/test_judgments.py`가 기대 판정과 대조한다. 평가용은 규칙을 판정에 맞춰 고치는 압력을 막으려고 이 테스트에서 뺐고, 잘못된 위반 0건·블록 불일치 0건 게이트(`tests/test_accuracy.py`)와 지표 보고서는 평가용을 포함한다.
- 평가용 점수 이력: `docs/metrics/history.md`.
- 선택 필드 `ocr_cause: true|false`는 검수자만 적는다(틀린 건의 원인이 OCR 오인식인지). 값을 추정해 넣지 않는다.
- 정확도 지표: `python scripts/measure_accuracy.py` → `docs/metrics/accuracy_report.{json,md}`.
