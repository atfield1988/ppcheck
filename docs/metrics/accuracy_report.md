# 정확도 지표 보고서 (R1)

판정 목록 안의 (캡처, 블록, 규칙) 쌍만 센다. 기대 판정은 검수 책임자가 정한 값이다. 도구 판정에 맞춰 고치지 않는다.

## 버전

- rule_version: 1.3.5
- pattern_version: 1.0.143
- threshold_version: 1.0.21
- ocr_model_version: rapidocr-3.10.0/onnxruntime-1.32.0/PP-OCRv5-korean-mobile/9d6cb6329b34
- mapping_version: 1.8.0
- onnxruntime: 1.32.0
- OCR 저신뢰 임계값(thresholds.yaml): 0.55

## 입력

- judgments.yaml SHA-256: 104e1d816dc7d218bd002335be814879a9a2a23b69c7f251e81fe6fa4d6a03af

| 캡처 | split | 구분 | device | control | layout | capture_state | 이미지 SHA-256 | result_hash | 재분석 동일 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| general_consent.png | dev | 개발용 | web | none | modal | unknown | 0a5e3c99a8835a4b42a1147a0e99ae0428f021bc3f69361056ce803a7399cc4d | f0803d46c74a70c9fee4723abc06266cdb239c0b8adfd83e66338f82dd6c3e64 | 예 |
| list_screen.png | dev | 개발용 | web | checkbox | list | unknown | f73ad00dd5cb252870eb2e9919e4d5abcd33417d9788fd65159cffa38e3d1e41 | c9a20a11d5f87d293f96fa4a2b6c24d3a1673689495321f8b16d338c8923f185 | 예 |
| mobile_beauty_trial_apply_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 47a824244b19397b03e836382b6be24245726bb7c58297e4a209562ad9931c39 | 1405c8a6b3cb3b1f359d7da239dbf55cc4ee5d67bf0b1ee50367bdd67d7acfdf | 예 |
| mobile_beauty_trial_brand_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 58b8643dd57efeb68e396a912a6778ac1d8c899a7a7bdc5951070b7d5a0c5ad9 | 28691871be08703589f67a5e25afd16d026c835c5cf07fd8ed9697ea42a432a5 | 예 |
| mobile_beauty_trial_marketing_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | bd30b0560092bbefbe2add23d343b0a798339d4d0dcb6e42aa9a6611384c0c6f | 83d3845c580eb55a35ab66245dec085d155337d4355182ffc101ee3fef8609bf | 예 |
| mobile_chanel_membership | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | ['unknown', 'unknown'] | 4e5521fb0d722e7aa86f084b6c39a30845358db475c25a6e4a3e17142a317fc6/5cfed5c23cb419e3c7eab28e3e971ba8ca800f8eb2d175c36c2275fdf5b2cbf7 | 7767f13bc06ee7b54cad7f70b3f823871172534b58c5420f1af3062464bab168 | 예 |
| mobile_employee_spouse_01.png | dev | 개발용 | mobile | none | modal | unknown | 42398f959620dcd3926f527cc8d3ba491fb60b4a5d687d6163f249f5fa641a8a | 6461e8ae0f04b4261c116aa6f2b0a535c6df76406a79a80c8aa3b61b63097788 | 예 |
| mobile_kakao_marketing_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | page | unknown | 7c150faecf1c16ef95bf00bf81874bc4aa2eadb76390bd248b0589a4d9f8bb7f | 1adc841eed76572af27049e1e6c65532ef6549c6ff7a9017e42a364cb79a1cf9 | 예 |
| mobile_kakao_signup | dev | 개발용 | mobile | none | page | ['unknown', 'unknown'] | 4ebd2f2cc148e06619dd117c7cc04b73de680e8fb9325162d17b1c0ac8b1280d/f7761e0b9315ac4645380985393852a062f5806cd4bc1fba1f316dc9a9c9ab95 | c3bed9280e1fb9341ae623c138d61c8baf17e875a662db9874f067fef8aa9925 | 예 |
| mobile_offlineqr_marketing_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | a7823508192398a66c2f8f73a3f2830b291a4f0eda531222a2ee71e38b1a8b2f | f50c67ab0e71390082223d3046855dd68fab9fafa2ed2d20b5c77a7dd56192d2 | 예 |
| mobile_posqr_signup_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | checkbox | list | unknown | fe44d87ec8a4351fecc1d62ae85332512f9eafc2fb2002bba07ff2f6d39d0abc | 1e0d6bf26e1027df8ba0791659c8f2936125aa0ed0511407c62a40794ad84f76 | 예 |
| mobile_profile_beauty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 78366fc31862ea8458e6325cdd95c4b785a2c817d8580fd4855ed0b87b6b3e69 | 2f23ea46113fe47eaadd447df6c08d85ee92286e923b944bba1989946975ec8e | 예 |
| mobile_profile_fashion_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | d805266634ce1e5aa2c14fc7952771c342657600332de8dc06f7b821657ec276 | 7ba3e699d0956da985ae68d8519bbd1a2855cf47bea5b73c428df4ba3c6d088f | 예 |
| mobile_profile_fashion_list_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 5945c1bbe592fa6ff177e5257cb3a3a88f66eeac9dbb967909c9414179c719ce | cdb7b76221fc577afacb922a6afe687ba8b17730beceb0f58a4c749513a89e35 | 예 |
| mobile_sgi_insurance_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | a14e963b0169e97a7da02bb0f6332d3cecd5b5b89973beb4fa20760a91dbc351 | 571f55c255500c12fa841203f0afde79008a63d55ed04c7446498902f41b9085 | 예 |
| mobile_smilepay_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 505a68e6ded29b720b7063c92c171b7f5c737fa3a52ef0b8ffbc1b34017974a8 | b3ccd4abf9ecaab6660f145dab5484dab71b16b939a7d955d7761fd742afaa9a | 예 |
| mobile_special_order_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | checkbox | modal | unknown | 6dba52410db3cca345d4c2da3bcc7c228609ba949321a2862c065293be613938 | e34857aab5eb654354ff22bea851efc19c79acfd72b2641cf474d99dd97a2567 | 예 |
| mobile_voc_event_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 1201213faa37eaf13f7b819a3fb8ae9ac6bb3e656d274222359465fd357bab36 | 20558e03702513eaa11fcf260755d93d88830583142e3831f1e0bec5e1c1c7bc | 예 |
| mobile_voc_receipt_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 78c7955709ccc6a84f621e0ae10dc252ea5dead4a9b3569aea1ed9f4156f5c29 | deb34d1037f14b3b1f88dfc50a9a29cb41c0f5085aa8f5578141ed6174fc16c2 | 예 |
| notice_modal_table.png | dev | 개발용 | web | none | modal | unknown | 65326834f7a300b4de5b7a8a4ada4b0ec9935ca887a3e11f3adeb657a0a28850 | 65592b37259f6b745614ff0aebcee9535a5140f7b4abf24fe69baced5e2b8f58 | 예 |
| paper_form.png | dev | 개발용 | paper | checkbox | page | unknown | 06b9dbf6bcc2ae310b351da833a21fa4ae3eca5a9468eceb8e7e852a064b0263 | bd4bfa06b7458e5caacb800067451cc090b2e30b56f2da4ad7e658cc60b4973c | 예 |
| paper_guide2025_consent_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | paper | none | page | unknown | cb4e4aa4d8b3f619e212836c8942ac4a207a16cc174fcb1c1a613d9e5379e530 | a20172d07ebd297f3513cb53560cb83315f2f7f93cf6df972b9e5ed2a7f0716c | 예 |
| paper_guide2025_notice_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | paper | none | page | unknown | 4eb5d08e9e7a8efffc510041d6f7e4ac69c0d35d62d36dc881e6d6224030e15e | 65d48849184796455f5574732f859eb6fef9cdee10be8422edc35d54323e76ac | 예 |
| unique_id_consent.png | dev | 개발용 | web | none | modal | unknown | 982cdc25d97fac4262c1cacd3955807854e0587cc6cf8a645c9a00166294b374 | 39efc245968bcf3f9600348dbb76a1a771838d33890b21e33ac025141f800fe5 | 예 |
| user_signup_form.png | dev | 개발용 | web | checkbox | page | unknown | 3cfa4fbbb012fc152e7566799cfa61f93c29f86b985b0b66272a3404379bf6dc | 0be36f8061449503e57dbcce79832016b307589281337fabec3a347f428ab91d | 예 |
| web_aladin_table_required.png | dev | 개발용 | web | none | page | unknown | 16421d825f392c3a978cb8f55744112600c3050ad17041ab9fc8fe4953db286c | fc6ff7d34f2adaa2e8d1b560a45842c544c1dddc94e801e4b476fda3f3252eb0 | 예 |
| web_beautypoint_partner_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | f1dc404a56f4192975c4211f12c037076a8781fef721d9291b62d39bac29f1bd | 5d22c7461d323d48fc1fec56a145c117c6c4bbf8be6e322f784792c8cc69bf70 | 예 |
| web_cathay_partner_01.png | dev | 개발용 | web | none | modal | unknown | 110d589c080fa152ed6eb5473712687eb22fda21a76efb46560ed46e65b55ab8 | 13fd576d31ee4cb7c076457e4f06d33f58f7f40fea7dcd819b63dcac25fab4a1 | 예 |
| web_cjone_partner_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | c199b37382e284ee9f55b97dde78883a418bf031d7275af5dfbeb691cf9e027e | 5d14989ee7e9fd588ff1dfdc2b7284c10a2e69d46b789c288237bc809994cecf | 예 |
| web_hotline_report_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | 65060e414a6a91b860ab1968cbf6f7099812640b6139f36e6c24c25e5cff094b | 657c24fd4f4c09059bd9b7c946d9966bc67a4902bce641a99720faf09dd2f9e6 | 예 |
| web_inquiry_notice_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | d9f0d5b3719fbdaa2582895466c7bcc2dfcb5dbaaa4fc69cf4eaaf55cf909348 | 355ab3ff1f2fe2a2194b879cd04aeb195fb90e5d9d8fa7ed6e8603f6bdbf2b0f | 예 |
| web_inquiry_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | 6d4aa82c08da3e81fa8894d528c4a8d1c0dcffd9c2b155b52c526656c8bee124 | 7daf3b067fa24636dd3634a638cadc7dc64a94cfbed0f45f92d732b9f0da9c02 | 예 |
| web_josun_member_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | page | unknown | 6a9f784102bb6011a5c30faeb847eaf6db88b81218efc4e62c2acec75e7264a7 | e0b82907fde3936440d4369e5b32071b57a509b2bb1366b83072c0d9b592a312 | 예 |
| web_kt_partner_collect_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | 0b0650023040eee833263ef23d4784fe91eea19d23e354a79e1f6493a030a250 | d0ad84a6b2f302e546dce231f6bb822a6bcbfa38a5aaa702edf1228e7cb9a0a0 | 예 |
| web_passport_info_01.png | dev | 개발용 | web | none | modal | unknown | d746d2353533d964654179b104bd7824eaae87d9bc533222ab43bd9192d4a28c | 18793cb8c129cf1e3655b5f08e89f722f1cc585dad2dc01e7c401cf3d134c7ac | 예 |
| web_profile_beauty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | page | unknown | 37913713254f028ba24b8804321b50cf1e57ad047cc3cea801858c70084094e7 | 4314d7b099fb06590dac1cc61abd7797fb093c4526c0a39d6f94281d0cbe423a | 예 |
| web_refund_account_collect_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | d8e2c846f97cc3bd657871869c254849f26e92311b8d722fd55be434e1ef4890 | f1f9d30c0e9b7f44ccf3cae9d69e8ceefffee7a9a81a44fc753ce7e39eb1fffa | 예 |
| web_refund_account_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | page | unknown | ece729a3d35d0ffc572e5e06ae12eb9e770266320af4f3bb3f93167a61ee8588 | 2458dbd76517e214c6d756c3a60973259f6ba77ea923097ade10e5524b30cc92 | 예 |
| web_restock_alert_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | modal | unknown | 776d2dbb98d417e6ed8d9b741acd2acfe377298cc6ee7c092b05b978f8293881 | 482d8b701172c763172d6d33e4a9b8afd35d4fe24c37a31deece16fe7ce2716e | 예 |
| web_shinhan_exchange_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | page | unknown | 60e431c6605e58e13eaf583cbbaa53058e966fb6e3ac2f1bffd3eb6d3ea91d7f | a57038c258ec58a6df2bc0bd4eb85a1ded8006978f9b5338bc6a3b3c7d6293a9 | 예 |
| web_singapore_partner_collect_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | 995d953b1482a9357fdc663c5d8976e677607be82997d1e54f8f7c5ce7a82056 | 8889ecad54d32fa687891693ba0d655f5d642a1e22c3c7be33af9fbad401055d | 예 |
| web_ssgpoint_signup_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | radio | page | unknown | 7a96b9b917cbeafba84eaa5709bff8ae0866d5212f2aa735f62c3c30cf00e25f | 191fbe5f80d0e5b0bc7624084fb6b5d9be51974440780cbca8225e63534ae2d3 | 예 |
| web_uplus_partner_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | 07a6f114212d40e698364cffffaf058ac312ddd02775ce87dd4075390a09e87d | 37114aae4f68995939289c905b8d4b7a0e5cbac5a55d42c2596d5341b7656ea6 | 예 |
| web_vendor_signup_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | d1fcc6eaad749e26cd5f73379bb12a07cabb62e59a251a8b0ba6073f14f1c743 | 5c38551e7e79dc0aa9d509daead57747dcce5f69be6366541bb19d15774fdd97 | 예 |
| web_vendor_worker_collect_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | 7f7da05bb5bf142019d0758d4a7b0494d3b723c456c802f0e8336690acc3d1dc | 178eb49f41d282c8aa1d6d050b232ad4b5fab676046719196bac4d456742eabf | 예 |
| web_vendor_worker_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | 68582e68db4eee8494556f4a62a3268e6c8e8e6bddf929788a201d2424849011 | 83a5c792d850ad3113c76c5e05a6780313e0f270232f164af6d2bfbaeefcf596 | 예 |
| web_wedding_member_01.png | dev | 개발용 | web | checkbox | page | unknown | ff42bf425a21ce3105107c197cbcf638696678842f23131b7d6c8471bc47b445 | 1d51ebaae3fe9344dbca4342f3395810b878311376d5c845b3824e41acefb532 | 예 |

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
- 평가용 세트 4 채점 방식 보정(2026-12-14, 한 블록에 대응한 중복 행 1회 — scripts/score_eval4.py): 첫 측정 엄격 62/96(0.6458) · 실질 66/96(0.6875) · 잘못된 위반 3 — `docs/metrics/history.md`
- 평가용 세트 5(추가 동의문2 20장, 2026-12-19, 동결 태그 eval-freeze-2026-12b — 2차 측정, 미사용 평가용): 엄격 102/150(0.6800) · 실질 109/150(0.7267) · 잘못된 위반 2 · 블록 분할 이상 13/32블록 — `docs/metrics/eval5/measurement.md`
- 평가용 세트 5 정답 보정(2026-12-19 결정 — s5_11 블록 1 분할 이상 제외, scripts/score_eval5.py --adjudicated): 첫 측정 엄격 102/150 · 실질 109/150 · 잘못된 위반 2 · 블록 분할 이상 12/32블록(보정 전 13) — `docs/metrics/eval5/measurement.md`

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
| 미흡 | 18 |
| 확인필요 | 38 |
| 적합 | 60 |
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
| mobile_smilepay_thirdparty_01.png | 1 | CMN-05-01 | 확인필요 | 제3자 제공 동의 상세 화면에 동의 수단(체크박스 등)이 없고 화면을 닫는 버튼('확인'·닫기)만 있습니다. 동의 수단이 앞 화면(목록·가입 화면)에 있을 수 있어 이 화면만으로는 |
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
| web_josun_member_01.png | 5 | C1-01 | 확인필요 | 필수 고지사항을 화면에서 찾지 못했습니다: 수집·이용 목적, 개인정보 항목, 보유 및 이용 기간. 빠진 사항을 함께 적을 것을 권고합니다. 상세 내용이 별도 화면('>'·'보기') |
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
