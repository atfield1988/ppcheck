# 정확도 지표 보고서 (R1)

판정 목록 안의 (캡처, 블록, 규칙) 쌍만 센다. 기대 판정은 검수 책임자가 정한 값이다. 도구 판정에 맞춰 고치지 않는다.

## 버전

- rule_version: 1.3.0
- pattern_version: 1.0.31
- threshold_version: 1.0.11
- ocr_model_version: rapidocr-3.10.0/onnxruntime-1.32.0/PP-OCRv5-korean-mobile/9d6cb6329b34
- mapping_version: 1.4.0
- onnxruntime: 1.32.0
- OCR 저신뢰 임계값(thresholds.yaml): 0.55

## 입력

- judgments.yaml SHA-256: b34e95d0afdbe39e507f9a15112a4736c3ea1d5d8251ea22b083357728b7d599

| 캡처 | split | 구분 | device | control | layout | capture_state | 이미지 SHA-256 | result_hash | 재분석 동일 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| general_consent.png | dev | 개발용 | web | none | modal | unknown | 0a5e3c99a8835a4b42a1147a0e99ae0428f021bc3f69361056ce803a7399cc4d | ddcdc756b7c92ba9ea180fc6850499d5263afb84f42c01aad08e61404ca5a0eb | 예 |
| list_screen.png | dev | 개발용 | web | checkbox | list | unknown | f73ad00dd5cb252870eb2e9919e4d5abcd33417d9788fd65159cffa38e3d1e41 | 4807afa5b7ece4419b93d3315cd2da7f26699ea94e71e9f6efb2792ff905580b | 예 |
| mobile_beauty_trial_apply_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 47a824244b19397b03e836382b6be24245726bb7c58297e4a209562ad9931c39 | 142c412141b8f01426ce230083f02c53ab53ec82cb7868984d3f6e545d682364 | 예 |
| mobile_beauty_trial_brand_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 58b8643dd57efeb68e396a912a6778ac1d8c899a7a7bdc5951070b7d5a0c5ad9 | a3acef3dd9e5b0872a8ebf344dfe27f60d0e0f45304cb4bda62b9e2760a4dc25 | 예 |
| mobile_beauty_trial_marketing_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | bd30b0560092bbefbe2add23d343b0a798339d4d0dcb6e42aa9a6611384c0c6f | fc6afec1fc133582501d2c7406ed4b227ab3c1f460b10b3188c10fe140aa140f | 예 |
| mobile_kakao_marketing_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | page | unknown | 7c150faecf1c16ef95bf00bf81874bc4aa2eadb76390bd248b0589a4d9f8bb7f | fbf4a3b4870338ece59ccc33822f92b86f7963ac8c3351178aa533551964dec7 | 예 |
| mobile_offlineqr_marketing_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | a7823508192398a66c2f8f73a3f2830b291a4f0eda531222a2ee71e38b1a8b2f | 07a38b4e54b0cb49dd16d4c7352d3cfce2c961db7e1791cc7ff7e80afc7f5833 | 예 |
| mobile_posqr_signup_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | checkbox | list | unknown | fe44d87ec8a4351fecc1d62ae85332512f9eafc2fb2002bba07ff2f6d39d0abc | e09fc57d5b6ac125a2dbf502f1d77341baf72a453ea6ec84c7f4b94831ea2ef8 | 예 |
| mobile_profile_beauty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 78366fc31862ea8458e6325cdd95c4b785a2c817d8580fd4855ed0b87b6b3e69 | fedae97aab47e94eb8648ccf58f61e1dd2882e0742cc07d7832700e26a5018e2 | 예 |
| mobile_profile_fashion_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | d805266634ce1e5aa2c14fc7952771c342657600332de8dc06f7b821657ec276 | 2804591c3482d0a6554e464e3389f9cf165934607a988e02c3043d1815afe3d1 | 예 |
| mobile_profile_fashion_list_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 5945c1bbe592fa6ff177e5257cb3a3a88f66eeac9dbb967909c9414179c719ce | 8351cdfa8d968ef379bb4e2ef94b850a11f01c31c9219934ae06e9dc7ecdbc24 | 예 |
| mobile_sgi_insurance_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | a14e963b0169e97a7da02bb0f6332d3cecd5b5b89973beb4fa20760a91dbc351 | 3aebba515747b68f31d616685f7dd34706e045fcc82e3bcb6f5d24175b882615 | 예 |
| mobile_smilepay_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 505a68e6ded29b720b7063c92c171b7f5c737fa3a52ef0b8ffbc1b34017974a8 | ebe7da055543b30b28a73db3e1f59169ddb896b462346dc9316065040a2bee4b | 예 |
| mobile_special_order_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | checkbox | modal | unknown | 6dba52410db3cca345d4c2da3bcc7c228609ba949321a2862c065293be613938 | d354992a6f59b2aacd2c810c0272a1631228e59bd43a47b3cbf7bfd722593dce | 예 |
| mobile_voc_event_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 1201213faa37eaf13f7b819a3fb8ae9ac6bb3e656d274222359465fd357bab36 | f4d7bead0214fdfa9f48419c3700171e2a1b0c12fd5b0c507378cd8ed584d06b | 예 |
| mobile_voc_receipt_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 78c7955709ccc6a84f621e0ae10dc252ea5dead4a9b3569aea1ed9f4156f5c29 | 07d1d2d2d8022ae8b7d2e95fd43c047a8297e9f4062265751f0a197008fb1cdb | 예 |
| notice_modal_table.png | dev | 개발용 | web | none | modal | unknown | 65326834f7a300b4de5b7a8a4ada4b0ec9935ca887a3e11f3adeb657a0a28850 | 5a30bd4a764d35ec1e32d9386e4cbe300a6240ce20a29ac48bf77812f5122260 | 예 |
| paper_form.png | dev | 개발용 | paper | checkbox | page | unknown | 06b9dbf6bcc2ae310b351da833a21fa4ae3eca5a9468eceb8e7e852a064b0263 | dbfe133502cb945e4ca95ebcca1a7235c49cb898727e6ee5d284c1741f77e154 | 예 |
| paper_guide2025_consent_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | paper | none | page | unknown | cb4e4aa4d8b3f619e212836c8942ac4a207a16cc174fcb1c1a613d9e5379e530 | 3f3289d268a88bb433a38b797036c1c21046f9696ebfb00b745e7a64e5dfa8c3 | 예 |
| paper_guide2025_notice_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | paper | none | page | unknown | 4eb5d08e9e7a8efffc510041d6f7e4ac69c0d35d62d36dc881e6d6224030e15e | 6262ed477d813e0e99eb655e3bd90eb5d98fe0b5ec7ed5d8762f133c4075b8b6 | 예 |
| unique_id_consent.png | dev | 개발용 | web | none | modal | unknown | 982cdc25d97fac4262c1cacd3955807854e0587cc6cf8a645c9a00166294b374 | 8a093351880b37d68d5a38776221e50ec03a7ec33d19bd4d92f9df6ea84e8ddc | 예 |
| user_signup_form.png | dev | 개발용 | web | checkbox | page | unknown | 3cfa4fbbb012fc152e7566799cfa61f93c29f86b985b0b66272a3404379bf6dc | b1bbfeccc782bd9accb9d13b2b54c1722b8ebf2f715bef3c1a39bb1e66456861 | 예 |
| web_aladin_table_required.png | dev | 개발용 | web | none | page | unknown | 16421d825f392c3a978cb8f55744112600c3050ad17041ab9fc8fe4953db286c | 58a322ecd9248dcec270f01dbc2662fb68e3557d87f5e0eece5654be45d11c15 | 예 |
| web_beautypoint_partner_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | f1dc404a56f4192975c4211f12c037076a8781fef721d9291b62d39bac29f1bd | 9328a17173ffa14fe0573516f245efa05b68822dd1ce416f8dbd0bbcc5d945a3 | 예 |
| web_cjone_partner_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | c199b37382e284ee9f55b97dde78883a418bf031d7275af5dfbeb691cf9e027e | 773942ebc1659a82284cb82aa5b32bcf53ea3122454a1bb659e4e40ae015be2d | 예 |
| web_hotline_report_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | 65060e414a6a91b860ab1968cbf6f7099812640b6139f36e6c24c25e5cff094b | 3862d5bad6d7290d8c9d882388a130256d59da73e5e8c2db4ae57749fdae0375 | 예 |
| web_inquiry_notice_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | d9f0d5b3719fbdaa2582895466c7bcc2dfcb5dbaaa4fc69cf4eaaf55cf909348 | d5313821087aa22a6b2542cc7e6e805d8878a72a00294e7c23945bc8a966ca69 | 예 |
| web_inquiry_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | 6d4aa82c08da3e81fa8894d528c4a8d1c0dcffd9c2b155b52c526656c8bee124 | 2f1ca6e09fd73cedefd5d6bb677bd7fa62b5840ae2ce87e080c2111a21305ddf | 예 |
| web_josun_member_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | page | unknown | 6a9f784102bb6011a5c30faeb847eaf6db88b81218efc4e62c2acec75e7264a7 | ccb7eab1bec27dd5319262f9a6023ff973dae1e056cf2eb9cb7b91169d02edff | 예 |
| web_kt_partner_collect_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | 0b0650023040eee833263ef23d4784fe91eea19d23e354a79e1f6493a030a250 | e4273f358e06cd85059ebcd60c85bf68a0aae57571f0c547d629c9f1b5ec480a | 예 |
| web_profile_beauty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | page | unknown | 37913713254f028ba24b8804321b50cf1e57ad047cc3cea801858c70084094e7 | 0834859f83452be999c89cffd07e0afe3815cf5ac154a78cc0130ee82b70c0ba | 예 |
| web_refund_account_collect_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | d8e2c846f97cc3bd657871869c254849f26e92311b8d722fd55be434e1ef4890 | ed65b63424e293fbfad030ff2d632c2905cbfd319fd912e0c2f1216fe73c8a78 | 예 |
| web_refund_account_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | page | unknown | ece729a3d35d0ffc572e5e06ae12eb9e770266320af4f3bb3f93167a61ee8588 | 7f56a33d45acc9ad982573be679fadd1c85e6d72353250acf35941844943a554 | 예 |
| web_restock_alert_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | modal | unknown | 776d2dbb98d417e6ed8d9b741acd2acfe377298cc6ee7c092b05b978f8293881 | 3f48fb39036501823ae8c2dfe255807aa29a5d049e55f4f33f4051feacfb98ac | 예 |
| web_shinhan_exchange_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | page | unknown | 60e431c6605e58e13eaf583cbbaa53058e966fb6e3ac2f1bffd3eb6d3ea91d7f | 04a7c58f9ecd22c32b690438d6d9188f91b454a3b315aa362dce7e1e544bec0b | 예 |
| web_singapore_partner_collect_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | 995d953b1482a9357fdc663c5d8976e677607be82997d1e54f8f7c5ce7a82056 | 0f0af0cbc0afc9b4fbcbe0197dee8039eb6d8e8efdb4b66d0a7073286fe91878 | 예 |
| web_ssgpoint_signup_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | radio | page | unknown | 7a96b9b917cbeafba84eaa5709bff8ae0866d5212f2aa735f62c3c30cf00e25f | 64155f76af71caf0f1cf00441307f783a068b86380d449bd0808626412695e27 | 예 |
| web_uplus_partner_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | 07a6f114212d40e698364cffffaf058ac312ddd02775ce87dd4075390a09e87d | 866b3777d18c909a396902b89ae2d289745a84705f53fbbc4e7dbd5419ad7094 | 예 |
| web_vendor_signup_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | d1fcc6eaad749e26cd5f73379bb12a07cabb62e59a251a8b0ba6073f14f1c743 | 8421a2ae5c29a18f6138004650d229a1c15c9036ee94fa838861aef990fe5fc7 | 예 |
| web_vendor_worker_collect_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | 7f7da05bb5bf142019d0758d4a7b0494d3b723c456c802f0e8336690acc3d1dc | f8ffff54401963990e9cc34f61022fc600bc911812de8d661b16ac564a1318db | 예 |
| web_vendor_worker_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | 68582e68db4eee8494556f4a62a3268e6c8e8e6bddf929788a201d2424849011 | 6cfaafb2b322811a079a46661acc8db2d7fc3b685164ac19155360b7bee759e0 | 예 |

