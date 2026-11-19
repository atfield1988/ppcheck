# 판정 대기 캡처 (candidates)

검수자 판정을 받기 전의 캡처를 두는 곳이다. 판정이 끝나면 `scripts/import_review_sheet.py`가 `tests/fixtures/real/`로 옮기고
`judgments.yaml`에 기대 판정을 넣는다(새 캡처는 `--split dev|holdout --device web|mobile|paper --control checkbox|toggle|radio|none --layout page|modal|list` 필수). 선택 옵션 `--capture-state unknown|initial|after_interaction`은 검수자가 아는 경우만 쓴다(지정하지 않으면 적지 않고 unknown으로 본다. 기존 캡처의 값은 보존).

## 수집 기록 (캡처마다 한 줄)

| 파일 | 출처 | 수집일 | split(예정) | device / control / layout | 가림 처리 |
| --- | --- | --- | --- | --- | --- |
| `paper_guide2025_consent_01.png` | 「개인정보 처리 통합 안내서」(개인정보보호위원회, 2025.7.) PDF 134쪽(인쇄 132쪽), 좌측 "(기존) 동의 양식" | 2026-11-19 | holdout(평가용 대조 화면) | paper / none / page | 해당 없음(공개 안내서 예시, 개인정보 없음) |
| `paper_guide2025_notice_01.png` | 같은 쪽, 우측 "(변경) 고지 양식" | 2026-11-19 | holdout(평가용 미흡 기대 화면) | paper / none / page | 해당 없음 |

### paper_guide2025_consent_01.png / paper_guide2025_notice_01.png 상세

- 용도: 둘 다 평가용(holdout)이다. notice는 미흡 기대 화면이다. 안내문(A형)인데 제공 선택·불이익 안내가 있다(2026-11-19 사용자 결정. 처음 잡은 '양호 기준 화면'에서 바꿨다). consent는 대조 화면(미흡 기대)이다. 기대 판정 값은 여기에 적지 않는다(사용자 판정 후 고정). 평가용이므로 규칙·패턴·임계값 튜닝에 쓰지 않는다.
- 속성: device paper, control none, layout page. 사용자가 지정한 값이다. consent의 "□ 예 □ 아니오"는 글자로 그린 □(체크박스 컨트롤이 아님)라서 컨트롤로 보지 않았고, notice에는 컨트롤이 없다.
- 작성 방법: 원문 텍스트(쪽별 `pdftotext -layout` 추출본, 저장소 밖)를 원문 그대로 손으로 HTML에 옮겼다(`source/guide2025_p134_consent_before.html`, `source/guide2025_p134_notice_after.html`). 강조(굵게·색·크기·밑줄)는 적용하지 않았고 도구의 양호 HTML 생성기는 쓰지 않았다. Chrome 헤드리스로 폭 1000px 스크린샷을 찍고(`chrome.exe --headless=new --disable-gpu --disable-lcd-text --disable-font-subpixel-positioning --hide-scrollbars --force-device-scale-factor=1 --window-size=1000,1400 --screenshot=<임시.png> file:///…/source/<파일>.html`, 회색조 안티앨리어싱) 아래 빈 여백만 잘라(마지막 비백색 행 + 40px) `scripts/sanitize_capture.py`로 저장했다. 나눔고딕에 없는 글리프(➡ ▸ ･)는 HTML에서 `color:#000000`을 명시했다(□는 나눔고딕에 있음). 두 PNG 모두 모든 픽셀의 RGB 채널 차이 최댓값이 0(순수 회색조)이다. SHA-256: consent `cb4e4aa4d8b3f619e212836c8942ac4a207a16cc174fcb1c1a613d9e5379e530`, notice `4eb5d08e9e7a8efffc510041d6f7e4ac69c0d35d62d36dc881e6d6224030e15e`. PDF·원문 이미지·추출 텍스트는 저장소에 없다. 출처는 HTML 맨 위 주석에만 있고 화면에는 없다.
- 원문 대조: 2026-11-19 사용자가 두 장 모두 원문과 같음을 확인했다(원문에도 강조 없음). 그대로 쓴다.
- 상태: 2026-11-19 사용자 블라인드 판정 완료(`review_sheets/`의 판정표) → `import_review_sheet.py`로 `tests/fixtures/real/`에 평가용(holdout)으로 옮기고 judgments.yaml에 이미지 SHA-256과 함께 고정했다.

## 규칙

- 평가용(`holdout`)은 판정 후 고정하고 **규칙·패턴·임계값 튜닝에 쓰지 않는다.** 튜닝은 개발용(`dev`)만 본다.
- holdout 캡처는 `judgments.yaml`에 이미지 SHA-256을 기록하고, 바뀌면 `tests/test_accuracy.py`가 실패한다.
- 양호 화면은 도구가 만든 양호 HTML만으로 채우지 않고 실제·수작업 화면을 섞는다.
- Case 유형 칸별로 고르게 모은다. 화면 속성: `device`(web, mobile, paper), `control`(checkbox, toggle, radio, none), `layout`(page, modal, list). 테마는 라이트만 수집한다.
- 메타데이터(EXIF 등) 제거와 파일명 규칙 확인: `python scripts/sanitize_capture.py <입력파일> --name web_signup_03.png`(저장 위치 기본 이 폴더).
- 실제 개인정보가 찍혀 있으면 가림 처리 후에만 저장한다(security-engineer 확인). 저장소 밖으로 보내지 않는다.
