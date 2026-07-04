#!/usr/bin/env python3
"""
Convert a plain text or lightly-markdown formatted cover letter to a PDF.

Usage:
  python text_to_pdf.py cover_letter.txt -o cover_letter.pdf
  pbpaste | python text_to_pdf.py - -o cover_letter.pdf

Supported formatting:
  # Heading
  Blank lines separate paragraphs
  - Bullet item
  --- page break
"""

from __future__ import annotations

import argparse
import html
import os
import sys
from pathlib import Path

from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)


def register_font() -> tuple[str, str]:
    """Register a Unicode-capable font if available; fall back to Helvetica."""
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/Library/Fonts/Arial Unicode.ttf",
    ]

    bold_candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    ]

    regular = next((p for p in candidates if os.path.exists(p)), None)
    bold = next((p for p in bold_candidates if os.path.exists(p)), None)

    if regular:
        pdfmetrics.registerFont(TTFont("BodyFont", regular))
        if bold:
            pdfmetrics.registerFont(TTFont("BodyFont-Bold", bold))
            return "BodyFont", "BodyFont-Bold"
        return "BodyFont", "BodyFont"

    return "Helvetica", "Helvetica-Bold"


def read_text(input_path: str) -> str:
    if input_path == "-":
        return sys.stdin.read()
    return Path(input_path).read_text(encoding="utf-8")


def build_story(text: str, title: str | None, font_name: str, bold_font_name: str):
    styles = getSampleStyleSheet()

    body = ParagraphStyle(
        "Body",
        parent=styles["BodyText"],
        fontName=font_name,
        fontSize=10.8,
        leading=15.5,
        alignment=TA_LEFT,
        spaceAfter=6,
    )

    heading = ParagraphStyle(
        "Heading",
        parent=body,
        fontName=bold_font_name,
        fontSize=15,
        leading=19,
        spaceAfter=12,
    )

    small_heading = ParagraphStyle(
        "SmallHeading",
        parent=body,
        fontName=bold_font_name,
        fontSize=11.5,
        leading=16,
        spaceBefore=8,
        spaceAfter=4,
    )

    bullet_style = ParagraphStyle(
        "Bullet",
        parent=body,
        leftIndent=0,
        firstLineIndent=0,
        spaceAfter=3,
    )

    story = []
    if title:
        story.append(Paragraph(html.escape(title), heading))

    paragraphs: list[str] = []
    current: list[str] = []

    def flush_paragraph() -> None:
        nonlocal current
        if current:
            paragraphs.append(" ".join(line.strip() for line in current).strip())
            current = []

    # Convert text into paragraph chunks while preserving bullets and headings.
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            flush_paragraph()
            paragraphs.append("")
        elif line == "---":
            flush_paragraph()
            paragraphs.append("__PAGE_BREAK__")
        elif line.startswith("# ") or line.startswith("## ") or line.startswith("- "):
            flush_paragraph()
            paragraphs.append(line)
        else:
            current.append(line)
    flush_paragraph()

    # Remove repeated blank paragraph markers.
    cleaned: list[str] = []
    for p in paragraphs:
        if p == "" and (not cleaned or cleaned[-1] == ""):
            continue
        cleaned.append(p)

    bullet_buffer: list[str] = []

    def flush_bullets() -> None:
        nonlocal bullet_buffer
        if not bullet_buffer:
            return
        items = [
            ListItem(
                Paragraph(html.escape(item), bullet_style),
                leftIndent=8,
            )
            for item in bullet_buffer
        ]
        story.append(
            ListFlowable(
                items,
                bulletType="bullet",
                start="bulletchar",
                bulletFontName=font_name,
                bulletFontSize=8,
                leftIndent=14,
            )
        )
        story.append(Spacer(1, 4))
        bullet_buffer = []

    for p in cleaned:
        if p == "":
            flush_bullets()
            story.append(Spacer(1, 5))
            continue

        if p == "__PAGE_BREAK__":
            flush_bullets()
            story.append(PageBreak())
            continue

        if p.startswith("- "):
            bullet_buffer.append(p[2:].strip())
            continue

        flush_bullets()

        if p.startswith("## "):
            story.append(Paragraph(html.escape(p[3:].strip()), small_heading))
        elif p.startswith("# "):
            story.append(Paragraph(html.escape(p[2:].strip()), heading))
        else:
            story.append(Paragraph(html.escape(p), body))

    flush_bullets()
    return story


def convert_text_to_pdf(input_path: str, output_path: str, title: str | None = None) -> None:
    font_name, bold_font_name = register_font()
    text = read_text(input_path).strip()

    if not text:
        raise ValueError("Input text is empty.")

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=22 * mm,
        leftMargin=22 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title=title or "Cover Letter",
        author="Christoffer Isenberg",
    )

    story = build_story(text, title, font_name, bold_font_name)
    doc.build(story)


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert plain text to a clean PDF cover letter.")
    parser.add_argument("input", help="Input .txt file, or '-' to read from stdin")
    parser.add_argument("-o", "--output", default="cover_letter.pdf", help="Output PDF path")
    parser.add_argument("--title", default=None, help="Optional title shown at the top of the PDF")
    args = parser.parse_args()

    try:
        convert_text_to_pdf(args.input, args.output, args.title)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Created: {args.output}")


if __name__ == "__main__":
    main()
