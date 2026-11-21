# 정확도 지표 보고서 (R1)

판정 목록 안의 (캡처, 블록, 규칙) 쌍만 센다. 기대 판정은 검수 책임자가 정한 값이다. 도구 판정에 맞춰 고치지 않는다.

## 버전

- rule_version: 1.1.0
- pattern_version: 1.0.23
- threshold_version: 1.0.8
- ocr_model_version: rapidocr-3.10.0/onnxruntime-1.32.0/PP-OCRv5-korean-mobile/9d6cb6329b34
- mapping_version: 1.4.0
- onnxruntime: 1.32.0
- OCR 저신뢰 임계값(thresholds.yaml): 0.55

## 입력

- judgments.yaml SHA-256: 478fb597ee955356639c54c21cc37f47fe24525306cba9d808b054f60769a64d

| 캡처 | split | 구분 | device | control | layout | capture_state | 이미지 SHA-256 | result_hash | 재분석 동일 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| general_consent.png | dev | 개발용 | web | none | modal | unknown | 0a5e3c99a8835a4b42a1147a0e99ae0428f021bc3f69361056ce803a7399cc4d | c2dcc68d430766b546c30177c863241197a1d142071b0b28d5d6df7172440888 | 예 |
| list_screen.png | dev | 개발용 | web | checkbox | list | unknown | f73ad00dd5cb252870eb2e9919e4d5abcd33417d9788fd65159cffa38e3d1e41 | 8f14a9b04f04154beef52388e3868eab206dee329c3e985eeeb7c936bd70e341 | 예 |
| mobile_beauty_trial_apply_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 47a824244b19397b03e836382b6be24245726bb7c58297e4a209562ad9931c39 | 49a8996669dc61383b9dc43fc23798bf9ab2ea803bf7661a1fe0a9fdc3911c33 | 예 |
| mobile_beauty_trial_marketing_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | bd30b0560092bbefbe2add23d343b0a798339d4d0dcb6e42aa9a6611384c0c6f | ccd0b8dadc2a5157858eb67bc4486b2dc66394baafd29a3377f709eff9234ad4 | 예 |
| mobile_kakao_marketing_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | page | unknown | 7c150faecf1c16ef95bf00bf81874bc4aa2eadb76390bd248b0589a4d9f8bb7f | 9e537f4a9dcffc70820a6f9547e03bc72d4d8d1080eb1d74d98bc3faafb84b98 | 예 |
| mobile_offlineqr_marketing_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | a7823508192398a66c2f8f73a3f2830b291a4f0eda531222a2ee71e38b1a8b2f | 7ee2186bfa38e4633d408a877cd6f8f352b5110d337615ec1dcca28227d963e3 | 예 |
| mobile_posqr_signup_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | checkbox | list | unknown | fe44d87ec8a4351fecc1d62ae85332512f9eafc2fb2002bba07ff2f6d39d0abc | 237ffbe344e71a7dc375c5f4a422fe9e4e5763b482f3660b284233b0ccfa2f4c | 예 |
| mobile_smilepay_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 505a68e6ded29b720b7063c92c171b7f5c737fa3a52ef0b8ffbc1b34017974a8 | d252f97332c96b076623d6eb0bb0ab782e537c1442d09ec575367f3372f59802 | 예 |
| mobile_special_order_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | checkbox | modal | unknown | 6dba52410db3cca345d4c2da3bcc7c228609ba949321a2862c065293be613938 | ecdb65095c42a0f519bf8f22124b688dc6c71b8922c6ef4b4d4389725ef3ab35 | 예 |
| mobile_voc_event_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 1201213faa37eaf13f7b819a3fb8ae9ac6bb3e656d274222359465fd357bab36 | bfbf58fee1179f16f6082da85c1dbf6706e066b13b13aca17c90ecb44b273758 | 예 |
| notice_modal_table.png | dev | 개발용 | web | none | modal | unknown | 65326834f7a300b4de5b7a8a4ada4b0ec9935ca887a3e11f3adeb657a0a28850 | 2f1104b746bdbfd6f3909e38a006bf226b2ccec4b9948fce5d92ffa233d71f44 | 예 |
| paper_form.png | dev | 개발용 | paper | checkbox | page | unknown | 06b9dbf6bcc2ae310b351da833a21fa4ae3eca5a9468eceb8e7e852a064b0263 | ae9bb3e5d045917aee5866dd53952938865b6cad1c24b407fe6cc4157eac0b74 | 예 |
| paper_guide2025_consent_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | paper | none | page | unknown | cb4e4aa4d8b3f619e212836c8942ac4a207a16cc174fcb1c1a613d9e5379e530 | d05623623bd5213aec9ec62880b1b0be62bf8a7dc8b470791c5a7e136478dc30 | 예 |
| paper_guide2025_notice_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | paper | none | page | unknown | 4eb5d08e9e7a8efffc510041d6f7e4ac69c0d35d62d36dc881e6d6224030e15e | 95e68acf3d14a96f10459a00bb1f36bbbb9bb8bc5866a3c5817fef13c8195e67 | 예 |
| unique_id_consent.png | dev | 개발용 | web | none | modal | unknown | 982cdc25d97fac4262c1cacd3955807854e0587cc6cf8a645c9a00166294b374 | 49d730528682488c66f07e524d34187de33c23cdf2cbbc2cea7123173c6a2167 | 예 |
| user_signup_form.png | dev | 개발용 | web | checkbox | page | unknown | 3cfa4fbbb012fc152e7566799cfa61f93c29f86b985b0b66272a3404379bf6dc | 61480ea4df50240c4c97c0fd6b6b54ee2b4d20d917f86204e21226564cd2e937 | 예 |
| web_aladin_table_required.png | dev | 개발용 | web | none | page | unknown | 16421d825f392c3a978cb8f55744112600c3050ad17041ab9fc8fe4953db286c | d83e294f2c323eba31c18a6c20b84f944ed50f3c28de4cff05b8ebd5eb6d88f9 | 예 |
| web_hotline_report_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | 65060e414a6a91b860ab1968cbf6f7099812640b6139f36e6c24c25e5cff094b | 60fea523f833109ddd4c8ffa2eb21fa956d49e3ac61cd35171a7032cc0e46f0e | 예 |
| web_inquiry_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | 6d4aa82c08da3e81fa8894d528c4a8d1c0dcffd9c2b155b52c526656c8bee124 | d44730b85c9974a9e5c397ae299655f48f34e13b5a187ff6941255f1375f5f93 | 예 |
| web_josun_member_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | page | unknown | 6a9f784102bb6011a5c30faeb847eaf6db88b81218efc4e62c2acec75e7264a7 | 421958adc1a1d7434993ffa14de5917fd0da0607da5844ee05ad2a3f220b4833 | 예 |
| web_restock_alert_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | modal | unknown | 776d2dbb98d417e6ed8d9b741acd2acfe377298cc6ee7c092b05b978f8293881 | 666f457db12cca1b2bcd86a3712c725da01ec7f455f828e40f05376400540a2d | 예 |
| web_ssgpoint_signup_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | radio | page | unknown | 7a96b9b917cbeafba84eaa5709bff8ae0866d5212f2aa735f62c3c30cf00e25f | 24bda7dfc007f33204733b3094262f34307e20df1edd7536ccc838e307e6575d | 예 |

