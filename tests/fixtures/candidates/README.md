# 판정 대기 캡처 (candidates)

검수자 판정을 받기 전의 캡처를 두는 곳이다. 판정이 끝나면 `scripts/import_review_sheet.py`가 `tests/fixtures/real/`로 옮기고
`judgments.yaml`에 기대 판정을 넣는다(새 캡처는 `--split dev|holdout --device web|mobile|paper --control checkbox|toggle|radio|none --layout page|modal|list` 필수). 선택 옵션 `--capture-state unknown|initial|after_interaction`은 검수자가 아는 경우만 쓴다(지정하지 않으면 적지 않고 unknown으로 본다. 기존 캡처의 값은 보존). 선택 옵션 `--analysed`는 판정 기준·원인 분석에 쓰인 평가용 캡처에 `analysed: true`를 넣는다(holdout만, 개발용이면 실패).

## 수집 기록 (캡처마다 한 줄)

| 파일 | 출처 | 수집일 | split(예정) | device / control / layout | 가림 처리 |
| --- | --- | --- | --- | --- | --- |
| `paper_guide2025_consent_01.png` | 「개인정보 처리 통합 안내서」(개인정보보호위원회, 2025.7.) PDF 134쪽(인쇄 132쪽), 좌측 "(기존) 동의 양식" | 2026-11-19 | holdout(평가용 대조 화면) | paper / none / page | 해당 없음(공개 안내서 예시, 개인정보 없음) |
| `paper_guide2025_notice_01.png` | 같은 쪽, 우측 "(변경) 고지 양식" | 2026-11-19 | holdout(평가용 미흡 기대 화면) | paper / none / page | 해당 없음 |

