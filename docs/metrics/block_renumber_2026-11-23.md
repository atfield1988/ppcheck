# 블록 번호 재매핑 대응표 (2026-11-23)

근거: 구조 개선 회의 Q4(2026-11-23) + 2~4단계 결과 결정 1. 새 블록 구조는 `docs/metrics/snapshots/after4b/`(작업 트리 코드 결과), 옛 블록 구조는 `docs/metrics/snapshots/before/`와 judgments.yaml의 옛 블록 번호·제목이다.
대응 규칙: 제목(`normalise_title`)이 같은 새 블록이 하나뿐이고 세로 범위가 겹치면 그 블록. 제목이 달라졌으면 옛 블록의 세로 범위가 가장 많이 겹치는 새 블록. 스냅샷에서 "앞 판정 단위(블록 M)에 합쳐 평가"로 표시된 블록은 M으로 합친다. 한 새 블록으로 모이는 옛 블록 중 정답 메모가 '조각 블록(동의 블록 아님…)'이거나 스냅샷에서 합쳐진 조각으로 표시된 블록은 조각, 나머지(내용 블록)가 본체다. 본체의 행은 모두 남기고 번호·제목만 바꾼다. 조각의 위반·미흡·확인필요 행은 본체로 옮기고, 조각의 '조각 블록' 메모 적합·해당없음 행(스냅샷에서 합쳐진 조각은 모든 적합·해당없음 행)은 지운다. 본체가 둘 이상이면 같은 규칙은 더 심한 쪽만 남긴다.
병합 = 옮긴 행과 같은 (블록, 규칙) 행이 이미 있어 더 심한 쪽만 남기고 두 메모를 합친 것. 판정 값 자체는 바꾸지 않았으므로 adjudicated는 붙이지 않았다(결정으로 값이 바뀐 행은 아래 2절).

## 1. 재매핑

처리 건수(표 줄 수): 번호만 변경 5, 병합 1, 삭제 93, 옮김 4

