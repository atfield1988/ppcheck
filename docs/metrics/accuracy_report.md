# 정확도 지표 보고서 (R1)

판정 목록 안의 (캡처, 블록, 규칙) 쌍만 센다. 기대 판정은 검수 책임자가 정한 값이다. 도구 판정에 맞춰 고치지 않는다.

## 버전

- rule_version: 1.2.0
- pattern_version: 1.0.24
- threshold_version: 1.0.8
- ocr_model_version: rapidocr-3.10.0/onnxruntime-1.32.0/PP-OCRv5-korean-mobile/9d6cb6329b34
- mapping_version: 1.4.0
- onnxruntime: 1.32.0
- OCR 저신뢰 임계값(thresholds.yaml): 0.55

## 입력

- judgments.yaml SHA-256: 0f540b297e644437844b977ba367cca8e97fb307482433d48343af6b2c3133dc

| 캡처 | split | 구분 | device | control | layout | capture_state | 이미지 SHA-256 | result_hash | 재분석 동일 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| general_consent.png | dev | 개발용 | web | none | modal | unknown | 0a5e3c99a8835a4b42a1147a0e99ae0428f021bc3f69361056ce803a7399cc4d | eb323a82d0fc0ba412fc698b20b43801443d42c947a3c59da8f59a19dd0c7de7 | 예 |
| list_screen.png | dev | 개발용 | web | checkbox | list | unknown | f73ad00dd5cb252870eb2e9919e4d5abcd33417d9788fd65159cffa38e3d1e41 | 32d695c21898d038e8f372552f0ba609b2590bbf5c3bc1c1172694af8e4b6f82 | 예 |
| mobile_beauty_trial_apply_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 47a824244b19397b03e836382b6be24245726bb7c58297e4a209562ad9931c39 | 284b88847d4cdc322cf5dd99443da715682daa96d6388d072ba33a54a1b4acac | 예 |
| mobile_beauty_trial_brand_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 58b8643dd57efeb68e396a912a6778ac1d8c899a7a7bdc5951070b7d5a0c5ad9 | f4bd15f1e6f1194aa0bab79fc4af2a3c701a3c602e6cdcabaf1e03b11f458c88 | 예 |
| mobile_beauty_trial_marketing_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | bd30b0560092bbefbe2add23d343b0a798339d4d0dcb6e42aa9a6611384c0c6f | 4c110fda595fa5e00593a34e2137c5a6086b2244390fd321e45e30fb7df588e4 | 예 |
| mobile_kakao_marketing_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | page | unknown | 7c150faecf1c16ef95bf00bf81874bc4aa2eadb76390bd248b0589a4d9f8bb7f | 9756f4e5c2fdff0f6a7e238ed54703ff0c4213aea1c1e2e8e2117859180bf059 | 예 |
| mobile_offlineqr_marketing_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | a7823508192398a66c2f8f73a3f2830b291a4f0eda531222a2ee71e38b1a8b2f | 0a73016d0218c7dc4ff7649899ff777dbe77f87a0fd3b3cc7e6be5c87070531c | 예 |
| mobile_posqr_signup_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | checkbox | list | unknown | fe44d87ec8a4351fecc1d62ae85332512f9eafc2fb2002bba07ff2f6d39d0abc | fe5e0249feda9f4a16d2262389d13c02cbe5bb71450608a38330c806a00a7805 | 예 |
| mobile_profile_beauty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 78366fc31862ea8458e6325cdd95c4b785a2c817d8580fd4855ed0b87b6b3e69 | 6481c4bcf9a04977dccd71d300c39c2679696abe6c82081d2ae59059cf09d472 | 예 |
| mobile_profile_fashion_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | d805266634ce1e5aa2c14fc7952771c342657600332de8dc06f7b821657ec276 | 5369061e93769bdf5324b591ced297c9039565168aa0d00bd5c9afb4b702d43d | 예 |
| mobile_profile_fashion_list_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 5945c1bbe592fa6ff177e5257cb3a3a88f66eeac9dbb967909c9414179c719ce | b0bd36a00bf33e176e67d562cd5194733910225793aa518a5f1d844f8a16726f | 예 |
| mobile_sgi_insurance_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | a14e963b0169e97a7da02bb0f6332d3cecd5b5b89973beb4fa20760a91dbc351 | efe3adbff8c220d87742bfabd9cd2994927704474c95cbb4bde2cdd74488087c | 예 |
| mobile_smilepay_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 505a68e6ded29b720b7063c92c171b7f5c737fa3a52ef0b8ffbc1b34017974a8 | 86038cadaeec584ffc421b18cd690215f5af691e6e23f6d18b2cb9367a9c5f74 | 예 |
| mobile_special_order_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | checkbox | modal | unknown | 6dba52410db3cca345d4c2da3bcc7c228609ba949321a2862c065293be613938 | 47315ac3fbc9cf1c358cd58da64e5a9554a44161559732f19256b2dcec5b2919 | 예 |
| mobile_voc_event_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 1201213faa37eaf13f7b819a3fb8ae9ac6bb3e656d274222359465fd357bab36 | fa86ce7168e5bc0f7e7dd1cae36cd0f36dae294a1c3cef375e428307545bb1b3 | 예 |
| mobile_voc_receipt_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | mobile | none | modal | unknown | 78c7955709ccc6a84f621e0ae10dc252ea5dead4a9b3569aea1ed9f4156f5c29 | b6c1b728beb76f99cb1bad84a2265d3f1d5e91bbdce3df4794281ad48db69dce | 예 |
| notice_modal_table.png | dev | 개발용 | web | none | modal | unknown | 65326834f7a300b4de5b7a8a4ada4b0ec9935ca887a3e11f3adeb657a0a28850 | fadf9f9bd86d6df0e718475c5d29fa77546d73a31532e2089ae3786a0044e96e | 예 |
| paper_form.png | dev | 개발용 | paper | checkbox | page | unknown | 06b9dbf6bcc2ae310b351da833a21fa4ae3eca5a9468eceb8e7e852a064b0263 | 40682df9d18088779ca433e0d9d53d4c13c827a358e88cd87e83ec28c36645df | 예 |
| paper_guide2025_consent_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | paper | none | page | unknown | cb4e4aa4d8b3f619e212836c8942ac4a207a16cc174fcb1c1a613d9e5379e530 | a06dd22932aeae8db334e95691e6b768bc31d0b4ac76d65b92027bfc5115a4c6 | 예 |
| paper_guide2025_notice_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | paper | none | page | unknown | 4eb5d08e9e7a8efffc510041d6f7e4ac69c0d35d62d36dc881e6d6224030e15e | e57495341c9e08757106d1fca97d5ca8e95bd5af27f0ba8569b22bdcafa05015 | 예 |
| unique_id_consent.png | dev | 개발용 | web | none | modal | unknown | 982cdc25d97fac4262c1cacd3955807854e0587cc6cf8a645c9a00166294b374 | 70e7ebc851866177baab2e676cde8132e208d5587d5124277c28a4c965d7ec59 | 예 |
| user_signup_form.png | dev | 개발용 | web | checkbox | page | unknown | 3cfa4fbbb012fc152e7566799cfa61f93c29f86b985b0b66272a3404379bf6dc | f3d6b7ccb4902c94276d60c2171b16adfa85925b0dccaac83b522e93ec93db06 | 예 |
| web_aladin_table_required.png | dev | 개발용 | web | none | page | unknown | 16421d825f392c3a978cb8f55744112600c3050ad17041ab9fc8fe4953db286c | 770adc2e6c1147e24e9bd01436b9da4410c0134465f83c52985e9f5b4bba81e6 | 예 |
| web_beautypoint_partner_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | f1dc404a56f4192975c4211f12c037076a8781fef721d9291b62d39bac29f1bd | 3ce7d4007a40977c41b42c6a1b120c29bacb502844d9ae7643a7cc8198ed8e58 | 예 |
| web_cjone_partner_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | c199b37382e284ee9f55b97dde78883a418bf031d7275af5dfbeb691cf9e027e | 9bce4a125c16a254be9341671fad9497c274c32917e579f9fbba000e1472b4e8 | 예 |
| web_hotline_report_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | 65060e414a6a91b860ab1968cbf6f7099812640b6139f36e6c24c25e5cff094b | 35c82d441feec168e76fe9d7a6cd9524878503e4c98eb292e12a487d456a69b5 | 예 |
| web_inquiry_notice_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | d9f0d5b3719fbdaa2582895466c7bcc2dfcb5dbaaa4fc69cf4eaaf55cf909348 | b1cbe0cf9748ed4c8edea9a89dab62185bd8b92c3bebd768ddfdbbfa342d0d50 | 예 |
| web_inquiry_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | 6d4aa82c08da3e81fa8894d528c4a8d1c0dcffd9c2b155b52c526656c8bee124 | 84616c5f13646e0699c740825991e90baf057341c1efb5dad2e869f13029053c | 예 |
| web_josun_member_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | page | unknown | 6a9f784102bb6011a5c30faeb847eaf6db88b81218efc4e62c2acec75e7264a7 | d86a918523d1943b590b9dbba75d8ff0882c0ebfd0cec1a01a5ceabff844ce5f | 예 |
| web_kt_partner_collect_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | 0b0650023040eee833263ef23d4784fe91eea19d23e354a79e1f6493a030a250 | 862f0f8b4f98e5b09dba51f365cf57b9e6eec4a306cf6c7d9d0421daace4bf15 | 예 |
| web_profile_beauty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | page | unknown | 37913713254f028ba24b8804321b50cf1e57ad047cc3cea801858c70084094e7 | cba386f16924de693b928f04f86cf429e9b445b95e78137748d353c841afb140 | 예 |
| web_refund_account_collect_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | d8e2c846f97cc3bd657871869c254849f26e92311b8d722fd55be434e1ef4890 | 2e9ceda4727c17e8e08bb3c2dcef9972ab9164375824a33580c5629eae2b8788 | 예 |
| web_refund_account_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | page | unknown | ece729a3d35d0ffc572e5e06ae12eb9e770266320af4f3bb3f93167a61ee8588 | 41cc91d06bd5e416c2e867fa529d7d78b8e66fb3278f59ac04fd9b5c9a598337 | 예 |
| web_restock_alert_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | modal | unknown | 776d2dbb98d417e6ed8d9b741acd2acfe377298cc6ee7c092b05b978f8293881 | 2981d91c0217d8e362acb7beb13cf380ed8f33d286ffae1af9f22ad941433ab6 | 예 |
| web_shinhan_exchange_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | checkbox | page | unknown | 60e431c6605e58e13eaf583cbbaa53058e966fb6e3ac2f1bffd3eb6d3ea91d7f | 4bfe40abac2f732c69d8c4721b2dc2187fa0ba781e83f85fe440949ab482e2be | 예 |
| web_singapore_partner_collect_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | 995d953b1482a9357fdc663c5d8976e677607be82997d1e54f8f7c5ce7a82056 | c8434254f26bc50f99a04d891dc7ec858dd426432b8e6149da6b5132ebe4c620 | 예 |
| web_ssgpoint_signup_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | radio | page | unknown | 7a96b9b917cbeafba84eaa5709bff8ae0866d5212f2aa735f62c3c30cf00e25f | 5f9106d8daf2e64f4993d64225a465d575d2f33c929efc032e4dab152a694da6 | 예 |
| web_uplus_partner_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | modal | unknown | 07a6f114212d40e698364cffffaf058ac312ddd02775ce87dd4075390a09e87d | a127dbf7d3b96cc1c7319d6cb259c77c2d644f6221365d1a5408ddcc6f441a57 | 예 |
| web_vendor_signup_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | d1fcc6eaad749e26cd5f73379bb12a07cabb62e59a251a8b0ba6073f14f1c743 | 2682e9710f3938d4626249272e7ee75c7fef9cdde095910a3773ac3caad95aed | 예 |
| web_vendor_worker_collect_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | 7f7da05bb5bf142019d0758d4a7b0494d3b723c456c802f0e8336690acc3d1dc | 1a590dcb13cbf776fd568cf170b7628f236e9cfb9b82f5bd847b69ab59ba307f | 예 |
| web_vendor_worker_thirdparty_01.png | holdout | 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | web | none | page | unknown | 68582e68db4eee8494556f4a62a3268e6c8e8e6bddf929788a201d2424849011 | 9e63bea22f059d23cf9523e3237122c7166ae299cf95e45c4025cf448e2e7c39 | 예 |

