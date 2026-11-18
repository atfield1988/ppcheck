# 판정 대기 캡처

검수자의 판정을 받기 전의 캡처다. 판정을 받으면 `tests/fixtures/real/`로 옮기고 회귀 테스트에 기대 판정을 고정한다.

| 파일 | 출처 | 화면 |
| --- | --- | --- |
| `user_marketing_modal.png` | 사용자 제공 | 개인정보 마케팅 활용 동의 상세(팝업) |
| `web_kurly_list.png` | www.kurly.com/member/signup (2026-11-18 수집) | 가입 동의 목록 |
| `web_kurly_modal_required.png` | 같은 페이지 | 개인정보 수집·이용(필수) 상세 팝업(아래 일부 잘림) |
| `web_kurly_modal_marketing.png` | 같은 페이지 | 이벤트·혜택정보 발송 수집·이용(선택) 상세 팝업 |
| `web_aladin_list.png` | www.aladin.co.kr/account/wjoin.aspx (2026-11-18 수집) | 가입 동의 목록 |
| `web_musinsa_list.png` | www.musinsa.com/member/join (2026-11-18 수집) | 통합계정 약관 동의 목록 |

공개된 회원가입 화면을 헤드리스 브라우저로 로그인 없이 캡처했다(배율 1, 폭 1280px).

판정 완료로 `tests/fixtures/real/`로 옮긴 것: `user_signup_form.png`(사용자 제공), `web_aladin_table_required.png`(www.aladin.co.kr 가입 화면, 2026-11-18 수집).
