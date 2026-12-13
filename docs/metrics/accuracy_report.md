# 정확도 지표 보고서 (R1)

판정 목록 안의 (캡처, 블록, 규칙) 쌍만 센다. 기대 판정은 검수 책임자가 정한 값이다. 도구 판정에 맞춰 고치지 않는다.

## 버전

- rule_version: 1.3.5
- pattern_version: 1.0.85
- threshold_version: 1.0.14
- ocr_model_version: rapidocr-3.10.0/onnxruntime-1.32.0/PP-OCRv5-korean-mobile/9d6cb6329b34
- mapping_version: 1.8.0
- onnxruntime: 1.32.0
- OCR 저신뢰 임계값(thresholds.yaml): 0.55

## 입력

- judgments.yaml SHA-256: fa79b52641ddfff405e64ea0a3fd55873e14dec7133fa582163499b74e3d06d0

| 캡처 | split | 구분 | device | control | layout | capture_state | 이미지 SHA-256 | result_hash | 재분석 동일 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| general_consent.png | dev | 개발용 | web | none | modal | unknown | 0a5e3c99a8835a4b42a1147a0e99ae0428f021bc3f69361056ce803a7399cc4d | d1dceda1eadb7727af2ef776facc35643e0303b69e2acfebec0ac0b37936bc6c | 예 |
| list_screen.png | dev | 개발용 | web | checkbox | list | unknown | f73ad00dd5cb252870eb2e9919e4d5abcd33417d9788fd65159cffa38e3d1e41 | 35fefd1db58e0f29b3b04543ef9c03c4eed794408ab99a30b507929666460178 | 예 |
| mobile_beauty_trial_apply_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 47a824244b19397b03e836382b6be24245726bb7c58297e4a209562ad9931c39 | 172a0f827d29a5b7c5224d05a4b58e558194b37e927716c2cf6c06fc2201522d | 예 |
| mobile_beauty_trial_brand_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 58b8643dd57efeb68e396a912a6778ac1d8c899a7a7bdc5951070b7d5a0c5ad9 | acdb4873b6740636785bf924f895ed5a9caa9212300b0f83129def59c58e7ccb | 예 |
| mobile_beauty_trial_marketing_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | bd30b0560092bbefbe2add23d343b0a798339d4d0dcb6e42aa9a6611384c0c6f | 1ffe8a0b07e925ded4f730551be0a5695c501191138f481fbec5b751c7bee8fc | 예 |
| mobile_chanel_membership | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | ['unknown', 'unknown'] | 4e5521fb0d722e7aa86f084b6c39a30845358db475c25a6e4a3e17142a317fc6/5cfed5c23cb419e3c7eab28e3e971ba8ca800f8eb2d175c36c2275fdf5b2cbf7 | 0b5493d23615f15f9145d330a5a7f702e482789fa25f0e0991707927efefaf7e | 예 |
| mobile_employee_spouse_01.png | dev | 개발용 | mobile | none | modal | unknown | 42398f959620dcd3926f527cc8d3ba491fb60b4a5d687d6163f249f5fa641a8a | 0bf1a9dfa4a6ee0b1dcac559da31cf26d57dd45b31f16c0e4c5c3440215b66de | 예 |
| mobile_kakao_marketing_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | page | unknown | 7c150faecf1c16ef95bf00bf81874bc4aa2eadb76390bd248b0589a4d9f8bb7f | f9002f7b7b8f3eeb4c79c40a0b653b4b316f80773aee6514796bf535119a3e74 | 예 |
| mobile_kakao_signup | dev | 개발용 | mobile | none | page | ['unknown', 'unknown'] | 4ebd2f2cc148e06619dd117c7cc04b73de680e8fb9325162d17b1c0ac8b1280d/f7761e0b9315ac4645380985393852a062f5806cd4bc1fba1f316dc9a9c9ab95 | 3346a10093dbeaac7a30e7733e3998989851a4c604db409129aaa158b0c58d49 | 예 |
| mobile_offlineqr_marketing_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | a7823508192398a66c2f8f73a3f2830b291a4f0eda531222a2ee71e38b1a8b2f | e2316fb46cb8c689f104b12cd64741d9d381061805dce84728832d6b4f2bf0ea | 예 |
| mobile_posqr_signup_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | checkbox | list | unknown | fe44d87ec8a4351fecc1d62ae85332512f9eafc2fb2002bba07ff2f6d39d0abc | 7f695f7d28bd470c191aa0fe37b784cff05e7881b53e4a9f34bd220a033ffe1e | 예 |
| mobile_profile_beauty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 78366fc31862ea8458e6325cdd95c4b785a2c817d8580fd4855ed0b87b6b3e69 | 6dd90c9b65d350b36f01ac90b780840ff4b6f96e52835d89527867ecab248596 | 예 |
| mobile_profile_fashion_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | d805266634ce1e5aa2c14fc7952771c342657600332de8dc06f7b821657ec276 | 97974a810e52cace258b846aea90bcddfe5b2b2e923312ec5c87b8415db98bdf | 예 |
| mobile_profile_fashion_list_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 5945c1bbe592fa6ff177e5257cb3a3a88f66eeac9dbb967909c9414179c719ce | b8fe17354f9d8f952a99286fa55c519938adec2b4e276971c09e07070fad7895 | 예 |
| mobile_sgi_insurance_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | a14e963b0169e97a7da02bb0f6332d3cecd5b5b89973beb4fa20760a91dbc351 | 56419fd23db28090f524d1cf5114758d61f5aeed5b8e140c5ee5968ae5d7a539 | 예 |
| mobile_smilepay_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 505a68e6ded29b720b7063c92c171b7f5c737fa3a52ef0b8ffbc1b34017974a8 | 609c2b43600029c1d264146c800d731ab728a8d9a6d8f38632c417f66b1101ad | 예 |
| mobile_special_order_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | checkbox | modal | unknown | 6dba52410db3cca345d4c2da3bcc7c228609ba949321a2862c065293be613938 | e4585eb2a7cd9ead27c4d2d85bba714e6a64e13d3aa3d0db59132f1026e171df | 예 |
| mobile_voc_event_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 1201213faa37eaf13f7b819a3fb8ae9ac6bb3e656d274222359465fd357bab36 | 455f74f6f42311257868c548b7ebe10fe2db3269f2f3f388e3794c2f0b0b7cd4 | 예 |
| mobile_voc_receipt_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 78c7955709ccc6a84f621e0ae10dc252ea5dead4a9b3569aea1ed9f4156f5c29 | 2f9f95e2229e5321785100e4f23062789a907e2f82715716648c793322ff90b6 | 예 |
| notice_modal_table.png | dev | 개발용 | web | none | modal | unknown | 65326834f7a300b4de5b7a8a4ada4b0ec9935ca887a3e11f3adeb657a0a28850 | b934478df8da6b0014ee50330f868ff63f82b7d12052e4e657ce7448eb75fbea | 예 |
| paper_form.png | dev | 개발용 | paper | checkbox | page | unknown | 06b9dbf6bcc2ae310b351da833a21fa4ae3eca5a9468eceb8e7e852a064b0263 | 8dde821d56f62dc7f24215c8b753a7741a2fe79a9c17b5c91290730b043438d4 | 예 |
| paper_guide2025_consent_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | paper | none | page | unknown | cb4e4aa4d8b3f619e212836c8942ac4a207a16cc174fcb1c1a613d9e5379e530 | edac20637b484ccfe7f2b34049dff37d643584562d9f54878913b5666788aaf3 | 예 |
| paper_guide2025_notice_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | paper | none | page | unknown | 4eb5d08e9e7a8efffc510041d6f7e4ac69c0d35d62d36dc881e6d6224030e15e | 85d77bfe2bfc1b49c560c6d0e8f09ec205519110e8af62b6fb767220100baab4 | 예 |
| unique_id_consent.png | dev | 개발용 | web | none | modal | unknown | 982cdc25d97fac4262c1cacd3955807854e0587cc6cf8a645c9a00166294b374 | 5198ffde21e857b86386ac51174f1e88fda018db162c457d1362483c06e04fe5 | 예 |
| user_signup_form.png | dev | 개발용 | web | checkbox | page | unknown | 3cfa4fbbb012fc152e7566799cfa61f93c29f86b985b0b66272a3404379bf6dc | 5106359e091d3d0d261c8a47a7d1bed8df48c5ef39c6468edaada511cfc3ef7c | 예 |
| web_aladin_table_required.png | dev | 개발용 | web | none | page | unknown | 16421d825f392c3a978cb8f55744112600c3050ad17041ab9fc8fe4953db286c | fec59cc1b507120cb339d2d0e5e0dd62a6aaef42d8ea070a46b24a9b7d9ded50 | 예 |
| web_beautypoint_partner_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | f1dc404a56f4192975c4211f12c037076a8781fef721d9291b62d39bac29f1bd | 962f4276b145b780f563e44313200172d5d09dc2f15523a23aa12e590eaf1f01 | 예 |
| web_cathay_partner_01.png | dev | 개발용 | web | none | modal | unknown | 110d589c080fa152ed6eb5473712687eb22fda21a76efb46560ed46e65b55ab8 | 76aef09a471fb15612aca26ff24cb76209ee7cb4a573f05a51127c3f8de7c56d | 예 |
| web_cjone_partner_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | c199b37382e284ee9f55b97dde78883a418bf031d7275af5dfbeb691cf9e027e | 51b9c91f61c25d7c4a80f979d16154615a7b34e0e87b7c3d3a0cd28d04b3e819 | 예 |
| web_hotline_report_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | 65060e414a6a91b860ab1968cbf6f7099812640b6139f36e6c24c25e5cff094b | a347e58b563075cdcffd8911d30f0aa305be3b3a0bc575112c2445d1f87faec2 | 예 |
| web_inquiry_notice_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | d9f0d5b3719fbdaa2582895466c7bcc2dfcb5dbaaa4fc69cf4eaaf55cf909348 | f7b7add8127f33b7965cb415f671aa05f03ccbc64c86164b28b983679c3a8810 | 예 |
| web_inquiry_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | 6d4aa82c08da3e81fa8894d528c4a8d1c0dcffd9c2b155b52c526656c8bee124 | c2886c10b333ba209e6ed67c9fca19d9f451f879929239e1afeb5a4be63ecfe5 | 예 |
| web_josun_member_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | page | unknown | 6a9f784102bb6011a5c30faeb847eaf6db88b81218efc4e62c2acec75e7264a7 | 3b52875129c5cce626449de0d1ce94d97b7d0f72972e67f6066bbd74cd537b10 | 예 |
| web_kt_partner_collect_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | 0b0650023040eee833263ef23d4784fe91eea19d23e354a79e1f6493a030a250 | 4f7953970114c8d7bef3367762bd22388d896bda774850d5a065a447d0a686d5 | 예 |
| web_passport_info_01.png | dev | 개발용 | web | none | modal | unknown | d746d2353533d964654179b104bd7824eaae87d9bc533222ab43bd9192d4a28c | fbd96063323883c34d72bdf6a26c6e9351a810e7a567bc39a9338a316736e4be | 예 |
| web_profile_beauty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | page | unknown | 37913713254f028ba24b8804321b50cf1e57ad047cc3cea801858c70084094e7 | 2e4a05651647db2914d2aea09a960b3882b0ca3e96fd15899077b260495eef3d | 예 |
| web_refund_account_collect_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | d8e2c846f97cc3bd657871869c254849f26e92311b8d722fd55be434e1ef4890 | 4b0c852d0a5bfadad41f1f61f7095ef0cd066a1e50d9a0219a405ccf082c9682 | 예 |
| web_refund_account_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | page | unknown | ece729a3d35d0ffc572e5e06ae12eb9e770266320af4f3bb3f93167a61ee8588 | f1c971eb5307851731dac0aa6c41e7125c2897fd41acb1e8e946849f2b0a3621 | 예 |
| web_restock_alert_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | modal | unknown | 776d2dbb98d417e6ed8d9b741acd2acfe377298cc6ee7c092b05b978f8293881 | eb81d412ced64b76b8d537e8d558cd8aae4ab96fc4980bc66c040d67f682f5fc | 예 |
| web_shinhan_exchange_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | page | unknown | 60e431c6605e58e13eaf583cbbaa53058e966fb6e3ac2f1bffd3eb6d3ea91d7f | 0a2234a951dca50037cedd72b8a45db88174c04213a6886ca2b5985caf03cad0 | 예 |
| web_singapore_partner_collect_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | 995d953b1482a9357fdc663c5d8976e677607be82997d1e54f8f7c5ce7a82056 | 699194ca2b781f4f6f8c58ca0ad5a26006dd4b3f2e74576c8285efcc17e99a6e | 예 |
| web_ssgpoint_signup_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | radio | page | unknown | 7a96b9b917cbeafba84eaa5709bff8ae0866d5212f2aa735f62c3c30cf00e25f | 9066a2b5bbff005979486e27626a19a21f9fda7e5b307dd9481e7b1416ff0288 | 예 |
| web_uplus_partner_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | 07a6f114212d40e698364cffffaf058ac312ddd02775ce87dd4075390a09e87d | 4b191b21593f57fe5111b4cb499e34d9476d6aef79f868552447079172037269 | 예 |
| web_vendor_signup_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | d1fcc6eaad749e26cd5f73379bb12a07cabb62e59a251a8b0ba6073f14f1c743 | 39d2bf6bc8710fcfe83588d4d7b81c61e8fa97c55e807b18f61c548a3471ef49 | 예 |
| web_vendor_worker_collect_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | 7f7da05bb5bf142019d0758d4a7b0494d3b723c456c802f0e8336690acc3d1dc | a57cfcbfeeeaae90b50a475b8481b5a262f9fabe628728bd7c70d59be360d75a | 예 |
| web_vendor_worker_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | 68582e68db4eee8494556f4a62a3268e6c8e8e6bddf929788a201d2424849011 | f309f3df49be6ea9c4440e25b5e4d9ca8cbcd8b71887d389098933716b7437c2 | 예 |
| web_wedding_member_01.png | dev | 개발용 | web | checkbox | page | unknown | ff42bf425a21ce3105107c197cbcf638696678842f23131b7d6c8471bc47b445 | 3589a111d950fe1b204e2d6c43f7a9e888748af6bc42fdcbfcd039253d79337a | 예 |

