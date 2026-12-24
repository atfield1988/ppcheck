"""업로드한 캡처와 저장한 파일의 무결성(2026-12-24 사용자 지시 묶음 10-2, 감사 IA-46·49·45).

원리:
- DECODE-ONLY-CAPTURES: PNG·JPEG 가 아니면 해독기를 부르기 전에 415 다. 쓰지 않는 형식의 해독기는 공격 면만 넓힌다.
- SAVE-OR-REMOVE: DB 저장이 실패하면 방금 쓴 파일(캡처·양호 HTML)을 지운다. DB 에 없는 파일은 프로젝트를 지워도 남는다.
- ASSET-HASH: 분석을 시작할 때 파일의 SHA-256 을 업로드 때 값과 대조하고, 다르면 읽지 않고 asset_hash_mismatch 로 실패시킨다. result_hash 에는 넣지 않는다.
"""
from __future__ import annotations

import hashlib
import io
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app import config
from app.database import SessionLocal
from app.models import domain as m
from app.services import pipeline
from html_maker import consent, maker  # noqa: F401 (fixture)
from screens import standard_screen
from test_api_e2e import PROJECT, VERSIONS, analyse, client, ocr, upload  # noqa: F401 (fixture)

OTHERS = {"TIFF": "a.tiff", "BMP": "a.png", "GIF": "a.gif", "WEBP": "a.jpg", "PPM": "a.png"}


def encoded(image_format: str) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (40, 30), (250, 250, 250)).save(buffer, image_format)
    return buffer.getvalue()


@pytest.fixture()
def decoders(monkeypatch):
    """해독기를 부르면 형식 이름을 적는다."""
    Image.init()
    called: list[str] = []
    for name, (factory, accept) in list(Image.OPEN.items()):
        monkeypatch.setitem(Image.OPEN, name, (lambda *args, _name=name, _factory=factory: called.append(_name) or _factory(*args), accept))
    return called


@pytest.mark.parametrize("image_format", OTHERS)
def test_DECODE_ONLY_CAPTURES_other_formats_are_never_decoded(client, decoders, image_format):  # noqa: F811
    project_id = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    response = upload(client, project_id, encoded(image_format), name=OTHERS[image_format])
    assert response.status_code == 415 and response.json()["title"] == "unsupported_image_type"
    assert set(decoders) <= {"PNG", "JPEG"}, decoders


@pytest.mark.parametrize("image_format,mime", [("PNG", "image/png"), ("JPEG", "image/jpeg")])
def test_DECODE_ONLY_CAPTURES_png_and_jpeg_still_work(client, decoders, image_format, mime):  # noqa: F811
    project_id = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    response = upload(client, project_id, encoded(image_format), name="a.tiff")   # 확장자가 아니라 내용으로 본다
    assert response.status_code == 201 and response.json()["mime_type"] == mime and set(decoders) == {image_format}


def test_DECODE_ONLY_CAPTURES_analysis_reads_the_same_formats(tmp_path):
    (tmp_path / "x.png").write_bytes(encoded("TIFF"))
    with pytest.raises(OSError):
        pipeline.load_image(tmp_path / "x.png")


def files() -> set[str]:
    return {path.name for folder in (config.UPLOAD_DIR, config.GENERATED_DIR) for path in folder.iterdir()}


def refuse_saving(monkeypatch, table) -> None:
    """그 표에 새 행이 있는 저장만 실패시킨다."""
    commit = Session.commit

    def failing(self):
        if any(isinstance(row, table) for row in self.new):
            raise OperationalError("INSERT", {}, Exception("disk I/O error"))
        return commit(self)

    monkeypatch.setattr(Session, "commit", failing)


@pytest.mark.parametrize("image_format", ["PNG", "JPEG"])
def test_SAVE_OR_REMOVE_capture_is_removed_when_saving_fails(client, monkeypatch, image_format):  # noqa: F811
    project_id = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    before = files()
    refuse_saving(monkeypatch, m.Asset)
    assert upload(client, project_id, encoded(image_format)).status_code == 500
    assert files() == before


