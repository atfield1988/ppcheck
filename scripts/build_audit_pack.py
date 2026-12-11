r"""감사 묶음(외부 감사자용) 만들기 — 저장소 밖 <USER_HOME>\ppcheck_audit\pack_<커밋 앞 7자리>.zip (2026-12-02 사용자 지시, 2026-12-11 결정 ③·⑥으로 확장).

파일은 작업 트리가 아니라 기준 커밋(기본: 태그 audit-base-2026-12c)에서 `git show` 로 읽는다. 그래서 묶음 내용은 기준 커밋과 같고,
작업 트리에 커밋하지 않은 변경이 섞이지 않는다. zip 항목은 경로순·고정 시각(1980-01-01)이라 같은 커밋이면 같은 바이트가 나온다.

묶음 안: 포함 파일(원래 경로 그대로, 사용자 홈 경로는 <USER_HOME> 으로 치환) + AUDIT_MANIFEST.md(기준 커밋·버전·파일 SHA-256·제외 목록·자동 점검·
보안 점검 기록) + AUDIT_INSTRUCTIONS.md(지시서, docs/audit_prep/) + RULE_LEDGER.csv(규칙 대장, 자동 생성) + synthetic/(저장소 글꼴로 그린 합성 화면,
기준 커밋의 scripts/render_synthetic_screens.py 로 생성). 묶음 밖 첨부: 수용한 한계 목록·CMN-2-001 실측 문서(같은 폴더에 ATTACH_*).
docs/audit/ 는 넣지 않는다(독립성). 실제 캡처 이미지는 넣지 않는다 — 묶음 속 이미지가 모두 합성 생성 목록(같은 SHA-256)에 있지 않으면 실패한다.
치환 뒤 로컬 경로가 하나라도 남으면 실패한다. 코드·규칙은 바꾸지 않는다.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REF = "audit-base-2026-12c"
DEFAULT_OUT_DIR = Path.home() / "ppcheck_audit"
USER_HOME = "<USER_HOME>"
# 묶음 밖 첨부(2026-12-11 결정 ⑥·⑤): (기준 커밋 안 경로, 묶음 옆에 둘 파일 이름)
# 2026-12-12 사용자 결정: 실제 캡처 계측표·CMN-2-001 대비 실측은 재식별 위험 대비 효익이 낮아 외부 감사에서 뺀다(가명 작업 중지). 첨부는 수용한 한계 목록 하나.
ATTACHMENTS = [("docs/audit_prep/KNOWN_LIMITATIONS.md", "ATTACH_KNOWN_LIMITATIONS.md")]
INSTRUCTIONS = "docs/audit_prep/AUDIT_INSTRUCTIONS.md"
SECURITY_CHECK = "docs/audit_prep/SECURITY_CHECK.md"
FIXED_TIME = (1980, 1, 1, 0, 0, 0)
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff"}

# (규칙, 설명). 규칙은 경로 접두어(폴더는 '/'로 끝남) 또는 정확한 경로.
INCLUDE = [
    ("CLAUDE.md", "프로젝트 지침·확정 판정 기준"),
    ("TASKS.md", "작업 목록·로드맵"),
    ("docs/meetings/decisions.md", "결정 기록"),
    ("docs/reviews/", "판정 기준 검토 문서(근거 대조)"),
    ("seed_data/", "카탈로그 원본·ISMS-P 매핑·세부점검항목 엑셀·카탈로그 버전 장부·색인 CSV"),
    ("backend/data/", "regex_patterns.yaml·thresholds.yaml·report_client.yaml·빌드된 카탈로그"),
    ("backend/app/", "규칙 엔진·라우터·슬롯·파이프라인·레이아웃·강조 계측 코드(+ OCR 없는 테스트 실행에 필요한 API·DB 계층)"),
    ("backend/templates/", "양호 HTML·보고서 템플릿(HTML 생성 테스트 실행용)"),
    ("backend/models/manifest.json", "OCR 모델 파일 SHA-256(ocr_model_version 원천, 모델 바이너리는 없음)"),
    ("backend/requirements.txt", "백엔드 의존성(== 고정)"),
    ("pyproject.toml", "pytest 설정"),
    ("tests/", "테스트 코드(.py)"),
    ("tests/fixtures/real/judgments.yaml", "검수 판정(정답) — 개발용·평가용"),
    ("tests/fixtures/fonts/", "합성 테스트 이미지용 글꼴(OFL)·라이선스 안내"),
    ("docs/metrics/accuracy_report.md", "정확도 지표 보고서"),
    ("docs/metrics/history.md", "버전별 지표·변경 기록"),
    ("docs/openapi.yaml", "API 계약(테스트가 앱 경로와 대조)"),
    ("docs/architecture/", "구조 설명·임계값 근거 목록"),
    ("frontend/src/", "검수 화면 소스 — API 계약·안내 표시 대조용 참고(화면 감사는 2차)"),
    ("frontend/package.json", "프런트엔드 의존성"),
    ("frontend/package-lock.json", "프런트엔드 의존성 고정(의존성 점검용)"),
    ("scripts/", "카탈로그 빌드(import_isms_p_xlsx.py)·판정표·지표·합성 화면 스크립트(.py)"),
]
# (규칙, 이유). 포함 규칙보다 먼저 적용한다.
EXCLUDE = [
    ("docs/audit/", "내부 감사 결론(감사자 독립성 — 내부 결론을 먼저 보지 않게)"),
    ("backend/storage/", "업로드 캡처·분석 DB·생성 HTML — 실제 개인정보가 있을 수 있음"),
    ("docs/metrics/snapshots/", "캡처에서 나온 OCR 원문(블록 제목·강조 측정 행) — 개인정보가 들 수 있음"),
    ("tests/fixtures/candidates/", "판정 대기 캡처와 그 판정표(OCR 원문·도구 사유 포함)"),
    ("tests/fixtures/real/", "실제 캡처 이미지와 README(judgments.yaml 만 포함)"),
    ("docs/collection/", "수집·판정 채우기 작업 문서(고객사 점검결과 보고서 내용 인용)"),
    ("docs/architecture/measurements.csv", "실제 캡처 계측표 — 재식별 위험 대비 효익이 낮아 외부 감사에서 뺌(2026-12-12 사용자 결정)"),
    ("docs/audit_prep/", "지시서·첨부 원본 — 지시서는 묶음 맨 위 AUDIT_INSTRUCTIONS.md 로, 수용한 한계 목록은 묶음 밖 첨부, 보안 점검은 매니페스트에"),
    ("frontend/dist/", "빌드 산출물(소스맵 포함 가능)"),
    ("frontend/node_modules/", "의존성 설치 폴더"),
    ("scripts/windows/", "설치·실행 배치 파일 — 감사 범위 밖"),
]
EXCLUDE_NOTES = [
    ("실제 캡처 이미지 전부(png·jpg 등 — 저장소 글꼴로 그린 합성 화면 synthetic/ 만 포함)", "캡처에 실제 개인정보가 있을 수 있음, 고객사 화면(2026-12-11 결정 ③)"),
    ("frontend 의 그 밖의 파일(index.html·설정 파일)", "요청 목록 밖(2026-12-11 결정 ⑥: src + package.json + lock)"),
    ("참조 폴더 원문(안내서 PDF·KISA 이미지·ISMS-P 안내서)", "저장소에 없음. 감사자가 공식 출처에서 직접 확보"),
    ("고객사 점검결과 보고서(pptx)", "저장소에 없음. 고객사 자료"),
    (".env·자격증명·.claude/settings.local.json", "저장소 추적 대상 아님(있으면 경로 규칙으로 빠짐)"),
    ("OCR 모델 바이너리(backend/models/*.onnx)", "저장소 추적 대상 아님. manifest.json 의 SHA-256 으로 대조"),
    ("docs/ 의 그 밖의 문서(규칙집·회의록 등)", "요청 목록 밖"),
]
SECRET_NAME = re.compile(r"(^|/)(\.env(\..*)?|.*credential.*|.*secret.*|settings\.local\.json|.*\.pem|.*\.key|id_rsa.*)$", re.IGNORECASE)
CITE = re.compile(r"(?:「[^」]{2,40}」\s?)?(?:정보통신망법|전자상거래법|시행령|표준 개인정보 보호지침|고시|법)\s?제\d+조(?:의\d+)?(?:제\d+항)?(?:제\d+호)?(?:[가-하]목)?")
STATUS_WORDS = ["violation", "deficient", "needs_review", "conforming", "not_applicable"]
IMAGE_MAGIC = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF87a", b"GIF89a", b"BM", b"II*\x00", b"MM\x00*")
# 치환 뒤에도 남은 로컬 경로(드라이브 경로의 Users, Git Bash 형태, macOS·리눅스 홈)
LOCAL_PATH = re.compile(r"(?i)(?<![A-Za-z])[A-Z]:(?:\\\\|\\|/)+Users(?:\\\\|\\|/)+|(?<![\w.])/[a-z]/Users/|(?<![\w.])/(?:home|Users)/[A-Za-z][\w.-]*")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<!\d)(?:01[016789]|02|0[3-6][1-5]|070|1[5-9]\d{2})[-. ]?\d{3,4}[-. ]?\d{4}(?!\d)")
TOKEN = re.compile(r"(?:sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|xox[abp]-[A-Za-z0-9-]{10,})")


# 이름이 붙은 수치 닻(2026-12-12 사용자 결정 — 3차 보안 점검): 캡처 이름(또는 그 단서)과 계측값이 같은 줄에 있으면 이름을 '한 캡처'로 바꾼다.
ANCHOR_REPLACEMENT = "한 캡처"
# 계측값: ΔE·L*·대비비·px 수치, 소수 둘째 자리 이상(버전 1.0.81 의 '0.81' 처럼 앞이 '.' 인 것은 뺌), 'a/b =' 비율
MEASURE = re.compile(r"ΔE(?:76)?\s*[=:≈]?\s*\d|L\*\s*[=:≈]?\s*\d|대비비\s*\d|\d+(?:\.\d+)?\s*px(?![A-Za-z])|(?<![\d.])\d+\.\d{2,}(?![\d.])|(?<!\d)\d+/\d+\s*=")
# 캡처 이름 토큰 중 일반 영어 단어(이름 단서가 아님)
GENERIC_TOKENS = {"web", "mobile", "paper", "signup", "marketing", "consent", "partner", "member", "membership", "thirdparty", "collect", "notice", "info", "form",
                  "table", "list", "screen", "general", "user", "unique", "trial", "apply", "brand", "profile", "beauty", "fashion", "special", "order", "event",
                  "receipt", "inquiry", "report", "account", "refund", "restock", "alert", "exchange", "required", "modal", "worker", "vendor", "employee",
                  "spouse", "passport", "insurance", "voc", "guide2025", "cs", "id", "kt"}
# 수집 기록 '출처' 칸의 한글 일반어(서비스를 가리키지 않음)
GENERIC_KOREAN = {"국내", "대표", "동의내역", "모달", "모바일", "문단", "배우자", "뷰티", "브랜드사", "상품상세", "서식", "서식형", "신청서", "업무지원", "연동",
                  "우측", "좌측", "이용동의", "제보", "패션", "프로필", "항공", "호텔", "환전", "임직원", "여권정보", "환불계좌", "신세계면세점"}
# 영문 이름 토큰의 한글 표기(출처 칸에는 다른 꼴로만 있는 것)
TOKEN_KOREAN = {"kakao": "카카오", "chanel": "샤넬", "cathay": "캐세이", "aladin": "알라딘", "shinhan": "신한", "singapore": "싱가포르", "uplus": "유플러스",
                "josun": "조선호텔", "sgi": "서울보증", "smilepay": "스마일페이", "ssgpoint": "신세계포인트", "cjone": "씨제이원", "beautypoint": "뷰티포인트",
                "hotline": "핫라인", "wedding": "웨딩"}


def capture_terms(read, paths: list[str]) -> list[str]:
    """기준 커밋에서 뽑은 캡처 이름 단서(긴 것부터): judgments.yaml 판정 단위·장 파일, tests/fixtures/real·candidates 의 이미지 파일 이름,
    그 이름의 고유 토큰(GENERIC_TOKENS 제외)과 한글 표기, 수집 기록 README '출처' 칸의 한글 고유어(규칙 어휘·GENERIC_KOREAN 제외)."""
    judgments = yaml.safe_load(read("tests/fixtures/real/judgments.yaml")).get("captures", {})
    names = set(judgments)
    for entry in judgments.values():
        names |= {page["file"] if isinstance(page, dict) else str(page) for page in entry.get("pages", []) or []}
    names |= {path.rsplit("/", 1)[-1] for path in paths if path.startswith(("tests/fixtures/real/", "tests/fixtures/candidates/")) and Path(path).suffix.lower() in IMAGE_SUFFIXES}
    stems = {re.sub(r"\.(png|jpe?g)$", "", name, flags=re.IGNORECASE) for name in names}
    tokens = {token for stem in stems for token in stem.split("_") if len(token) >= 3 and not token.isdigit() and token not in GENERIC_TOKENS}
    vocab = read("backend/data/regex_patterns.yaml").decode("utf-8") + read("backend/data/privacy_compliance_rule_catalog_v1.1.json").decode("utf-8")
    korean = set()
    for readme in ("tests/fixtures/candidates/README.md", "tests/fixtures/real/README.md"):
        if readme in paths:
            for row in read(readme).decode("utf-8").splitlines():
                if row.startswith("| `") and row.count("|") > 3:
                    korean |= {word for word in re.findall(r"[가-힣]{2,}", row.split("|")[2]) if word not in vocab and word not in GENERIC_KOREAN}
    korean |= {TOKEN_KOREAN[token] for token in tokens if token in TOKEN_KOREAN}
    return sorted(stems | {name for name in names} | tokens | korean, key=lambda term: (-len(term), term))


def anchor_pattern(terms: list[str]) -> re.Pattern[str]:
    parts = [re.escape(term) if re.search(r"[가-힣]", term) else rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])" for term in terms]
    return re.compile("|".join(parts), re.IGNORECASE)


def scrub_anchors(data: bytes, pattern: re.Pattern[str]) -> bytes:
    """UTF-8 텍스트의 줄마다, 캡처 이름 단서와 계측값이 함께 있으면 단서를 '한 캡처'로 바꾼다. 원천 파일은 그대로(묶음 안 바이트만)."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    lines = text.split("\n")
    out = [pattern.sub(ANCHOR_REPLACEMENT, line) if MEASURE.search(line) and pattern.search(line) else line for line in lines]
    return "\n".join(out).encode("utf-8")


