#!/usr/bin/env python3
r"""실사용 점검 3화면(신세계디에프: 카카오 회원가입 묶음 / 캐세이 제3자 제공 / 마케팅 수신 목록)을 분석해 산출물을 저장소 밖에 쓴다.

    python scripts/trial_analysis.py --out C:\Users\user\ppcheck_trial\results2

서버를 띄우지 않고 앱(FastAPI)을 이 프로세스 안에서 TestClient 로 부른다. 임시 저장소(DB·업로드·생성 HTML)는 --storage
(기본: --out 옆의 storage_<out 폴더 이름>)에 만든다. 둘 다 저장소 밖이어야 한다 — 캡처·결과 파일은 커밋하지 않는다(CLAUDE.md 4장).

산출물(화면마다): analysis.json · report.html · report.csv · report_client.html · report_client.csv(제출용) · review_sheet.csv(전체 판정표 — scripts/review_sheet.py --all 과 같은 행·열,
'검수 판정'·'메모' 칸은 비움, 2차 의견 추가 2026-12-01) · good_block<N>_<Case>.html · good_combined_<Case>.html(안내문 전환 대상 블록을 합친 것), 그리고 summary.json.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REAL = ROOT / "tests" / "fixtures" / "real"
DEFAULT_OUT = Path(r"C:\Users\user\ppcheck_trial\results2")
SCREENS = [
    ("1_회원가입_카카오", "회원가입(카카오 간편 가입, 2장 묶음)", "auto", ["mobile_kakao_signup_01.png", "mobile_kakao_signup_02.png"]),
    ("2_제3자제공_캐세이", "제3자 제공(캐세이 제휴)", "auto", ["web_cathay_partner_01.png"]),
    ("3_마케팅수신_목록", "마케팅 수신(SSG포인트 가입 목록)", "auto", ["list_screen.png"]),
]


def outside_repo(path: Path) -> Path:
    path = path.resolve()
    if path == ROOT or ROOT in path.parents:
        raise SystemExit(f"저장소 밖 경로만 쓸 수 있습니다: {path}")
    return path


def write_review_sheet(path: Path, unit: str, images: list[Path]) -> None:
    """전체 판정표: review_sheet.py --all 과 같은 행(블록이 있는 모든 finding — 위반·미흡·확인필요·적합·해당없음)과 열. 검수 판정·메모 칸은 비운다.
    여러 장 화면은 판정 단위 이름을 화면 폴더 이름으로 하고 장 순서대로 이어 분석한다(review_sheet --bundle 과 같음)."""
    import csv

    from review_sheet import COLUMNS, LABELS, rows_for

    unit_ref = images[0] if len(images) == 1 else (unit, images)
    rows = rows_for(unit_ref, set(LABELS), "/".join(["unknown"] * len(images)) if len(images) > 1 else "unknown")
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(COLUMNS)
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--storage", type=Path, default=None)
    args = parser.parse_args()
    out = outside_repo(args.out)
    storage = outside_repo(args.storage or out.parent / f"storage_{out.name}")
    os.environ["PPCHECK_STORAGE_DIR"] = str(storage)  # app 을 불러오기 전에 정한다
    sys.path.insert(0, str(ROOT / "backend"))
    sys.path.insert(0, str(ROOT / "scripts"))
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app, base_url="http://127.0.0.1") as client:   # 앱은 이 PC 의 주소만 받는다
        def call(method: str, path: str, **kwargs):
            response = client.request(method, "/api/v1" + path, **kwargs)
            response.raise_for_status()
            return response

        meta = call("GET", "/meta").json()
        versions = {key: meta[key] for key in ("rule_version", "pattern_version", "threshold_version", "mapping_version")}
        print("versions", versions, flush=True)
        summary = []
        for folder, title, doc_type, files in SCREENS:
            target = out / folder
            target.mkdir(parents=True, exist_ok=True)
            for old in target.glob("good_*.html"):
                old.unlink()  # 이전 실행의 양호 HTML(블록 번호가 바뀌었을 수 있음)
            project = call("POST", "/projects", json={"name": f"신세계디에프 {title}", "service_name": "신세계디에프", "document_type": doc_type}).json()
            for order, name in enumerate(files):
                call("POST", f"/projects/{project['id']}/assets", data={"sort_order": str(order), "capture_state": "unknown"},
                     files={"file": (name, (REAL / name).read_bytes(), "image/png")})
            analysis = call("POST", f"/projects/{project['id']}/analyses", json={**versions, "stitch_images": True}).json()
            analysis = call("GET", f"/analyses/{analysis['id']}").json()  # TestClient 는 백그라운드 작업이 끝난 뒤 돌아온다
            if analysis["status"] in ("failed", "queued", "running"):
                print(folder, analysis["status"], analysis.get("error_code"), flush=True)
                continue
            aid = analysis["id"]
            (target / "analysis.json").write_text(json.dumps(analysis, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
            (target / "report.html").write_bytes(call("GET", f"/analyses/{aid}/report", params={"format": "html"}).content)
            (target / "report.csv").write_bytes(call("GET", f"/analyses/{aid}/report", params={"format": "csv"}).content)
            write_review_sheet(target / "review_sheet.csv", folder, [REAL / name for name in files])
            (target / "report_client.html").write_bytes(call("GET", f"/analyses/{aid}/report", params={"format": "html", "audience": "client"}).content)  # 고객 제출용(의견 23)
            (target / "report_client.csv").write_bytes(call("GET", f"/analyses/{aid}/report", params={"format": "csv", "audience": "client"}).content)
            blocks = call("GET", f"/analyses/{aid}/consent-blocks").json()
            blocks = blocks.get("data", blocks) if isinstance(blocks, dict) else blocks
            findings = call("GET", f"/analyses/{aid}/findings", params={"limit": 500}).json()
            findings = findings.get("data", findings) if isinstance(findings, dict) else findings
            judged = {f.get("consent_block_id") for f in findings}  # 판정 단위(조각·이용약관 블록은 finding 이 없다)
            htmls = []
            for block in sorted(blocks, key=lambda b: b.get("order_index", 0)):
                if block.get("is_master") or not block.get("primary_case") or block["id"] not in judged:
                    continue
                response = client.post(f"/api/v1/analyses/{aid}/html", json={"template_version": meta.get("template_version", "consent-v2"), "consent_block_id": block["id"], "fields": {}})
                if response.status_code >= 400:
                    print(folder, "html skip block", block.get("order_index"), response.status_code, flush=True)
                    continue
                artifact = response.json()
                name = f"good_block{block.get('order_index', 0) + 1}_{artifact['case_id']}.html"
                (target / name).write_bytes(client.get(artifact["download_url"]).content)
                htmls.append(name)
            # 안내문 전환 대상 블록(CMN-01-01 notice_conversion)이 있으면 합친 안내문 하나도 만든다(POST /html consent_block_ids, 의견 8)
            notice_ids = [block["id"] for block in sorted(blocks, key=lambda b: b.get("order_index", 0))
                          if any(f["rule_id"] == "CMN-01-01" and f.get("consent_block_id") == block["id"] and "notice_conversion" in (f.get("reason_codes") or []) for f in findings)]
            if notice_ids:
                response = client.post(f"/api/v1/analyses/{aid}/html", json={"template_version": meta.get("template_version", "consent-v2"), "consent_block_ids": notice_ids, "fields": {}})
                if response.status_code < 400:
                    artifact = response.json()
                    name = f"good_combined_{artifact['case_id']}.html"
                    (target / name).write_bytes(client.get(artifact["download_url"]).content)
                    htmls.append(name)
            summary.append({"screen": folder, "analysis_id": aid, "status": analysis["status"], "result_hash": analysis.get("result_hash"), "html": htmls})
            print(folder, analysis["status"], htmls, flush=True)
        (out / "summary.json").write_text(json.dumps({"versions": versions, "template_version": meta.get("template_version"), "screens": summary}, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
