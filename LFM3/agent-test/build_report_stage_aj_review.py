#!/usr/bin/env python3
# Builds the PDF of the stage AJ review from its Markdown record (the record is the source of truth; the PDF adds nothing).
#   python3 build_report_stage_aj_review.py        -> results/stage_aj/REVIEW_fable_20261116.pdf
# Needs reportlab. Japanese text uses Arial Unicode (TrueType, embedded). PDF metadata is ASCII only.
# After building, render the pages and look at them:  pdftoppm -r 60 -png <pdf> <prefix>
import os, re, sys
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

H = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(H, "results", "stage_aj", "REVIEW_fable_20261116.md")
OUT = SRC[:-3] + ".pdf"
FONT = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"
pdfmetrics.registerFont(TTFont("JP", FONT))

INK, ACCENT, MUTED = colors.HexColor("#2b2422"), colors.HexColor("#6E1F2D"), colors.HexColor("#7c6f6a")
base = dict(fontName="JP", textColor=INK, wordWrap="CJK")
S = {"h1": ParagraphStyle("h1", fontSize=16, leading=22, spaceAfter=6, **{**base, "textColor": ACCENT}),
     "h2": ParagraphStyle("h2", fontSize=12.5, leading=18, spaceBefore=10, spaceAfter=4, **{**base, "textColor": ACCENT}),
     "h3": ParagraphStyle("h3", fontSize=10.5, leading=15, spaceBefore=8, spaceAfter=3, **{**base, "textColor": ACCENT}),
     "p": ParagraphStyle("p", fontSize=9, leading=14, spaceAfter=3, **base),
     "li": ParagraphStyle("li", fontSize=9, leading=14, leftIndent=11, bulletIndent=2, spaceAfter=2, **base),
     "li2": ParagraphStyle("li2", fontSize=9, leading=14, leftIndent=24, bulletIndent=14, spaceAfter=2, **base),
     "td": ParagraphStyle("td", fontSize=8, leading=11.5, **base)}

def esc(t):
    t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    t = re.sub(r"\*\*(.+?)\*\*", r'<font color="#6E1F2D">\1</font>', t)   # the font has no bold face: mark emphasis by colour
    return re.sub(r"`([^`]+)`", r"\1", t)

def build():
    lines = open(SRC, encoding="utf-8").read().splitlines()
    flow, i = [], 0
    while i < len(lines):
        l = lines[i]
        if l.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells): rows.append(cells)
                i += 1
            n = max(len(r) for r in rows); width = (A4[0] - 36 * mm)
            first = 0.2 if n == 3 and "票" in rows[0][0] else None
            cw = [width * 0.1, width * 0.72, width * 0.18] if first else [width / n] * n
            t = Table([[Paragraph(esc(c), S["td"]) for c in r + [""] * (n - len(r))] for r in rows], colWidths=cw, repeatRows=1)
            t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d9cfc8")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f6ece9")),
                                   ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
            flow += [t, Spacer(1, 5)]; continue
        if l.startswith("### "): flow.append(Paragraph(esc(l[4:]), S["h3"]))
        elif l.startswith("## "): flow.append(Paragraph(esc(l[3:]), S["h2"]))
        elif l.startswith("# "): flow.append(Paragraph(esc(l[2:]), S["h1"]))
        elif re.match(r"\s{2,}(\d+\.|-)\s", l): flow.append(Paragraph(esc(re.sub(r"^\s+(\d+\.|-)\s", "", l)), S["li2"], bulletText=re.match(r"\s+(\d+\.|-)", l).group(1).replace("-", "•")))
        elif l.startswith("- "): flow.append(Paragraph(esc(l[2:]), S["li"], bulletText="•"))
        elif l.strip(): flow.append(Paragraph(esc(l), S["p"]))
        i += 1
    def footer(canvas, doc):
        canvas.setFont("JP", 7.5); canvas.setFillColor(MUTED)
        canvas.drawString(18 * mm, 10 * mm, "Stage AJ review / reviewer: Fable 5.2 / 2026-11-16")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"{doc.page}")
    doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
                            title="Stage AJ review", author="Fable 5.2", subject="LFM3 tool changes: independent evaluation review")
    doc.build(flow, onFirstPage=footer, onLaterPages=footer)
    return OUT

if __name__ == "__main__":
    print(build())