결정론 확인: 같은 캡처를 두 번 분석해 result_hash가 같은 것 22/22장.

## 전체

| 구분 | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 전체 | 233 | 179 | 0 | 0 | 0 | 3 | 19 | 32 | 0 | 0.1373 |  |

- 잘못된 위반(오탐 중 도구 위반 + 과대 판정 + 확인필요→위반): 0건
- 보류율(보류/판정 수): 0.1373
- 일치율: 0.7682

### 판정 상태 분포

| 상태 | 검수 판정 | 도구 판정 |
| --- | ---: | ---: |
| 위반 | 4 | 2 |
| 미흡 | 44 | 42 |
| 확인필요 | 25 | 46 |
| 적합 | 105 | 95 |
| 해당없음 | 55 | 48 |

## 재검토 전·후

재검토 전은 처음 블라인드 판정(judgments.yaml 의 `blind_status`), 재검토 후는 첫 측정 뒤 검수자가 바꾼 판정(`adjudicated: true`)을 기대값으로 센 것이다.

재검토한 판정: 49건

| 구분 | 재검토 전 일치 | 재검토 전 잘못된 위반 | 재검토 전 일치율 | 재검토 후 일치 | 재검토 후 잘못된 위반 | 재검토 후 일치율 | 판정 수 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 개발용 | 33 | 0 | 1.0000 | 33 | 0 | 1.0000 | 33 |
| 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 100 | 0 | 0.5000 | 146 | 0 | 0.7300 | 200 |

