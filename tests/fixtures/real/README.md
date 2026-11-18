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

## 데이터셋 구분 (`judgments.yaml`)

캡처마다 `split`(`dev` 개발용 | `holdout` 평가용)과 `kind`(web, modal, paper, list, mobile, dark, toggle)를 적는다.
현재 7장은 모두 `dev`이며 kind는 다음과 같다: `list_screen` list, `notice_modal_table`·`unique_id_consent`·`general_consent` modal, `user_signup_form`·`web_aladin_table_required` web, `paper_form` paper.

- 평가용(holdout)은 판정 후 고정하고 규칙·패턴·임계값 튜닝에 쓰지 않는다. holdout은 `sha256`(이미지 바이트)을 함께 기록하며, 이미지가 바뀌면 `tests/test_accuracy.py`가 실패한다.
- 양호 화면은 도구가 만든 양호 HTML만으로 채우지 않고 실제·수작업 화면을 섞는다.
- 선택 필드 `ocr_cause: true|false`는 검수자만 적는다(틀린 건의 원인이 OCR 오인식인지). 값을 추정해 넣지 않는다.
- 정확도 지표: `python scripts/measure_accuracy.py` → `docs/metrics/accuracy_report.{json,md}`.