결정론 확인: 같은 캡처를 두 번 분석해 result_hash가 같은 것 47/47장.

## 전체

| 구분 | 판정 수 | 일치 | 실질 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 전체 | 401 | 388 | 397 | 0 | 0 | 0 | 0 | 12 | 1 | 0 | 0.0025 |  |

- 잘못된 위반(오탐 중 도구 위반 + 과대 판정 + 확인필요→위반): 0건
- 보류율(보류/판정 수): 0.0025
- 일치율(엄격): 0.9676
- 실질 일치율(적합과 해당없음을 같은 '문제 없음'으로 봄): 0.9900 — 정답·도구 판정은 그대로이고 엄격 일치와 나란히 낸다(2026-12-12 사용자 결정 C)

### 판정 상태 분포

| 상태 | 검수 판정 | 도구 판정 |
| --- | ---: | ---: |
| 위반 | 4 | 4 |
| 미흡 | 85 | 84 |
| 확인필요 | 69 | 67 |
| 적합 | 161 | 155 |
| 해당없음 | 82 | 91 |

## 재검토 전·후

재검토 전은 처음 블라인드 판정(judgments.yaml 의 `blind_status`), 재검토 후는 첫 측정 뒤 검수자가 바꾼 판정(`adjudicated: true`)을 기대값으로 센 것이다.