| 캡처 | 블록 | 규칙 | 재검토 전 | 재검토 후 | 도구 |
| --- | ---: | --- | --- | --- | --- |
| mobile_beauty_trial_apply_01.png | 2 | C5-01 | 적합 | 해당없음 | 해당없음 |
| mobile_beauty_trial_apply_01.png | 2 | C5-02 | 적합 | 해당없음 | 해당없음 |
| mobile_beauty_trial_apply_01.png | 2 | C5-03 | 적합 | 해당없음 | 해당없음 |
| mobile_beauty_trial_apply_01.png | 2 | C5-08 | 적합 | 해당없음 | 해당없음 |
| mobile_beauty_trial_apply_01.png | 2 | CMN-02-02 | 적합 | 해당없음 | 해당없음 |
| mobile_beauty_trial_apply_01.png | 2 | CMN-03-01 | 적합 | 해당없음 | 해당없음 |
| mobile_beauty_trial_apply_01.png | 2 | CMN-03-02 | 적합 | 해당없음 | 해당없음 |
| mobile_beauty_trial_apply_01.png | 2 | CMN-04-01 | 적합 | 해당없음 | 해당없음 |
| mobile_beauty_trial_apply_01.png | 2 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| mobile_beauty_trial_apply_01.png | 2 | CMN-05-03 | 적합 | 해당없음 | 해당없음 |
| mobile_kakao_marketing_01.png | 2 | C5-01 | 적합 | 해당없음 | 해당없음 |
| mobile_kakao_marketing_01.png | 2 | C5-02 | 적합 | 해당없음 | 해당없음 |
| mobile_kakao_marketing_01.png | 2 | C5-03 | 적합 | 해당없음 | 해당없음 |
| mobile_kakao_marketing_01.png | 2 | CMN-03-01 | 적합 | 해당없음 | 해당없음 |
| mobile_kakao_marketing_01.png | 2 | CMN-03-02 | 적합 | 해당없음 | 해당없음 |
| mobile_kakao_marketing_01.png | 2 | CMN-04-01 | 적합 | 해당없음 | 해당없음 |
| mobile_kakao_marketing_01.png | 2 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| mobile_kakao_marketing_01.png | 2 | CMN-05-02 | 적합 | 해당없음 | 해당없음 |
| mobile_kakao_marketing_01.png | 2 | CMN-05-03 | 적합 | 해당없음 | 해당없음 |
| mobile_offlineqr_marketing_01.png | 2 | CMN-04-01 | 적합 | 미흡 | 미흡 |
| mobile_offlineqr_marketing_01.png | 3 | C1-01 | 적합 | 해당없음 | 해당없음 |
| mobile_offlineqr_marketing_01.png | 3 | CMN-02-02 | 적합 | 해당없음 | 해당없음 |
| mobile_offlineqr_marketing_01.png | 3 | CMN-03-01 | 적합 | 해당없음 | 해당없음 |
| mobile_offlineqr_marketing_01.png | 3 | CMN-03-02 | 적합 | 해당없음 | 해당없음 |
| mobile_offlineqr_marketing_01.png | 3 | CMN-04-01 | 적합 | 해당없음 | 해당없음 |
| mobile_offlineqr_marketing_01.png | 3 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| mobile_offlineqr_marketing_01.png | 3 | CMN-05-03 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 1 | A1-02 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 1 | CMN-03-01 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 1 | CMN-03-02 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 4 | CMN-02-02 | 적합 | 해당없음 | 확인필요 |
| mobile_posqr_signup_01.png | 4 | CMN-04-01 | 적합 | 해당없음 | 확인필요 |
| mobile_posqr_signup_01.png | 5 | CMN-02-02 | 적합 | 해당없음 | 확인필요 |
| mobile_posqr_signup_01.png | 7 | CMN-04-01 | 적합 | 확인필요 | 확인필요 |
| mobile_posqr_signup_01.png | 8 | C1-01 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 8 | CMN-02-02 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 8 | CMN-03-01 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 8 | CMN-03-02 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 8 | CMN-04-01 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 8 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 8 | CMN-05-03 | 적합 | 해당없음 | 해당없음 |
| mobile_special_order_01.png | 1 | CMN-02-02 | 적합 | 해당없음 | 해당없음 |
| mobile_special_order_01.png | 1 | CMN-04-01 | 적합 | 해당없음 | 해당없음 |
| mobile_voc_event_01.png | 1 | CMN-02-02 | 적합 | 해당없음 | 해당없음 |
| mobile_voc_event_01.png | 1 | CMN-04-01 | 적합 | 해당없음 | 해당없음 |
| web_hotline_report_01.png | 1 | CMN-03-01 | 적합 | 미흡 | 미흡 |
| web_inquiry_thirdparty_01.png | 1 | CMN-02-02 | 적합 | 미흡 | 미흡 |
| web_inquiry_thirdparty_01.png | 1 | CMN-03-01 | 적합 | 미흡 | 미흡 |
| web_josun_member_01.png | 5 | C5-01 | 적합 | 미흡 | 미흡 |

## split별

평가용은 도구 오류 원인 분석·재검토·수정에 쓰였는지에 따라 둘로 나눈다(judgments.yaml 의 `analysed`). 쓰인 것은 회귀 세트이고 일반화 점수가 아니다. 미사용이 0건이면 0으로 둔다.

| split | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 개발용 | 33 | 33 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 튜닝에 쓴 데이터라 정확도를 뜻하지 않음 |
| 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 200 | 146 | 0 | 0 | 0 | 3 | 19 | 32 | 0 | 0.1600 |  |
| 평가용(미사용) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |

## device별

| device | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| mobile | 121 | 91 | 0 | 0 | 0 | 3 | 8 | 19 | 0 | 0.1570 |  |
| paper | 24 | 24 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web | 88 | 64 | 0 | 0 | 0 | 0 | 11 | 13 | 0 | 0.1477 |  |