def anchor_lines(entries: list[tuple[str, bytes]], pattern: re.Pattern[str]) -> list[tuple[str, int]]:
    """캡처 이름 단서와 계측값이 같은 줄에 남은 곳(파일, 줄 번호)."""
    found = []
    for path, data in entries:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        found += [(path, number) for number, line in enumerate(text.split("\n"), start=1) if MEASURE.search(line) and pattern.search(line)]
    return found


def home_variants(home: str) -> list[str]:
    """사용자 홈 경로의 표기 변형(역슬래시·슬래시·이스케이프된 역슬래시·Git Bash /c/…). 긴 것부터."""
    home = home.rstrip("\\/")
    parts = re.split(r"[\\/]+", home)
    variants = {"\\".join(parts), "/".join(parts), "\\\\".join(parts)}
    if re.match(r"^[A-Za-z]:$", parts[0]):
        variants.add("/" + parts[0][0].lower() + "/" + "/".join(parts[1:]))
    return sorted(variants, key=len, reverse=True)


def replace_home(data: bytes, variants: list[str]) -> bytes:
    """UTF-8 텍스트이면 사용자 홈 경로를 <USER_HOME> 으로 바꾼다(대소문자 무시). 텍스트가 아니면 그대로."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    for variant in variants:
        text = re.sub(re.escape(variant), USER_HOME.replace("\\", "\\\\"), text, flags=re.IGNORECASE)
    return text.encode("utf-8")


def local_paths(entries: list[tuple[str, bytes]]) -> list[tuple[str, str]]:
    found = []
    for path, data in entries:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        found += [(path, match.group(0)) for match in LOCAL_PATH.finditer(text)]
    return found


def is_image(path: str, data: bytes) -> bool:
    return Path(path).suffix.lower() in IMAGE_SUFFIXES or data.startswith(IMAGE_MAGIC) or (data[:4] == b"RIFF" and data[8:12] == b"WEBP")


def foreign_images(entries: list[tuple[str, bytes]], synthetic: dict[str, str]) -> list[str]:
    """합성 생성 목록(묶음 안 경로 → SHA-256)에 같은 SHA-256 으로 없는 이미지(확장자 또는 매직 바이트로 판별)."""
    return [path for path, data in entries if is_image(path, data) and synthetic.get(path) != hashlib.sha256(data).hexdigest()]


def render_synthetic(commit: str) -> tuple[dict[str, bytes], dict[str, dict]]:
    """기준 커밋을 임시 폴더에 풀고 그 커밋의 scripts/render_synthetic_screens.py 로 합성 화면을 그린다. 스크립트가 없는 커밋이면 빈 목록."""
    with tempfile.TemporaryDirectory(prefix="ppcheck-pack-") as temp:
        tree, out = Path(temp) / "tree", Path(temp) / "out"
        tree.mkdir()
        with tarfile.open(fileobj=io.BytesIO(git("archive", "--format=tar", commit))) as archive:
            archive.extractall(tree, filter="data")
        script = tree / "scripts" / "render_synthetic_screens.py"
        if not script.is_file():
            return {}, {}
        subprocess.run([sys.executable, str(script), "--out", str(out)], check=True, capture_output=True, cwd=tree)
        index = json.loads((out / "SYNTHETIC_INDEX.json").read_text(encoding="utf-8"))
        images = {meta["file"]: (out / f"{name}.png").read_bytes() for name, meta in index.items()}
        for name, meta in index.items():
            assert hashlib.sha256(images[meta["file"]]).hexdigest() == meta["sha256"], name
        return images, index


def scan(entries: list[tuple[str, bytes]]) -> dict[str, int]:
    """자동 점검 건수(사람 점검의 보조). 메일·전화번호 형태는 합성 값·버전 표기도 센다 — 값은 매니페스트에 적지 않는다."""
    counts = Counter()
    for path, data in entries:
        if is_image(path, data):
            counts["이미지"] += 1
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            counts["텍스트가 아닌 파일"] += 1
            continue
        counts["메일 형태"] += len(EMAIL.findall(text))
        counts["전화번호 형태"] += len(PHONE.findall(text))
        counts["토큰·개인키 형태"] += len(TOKEN.findall(text))
        counts["로컬 경로"] += len(LOCAL_PATH.findall(text))
        counts[f"{USER_HOME} 치환 자리"] += text.count(USER_HOME)
    return counts


def git(*args: str) -> bytes:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True).stdout


def matches(path: str, rule: str) -> bool:
    return path.startswith(rule) if rule.endswith("/") else path == rule


def select(paths: list[str]) -> tuple[list[tuple[str, str]], Counter]:
    chosen, dropped = [], Counter()
    for path in paths:
        reason = next((why for rule, why in EXCLUDE if matches(path, rule)), None)
        if path == "tests/fixtures/real/judgments.yaml":
            reason = None
        if reason is None and Path(path).suffix.lower() in IMAGE_SUFFIXES:
            reason = "이미지"
        if reason is None and SECRET_NAME.search(path):
            reason = "자격증명 형태의 파일명"
        if reason is not None:
            dropped[reason] += 1
            continue
        why = next((why for rule, why in sorted(INCLUDE, key=lambda item: -len(item[0])) if matches(path, rule)), None)
        if why is None:
            continue
        if path.startswith(("tests/", "scripts/")) and not path.endswith(".py") and why in ("테스트 코드(.py)", INCLUDE[-1][1]):
            dropped["목록 밖 비코드 파일(tests·scripts)"] += 1
            continue
        chosen.append((path, why))
    return chosen, dropped


def engine_version_at(read) -> str:
    """기준 커밋 파일로 계산한 engine_version(S6-02, 2026-12-11 결정 ④ — 기록만, result_hash 미포함). 계산식·파일 목록은 backend/app/config.py 와 같다."""
    sys.path.insert(0, str(ROOT / "backend"))
    from app.config import ENGINE_FILES, engine_version

    try:
        return engine_version(files=ENGINE_FILES, read=lambda rel: read(f"backend/{rel}"))
    except subprocess.CalledProcessError:
        return "계산 불가(엔진 파일 목록이 이 커밋과 다름)"


def versions(read) -> dict[str, str]:
    patterns = yaml.safe_load(read("backend/data/regex_patterns.yaml"))
    thresholds = yaml.safe_load(read("backend/data/thresholds.yaml"))
    catalog = json.loads(read("backend/data/privacy_compliance_rule_catalog_v1.1.json"))
    mapping = yaml.safe_load(read("seed_data/rule_isms_p_mapping.yaml"))
    manifest = json.loads(read("backend/models/manifest.json"))
    digest = hashlib.sha256(json.dumps(manifest.get("files", {}), sort_keys=True).encode("utf-8")).hexdigest()[:12]  # ocr_provider._model_version 과 같은 계산
    importer = read("scripts/import_isms_p_xlsx.py").decode("utf-8")
    catalog_const = re.search(r'^CATALOG_VERSION = "([^"]+)"', importer, re.M).group(1)
    assert catalog_const == catalog["catalog_version"], "빌드된 카탈로그와 CATALOG_VERSION 이 다름"
    assert str(mapping["version"]) == str(catalog["isms_p_mapping"]["version"]), "매핑 파일과 카탈로그의 매핑 버전이 다름"
    openapi = yaml.safe_load(read("docs/openapi.yaml"))
    return {
        "rule_version": catalog["catalog_version"],
        "pattern_version": str(patterns["version"]),
        "threshold_version": str(thresholds["version"]),
        "ocr_model_version": f"rapidocr-{manifest.get('rapidocr', '?')}/onnxruntime-{manifest.get('onnxruntime', '?')}/PP-OCRv5-korean-mobile/{digest}",
        "mapping_version": str(mapping["version"]),
        "(기록) engine_version": engine_version_at(read),
        "(참고) API": str(openapi["info"]["version"]),
        "(참고) 매핑 검토 상태": str(mapping.get("status_label", "")),
    }


def collect(node, key: str) -> list:
    out = []
    if isinstance(node, dict):
        for k, v in node.items():
            if k == key and isinstance(v, (str, list)):
                out.extend(v if isinstance(v, list) else [v])
            out.extend(collect(v, key))
    elif isinstance(node, list):
        for v in node:
            out.extend(collect(v, key))
    return out


def strings(node) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, dict):
        return [s for v in node.values() for s in strings(v)]
    if isinstance(node, list):
        return [s for v in node for s in strings(v)]
    return []


def check_function_statuses(engine: str) -> dict[str, set[str]]:
    """rule_engine.py 의 점검 등록표("type": _check_x)와 함수 본문이 내는 상태(_issue("deficient", …)·"status": "…" 리터럴). 근사."""
    registry = dict(re.findall(r'"([a-z_]+)": (_check_[a-z_]+),', engine))
    bodies = dict(re.findall(r"\ndef (_check_[a-z_]+)\(.*?\n(.*?)(?=\ndef |\Z)", engine, re.S))
    emitted = re.compile(r'_issue\(\s*"([a-z_]+)"|"status":\s*"([a-z_]+)"')
    return {kind: {word for match in emitted.finditer(bodies.get(func, "")) for word in match.groups() if word in STATUS_WORDS} for kind, func in registry.items()}


def observed_statuses(read, commit_paths: list[str]) -> dict[str, set[str]]:
    """가장 최근 스냅숏(판정 단위 전체의 finding 상태)에서 규칙마다 실제로 나온 상태."""
    labels = sorted({p.split("/")[3] for p in commit_paths if p.startswith("docs/metrics/snapshots/") and p.endswith(".json") and p.count("/") == 4},
                    key=lambda name: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", name)])
    latest = next((name for name in reversed(labels) if name.startswith("after")), None)
    seen: dict[str, set[str]] = {}
    for path in commit_paths:
        if latest and path.startswith(f"docs/metrics/snapshots/{latest}/") and path.endswith(".json"):
            for finding in json.loads(read(path)).get("findings", []):
                seen.setdefault(finding["rule_id"], set()).add(finding["status"])
    return seen


def ledger(read, test_files: dict[str, str], commit_paths: list[str]) -> str:
    catalog = json.loads(read("backend/data/privacy_compliance_rule_catalog_v1.1.json"))
    checks_all = yaml.safe_load(read("backend/data/regex_patterns.yaml")).get("rule_checks", {})
    decisions = read("docs/meetings/decisions.md").decode("utf-8").splitlines()
    judgments = yaml.safe_load(read("tests/fixtures/real/judgments.yaml")).get("captures", {})
    rows_by_rule: dict[str, Counter] = {}
    for entry in judgments.values():
        dataset = "dev" if entry.get("split") == "dev" else ("holdout_analysed" if entry.get("analysed") else "holdout_unused")
        for row in entry.get("expect", []):
            rows_by_rule.setdefault(row["rule"], Counter())[dataset] += 1
    rules = [rule for key in ("common_rules", "case_rules", "cross_cutting_rules") for rule in catalog[key]]
    code_statuses = check_function_statuses(read("backend/app/services/rule_engine.py").decode("utf-8"))
    seen = observed_statuses(read, commit_paths)
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(["규칙 ID", "Case", "제목", "적용 대상(카탈로그)", "적합 조건(카탈로그)", "위반 조건(카탈로그)", "automation_level", "rule_class",
                     "rule_checks 점검 목록(type)", "낼 수 있는 상태(rule_checks 값 + 점검 함수 리터럴 + 최근 스냅숏 관측, 근사)", "최근 스냅숏에서 실제로 나온 상태", "법적 근거(카탈로그 legal_basis)", "사유·cite 에 인용된 조문",
                     "ISMS-P 코드(기본)", "ISMS-P 조건부 코드", "관련 결정(decisions.md 날짜)", "테스트 파일", "판정 행 수: 개발용", "판정 행 수: 회귀(원인 분석에 쓴 평가용)", "판정 행 수: 미사용 평가용"])
    for rule in sorted(rules, key=lambda item: item["rule_id"]):
        rid = rule["rule_id"]
        spec = checks_all.get(rid)
        if spec is None:
            check_types = "(정의 없음 — 적용 시 확인필요)"
            statuses = "; ".join(sorted({"needs_review", "not_applicable"} | seen.get(rid, set()), key=STATUS_WORDS.index))
            cites = []
        else:
            check_types = "; ".join(sorted({str(check.get("type")) for check in spec.get("checks", []) if isinstance(check, dict)})) or "(점검 없음 — pass 상태만)"
            found = {value for value in collect(spec, "status") + collect(spec, "pass") if value in STATUS_WORDS} | {"not_applicable"}
            for check in spec.get("checks", []):
                if isinstance(check, dict):
                    found |= code_statuses.get(str(check.get("type")), set())
            found |= seen.get(rid, set())
            statuses = "; ".join(sorted(found, key=STATUS_WORDS.index))
            cites = sorted({m.group(0) for text in strings(spec) for m in CITE.finditer(text)})
        conditions = "; ".join(f"{json.dumps(c['when'], ensure_ascii=False, sort_keys=True)} → {', '.join(c['codes'])}" for c in rule.get("isms_p_conditions", []))
        dates = sorted({line.split("|")[1].strip() for line in decisions if line.startswith("| 20") and re.search(rf"(?<![A-Z0-9-]){re.escape(rid)}(?![0-9])", line)})
        tests = sorted(path for path, text in test_files.items() if re.search(rf"(?<![A-Z0-9-]){re.escape(rid)}(?![0-9])", text))
        counts = rows_by_rule.get(rid, Counter())
        writer.writerow([rid, rule.get("parent_id", ""), rule["title"], rule.get("applicability", ""), rule.get("pass_conditions", ""), " / ".join(rule.get("violation_conditions", [])),
                         rule["automation_level"], rule.get("rule_class", ""), check_types, statuses, "; ".join(sorted(seen.get(rid, set()), key=STATUS_WORDS.index)), rule.get("legal_basis", ""), "; ".join(cites),
                         ", ".join(rule.get("isms_p_controls", [])) or "(없음 — 법령 점검만)", conditions, ", ".join(dates), ", ".join(tests),
                         counts["dev"], counts["holdout_analysed"], counts["holdout_unused"]])
    return "\ufeff" + buffer.getvalue()


def manifest_text(commit: str, ref: str, builder: str, vers: dict, files: list[tuple[str, str, int, str]], dropped: Counter, ledger_hash: str,
                  synthetic: dict[str, dict], counts: dict[str, int], replaced: list[str], security: str, attachments: list[tuple[str, str, str]]) -> str:
    lines = [
        "# AUDIT_MANIFEST — 개인정보 동의문 점검 도구 프로젝트 전체 감사 묶음(1차)",
        "",
        f"- 기준 커밋: `{commit}` (ref `{ref}`)",
        f"- 묶음 만든 스크립트: `scripts/build_audit_pack.py` (커밋 `{builder}`)",
        "- 파일은 기준 커밋에서 `git show` 로 읽었다(작업 트리의 미커밋 변경 없음). zip 항목은 경로순·고정 시각이라 같은 커밋이면 같은 바이트다.",
        f"- 사용자 홈 경로는 `{USER_HOME}` 로 바꿨다(2026-12-11 결정 ⑥). 캡처 이름 단서와 계측값(ΔE·L*·대비비·px·소수 둘째 자리 이상·비율)이 같은 줄에 있으면 "
        f"이름을 '{ANCHOR_REPLACEMENT}'로 바꿨다(2026-12-12 — 실제 캡처 수치와 이름의 연결 방지). 바꾼 파일 {len(replaced)}개 — 아래 파일 목록의 SHA-256 은 바꾼 뒤의 바이트다"
        "(기준 커밋의 같은 파일과 다를 수 있음). 바꾼 줄은 주석·문서·표뿐이며 코드 동작은 같다.",
        "- **감사 지시는 `AUDIT_INSTRUCTIONS.md`** 에 있다(범위·분담·규칙·결과 형식).",
        "",
        "## 결정론 버전과 기록 값",
        "",
        "| 항목 | 값 |",
        "| --- | --- |",
        *[f"| {key} | {value} |" for key, value in vers.items()],
        "",
        "## 감사자 안내",
        "",
        "- 안내서(개인정보 처리 통합 안내서 2025.7., ISMS-P 인증기준 안내서 2023.11.23., 불법스팸 방지 안내서 제8차 2026.11.)는 공식 출처에서 직접 확보한다. 저장소 규칙은 스팸 안내서 제8차 인쇄 쪽을 인용한다.",
        "- 내부 감사 문서(`docs/audit/`)는 독립성을 위해 넣지 않았다(문서 안에 그 경로를 가리키는 문구가 있어도 누락이 아니다). 룰셋 감사에서 받아들인 한계는 묶음 밖 첨부 `ATTACH_KNOWN_LIMITATIONS.md` 에 있다.",
        "- `RULE_LEDGER.csv` 는 편의용 자동 생성 표다. 원천(카탈로그·`backend/data/regex_patterns.yaml`·매핑·decisions.md·tests·judgments.yaml)과 다르면 원천을 따른다.",
        f"- `RULE_LEDGER.csv` SHA-256: `{ledger_hash}`",
        "",
        "## 합성 화면 이미지(synthetic/)",
        "",
        "- 실제 캡처는 넣지 않았다. 묶음 속 이미지는 모두 기준 커밋의 `scripts/render_synthetic_screens.py` 가 저장소 글꼴(`tests/fixtures/fonts/NanumGothic-Regular.ttf`)로 그린 합성 화면이며, "
        "묶음을 만들 때 이미지(확장자 또는 매직 바이트)가 아래 목록에 같은 SHA-256 으로 없으면 실패하도록 검사했다.",
        "",
        "| 묶음 안 경로 | 생성 함수 | SHA-256 |",
        "| --- | --- | --- |",
        *[f"| `{meta['file']}` | `{meta['generator']}` | `{meta['sha256']}` |" for _, meta in sorted(synthetic.items())],
        "",
        "## 자동 점검(묶음을 만들 때마다 실행)",
        "",
        "| 항목 | 건수 | 판정 |",
        "| --- | ---: | --- |",
        f"| 합성 생성 목록에 없는 이미지 | 0 | 0 이 아니면 묶음 생성 실패 |",
        f"| 치환 뒤 남은 로컬 경로 | {counts.get('로컬 경로', 0)} | 0 이 아니면 묶음 생성 실패 |",
        "| 캡처 이름 단서와 계측값이 같은 줄 | 0 | 0 이 아니면 묶음 생성 실패 |",
        f"| 이미지(모두 합성) | {counts.get('이미지', 0)} | — |",
        f"| `{USER_HOME}` 치환 자리 | {counts.get(USER_HOME + ' 치환 자리', 0)} | — |",
        f"| 토큰·개인키 형태 | {counts.get('토큰·개인키 형태', 0)} | 0 이어야 함(사람 점검에서 확인) |",
        f"| 메일 주소 형태 | {counts.get('메일 형태', 0)} | 합성 값·버전 표기 포함 — 사람 점검에서 확인 |",
        f"| 전화번호 형태 | {counts.get('전화번호 형태', 0)} | 합성 값 포함 — 사람 점검에서 확인 |",
        f"| 텍스트가 아닌 파일 | {counts.get('텍스트가 아닌 파일', 0)} | 이미지·엑셀 등 |",
        "",
        "## 외부 전송 점검(security-engineer)",
        "",
        *(security.strip().splitlines() if security.strip() else ["- (아직 점검 전)"]),
        "",
        "## 묶음 밖 첨부",
        "",
        "| 파일 | 원본(기준 커밋) | SHA-256 |",
        "| --- | --- | --- |",
        *[f"| `{name}` | `{source}` | `{sha}` |" for name, source, sha in attachments],
        "",
        "## 묶음에 없어 감사자가 확인할 수 없는 것",
        "",
        "- 실제 캡처 화면과 그 OCR 결과·계측값, OCR 모델 바이너리(`backend/models/manifest.json` 해시로 판본만 확인). 비전 근거는 합성 화면뿐이다(실제 캡처 계측표·대비 실측은 재식별 위험 대비 효익이 낮아 뺐다, 2026-12-12).",
        "- `judgments.yaml` 정답과 도구 출력의 대조(지표 재계산), 실제 OCR 테스트(`@pytest.mark.ocr`) 실행 — 묶음에서는 `pytest -m \"not ocr\"` 로 돌린다.",
        "- 평가용 정답의 출처인 고객사 점검결과 보고서 원문과 '[캡처 밖 확인]' 사실, 근거 위치(bbox)·원문 인용이 화면의 어느 부분인지.",
        "",
        "## 포함 규칙",
        "",
        "| 경로 | 내용 |",
        "| --- | --- |",
        *[f"| `{rule}` | {why} |" for rule, why in INCLUDE],
        "",
        "## 제외 목록과 이유",
        "",
        "| 대상 | 이유 | 기준 커밋에서 빠진 파일 수 |",
        "| --- | --- | ---: |",
        *[f"| `{rule}` | {why} | {dropped.get(why, 0)} |" for rule, why in EXCLUDE],
        f"| 이미지 확장자(png·jpg 등) 전부 | 캡처·고객사 화면(합성 화면은 synthetic/ 에 따로) | {dropped.get('이미지', 0)} |",
        f"| 자격증명 형태의 파일명 | .env·credential·secret·key 등 | {dropped.get('자격증명 형태의 파일명', 0)} |",
        f"| tests·scripts 의 비코드 파일 | 요청 목록 밖 | {dropped.get('목록 밖 비코드 파일(tests·scripts)', 0)} |",
        *[f"| {what} | {why} | — |" for what, why in EXCLUDE_NOTES],
        "",
        f"## 파일 목록과 SHA-256 ({len(files)}개, 맨 위 파일·synthetic/ 제외)",
        "",
        "| 경로 | 바이트 | SHA-256 | 치환(홈 경로·이름 닻) |",
        "| --- | ---: | --- | --- |",
        *[f"| `{path}` | {size} | `{sha}` | {'예' if path in replaced else ''} |" for path, _, size, sha in files],
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ref", default=DEFAULT_REF, help="기준 커밋·태그(기본: audit-base-2026-12c)")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()
    out_dir = args.out_dir.resolve()
    if out_dir == ROOT or ROOT in out_dir.parents:
        raise SystemExit("묶음은 저장소 밖에 만든다")
    commit = git("rev-parse", f"{args.ref}^{{commit}}").decode().strip()
    builder = git("rev-parse", "HEAD").decode().strip()
    paths = sorted(p for p in git("ls-tree", "-r", "--name-only", "-z", commit).decode("utf-8").split("\0") if p)
    read = lambda path: git("show", f"{commit}:{path}")  # noqa: E731
    chosen, dropped = select(paths)
    vers = versions(read)
    variants = home_variants(str(Path.home()))
    original = {path: read(path) for path, _ in chosen}
    anchors = anchor_pattern(capture_terms(read, paths))
    contents = {path: scrub_anchors(replace_home(data, variants), anchors) for path, data in original.items()}
    replaced = sorted(path for path in contents if contents[path] != original[path])
    test_files = {path: data.decode("utf-8", errors="replace") for path, data in contents.items() if path.startswith("tests/") and path.endswith(".py")}
    ledger_bytes = scrub_anchors(replace_home(ledger(read, test_files, paths).encode("utf-8"), variants), anchors)
    instructions = scrub_anchors(replace_home(read(INSTRUCTIONS), variants), anchors) if INSTRUCTIONS in paths else b""
    security = scrub_anchors(replace_home(read(SECURITY_CHECK), variants), anchors).decode("utf-8") if SECURITY_CHECK in paths else ""
    images, index = render_synthetic(commit)
    attached = [(name, source, scrub_anchors(replace_home(read(source), variants), anchors)) for source, name in ATTACHMENTS if source in paths]
    body = [(path, contents[path]) for path, _ in chosen] + [("RULE_LEDGER.csv", ledger_bytes)] + ([("AUDIT_INSTRUCTIONS.md", instructions)] if instructions else []) + sorted(images.items())
    # 검사: 합성 목록 밖 이미지·남은 로컬 경로가 있으면 실패(2026-12-12 사용자 조건 1)
    synthetic = {meta["file"]: meta["sha256"] for meta in index.values()}
    foreign = foreign_images(body, synthetic)
    if foreign:
        raise SystemExit("합성 생성 목록에 없는 이미지: " + ", ".join(foreign))
    leftover = local_paths(body + [(name, data) for name, _, data in attached])
    if leftover:
        raise SystemExit("치환 뒤 로컬 경로가 남음: " + ", ".join(f"{path}" for path, _ in leftover[:10]))
    anchored = anchor_lines(body + [(name, data) for name, _, data in attached], anchors)
    if anchored:
        raise SystemExit("캡처 이름과 계측값이 같은 줄에 남음: " + ", ".join(f"{path}:{line}" for path, line in anchored[:10]))
    counts = scan(body)
    files = [(path, why, len(contents[path]), hashlib.sha256(contents[path]).hexdigest()) for path, why in chosen]
    attachments = [(name, source, hashlib.sha256(data).hexdigest()) for name, source, data in attached]
    manifest = manifest_text(commit, args.ref, builder[:7], vers, files, dropped, hashlib.sha256(ledger_bytes).hexdigest(), index, counts, replaced, security, attachments).encode("utf-8")
    if local_paths([("AUDIT_MANIFEST.md", manifest)]) or anchor_lines([("AUDIT_MANIFEST.md", manifest)], anchors):
        raise SystemExit("매니페스트에 로컬 경로 또는 이름이 붙은 수치가 남음")
    top = f"pack_{commit[:7]}"
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{top}.zip"
    entries = sorted(body + [("AUDIT_MANIFEST.md", manifest)])
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path, data in entries:
            info = zipfile.ZipInfo(f"{top}/{path}", date_time=FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, data)
    for name, _, data in attached:
        (out_dir / name).write_bytes(data)
    print(f"commit {commit} files {len(files)} images {len(images)} replaced {len(replaced)} dropped {sum(dropped.values())} -> {target} ({target.stat().st_size} bytes, sha256 {hashlib.sha256(target.read_bytes()).hexdigest()})")
    for name, _, sha in attachments:
        print(f"attach {out_dir / name} sha256 {sha}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
