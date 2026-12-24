"""양호 HTML 왕복: 만든 문서를 화면으로 그려 다시 점검한다(2026-12-24 사용자 지시 묶음 4, HTML-ROUND-TRIP). OCR 없음 — 문서의 글과 표·체크박스·강조를 그대로 그리고 글자는 가짜 OCR 로 읽는다.

- 만든 그대로 다시 점검하면 위반이 없다.
- [입력 필요] 를 모두 채우면 미흡도 없다. 남는 미흡은 [입력 필요] 때문이라는 뜻이다.
- 예외 하나: 마케팅 문서의 '[선택] 광고성 정보 수신 동의(「…법률」 제50조제1항)' 체크박스 줄은 조항 때문에 법적 근거 칸으로도 읽혀, 거부권 문장이 위에 있는데도
  그 줄에 거부권이 없다는 미흡(CMN-02-02)이 난다. 판정 규칙의 일이라 여기서는 이유를 적어 두고 그 한 건만 받아들인다(LAW_LABEL).
- '검토 사항' 상자와 [확인 N] 표시는 문서의 안내대로 지우고 그린다. 실제 OCR 과 브라우저로 그린 왕복은 커밋 전에 따로 돌린다(docs/metrics/history.md).
"""
from __future__ import annotations

import re

import pytest

from html_maker import consent, maker, plain  # noqa: F401 (fixture)
from screens import Screen, font
from table_screens import consent_table
from test_api_e2e import client, ocr  # noqa: F401 (fixture)

EMPHASIS, OPEN = (0, 82, 204), (180, 35, 24)
PART = re.compile(r'<h1>(?P<h1>.*?)</h1>|<h2>(?P<h2>.*?)</h2>|<p class="[^"]*">(?P<p>.*?)</p>|<table.*?</table>|<label class="consent-control">(?P<control>.*?)</label>|<footer>(?P<footer>.*?)</footer>', re.S)
FILLED = {"purpose": "행사 일정 안내", "items": "이름, 연락처", "retention_period": "행사 종료일로부터 1개월", "recipient": "주식회사 도담가마", "recipient_contact": "02-000-0000", "provision_purpose": "완성 작품 배송",
          "refusal_right": "동의를 거부하실 수 있습니다. 거부하시면 행사 일정 안내를 받으실 수 없습니다.", "ad_media": "문자", "ad_unsubscribe": "문자에 적힌 무료 전화(080-000-0000)로 언제든지 수신거부",
          "legal_basis": "「개인정보 보호법」 제15조제1항제4호(계약의 체결 및 이행)"}
MARKETING = {**FILLED, "purpose": "신상품 할인 광고성 정보 발송", "retention_period": "동의 철회 시까지", "refusal_right": "동의를 거부하실 수 있습니다. 거부하시면 할인 광고를 받으실 수 없습니다."}
LAW_LABEL = ("deficient", "CMN-02-02", "동의 거부권", "[선택] 광고성 정보 수신 동의(「")


def wrap(text: str, size: int, width: int, bold: bool = False) -> list[str]:
    lines, face = [""], font(size, bold)
    for word in text.split():
        joined = f"{lines[-1]} {word}".strip()
        if lines[-1] and face.getlength(joined) > width:
            lines.append(word)
        else:
            lines[-1] = joined
    return lines