결정론 확인: 같은 캡처를 두 번 분석해 result_hash가 같은 것 41/41장.

## 전체

| 구분 | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 전체 | 436 | 275 | 27 | 0 | 0 | 4 | 46 | 84 | 0 | 0.1927 |  |

- 잘못된 위반(오탐 중 도구 위반 + 과대 판정 + 확인필요→위반): 0건
- 보류율(보류/판정 수): 0.1927
- 일치율: 0.6307

### 판정 상태 분포

| 상태 | 검수 판정 | 도구 판정 |
| --- | ---: | ---: |
| 위반 | 4 | 4 |
| 미흡 | 76 | 90 |
| 확인필요 | 30 | 103 |
| 적합 | 191 | 191 |
| 해당없음 | 135 | 48 |

## 재검토 전·후

재검토 전은 처음 블라인드 판정(judgments.yaml 의 `blind_status`), 재검토 후는 첫 측정 뒤 검수자가 바꾼 판정(`adjudicated: true`)을 기대값으로 센 것이다.

재검토한 판정: 52건

| 구분 | 재검토 전 일치 | 재검토 전 잘못된 위반 | 재검토 전 일치율 | 재검토 후 일치 | 재검토 후 잘못된 위반 | 재검토 후 일치율 | 판정 수 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 개발용 | 33 | 0 | 1.0000 | 33 | 0 | 1.0000 | 33 |
| 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 194 | 0 | 0.4814 | 242 | 0 | 0.6005 | 403 |

