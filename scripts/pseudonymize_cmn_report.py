#!/usr/bin/env python3
"""CMN-2-001 실측 문서의 감사 첨부판(2026-12-12 사용자 결정): 캡처 이름을 계측표와 같은 HMAC 가명(U01…)으로 바꾼다.

    python scripts/pseudonymize_cmn_report.py [--key <저장소 밖 키>] [--source docs/metrics/cmn_2_001_contrast_2026-12-12.md]
                                              [--output docs/audit_prep/CMN-2-001_실측_가명.md]

- 가명은 scripts/build_measurement_table.py 와 같은 키·같은 계산이다. 그래서 첨부와 계측표의 수치는 가명끼리만 이어지고, 이름으로는 이어지지 않는다.
- 판정 단위 이름은 모두 가명으로 바꾼다. 표의 '구분'(개발용·회귀 세트) 열과 '블록' 열, 본문의 '블록 N' 은 지운다. 묶음 안 judgments.yaml 의 split·블록 구성과
  맞추면 후보를 좁힐 수 있기 때문이다(4차 보안 점검).
- 일반 항목 라벨('제공받는 자' 등), 색 묘사, 수치는 그대로 둔다.
- 남은 이름이 하나라도 있으면 실패한다. 손으로 적은 관찰 절은 원문 그대로 바꾸므로, 서비스를 짐작할 수 있는 묘사가 없는지는 결과를 보고 확인한다.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "scripts")]

from build_measurement_table import DEFAULT_KEY, load_key, pseudonyms  # noqa: E402

JUDGMENTS = ROOT / "tests" / "fixtures" / "real" / "judgments.yaml"



def convert(text: str, ids: dict[str, str]) -> str:
    out, drop = [], None
    for line in text.splitlines():
        if line.startswith("|"):
            cells = line.strip().strip("|").split("|")
            header = [cell.strip() for cell in cells]
            if "구분" in header or "블록" in header:
                drop = sorted((header.index(name) for name in ("구분", "블록") if name in header), reverse=True)
            for index in drop or []:
                if len(cells) > index:
                    cells = cells[:index] + cells[index + 1:]
            line = "|" + "|".join(cells) + "|"
        else:
            drop = None
        out.append(line)
    text = "\n".join(out) + "\n"
    for name in sorted(ids, key=len, reverse=True):
        stem = re.sub(r"\.png$", "", name)
        text = re.sub(rf"(?<![\w.]){re.escape(stem)}(?:\.png)?(?![\w])", ids[name], text)
    # 블록 번호는 judgments.yaml 블록 구성과 맞춰 가명을 좁히는 단서다(2026-12-12 4차 보안 점검) — 표 열과 본문의 '블록 N' 을 지운다
    text = re.sub(r"\s*블록\s*\d+(?:\s*[·,]\s*\d+)*의?", "", text)
    text = text.replace("회귀 세트(오류를 본 평가용)·개발용이 섞여 있어 일반화 지표가 아니다. 구분 열로 나눠 볼 수 있다.",
                        "개발용과 회귀 세트(오류를 본 평가용)가 섞여 있어 일반화 지표가 아니다(감사 첨부판에서는 구분 열을 지웠다).")
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--key", type=Path, default=DEFAULT_KEY)
    parser.add_argument("--source", type=Path, default=ROOT / "docs" / "metrics" / "cmn_2_001_contrast_2026-12-12.md")
    parser.add_argument("--output", type=Path, default=ROOT / "docs" / "audit_prep" / "CMN-2-001_실측_가명.md")
    args = parser.parse_args()
    names = list((yaml.safe_load(JUDGMENTS.read_text(encoding="utf-8")) or {}).get("captures", {}))
    ids = pseudonyms(names, load_key(args.key))
    text = convert(args.source.read_text(encoding="utf-8"), ids)
    head = ("# CMN-2-001 내부 실측 — 감사 첨부판(가명)\n\n"
            "- 판정 단위 이름은 계측표(`docs/architecture/measurements.csv`)와 같은 가명 ID(U01…)로 바꿨다. 가명 대응표와 키는 보내지 않는다. "
            "개발용·회귀 세트 구분 열과 블록 번호는 지웠다(2026-12-12 사용자 결정·4차 보안 점검).\n\n")
    text = head + text.split("\n", 1)[1].lstrip("\n")
    leftover = [name for name in names if re.sub(r"\.png$", "", name) in text]
    if leftover:
        raise SystemExit(f"남은 이름 {len(leftover)}개")
    args.output.write_text(text, encoding="utf-8", newline="\n")
    print(f"-> {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