| `web_josun_member_01.png` | 조선호텔앤리조트 공동회원 가입(신세계면세점) C09 | 2026-11-20(원본 캡처 2026-11-09~10) | holdout | web / checkbox / page | 불필요(개인정보 없음). 2026-11-21 원본 해상도 전수 확인 — 이름·전화·계정·메일 값, 주소창·상태바 없음(항목 이름만 보임). sha256 `6a9f784102bb6011a5c30faeb847eaf6db88b81218efc4e62c2acec75e7264a7` |
| `web_restock_alert_01.png` | 신세계면세점 재입고 알림 C39 | 2026-11-20(원본 캡처 2026-11-09~10) | holdout | web / checkbox / modal | 불필요(개인정보 없음). 2026-11-21 원본 해상도 전수 확인 — 이름·전화·계정·메일 값, 주소창·상태바 없음(항목 이름만 보임). sha256 `776d2dbb98d417e6ed8d9b741acd2acfe377298cc6ee7c092b05b978f8293881` |
| `web_cs_signup_01.png` | 신세계면세점 고객센터 회원가입(서식형) C73 | 2026-11-20(원본 캡처 2026-11-09~10) | holdout | web / checkbox / page | 불필요(개인정보 없음). 2026-11-21 원본 해상도 전수 확인 — 이름·전화·계정·메일 값, 주소창·상태바 없음(항목 이름만 보임). sha256 `6433e87fe1336923caa02576d8b555522ba6428ba4b4837af1cbaed99658348e` **평가용에서 제외(2026-11-22): 개발용 `real/user_signup_form.png`와 같은 화면(지문 차이 0, OCR 문구 87% 일치). 가져오지 않는다.** |
| `web_hotline_report_01.png` | 신세계면세점 핫라인(제보) C64 | 2026-11-20(원본 캡처 2026-11-09~10) | holdout | web / none / page | 불필요(개인정보 없음). 2026-11-21 원본 해상도 전수 확인 — 이름·전화·계정·메일 값, 주소창·상태바 없음(항목 이름만 보임). sha256 `65060e414a6a91b860ab1968cbf6f7099812640b6139f36e6c24c25e5cff094b` |
| `web_ssgpoint_signup_01.png` | 신세계포인트 통합회원 가입_1 C74 | 2026-11-20(원본 캡처 2026-11-09~10) | holdout | web / radio / page | 불필요(개인정보 없음). 2026-11-21 원본 해상도 전수 확인 — 이름·전화·계정·메일 값, 주소창·상태바 없음(항목 이름만 보임). sha256 `7a96b9b917cbeafba84eaa5709bff8ae0866d5212f2aa735f62c3c30cf00e25f` **개발용 `list_screen.png`와 같은 화면(해상도만 다름, 2026-11-22) → 가져올 때 `--split holdout --analysed`.** |
| `mobile_special_order_01.png` | 신세계면세점 스페셜오더(상품상세) C29 | 2026-11-20(원본 캡처 2026-11-09~10) | holdout | mobile / checkbox / modal | 불필요(개인정보 없음). 2026-11-21 원본 해상도 전수 확인 — 이름·전화·계정·메일 값, 주소창·상태바 없음(항목 이름만 보임). sha256 `6dba52410db3cca345d4c2da3bcc7c228609ba949321a2862c065293be613938` |
| `mobile_beauty_trial_apply_01.png` | 신세계면세점 뷰티 체험단 응모 C15 | 2026-11-20(원본 캡처 2026-11-09~10) | holdout | mobile / none / modal | 불필요(개인정보 없음). 2026-11-21 원본 해상도 전수 확인 — 이름·전화·계정·메일 값, 주소창·상태바 없음(항목 이름만 보임). sha256 `47a824244b19397b03e836382b6be24245726bb7c58297e4a209562ad9931c39` |
| `mobile_voc_event_01.png` | 신세계면세점 매장 QR VOC 이벤트 응모 C06 | 2026-11-20(원본 캡처 2026-11-09~10) | holdout | mobile / none / modal | 불필요(개인정보 없음). 2026-11-21 원본 해상도 전수 확인 — 이름·전화·계정·메일 값, 주소창·상태바 없음(항목 이름만 보임). sha256 `1201213faa37eaf13f7b819a3fb8ae9ac6bb3e656d274222359465fd357bab36` |
| `web_inquiry_thirdparty_01.png` | 신세계면세점 1대1 문의(제3자 제공) C05 | 2026-11-20(원본 캡처 2026-11-09~10) | holdout | web / none / modal | 불필요(개인정보 없음). 2026-11-21 원본 해상도 전수 확인 — 이름·전화·계정·메일 값, 주소창·상태바 없음(항목 이름만 보임). sha256 `6d4aa82c08da3e81fa8894d528c4a8d1c0dcffd9c2b155b52c526656c8bee124` |
| `mobile_smilepay_thirdparty_01.png` | 스마일페이 회원 연동(제3자 이용동의) C23 | 2026-11-20(원본 캡처 2026-11-09~10) | holdout | mobile / none / modal | 불필요(개인정보 없음). 2026-11-21 원본 해상도 전수 확인 — 이름·전화·계정·메일 값, 주소창·상태바 없음(항목 이름만 보임). sha256 `505a68e6ded29b720b7063c92c171b7f5c737fa3a52ef0b8ffbc1b34017974a8` |
| `mobile_beauty_trial_marketing_01.png` | 신세계면세점 뷰티 체험단 주소 저장(마케팅) C13 | 2026-11-20(원본 캡처 2026-11-09~10) | holdout | mobile / none / modal | 불필요(개인정보 없음). 2026-11-21 원본 해상도 전수 확인 — 이름·전화·계정·메일 값, 주소창·상태바 없음(항목 이름만 보임). sha256 `bd30b0560092bbefbe2add23d343b0a798339d4d0dcb6e42aa9a6611384c0c6f` **R2-c 기준 결정에 사용(2026-11-22) → 가져올 때 `scripts/import_review_sheet.py … --split holdout --analysed`로 `analysed: true`를 넣는다.** |
| `mobile_offlineqr_marketing_01.png` | 신세계면세점 오프라인QR 가입 상세(야간 마케팅) C82 | 2026-11-20(원본 캡처 2026-11-09~10) | holdout | mobile / none / modal | 불필요(개인정보 없음). 2026-11-21 원본 해상도 전수 확인 — 이름·전화·계정·메일 값, 주소창·상태바 없음(항목 이름만 보임). sha256 `a7823508192398a66c2f8f73a3f2830b291a4f0eda531222a2ee71e38b1a8b2f` |
| `web_wedding_member_01.png` | 신세계면세점 웨딩멤버십 C34 | 2026-11-20(원본 캡처 2026-11-09~10) | dev → 2026-11-25 판정 후 `tests/fixtures/real/`로 이동 | web / checkbox / page | 불필요(개인정보 없음). 2026-11-21 원본 해상도 전수 확인 — 이름·전화·계정·메일 값, 주소창·상태바 없음(항목 이름만 보임). sha256 `ff42bf425a21ce3105107c197cbcf638696678842f23131b7d6c8471bc47b445` |
| `web_passport_info_01.png` | 신세계면세점 여권정보 등록·수정 C32 | 2026-11-20(원본 캡처 2026-11-09~10) | dev → 2026-11-25 판정 후 `tests/fixtures/real/`로 이동(같은 화면: `unique_id_consent.png`) | web / none / modal | 불필요(개인정보 없음). 2026-11-21 원본 해상도 전수 확인 — 이름·전화·계정·메일 값, 주소창·상태바 없음(항목 이름만 보임). sha256 `d746d2353533d964654179b104bd7824eaae87d9bc533222ab43bd9192d4a28c` |
| `mobile_employee_spouse_01.png` | 신세계면세점 임직원 배우자 인증 C35 | 2026-11-20(원본 캡처 2026-11-09~10) | dev → 2026-11-25 판정 후 `tests/fixtures/real/`로 이동 | mobile / none / modal | 불필요(개인정보 없음). 2026-11-21 원본 해상도 전수 확인 — 이름·전화·계정·메일 값, 주소창·상태바 없음(항목 이름만 보임). sha256 `42398f959620dcd3926f527cc8d3ba491fb60b4a5d687d6163f249f5fa641a8a` |
| `web_cathay_partner_01.png` | 캐세이 제휴(제공받는 자 해외 법인) C63 | 2026-11-20(원본 캡처 2026-11-09~10) | dev → 2026-11-25 판정 후 `tests/fixtures/real/`로 이동 | web / none / modal | 불필요(개인정보 없음). 2026-11-21 원본 해상도 전수 확인 — 이름·전화·계정·메일 값, 주소창·상태바 없음(항목 이름만 보임). sha256 `110d589c080fa152ed6eb5473712687eb22fda21a76efb46560ed46e65b55ab8` |
| `mobile_posqr_signup_01.png` | 신세계면세점 모바일 웹 회원가입(POS QR) C68 | 2026-11-21(원본 캡처 2026-11-10, RGBA 알파 전부 255 확인 후 저장소 밖에서 RGB 평면화) | holdout | mobile / checkbox / list(2026-11-21 사용자 확인) | 가리지 않음(2026-11-21 사용자 결정 예외 — 사용자가 원본 검수, 주소창 경로에 토큰 없음 확인). 2026-11-21 원본 해상도 확인: 이름·전화·계정·메일 값 없음, 주소창은 `ssgdfs.com/kr/member/posQrJ…`에서 잘려 토큰 안 보임, 이메일 칸은 예시 문구. sha256 `fe44d87ec8a4351fecc1d62ae85332512f9eafc2fb2002bba07ff2f6d39d0abc` |
| `mobile_kakao_marketing_01.png` | 신세계면세점 카카오톡 간편 가입 C88(ssgdf-04_1.jpg) | 2026-11-21(원본 캡처 2026-11-05) | holdout | mobile / none / page | 가리지 않음(2026-11-21 사용자 결정 예외 — 사용자가 원본 검수, 상단 상태바). 2026-11-21 원본 해상도 확인: 이름·전화·계정·메일 값 없음, 상태바는 시각·앱 아이콘·통신·배터리뿐(메시지 미리보기 없음). sha256 `7c150faecf1c16ef95bf00bf81874bc4aa2eadb76390bd248b0589a4d9f8bb7f` |
| `mobile_kakao_signup_01.png` | 같은 가입 화면 C86(ssgdf-03_2.jpg) | 2026-11-21(원본 캡처 2026-11-05) | dev → 2026-11-25 판정 후 `tests/fixtures/real/`로 이동(묶음 `mobile_kakao_signup` 1/2) | mobile / none / page | 가리지 않음(2026-11-21 사용자 결정 예외 — 사용자가 원본 검수, 상단 상태바). 2026-11-21 원본 해상도 확인: 이름·전화·계정·메일 값 없음, 상태바는 시각·앱 아이콘·통신·배터리뿐. sha256 `4ebd2f2cc148e06619dd117c7cc04b73de680e8fb9325162d17b1c0ac8b1280d` |
| `mobile_chanel_membership_01.png` | C16(샤넬 멤버십/ssgdf-ag-09_1.png) — 묶음 `mobile_chanel_membership` 1/2 | 2026-11-24(원본 캡처 2026-11-09) | holdout → 2026-11-24 판정·측정 후 `tests/fixtures/real/`로 이동, analysed | mobile / none / modal | 가리지 않음 — 2026-11-24 육안 확인: 이름·전화·계정·메일·상태바·주소창 없음. 알파 255 확인 후 평면화. sha256 `4e5521fb0d722e7aa86f084b6c39a30845358db475c25a6e4a3e17142a317fc6` |
| `mobile_chanel_membership_02.png` | C17(샤넬 멤버십/ssgdf-ag-09_2.png) — 묶음 `mobile_chanel_membership` 2/2(거부권 문단·확인 버튼) | 2026-11-24(원본 캡처 2026-11-09) | holdout → 2026-11-24 판정·측정 후 `tests/fixtures/real/`로 이동, analysed | mobile / none / modal | 가리지 않음 — 같은 확인. sha256 `5cfed5c23cb419e3c7eab28e3e971ba8ca800f8eb2d175c36c2275fdf5b2cbf7` |
| `mobile_kakao_signup_02.png` | 같은 화면(긴 화면 분할) C87(ssgdf-03_3.jpg) | 2026-11-21(원본 캡처 2026-11-05) | dev → 2026-11-25 판정 후 `tests/fixtures/real/`로 이동(묶음 `mobile_kakao_signup` 2/2) | mobile / none / page | 가리지 않음(2026-11-21 사용자 결정 예외 — 사용자가 원본 검수, 상단 상태바). 2026-11-21 원본 해상도 확인: 이름·전화·계정·메일 값 없음, 상태바는 시각·앱 아이콘·통신·배터리뿐. sha256 `f7761e0b9315ac4645380985393852a062f5806cd4bc1fba1f316dc9a9c9ab95` |