| 캡처 | 블록 | 규칙 | 재검토 전 | 재검토 후 | 도구 |
| --- | ---: | --- | --- | --- | --- |
| mobile_beauty_trial_apply_01.png | 1 | A1-02 | 적합 | 미흡 | 확인필요 |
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
| mobile_smilepay_thirdparty_01.png | 1 | A1-02 | 적합 | 해당없음 | 해당없음 |
| mobile_special_order_01.png | 1 | CMN-02-02 | 적합 | 해당없음 | 해당없음 |
| mobile_special_order_01.png | 1 | CMN-04-01 | 적합 | 해당없음 | 해당없음 |
| mobile_voc_event_01.png | 1 | CMN-02-02 | 적합 | 해당없음 | 해당없음 |
| mobile_voc_event_01.png | 1 | CMN-04-01 | 적합 | 해당없음 | 해당없음 |
| web_hotline_report_01.png | 1 | CMN-03-01 | 적합 | 미흡 | 미흡 |
| web_inquiry_thirdparty_01.png | 1 | CMN-02-02 | 적합 | 미흡 | 미흡 |
| web_inquiry_thirdparty_01.png | 1 | CMN-03-01 | 적합 | 미흡 | 미흡 |
| web_josun_member_01.png | 5 | C5-01 | 적합 | 미흡 | 미흡 |
| web_ssgpoint_signup_01.png | 1 | A1-02 | 적합 | 확인필요 | 확인필요 |