## control별

| control | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| checkbox | 106 | 74 | 0 | 0 | 0 | 2 | 13 | 17 | 0 | 0.1604 |  |
| none | 104 | 87 | 0 | 0 | 0 | 1 | 6 | 10 | 0 | 0.0962 |  |
| radio | 23 | 18 | 0 | 0 | 0 | 0 | 0 | 5 | 0 | 0.2174 |  |

## layout별

| layout | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| list | 46 | 32 | 0 | 0 | 0 | 2 | 2 | 10 | 0 | 0.2174 |  |
| modal | 86 | 73 | 0 | 0 | 0 | 1 | 4 | 8 | 0 | 0.0930 |  |
| page | 101 | 74 | 0 | 0 | 0 | 0 | 13 | 14 | 0 | 0.1386 |  |

## 규칙별

| 규칙 | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| A1-02 | 7 | 4 | 0 | 0 | 0 | 0 | 1 | 2 | 0 | 0.2857 |  |
| A3-02 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| A7-02 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 1.0000 | 표본 부족 |
| A8-01 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0000 | 표본 부족 |
| A8-02 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0000 | 표본 부족 |
| B1-01 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| B1-02 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 1.0000 | 표본 부족 |
| B2-01 | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| C1-01 | 3 | 2 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.3333 | 표본 부족 |
| C3-01 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| C3-02 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0000 | 표본 부족 |
| C5-01 | 10 | 8 | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 0.1000 |  |
| C5-02 | 12 | 6 | 0 | 0 | 0 | 3 | 3 | 0 | 0 | 0.0000 |  |
| C5-03 | 10 | 8 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0.0000 |  |
| C5-04 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 1.0000 | 표본 부족 |
| C5-08 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| CMN-01-01 | 13 | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| CMN-01-02 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| CMN-02-02 | 17 | 9 | 0 | 0 | 0 | 0 | 0 | 8 | 0 | 0.4706 |  |
| CMN-03-01 | 37 | 33 | 0 | 0 | 0 | 0 | 4 | 0 | 0 | 0.0000 |  |
| CMN-03-02 | 29 | 26 | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0.0000 |  |
| CMN-04-01 | 24 | 20 | 0 | 0 | 0 | 0 | 0 | 4 | 0 | 0.1667 |  |
| CMN-05-01 | 22 | 10 | 0 | 0 | 0 | 0 | 0 | 12 | 0 | 0.5455 |  |
| CMN-05-02 | 9 | 8 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.1111 |  |
| CMN-05-03 | 24 | 22 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0.0000 |  |

## 캡처별

| 캡처 | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| general_consent.png | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| list_screen.png | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_beauty_trial_apply_01.png | 13 | 12 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.0769 |  |
| mobile_beauty_trial_marketing_01.png | 8 | 6 | 0 | 0 | 0 | 1 | 0 | 1 | 0 | 0.1250 |  |
| mobile_kakao_marketing_01.png | 19 | 15 | 0 | 0 | 0 | 0 | 2 | 2 | 0 | 0.1053 |  |
| mobile_offlineqr_marketing_01.png | 21 | 15 | 0 | 0 | 0 | 0 | 3 | 3 | 0 | 0.1429 |  |
| mobile_posqr_signup_01.png | 42 | 28 | 0 | 0 | 0 | 2 | 2 | 10 | 0 | 0.2381 |  |
| mobile_smilepay_thirdparty_01.png | 3 | 2 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0000 | 표본 부족 |
| mobile_special_order_01.png | 8 | 7 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.1250 |  |
| mobile_voc_event_01.png | 7 | 6 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.1429 |  |
| notice_modal_table.png | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| paper_form.png | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| paper_guide2025_consent_01.png | 6 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| paper_guide2025_notice_01.png | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| unique_id_consent.png | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| user_signup_form.png | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_aladin_table_required.png | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| web_hotline_report_01.png | 5 | 4 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.2000 |  |
| web_inquiry_thirdparty_01.png | 7 | 6 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.1429 |  |
| web_josun_member_01.png | 24 | 7 | 0 | 0 | 0 | 0 | 11 | 6 | 0 | 0.2500 |  |
| web_restock_alert_01.png | 10 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_ssgpoint_signup_01.png | 23 | 18 | 0 | 0 | 0 | 0 | 0 | 5 | 0 | 0.2174 |  |

## 틀린 건 상세 (오탐·과대·확인필요→위반·미탐·기타 불일치)

OCR 의심 신호는 근거 영역 중 신뢰도가 저신뢰 임계값 미만인 것이 있는지를 뜻하며 확정 원인이 아니다. 확정은 검수자가 judgments.yaml 의 `ocr_cause` 로 기입한다.

