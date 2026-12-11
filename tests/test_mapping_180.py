"""매핑 1.8.0 — CMN-05-03 국외 이전 블록 → 3.3.4-1(유형 ID MAP-OVERSEAS-BUNDLE, 재감사 R-16, 2026-12-11 사용자 승인).

원리: ISMS-P 3.3.4-1 은 국외 이전의 '별도 동의'를 본다. CMN-05-03 미흡은 수집·이용(또는 제3자 제공·민감정보)과 국외 이전을 한 동의로 묶었다는 지적이므로,
국외 이전 영역이 있는 블록의 CMN-05-03 은 3.3.4-1 에도 연결한다(CMN-01-01 MD-F04 1.7.0 과 같은 원리). 기존 조건 16줄마다 국외 이전을 더한 줄을 위에 둔다.
반례: 국외 이전 영역이 없는 블록은 3.3.4-1 에 연결하지 않는다.
"""
from __future__ import annotations

import pytest

from app import config
from app.services import rule_engine
from test_rule_and_html import make_block

OVERSEAS = ["이전되는 국가: 미국", "이전받는 자: Example Inc.(privacy@example.com)", "이전 일시 및 방법: 가입 시 네트워크 전송", "이전받는 자의 이용목적: 고객 지원",
            "보유 및 이용 기간: 회원 탈퇴 시까지", "국외 이전을 거부하시려면 고객센터(1588-0000)로 요청하시면 되며, 거부 시 해외 고객 지원이 제한됩니다."]
VARIANTS = {
    "collect_overseas": (["[필수] 개인정보 수집·이용 및 국외 이전 동의", "수집 목적: 회원 관리", "수집 항목: 이름, 이메일", *OVERSEAS], ["3.1.1-2", "3.3.4-1"]),
    "third_overseas": (["[선택] 개인정보 제3자 제공 및 국외 이전 동의", "제공받는 자: Example Inc.(privacy@example.com)", "제공 목적: 해외 배송", "제공 항목: 이름, 주소", *OVERSEAS],
                       ["3.1.1-2", "3.3.1-2", "3.3.4-1"]),
    "sensitive_overseas": (["[필수] 개인정보 수집·이용 및 국외 이전 동의", "수집 목적: 해외 진료 예약", "수집 항목: 이름, 진료 기록", *OVERSEAS], ["3.1.1-2", "3.1.4-1", "3.3.4-1"]),
}


def cmn(lines):
    block = make_block(lines, False)
    findings = rule_engine.evaluate([block])
    return next(f for f in findings if f["rule_id"] == "CMN-05-03" and f["consent_block_id"] == block.id), {i["control_id"]: i["status"] for i in rule_engine.rollup(findings)}


@pytest.mark.parametrize("name", sorted(VARIANTS))
def test_MAP_OVERSEAS_BUNDLE_links_3_3_4_1(name):
    lines, codes = VARIANTS[name]
    finding, roll = cmn(lines)
    assert finding["status"] == "deficient" and sorted(finding["isms_p_controls"]) == sorted(codes), (finding["status"], finding["isms_p_controls"])
    assert roll["3.3.4-1"] == "deficient"


def test_MAP_OVERSEAS_BUNDLE_counterexample_without_overseas():
    finding, _ = cmn(["[선택] 개인정보 수집·이용 및 제3자 제공 동의", "수집 목적: 경품 배송", "수집 항목: 이름", "제공받는 자: 주식회사 다라마(02-555-0101)", "제공 목적: 경품 배송",
                      "보유 및 이용 기간: 수집일로부터 6개월", "동의를 거부할 권리가 있습니다."])
    assert "3.3.4-1" not in finding["isms_p_controls"]


def test_MAP_OVERSEAS_BUNDLE_version():
    assert config.MAPPING_VERSION == "1.8.0"
