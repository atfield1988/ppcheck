# 규칙 점검표 (2026-11-18)

지금까지의 검수 의견(6회)과 실제 캡처 13장(판정 완료 5, 판정 대기 8)에서 나온 규칙을 구현·테스트와 대조한 결과.

## 1. 검수자가 확정한 기준 — 모두 구현·고정됨

| 기준 | 규칙 | 구현 | 고정한 테스트 |
| --- | --- | --- | --- |
| 계약 이행·법령상 의무 목적이면 동의가 아닌 안내문 | CMN-01-01 | `nonconsent_basis` | judgments.yaml(5종), test_rule_and_html |
| 계약 이행 예외는 일반 정보만, 민감·고유식별은 별도 동의, 주민번호는 동의 불가(위반 유지) | CMN-01-01, A3-02 | 같은 점검 + `consent_control` | test_rule_and_html, paper_form |
| 안내문 전환 시 '안내' 제목·거부권 삭제·법적 근거 열(조항+법률명) | CMN-01-01 사유, A1-02/A2-02, 양호 HTML | `specific_law`, `suggest_legal_basis` | test_notice_html_gets_a_legal_basis_column |
| 보유기간: 법률명·기간·기산점(종료 사유는 양호). 근거 표기는 시행령 제17조제3항 + 표준지침 제11조제2항 취지 + 검수 기준(2026-11-19) | CMN-03-01 | `law_retention`(`retention_gaps`) | 17개 사례 표 테스트, paper_form |
| 보유기간 '이용 목적이 달성된 경우 지체 없이 파기'는 확인필요(2026-11-19) | CMN-03-01 | `law_retention`(`purpose_achieved`, `retention_purpose_achieved`) | test_retention_purpose_achieved_needs_review |
| 거부 시 이용 불가 vs 나중 입력 가능 상충 | CMN-02-02 | `both` | unique_id_consent |
| 일반 목적·항목 강조는 미흡, 주민번호 항목은 강조 대상 | CMN-04-01 | `over_emphasis`, `important_identifiers` | paper_form, test_recipient_retention_label_and_over_emphasis |
| 제3자 제공은 '제공받는 자의 보유·이용 기간' | B2-01, C3-01 | `recipient_retention_label` | paper_form |
| 하단 공통 문구는 표의 기간을 대신하지 않음 | CMN-03-01 | 블록별 판정 | paper_form |
| 회원가입 단계 처리는 계약 이행 → 안내문(상세 표 포함), 안내문 대상은 거부권 누락 지적 안 함 | CMN-01-01, CMN-02-02 | `contract_basis` 확장, `item_tags`, `skip_if_notice` | web_aladin_table_required, test_notice_bound_blocks… |
| 고유식별정보가 일반 동의 항목에도 있으면 별도 동의가 있어도 미흡 | B1-01, CMN-05-03 | `multi_area` | user_signup_form |
| 필수 동의 속 프로모션: 운영 범위 / 마케팅 활용 / 이력 장기 보관 확인필요 | CMN-05-03 | `promotion_use` | test_promotion_purposes…, user_signup_form |

## 2. 새 캡처에서 찾아 보정한 판독 문제 (판정 기준이 아니라 입력 해석)

헤더 괄호 누락·OCR 오자(기인정보/특의/결우), 표 셀 안 [필수], 두 줄 표 머리글, 비슬롯 열, 합친 셀 표, 페이지 전체 동의 vs 매체 일괄 선택, 회색 상자 내용, `√동의` 글자 체크, 글자 안 체크박스 오탐(및·동), 연회색 체크 아이콘, 약한 강조 조합, 겹친 OCR 영역, 괄호 안 보유기간, 연령 확인 항목, 마케팅 목적 수집·이용 묶음 오탐, 목록 화면 강조 판단 보류, 거부 문구로 선택 동의 추정.

## 3. 판정 대기

없음. 2026-11-18에 결정된 기준(프로모션, 회원가입 목적, 여권번호 중복, 상세 표)은 1장 표로 옮겼고, 판정하지 않기로 한 후보 캡처 6장(컬리·알라딘 목록·무신사·마케팅 팝업)은 삭제했다.

## 4. 화면으로 자동화하기 어려운 규칙

- 점검 항목이 비어 있는 규칙: A7-01(광고성 정보 해당 여부, 실제 발송 메시지 필요), A9-01(아동 대상 고지의 이해 가능성), C8-02(타인 게시판 광고 게시) — 동의 화면 캡처로는 판단 근거가 없어 확인필요로만 둔다.
- 확인필요만 내는 규칙: A7-02, B4-02, C5-03, C5-05 — 위반 여부가 운영 사실(거래관계, 법정대리인 확인 절차, 매체별 수신 설정, 실제 철회 처리)에 달려 있다.
- 수동 규칙 22개: 카탈로그상 manual.

## 5. 남은 판독 한계

- 글자로 그린 작은 □(서면 양식), 7번 화면의 매체별 작은 체크박스(10~11px, 글자 영역 안) — 탐지 안 됨. 검수 화면에서 수동 지정.
- 저해상도 짧은 값의 밑줄 — 확인필요로 처리.
- 카탈로그에 없는 쟁점: 마케팅 동의 시 등급 상향 혜택(1번 화면) — 규칙이 필요하면 기준 제시 바람.