| 캡처 | 블록 | 규칙 | 검수 | 도구 | 분류 | OCR 의심 | 최저 신뢰도 | 근거 quote | ocr_cause(검수자) |
| --- | ---: | --- | --- | --- | --- | --- | ---: | --- | --- |
| mobile_beauty_trial_marketing_01.png | 1 | C5-02 | 미흡 | 적합 | 미탐 | 아니오 | 0.9927 | 개인정보 마케팅 활용을 위한 동의 | 미기입 |
| mobile_kakao_marketing_01.png | 1 | C5-02 | 위반 | 미흡 | 기타 불일치 | 아니오 | 0.9797 | 마케팅 수신 동의 | 미기입 |
| mobile_kakao_marketing_01.png | 1 | C5-03 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9995 | 4:33 | 미기입 |
| mobile_offlineqr_marketing_01.png | 1 | A8-01 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| mobile_offlineqr_marketing_01.png | 1 | A8-02 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| mobile_offlineqr_marketing_01.png | 2 | C5-02 | 위반 | 미흡 | 기타 불일치 | 아니오 | 0.928 | ·야간 마케팅 정보 수신에 동의하신 경우에도,'마케팅 정보 수신 | 미기입 |
| mobile_posqr_signup_01.png | 5 | CMN-03-01 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9361 | [필수]고유식별정보의 수집 ·이용 | 미기입 |
| mobile_posqr_signup_01.png | 6 | C5-01 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9288 | [선택]마케팅 정보 수신 | 미기입 |
| mobile_posqr_signup_01.png | 6 | C5-02 | 미흡 | 적합 | 미탐 | 아니오 | 0.9288 | [선택]마케팅 정보 수신 | 미기입 |
| mobile_posqr_signup_01.png | 7 | C5-02 | 미흡 | 적합 | 미탐 | 아니오 | 0.9068 | [선택] 야간 마케팅 정보 수신 | 미기입 |
| mobile_smilepay_thirdparty_01.png | 1 | A1-02 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| web_josun_member_01.png | 1 | CMN-03-01 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9725 | 신세계면세점 공동회원 가입(선택) | 미기입 |
| web_josun_member_01.png | 1 | CMN-03-02 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9725 | 신세계면세점 공동회원 가입(선택) | 미기입 |
| web_josun_member_01.png | 1 | CMN-05-03 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9725 | 신세계면세점 공동회원 가입(선택) | 미기입 |
| web_josun_member_01.png | 3 | C3-02 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9233 | [선택] 개인정보 제3자 제공 동의 | 미기입 |
| web_josun_member_01.png | 3 | CMN-03-01 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9233 | [선택] 개인정보 제3자 제공 동의 | 미기입 |
| web_josun_member_01.png | 3 | CMN-03-02 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9233 | [선택] 개인정보 제3자 제공 동의 | 미기입 |
| web_josun_member_01.png | 5 | C5-02 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9704 | [선택] 공동회원 마케팅 활용 및 광고성 정보 수신 동의 | 미기입 |
| web_josun_member_01.png | 5 | C5-03 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9704 | [선택] 공동회원 마케팅 활용 및 광고성 정보 수신 동의 | 미기입 |
| web_josun_member_01.png | 5 | CMN-03-01 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9704 | [선택] 공동회원 마케팅 활용 및 광고성 정보 수신 동의 | 미기입 |
| web_josun_member_01.png | 5 | CMN-03-02 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9704 | [선택] 공동회원 마케팅 활용 및 광고성 정보 수신 동의 | 미기입 |
| web_josun_member_01.png | 5 | CMN-05-03 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9704 | [선택] 공동회원 마케팅 활용 및 광고성 정보 수신 동의 | 미기입 |

## 블록 불일치

판정의 `title` 과 도구 블록 제목이 정규화 후 다르면 (캡처, 블록, 규칙)을 일치·오탐 등 분류에서 빼고 여기에 센다. 정규화 규칙: 블록 제목 비교용 정규화. ① 헤더 인식과 같은 textnorm.compact(backend/data/regex_patterns.yaml 의 normalize: 기호 통일 char_map (ㆍ‧∙・• -> ·, 전각 괄호 -> 반각 등) + OCR 오타 보정 synonyms(기인정보->개인정보, 특의->동의, 결우->경우, 제삼자->제3자 등) + 공백 제거) ② NFKC ③ 괄호류([] () {} <> 【】 「」 〈〉 등) 제거 ④ 구분 기호(가운뎃점 ·, 쉼표 , ，, 모점 、) 제거. 조사·그 밖의 글자는 바꾸지 않는다.

블록 불일치: 0건

## 미탐 후보 (검수자가 추가로 적은 '도구 목록에 없는 문제')

일치율 분모에 넣지 않는다. 도구 목록 밖이라 확정 미탐이 아니라 후보로만 센다.

미탐 후보: 11건

