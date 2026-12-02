"""CMN-01-02(동의·비동의 처리 혼재)를 선택(C형) 동의 블록에 적용하지 않는다(실사용 점검 2차 의견 17 (a)안, 2026-12-01 사용자 결정).

원리(유형 ID CMN-01-02-OPTIONAL-NA): 선택 동의 블록은 동의하지 않아도 되는 처리만 담는 문서라, '동의 없이 처리하는 항목과 동의 대상이 섞였다'는
지적(안내문·동의문 분리 권고)의 대상이 아니다. 필수(B형)·안내(A형) 블록은 그대로 본다(반례).

합성 문구는 실사용 캡처 문구와 겹치지 않게 지었다(OCR 없음).
"""
from __future__ import annotations

import pytest

from test_r2b_batch4 import REFUSE, finding

MIXED = {
    "law_storage": ["수집 목적: 신규 강좌 안내", "수집 항목: 이름, 휴대전화번호", "일부 정보는 법령에 따라 보관합니다.", "보유 기간: 동의 철회 시까지"],
    "contract": ["이용 목적: 맞춤 강좌 추천", "계약 이행을 위해 필요한 정보: 수강 이력", "보유 기간: 회원 탈퇴 시까지"],
    "without_consent": ["수집 목적: 설문 경품 발송", "주소는 동의 없이 수집하는 항목입니다.", "보유 기간: 경품 발송 완료 후 1개월"],
}


@pytest.mark.parametrize("variant", sorted(MIXED))
def test_CMN_01_02_OPTIONAL_NA_optional_block(variant):
    lines = ["[선택] 강좌 소식 개인정보 수집·이용 동의", *MIXED[variant], REFUSE]
    f = finding([(lines, False)], "CMN-01-02")
    assert f["status"] == "not_applicable", f


@pytest.mark.parametrize("variant", sorted(MIXED))
def test_CMN_01_02_OPTIONAL_NA_mandatory_block_still_checked(variant):
    lines = ["[필수] 강좌 수강 개인정보 수집·이용 동의", *MIXED[variant], REFUSE]
    assert finding([(lines, False)], "CMN-01-02")["status"] == "deficient"