재검토한 판정: 78건

| 구분 | 재검토 전 일치 | 재검토 전 잘못된 위반 | 재검토 전 일치율 | 재검토 후 일치 | 재검토 후 잘못된 위반 | 재검토 후 일치율 | 판정 수 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 개발용 | 88 | 0 | 0.9888 | 89 | 0 | 1.0000 | 89 |
| 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 222 | 0 | 0.7115 | 299 | 0 | 0.9583 | 312 |

판정 단위별(재검토한 판정이 있는 것만, 일치/판정 수):

| 판정 단위 | 구분 | 재검토 전 | 재검토 후 |
| --- | --- | ---: | ---: |
| mobile_beauty_trial_apply_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 2/3 | 3/3 |
| mobile_beauty_trial_brand_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 5/7 | 7/7 |
| mobile_beauty_trial_marketing_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 7/8 | 8/8 |
| mobile_chanel_membership | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 6/7 | 7/7 |
| mobile_kakao_marketing_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 7/10 | 9/10 |
| mobile_offlineqr_marketing_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 3/8 | 5/8 |
| mobile_posqr_signup_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 20/39 | 39/39 |
| mobile_profile_beauty_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 6/7 | 7/7 |
| mobile_profile_fashion_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 4/6 | 6/6 |
| mobile_profile_fashion_list_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 5/7 | 7/7 |
| mobile_sgi_insurance_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 6/7 | 7/7 |
| mobile_smilepay_thirdparty_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 2/3 | 3/3 |
| mobile_special_order_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 4/8 | 8/8 |
| mobile_voc_event_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 4/7 | 7/7 |
| mobile_voc_receipt_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 6/7 | 7/7 |
| notice_modal_table.png | 개발용 | 2/3 | 3/3 |
| paper_guide2025_consent_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 5/6 | 6/6 |
| web_cjone_partner_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 5/7 | 7/7 |
| web_hotline_report_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 3/5 | 5/5 |
| web_inquiry_notice_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 2/3 | 3/3 |
| web_inquiry_thirdparty_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 4/7 | 7/7 |
| web_josun_member_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 20/24 | 21/24 |
| web_kt_partner_collect_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 3/6 | 4/6 |
| web_refund_account_collect_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 4/7 | 5/7 |
| web_restock_alert_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 5/7 | 7/7 |
| web_singapore_partner_collect_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 3/6 | 4/6 |
| web_ssgpoint_signup_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 12/23 | 23/23 |
| web_uplus_partner_thirdparty_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 5/7 | 7/7 |
| web_vendor_signup_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 5/7 | 7/7 |
| web_vendor_worker_collect_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 6/7 | 7/7 |
| web_vendor_worker_thirdparty_01.png | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 12/15 | 15/15 |

| 캡처 | 블록 | 규칙 | 재검토 전 | 재검토 후 | 도구 |
| --- | ---: | --- | --- | --- | --- |
| mobile_beauty_trial_apply_01.png | 1 | A1-02 | 적합 | 확인필요 | 확인필요 |
| mobile_beauty_trial_brand_01.png | 1 | CMN-01-02 | 적합 | 해당없음 | 해당없음 |
| mobile_beauty_trial_brand_01.png | 1 | CMN-05-01 | 적합 | 확인필요 | 확인필요 |
| mobile_beauty_trial_marketing_01.png | 1 | CMN-05-01 | 적합 | 확인필요 | 확인필요 |
| mobile_chanel_membership | 1 | B2-02 | 적합 | 확인필요 | 확인필요 |
| mobile_kakao_marketing_01.png | 1 | CMN-05-01 | 적합 | 확인필요 | 확인필요 |
| mobile_kakao_marketing_01.png | 1 | CMN-05-02 | 적합 | 해당없음 | 해당없음 |
| mobile_offlineqr_marketing_01.png | 1 | CMN-04-01 | 적합 | 미흡 | 미흡 |
| mobile_offlineqr_marketing_01.png | 1 | CMN-05-01 | 적합 | 확인필요 | 확인필요 |
| mobile_posqr_signup_01.png | 3 | CMN-02-02 | 적합 | 확인필요 | 확인필요 |
| mobile_posqr_signup_01.png | 3 | CMN-04-01 | 적합 | 확인필요 | 확인필요 |
| mobile_posqr_signup_01.png | 4 | B1-02 | 적합 | 확인필요 | 확인필요 |
| mobile_posqr_signup_01.png | 4 | CMN-02-02 | 적합 | 확인필요 | 확인필요 |
| mobile_posqr_signup_01.png | 5 | C5-03 | 적합 | 확인필요 | 확인필요 |
| mobile_posqr_signup_01.png | 5 | CMN-02-02 | 적합 | 확인필요 | 확인필요 |
| mobile_posqr_signup_01.png | 5 | CMN-03-01 | 적합 | 확인필요 | 확인필요 |
| mobile_posqr_signup_01.png | 6 | C5-01 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 6 | C5-03 | 적합 | 확인필요 | 확인필요 |
| mobile_posqr_signup_01.png | 6 | CMN-02-02 | 적합 | 확인필요 | 확인필요 |
| mobile_posqr_signup_01.png | 6 | CMN-03-01 | 적합 | 확인필요 | 확인필요 |
| mobile_posqr_signup_01.png | 6 | CMN-04-01 | 적합 | 확인필요 | 확인필요 |
| mobile_posqr_signup_01.png | 7 | C1-01 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 7 | CMN-02-02 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 7 | CMN-03-01 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 7 | CMN-03-02 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 7 | CMN-04-01 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 7 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 7 | CMN-05-03 | 적합 | 해당없음 | 해당없음 |
| mobile_profile_beauty_01.png | 1 | CMN-05-01 | 적합 | 확인필요 | 확인필요 |
| mobile_profile_fashion_01.png | 1 | CMN-01-01 | 적합 | 확인필요 | 확인필요 |
| mobile_profile_fashion_01.png | 1 | CMN-05-01 | 적합 | 확인필요 | 확인필요 |
| mobile_profile_fashion_list_01.png | 1 | CMN-01-01 | 적합 | 확인필요 | 확인필요 |
| mobile_profile_fashion_list_01.png | 1 | CMN-05-01 | 적합 | 확인필요 | 확인필요 |
| mobile_sgi_insurance_01.png | 1 | CMN-05-01 | 적합 | 확인필요 | 확인필요 |
| mobile_smilepay_thirdparty_01.png | 1 | A1-02 | 적합 | 해당없음 | 해당없음 |
| mobile_special_order_01.png | 1 | CMN-02-02 | 적합 | 해당없음 | 해당없음 |
| mobile_special_order_01.png | 1 | CMN-04-01 | 적합 | 해당없음 | 해당없음 |
| mobile_special_order_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| mobile_special_order_01.png | 1 | CMN-05-02 | 적합 | 해당없음 | 해당없음 |
| mobile_voc_event_01.png | 1 | CMN-02-02 | 적합 | 해당없음 | 해당없음 |
| mobile_voc_event_01.png | 1 | CMN-04-01 | 적합 | 해당없음 | 해당없음 |
| mobile_voc_event_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| mobile_voc_receipt_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| notice_modal_table.png | 1 | A1-02 | 미흡 | 확인필요 | 확인필요 |
| paper_guide2025_consent_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| web_cjone_partner_01.png | 1 | CMN-01-02 | 적합 | 해당없음 | 해당없음 |
| web_cjone_partner_01.png | 1 | CMN-03-01 | 확인필요 | 적합 | 적합 |
| web_hotline_report_01.png | 1 | CMN-03-01 | 적합 | 미흡 | 미흡 |
| web_hotline_report_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| web_inquiry_notice_01.png | 1 | A1-02 | 미흡 | 확인필요 | 확인필요 |
| web_inquiry_thirdparty_01.png | 1 | CMN-02-02 | 적합 | 미흡 | 미흡 |
| web_inquiry_thirdparty_01.png | 1 | CMN-03-01 | 적합 | 미흡 | 미흡 |
| web_inquiry_thirdparty_01.png | 1 | CMN-05-01 | 적합 | 확인필요 | 확인필요 |
| web_josun_member_01.png | 5 | C5-01 | 적합 | 미흡 | 미흡 |
| web_kt_partner_collect_01.png | 1 | CMN-05-03 | 적합 | 해당없음 | 해당없음 |
| web_refund_account_collect_01.png | 1 | CMN-05-03 | 적합 | 해당없음 | 해당없음 |
| web_restock_alert_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| web_restock_alert_01.png | 1 | CMN-05-02 | 적합 | 해당없음 | 해당없음 |
| web_singapore_partner_collect_01.png | 1 | CMN-05-03 | 적합 | 해당없음 | 해당없음 |
| web_ssgpoint_signup_01.png | 1 | A1-02 | 적합 | 확인필요 | 확인필요 |
| web_ssgpoint_signup_01.png | 1 | CMN-03-01 | 적합 | 확인필요 | 확인필요 |
| web_ssgpoint_signup_01.png | 3 | C5-03 | 적합 | 확인필요 | 확인필요 |
| web_ssgpoint_signup_01.png | 3 | CMN-02-02 | 적합 | 확인필요 | 확인필요 |
| web_ssgpoint_signup_01.png | 3 | CMN-03-01 | 적합 | 확인필요 | 확인필요 |
| web_ssgpoint_signup_01.png | 3 | CMN-04-01 | 적합 | 확인필요 | 확인필요 |
| web_ssgpoint_signup_01.png | 4 | C5-01 | 확인필요 | 해당없음 | 해당없음 |
| web_ssgpoint_signup_01.png | 4 | C5-03 | 적합 | 확인필요 | 확인필요 |
| web_ssgpoint_signup_01.png | 4 | CMN-02-02 | 적합 | 확인필요 | 확인필요 |
| web_ssgpoint_signup_01.png | 4 | CMN-03-01 | 적합 | 확인필요 | 확인필요 |
| web_ssgpoint_signup_01.png | 4 | CMN-04-01 | 적합 | 확인필요 | 확인필요 |
| web_uplus_partner_thirdparty_01.png | 1 | CMN-01-02 | 적합 | 해당없음 | 해당없음 |
| web_uplus_partner_thirdparty_01.png | 1 | CMN-03-01 | 확인필요 | 적합 | 적합 |
| web_vendor_signup_01.png | 1 | CMN-03-01 | 적합 | 미흡 | 미흡 |
| web_vendor_signup_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| web_vendor_worker_collect_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 1 | B2-02 | 적합 | 확인필요 | 확인필요 |
| web_vendor_worker_thirdparty_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 2 | CMN-05-01 | 적합 | 확인필요 | 확인필요 |