### 2026-11-20 수집 묶음(R1) 메모

- 출처 목록·배정: `docs/collection/r1_candidates_2026-11-20.md`(C번호). 원본은 `C:\Users\user\Pictures\Screenshots`(읽기만, 옮기거나 지우지 않음).
- 평가용 14장(가림 대기 2장 포함), 개발용 6장(가림 대기 2장 포함). 평가용과 동의문이 같은 사본 10장은 개발용에서도 뺐다(튜닝 누수 방지, 2026-11-20 사용자 결정). 환급신청(C65)은 개발용 paper_form.png와 같은 서식이라 평가용에서 빼고 개발용 예비로 돌렸다(저장하지 않음).
- 원본 PNG는 윈도우 캡처 도구가 RGBA로 저장했다. `sanitize_capture.py`는 알파가 있는 입력을 거부하므로, 알파 채널 최솟값이 255(모든 픽셀 불투명 — 가린 픽셀이 숨어 있을 수 없음)인 것을 확인한 뒤에만 저장소 밖에서 RGB로 평면화해 넣었다. 투명 픽셀이 하나라도 있으면 넣지 않는다.
- (2026-11-21) 가림 대기였던 평가용 2장(`mobile_posqr_signup_01`, `mobile_kakao_marketing_01`)도 가림 없이 반입하고 블라인드 판정표만 만들었다(도구 결과는 보지 않음). 이로써 평가용 14장 판정표가 모두 준비됐다.
- 평가용 12장(가림 대기 2장 제외)은 `review_sheets/blind_<파일>.csv` 블라인드 판정표만 만들었다. 판정표 생성 스크립트는 행 목록을 만들려고 내부에서 분석을 돌리지만 도구 판정·사유 열은 쓰지 않으며, 진행 세션도 결과를 보지 않았다(2026-11-18 결정의 블라인드 방식).
- 웹 "전체 페이지 1장" 원칙은 "판정할 동의 블록이 한 이미지 안에 잘리지 않고 다 들어 있으면 된다"로 적용한다(2026-11-20 사용자 결정). 평가용 `web_restock_alert_01.png`(동의 블록 전체 포함, 블록 밖 유의사항 문장만 잘림)와 `web_ssgpoint_signup_01.png`(목록 4개 항목 모두 보임)는 이미지로만 확인해(도구 실행 없음) 잘리지 않았으므로 평가용으로 유지했다. 평가용 14장 그대로.
- 다크 모드 확인(개발용 C86·C87만, ocr-vision-engineer 2026-11-20): 두 장 모두 다크로 잡히지 않음(배경 최빈색 L*≈100). 오탐이 아니어서 고치지 않았다. 남은 위험: 검은 푸터가 화면 절반 이상인 캡처는 최빈색이 검은색이 되어 다크로 잘못 잡힐 수 있다(실측 사례가 생기면 개발용으로 재현해 고침).