결정론 확인: 같은 캡처를 두 번 분석해 result_hash가 같은 것 41/41장.

## 전체

| 구분 | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 전체 | 338 | 291 | 0 | 0 | 0 | 3 | 20 | 24 | 0 | 0.0710 |  |

- 잘못된 위반(오탐 중 도구 위반 + 과대 판정 + 확인필요→위반): 0건
- 보류율(보류/판정 수): 0.0710
- 일치율: 0.8609

### 판정 상태 분포

| 상태 | 검수 판정 | 도구 판정 |
| --- | ---: | ---: |
| 위반 | 4 | 4 |
| 미흡 | 77 | 70 |
| 확인필요 | 40 | 54 |
| 적합 | 154 | 139 |
| 해당없음 | 63 | 71 |

## 재검토 전·후

재검토 전은 처음 블라인드 판정(judgments.yaml 의 `blind_status`), 재검토 후는 첫 측정 뒤 검수자가 바꾼 판정(`adjudicated: true`)을 기대값으로 센 것이다.

재검토한 판정: 52건

| 구분 | 재검토 전 일치 | 재검토 전 잘못된 위반 | 재검토 전 일치율 | 재검토 후 일치 | 재검토 후 잘못된 위반 | 재검토 후 일치율 | 판정 수 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 개발용 | 33 | 0 | 1.0000 | 33 | 0 | 1.0000 | 33 |
| 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 210 | 0 | 0.6885 | 258 | 0 | 0.8459 | 305 |

