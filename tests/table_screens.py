"""고지 표가 있는 합성 화면. 표 선(전체·가로줄만·없음), 머리글 바탕색, 병합된 칸, 칸 안 줄바꿈을 그릴 수 있다."""
from __future__ import annotations

from collections.abc import Sequence

from screens import Screen

MERGED = None   # 위 칸과 합쳐진 칸
LINE = (187, 187, 187)


def draw_table(s: Screen, columns: Sequence[int], rows: Sequence[Sequence[str | None]], *, borders: str = "all", line=LINE, tint=(243, 243, 243),
               size: int = 22, pad: int = 12, leading: float = 1.5, valign: str = "top") -> None:
    """columns: 열 경계 x(열 수 + 1개). rows: 머리글 행부터, 칸 안 줄바꿈은 '\\n', 위 칸과 합친 칸은 MERGED. borders: all | horizontal | none.
    valign: 합쳐진 칸의 글자 위치(top | middle)."""
    step = int(size * leading)
    tops = [s.y]
    for row in rows:
        tops.append(tops[-1] + pad * 2 + step * max(cell.count("\n") + 1 for cell in row if cell is not MERGED))
    if tint and borders != "none":
        s.draw.rectangle([columns[0], tops[0], columns[-1], tops[1]], fill=tint)
    if borders == "all":
        for x in columns:
            s.draw.line([(x, tops[0]), (x, tops[-1])], fill=line, width=1)
    if borders != "none":
        s.draw.line([(columns[0], tops[0]), (columns[-1], tops[0])], fill=line, width=1)
    for index, row in enumerate(rows):
        for column, cell in enumerate(row):
            last = index
            while last + 1 < len(rows) and rows[last + 1][column] is MERGED:
                last += 1
            if borders != "none" and (index + 1 == len(rows) or rows[index + 1][column] is not MERGED):
                s.draw.line([(columns[column], tops[index + 1]), (columns[column + 1], tops[index + 1])], fill=line, width=1)
            if not cell:
                continue
            lines = cell.split("\n")
            s.y = tops[index] + pad if valign == "top" else (tops[index] + tops[last + 1] - step * len(lines)) // 2
            for value in lines:
                s.text(value, x=columns[column] + pad, size=size, advance=False)
                s.y += step
    s.y = tops[-1] + 20


def consent_table(title: str, columns: Sequence[int], rows: Sequence[Sequence[str | None]], after: Sequence[str] = (), control: bool = True, **style) -> Screen:
    s = Screen(width=columns[-1] + 40, height=900)
    if control:
        s.checkbox("unchecked", size=24)
        s.text(title, x=86, size=24)
    else:
        s.text(title, size=24)
    draw_table(s, columns, rows, **style)
    for value in after:
        s.text(value, size=22)
    return s