| 캡처 | split | 블록 | 규칙 | 검수 판정 | 메모 |
| --- | --- | ---: | --- | --- | --- |
| mobile_beauty_trial_apply_01.png | holdout | 1 | CMN-01-02 | 미흡 | 재검토(2026-11-22): 조각 블록 정정에 따른 이동(블록 2 → 1, 안내문 본체). 처음 메모: 보고서 슬라이드 71: '개인정보 수집 및 이용 안내'인데 '동의하신 것으로 간주됩니다. 동의하지 않으실 경우, 체험단 응모를 직접 취소하실 수 있습니다' 문구가 있음 → 동의를 받지 않으므로 거부권(불이익) 문구 삭제(안내문에 거부권·불이익 문구, 검수 기준) |
| mobile_posqr_signup_01.png | holdout | 5 | CMN-01-01 | 확인필요 | [캡처 밖 확인] 보고서 슬라이드 24 ⓑ: 법령상 처리하는 고유식별정보인데 수집·이용 동의 형태. 슬라이드 28 ⓒ: 거부권 문구 삭제(5번 블록에 CMN-01-01 행이 없어 추가 행) |
| mobile_smilepay_thirdparty_01.png | holdout | 1 | - | 확인필요 | 유형 오분류: 선택 제3자 제공 동의(C형)인데 도구는 안내문으로 분류 |
| mobile_smilepay_thirdparty_01.png | holdout | 1 | C3-01 | 미흡 | '제공받는 자의 보유·이용 기간'이 아닌 '제공기간' 라벨(슬라이드 67 ⓒ) |
| mobile_smilepay_thirdparty_01.png | holdout | 1 | C3-01 | 미흡 | '제공받는 자의 이용 목적'이 아닌 '제공 이용 목적' 라벨(슬라이드 67 ⓑ) |
| mobile_smilepay_thirdparty_01.png | holdout | 1 | C3-01 | 미흡 | 동의를 받으므로 동의 거부권(거부할 권리·거부 시 불이익) 문구 추가 필요(슬라이드 67 ⓓ) |
| mobile_smilepay_thirdparty_01.png | holdout | 1 | C3-02 | 미흡 | 제공받는 자를 '제공 업체(제휴사)'로 표기해 제공받는 자인지 알 수 없음(슬라이드 66 ⓐ-⑴). [캡처 밖 확인] 처리방침의 제공받는 자 이름(㈜스마일페이먼츠)과 동의문 이름(주식회사 지마켓)이 다름(보고서 슬라이드 66) |
| mobile_smilepay_thirdparty_01.png | holdout | 1 | CMN-04-01 | 미흡 | 제공받는 자, 이용 목적, 보유·이용 기간에 강조 표시 없음(슬라이드 67 ⓐ-⑵·ⓑ·ⓒ) |
| web_josun_member_01.png | holdout | 3 | CMN-02-02 | 확인필요 | 설명에 '가입 시 회원정보는 신세계면세점에 제공'이라 했는데 제3자 제공이 [선택]임. [캡처 밖 확인] 사용자가 직접 확인한 결과 제3자 제공을 거부하면 공동회원 가입이 불가함 → 사실상 필수인데 [선택]으로 표시(실제 점검에서는 미흡, [필수] 표시 권고). 캡처만으로는 알 수 없어 판정은 확인필요 |
| web_restock_alert_01.png | holdout | 1 | CMN-02-02 | 미흡 | 보고서 슬라이드 62 ⓑ: 거부권 문구의 '입력하신 휴대 전화 번호로의 재입고 알림 서비스' 이용 불가와 항목(휴대폰 번호, 이메일 주소)이 상충함 |
| web_ssgpoint_signup_01.png | holdout | 1 | CMN-01-02 | 확인필요 | [캡처 밖 확인] 보고서 슬라이드 12: [안내] 상세에 동의 거부권 문구가 있음 → 동의를 받지 않으므로 삭제(안내문에 거부권 문구, 검수 기준). 상세는 이 캡처에 없음 |

## 판정 목록 밖 지적

도구가 낸 finding 중 judgments.yaml에 없는 (캡처, 블록, 규칙). 오탐으로 단정하지 않고 상태별 건수만 센다. 수동 확인 규칙·기본 확인필요는 판정표와 같은 기준으로 뺐다.

| 상태 | 건수 |
| --- | ---: |
| 위반 | 0 |
| 미흡 | 13 |
| 확인필요 | 24 |
| 적합 | 47 |
| 해당없음 | 15 |