## 규칙 ID 재분류·기본 확인필요 제외

재분류는 규칙 ID가 바뀐 행이다(`reclassified_from`). 재분류만이면 재검토 건수에 넣지 않고, 재검토 후 재분류(2026-11-25 결정 7 수정)는 재검토 표와 이 표 양쪽에 나온다('재검토' 열). 제외는 판정이 기록됐지만 도구 사유가 기본 질의뿐이라 일치율 분모에서 뺀 행이다.

재분류 행: 4건 · 기본 확인필요 제외 행: 1건

| 캡처 | 블록 | 규칙 | 원래 규칙 | 판정 | 재검토 |
| --- | ---: | --- | --- | --- | --- |
| web_vendor_worker_thirdparty_01.png | 1 | B2-01 | C3-01 | 미흡 | - |
| web_vendor_worker_thirdparty_01.png | 1 | B2-02 | C3-02 | 확인필요 | 적합 → 확인필요 |
| web_vendor_worker_thirdparty_01.png | 2 | B2-01 | C3-01 | 미흡 | - |
| web_vendor_worker_thirdparty_01.png | 2 | B2-02 | C3-02 | 적합 | - |

| 캡처 | 블록 | 규칙 | 정답 | 제외 사유 |
| --- | ---: | --- | --- | --- |
| web_vendor_worker_thirdparty_01.png | 2 | B2-02 | 적합 | 도구 사유가 기본 질의(제공의 불가피성)뿐 |

## 일반화 지표(첫 측정, 고정 기록)

새 회사 미사용 평가용을 아무것도 바꾸지 않은 엔진으로 처음 잰 값이다. 이 보고서의 회귀 세트 수치(일반화 지표 아님)와 합치지 않고 따로 고정 기록한다(덮어쓰지 않음).

- 평가용 세트 4(새 동의문 12장, 2026-12-13, 동결 태그 eval-freeze-2026-12): 엄격 63/101(0.6238) · 실질 67/101(0.6634) · 잘못된 위반 3 · 블록 분할 이상 9/18블록 — `docs/metrics/eval4/first_measurement.md`

## split별

평가용은 도구 오류 원인 분석·재검토·수정에 쓰였는지에 따라 둘로 나눈다(judgments.yaml 의 `analysed`). 쓰인 것은 회귀 세트이고 일반화 점수가 아니다. 미사용이 0건이면 0으로 둔다.

| split | 판정 수 | 일치 | 실질 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 개발용 | 89 | 89 | 89 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 튜닝에 쓴 데이터라 정확도를 뜻하지 않음 |
| 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 312 | 299 | 308 | 0 | 0 | 0 | 0 | 12 | 1 | 0 | 0.0032 |  |
| 평가용(미사용) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |

## device별

| device | 판정 수 | 일치 | 실질 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| mobile | 158 | 154 | 157 | 0 | 0 | 0 | 0 | 3 | 1 | 0 | 0.0063 |  |
| paper | 24 | 24 | 24 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web | 219 | 210 | 216 | 0 | 0 | 0 | 0 | 9 | 0 | 0 | 0.0000 |  |

## control별

| control | 판정 수 | 일치 | 실질 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| checkbox | 138 | 135 | 135 | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0.0000 |  |
| none | 240 | 230 | 239 | 0 | 0 | 0 | 0 | 9 | 1 | 0 | 0.0042 |  |
| radio | 23 | 23 | 23 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |

## layout별

| layout | 판정 수 | 일치 | 실질 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| list | 43 | 43 | 43 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| modal | 177 | 170 | 177 | 0 | 0 | 0 | 0 | 7 | 0 | 0 | 0.0000 |  |
| page | 181 | 175 | 177 | 0 | 0 | 0 | 0 | 5 | 1 | 0 | 0.0055 |  |

## 규칙별

