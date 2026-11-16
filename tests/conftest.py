"""테스트는 임시 저장 폴더를 쓴다. app 모듈을 import 하기 전에 환경 변수를 정해야 한다."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

os.environ.setdefault("PPCHECK_STORAGE_DIR", tempfile.mkdtemp(prefix="ppcheck-test-"))

import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return ROOT
