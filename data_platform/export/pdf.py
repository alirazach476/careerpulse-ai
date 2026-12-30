"""Small PDF writer (reportlab). Blocks: ("h", text) ("p", text) ("li", text) ("table", columns, rows). The built-in PDF fonts cover Latin text only;
other characters are replaced with '?', and the document says so when that happened."""
from __future__ import annotations

import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

MAX_ROWS = 80


def _t(x) -> str:
    return "" if x is None else str(x)


def _latin(x: str) -> tuple[str, bool]:
    y = x.encode("latin-1", "replace").decode("latin-1")
    return y, y != x


def build(title: str, blocks: list[tuple]) -> bytes:
    st = getSampleStyleSheet(); out = io.BytesIO(); lost = False; flow = []
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm, title=_latin(title)[0])
    def para(text: str, style) -> Paragraph:
        nonlocal lost
        s, l2 = _latin(text); lost = lost or l2
        return Paragraph(escape(s), style)
    flow.append(para(title, st["Title"]))
    for b in blocks:
        if b[0] == "h": flow += [Spacer(1, 4), para(b[1], st["Heading2"])]
        elif b[0] == "p": flow.append(para(b[1], st["BodyText"]))
        elif b[0] == "li": flow.append(para("- " + b[1], st["BodyText"]))
        elif b[0] == "table":
            cols, rows = b[1], b[2][:MAX_ROWS]
            small = st["BodyText"].clone("cell", fontSize=7.5, leading=9)
            data = [[para(_t(c), small) for c in cols]] + [[para(_t(c)[:120], small) for c in r] for r in rows]
            t = Table(data, repeatRows=1, hAlign="LEFT")
            t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eceff5")), ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#c8ccd6")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
            flow.append(t)
            if len(b[2]) > MAX_ROWS: flow.append(para(f"Showing the first {MAX_ROWS} of {len(b[2])} rows. The CSV and Excel files hold all rows.", st["Italic"]))
        flow.append(Spacer(1, 3))
    if lost: flow.append(para("Characters outside the Latin alphabet were replaced with ? in this PDF. The CSV and Excel files keep them.", st["Italic"]))
    doc.build(flow)
    return out.getvalue()