| 규칙 | 판정 수 | 일치 | 실질 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| A1-02 | 7 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| A3-02 | 2 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| A7-02 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0000 | 표본 부족 |
| A8-01 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0000 | 표본 부족 |
| A8-02 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0000 | 표본 부족 |
| B1-01 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| B1-02 | 3 | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| B2-01 | 14 | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| B2-02 | 3 | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| C1-01 | 2 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| C3-01 | 2 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| C3-02 | 2 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| C5-01 | 7 | 6 | 6 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.1429 |  |
| C5-02 | 10 | 10 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| C5-03 | 7 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| CMN-01-01 | 29 | 26 | 29 | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0.0000 |  |
| CMN-01-02 | 5 | 5 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| CMN-02-02 | 33 | 33 | 33 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| CMN-03-01 | 60 | 60 | 60 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| CMN-03-02 | 52 | 50 | 50 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0.0000 |  |
| CMN-04-01 | 49 | 49 | 49 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| CMN-05-01 | 47 | 44 | 47 | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0.0000 |  |
| CMN-05-02 | 15 | 15 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| CMN-05-03 | 48 | 47 | 47 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0000 |  |

## 캡처별

| 캡처 | 판정 수 | 일치 | 실질 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| general_consent.png | 2 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| list_screen.png | 4 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_beauty_trial_apply_01.png | 3 | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| mobile_beauty_trial_brand_01.png | 7 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_beauty_trial_marketing_01.png | 8 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_chanel_membership | 7 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_employee_spouse_01.png | 9 | 9 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_kakao_marketing_01.png | 10 | 9 | 9 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.1000 |  |
| mobile_kakao_signup | 15 | 15 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_offlineqr_marketing_01.png | 8 | 5 | 8 | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0.0000 |  |
| mobile_posqr_signup_01.png | 39 | 39 | 39 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_profile_beauty_01.png | 7 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_profile_fashion_01.png | 6 | 6 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_profile_fashion_list_01.png | 7 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_sgi_insurance_01.png | 7 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_smilepay_thirdparty_01.png | 3 | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| mobile_special_order_01.png | 8 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_voc_event_01.png | 7 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_voc_receipt_01.png | 7 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| notice_modal_table.png | 3 | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| paper_form.png | 14 | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| paper_guide2025_consent_01.png | 6 | 6 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| paper_guide2025_notice_01.png | 4 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| unique_id_consent.png | 4 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| user_signup_form.png | 4 | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_aladin_table_required.png | 2 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| web_beautypoint_partner_01.png | 15 | 15 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_cathay_partner_01.png | 8 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_cjone_partner_01.png | 7 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_hotline_report_01.png | 5 | 5 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_inquiry_notice_01.png | 3 | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| web_inquiry_thirdparty_01.png | 7 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_josun_member_01.png | 24 | 21 | 21 | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0.0000 |  |
| web_kt_partner_collect_01.png | 6 | 4 | 6 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0.0000 |  |
| web_passport_info_01.png | 8 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_profile_beauty_01.png | 7 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_refund_account_collect_01.png | 7 | 5 | 7 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0.0000 |  |
| web_refund_account_thirdparty_01.png | 7 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_restock_alert_01.png | 7 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_shinhan_exchange_01.png | 8 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_singapore_partner_collect_01.png | 6 | 4 | 6 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0.0000 |  |
| web_ssgpoint_signup_01.png | 23 | 23 | 23 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_uplus_partner_thirdparty_01.png | 7 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_vendor_signup_01.png | 7 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_vendor_worker_collect_01.png | 7 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_vendor_worker_thirdparty_01.png | 15 | 15 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_wedding_member_01.png | 16 | 16 | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |

## 틀린 건 상세 (오탐·과대·확인필요→위반·미탐·기타 불일치)

OCR 의심 신호는 근거 영역 중 신뢰도가 저신뢰 임계값 미만인 것이 있는지를 뜻하며 확정 원인이 아니다. 확정은 검수자가 judgments.yaml 의 `ocr_cause` 로 기입한다.

| 캡처 | 블록 | 규칙 | 검수 | 도구 | 분류 | OCR 의심 | 최저 신뢰도 | 근거 quote | ocr_cause(검수자) |
| --- | ---: | --- | --- | --- | --- | --- | ---: | --- | --- |
| mobile_offlineqr_marketing_01.png | 1 | A7-02 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| mobile_offlineqr_marketing_01.png | 1 | A8-01 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| mobile_offlineqr_marketing_01.png | 1 | A8-02 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| web_josun_member_01.png | 3 | CMN-03-02 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9233 | [선택] 개인정보 제3자 제공 동의 | 미기입 |
| web_josun_member_01.png | 5 | CMN-03-02 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9704 | [선택] 공동회원 마케팅 활용 및 광고성 정보 수신 동의 | 미기입 |
| web_josun_member_01.png | 5 | CMN-05-03 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9704 | [선택] 공동회원 마케팅 활용 및 광고성 정보 수신 동의 | 미기입 |
| web_kt_partner_collect_01.png | 1 | CMN-01-01 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| web_kt_partner_collect_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| web_refund_account_collect_01.png | 1 | CMN-01-01 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| web_refund_account_collect_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| web_singapore_partner_collect_01.png | 1 | CMN-01-01 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| web_singapore_partner_collect_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |

## 블록 불일치

판정의 `title` 과 도구 블록 제목이 정규화 후 다르면 (캡처, 블록, 규칙)을 일치·오탐 등 분류에서 빼고 여기에 센다. 정규화 규칙: 블록 제목 비교용 정규화. ① 헤더 인식과 같은 textnorm.compact(backend/data/regex_patterns.yaml 의 normalize: 기호 통일 char_map (ㆍ‧∙・• -> ·, 전각 괄호 -> 반각 등) + OCR 오독 보정 ocr_corrections(기인정보->개인정보, 특의->동의, 결우->경우, 엠버십->멤버십 등) + 동의어 synonyms(제삼자->제3자 등) + 공백 제거) ② NFKC ③ 괄호류([] () {} <> 【】 「」 〈〉 등) 제거 ④ 구분 기호(가운뎃점 ·, 쉼표 , ，, 모점 、) 제거. 조사·그 밖의 글자는 바꾸지 않는다.

블록 불일치: 0건

## 미탐 후보 (검수자가 추가로 적은 '도구 목록에 없는 문제')

일치율 분모에 넣지 않는다. 도구 목록 밖이라 확정 미탐이 아니라 후보로만 센다.

미탐 후보: 21건