| 캡처 | 블록 | 규칙 | 재검토 전 | 재검토 후 | 도구 |
| --- | ---: | --- | --- | --- | --- |
| mobile_beauty_trial_apply_01.png | 1 | A1-02 | 적합 | 미흡 | 확인필요 |
| mobile_beauty_trial_brand_01.png | 1 | CMN-01-02 | 적합 | 해당없음 | 해당없음 |
| mobile_beauty_trial_brand_01.png | 1 | CMN-05-01 | 적합 | 확인필요 | 확인필요 |
| mobile_beauty_trial_marketing_01.png | 1 | CMN-05-01 | 적합 | 확인필요 | 확인필요 |
| mobile_kakao_marketing_01.png | 1 | CMN-05-01 | 적합 | 확인필요 | 확인필요 |
| mobile_kakao_marketing_01.png | 1 | CMN-05-02 | 적합 | 해당없음 | 해당없음 |
| mobile_offlineqr_marketing_01.png | 1 | CMN-04-01 | 적합 | 미흡 | 미흡 |
| mobile_offlineqr_marketing_01.png | 1 | CMN-05-01 | 적합 | 확인필요 | 확인필요 |
| mobile_posqr_signup_01.png | 3 | CMN-02-02 | 적합 | 해당없음 | 확인필요 |
| mobile_posqr_signup_01.png | 3 | CMN-04-01 | 적합 | 해당없음 | 확인필요 |
| mobile_posqr_signup_01.png | 4 | CMN-02-02 | 적합 | 해당없음 | 확인필요 |
| mobile_posqr_signup_01.png | 6 | CMN-04-01 | 적합 | 확인필요 | 확인필요 |
| mobile_posqr_signup_01.png | 7 | C1-01 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 7 | CMN-02-02 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 7 | CMN-03-01 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 7 | CMN-03-02 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 7 | CMN-04-01 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 7 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| mobile_posqr_signup_01.png | 7 | CMN-05-03 | 적합 | 해당없음 | 해당없음 |
| mobile_profile_beauty_01.png | 1 | CMN-05-01 | 적합 | 확인필요 | 확인필요 |
| mobile_profile_fashion_01.png | 1 | CMN-05-01 | 적합 | 확인필요 | 확인필요 |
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
| paper_guide2025_consent_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| web_cjone_partner_01.png | 1 | CMN-01-02 | 적합 | 해당없음 | 해당없음 |
| web_hotline_report_01.png | 1 | CMN-03-01 | 적합 | 미흡 | 미흡 |
| web_hotline_report_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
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
| web_uplus_partner_thirdparty_01.png | 1 | CMN-01-02 | 적합 | 해당없음 | 해당없음 |
| web_vendor_signup_01.png | 1 | CMN-03-01 | 적합 | 미흡 | 미흡 |
| web_vendor_signup_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| web_vendor_worker_collect_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 2 | CMN-05-01 | 적합 | 확인필요 | 확인필요 |

