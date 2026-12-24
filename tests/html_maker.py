"""합성 화면을 올려 분석하고 양호 HTML 을 만들어 보는 시험 도우미(API 그대로, OCR 은 화면의 글자를 돌려주는 가짜)."""
from __future__ import annotations

import re
from html import unescape

import pytest

from app import config
from screens import Screen
from test_api_e2e import analyse, client, ocr  # noqa: F401 (fixture)

API = "/api/v1/analyses/"


class Document:
    """만든 문서. body: '검토 사항' 상자를 뺀 본문의 글, box: 상자의 글(없으면 빈 글), cells: 항목 이름마다 값(확인 표시 포함), rows: 목적별 행의 값(확인 표시는 뺌)."""

    def __init__(self, html: str) -> None:
        self.html = html
        found = re.search(r'<div class="review-box">.*?</div>', html, re.S)
        self.box = plain(found.group(0)) if found else ""
        rest = html.replace(found.group(0), "") if found else html
        self.body = plain(rest[rest.index("<body>"):])
        self.cells = {plain(label): plain(value) for label, value in re.findall(r'<th scope="row">(.*?)</th>\s*<td>(.*?)</td>', rest, re.S)}
        self.rows = [[re.sub(r" ?\[확인 \d+\]", "", plain(cell)) for cell in re.findall(r"<td>(.*?)</td>", row, re.S)] for row in re.findall(r'<tr class="purpose-row">(.*?)</tr>', rest, re.S)]
        self.footer = plain(rest[rest.index("<footer>"):])


def plain(html: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html))).strip()


class Maker:
    def __init__(self, client, ocr) -> None:  # noqa: F811
        self.client, self.ocr, self.base = client, ocr, ""

    def start(self, screen: Screen, confidence: float = 0.99) -> "Maker":
        register = self.ocr.register
        self.ocr.register = lambda item: register(item, confidence)
        try:
            self.base = API + analyse(self.client, self.ocr, [screen])[1]
        finally:
            self.ocr.register = register
        return self

    def blocks(self) -> list[dict]:
        return self.client.get(f"{self.base}/consent-blocks").json()

    def findings(self, rule: str) -> list[str]:
        return [item["status"] for item in self.client.get(f"{self.base}/findings", params={"limit": 500}).json()["data"] if item["rule_id"] == rule]

    def plan(self, **params) -> dict:
        response = self.client.get(f"{self.base}/html-fields", params=params)
        assert response.status_code == 200, response.text
        return response.json()

    def post(self, fields: dict | None = None, **body):
        return self.client.post(f"{self.base}/html", json={"template_version": config.TEMPLATE_VERSION, "fields": fields or {}, **body})

    def make(self, fields: dict | None = None, **body) -> Document:
        response = self.post(fields, **body)
        assert response.status_code == 201, response.text
        self.made = response.json()
        return Document(self.client.get(self.made["download_url"]).content.decode("utf-8"))

    def make_from_form(self, edits: dict | None = None, **params) -> Document:
        """화면처럼: 입력칸에 미리 채워진 값을 받아 고친 뒤 모두 보낸다."""
        plan = self.plan(**params)
        return self.make({**{field["key"]: field["value"] for field in plan["fields"]}, **(edits or {})}, **params)


@pytest.fixture()
def maker(client, ocr):  # noqa: F811
    return Maker(client, ocr)


def consent(title: str, *lines: str, control: bool = True) -> Screen:
    s = Screen(width=1000, height=700)
    if control:
        s.checkbox("unchecked", size=24)
    s.text(title, x=86 if control else 40, size=24)
    for value in lines:
        s.text(value, size=22)
    return s
