#!/usr/bin/env python3
"""감사 묶음용 합성 화면 이미지(2026-12-11 사용자 결정 ③ — 비전 근거는 합성 화면 + 숫자 계측표).

    python scripts/render_synthetic_screens.py --out <폴더>

- 화면은 `tests/report_screens.py` 의 SCREENS(보고서·끝에서 끝 추적 테스트가 쓰는 합성 화면)를 저장소 글꼴
  `tests/fixtures/fonts/NanumGothic-Regular.ttf` 로 그린 것이다(`tests/screens.py`). 실제 캡처는 쓰지 않는다.
- 출력: <폴더>/<이름>.png 와 <폴더>/SYNTHETIC_INDEX.json(이름 → 묶음 안 경로·SHA-256·생성 함수). 같은 패키지 버전이면 같은 바이트다.
- scripts/build_audit_pack.py 가 기준 커밋을 풀어 이 스크립트를 돌리고, 묶음 안의 모든 이미지가 이 목록에 같은 SHA-256 으로 있는지 대조한다.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "tests")]

from report_screens import SCREENS  # noqa: E402

FONT = "tests/fixtures/fonts/NanumGothic-Regular.ttf"


def render() -> dict[str, tuple[bytes, dict[str, str]]]:
    out = {}
    for name in sorted(SCREENS):
        data = SCREENS[name]().png()
        out[name] = (data, {"file": f"synthetic/{name}.png", "sha256": hashlib.sha256(data).hexdigest(), "generator": f"tests/report_screens.py SCREENS['{name}']", "font": FONT})
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    images = render()
    for name, (data, _) in images.items():
        (args.out / f"{name}.png").write_bytes(data)
    index = {name: meta for name, (_, meta) in images.items()}
    (args.out / "SYNTHETIC_INDEX.json").write_text(json.dumps(index, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"synthetic {len(images)} -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