### 2026-11-23 미사용 평가용 2차 묶음 (19장, holdout)

- 배정: `docs/collection/holdout2_배정안_2026-11-23.md`(사용자 승인 2026-11-23, decisions.md). 원본 폴더(Pictures/Screenshots)는 읽기만 했다. RGBA 15장은 알파 최솟값 255를 확인한 뒤 저장소 밖에서 RGB로 평면화했고, RGB 4장은 그대로 `sanitize_capture.py`에 넣었다.
- 개인정보 확인(2026-11-23): 19장 모두 원본 해상도로 눈으로 확인했다. 실제 이름·전화·이메일·주소·계정 값, 주소창, 상태바가 없다(입력란은 예시 문구, 고객센터 대표번호는 업무용). 가림은 하지 않았다.
- 블라인드 판정표 `review_sheets/blind_<파일>.csv`만 만들었다(도구 판정·사유는 보지 않음). 정답 채우기 안은 `docs/collection/평가용2_판정채우기안_2026-11-23.md`. 커밋·푸시는 아직 하지 않았다.
- 평가용과 같은 서식의 사본 14장(C44·C46·C47·C49·C54·C56, C42·C43·C45·C48·C55·C57, C51·C60)은 "평가용 사본 — 사용 안 함"이다(개발용으로도 쓰지 않음).