## split별

평가용은 도구 오류 원인 분석·재검토·수정에 쓰였는지에 따라 둘로 나눈다(judgments.yaml 의 `analysed`). 쓰인 것은 회귀 세트이고 일반화 점수가 아니다. 미사용이 0건이면 0으로 둔다.

| split | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 개발용 | 33 | 33 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 튜닝에 쓴 데이터라 정확도를 뜻하지 않음 |
| 회귀 세트(원인 분석·재검토·수정에 사용된 평가용) | 403 | 242 | 27 | 0 | 0 | 4 | 46 | 84 | 0 | 0.2084 |  |
| 평가용(미사용) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |

## device별

| device | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| mobile | 162 | 121 | 4 | 0 | 0 | 3 | 5 | 29 | 0 | 0.1790 |  |
| paper | 24 | 24 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web | 250 | 130 | 23 | 0 | 0 | 1 | 41 | 55 | 0 | 0.2200 |  |

## control별

| control | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| checkbox | 135 | 98 | 0 | 0 | 0 | 0 | 16 | 21 | 0 | 0.1556 |  |
| none | 278 | 158 | 27 | 0 | 0 | 4 | 30 | 59 | 0 | 0.2122 |  |
| radio | 23 | 19 | 0 | 0 | 0 | 0 | 0 | 4 | 0 | 0.1739 |  |

## layout별

| layout | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| list | 46 | 34 | 0 | 0 | 0 | 0 | 2 | 10 | 0 | 0.2174 |  |
| modal | 193 | 124 | 12 | 0 | 0 | 4 | 14 | 39 | 0 | 0.2021 |  |
| page | 197 | 117 | 15 | 0 | 0 | 0 | 30 | 35 | 0 | 0.1777 |  |

## 규칙별

| 규칙 | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| A1-02 | 10 | 7 | 2 | 0 | 0 | 0 | 0 | 1 | 0 | 0.1000 |  |
| A2-02 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| A3-02 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| A7-02 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 1.0000 | 표본 부족 |
| A8-01 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0000 | 표본 부족 |
| A8-02 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0000 | 표본 부족 |
| B1-01 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| B1-02 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 1.0000 | 표본 부족 |
| B2-01 | 12 | 10 | 1 | 0 | 0 | 0 | 0 | 1 | 0 | 0.0833 |  |
| C1-01 | 3 | 2 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.3333 | 표본 부족 |
| C3-01 | 4 | 3 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| C3-02 | 4 | 2 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0.0000 |  |
| C5-01 | 10 | 8 | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 0.1000 |  |
| C5-02 | 12 | 11 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0000 |  |
| C5-03 | 10 | 8 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0.0000 |  |
| C5-04 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| C5-08 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| CMN-01-01 | 28 | 15 | 0 | 0 | 0 | 0 | 0 | 13 | 0 | 0.4643 |  |
| CMN-01-02 | 5 | 2 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| CMN-02-02 | 33 | 13 | 7 | 0 | 0 | 0 | 0 | 13 | 0 | 0.3939 |  |
| CMN-03-01 | 68 | 51 | 4 | 0 | 0 | 2 | 10 | 1 | 0 | 0.0147 |  |
| CMN-03-02 | 60 | 46 | 0 | 0 | 0 | 0 | 14 | 0 | 0 | 0.0000 |  |
| CMN-04-01 | 51 | 27 | 8 | 0 | 0 | 1 | 1 | 14 | 0 | 0.2745 |  |
| CMN-05-01 | 49 | 13 | 0 | 0 | 0 | 1 | 3 | 32 | 0 | 0.6531 |  |
| CMN-05-02 | 16 | 11 | 0 | 0 | 0 | 0 | 0 | 5 | 0 | 0.3125 |  |
| CMN-05-03 | 51 | 41 | 0 | 0 | 0 | 0 | 10 | 0 | 0 | 0.0000 |  |

## 캡처별