| 캡처 | split | 블록 | 규칙 | 검수 판정 | 메모 |
| --- | --- | ---: | --- | --- | --- |
| mobile_beauty_trial_apply_01.png | holdout | 1 | CMN-01-02 | 미흡 | 재검토(2026-11-22): 조각 블록 정정에 따른 이동(블록 2 → 1, 안내문 본체). 처음 메모: 보고서 슬라이드 71: '개인정보 수집 및 이용 안내'인데 '동의하신 것으로 간주됩니다. 동의하지 않으실 경우, 체험단 응모를 직접 취소하실 수 있습니다' 문구가 있음 → 동의를 받지 않으므로 거부권(불이익) 문구 삭제(안내문에 거부권·불이익 문구, 검수 기준) |
| mobile_chanel_membership | holdout | 1 | - | 확인필요 | [캡처 밖 확인] 슬라이드 44 ⓐ-⑴ — 처리방침의 목적·항목·보유기간이 동의문과 다름(H09 선례) |
| mobile_chanel_membership | holdout | 1 | - | 확인필요 | [캡처 밖 확인] 슬라이드 44 ⓐ-⑵ — 실제 제공 목적이 다르면 분리해 개별 동의 |
| mobile_kakao_signup | dev | 2 | - | 미흡 | 슬라이드 7 ⓒ: 회원가입 화면에 마이페이지 고유식별정보 동의 시점의 동의문(표 4)이 섞임(ISMS-P 3.1.1-2 동의 방법·시점) — 맞는 규칙 없음(2026-11-25 확정 B) |
| mobile_posqr_signup_01.png | holdout | 4 | CMN-01-01 | 확인필요 | [캡처 밖 확인] 보고서 슬라이드 24 ⓑ: 법령상 처리하는 고유식별정보인데 수집·이용 동의 형태. 슬라이드 28 ⓒ: 거부권 문구 삭제(5번 블록에 CMN-01-01 행이 없어 추가 행) |
| mobile_smilepay_thirdparty_01.png | holdout | 1 | - | 확인필요 | 유형 오분류: 선택 제3자 제공 동의(C형)인데 도구는 안내문으로 분류 |
| mobile_smilepay_thirdparty_01.png | holdout | 1 | C3-01 | 미흡 | '제공받는 자의 보유·이용 기간'이 아닌 '제공기간' 라벨(슬라이드 67 ⓒ) |
| mobile_smilepay_thirdparty_01.png | holdout | 1 | C3-01 | 미흡 | '제공받는 자의 이용 목적'이 아닌 '제공 이용 목적' 라벨(슬라이드 67 ⓑ) |
| mobile_smilepay_thirdparty_01.png | holdout | 1 | C3-01 | 미흡 | 동의를 받으므로 동의 거부권(거부할 권리·거부 시 불이익) 문구 추가 필요(슬라이드 67 ⓓ) |
| mobile_smilepay_thirdparty_01.png | holdout | 1 | C3-02 | 미흡 | 제공받는 자를 '제공 업체(제휴사)'로 표기해 제공받는 자인지 알 수 없음(슬라이드 66 ⓐ-⑴). [캡처 밖 확인] 처리방침의 제공받는 자 이름(㈜스마일페이먼츠)과 동의문 이름(주식회사 지마켓)이 다름(보고서 슬라이드 66) |
| mobile_smilepay_thirdparty_01.png | holdout | 1 | CMN-04-01 | 미흡 | 제공받는 자, 이용 목적, 보유·이용 기간에 강조 표시 없음(슬라이드 67 ⓐ-⑵·ⓑ·ⓒ) |
| web_cathay_partner_01.png | dev | 1 | - | 확인필요 | 근거 항목 3.3.4-1 인용, 지적 문구 없음 — 국외 이전 해당 여부와 이전 국가·방법 고지 확인(슬라이드 109, 2026-11-25 확정 F). [메모 2026-12-02] 2차 의견 18로 B2-02 에 제공받는 자 외국 법인 표지(LIMITED) 국외 이전 확인 질의가 붙음 — 이 행(결정 F)은 바꾸지 않음 |
| web_inquiry_notice_01.png | holdout | 1 | CMN-01-02 | 미흡 | 보고서 슬라이드 78: 안내문에 '필수 동의를 거부하실 수 있으나 … 문의하기 서비스를 이용하실 수 없습니다' 거부권·불이익 문구 → 삭제 |
| web_josun_member_01.png | holdout | 3 | CMN-02-02 | 확인필요 | 설명에 '가입 시 회원정보는 신세계면세점에 제공'이라 했는데 제3자 제공이 [선택]임. [캡처 밖 확인] 사용자가 직접 확인한 결과 제3자 제공을 거부하면 공동회원 가입이 불가함 → 사실상 필수인데 [선택]으로 표시(실제 점검에서는 미흡, [필수] 표시 권고). 캡처만으로는 알 수 없어 판정은 확인필요 |
| web_kt_partner_collect_01.png | holdout | 1 | CMN-01-02 | 미흡 | 보고서 슬라이드 84: 안내문에 '동의를 거부할 권리가 있으나 … 제공받을 수 없습니다' 거부권 문구 → 삭제 |
| web_refund_account_collect_01.png | holdout | 1 | CMN-01-02 | 미흡 | 보고서 슬라이드 68: 안내문에 '동의를 거부할 수 있으나, 동의하지 않을 경우 환불처리가 불가능' 거부권·불이익 문구 → 삭제 |
| web_restock_alert_01.png | holdout | 1 | CMN-02-02 | 미흡 | 보고서 슬라이드 62 ⓑ: 거부권 문구의 '입력하신 휴대 전화 번호로의 재입고 알림 서비스' 이용 불가와 항목(휴대폰 번호, 이메일 주소)이 상충함 |
| web_singapore_partner_collect_01.png | holdout | 1 | CMN-01-02 | 미흡 | 보고서 슬라이드 102: 안내문에 거부권·불이익 문구(밑줄 강조) → 삭제 |
| web_ssgpoint_signup_01.png | holdout | 1 | CMN-01-02 | 확인필요 | [캡처 밖 확인] 보고서 슬라이드 12: [안내] 상세에 동의 거부권 문구가 있음 → 동의를 받지 않으므로 삭제(안내문에 거부권 문구, 검수 기준). 상세는 이 캡처에 없음 |
| web_vendor_worker_collect_01.png | holdout | 1 | - | 확인필요 | [캡처 밖 확인] 슬라이드 51 ⓐ: 개인정보처리방침의 항목([외국 국적 필수] 여권번호·여권만료일)이 안내문 항목과 다름 |
| web_vendor_worker_thirdparty_01.png | holdout | 1 | CMN-01-01 | 미흡 | 보고서 슬라이드 53 ⓐ·54 ⓒ: 보세판매장 고시에 따른 제공(법령상 의무)은 동의가 아니라 안내로, 브랜드 에이전트 제공 동의와 분리하고 거부권 문구 삭제 |

## 판정 목록 밖 지적

도구가 낸 finding 중 judgments.yaml에 없는 (캡처, 블록, 규칙). 오탐으로 단정하지 않고 상태별 건수만 센다. 수동 확인 규칙·기본 확인필요는 판정표와 같은 기준으로 뺐다.

| 상태 | 건수 |
| --- | ---: |
| 위반 | 0 |
| 미흡 | 19 |
| 확인필요 | 36 |
| 적합 | 56 |
| 해당없음 | 28 |