| 파일 | 출처 | 수집일 | split(예정) | device / control / layout | 가림 처리 |
| --- | --- | --- | --- | --- | --- |
| `web_inquiry_notice_01.png` | 신세계면세점 1대1 문의 수집·이용 안내 C01(H01) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | web / none / modal | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `d9f0d5b3719fbdaa2582895466c7bcc2dfcb5dbaaa4fc69cf4eaaf55cf909348` |
| `mobile_voc_receipt_01.png` | 신세계면세점 매장 QR VOC 접수 C07(H02) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | mobile / none / modal | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `78c7955709ccc6a84f621e0ae10dc252ea5dead4a9b3569aea1ed9f4156f5c29` |
| `mobile_beauty_trial_brand_01.png` | 신세계면세점 뷰티 체험단 브랜드사 제3자 제공 C12(H03) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | mobile / none / modal | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `58b8643dd57efeb68e396a912a6778ac1d8c899a7a7bdc5951070b7d5a0c5ad9` |
| `mobile_sgi_insurance_01.png` | 서울보증보험 신청 동의내역 C18(H04) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | mobile / none / modal | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `a14e963b0169e97a7da02bb0f6332d3cecd5b5b89973beb4fa20760a91dbc351` |
| `mobile_profile_fashion_01.png` | 신세계면세점 쇼핑 프로필 패션(표) C19(H05) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | mobile / none / modal | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `d805266634ce1e5aa2c14fc7952771c342657600332de8dc06f7b821657ec276` |
| `mobile_profile_beauty_01.png` | 신세계면세점 쇼핑 프로필 뷰티(모달) C20(H06) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | mobile / none / modal | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `78366fc31862ea8458e6325cdd95c4b785a2c817d8580fd4855ed0b87b6b3e69` |
| `web_profile_beauty_01.png` | 신세계면세점 쇼핑 프로필 뷰티(웹) C22(H07) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | web / checkbox / page | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `37913713254f028ba24b8804321b50cf1e57ad047cc3cea801858c70084094e7` |
| `web_shinhan_exchange_01.png` | 신한은행 누구나 환전 제3자 제공 C30(H08) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | web / checkbox / page | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `60e431c6605e58e13eaf583cbbaa53058e966fb6e3ac2f1bffd3eb6d3ea91d7f` |
| `web_vendor_worker_collect_01.png` | 입점상담계약관리 업무지원 신청서 수집·이용 C36(H09) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | web / none / page | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `7f7da05bb5bf142019d0758d4a7b0494d3b723c456c802f0e8336690acc3d1dc` |
| `web_vendor_worker_thirdparty_01.png` | 입점상담계약관리 업무지원 신청서 제3자 제공 C37(H10) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | web / none / page | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `68582e68db4eee8494556f4a62a3268e6c8e8e6bddf929788a201d2424849011` |
| `web_vendor_signup_01.png` | 입점상담계약관리 회원가입 C38(H11) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | web / none / page | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `d1fcc6eaad749e26cd5f73379bb12a07cabb62e59a251a8b0ba6073f14f1c743` |
| `web_beautypoint_partner_01.png` | 뷰티포인트 제휴 제3자 제공 C53(H12) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | web / none / modal | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `f1dc404a56f4192975c4211f12c037076a8781fef721d9291b62d39bac29f1bd` |
| `web_refund_account_collect_01.png` | 신세계면세점 환불계좌 등록 수집·이용 안내 C66(H13) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | web / none / page | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `d8e2c846f97cc3bd657871869c254849f26e92311b8d722fd55be434e1ef4890` |
| `web_refund_account_thirdparty_01.png` | 신세계면세점 환불계좌 등록 제3자 제공 C67(H14) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | web / checkbox / page | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `ece729a3d35d0ffc572e5e06ae12eb9e770266320af4f3bb3f93167a61ee8588` |
| `web_cjone_partner_01.png` | CJONE 제휴 제3자 제공 안내 C40(H15) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | web / none / modal | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `c199b37382e284ee9f55b97dde78883a418bf031d7275af5dfbeb691cf9e027e` |
| `web_kt_partner_collect_01.png` | 제휴 국내 서식 수집·이용 안내(KT멤버십) C41(H16, 같은 서식 6장 대표) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | web / none / modal | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `0b0650023040eee833263ef23d4784fe91eea19d23e354a79e1f6493a030a250` |
| `web_uplus_partner_thirdparty_01.png` | 제휴 국내 서식 제3자 제공 안내(U+멤버십) C50(H17, 같은 서식 6장 대표) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | web / none / modal | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `07a6f114212d40e698364cffffaf058ac312ddd02775ce87dd4075390a09e87d` |
| `web_singapore_partner_collect_01.png` | 제휴 항공·호텔 서식 수집·이용 안내(싱가포르항공) C58(H18, 같은 서식 2장 대표) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | web / none / modal | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `995d953b1482a9357fdc663c5d8976e677607be82997d1e54f8f7c5ce7a82056` |
| `mobile_profile_fashion_list_01.png` | 신세계면세점 쇼핑 프로필 패션(목록) C21(H19) | 2026-11-23(원본 캡처 2026-11-09~19) | holdout | mobile / none / modal | 불필요(개인정보 없음, 2026-11-23 원본 해상도 확인). sha256 `5945c1bbe592fa6ff177e5257cb3a3a88f66eeac9dbb967909c9414179c719ce` |