| 캡처 | 판정 수 | 일치 | 오탐 | 과대 | 확인필요→위반 | 미탐 | 기타 불일치 | 보류 | 잘못된 위반 | 보류율 | 비고 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| general_consent.png | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| list_screen.png | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| mobile_beauty_trial_apply_01.png | 13 | 12 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.0769 |  |
| mobile_beauty_trial_brand_01.png | 7 | 4 | 2 | 0 | 0 | 0 | 0 | 1 | 0 | 0.1429 |  |
| mobile_beauty_trial_marketing_01.png | 8 | 7 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.1250 |  |
| mobile_kakao_marketing_01.png | 19 | 16 | 0 | 0 | 0 | 0 | 1 | 2 | 0 | 0.1053 |  |
| mobile_offlineqr_marketing_01.png | 21 | 17 | 0 | 0 | 0 | 0 | 2 | 2 | 0 | 0.0952 |  |
| mobile_posqr_signup_01.png | 42 | 30 | 0 | 0 | 0 | 0 | 2 | 10 | 0 | 0.2381 |  |
| mobile_profile_beauty_01.png | 7 | 5 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 0.2857 |  |
| mobile_profile_fashion_01.png | 6 | 2 | 0 | 0 | 0 | 2 | 0 | 2 | 0 | 0.3333 |  |
| mobile_profile_fashion_list_01.png | 7 | 4 | 0 | 0 | 0 | 0 | 0 | 3 | 0 | 0.4286 |  |
| mobile_sgi_insurance_01.png | 7 | 5 | 0 | 0 | 0 | 1 | 0 | 1 | 0 | 0.1429 |  |
| mobile_smilepay_thirdparty_01.png | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| mobile_special_order_01.png | 8 | 7 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.1250 |  |
| mobile_voc_event_01.png | 7 | 6 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.1429 |  |
| mobile_voc_receipt_01.png | 7 | 3 | 2 | 0 | 0 | 0 | 0 | 2 | 0 | 0.2857 |  |
| notice_modal_table.png | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| paper_form.png | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| paper_guide2025_consent_01.png | 6 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| paper_guide2025_notice_01.png | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| unique_id_consent.png | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| user_signup_form.png | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_aladin_table_required.png | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 | 표본 부족 |
| web_beautypoint_partner_01.png | 15 | 5 | 2 | 0 | 0 | 1 | 3 | 4 | 0 | 0.2667 |  |
| web_cjone_partner_01.png | 15 | 5 | 1 | 0 | 0 | 0 | 3 | 6 | 0 | 0.4000 |  |
| web_hotline_report_01.png | 5 | 4 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.2000 |  |
| web_inquiry_notice_01.png | 9 | 3 | 1 | 0 | 0 | 0 | 2 | 3 | 0 | 0.3333 |  |
| web_inquiry_thirdparty_01.png | 7 | 6 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0.1429 |  |
| web_josun_member_01.png | 24 | 7 | 0 | 0 | 0 | 0 | 11 | 6 | 0 | 0.2500 |  |
| web_kt_partner_collect_01.png | 14 | 3 | 2 | 0 | 0 | 0 | 4 | 5 | 0 | 0.3571 |  |
| web_profile_beauty_01.png | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_refund_account_collect_01.png | 13 | 3 | 3 | 0 | 0 | 0 | 2 | 5 | 0 | 0.3846 |  |
| web_refund_account_thirdparty_01.png | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_restock_alert_01.png | 10 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0000 |  |
| web_shinhan_exchange_01.png | 15 | 8 | 0 | 0 | 0 | 0 | 3 | 4 | 0 | 0.2667 |  |
| web_singapore_partner_collect_01.png | 6 | 3 | 1 | 0 | 0 | 0 | 0 | 2 | 0 | 0.3333 |  |
| web_ssgpoint_signup_01.png | 23 | 19 | 0 | 0 | 0 | 0 | 0 | 4 | 0 | 0.1739 |  |
| web_uplus_partner_thirdparty_01.png | 7 | 5 | 1 | 0 | 0 | 0 | 0 | 1 | 0 | 0.1429 |  |
| web_vendor_signup_01.png | 10 | 3 | 3 | 0 | 0 | 0 | 2 | 2 | 0 | 0.2000 |  |
| web_vendor_worker_collect_01.png | 13 | 3 | 4 | 0 | 0 | 0 | 4 | 2 | 0 | 0.1538 |  |
| web_vendor_worker_thirdparty_01.png | 31 | 10 | 5 | 0 | 0 | 0 | 7 | 9 | 0 | 0.2903 |  |

## 틀린 건 상세 (오탐·과대·확인필요→위반·미탐·기타 불일치)

OCR 의심 신호는 근거 영역 중 신뢰도가 저신뢰 임계값 미만인 것이 있는지를 뜻하며 확정 원인이 아니다. 확정은 검수자가 judgments.yaml 의 `ocr_cause` 로 기입한다.

