"""광고 수신 동의 줄에 적힌 법 조항은 처리의 법적 근거 칸이 아니다(AD-CONSENT-CITATION, 2026-12-24 사용자 지시 A-5). OCR 없음.

원리: '[선택] 광고성 정보 수신 동의(정보통신망법 제50조제1항)'의 조항은 무엇에 대한 동의인지 설명하는 말이다. 개인정보 처리의 법적 근거를 고지한 칸으로 읽지 않는다. 전에는 그 줄이
고지 칸이 있는 별도 동의로 읽혀, 위에 있는 거부권 문장이 이 줄에 없다는 미흡(CMN-02-02)이 났다. 줄이 갈려 조항이 둘째 줄에 있어도 같다.
문구는 감사 재현 화면·회귀 캡처와 겹치지 않게 지었다.
"""
from __future__ import annotations

import pytest

from test_processing_denial import screen
from test_table_blank_cells import analyse, found  # noqa: F401 (fixture)

NOTICE = ("이용 목적: 새 전시 할인 광고성 정보 발송", "이용 항목: 휴대전화번호", "보유 기간: 동의 철회 시까지", "동의를 거부하실 수 있습니다. 거부하시면 전시 할인 광고를 받으실 수 없습니다.")
LABELS = {
    "full-name": ["[선택] 광고성 정보 수신 동의(「정보통신망 이용촉진 및 정보보호 등에 관한 법률」 제50조제1항)"],
    "short-name": ["[선택] 전시 할인 광고 문자 수신에 동의합니다(정보통신망법 제50조)"],
    "email": ["[선택] 광고성 정보를 이메일로 수신하는 것에 동의합니다(정보통신망법 제50조제1항에 따른 동의)"],
    "wrapped": ["[선택] 광고성 정보 수신 동의(「정보통신망 이용촉진 및 정보보호", "등에 관한 법률」 제50조제1항)"],
    "wrapped-twice": ["[선택] 전시 소식 광고 수신 동의(「정보통신망", "이용촉진 및 정보보호 등에 관한", "법률」 제50조제1항)"],
    "night": ["[선택] 야간(오후 9시~오전 8시) 광고성 정보 수신 동의(「정보통신망 이용촉진 및 정보보호 등에 관한 법률」 제50조제3항)"],
}


def two_controls(label: list[str], first: str = "[선택] 개인정보 마케팅 활용 동의"):
    s = screen("[선택] 전시 소식 마케팅 활용 및 광고 수신 동의", *NOTICE, control=False)
    for title, *rest in ([first], label):
        s.checkbox("unchecked", size=22)
        s.text(title, x=80, size=20)
        for value in rest:
            s.text(value, x=80, size=20)
    return s


@pytest.mark.parametrize("name", sorted(LABELS))
def test_AD_CONSENT_CITATION_is_not_a_legal_basis_cell(name, analyse):  # noqa: F811
    result = analyse(two_controls(LABELS[name]))
    assert not any("legal_basis" in view.slots for view in result["blocks"])
    assert found(result, "CMN-02-02")[0] != "deficient", found(result, "CMN-02-02")[1]


@pytest.mark.parametrize("name", ["full-name", "short-name", "wrapped"])
def test_AD_CONSENT_CITATION_in_the_title(name, analyse):  # noqa: F811
    result = analyse(screen(LABELS[name][0], *LABELS[name][1:], *NOTICE))
    assert not any("legal_basis" in view.slots for view in result["blocks"])


@pytest.mark.parametrize("line", ["「전자상거래 등에서의 소비자보호에 관한 법률」 제6조에 따라 수집합니다.", "법적 근거: 「개인정보 보호법」 제15조제1항제4호", "처리 근거: 정보통신망법 제50조",
                                  "광고 수신 동의 기록은 정보통신망법 제50조에 따라 보관합니다."])
def test_AD_CONSENT_CITATION_real_basis_is_still_read(line, analyse):  # noqa: F811
    result = analyse(screen("[안내] 전시 예매 정보 처리 안내", "수집 목적: 전시 예매 접수", "수집 항목: 이름, 휴대전화번호", "보유 기간: 전시 종료일로부터 1개월", line, control=False))
    assert any("legal_basis" in view.slots for view in result["blocks"])


def test_AD_CONSENT_CITATION_basis_below_an_ad_consent_is_read(analyse):  # noqa: F811
    """광고 수신 동의 아래에 따로 적은 근거 문장은 그대로 법적 근거 칸이다."""
    result = analyse(screen("[선택] 광고성 정보 수신 동의", *NOTICE, "「개인정보 보호법」 제15조제1항제1호에 따라 수집합니다."))
    assert any("legal_basis" in view.slots for view in result["blocks"])