| 캡처 | 옛 블록(번호·제목) | 새 블록(번호·제목) | 처리 | 규칙 | 정답 |
| --- | --- | --- | --- | --- | --- |
| mobile_beauty_trial_apply_01.png | 2 · 필수 개인정보 수집 및 이용에 동의하신 것으로 | 1 · × | 삭제 | C5-01 | 해당없음 |
| mobile_beauty_trial_apply_01.png | 2 · 필수 개인정보 수집 및 이용에 동의하신 것으로 | 1 · × | 삭제 | C5-02 | 해당없음 |
| mobile_beauty_trial_apply_01.png | 2 · 필수 개인정보 수집 및 이용에 동의하신 것으로 | 1 · × | 삭제 | C5-03 | 해당없음 |
| mobile_beauty_trial_apply_01.png | 2 · 필수 개인정보 수집 및 이용에 동의하신 것으로 | 1 · × | 삭제 | C5-08 | 해당없음 |
| mobile_beauty_trial_apply_01.png | 2 · 필수 개인정보 수집 및 이용에 동의하신 것으로 | 1 · × | 삭제 | CMN-02-02 | 해당없음 |
| mobile_beauty_trial_apply_01.png | 2 · 필수 개인정보 수집 및 이용에 동의하신 것으로 | 1 · × | 삭제 | CMN-03-01 | 해당없음 |
| mobile_beauty_trial_apply_01.png | 2 · 필수 개인정보 수집 및 이용에 동의하신 것으로 | 1 · × | 삭제 | CMN-03-02 | 해당없음 |
| mobile_beauty_trial_apply_01.png | 2 · 필수 개인정보 수집 및 이용에 동의하신 것으로 | 1 · × | 삭제 | CMN-04-01 | 해당없음 |
| mobile_beauty_trial_apply_01.png | 2 · 필수 개인정보 수집 및 이용에 동의하신 것으로 | 1 · × | 삭제 | CMN-05-01 | 해당없음 |
| mobile_beauty_trial_apply_01.png | 2 · 필수 개인정보 수집 및 이용에 동의하신 것으로 | 1 · × | 삭제 | CMN-05-03 | 해당없음 |
| mobile_kakao_marketing_01.png | 2 · 고객님은 동의를 거부할 권리가 있으며,동의를 거부할 | 1 · 4:33 | 삭제 | C5-01 | 해당없음 |
| mobile_kakao_marketing_01.png | 2 · 고객님은 동의를 거부할 권리가 있으며,동의를 거부할 | 1 · 4:33 | 삭제 | C5-02 | 해당없음 |
| mobile_kakao_marketing_01.png | 2 · 고객님은 동의를 거부할 권리가 있으며,동의를 거부할 | 1 · 4:33 | 삭제 | C5-03 | 해당없음 |
| mobile_kakao_marketing_01.png | 2 · 고객님은 동의를 거부할 권리가 있으며,동의를 거부할 | 1 · 4:33 | 삭제 | CMN-03-01 | 해당없음 |
| mobile_kakao_marketing_01.png | 2 · 고객님은 동의를 거부할 권리가 있으며,동의를 거부할 | 1 · 4:33 | 삭제 | CMN-03-02 | 해당없음 |
| mobile_kakao_marketing_01.png | 2 · 고객님은 동의를 거부할 권리가 있으며,동의를 거부할 | 1 · 4:33 | 삭제 | CMN-04-01 | 해당없음 |
| mobile_kakao_marketing_01.png | 2 · 고객님은 동의를 거부할 권리가 있으며,동의를 거부할 | 1 · 4:33 | 삭제 | CMN-05-01 | 해당없음 |
| mobile_kakao_marketing_01.png | 2 · 고객님은 동의를 거부할 권리가 있으며,동의를 거부할 | 1 · 4:33 | 삭제 | CMN-05-02 | 해당없음 |
| mobile_kakao_marketing_01.png | 2 · 고객님은 동의를 거부할 권리가 있으며,동의를 거부할 | 1 · 4:33 | 삭제 | CMN-05-03 | 해당없음 |
| mobile_offlineqr_marketing_01.png | 2 · 선택동의철회 시까지 | 1 · 야간 마케팅 정보 수신 | 삭제 | C5-01 | 적합 |
| mobile_offlineqr_marketing_01.png | 2 · 선택동의철회 시까지 | 1 · 야간 마케팅 정보 수신 | 삭제 | C5-03 | 적합 |
| mobile_offlineqr_marketing_01.png | 2 · 선택동의철회 시까지 | 1 · 야간 마케팅 정보 수신 | 삭제 | C5-04 | 적합 |
| mobile_offlineqr_marketing_01.png | 2 · 선택동의철회 시까지 | 1 · 야간 마케팅 정보 수신 | 삭제 | CMN-03-01 | 적합 |
| mobile_offlineqr_marketing_01.png | 2 · 선택동의철회 시까지 | 1 · 야간 마케팅 정보 수신 | 삭제 | CMN-03-02 | 적합 |
| mobile_offlineqr_marketing_01.png | 2 · 선택동의철회 시까지 | 1 · 야간 마케팅 정보 수신 | 삭제 | CMN-05-03 | 적합 |
| mobile_offlineqr_marketing_01.png | 3 · (선택)-문자에 동의하지 않으실 경우 내부 방침에 따라 야간 문자 | 1 · 야간 마케팅 정보 수신 | 삭제 | C1-01 | 해당없음 |
| mobile_offlineqr_marketing_01.png | 3 · (선택)-문자에 동의하지 않으실 경우 내부 방침에 따라 야간 문자 | 1 · 야간 마케팅 정보 수신 | 삭제 | CMN-02-02 | 해당없음 |
| mobile_offlineqr_marketing_01.png | 3 · (선택)-문자에 동의하지 않으실 경우 내부 방침에 따라 야간 문자 | 1 · 야간 마케팅 정보 수신 | 삭제 | CMN-03-01 | 해당없음 |
| mobile_offlineqr_marketing_01.png | 3 · (선택)-문자에 동의하지 않으실 경우 내부 방침에 따라 야간 문자 | 1 · 야간 마케팅 정보 수신 | 삭제 | CMN-03-02 | 해당없음 |
| mobile_offlineqr_marketing_01.png | 3 · (선택)-문자에 동의하지 않으실 경우 내부 방침에 따라 야간 문자 | 1 · 야간 마케팅 정보 수신 | 삭제 | CMN-04-01 | 해당없음 |
| mobile_offlineqr_marketing_01.png | 3 · (선택)-문자에 동의하지 않으실 경우 내부 방침에 따라 야간 문자 | 1 · 야간 마케팅 정보 수신 | 삭제 | CMN-05-01 | 해당없음 |
| mobile_offlineqr_marketing_01.png | 3 · (선택)-문자에 동의하지 않으실 경우 내부 방침에 따라 야간 문자 | 1 · 야간 마케팅 정보 수신 | 삭제 | CMN-05-03 | 해당없음 |
| mobile_offlineqr_marketing_01.png | 2 · 선택동의철회 시까지 | 1 · 야간 마케팅 정보 수신 | 옮김 | C5-02 | 위반 |
| mobile_offlineqr_marketing_01.png | 2 · 선택동의철회 시까지 | 1 · 야간 마케팅 정보 수신 | 옮김 | CMN-04-01 | 미흡 |
| mobile_offlineqr_marketing_01.png | 2 · 선택동의철회 시까지 | 1 · 야간 마케팅 정보 수신 | 옮김 | CMN-05-01 | 확인필요 |
| web_cjone_partner_01.png | 1 · 제휴멤버십 등록하기 | - | 삭제 | CMN-01-01 | 해당없음 |
| web_cjone_partner_01.png | 1 · 제휴멤버십 등록하기 | - | 삭제 | CMN-02-02 | 해당없음 |
| web_cjone_partner_01.png | 1 · 제휴멤버십 등록하기 | - | 삭제 | CMN-03-01 | 해당없음 |
| web_cjone_partner_01.png | 1 · 제휴멤버십 등록하기 | - | 삭제 | CMN-03-02 | 해당없음 |
| web_cjone_partner_01.png | 1 · 제휴멤버십 등록하기 | - | 삭제 | CMN-04-01 | 해당없음 |
| web_cjone_partner_01.png | 1 · 제휴멤버십 등록하기 | - | 삭제 | CMN-05-01 | 해당없음 |
| web_cjone_partner_01.png | 1 · 제휴멤버십 등록하기 | - | 삭제 | CMN-05-02 | 해당없음 |
| web_cjone_partner_01.png | 1 · 제휴멤버십 등록하기 | - | 삭제 | CMN-05-03 | 해당없음 |
| web_cjone_partner_01.png | 2 · [필수]개인정보 제3자 정보 제공 안내 | 1 · [필수]개인정보 제3자 정보 제공 안내 | 번호만 변경 | (블록 전체: expect 7행) |  |
| web_inquiry_notice_01.png | 2 · 개인정보 수집/이용필수 동의를거부하실수 있으나,동의하지 않으실경우 문의하기 서비스를 이용하실 수 없습니다. | 1 · 개인정보 수집 및 이용 안내 | 삭제 | CMN-01-01 | 해당없음 |
| web_inquiry_notice_01.png | 2 · 개인정보 수집/이용필수 동의를거부하실수 있으나,동의하지 않으실경우 문의하기 서비스를 이용하실 수 없습니다. | 1 · 개인정보 수집 및 이용 안내 | 삭제 | CMN-03-01 | 해당없음 |
| web_inquiry_notice_01.png | 2 · 개인정보 수집/이용필수 동의를거부하실수 있으나,동의하지 않으실경우 문의하기 서비스를 이용하실 수 없습니다. | 1 · 개인정보 수집 및 이용 안내 | 삭제 | CMN-03-02 | 해당없음 |
| web_inquiry_notice_01.png | 2 · 개인정보 수집/이용필수 동의를거부하실수 있으나,동의하지 않으실경우 문의하기 서비스를 이용하실 수 없습니다. | 1 · 개인정보 수집 및 이용 안내 | 삭제 | CMN-04-01 | 해당없음 |
| web_inquiry_notice_01.png | 2 · 개인정보 수집/이용필수 동의를거부하실수 있으나,동의하지 않으실경우 문의하기 서비스를 이용하실 수 없습니다. | 1 · 개인정보 수집 및 이용 안내 | 삭제 | CMN-05-01 | 해당없음 |
| web_inquiry_notice_01.png | 2 · 개인정보 수집/이용필수 동의를거부하실수 있으나,동의하지 않으실경우 문의하기 서비스를 이용하실 수 없습니다. | 1 · 개인정보 수집 및 이용 안내 | 삭제 | CMN-05-03 | 해당없음 |
| web_kt_partner_collect_01.png | 1 · 제휴 멤버십 등록하기 | - | 삭제 | CMN-01-01 | 해당없음 |
| web_kt_partner_collect_01.png | 1 · 제휴 멤버십 등록하기 | - | 삭제 | CMN-02-02 | 해당없음 |
| web_kt_partner_collect_01.png | 1 · 제휴 멤버십 등록하기 | - | 삭제 | CMN-03-01 | 해당없음 |
| web_kt_partner_collect_01.png | 1 · 제휴 멤버십 등록하기 | - | 삭제 | CMN-03-02 | 해당없음 |
| web_kt_partner_collect_01.png | 1 · 제휴 멤버십 등록하기 | - | 삭제 | CMN-04-01 | 해당없음 |
| web_kt_partner_collect_01.png | 1 · 제휴 멤버십 등록하기 | - | 삭제 | CMN-05-01 | 해당없음 |
| web_kt_partner_collect_01.png | 1 · 제휴 멤버십 등록하기 | - | 삭제 | CMN-05-02 | 해당없음 |
| web_kt_partner_collect_01.png | 1 · 제휴 멤버십 등록하기 | - | 삭제 | CMN-05-03 | 해당없음 |
| web_kt_partner_collect_01.png | 2 · [필수]개인정보 수집 및 이용 안내 | 1 · [필수]개인정보 수집 및 이용 안내 | 번호만 변경 | (블록 전체: expect 6행, missed 1행) |  |
| web_refund_account_collect_01.png | 2 · 회원탈퇴/환불후 | 1 · 개인정보 수집/이용 안내(필수) | 삭제 | CMN-01-01 | 해당없음 |
| web_refund_account_collect_01.png | 2 · 회원탈퇴/환불후 | 1 · 개인정보 수집/이용 안내(필수) | 삭제 | CMN-03-01 | 해당없음 |
| web_refund_account_collect_01.png | 2 · 회원탈퇴/환불후 | 1 · 개인정보 수집/이용 안내(필수) | 삭제 | CMN-03-02 | 해당없음 |
| web_refund_account_collect_01.png | 2 · 회원탈퇴/환불후 | 1 · 개인정보 수집/이용 안내(필수) | 삭제 | CMN-04-01 | 해당없음 |
| web_refund_account_collect_01.png | 2 · 회원탈퇴/환불후 | 1 · 개인정보 수집/이용 안내(필수) | 삭제 | CMN-05-01 | 해당없음 |
| web_refund_account_collect_01.png | 2 · 회원탈퇴/환불후 | 1 · 개인정보 수집/이용 안내(필수) | 삭제 | CMN-05-03 | 해당없음 |
| web_restock_alert_01.png | 2 · ! 유의사항 | 1 · 개인정보수집 및이용동의 (필수) | 삭제 | A1-02 | 해당없음 |
| web_restock_alert_01.png | 2 · ! 유의사항 | 1 · 개인정보수집 및이용동의 (필수) | 삭제 | CMN-03-01 | 해당없음 |
| web_restock_alert_01.png | 2 · ! 유의사항 | 1 · 개인정보수집 및이용동의 (필수) | 삭제 | CMN-03-02 | 해당없음 |
| web_shinhan_exchange_01.png | 1 · 개인정보 제3자 제공 동의 | 1 · 개인정보 제3자 제공 동의 | 삭제 | B2-01 | 해당없음 |
| web_shinhan_exchange_01.png | 1 · 개인정보 제3자 제공 동의 | 1 · 개인정보 제3자 제공 동의 | 삭제 | CMN-02-02 | 해당없음 |
| web_shinhan_exchange_01.png | 1 · 개인정보 제3자 제공 동의 | 1 · 개인정보 제3자 제공 동의 | 삭제 | CMN-03-01 | 해당없음 |
| web_shinhan_exchange_01.png | 1 · 개인정보 제3자 제공 동의 | 1 · 개인정보 제3자 제공 동의 | 삭제 | CMN-03-02 | 해당없음 |
| web_shinhan_exchange_01.png | 1 · 개인정보 제3자 제공 동의 | 1 · 개인정보 제3자 제공 동의 | 삭제 | CMN-04-01 | 해당없음 |
| web_shinhan_exchange_01.png | 1 · 개인정보 제3자 제공 동의 | 1 · 개인정보 제3자 제공 동의 | 삭제 | CMN-05-03 | 해당없음 |
| web_shinhan_exchange_01.png | 1 · 개인정보 제3자 제공 동의 | 1 · 개인정보 제3자 제공 동의 | 병합(기존 행 유지) | CMN-05-01 | 적합 |
| web_shinhan_exchange_01.png | 1 · 개인정보 제3자 제공 동의 | 1 · 개인정보 제3자 제공 동의 | 옮김 | CMN-05-02 | 적합 |
| web_shinhan_exchange_01.png | 2 · 개인정보 제3자 제공 동의 (필수) | 1 · 개인정보 제3자 제공 동의 | 번호만 변경 | (블록 전체: expect 7행) |  |
| web_vendor_signup_01.png | 2 · 관련 법령의 규정에 따라 개인정보를 보존할 의무 | 1 · [필수] 개인정보 수집 및 이용 동의서 안내 | 삭제 | A1-02 | 해당없음 |
| web_vendor_signup_01.png | 2 · 관련 법령의 규정에 따라 개인정보를 보존할 의무 | 1 · [필수] 개인정보 수집 및 이용 동의서 안내 | 삭제 | CMN-03-01 | 해당없음 |
| web_vendor_signup_01.png | 2 · 관련 법령의 규정에 따라 개인정보를 보존할 의무 | 1 · [필수] 개인정보 수집 및 이용 동의서 안내 | 삭제 | CMN-03-02 | 해당없음 |
| web_vendor_worker_collect_01.png | 2 · 근무종료일(퇴점신청 접수일)로부터 | 1 · 1.[필수]개인정보 수집·이용에 관한사항 | 삭제 | A1-02 | 해당없음 |
| web_vendor_worker_collect_01.png | 2 · 근무종료일(퇴점신청 접수일)로부터 | 1 · 1.[필수]개인정보 수집·이용에 관한사항 | 삭제 | CMN-03-01 | 해당없음 |
| web_vendor_worker_collect_01.png | 2 · 근무종료일(퇴점신청 접수일)로부터 | 1 · 1.[필수]개인정보 수집·이용에 관한사항 | 삭제 | CMN-03-02 | 해당없음 |
| web_vendor_worker_collect_01.png | 3 · [인천공항점 근무시] | 1 · 1.[필수]개인정보 수집·이용에 관한사항 | 삭제 | A2-02 | 해당없음 |
| web_vendor_worker_collect_01.png | 3 · [인천공항점 근무시] | 1 · 1.[필수]개인정보 수집·이용에 관한사항 | 삭제 | CMN-03-01 | 해당없음 |
| web_vendor_worker_collect_01.png | 3 · [인천공항점 근무시] | 1 · 1.[필수]개인정보 수집·이용에 관한사항 | 삭제 | CMN-03-02 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 1 · 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 1 · 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 삭제 | B2-01 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 1 · 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 1 · 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 삭제 | CMN-02-02 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 1 · 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 1 · 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 삭제 | CMN-03-01 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 1 · 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 1 · 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 삭제 | CMN-03-02 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 1 · 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 1 · 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 삭제 | CMN-04-01 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 1 · 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 1 · 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 삭제 | CMN-05-01 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 1 · 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 1 · 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 삭제 | CMN-05-03 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 3 · 제공받는자 | 2 · 제공받는자 | 삭제 | C3-01 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 3 · 제공받는자 | 2 · 제공받는자 | 삭제 | C3-02 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 3 · 제공받는자 | 2 · 제공받는자 | 삭제 | CMN-02-02 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 3 · 제공받는자 | 2 · 제공받는자 | 삭제 | CMN-03-01 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 3 · 제공받는자 | 2 · 제공받는자 | 삭제 | CMN-03-02 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 3 · 제공받는자 | 2 · 제공받는자 | 삭제 | CMN-04-01 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 3 · 제공받는자 | 2 · 제공받는자 | 삭제 | CMN-05-01 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 3 · 제공받는자 | 2 · 제공받는자 | 삭제 | CMN-05-03 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 2 · 보세판매장운영에 관한 고식 | 1 · 2.[필수] 개인정보의 제3자 제공에 관한 사항 | 번호만 변경 | (블록 전체: expect 8행, missed 1행) |  |
| web_vendor_worker_thirdparty_01.png | 4 · 면세점 근무종료일로 부터 | 2 · 제공받는자 | 번호만 변경 | (블록 전체: expect 8행) |  |

