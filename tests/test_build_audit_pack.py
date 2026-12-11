"""감사 묶음(scripts/build_audit_pack.py)의 포함·제외 규칙(2026-12-02 사용자 지시). OCR·git 없음.

원리(유형 ID AUDIT-PACK-SCOPE): 묶음에는 요청 목록의 규칙·근거·코드·테스트 코드·judgments.yaml 만 넣고, 이미지·업로드 저장소·OCR 원문 스냅숏·
판정 대기 캡처·내부 감사 문서(docs/audit, 독립성)·자격증명 형태의 파일은 넣지 않는다.
2026-12-11 결정 ③·⑥(프로젝트 전체 감사): frontend 는 src + package.json + lock 을 넣고(빌드 산출물·설정은 뺌), docs/architecture(구조 설명·
임계값 근거)를 넣는다. 실제 캡처 계측표(docs/architecture/measurements.csv)는 넣지 않는다(2026-12-12 사용자 결정). docs/audit_prep(지시서·첨부 원본)는 파일 경로로는 넣지 않는다.
AUDIT-PACK-SYNTHETIC(2026-12-12 사용자 조건 1): 묶음 속 이미지는 합성 생성 목록에 같은 SHA-256 으로 있는 것만 — 확장자를 바꾼 이미지도 매직 바이트로 잡는다.
AUDIT-PACK-HOME: 사용자 홈 경로는 표기 변형(역슬래시·슬래시·이스케이프·Git Bash)까지 <USER_HOME> 으로 바꾸고, 바꾼 뒤 남은 로컬 경로는 검사로 잡는다.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_audit_pack as pack  # noqa: E402

INCLUDED = [
    "CLAUDE.md", "TASKS.md", "docs/meetings/decisions.md", "docs/reviews/R2c_보고서대조.md", "seed_data/rule_isms_p_mapping.yaml",
    "seed_data/ISMS-P_인증기준_세부점검항목(2023.10.31).xlsx", "backend/data/regex_patterns.yaml", "backend/app/services/rule_engine.py",
    "tests/test_r2c.py", "tests/fixtures/real/judgments.yaml", "docs/metrics/history.md", "pyproject.toml", "backend/requirements.txt",
    "frontend/src/App.tsx", "frontend/package.json", "frontend/package-lock.json", "docs/architecture/구조_설명.md",
    "scripts/render_synthetic_screens.py",
]
EXCLUDED = [
    "docs/audit/01_근거원천_스팸안내서8차.md", "backend/storage/app.db", "docs/metrics/snapshots/after46/general_consent.png.json",
    "tests/fixtures/real/general_consent.png", "tests/fixtures/real/README.md", "tests/fixtures/candidates/review_sheets/blind_x.csv",
    "tests/fixtures/candidates/web_cs_signup_01.png", "docs/collection/평가용_판정채우기안_2026-11-22.md", "frontend/dist/assets/index.js",
    "frontend/node_modules/react/index.js", "frontend/index.html", "frontend/vite.config.ts", "docs/audit_prep/AUDIT_INSTRUCTIONS.md", "docs/audit_prep/KNOWN_LIMITATIONS.md",
    "docs/architecture/measurements.csv",
    "backend/.env", "seed_data/credentials.json", "docs/privacy_compliance_rulebook_v1.0.md", "backend/templates/logo.jpg", "tests/fixtures/sample.json",
]


@pytest.mark.parametrize("path", INCLUDED)
def test_AUDIT_PACK_SCOPE_included(path):
    chosen, _ = pack.select([path])
    assert [p for p, _ in chosen] == [path]


@pytest.mark.parametrize("path", EXCLUDED)
def test_AUDIT_PACK_SCOPE_excluded(path):
    chosen, _ = pack.select([path])
    assert chosen == []


def test_AUDIT_PACK_SCOPE_check_function_statuses_only_emitted():
    engine = '\ndef _check_a(view):\n    if x["status"] in ("violation",):\n        return [_issue("deficient", "r", [])]\n\ndef _check_b(view):\n    return []\n\nREG = {\n    "a": _check_a,\n    "b": _check_b,\n}\n'
    assert pack.check_function_statuses(engine) == {"a": {"deficient"}, "b": set()}


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


def test_AUDIT_PACK_SYNTHETIC_only_listed_images():
    synthetic = {"synthetic/standard.png": hashlib.sha256(PNG).hexdigest()}
    assert pack.foreign_images([("synthetic/standard.png", PNG), ("README.md", b"text")], synthetic) == []
    # 목록 밖 이미지(실제 캡처처럼), 확장자를 바꾼 이미지, 같은 경로인데 바이트가 다른 이미지
    assert pack.foreign_images([("tests/fixtures/real/a.png", PNG)], synthetic) == ["tests/fixtures/real/a.png"]
    assert pack.foreign_images([("docs/notes.txt", b"\xff\xd8\xff\xe0rest")], synthetic) == ["docs/notes.txt"]
    assert pack.foreign_images([("synthetic/standard.png", PNG + b"x")], synthetic) == ["synthetic/standard.png"]
    assert pack.foreign_images([("x.webp", b"RIFF\x00\x00\x00\x00WEBPVP8 ")], {}) == ["x.webp"]


# 이 파일 자체도 묶음에 들어가므로 경로 문자열을 리터럴로 쓰지 않고 조각으로 만든다(로컬 경로 검사에 걸리지 않게).
DRIVE, USERS = "C" + ":", "Users"


@pytest.mark.parametrize("sep", ["\\", "/"])
def test_AUDIT_PACK_HOME_replaced_and_checked(sep):
    home = sep.join([DRIVE, USERS, "someone"])
    variants = pack.home_variants(home)
    back, fwd, esc = "\\".join([DRIVE, USERS, "someone"]), "/".join(["c:", "users", "someone"]), "\\\\".join([DRIVE, USERS, "someone"])
    bash = "/".join(["", "c", USERS, "someone"])
    text = f"a {back}\\x b {fwd}/y c {bash}/z d \"{esc}\\\\w\"".encode("utf-8")
    replaced = pack.replace_home(text, variants)
    assert b"someone" not in replaced and replaced.count(pack.USER_HOME.encode()) == 4
    assert pack.local_paths([("f", replaced)]) == []
    # 다른 사용자·다른 OS 홈은 치환되지 않고 검사에 걸린다
    other = "\\".join(["D" + ":", USERS, "other", "x"]) + " " + "/".join(["", "home", "bob", "y"]) + " " + "/".join(["", USERS, "al", "z"])
    assert len(pack.local_paths([("f", pack.replace_home(other.encode("utf-8"), variants))])) == 3
    assert pack.replace_home(b"\xff\xfe binary", variants) == b"\xff\xfe binary"


# AUDIT-PACK-ANCHOR(2026-12-12 사용자 결정 — 3차 보안 점검): 캡처 이름 단서와 계측값(ΔE·L*·대비비·px·소수 둘째 자리 이상·'a/b =')이 같은 줄에
# 있으면 묶음 안에서 이름을 '한 캡처'로 바꾸고, 남으면 묶음 생성을 실패시킨다. 이름 단서 = 전체 이름·고유 토큰·한글 표기(이 테스트는 가짜 이름).
TERMS = ["web_fakebrand_partner_01", "fakebrand", "가짜브랜드"]


@pytest.mark.parametrize("line", [
    "색 강조가 아닌 줄 최대 ΔE 41.05(web_fakebrand_partner_01)",      # 전체 이름 + ΔE
    "fakebrand 상태바 0~103px(폭 1080의 0.095)",                       # 토큰 + px
    "가짜브랜드 캡처 글자 L* 56.6, 대비비 3.53",                        # 한글 표기 + L*·대비비
    "크기비 11/13 = 0.846 — web_fakebrand_partner_01.png '제공하는 항목'",  # 비율
])
def test_AUDIT_PACK_ANCHOR_scrubbed_and_checked(line):
    pattern = pack.anchor_pattern(TERMS)
    data = f"머리 줄\n{line}\n끝 줄".encode("utf-8")
    assert pack.anchor_lines([("f", data)], pattern) == [("f", 2)]
    scrubbed = pack.scrub_anchors(data, pattern)
    assert pack.anchor_lines([("f", scrubbed)], pattern) == []
    assert pack.ANCHOR_REPLACEMENT in scrubbed.decode("utf-8") and "fakebrand" not in scrubbed.decode("utf-8").lower() and "가짜브랜드" not in scrubbed.decode("utf-8")


@pytest.mark.parametrize("line", [
    "web_fakebrand_partner_01 블록 1 CMN-03-02 적합",          # 계측값 없음 — 이름 그대로
    "패턴 1.0.81 — web_fakebrand_partner_01 재검토(2026-12-11)",  # 버전·날짜는 계측값이 아님
    "fakebrandish 0.846",                                       # 토큰 경계 밖(다른 단어)
])
def test_AUDIT_PACK_ANCHOR_leaves_other_lines(line):
    pattern = pack.anchor_pattern(TERMS)
    assert pack.scrub_anchors(line.encode("utf-8"), pattern) == line.encode("utf-8")
    assert pack.anchor_lines([("f", line.encode("utf-8"))], pattern) == []


def test_AUDIT_PACK_ANCHOR_terms_from_names():
    files = {
        "tests/fixtures/real/judgments.yaml": "captures:\n  web_fakebrand_partner_01.png:\n    split: dev\n  mobile_other_signup:\n    pages:\n    - file: mobile_other_signup_01.png\n".encode("utf-8"),
        "tests/fixtures/candidates/README.md": "| `web_fakebrand_partner_01.png` | 가짜브랜드 제휴 동의 C99 | 2026 |\n".encode("utf-8"),
        "backend/data/regex_patterns.yaml": "동의: x\n제휴: y\n".encode("utf-8"),
        "backend/data/privacy_compliance_rule_catalog_v1.1.json": b"{}",
    }
    terms = pack.capture_terms(lambda path: files[path], [*files, "tests/fixtures/candidates/mobile_third_alert_01.png"])
    assert {"web_fakebrand_partner_01", "mobile_other_signup", "mobile_other_signup_01", "mobile_third_alert_01", "fakebrand", "other", "third", "가짜브랜드"} <= set(terms)
    assert not {"web", "mobile", "partner", "signup", "alert", "01", "동의", "제휴"} & set(terms)