## 규칙 ID 재분류·기본 확인필요 제외

재분류는 판정이 아니라 규칙 ID만 바뀐 행이다(`reclassified_from`, 재검토 건수에 넣지 않는다). 제외는 판정이 기록됐지만 도구 사유가 기본 질의뿐이라 일치율 분모에서 뺀 행이다.

재분류 행: 2건 · 기본 확인필요 제외 행: 1건

| 캡처 | 블록 | 규칙 | 원래 규칙 | 판정 |
| --- | ---: | --- | --- | --- |
| web_vendor_worker_thirdparty_01.png | 2 | B2-01 | C3-01 | 미흡 |
| web_vendor_worker_thirdparty_01.png | 2 | B2-02 | C3-02 | 적합 |

| 캡처 | 블록 | 규칙 | 정답 | 제외 사유 |
| --- | ---: | --- | --- | --- |
| web_vendor_worker_thirdparty_01.png | 2 | B2-02 | 적합 | 도구 사유가 기본 질의(제공의 불가피성)뿐 |

## split별

평가용은 도구 오류 원인 분석·재검토·수정에 쓰였는지에 따라 둘로 나눈다(judgments.yaml 의 `analysed`). 쓰인 것은 회귀 세트이고 일반화 점수가 아니다. 미사용이 0건이면 0으로 둔다.

| split | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 개발용 | 33 | 33 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 튜닝에 쓴 데이터라 정확도를 뜻하지 않음 |
| 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 305 | 258 | 0 | 0 | 0 | 3 | 20 | 24 | 0 | 0.0787 |  |
| 평가용(미사용) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |

## device별

| device | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| mobile | 127 | 103 | 0 | 0 | 0 | 2 | 5 | 17 | 0 | 0.1339 |  |
| paper | 24 | 24 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web | 187 | 164 | 0 | 0 | 0 | 1 | 15 | 7 | 0 | 0.0374 |  |

## control별

| control | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| checkbox | 122 | 100 | 0 | 0 | 0 | 0 | 10 | 12 | 0 | 0.0984 |  |
| none | 193 | 172 | 0 | 0 | 0 | 3 | 10 | 8 | 0 | 0.0415 |  |
| radio | 23 | 19 | 0 | 0 | 0 | 0 | 0 | 4 | 0 | 0.1739 |  |

## layout별

| layout | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| list | 43 | 31 | 0 | 0 | 0 | 0 | 2 | 10 | 0 | 0.2326 |  |
| modal | 145 | 131 | 0 | 0 | 0 | 2 | 7 | 5 | 0 | 0.0345 |  |
| page | 150 | 129 | 0 | 0 | 0 | 1 | 11 | 9 | 0 | 0.0600 |  |

## 규칙별

| 규칙 | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| A1-02 | 6 | 5 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.1667 |  |
| A3-02 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| A7-02 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0000 | 표본 부족 |
| A8-01 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0000 | 표본 부족 |
| A8-02 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0000 | 표본 부족 |
| B1-01 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| B1-02 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 1.0000 | 표본 부족 |
| B2-01 | 11 | 11 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| C1-01 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| C3-01 | 2 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| C3-02 | 2 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0.0000 | 표본 부족 |
| C5-01 | 7 | 5 | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 0.1429 |  |
| C5-02 | 10 | 9 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0000 |  |
| C5-03 | 7 | 6 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0000 |  |
| CMN-01-01 | 24 | 19 | 0 | 0 | 0 | 0 | 3 | 2 | 0 | 0.0833 |  |
| CMN-01-02 | 5 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| CMN-02-02 | 26 | 18 | 0 | 0 | 0 | 0 | 0 | 8 | 0 | 0.3077 |  |
| CMN-03-01 | 52 | 47 | 0 | 0 | 0 | 2 | 3 | 0 | 0 | 0.0000 |  |
| CMN-03-02 | 44 | 42 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0.0000 |  |
| CMN-04-01 | 41 | 36 | 0 | 0 | 0 | 0 | 0 | 5 | 0 | 0.1220 |  |
| CMN-05-01 | 39 | 30 | 0 | 0 | 0 | 0 | 3 | 6 | 0 | 0.1538 |  |
| CMN-05-02 | 13 | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| CMN-05-03 | 40 | 39 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0000 |  |