## 2. 정답 수정(사용자 결정, adjudicated: true)

옮기는 행에 결정이 걸린 경우(offlineqr 옛 블록 2, vendor_worker_thirdparty 옛 블록 2·4)는 결정을 옛 블록 번호의 행에 먼저 적용한 뒤 재매핑했다.

| 캡처 | 블록(옛 번호) | 규칙 | 결정 | 전 | 후 |
| --- | --- | --- | --- | --- | --- |
| web_kt_partner_collect_01.png | 2 · [필수]개인정보 수집 및 이용 안내 | CMN-05-03 | 2 | 적합 | 해당없음 |
| web_refund_account_collect_01.png | 1 · 개인정보 수집/이용 안내(필수) | CMN-05-03 | 2 | 적합 | 해당없음 |
| web_singapore_partner_collect_01.png | 1 · [필수]개인정보 수집 및이용안내 | CMN-05-03 | 2 | 적합 | 해당없음 |
| mobile_kakao_marketing_01.png | 1 · 4:33 | CMN-05-01 | 3 | 적합 | 확인필요 |
| mobile_kakao_marketing_01.png | 1 · 4:33 | CMN-05-02 | 3 | 적합 | 해당없음 |
| mobile_beauty_trial_marketing_01.png | 1 · 개인정보 마케팅 활용을 위한 동의 | CMN-05-01 | 3 | 적합 | 확인필요 |
| mobile_offlineqr_marketing_01.png | 2 · 선택동의철회 시까지 | CMN-05-01 | 3 | 적합 | 확인필요 |
| mobile_profile_beauty_01.png | 1 · 뷰티 정보 수집 및 이용 동의 | CMN-05-01 | 3 | 적합 | 확인필요 |
| mobile_profile_fashion_01.png | 1 · 패션 정보수집 및 이용동의 | CMN-05-01 | 3 | 적합 | 확인필요 |
| mobile_profile_fashion_list_01.png | 1 · 패션 정보 수집 및 이용 동의 | CMN-05-01 | 3 | 적합 | 확인필요 |
| mobile_beauty_trial_brand_01.png | 1 · 개인정보 제3자 정보 제공 동의 | CMN-05-01 | 3 | 적합 | 확인필요 |
| mobile_sgi_insurance_01.png | 1 · 서울보증보험 신청 동의내역 | CMN-05-01 | 3 | 적합 | 확인필요 |
| web_inquiry_thirdparty_01.png | 1 · 개인정보제3자제공 동의 | CMN-05-01 | 3 | 적합 | 확인필요 |
| web_vendor_worker_thirdparty_01.png | 4 · 면세점 근무종료일로 부터 | CMN-05-01 | 3 | 적합 | 확인필요 |
| mobile_voc_event_01.png | 1 · 개인정보 수집 및 이동 동의 | CMN-05-01 | 3 | 적합 | 해당없음 |
| mobile_voc_receipt_01.png | 1 · 개인정보 수집 및 이용 동의 | CMN-05-01 | 3 | 적합 | 해당없음 |
| web_hotline_report_01.png | 1 · 신세계면세점 핫라인 | CMN-05-01 | 3 | 적합 | 해당없음 |
| web_vendor_signup_01.png | 1 · [필수] 개인정보 수집 및 이용 동의서 안내 | CMN-05-01 | 3 | 적합 | 해당없음 |
| web_vendor_worker_collect_01.png | 1 · 1.[필수]개인정보 수집·이용에 관한사항 | CMN-05-01 | 3 | 적합 | 해당없음 |
| web_vendor_worker_thirdparty_01.png | 2 · 보세판매장운영에 관한 고식 | CMN-05-01 | 3 | 적합 | 해당없음 |
| web_vendor_signup_01.png | 1 · [필수] 개인정보 수집 및 이용 동의서 안내 | CMN-03-01 | 5 | 적합 | 미흡 |
| mobile_beauty_trial_brand_01.png | 1 · 개인정보 제3자 정보 제공 동의 | CMN-01-02 | 7 | 적합 | 해당없음 |
| web_cjone_partner_01.png | 2 · [필수]개인정보 제3자 정보 제공 안내 | CMN-01-02 | 7 | 적합 | 해당없음 |
| web_uplus_partner_thirdparty_01.png | 1 · [필수]개인정보 제3자 정보 제공 안내 | CMN-01-02 | 7 | 적합 | 해당없음 |