def redraw(html: str) -> Screen:
    """문서의 글·표·체크박스를 위에서 아래로 그린다. 강조한 값은 크고 굵은 파란 밑줄 글씨, [입력 필요] 만 있는 값은 빨간 글씨다."""
    html = re.sub(r'<span class="review-check">.*?</span>|<div class="review-box">.*?</div>', "", html, flags=re.S)
    s = Screen(width=1100, height=2200)

    def cell(markup: str) -> dict:
        big = "legal-emphasis" in markup
        return {"text": plain(markup), "size": 26 if big else 22, "bold": big, "underline": big, "color": OPEN if "placeholder" in markup else EMPHASIS if big else None}

    def write(value: dict, x: int, y: int, width: int) -> int:
        for line in wrap(value["text"], value["size"], width, value["bold"]):
            s.y = y
            s.text(line, x=x, advance=False, **{key: value[key] for key in ("size", "bold", "underline", "color")})
            y += int(value["size"] * 1.6)
        return y

    def table(markup: str) -> None:
        rows = [[(tag == "th", cell(value)) for tag, value in re.findall(r"<(th|td)[^>]*>(.*?)</\1>", row, re.S)] for row in re.findall(r"<tr[^>]*>(.*?)</tr>", markup, re.S)]
        count = len(rows[0])
        edges = [40, 360, 1060] if count == 2 else [40 + round(1020 * index / count) for index in range(count + 1)]
        top = s.y
        for row in rows:
            begin, bottom = s.y, s.y
            for index, (head, value) in enumerate(row):
                if head:
                    value["bold"] = True
                height = int(value["size"] * 1.6) * len(wrap(value["text"], value["size"], edges[index + 1] - edges[index] - 24, value["bold"]))
                bottom = max(bottom, begin + height + 24)
            for index, (head, _) in enumerate(row):
                if head:
                    s.draw.rectangle([edges[index], begin, edges[index + 1], bottom], fill=(244, 245, 247))
            for index, (_, value) in enumerate(row):
                write(value, edges[index] + 12, begin + 12, edges[index + 1] - edges[index] - 24)
            s.y = bottom
            s.draw.line([(40, begin), (1060, begin)], fill=(187, 187, 187))
        s.draw.line([(40, s.y), (1060, s.y)], fill=(187, 187, 187))
        for x in edges:
            s.draw.line([(x, top), (x, s.y)], fill=(187, 187, 187))
        s.y += 24

    for part in PART.finditer(html[html.index("<body>"):]):
        if "night-consent" in html and part["h2"]:
            s.separator()
        if part[0].startswith("<table"):
            table(part[0])
        elif part["control"]:
            s.checkbox("unchecked", size=22)
            first, *rest = wrap(plain(part["control"]), 22, 960, bold=True)   # 둘째 줄부터는 체크박스 아래에서 시작한다
            s.text(first, x=80, size=22, bold=True)
            for line in rest:
                s.text(line, size=22, bold=True)
            s.y += 14
        elif part["footer"]:
            s.separator()
            write({**cell(part["footer"]), "size": 18}, 40, s.y, 1000)
        else:
            badge = re.match(r'<span class="badge">(.*?)</span>', part["h1"] or "")
            if badge:
                s.draw.rectangle([40, s.y - 6, 100, s.y + 34], outline=s.fg)
                s.text(plain(badge[1]), x=48, size=24, bold=True, advance=False)
            heading = (part["h1"] or part["h2"] or "").removeprefix(badge[0] if badge else "")
            s.y = write({**cell(heading or part["p"]), "size": 30 if part["h1"] else 26 if part["h2"] else 22, "bold": bool(heading)}, 116 if badge else 40, s.y, 940) + 14
    return s


def lines(title: str, purpose="후기 공모전 심사", items="이름, 작품 사진", retention="공모전 종료일로부터 1개월", refusal="동의를 거부하실 수 있습니다. 거부하시면 공모전 결과 안내를 받으실 수 없습니다."):
    return consent(title, f"수집 목적: {purpose}", f"수집 항목: {items}", f"보유 기간: {retention}", refusal)


def provision(mark: str, recipient="주식회사 도담가마(02-000-0000)", purpose="완성 작품 배송", refusal="동의를 거부하실 수 있습니다. 거부하시면 작품 배송을 받으실 수 없습니다."):
    return consent(f"{mark}개인정보 제3자 제공 동의", f"제공받는 자: {recipient}", f"제공 목적: {purpose}", "제공 항목: 이름, 주소", "제공받는 자의 보유 기간: 작품 배송 완료일로부터 1개월", refusal)