| 캡처 | 블록 | 규칙 | 검수 | 도구 | 분류 | OCR 의심 | 최저 신뢰도 | 근거 quote | ocr_cause(검수자) |
| --- | ---: | --- | --- | --- | --- | --- | ---: | --- | --- |
| mobile_beauty_trial_brand_01.png | 1 | CMN-01-02 | 적합 | 미흡 | 오탐 | 아니오 | 0.9357 | 규정이 있을 경우 관련 법령에 따라 보관) | 미기입 |
| mobile_beauty_trial_brand_01.png | 1 | CMN-04-01 | 적합 | 미흡 | 오탐 | 아니오 | 0.9876 | 제공받는자:체험단 브랜드사 | 미기입 |
| mobile_kakao_marketing_01.png | 1 | C5-03 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9995 | 4:33 | 미기입 |
| mobile_offlineqr_marketing_01.png | 1 | A8-01 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| mobile_offlineqr_marketing_01.png | 1 | A8-02 | 적합 | 해당없음 | 기타 불일치 | 근거 없음 | - |  | 미기입 |
| mobile_posqr_signup_01.png | 5 | CMN-03-01 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9361 | [필수]고유식별정보의 수집 ·이용 | 미기입 |
| mobile_posqr_signup_01.png | 6 | C5-01 | 확인필요 | 적합 | 기타 불일치 | 아니오 | 0.9288 | [선택]마케팅 정보 수신 | 미기입 |
| mobile_profile_fashion_01.png | 1 | CMN-03-01 | 미흡 | 적합 | 미탐 | 아니오 | 0.9475 | 패션 정보수집 및 이용동의 | 미기입 |
| mobile_profile_fashion_01.png | 1 | CMN-04-01 | 미흡 | 적합 | 미탐 | 아니오 | 0.9475 | 패션 정보수집 및 이용동의 | 미기입 |
| mobile_sgi_insurance_01.png | 1 | CMN-03-01 | 미흡 | 적합 | 미탐 | 아니오 | 0.9606 | 서울보증보험 신청 동의내역 | 미기입 |
| mobile_voc_receipt_01.png | 1 | CMN-02-02 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9577 | 개인정보 수집 및 이용 동의 | 미기입 |
| mobile_voc_receipt_01.png | 1 | CMN-04-01 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9509 | 보유 기간 / 수집일로부터3년 | 미기입 |
| web_beautypoint_partner_01.png | 1 | CMN-02-02 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9513 | 제휴 멤버십 등록하기 | 미기입 |
| web_beautypoint_partner_01.png | 1 | CMN-03-01 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9513 | 제휴 멤버십 등록하기 | 미기입 |
| web_beautypoint_partner_01.png | 1 | CMN-03-02 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9513 | 제휴 멤버십 등록하기 | 미기입 |
| web_beautypoint_partner_01.png | 1 | CMN-05-01 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9513 | 제휴 멤버십 등록하기 | 미기입 |
| web_beautypoint_partner_01.png | 1 | CMN-05-03 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9513 | 제휴 멤버십 등록하기 | 미기입 |
| web_beautypoint_partner_01.png | 2 | CMN-05-01 | 미흡 | 적합 | 미탐 | 아니오 | 0.9539 | [필수]개인정보 제3자정보 제공동의 | 미기입 |
| web_cjone_partner_01.png | 1 | CMN-03-02 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9833 | 제휴멤버십 등록하기 | 미기입 |
| web_cjone_partner_01.png | 1 | CMN-05-01 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9833 | 제휴멤버십 등록하기 | 미기입 |
| web_cjone_partner_01.png | 1 | CMN-05-03 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9833 | 제휴멤버십 등록하기 | 미기입 |
| web_cjone_partner_01.png | 2 | CMN-01-02 | 적합 | 미흡 | 오탐 | 아니오 | 0.9705 | 시까지(단,다른관계법령에특별한규정이있을 경우관련법령에따라보관) | 미기입 |
| web_inquiry_notice_01.png | 2 | CMN-03-01 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9107 | 개인정보 수집/이용필수 동의를거부하실수 있으나,동의하지 않으실경우 문의하기 서비스를 이용하실 수 없습니다. | 미기입 |
| web_inquiry_notice_01.png | 2 | CMN-03-02 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9107 | 개인정보 수집/이용필수 동의를거부하실수 있으나,동의하지 않으실경우 문의하기 서비스를 이용하실 수 없습니다. | 미기입 |
| web_inquiry_notice_01.png | 2 | CMN-05-03 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9107 | 개인정보 수집/이용필수 동의를거부하실수 있으나,동의하지 않으실경우 문의하기 서비스를 이용하실 수 없습니다. | 미기입 |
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
| web_kt_partner_collect_01.png | 1 | CMN-02-02 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9972 | 제휴 멤버십 등록하기 | 미기입 |
| web_kt_partner_collect_01.png | 1 | CMN-03-01 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9972 | 제휴 멤버십 등록하기 | 미기입 |
| web_kt_partner_collect_01.png | 1 | CMN-03-02 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9972 | 제휴 멤버십 등록하기 | 미기입 |
| web_kt_partner_collect_01.png | 1 | CMN-05-01 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9972 | 제휴 멤버십 등록하기 | 미기입 |
| web_kt_partner_collect_01.png | 1 | CMN-05-03 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9972 | 제휴 멤버십 등록하기 | 미기입 |
| web_kt_partner_collect_01.png | 2 | CMN-04-01 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9519 | [필수]개인정보 수집 및 이용 안내 | 미기입 |
| web_refund_account_collect_01.png | 1 | CMN-02-02 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9693 | 개인정보 수집/이용 안내(필수) | 미기입 |
| web_refund_account_collect_01.png | 1 | CMN-04-01 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9997 | 보유기간 | 미기입 |
| web_refund_account_collect_01.png | 2 | CMN-03-01 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.999 | 회원탈퇴/환불후 | 미기입 |
| web_refund_account_collect_01.png | 2 | CMN-03-02 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.999 | 회원탈퇴/환불후 | 미기입 |
| web_refund_account_collect_01.png | 2 | CMN-05-03 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.999 | 회원탈퇴/환불후 | 미기입 |
| web_shinhan_exchange_01.png | 1 | CMN-03-01 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9551 | 개인정보 제3자 제공 동의 | 미기입 |
| web_shinhan_exchange_01.png | 1 | CMN-03-02 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9551 | 개인정보 제3자 제공 동의 | 미기입 |
| web_shinhan_exchange_01.png | 1 | CMN-05-03 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9551 | 개인정보 제3자 제공 동의 | 미기입 |
| web_singapore_partner_collect_01.png | 1 | CMN-04-01 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9019 | ·보유/이용기간:회원탈퇴 또는개인정보 수집 및 이용동의 철회시까지(단,다른관계법령에 특별한규정이 있을경우 / 관련 법령에 따라 보관) | 미기입 |
| web_uplus_partner_thirdparty_01.png | 1 | CMN-01-02 | 적합 | 미흡 | 오탐 | 아니오 | 0.9372 | 정보제공동의 철회시까지(단,다른관계법령에 특별한 규정이 있을 경우관련법령에 따라보관) | 미기입 |
| web_vendor_signup_01.png | 1 | CMN-02-02 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9662 | [필수] 개인정보 수집 및 이용 동의서 안내 | 미기입 |
| web_vendor_signup_01.png | 1 | CMN-04-01 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9992 | 보유·이용기간 | 미기입 |
| web_vendor_signup_01.png | 2 | A1-02 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9765 | 관련 법령의 규정에 따라 개인정보를 보존할 의무 | 미기입 |
| web_vendor_signup_01.png | 2 | CMN-03-01 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9765 | 관련 법령의 규정에 따라 개인정보를 보존할 의무 | 미기입 |
| web_vendor_signup_01.png | 2 | CMN-03-02 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9765 | 관련 법령의 규정에 따라 개인정보를 보존할 의무 | 미기입 |
| web_vendor_worker_collect_01.png | 1 | CMN-02-02 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9773 | 1.[필수]개인정보 수집·이용에 관한사항 | 미기입 |
| web_vendor_worker_collect_01.png | 1 | CMN-04-01 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.994 | 보유·이용기간 | 미기입 |
| web_vendor_worker_collect_01.png | 2 | A1-02 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9748 | 근무종료일(퇴점신청 접수일)로부터 | 미기입 |
| web_vendor_worker_collect_01.png | 2 | CMN-03-01 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9748 | 근무종료일(퇴점신청 접수일)로부터 | 미기입 |
| web_vendor_worker_collect_01.png | 2 | CMN-03-02 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9748 | 근무종료일(퇴점신청 접수일)로부터 | 미기입 |
| web_vendor_worker_collect_01.png | 3 | A2-02 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9642 | [인천공항점 근무시] | 미기입 |
| web_vendor_worker_collect_01.png | 3 | CMN-03-01 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9642 | [인천공항점 근무시] | 미기입 |
| web_vendor_worker_collect_01.png | 3 | CMN-03-02 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9642 | [인천공항점 근무시] | 미기입 |
| web_vendor_worker_thirdparty_01.png | 1 | B2-01 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9542 | 2.[필수] 개인정보의 제3자 제공에 관한 사항 / 보유·이용기간 | 미기입 |
| web_vendor_worker_thirdparty_01.png | 1 | CMN-02-02 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9542 | 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 미기입 |
| web_vendor_worker_thirdparty_01.png | 1 | CMN-03-01 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9542 | 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 미기입 |
| web_vendor_worker_thirdparty_01.png | 1 | CMN-03-02 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9542 | 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 미기입 |
| web_vendor_worker_thirdparty_01.png | 1 | CMN-04-01 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9884 | 보유·이용기간 / 제공받는자 / 제공목적 | 미기입 |
| web_vendor_worker_thirdparty_01.png | 1 | CMN-05-03 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9542 | 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 미기입 |
| web_vendor_worker_thirdparty_01.png | 3 | C3-01 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9928 | 제공받는자 / 보유·이용기간 | 미기입 |
| web_vendor_worker_thirdparty_01.png | 3 | C3-02 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9962 | 제공받는자 | 미기입 |
| web_vendor_worker_thirdparty_01.png | 3 | CMN-03-01 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9962 | 제공받는자 | 미기입 |
| web_vendor_worker_thirdparty_01.png | 3 | CMN-03-02 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9962 | 제공받는자 | 미기입 |
| web_vendor_worker_thirdparty_01.png | 3 | CMN-04-01 | 해당없음 | 미흡 | 오탐 | 아니오 | 0.9928 | 보유·이용기간 / 제공받는자 / 제공목적 | 미기입 |
| web_vendor_worker_thirdparty_01.png | 3 | CMN-05-03 | 해당없음 | 적합 | 기타 불일치 | 아니오 | 0.9962 | 제공받는자 | 미기입 |