def test_SAVE_OR_REMOVE_html_is_removed_when_saving_fails(maker, monkeypatch):  # noqa: F811
    maker.start(consent("[선택] 전시회 소식 수집·이용 동의", "수집 목적: 전시회 관람 후기 정리", "수집 항목: 이름", "보유 기간: 전시회 종료일로부터 1개월"))
    before = files()
    refuse_saving(monkeypatch, m.HtmlArtifact)
    assert maker.post({}).status_code == 500
    assert files() == before


def test_SAVE_OR_REMOVE_half_written_capture_is_removed(client, monkeypatch):  # noqa: F811
    """디스크가 차서 쓰다가 멈춘 파일도 남지 않는다."""
    project_id = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    before, write = files(), Path.write_bytes

    def half(self, data):
        write(self, data[: len(data) // 2])
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(Path, "write_bytes", half)
    assert upload(client, project_id, encoded("PNG")).status_code == 500
    assert files() == before


def test_SAVE_OR_REMOVE_saved_files_stay(client, maker):  # noqa: F811
    maker.start(consent("[선택] 전시회 소식 수집·이용 동의", "수집 목적: 전시회 관람 후기 정리", "수집 항목: 이름", "보유 기간: 전시회 종료일로부터 1개월"))
    before = files()
    made = maker.post({}).json()
    assert files() - before == {f"{made['id']}.html"}


def other_picture(path: Path) -> None:
    Image.fromarray(np.full((300, 400, 3), 255, np.uint8)).save(path)


CHANGES = {"다른 그림": other_picture, "뒤에 붙은 바이트": lambda path: path.write_bytes(path.read_bytes() + b"\0"), "잘린 파일": lambda path: path.write_bytes(path.read_bytes()[:-20])}


@pytest.mark.parametrize("name", CHANGES)
@pytest.mark.parametrize("page", [0, 1])
def test_ASSET_HASH_changed_file_fails_the_analysis(client, ocr, name, page):  # noqa: F811
    project_id = client.post("/api/v1/projects", json=PROJECT).json()["id"]
    made = [upload(client, project_id, ocr.register(screen), order).json() for order, screen in enumerate([standard_screen(), consent("[선택] 소식 수집·이용 동의", "수집 항목: 이름")])]
    CHANGES[name](config.UPLOAD_DIR / made[page]["url"].rsplit("/", 1)[1])
    ocr.known.clear()   # 바뀐 파일을 읽으려 들면 다른 오류가 난다
    analysis = client.post(f"/api/v1/projects/{project_id}/analyses", json=VERSIONS).json()
    after = client.get(f"/api/v1/analyses/{analysis['id']}").json()
    assert after["status"] == "failed" and after["error_code"] == "asset_hash_mismatch" and after["result_hash"] is None


def test_ASSET_HASH_is_not_part_of_the_result(client, ocr):  # noqa: F811
    """같은 화소를 다르게 저장한 두 파일은 해시가 다르지만 결과는 같다."""
    screen, results = standard_screen(), []
    plain = ocr.register(screen)
    buffer = io.BytesIO()
    screen.image.convert("RGB").save(buffer, "PNG", compress_level=1)
    assert hashlib.sha256(plain).hexdigest() != hashlib.sha256(buffer.getvalue()).hexdigest()
    for data in (plain, buffer.getvalue()):
        project_id = client.post("/api/v1/projects", json=PROJECT).json()["id"]
        assert upload(client, project_id, data).status_code == 201
        analysis = client.post(f"/api/v1/projects/{project_id}/analyses", json=VERSIONS).json()
        results.append(client.get(f"/api/v1/analyses/{analysis['id']}").json())
    assert results[0]["result_hash"] == results[1]["result_hash"] is not None
    with SessionLocal() as session:
        assert not any("sha256" in page for row in session.scalars(select(m.Analysis)) for page in row.pages or [])


def test_ASSET_HASH_screen_tells_what_to_do(repo_root):
    source = (repo_root / "frontend" / "src" / "components" / "project" / "ProjectPanel.tsx").read_text(encoding="utf-8")
    assert "asset_hash_mismatch" in source and "캡처를 다시 올려" in source