| 캡처 | 블록 | 규칙 | 도구 판정 | 사유 |
| --- | ---: | --- | --- | --- |
| general_consent.png | 1 | CMN-05-01 | 확인필요 | 동의 여부를 표시하는 수단(체크박스 등)을 화면에서 찾지 못했습니다. |
| list_screen.png | 1 | A1-02 | 확인필요 | 필수 고지사항을 화면에서 찾지 못했습니다: 개인정보 항목, 법적 근거 상세 내용이 별도 화면('>'·'보기')에 있는 것으로 보입니다. 상세 화면 캡처를 함께 올려 점검하세요. ( |
| list_screen.png | 3 | C5-01 | 확인필요 | 광고성 정보 수신 동의만 있고, 화면에서 홍보·판매 권유 목적의 개인정보 이용 동의(법 제22조제1항제7호)를 찾지 못했습니다. 두 동의는 근거 법률이 다른 별개의 동의입니다. |
| list_screen.png | 3 | CMN-02-02 | 확인필요 | 필수 고지사항을 화면에서 찾지 못했습니다: 동의 거부권 상세 내용이 별도 화면('>'·'보기')에 있는 것으로 보입니다. 상세 화면 캡처를 함께 올려 점검하세요. |
| list_screen.png | 3 | CMN-04-01 | 확인필요 | 강조 대상인 중요한 내용(보유기간, 제공받는 자 등) 영역을 찾지 못했습니다. 슬롯을 수동으로 지정한 뒤 다시 점검하세요. |
| list_screen.png | 4 | C5-01 | 확인필요 | 광고성 정보 수신 동의만 있고, 화면에서 홍보·판매 권유 목적의 개인정보 이용 동의(법 제22조제1항제7호)를 찾지 못했습니다. 두 동의는 근거 법률이 다른 별개의 동의입니다. |
| list_screen.png | 4 | CMN-02-02 | 확인필요 | 필수 고지사항을 화면에서 찾지 못했습니다: 동의 거부권 상세 내용이 별도 화면('>'·'보기')에 있는 것으로 보입니다. 상세 화면 캡처를 함께 올려 점검하세요. |
| list_screen.png | 4 | CMN-04-01 | 확인필요 | 강조 대상인 중요한 내용(보유기간, 제공받는 자 등) 영역을 찾지 못했습니다. 슬롯을 수동으로 지정한 뒤 다시 점검하세요. |
| mobile_smilepay_thirdparty_01.png | 1 | C3-01 | 미흡 | 필수 고지사항을 화면에서 찾지 못했습니다: 동의 거부권 제3자 제공 동의의 보유기간이 '제공받는 자의 보유·이용 기간'으로 표시되어 있지 않습니다(법 제17조제2항제4호). |
| mobile_smilepay_thirdparty_01.png | 1 | C3-02 | 미흡 | 제공받는 자가 '제휴사'처럼 유형으로만 적혀 있어 수령 법인을 식별할 수 없습니다(이름 또는 상호를 각각 적어야 함). |
| mobile_smilepay_thirdparty_01.png | 1 | CMN-02-02 | 확인필요 | 필수 고지사항을 화면에서 찾지 못했습니다: 동의 거부권 다만 필수·선택 표시가 없어 동의 유형이 미상이라 이 판정은 확인필요로 둡니다(유형 미상). |
| mobile_smilepay_thirdparty_01.png | 1 | CMN-04-01 | 미흡 | 중요한 내용이 다른 내용과 구분되도록 강조(크기·색·굵기·밑줄)되어 있지 않습니다: 보유 및 이용 기간, 제공받는 자, 제공받는 자의 이용 목적 |
| mobile_smilepay_thirdparty_01.png | 1 | CMN-05-01 | 확인필요 | 동의 여부를 표시하는 수단(체크박스 등)을 화면에서 찾지 못했습니다. |
| paper_form.png | 1 | CMN-05-01 | 확인필요 | 동의 여부를 표시하는 수단(체크박스 등)을 화면에서 찾지 못했습니다. |
| paper_form.png | 2 | CMN-05-01 | 확인필요 | 동의 여부를 표시하는 수단(체크박스 등)을 화면에서 찾지 못했습니다. |
| paper_form.png | 3 | CMN-05-01 | 확인필요 | 동의 여부를 표시하는 수단(체크박스 등)을 화면에서 찾지 못했습니다. |
| paper_form.png | 4 | B1-02 | 미흡 | 법령상 근거로 안내문으로 전환하면 해당없음. 별도 동의를 유지한다면 이 항목은 강조해야 함: 민감정보·고유식별정보 항목 안내문 전환 대상이라 동의 거부권 고지를 점검하지 않음(안내 |
| paper_form.png | 4 | CMN-05-02 | 확인필요 | 글자로 된 선택지(예/아니오, 동의함/동의하지 않음 등)라 어느 쪽이 선택됐는지 화면에서 알 수 없습니다. 상태를 직접 지정해 주세요. |
| paper_guide2025_consent_01.png | 1 | CMN-05-02 | 확인필요 | 글자로 된 선택지(예/아니오, 동의함/동의하지 않음 등)라 어느 쪽이 선택됐는지 화면에서 알 수 없습니다. 상태를 직접 지정해 주세요. |
| unique_id_consent.png | 1 | CMN-05-01 | 확인필요 | 동의 여부를 표시하는 수단(체크박스 등)을 화면에서 찾지 못했습니다. |
| user_signup_form.png | 2 | B1-02 | 미흡 | 법령상 근거로 안내문으로 전환하면 해당없음. 별도 동의를 유지한다면 이 항목은 강조해야 함: 민감정보·고유식별정보 항목 안내문 전환 대상이라 동의 거부권 고지를 점검하지 않음(안내 |
| user_signup_form.png | 2 | CMN-01-01 | 미흡 | 계약 이행과 법령상 의무에 따른 고유식별정보·민감정보 처리인데 수집·이용 동의문 형태로 운영하고 있습니다. 동의가 아니라 안내문 형태로 제공해야 합니다. 문서 제목을 '동의'가 아 |
| user_signup_form.png | 2 | CMN-03-01 | 미흡 | 보유기간이 불명확합니다 — 법령에 따른 보존을 적으면서 다음이 빠져 있어 정보주체가 보존 기간을 예측할 수 없습니다: 구체적인 법률명, 보존 기간, 기산점(언제부터인지). 법령에  |
| user_signup_form.png | 2 | CMN-04-01 | 미흡 | 법령상 근거로 안내문으로 전환하면 해당없음. 별도 동의를 유지한다면 이 항목은 강조해야 함: 민감정보·고유식별정보 항목 |
| user_signup_form.png | 2 | CMN-05-01 | 확인필요 | 동의 여부를 표시하는 수단(체크박스 등)을 화면에서 찾지 못했습니다. |
| user_signup_form.png | 3 | CMN-01-01 | 미흡 | 법령상 의무에 따른 고유식별정보·민감정보 처리인데 수집·이용 동의문 형태로 운영하고 있습니다. 동의가 아니라 안내문 형태로 제공해야 합니다. 문서 제목을 '동의'가 아닌 '안내'로 |
| user_signup_form.png | 3 | CMN-03-01 | 미흡 | 보유기간이 불명확합니다 — 법령에 따른 보존을 적으면서 다음이 빠져 있어 정보주체가 보존 기간을 예측할 수 없습니다: 구체적인 법률명, 보존 기간, 기산점(언제부터인지). 법령에  |
| user_signup_form.png | 5 | C5-01 | 미흡 | 개인정보의 마케팅 활용 동의와 광고성 정보 수신 동의가 하나의 동의로 묶여 있습니다. |
| user_signup_form.png | 5 | C5-03 | 확인필요 | 여러 전송매체가 하나의 동의로 묶여 있습니다. 매체별 선택은 안내서 권고사항입니다. |
| user_signup_form.png | 5 | CMN-02-02 | 확인필요 | 필수 고지사항을 화면에서 찾지 못했습니다: 동의 거부권 상세 내용이 별도 화면('>'·'보기')에 있는 것으로 보입니다. 상세 화면 캡처를 함께 올려 점검하세요. |
| user_signup_form.png | 5 | CMN-03-01 | 미흡 | 보유기간이 불명확합니다 — 법령에 따른 보존을 적으면서 다음이 빠져 있어 정보주체가 보존 기간을 예측할 수 없습니다: 구체적인 법률명, 보존 기간, 기산점(언제부터인지). 법령에  |
| user_signup_form.png | 6 | C3-01 | 확인필요 | 필수 고지사항을 화면에서 찾지 못했습니다: 제공받는 자, 제공받는 자의 이용 목적, 개인정보 항목, 보유 및 이용 기간, 동의 거부권 상세 내용이 별도 화면('>'·'보기')에 있 |
| user_signup_form.png | 6 | CMN-02-02 | 확인필요 | 필수 고지사항을 화면에서 찾지 못했습니다: 동의 거부권 상세 내용이 별도 화면('>'·'보기')에 있는 것으로 보입니다. 상세 화면 캡처를 함께 올려 점검하세요. |
| user_signup_form.png | 6 | CMN-04-01 | 확인필요 | 강조 대상인 중요한 내용(보유기간, 제공받는 자 등) 영역을 찾지 못했습니다. 슬롯을 수동으로 지정한 뒤 다시 점검하세요. |
| web_aladin_table_required.png | 1 | CMN-04-01 | 미흡 | 강조 대상이 아닌 내용이 강조 표시되어 있습니다: 수집·이용 목적. 법정 중요 내용(보유기간, 제공받는 자와 그 이용 목적, 민감·고유식별정보 항목, 홍보·판매 권유 연락)만 강조 |
| web_aladin_table_required.png | 1 | CMN-05-01 | 확인필요 | 동의 여부를 표시하는 수단(체크박스 등)을 화면에서 찾지 못했습니다. |
| web_aladin_table_required.png | 1 | CMN-05-03 | 확인필요 | 필수 동의 목적에 맞춤형 추천·개인화 서비스(맞춤형추천)가 있습니다. 서비스의 본질적 기능일 수 있어 마케팅으로 단정하지 않습니다(통합 안내서 2025.7. 127쪽). 상품 홍보 |
