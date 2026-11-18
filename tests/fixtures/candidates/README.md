# 판정 대기 캡처 (candidates)

검수자 판정을 받기 전의 캡처를 두는 곳이다. 판정이 끝나면 `scripts/import_review_sheet.py`가 `tests/fixtures/real/`로 옮기고
`judgments.yaml`에 기대 판정을 넣는다(새 캡처는 `--split dev|holdout --device web|mobile|paper --control checkbox|toggle|radio|none --layout page|modal|list` 필수). 선택 옵션 `--capture-state unknown|initial|after_interaction`은 검수자가 아는 경우만 쓴다(지정하지 않으면 적지 않고 unknown으로 본다. 기존 캡처의 값은 보존).

## 수집 기록 (캡처마다 한 줄)

| 파일 | 출처 | 수집일 | split(예정) | device / control / layout | 가림 처리 |
| --- | --- | --- | --- | --- | --- |

(현재 판정 대기 캡처 없음)

## 규칙

- 평가용(`holdout`)은 판정 후 고정하고 **규칙·패턴·임계값 튜닝에 쓰지 않는다.** 튜닝은 개발용(`dev`)만 본다.
- holdout 캡처는 `judgments.yaml`에 이미지 SHA-256을 기록하고, 바뀌면 `tests/test_accuracy.py`가 실패한다.
- 양호 화면은 도구가 만든 양호 HTML만으로 채우지 않고 실제·수작업 화면을 섞는다.
- Case 유형 칸별로 고르게 모은다. 화면 속성: `device`(web, mobile, paper), `control`(checkbox, toggle, radio, none), `layout`(page, modal, list). 테마는 라이트만 수집한다.
- 메타데이터(EXIF 등) 제거와 파일명 규칙 확인: `python scripts/sanitize_capture.py <입력파일> --name web_signup_03.png`(저장 위치 기본 이 폴더).
- 실제 개인정보가 찍혀 있으면 가림 처리 후에만 저장한다(security-engineer 확인). 저장소 밖으로 보내지 않는다.