## 캡처별

| 캡처 | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| general_consent.png | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| list_screen.png | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_beauty_trial_apply_01.png | 3 | 2 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.3333 | 표본 부족 |
| mobile_beauty_trial_brand_01.png | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_beauty_trial_marketing_01.png | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_kakao_marketing_01.png | 10 | 8 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 0.2000 |  |
| mobile_offlineqr_marketing_01.png | 8 | 5 | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0.0000 |  |
| mobile_posqr_signup_01.png | 39 | 27 | 0 | 0 | 0 | 0 | 2 | 10 | 0 | 0.2564 |  |
| mobile_profile_beauty_01.png | 7 | 6 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.1429 |  |
| mobile_profile_fashion_01.png | 6 | 4 | 0 | 0 | 0 | 1 | 0 | 1 | 0 | 0.1667 |  |
| mobile_profile_fashion_list_01.png | 7 | 5 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 0.2857 |  |
| mobile_sgi_insurance_01.png | 7 | 6 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0.0000 |  |
| mobile_smilepay_thirdparty_01.png | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| mobile_special_order_01.png | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_voc_event_01.png | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_voc_receipt_01.png | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| notice_modal_table.png | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| paper_form.png | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| paper_guide2025_consent_01.png | 6 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| paper_guide2025_notice_01.png | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| unique_id_consent.png | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| user_signup_form.png | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_aladin_table_required.png | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| web_beautypoint_partner_01.png | 15 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_cjone_partner_01.png | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_hotline_report_01.png | 5 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_inquiry_notice_01.png | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| web_inquiry_thirdparty_01.png | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_josun_member_01.png | 24 | 14 | 0 | 0 | 0 | 0 | 8 | 2 | 0 | 0.0833 |  |
| web_kt_partner_collect_01.png | 6 | 4 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0.0000 |  |
| web_profile_beauty_01.png | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_refund_account_collect_01.png | 7 | 5 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0.0000 |  |
| web_refund_account_thirdparty_01.png | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_restock_alert_01.png | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_shinhan_exchange_01.png | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_singapore_partner_collect_01.png | 6 | 4 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0.0000 |  |
| web_ssgpoint_signup_01.png | 23 | 19 | 0 | 0 | 0 | 0 | 0 | 4 | 0 | 0.1739 |  |
| web_uplus_partner_thirdparty_01.png | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_vendor_signup_01.png | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_vendor_worker_collect_01.png | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_vendor_worker_thirdparty_01.png | 15 | 12 | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0.0667 |  |

## 틀린 건 상세 (오탐·과대·확인필요→위반·미탐·기타 불일치)

OCR 의심 신호는 근거 영역 중 신뢰도가 저신뢰 임계값 미만인 것이 있는지를 뜻하며 확정 원인이 아니다. 확정은 검수자가 judgments.yaml 의 `ocr_cause` 로 기입한다.

| 캡처 | 블록 | 규칙 | 검수 | 도구 | 분류 | OCR 의심 | 최저 신뢰도 | 근거 quote | ocr_cause(검수자) |
| --- | ---: | --- | --- | --- | --- | --- | ---: | --- | --- |
| mobile_offlineqr_marketing_01.png | 1 | A7-02 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| mobile_offlineqr_marketing_01.png | 1 | A8-01 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| mobile_offlineqr_marketing_01.png | 1 | A8-02 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| mobile_posqr_signup_01.png | 4 | CMN-03-01 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9361 | [필수]고유식별정보의 수집 ·이용 | 미기입 |
| mobile_posqr_signup_01.png | 5 | C5-01 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9288 | [선택]마케팅 정보 수신 | 미기입 |
| mobile_profile_fashion_01.png | 1 | CMN-03-01 | 미흡 | 적합 | 미탐 | 아니오 | 0.9475 | 패션 정보수집 및 이용동의 | 미기입 |
| mobile_sgi_insurance_01.png | 1 | CMN-03-01 | 미흡 | 적합 | 미탐 | 아니오 | 0.9606 | 서울보증보험 신청 동의내역 | 미기입 |
| web_josun_member_01.png | 3 | C3-02 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9233 | [선택] 개인정보 제3자 제공 동의 | 미기입 |
| web_josun_member_01.png | 3 | CMN-03-01 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9233 | [선택] 개인정보 제3자 제공 동의 | 미기입 |
| web_josun_member_01.png | 3 | CMN-03-02 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9233 | [선택] 개인정보 제3자 제공 동의 | 미기입 |
| web_josun_member_01.png | 5 | C5-02 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9704 | [선택] 공동회원 마케팅 활용 및 광고성 정보 수신 동의 | 미기입 |
| web_josun_member_01.png | 5 | C5-03 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9704 | [선택] 공동회원 마케팅 활용 및 광고성 정보 수신 동의 | 미기입 |
| web_josun_member_01.png | 5 | CMN-03-01 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9704 | [선택] 공동회원 마케팅 활용 및 광고성 정보 수신 동의 | 미기입 |
| web_josun_member_01.png | 5 | CMN-03-02 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9704 | [선택] 공동회원 마케팅 활용 및 광고성 정보 수신 동의 | 미기입 |
| web_josun_member_01.png | 5 | CMN-05-03 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9704 | [선택] 공동회원 마케팅 활용 및 광고성 정보 수신 동의 | 미기입 |
| web_kt_partner_collect_01.png | 1 | CMN-01-01 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| web_kt_partner_collect_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| web_refund_account_collect_01.png | 1 | CMN-01-01 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| web_refund_account_collect_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| web_singapore_partner_collect_01.png | 1 | CMN-01-01 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| web_singapore_partner_collect_01.png | 1 | CMN-05-01 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| web_vendor_worker_thirdparty_01.png | 1 | C3-01 | 미흡 | 해당없음 | 미탐 | 근거 없음 | - |  | 미기입 |
| web_vendor_worker_thirdparty_01.png | 1 | C3-02 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |

## 블록 불일치

판정의 `title` 과 도구 블록 제목이 정규화 후 다르면 (캡처, 블록, 규칙)을 일치·오탐 등 분류에서 빼고 여기에 센다. 정규화 규칙: 블록 제목 비교용 정규화. ① 헤더 인식과 같은 textnorm.compact(backend/data/regex_patterns.yaml 의 normalize: 기호 통일 char_map (ㆍ‧∙・• -> ·, 전각 괄호 -> 반각 등) + OCR 오타 보정 synonyms(기인정보->개인정보, 특의->동의, 결우->경우, 제삼자->제3자 등) + 공백 제거) ② NFKC ③ 괄호류([] () {} <> 【】 「」 〈〉 등) 제거 ④ 구분 기호(가운뎃점 ·, 쉼표 , ，, 모점 、) 제거. 조사·그 밖의 글자는 바꾸지 않는다.

블록 불일치: 0건

## 미탐 후보 (검수자가 추가로 적은 '도구 목록에 없는 문제')

일치율 분모에 넣지 않는다. 도구 목록 밖이라 확정 미탐이 아니라 후보로만 센다.

미탐 후보: 17건

| 캡처 | split | 블록 | 규칙 | 검수 판정 | 메모 |
| --- | --- | ---: | --- | --- | --- |
| mobile_beauty_trial_apply_01.png | holdout | 1 | CMN-01-02 | 미흡 | 재검토(2026-11-22): 조각 블록 정정에 따른 이동(블록 2 → 1, 안내문 본체). 처음 메모: 보고서 슬라이드 71: '개인정보 수집 및 이용 안내'인데 '동의하신 것으로 간주됩니다. 동의하지 않으실 경우, 체험단 응모를 직접 취소하실 수 있습니다' 문구가 있음 → 동의를 받지 않으므로 거부권(불이익) 문구 삭제(안내문에 거부권·불이익 문구, 검수 기준) |
| mobile_posqr_signup_01.png | holdout | 4 | CMN-01-01 | 확인필요 | [캡처 밖 확인] 보고서 슬라이드 24 ⓑ: 법령상 처리하는 고유식별정보인데 수집·이용 동의 형태. 슬라이드 28 ⓒ: 거부권 문구 삭제(5번 블록에 CMN-01-01 행이 없어 추가 행) |
| mobile_smilepay_thirdparty_01.png | holdout | 1 | - | 확인필요 | 유형 오분류: 선택 제3자 제공 동의(C형)인데 도구는 안내문으로 분류 |
| mobile_smilepay_thirdparty_01.png | holdout | 1 | C3-01 | 미흡 | '제공받는 자의 보유·이용 기간'이 아닌 '제공기간' 라벨(슬라이드 67 ⓒ) |
| mobile_smilepay_thirdparty_01.png | holdout | 1 | C3-01 | 미흡 | '제공받는 자의 이용 목적'이 아닌 '제공 이용 목적' 라벨(슬라이드 67 ⓑ) |
| mobile_smilepay_thirdparty_01.png | holdout | 1 | C3-01 | 미흡 | 동의를 받으므로 동의 거부권(거부할 권리·거부 시 불이익) 문구 추가 필요(슬라이드 67 ⓓ) |
| mobile_smilepay_thirdparty_01.png | holdout | 1 | C3-02 | 미흡 | 제공받는 자를 '제공 업체(제휴사)'로 표기해 제공받는 자인지 알 수 없음(슬라이드 66 ⓐ-⑴). [캡처 밖 확인] 처리방침의 제공받는 자 이름(㈜스마일페이먼츠)과 동의문 이름(주식회사 지마켓)이 다름(보고서 슬라이드 66) |
| mobile_smilepay_thirdparty_01.png | holdout | 1 | CMN-04-01 | 미흡 | 제공받는 자, 이용 목적, 보유·이용 기간에 강조 표시 없음(슬라이드 67 ⓐ-⑵·ⓑ·ⓒ) |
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
| 미흡 | 23 |
| 확인필요 | 28 |
| 적합 | 55 |
| 해당없음 | 26 |