def night_screen():
    s = lines("[선택] 광고성 정보 수신 및 마케팅 활용 동의", "신상품 할인 광고성 정보 발송", "휴대전화번호", "동의 철회 시까지", "동의를 거부하실 수 있습니다. 거부하시면 할인 광고를 받으실 수 없습니다.")
    s.separator()
    s.checkbox("unchecked", size=24)
    s.text("[선택] 야간(오후 9시~오전 8시) 광고성 정보 수신 동의", x=86, size=24)
    return s


ROWS = consent_table("[선택] 도자기 교실 행사 정보 수집·이용 동의", (40, 360, 640, 1000), [["수집 목적", "수집 항목", "보유 기간"], ["후기 공모전 심사", "이름, 작품 사진", "공모전 종료일로부터 1개월"], ["재료 선호도 조사", "닉네임", "영구 보관"]],
                     ["동의를 거부하실 수 있습니다. 거부하시면 행사 안내를 받으실 수 없습니다."])
SCREENS = {
    "core-service": (lines("[선택] 도자기 교실 후기 정보 수집·이용 동의", refusal="동의하지 않으시면 회원가입이 불가합니다."), FILLED),
    "forever": (lines("[선택] 도자기 교실 후기 정보 수집·이용 동의", retention="영구 보관"), FILLED),
    "disadvantage-only": (lines("[선택] 도자기 교실 후기 정보 수집·이용 동의", refusal="거부 시 공모전 결과 안내를 받으실 수 없습니다."), FILLED),
    "sensitive-items": (lines("[선택] 도자기 교실 후기 정보 수집·이용 동의", items="이름, 건강정보"), {**FILLED, "items": "건강정보"}),
    "rrn": (lines("[필수] 도자기 교실 수강 정보 수집·이용 동의", "수강 신청 접수 및 수강료 결제", "이름, 주민등록번호"), FILLED),
    "mandatory-marketing": (lines("[필수] 도자기 교실 소식 정보 수집·이용 동의", "신상품 할인 광고성 정보 발송", "휴대전화번호", "동의 철회 시까지"), MARKETING),
    "rows": (ROWS, FILLED),
    "recipient-kind": (provision("[선택] ", recipient="당사 협력사 및 계열사"), FILLED),
    "provision-core": (provision("[선택] ", refusal="동의하지 않으시면 회원가입이 불가합니다."), FILLED),
    "unmarked-provision-marketing": (provision("", purpose="신상품 판매 권유"), FILLED),
    "night": (night_screen(), MARKETING),
}


@pytest.mark.parametrize("name", sorted(SCREENS))
def test_HTML_ROUND_TRIP(name, maker):  # noqa: F811
    screen, good = SCREENS[name]
    maker.start(screen)
    first = maker.base
    document = maker.make()
    left = maker.made["placeholders"]

    def judged(html: str) -> list[tuple[str, str, str]]:
        maker.start(redraw(html))
        headers = {block["id"]: block["header_text"] for block in maker.blocks()}
        found = maker.client.get(f"{maker.base}/findings", params={"limit": 500}).json()["data"]
        found = [(item["status"], item["rule_id"], item["reason"], headers.get(item["consent_block_id"], "")) for item in found if item["status"] in ("violation", "deficient")]
        known = [item for item in found if item[:2] == LAW_LABEL[:2] and LAW_LABEL[2] in item[2] and item[3].startswith(LAW_LABEL[3])]
        assert len(known) <= 1, known
        return [item[:3] for item in found if item not in known]

    again = judged(document.html)
    assert not [item for item in again if item[0] == "violation"], again
    assert left or not again, again
    maker.base = first
    filled = maker.make({key: good[key.split("#")[0]] for key in left})
    assert not maker.made["placeholders"], maker.made["placeholders"]
    assert judged(filled.html) == []