## 저장소 공개 여부·약관·보관 원칙 (security-engineer 확인, 2026-11-20)

- 저장소 공개 여부: origin = github.com/atfield1988/ppcheck. gh CLI가 없어 공식 확인은 못 했다(미확인). 인증 없는 `git ls-remote`가 거부돼 비공개로 보이나 사용자가 GitHub 설정에서 직접 확인해야 한다. 공개 저장소면 위험이 크므로 이 폴더의 캡처 PNG 푸시를 보류한다.
- **2026-11-21 갱신:** 사용자가 GitHub 설정에서 비공개(Private)임을 확인했다. 회의(`docs/meetings/2026-11-21-캡처푸시전-육안확인.md`)에서 비공개여도 장별 육안 확인은 필요하다고 결론 내렸고, 위 16장을 원본 해상도로 확인해 sha256과 함께 기록한 뒤 커밋·푸시했다.
- 약관 확인: 신세계면세점·제휴사(조선호텔앤리조트, 스마일페이/지마켓, 캐세이)·카카오 약관의 화면 복제·배포 제한 여부는 조회하지 못했다(미확인). 동의문 문구·로고는 각 사의 저작물·상표다.
- 보관 원칙: 내부 회귀 테스트용 비공개 보관만 전제한다. 공개 저장소·제3자 배포·포크 허용은 약관·저작권 검토 전에는 하지 않는다. 한 장씩 육안으로 개인정보(이름·전화·이메일·계정)와 주소창 URL·토큰·상태바를 가림 또는 크롭하고 확인 결과를 위 표의 가림 처리 칸에 적은 뒤에만 커밋한다. 다크 모드 4장(C89·C91·C92·C93)은 반입하지 않는다.
- 사용자 결정 필요: (1) GitHub 푸시를 CLAUDE.md 4장의 "외부 전송"으로 볼지(security-engineer 의견: 본다). (2) 약관 미확인 상태로 비공개 저장소에 보관해도 되는지. (3) 저장소를 나중에 공개 전환하면 이 폴더를 history에서 제거할지.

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