| 캡처 | 블록 | 규칙 | 도구 판정 | 사유 |
| --- | ---: | --- | --- | --- |
| list_screen.png | 1 | A1-02 | 확인필요 | 필수 고지사항을 화면에서 찾지 못했습니다: 개인정보 항목, 법적 근거 상세 내용이 별도 화면('>'·'보기')에 있는 것으로 보입니다. 상세 화면 캡처를 함께 올려 점검하세요. ( |
| list_screen.png | 3 | C5-01 | 확인필요 | 광고성 정보 수신 동의만 있고, 화면에서 홍보·판매 권유 목적의 개인정보 이용 동의(법 제22조제1항제7호)를 찾지 못했습니다. 두 동의는 근거 법률이 다른 별개의 동의입니다. |
| list_screen.png | 3 | CMN-02-02 | 확인필요 | 필수 고지사항을 화면에서 찾지 못했습니다: 동의 거부권 상세 내용이 별도 화면('>'·'보기')에 있는 것으로 보입니다. 상세 화면 캡처를 함께 올려 점검하세요. |
| list_screen.png | 3 | CMN-04-01 | 확인필요 | 강조 대상인 중요한 내용(보유기간, 제공받는 자 등) 영역을 찾지 못했습니다. 슬롯을 수동으로 지정한 뒤 다시 점검하세요. |
| list_screen.png | 4 | C5-01 | 확인필요 | 광고성 정보 수신 동의만 있고, 화면에서 홍보·판매 권유 목적의 개인정보 이용 동의(법 제22조제1항제7호)를 찾지 못했습니다. 두 동의는 근거 법률이 다른 별개의 동의입니다. |
| list_screen.png | 4 | CMN-02-02 | 확인필요 | 필수 고지사항을 화면에서 찾지 못했습니다: 동의 거부권 상세 내용이 별도 화면('>'·'보기')에 있는 것으로 보입니다. 상세 화면 캡처를 함께 올려 점검하세요. |
| list_screen.png | 4 | CMN-04-01 | 확인필요 | 강조 대상인 중요한 내용(보유기간, 제공받는 자 등) 영역을 찾지 못했습니다. 슬롯을 수동으로 지정한 뒤 다시 점검하세요. |
| mobile_beauty_trial_brand_01.png | 1 | B2-02 | 확인필요 | 제공받는 자의 연락처가 표시되지 않았습니다(표준 개인정보 보호지침 제7조제3항: "그 성명(법인 또는 단체인 경우에는 그 명칭)과 연락처를 함께 알려야 한다". 통합 안내서는 '바 |
| mobile_offlineqr_marketing_01.png | 1 | C5-03 | 확인필요 | 여러 전송매체가 하나의 동의로 묶여 있습니다. 매체별 선택은 안내서 권고사항입니다. |
| mobile_smilepay_thirdparty_01.png | 1 | C3-01 | 미흡 | 필수 고지사항을 화면에서 찾지 못했습니다: 동의 거부권 제3자 제공 동의의 보유기간이 '제공받는 자의 보유·이용 기간'으로 표시되어 있지 않습니다(법 제17조제2항제4호). |
| mobile_smilepay_thirdparty_01.png | 1 | C3-02 | 미흡 | 제공받는 자가 '제휴사'처럼 유형으로만 적혀 있어 수령 법인을 식별할 수 없습니다(이름 또는 상호를 각각 적어야 함). |
| mobile_smilepay_thirdparty_01.png | 1 | CMN-02-02 | 확인필요 | 필수 고지사항을 화면에서 찾지 못했습니다: 동의 거부권 다만 필수·선택 표시가 없어 동의 유형이 미상이라 이 판정은 확인필요로 둡니다(유형 미상). |
| mobile_smilepay_thirdparty_01.png | 1 | CMN-04-01 | 미흡 | 중요한 내용이 다른 내용과 구분되도록 강조(크기·색·굵기·밑줄)되어 있지 않습니다: 보유 및 이용 기간, 제공받는 자, 제공받는 자의 이용 목적 |
| mobile_smilepay_thirdparty_01.png | 1 | CMN-05-01 | 미흡 | 제3자 제공은 계약 이행 예외가 없어 정보주체의 동의가 필요한데(법 제17조제1항), 명시적인 동의 수단(체크박스 등) 없이 안내·버튼 누름·동의 간주로 처리하고 있습니다. |
| paper_form.png | 2 | CMN-05-01 | 확인필요 | 동의 여부를 표시하는 수단(체크박스 등)을 화면에서 찾지 못했습니다. |
| paper_form.png | 3 | B2-02 | 확인필요 | 제공받는 자의 연락처가 표시되지 않았습니다(표준 개인정보 보호지침 제7조제3항: "그 성명(법인 또는 단체인 경우에는 그 명칭)과 연락처를 함께 알려야 한다". 통합 안내서는 '바 |
| paper_form.png | 4 | B1-02 | 미흡 | 법령상 근거로 안내문으로 전환하면 해당없음. 별도 동의를 유지한다면 이 항목은 강조해야 함: 민감정보·고유식별정보 항목 안내문 전환 대상이라 동의 거부권 고지를 점검하지 않음(안내 |
| paper_form.png | 4 | B2-02 | 확인필요 | 제공받는 자의 연락처가 표시되지 않았습니다(표준 개인정보 보호지침 제7조제3항: "그 성명(법인 또는 단체인 경우에는 그 명칭)과 연락처를 함께 알려야 한다". 통합 안내서는 '바 |
| paper_form.png | 4 | CMN-05-02 | 확인필요 | 글자로 된 선택지(예/아니오, 동의함/동의하지 않음 등)라 어느 쪽이 선택됐는지 화면에서 알 수 없습니다. 상태를 직접 지정해 주세요. |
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
| web_aladin_table_required.png | 1 | CMN-05-03 | 확인필요 | 필수 동의 목적에 맞춤형 추천·개인화 서비스(맞춤형추천)가 있습니다. 서비스의 본질적 기능일 수 있어 마케팅으로 단정하지 않습니다(통합 안내서 2025.7. 127쪽). 상품 홍보 |
| web_beautypoint_partner_01.png | 2 | B2-02 | 확인필요 | 제공받는 자의 연락처가 표시되지 않았습니다(표준 개인정보 보호지침 제7조제3항: "그 성명(법인 또는 단체인 경우에는 그 명칭)과 연락처를 함께 알려야 한다". 통합 안내서는 '바 |
| web_cjone_partner_01.png | 1 | B2-02 | 확인필요 | 제공받는 자의 연락처가 표시되지 않았습니다(표준 개인정보 보호지침 제7조제3항: "그 성명(법인 또는 단체인 경우에는 그 명칭)과 연락처를 함께 알려야 한다". 통합 안내서는 '바 |
| web_inquiry_notice_01.png | 1 | CMN-01-02 | 미흡 | 안내문에 동의 거부권·제공 선택·불이익 문구가 있습니다. 동의 대상과 구분되지 않아 동의 기반 처리로 오인될 수 있습니다(법 제22조제3항 취지, 검수 기준). 안내문으로 제공한다 |
| web_kt_partner_collect_01.png | 1 | A1-02 | 미흡 | 필수 고지사항을 화면에서 찾지 못했습니다: 법적 근거 |
| web_kt_partner_collect_01.png | 1 | CMN-01-02 | 미흡 | 안내문에 동의 거부권·제공 선택·불이익 문구가 있습니다. 동의 대상과 구분되지 않아 동의 기반 처리로 오인될 수 있습니다(법 제22조제3항 취지, 검수 기준). 안내문으로 제공한다 |
| web_refund_account_collect_01.png | 1 | A1-02 | 미흡 | 필수 고지사항을 화면에서 찾지 못했습니다: 법적 근거 |
| web_refund_account_collect_01.png | 1 | CMN-01-02 | 미흡 | 안내문에 동의 거부권·제공 선택·불이익 문구가 있습니다. 동의 대상과 구분되지 않아 동의 기반 처리로 오인될 수 있습니다(법 제22조제3항 취지, 검수 기준). 안내문으로 제공한다 |
| web_refund_account_thirdparty_01.png | 1 | B2-02 | 확인필요 | 제공받는 자의 연락처가 표시되지 않았습니다(표준 개인정보 보호지침 제7조제3항: "그 성명(법인 또는 단체인 경우에는 그 명칭)과 연락처를 함께 알려야 한다". 통합 안내서는 '바 |
| web_shinhan_exchange_01.png | 1 | B2-02 | 확인필요 | 제공받는 자의 연락처가 표시되지 않았습니다(표준 개인정보 보호지침 제7조제3항: "그 성명(법인 또는 단체인 경우에는 그 명칭)과 연락처를 함께 알려야 한다". 통합 안내서는 '바 |
| web_singapore_partner_collect_01.png | 1 | A1-02 | 미흡 | 필수 고지사항을 화면에서 찾지 못했습니다: 법적 근거 |
| web_singapore_partner_collect_01.png | 1 | CMN-01-02 | 미흡 | 안내문에 동의 거부권·제공 선택·불이익 문구가 있습니다. 동의 대상과 구분되지 않아 동의 기반 처리로 오인될 수 있습니다(법 제22조제3항 취지, 검수 기준). 안내문으로 제공한다 |
| web_uplus_partner_thirdparty_01.png | 1 | B2-02 | 확인필요 | 제공받는 자의 연락처가 표시되지 않았습니다(표준 개인정보 보호지침 제7조제3항: "그 성명(법인 또는 단체인 경우에는 그 명칭)과 연락처를 함께 알려야 한다". 통합 안내서는 '바 |
| web_vendor_worker_thirdparty_01.png | 1 | B2-01 | 미흡 | 제3자 제공 동의의 보유기간이 '제공받는 자의 보유·이용 기간'으로 표시되어 있지 않습니다(법 제17조제2항제4호). |
| web_vendor_worker_thirdparty_01.png | 1 | B2-02 | 확인필요 | 제공받는 자의 연락처가 표시되지 않았습니다(표준 개인정보 보호지침 제7조제3항: "그 성명(법인 또는 단체인 경우에는 그 명칭)과 연락처를 함께 알려야 한다". 통합 안내서는 '바 |
| web_vendor_worker_thirdparty_01.png | 1 | CMN-01-01 | 미흡 | 제공 목적이 법령상 의무(자료제출 요구 등)의 이행입니다. 법령에 근거한 제공은 동의 대상이 아니므로 동의를 받지 말고 안내문 형태로 제공해야 합니다. 문서 제목을 '동의'가 아닌 |