| 캡처 | 블록 | 규칙 | 도구 판정 | 사유 |
| --- | ---: | --- | --- | --- |
| list_screen.png | 1 | A1-02 | 확인필요 | 화면에서 찾지 못했습니다: 법적 근거, 개인정보 항목. 법 제22조제3항은 동의 없이 처리하는 개인정보의 항목과 처리의 법적 근거를 개인정보 처리방침(법 제30조제2항)으로 공개하 |
| list_screen.png | 3 | C5-01 | 확인필요 | 광고성 정보 수신 동의만 있고, 화면에서 홍보·판매 권유 목적의 개인정보 이용 동의(법 제22조제1항제7호)를 찾지 못했습니다. 두 동의는 근거 법률이 다른 별개의 동의입니다. |
| list_screen.png | 3 | CMN-02-02 | 확인필요 | '[선택] 마케팅 수신 동의': 필수 고지사항을 화면에서 찾지 못했습니다: 동의 거부권. 빠진 사항을 함께 적을 것을 권고합니다. 상세 내용이 별도 화면('>'·'보기')에 있는  |
| list_screen.png | 3 | CMN-04-01 | 확인필요 | '[선택] 마케팅 수신 동의': 강조 대상인 중요한 내용(보유기간, 제공받는 자 등) 영역을 찾지 못했습니다. 슬롯을 수동으로 지정한 뒤 다시 점검하세요. |
| list_screen.png | 4 | CMN-02-02 | 확인필요 | '[선택] 야간 마케팅 수신 동의': 필수 고지사항을 화면에서 찾지 못했습니다: 동의 거부권. 빠진 사항을 함께 적을 것을 권고합니다. 상세 내용이 별도 화면('>'·'보기')에  |
| list_screen.png | 4 | CMN-04-01 | 확인필요 | '[선택] 야간 마케팅 수신 동의': 강조 대상인 중요한 내용(보유기간, 제공받는 자 등) 영역을 찾지 못했습니다. 슬롯을 수동으로 지정한 뒤 다시 점검하세요. |
| mobile_beauty_trial_brand_01.png | 1 | B2-02 | 확인필요 | 제공받는 자의 연락처가 표시되지 않았습니다(표준 개인정보 보호지침 제7조제3항: "그 성명(법인 또는 단체인 경우에는 그 명칭)과 연락처를 함께 알려야 한다". 통합 안내서는 '바 |
| mobile_offlineqr_marketing_01.png | 1 | C5-03 | 확인필요 | 여러 전송매체가 하나의 동의로 묶여 있습니다. 매체별 선택은 안내서 권고사항입니다. |
| mobile_posqr_signup_01.png | 3 | CMN-05-02 | 확인필요 | '[필수]개인정보 수집·이용': 체크박스의 선택 상태를 픽셀로 판정할 수 없습니다. 상태를 직접 지정해 주세요. |
| mobile_posqr_signup_01.png | 4 | CMN-05-02 | 확인필요 | '[필수]고유식별정보의 수집 ·이용': 체크박스의 선택 상태를 픽셀로 판정할 수 없습니다. 상태를 직접 지정해 주세요. |
| mobile_posqr_signup_01.png | 5 | CMN-05-02 | 확인필요 | '[선택]마케팅 정보 수신': 체크박스의 선택 상태를 픽셀로 판정할 수 없습니다. 상태를 직접 지정해 주세요. |
| mobile_posqr_signup_01.png | 6 | CMN-05-02 | 확인필요 | '[선택] 야간 마케팅 정보 수신': 체크박스의 선택 상태를 픽셀로 판정할 수 없습니다. 상태를 직접 지정해 주세요. |
| mobile_smilepay_thirdparty_01.png | 1 | C3-01 | 미흡 | 필수 고지사항을 화면에서 찾지 못했습니다: 동의 거부권. 빠진 사항을 함께 적을 것을 권고합니다. 제3자 제공 동의의 보유기간 라벨이 '제공받는 자의 보유·이용 기간'이 아니어서, |
| mobile_smilepay_thirdparty_01.png | 1 | C3-02 | 미흡 | 제공받는 자가 '제휴사'처럼 유형으로만 적혀 있어 수령 법인을 식별할 수 없습니다. 제공받는 자의 이름(법인은 명칭)을 각각 적을 것을 권고합니다. (근거: 법 제17조제2항제1호 |
| mobile_smilepay_thirdparty_01.png | 1 | CMN-02-02 | 확인필요 | 필수 고지사항을 화면에서 찾지 못했습니다: 동의 거부권. 빠진 사항을 함께 적을 것을 권고합니다. 다만 필수·선택 표시가 없어 동의 유형이 미상이라 이 판정은 확인필요로 둡니다(유 |
| mobile_smilepay_thirdparty_01.png | 1 | CMN-04-01 | 미흡 | 중요한 내용이 다른 내용과 구분되도록 강조(크기·색·굵기·밑줄)되어 있지 않습니다: 보유 및 이용 기간, 제공받는 자, 제공받는 자의 이용 목적. 이 내용을 글씨 크기·색·굵기·밑 |
| mobile_smilepay_thirdparty_01.png | 1 | CMN-05-01 | 미흡 | 제3자 제공은 계약 이행 예외가 없어 정보주체의 동의가 필요한데(법 제17조제1항), 명시적인 동의 수단(체크박스 등) 없이 버튼('까지') 누름으로 처리하고 있습니다. 제3자 제 |
| paper_form.png | 2 | CMN-05-01 | 확인필요 | 동의 여부를 표시하는 수단(체크박스 등)을 화면에서 찾지 못했습니다. |
| paper_form.png | 3 | B2-02 | 확인필요 | '[필수]개인정보 제3자 제공동의': 제공받는 자의 연락처가 표시되지 않았습니다(표준 개인정보 보호지침 제7조제3항: "그 성명(법인 또는 단체인 경우에는 그 명칭)과 연락처를 함 |
| paper_form.png | 4 | B1-02 | 미흡 | 법령상 근거로 안내문으로 전환하면 해당없음. 별도 동의를 유지한다면 이 항목은 강조해야 함: 민감정보·고유식별정보 항목 (근거: 시행령 제17조제3항제2호, 주민등록번호는 검수 기 |
| paper_form.png | 4 | B2-02 | 확인필요 | '[필수]고유식별정보 제3자 제공 동의': 제공받는 자의 연락처가 표시되지 않았습니다(표준 개인정보 보호지침 제7조제3항: "그 성명(법인 또는 단체인 경우에는 그 명칭)과 연락처 |
| paper_form.png | 4 | CMN-05-02 | 확인필요 | 글자로 된 선택지(예/아니오, 동의함/동의하지 않음 등)라 어느 쪽이 선택됐는지 화면에서 알 수 없습니다. 상태를 직접 지정해 주세요. |
| unique_id_consent.png | 1 | CMN-05-01 | 확인필요 | 동의 여부를 표시하는 수단(체크박스 등)을 화면에서 찾지 못했습니다. |
| user_signup_form.png | 2 | B1-02 | 미흡 | 법령상 근거로 안내문으로 전환하면 해당없음. 별도 동의를 유지한다면 이 항목은 강조해야 함: 민감정보·고유식별정보 항목 (근거: 시행령 제17조제3항제2호, 주민등록번호는 검수 기 |
| user_signup_form.png | 2 | CMN-01-01 | 미흡 | 처리 목적('멤버십 및 판매 서비스 제공과 관리를 위한 본인 식별,민원 처리 및 서비스개선·만족도 조사를 위한 연락,계약…')이 계약 이행과 법령상 의무에 따른 고유식별정보·민감정 |
| user_signup_form.png | 2 | CMN-03-01 | 미흡 | '필수기인정보의수집·이용에관한사항': 보유기간이 불명확합니다 — 법령에 따른 보존을 적으면서 다음이 빠져 있어 정보주체가 보존 기간을 예측할 수 없습니다: 구체적인 법률명, 보존  |
| user_signup_form.png | 2 | CMN-04-01 | 미흡 | 법령상 근거로 안내문으로 전환하면 해당없음. 별도 동의를 유지한다면 이 항목은 강조해야 함: 민감정보·고유식별정보 항목 (근거: 시행령 제17조제3항제2호, 주민등록번호는 검수 기 |
| user_signup_form.png | 2 | CMN-05-01 | 확인필요 | 동의 여부를 표시하는 수단(체크박스 등)을 화면에서 찾지 못했습니다. |
| user_signup_form.png | 3 | CMN-01-01 | 미흡 | 처리 목적('멤버십및 판매 서비스 제공과 관리를 위한 본인 식별,프로모션 참여 이력 관리, 계약 및 법령상 의무 이행')이 법령상 의무에 따른 고유식별정보·민감정보 처리인데(법 제 |
| user_signup_form.png | 3 | CMN-03-01 | 미흡 | '[필수고유식별정보의수집·이용에관한사항': 보유기간이 불명확합니다 — 법령에 따른 보존을 적으면서 다음이 빠져 있어 정보주체가 보존 기간을 예측할 수 없습니다: 구체적인 법률명,  |
| user_signup_form.png | 5 | C5-01 | 미흡 | 개인정보의 마케팅 활용 동의와 광고성 정보 수신 동의가 하나의 동의로 묶여 있습니다. 개인정보 마케팅 활용 동의(법 제22조제1항제7호)와 광고성 정보 수신 동의(정보통신망법 제5 |
| user_signup_form.png | 5 | C5-03 | 확인필요 | 여러 전송매체가 하나의 동의로 묶여 있습니다. 매체별 선택은 안내서 권고사항입니다. |
| user_signup_form.png | 5 | CMN-02-02 | 확인필요 | 필수 고지사항을 화면에서 찾지 못했습니다: 동의 거부권. 빠진 사항을 함께 적을 것을 권고합니다. 상세 내용이 별도 화면('>'·'보기')에 있는 것으로 보입니다. 상세 화면 캡처 |
| user_signup_form.png | 5 | CMN-03-01 | 미흡 | 보유기간이 불명확합니다 — 법령에 따른 보존을 적으면서 다음이 빠져 있어 정보주체가 보존 기간을 예측할 수 없습니다: 구체적인 법률명, 보존 기간, 기산점(언제부터인지). 법령에  |
| user_signup_form.png | 6 | C3-01 | 확인필요 | 필수 고지사항을 화면에서 찾지 못했습니다: 제공받는 자, 제공받는 자의 이용 목적, 개인정보 항목, 보유 및 이용 기간, 동의 거부권. 빠진 사항을 함께 적을 것을 권고합니다. 상 |
| user_signup_form.png | 6 | C3-02 | 확인필요 | 제공받는 자가 화면에 없어 특정 여부를 볼 수 없습니다(제공받는 자 누락은 C3-01이 지적합니다). 상세 내용이 별도 화면('>'·'보기')에 있는 것으로 보입니다. 상세 화면  |
| user_signup_form.png | 6 | CMN-02-02 | 확인필요 | 필수 고지사항을 화면에서 찾지 못했습니다: 동의 거부권. 빠진 사항을 함께 적을 것을 권고합니다. 상세 내용이 별도 화면('>'·'보기')에 있는 것으로 보입니다. 상세 화면 캡처 |
| user_signup_form.png | 6 | CMN-04-01 | 확인필요 | 강조 대상인 중요한 내용(보유기간, 제공받는 자 등) 영역을 찾지 못했습니다. 슬롯을 수동으로 지정한 뒤 다시 점검하세요. |
| web_aladin_table_required.png | 1 | CMN-04-01 | 미흡 | 강조 대상이 아닌 내용이 강조 표시되어 있습니다: 수집·이용 목적. 일반 내용까지 강조하면 중요한 내용이 구분되지 않을 수 있어, 법정 중요 내용(보유기간, 제공받는 자와 그 이용 |
| web_aladin_table_required.png | 1 | CMN-05-03 | 확인필요 | 필수 동의 목적에 맞춤형 추천·개인화 서비스(맞춤형추천)가 있습니다. 서비스의 본질적 기능일 수 있어 마케팅으로 단정하지 않습니다(통합 안내서 2025.7. 127쪽). 상품 홍보 |
| web_beautypoint_partner_01.png | 2 | B2-02 | 확인필요 | 제공받는 자의 연락처가 표시되지 않았습니다(표준 개인정보 보호지침 제7조제3항: "그 성명(법인 또는 단체인 경우에는 그 명칭)과 연락처를 함께 알려야 한다". 통합 안내서는 '바 |
| web_cjone_partner_01.png | 1 | B2-02 | 확인필요 | 제공받는 자의 연락처가 표시되지 않았습니다(표준 개인정보 보호지침 제7조제3항: "그 성명(법인 또는 단체인 경우에는 그 명칭)과 연락처를 함께 알려야 한다". 통합 안내서는 '바 |
| web_inquiry_notice_01.png | 1 | CMN-01-02 | 미흡 | 안내문에 동의 거부권·제공 선택·불이익 문구가 있습니다. 동의 대상과 구분되지 않아 동의 기반 처리로 오인될 수 있습니다(법 제22조제3항 취지, 검수 기준). 안내문으로 제공한다 |
| web_josun_member_01.png | 3 | CMN-05-02 | 확인필요 | '[선택] 개인정보 제3자 제공 동의': 체크박스의 선택 상태를 픽셀로 판정할 수 없습니다. 상태를 직접 지정해 주세요. |
| web_josun_member_01.png | 5 | CMN-05-02 | 확인필요 | '[선택] 공동회원 마케팅 활용 및 광고성 정보 수신 동의': 체크박스의 선택 상태를 픽셀로 판정할 수 없습니다. 상태를 직접 지정해 주세요. |
| web_kt_partner_collect_01.png | 1 | A1-02 | 확인필요 | 화면에서 찾지 못했습니다: 법적 근거. 법 제22조제3항은 동의 없이 처리하는 개인정보의 항목과 처리의 법적 근거를 개인정보 처리방침(법 제30조제2항)으로 공개하거나 정보주체에게 |
| web_kt_partner_collect_01.png | 1 | CMN-01-02 | 미흡 | 안내문에 동의 거부권·제공 선택·불이익 문구가 있습니다. 동의 대상과 구분되지 않아 동의 기반 처리로 오인될 수 있습니다(법 제22조제3항 취지, 검수 기준). 안내문으로 제공한다 |
| web_refund_account_collect_01.png | 1 | A1-02 | 확인필요 | 화면에서 찾지 못했습니다: 법적 근거. 법 제22조제3항은 동의 없이 처리하는 개인정보의 항목과 처리의 법적 근거를 개인정보 처리방침(법 제30조제2항)으로 공개하거나 정보주체에게 |
| web_refund_account_collect_01.png | 1 | CMN-01-02 | 미흡 | 안내문에 동의 거부권·제공 선택·불이익 문구가 있습니다. 동의 대상과 구분되지 않아 동의 기반 처리로 오인될 수 있습니다(법 제22조제3항 취지, 검수 기준). 안내문으로 제공한다 |
| web_refund_account_thirdparty_01.png | 1 | B2-02 | 확인필요 | 제공받는 자의 연락처가 표시되지 않았습니다(표준 개인정보 보호지침 제7조제3항: "그 성명(법인 또는 단체인 경우에는 그 명칭)과 연락처를 함께 알려야 한다". 통합 안내서는 '바 |
| web_shinhan_exchange_01.png | 1 | B2-02 | 확인필요 | 제공받는 자가 화면에 없어 특정 여부를 볼 수 없습니다(제공받는 자 누락은 B2-01이 지적합니다). 제공의 불가피성(이 제공이 서비스 계약 이행에 꼭 필요해 필수로 받는 것이 맞 |
| web_singapore_partner_collect_01.png | 1 | A1-02 | 확인필요 | 화면에서 찾지 못했습니다: 법적 근거. 법 제22조제3항은 동의 없이 처리하는 개인정보의 항목과 처리의 법적 근거를 개인정보 처리방침(법 제30조제2항)으로 공개하거나 정보주체에게 |
| web_singapore_partner_collect_01.png | 1 | CMN-01-02 | 미흡 | 안내문에 동의 거부권·제공 선택·불이익 문구가 있습니다. 동의 대상과 구분되지 않아 동의 기반 처리로 오인될 수 있습니다(법 제22조제3항 취지, 검수 기준). 안내문으로 제공한다 |
| web_uplus_partner_thirdparty_01.png | 1 | B2-02 | 확인필요 | 제공받는 자의 연락처가 표시되지 않았습니다(표준 개인정보 보호지침 제7조제3항: "그 성명(법인 또는 단체인 경우에는 그 명칭)과 연락처를 함께 알려야 한다". 통합 안내서는 '바 |
| web_vendor_worker_thirdparty_01.png | 1 | CMN-01-01 | 미흡 | 제공 목적('보세판매장운영에 관한 고식 에 따른필수 교육')이 법령상 의무(자료제출 요구 등)의 이행입니다(법 제17조제1항제2호). 법령에 근거한 제공은 동의 대상이 아니므로 동 |
