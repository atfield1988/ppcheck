r"""룰셋 감사 묶음(외부 감사자용) 만들기 — 저장소 밖 C:\Users\user\ppcheck_audit\pack_<커밋 앞 7자리>.zip (2026-12-02 사용자 지시).

파일은 작업 트리가 아니라 기준 커밋(기본: 태그 audit-base-2026-12)에서 `git show` 로 읽는다. 그래서 묶음 내용은 기준 커밋과 같고,
작업 트리에 커밋하지 않은 변경이 섞이지 않는다. zip 항목은 경로순·고정 시각(1980-01-01)이라 같은 커밋이면 같은 바이트가 나온다.

묶음 안: 포함 파일(원래 경로 그대로) + AUDIT_MANIFEST.md(기준 커밋·버전 5종·파일 SHA-256·제외 목록·이미지 없이 확인할 수 없는 것)
+ RULE_LEDGER.csv(규칙 대장, 감사자 편의용 자동 생성 — 원천은 카탈로그·regex_patterns.yaml·매핑·decisions.md·tests·judgments.yaml).
docs/audit/ 는 넣지 않는다(감사자가 내부 결론을 먼저 보지 않게 — 독립성). 코드·규칙은 바꾸지 않는다.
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
import zipfile
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REF = "audit-base-2026-12"
DEFAULT_OUT_DIR = Path(r"C:\Users\user\ppcheck_audit")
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
    ("scripts/", "카탈로그 빌드(import_isms_p_xlsx.py)·판정표·지표 스크립트(.py)"),
]
# (규칙, 이유). 포함 규칙보다 먼저 적용한다.
EXCLUDE = [
    ("docs/audit/", "내부 감사 결론(감사자 독립성 — 내부 결론을 먼저 보지 않게)"),
    ("backend/storage/", "업로드 캡처·분석 DB·생성 HTML — 실제 개인정보가 있을 수 있음"),
    ("docs/metrics/snapshots/", "캡처에서 나온 OCR 원문(블록 제목·강조 측정 행) — 개인정보가 들 수 있음"),
    ("tests/fixtures/candidates/", "판정 대기 캡처와 그 판정표(OCR 원문·도구 사유 포함)"),
    ("tests/fixtures/real/", "실제 캡처 이미지와 README(judgments.yaml 만 포함)"),
    ("docs/collection/", "수집·판정 채우기 작업 문서(고객사 점검결과 보고서 내용 인용)"),
    ("frontend/", "검수 화면 — 룰셋 감사 범위 밖"),
    ("scripts/windows/", "설치·실행 배치 파일 — 감사 범위 밖"),
]
EXCLUDE_NOTES = [
    ("모든 이미지(png·jpg 등)", "캡처에 실제 개인정보가 있을 수 있음, 고객사 화면"),
    ("참조 폴더 원문(안내서 PDF·KISA 이미지·ISMS-P 안내서)", "저장소에 없음. 감사자가 공식 출처에서 직접 확보"),
    ("고객사 점검결과 보고서(pptx)", "저장소에 없음. 고객사 자료"),
    (".env·자격증명·.claude/settings.local.json", "저장소 추적 대상 아님(있으면 경로 규칙으로 빠짐)"),
    ("OCR 모델 바이너리(backend/models/*.onnx)", "저장소 추적 대상 아님. manifest.json 의 SHA-256 으로 대조"),
    ("docs/ 의 그 밖의 문서(규칙집·회의록 등)", "요청 목록 밖"),
]
SECRET_NAME = re.compile(r"(^|/)(\.env(\..*)?|.*credential.*|.*secret.*|settings\.local\.json|.*\.pem|.*\.key|id_rsa.*)$", re.IGNORECASE)
CITE = re.compile(r"(?:「[^」]{2,40}」\s?)?(?:정보통신망법|전자상거래법|시행령|표준 개인정보 보호지침|고시|법)\s?제\d+조(?:의\d+)?(?:제\d+항)?(?:제\d+호)?(?:[가-하]목)?")
STATUS_WORDS = ["violation", "deficient", "needs_review", "conforming", "not_applicable"]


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


# 재감사 지시(2026-12-08 사용자 지시). PRIOR_FINDINGS.csv 는 묶음 밖에서 따로 준다.
REAUDIT = [
    "## 재감사 — 이전 지적 해소 확인",
    "",
    "- 이 묶음은 재감사용이다. 1차 감사(기준 `audit-base-2026-12` = c6489ca, 2026-12-05) 지적 120건(감사자 A 74·B 33·C 13)을 묶음과 따로 주는 `PRIOR_FINDINGS.csv` 에 담았다. 1차 지적의 '근거(파일:줄)'는 c6489ca 기준이라 줄 번호가 달라졌을 수 있다.",
    "- **이전 지적 해소 확인:** 120건 각각을 이 묶음(기준 커밋)에서 다시 확인하고 해소 판정을 ① 해소됨 ② 부분 해소 ③ 해소 안 됨 ④ 확인 불가 중 하나로 적는다. ④는 이미지·OCR 모델 없이 확인할 수 없는 경우 등이며 이유를 적는다.",
    "- `PRIOR_FINDINGS.csv` 의 '처리 상태'·'처리 버전·커밋'·'처리 메모' 열은 도구 개발 측의 기록이다. **그대로 믿지 말고** 코드·데이터·테스트로 직접 확인한다. '반영 안 함'·'수용한 한계'·'후속 과제'로 적힌 건도 그 이유가 타당한지, 남는 위험이 무엇인지 판단한다.",
    "- 새 지적 가운데 1차 지적과 같은 결함이 다시 나타난 것은 '재발(이전 ID)'로 표시한다(예: 재발(S2-01)). 1차 지적과 원리가 같은데 다른 곳에서 나타난 것도 같은 방식으로 표시한다.",
    "",
]


def manifest_text(commit: str, ref: str, builder: str, vers: dict, files: list[tuple[str, str, int, str]], dropped: Counter, ledger_hash: str) -> str:
    lines = [
        "# AUDIT_MANIFEST — 개인정보 동의문 점검 도구 룰셋 감사 묶음",
        "",
        f"- 기준 커밋: `{commit}` (태그 `{ref}`)",
        f"- 묶음 만든 스크립트: `scripts/build_audit_pack.py` (커밋 `{builder}` — 묶음을 만든 시점의 스크립트. 매니페스트 문구가 기준 커밋 뒤에 고쳐졌을 수 있어 기준 커밋 안의 같은 파일과 다를 수 있음)",
        "- 파일은 기준 커밋에서 `git show` 로 읽었다(작업 트리의 미커밋 변경 없음). zip 항목은 경로순·고정 시각이라 같은 커밋이면 같은 바이트다.",
        "",
        "## 결정론 버전 5종",
        "",
        "| 항목 | 값 |",
        "| --- | --- |",
        *[f"| {key} | {value} |" for key, value in vers.items()],
        "",
        "## 감사자 안내",
        "",
        "- **불법스팸 방지 안내서 제8차 개정(2026.11.)은 감사자가 공식 출처(방송미디어통신위원회·한국인터넷진흥원)에서 직접 확보한다.** 저장소 규칙은 제8차 인쇄 쪽(= PDF 쪽)을 인용한다(2026-12-02 갱신). decisions.md·docs/reviews 의 당시 기록에는 제7차(KISA-GD-2025-0037, 2025.12.) 쪽수가 남아 있다. 그 밖의 안내서(개인정보 처리 통합 안내서 2025.7., ISMS-P 인증기준 안내서 2023.11.23.)도 공식 출처에서 확보한다.",
        "- 내부 감사 문서(`docs/audit/`)는 독립성을 위해 넣지 않았다. decisions.md·history.md·TASKS.md 에 `docs/audit/04_감사결과_처리안.md`·`05_판단자료_보류건_2026-12-06.md` 를 가리키는 문구가 있으나 파일은 일부러 넣지 않았다(누락 아님). 1차 감사 지적 ID(S2-01·CMN-F01 등)는 처리 기록·코드 주석·테스트 이름에도 남아 있다.",
        "- `RULE_LEDGER.csv` 는 편의용 자동 생성 표다. 원천(카탈로그·`backend/data/regex_patterns.yaml` rule_checks·매핑·decisions.md·tests·judgments.yaml)과 다르면 원천을 따른다. '낼 수 있는 상태'는 rule_checks 의 status·pass 값, 점검 함수(`rule_engine.py`) 본문의 상태 리터럴, 최근 스냅숏(묶음에는 없음 — OCR 원문 포함)에서 실제로 나온 상태와 해당없음을 합친 근사다. 점검 함수가 부르는 보조 함수의 상태와 공통 처리(OCR 저신뢰 행의 위반·미흡 → 확인필요 하향 등)는 빠질 수 있다.",
        f"- `RULE_LEDGER.csv` SHA-256: `{ledger_hash}`",
        "",
        *REAUDIT,
        "## 외부 전송 점검(2026-12-08)",
        "",
        "- security-engineer 점검(압축을 푼 186개 파일 전부, 확장자·매직 바이트·정규식 전수 검색): 이미지·PDF·pptx·docx 등 원본 보고서 파일 0건, xlsx 는 seed_data 의 ISMS-P 세부점검항목 엑셀 1개뿐이며 작성자·최종 수정자·회사 메타데이터는 비어 있다. **개인정보 값 0건**(메일 29건은 모두 example 도메인 합성 값 또는 패키지 버전 표기, 전화번호 33건은 모두 테스트의 합성 값, 주민·외국인·여권·운전면허번호 형태 0건, 실명·계정·토큰 붙은 URL·실제 상태바 값 없음), **자격증명 0건**(키·토큰·개인키·.env 형태 없음, 내부 IP 없음 — 127.0.0.1·localhost 뿐), 작업자 로컬 경로 0건. `docs/audit/` 는 빠졌다(04·05 없음).",
        "- 고객사·파트너 회사명, 고객사 점검결과 보고서 슬라이드 인용(146줄·7개 파일, 대부분 judgments.yaml), 안내서 인용이 들어 있다. 사내 컴플라이언스 승인(2026-12-02, 재감사 묶음과 PRIOR_FINDINGS.csv 첨부도 같은 범위로 승인)으로 가명화 없이 외부 감사에 전송한다. 캡처 이미지·보고서 원문 파일은 감사에 필요하지 않아 계속 제외한다.",
        "",
        "## 이미지가 없어 감사자가 확인할 수 없는 것",
        "",
        "- 캡처 화면 자체: 블록 분할·슬롯 배치·체크박스/토글 상태·강조 4속성(크기·굵기·색·밑줄) 계측이 화면과 맞는지.",
        "- OCR 결과(오인식·띄어쓰기 누락)와 그에 기댄 판정. OCR 모델 바이너리도 없어 같은 결과를 재현할 수 없다(`backend/models/manifest.json` 해시로 판본만 확인).",
        "- `judgments.yaml` 의 정답과 도구 출력의 대조(지표 재계산), 실제 OCR 테스트(`@pytest.mark.ocr`, `tests/test_real_captures.py`, `tests/test_judgments.py`) 실행. OCR 없는 단위 테스트(FakeOcrProvider·합성 글꼴 이미지)는 실행할 수 있다(Python 3.12/3.13, `backend/requirements.txt`).",
        "- 평가용 정답의 출처인 고객사 점검결과 보고서 원문(메모에는 슬라이드 번호와 지적 요지만 있음)와 '[캡처 밖 확인]' 사실.",
        "- 근거 위치(bbox)·원문 인용(quote)이 화면의 어느 부분인지.",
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
        f"| 이미지 확장자(png·jpg 등) 전부 | 캡처·고객사 화면 | {dropped.get('이미지', 0)} |",
        f"| 자격증명 형태의 파일명 | .env·credential·secret·key 등 | {dropped.get('자격증명 형태의 파일명', 0)} |",
        f"| tests·scripts 의 비코드 파일 | 요청 목록 밖 | {dropped.get('목록 밖 비코드 파일(tests·scripts)', 0)} |",
        *[f"| {what} | {why} | — |" for what, why in EXCLUDE_NOTES],
        "",
        f"## 파일 목록과 SHA-256 ({len(files)}개)",
        "",
        "| 경로 | 바이트 | SHA-256 |",
        "| --- | ---: | --- |",
        *[f"| `{path}` | {size} | `{sha}` |" for path, _, size, sha in files],
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ref", default=DEFAULT_REF, help="기준 커밋·태그(기본: audit-base-2026-12)")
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
    contents = {path: read(path) for path, _ in chosen}
    test_files = {path: data.decode("utf-8", errors="replace") for path, data in contents.items() if path.startswith("tests/") and path.endswith(".py")}
    ledger_bytes = ledger(read, test_files, paths).encode("utf-8")
    files = [(path, why, len(contents[path]), hashlib.sha256(contents[path]).hexdigest()) for path, why in chosen]
    manifest = manifest_text(commit, args.ref, builder[:7], vers, files, dropped, hashlib.sha256(ledger_bytes).hexdigest()).encode("utf-8")
    top = f"pack_{commit[:7]}"
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{top}.zip"
    entries = sorted([(path, contents[path]) for path, _ in chosen] + [("AUDIT_MANIFEST.md", manifest), ("RULE_LEDGER.csv", ledger_bytes)])
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path, data in entries:
            info = zipfile.ZipInfo(f"{top}/{path}", date_time=FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, data)
    print(f"commit {commit} files {len(files)} dropped {sum(dropped.values())} -> {target} ({target.stat().st_size} bytes, sha256 {hashlib.sha256(target.read_bytes()).hexdigest()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