## 블록 불일치

판정의 `title` 과 도구 블록 제목이 정규화 후 다르면 (캡처, 블록, 규칙)을 일치·오탐 등 분류에서 빼고 여기에 센다. 정규화 규칙: 블록 제목 비교용 정규화. ① 헤더 인식과 같은 textnorm.compact(backend/data/regex_patterns.yaml 의 normalize: 기호 통일 char_map (ㆍ‧∙・• -> ·, 전각 괄호 -> 반각 등) + OCR 오타 보정 synonyms(기인정보->개인정보, 특의->동의, 결우->경우, 제삼자->제3자 등) + 공백 제거) ② NFKC ③ 괄호류([] () {} <> 【】 「」 〈〉 등) 제거 ④ 구분 기호(가운뎃점 ·, 쉼표 , ，, 모점 、) 제거. 조사·그 밖의 글자는 바꾸지 않는다.

블록 불일치: 0건

## 미탐 후보 (검수자가 추가로 적은 '도구 목록에 없는 문제')

일치율 분모에 넣지 않는다. 도구 목록 밖이라 확정 미탐이 아니라 후보로만 센다.

미탐 후보: 17건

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
| web_inquiry_notice_01.png | holdout | 1 | CMN-01-02 | 미흡 | 보고서 슬라이드 78: 안내문에 '필수 동의를 거부하실 수 있으나 … 문의하기 서비스를 이용하실 수 없습니다' 거부권·불이익 문구 → 삭제 |
| web_josun_member_01.png | holdout | 3 | CMN-02-02 | 확인필요 | 설명에 '가입 시 회원정보는 신세계면세점에 제공'이라 했는데 제3자 제공이 [선택]임. [캡처 밖 확인] 사용자가 직접 확인한 결과 제3자 제공을 거부하면 공동회원 가입이 불가함 → 사실상 필수인데 [선택]으로 표시(실제 점검에서는 미흡, [필수] 표시 권고). 캡처만으로는 알 수 없어 판정은 확인필요 |
| web_kt_partner_collect_01.png | holdout | 2 | CMN-01-02 | 미흡 | 보고서 슬라이드 84: 안내문에 '동의를 거부할 권리가 있으나 … 제공받을 수 없습니다' 거부권 문구 → 삭제 |
| web_refund_account_collect_01.png | holdout | 1 | CMN-01-02 | 미흡 | 보고서 슬라이드 68: 안내문에 '동의를 거부할 수 있으나, 동의하지 않을 경우 환불처리가 불가능' 거부권·불이익 문구 → 삭제 |
| web_restock_alert_01.png | holdout | 1 | CMN-02-02 | 미흡 | 보고서 슬라이드 62 ⓑ: 거부권 문구의 '입력하신 휴대 전화 번호로의 재입고 알림 서비스' 이용 불가와 항목(휴대폰 번호, 이메일 주소)이 상충함 |
| web_singapore_partner_collect_01.png | holdout | 1 | CMN-01-02 | 미흡 | 보고서 슬라이드 102: 안내문에 거부권·불이익 문구(밑줄 강조) → 삭제 |
| web_ssgpoint_signup_01.png | holdout | 1 | CMN-01-02 | 확인필요 | [캡처 밖 확인] 보고서 슬라이드 12: [안내] 상세에 동의 거부권 문구가 있음 → 동의를 받지 않으므로 삭제(안내문에 거부권 문구, 검수 기준). 상세는 이 캡처에 없음 |
| web_vendor_worker_collect_01.png | holdout | 1 | - | 확인필요 | [캡처 밖 확인] 슬라이드 51 ⓐ: 개인정보처리방침의 항목([외국 국적 필수] 여권번호·여권만료일)이 안내문 항목과 다름 |
| web_vendor_worker_thirdparty_01.png | holdout | 2 | CMN-01-01 | 미흡 | 보고서 슬라이드 53 ⓐ·54 ⓒ: 보세판매장 고시에 따른 제공(법령상 의무)은 동의가 아니라 안내로, 브랜드 에이전트 제공 동의와 분리하고 거부권 문구 삭제 |

## 판정 목록 밖 지적

도구가 낸 finding 중 judgments.yaml에 없는 (캡처, 블록, 규칙). 오탐으로 단정하지 않고 상태별 건수만 센다. 수동 확인 규칙·기본 확인필요는 판정표와 같은 기준으로 뺐다.

| 상태 | 건수 |
| --- | ---: |
| 위반 | 0 |
| 미흡 | 13 |
| 확인필요 | 24 |
| 적합 | 52 |
| 해당없음 | 20 |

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
