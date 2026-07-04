#!/usr/bin/env python3
"""
Convert a plain-text cover letter to a clean A4 PDF.

Usage:
  python text_to_pdf_v2.py cover_letter.txt -o cover_letter.pdf
  pbpaste | python text_to_pdf_v2.py - -o cover_letter.pdf
  python text_to_pdf_v2.py cover_letter.txt -o cover_letter.pdf --title "Application"

Notes:
- No title is printed by default.
- Blank lines separate paragraphs.
- Manual line breaks are preserved, so signatures like:
    Vänliga hälsningar,
    Christoffer Isenberg
  stay on separate lines.
"""

from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer


def read_text(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def normalize_text(text: str) -> str:
    # Normalize line endings and remove common Markdown hard-line-break backslashes
    # from copied ChatGPT writing blocks.
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\\\s*\n", "\n", text)
    return text.strip()


def split_blocks(text: str) -> list[str]:
    # Split on one or more blank lines, keeping manual line breaks inside blocks.
    return [block.strip() for block in re.split(r"\n\s*\n+", text) if block.strip()]


def block_to_paragraph_html(block: str) -> str:
    lines = [line.strip() for line in block.split("\n")]
    # Escape text, then turn manual line breaks into real PDF line breaks.
    return "<br/>".join(html.escape(line) for line in lines if line)


def build_pdf(text: str, output: str, title: str | None = None) -> None:
    page_width, _ = A4

    # 25 mm margins give a centered, readable text column on A4.
    doc = SimpleDocTemplate(
        output,
        pagesize=A4,
        leftMargin=25 * mm,
        rightMargin=25 * mm,
        topMargin=25 * mm,
        bottomMargin=25 * mm,
        title=title or "Cover letter",
        author="Christoffer Isenberg",
    )

    styles = getSampleStyleSheet()
    body = ParagraphStyle(
        "Body",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=15.2,
        alignment=TA_LEFT,
        spaceAfter=0,
    )
    heading = ParagraphStyle(
        "Heading",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=20,
        spaceAfter=12,
    )

    story = []
    if title:
        story.append(Paragraph(html.escape(title), heading))
        story.append(Spacer(1, 8))

    blocks = split_blocks(normalize_text(text))
    for i, block in enumerate(blocks):
        story.append(Paragraph(block_to_paragraph_html(block), body))
        if i != len(blocks) - 1:
            story.append(Spacer(1, 10))

    doc.build(story)


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert a plain-text cover letter to PDF.")
    parser.add_argument("input", help="Input .txt file, or '-' to read from stdin")
    parser.add_argument("-o", "--output", required=True, help="Output PDF path")
    parser.add_argument("--title", default=None, help="Optional printed title. Omit for no visible title.")
    args = parser.parse_args()

    text = read_text(args.input)
    build_pdf(text, args.output, args.title)


if __name__ == "__main__":
    main()
