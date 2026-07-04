#!/usr/bin/env python3
"""
Convert a plain-text cover letter to a clean A4 PDF, with role/company injection
and dynamic filenames.

Usage:
  python3 text_to_pdf.py cover_letter.txt --role "Backendutvecklare" --company "VX Fiber"
  pbpaste | python3 text_to_pdf.py - --role "Junior Backendutvecklare" --company "Acme AB"

Explicit output still works and overrides dynamic filename:
  python3 text_to_pdf.py cover_letter.txt -o cover_letter.pdf

Default dynamic filename:
  Christoffer Isenberg - {date|yy-mm-dd} - {company} Cover Letter.pdf

Custom filename template:
  python3 text_to_pdf.py cover_letter.txt \
    --role "Backendutvecklare" \
    --company "VX Fiber" \
    --filename-template "{firstname} {lastname} - {date|yy-mm-dd} - {company} Cover Letter.pdf"

Supported text placeholders:
  {role}, {{role}}, [role], [[role]], <role>
  {company}, {{company}}, [company], [[company]], <company>

Supported filename placeholders:
  {firstname}, {first_name}, {lastname}, {last_name}, {role}, {company}
  {date}                       -> today's date as yyyy-mm-dd
  {date|yy-mm-dd}              -> e.g. 26-07-04
  {date|yyyy-mm-dd}            -> e.g. 2026-07-04
  {date|dd-mm-yyyy}            -> e.g. 04-07-2026

Notes:
- No visible title is printed by default.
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
from datetime import datetime
from pathlib import Path

from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer


PLACEHOLDER_PATTERNS = {
    "role": re.compile(r"(\{\{\s*role\s*\}\}|\{\s*role\s*\}|\[\[\s*role\s*\]\]|\[\s*role\s*\]|<\s*role\s*>)", re.IGNORECASE),
    "company": re.compile(r"(\{\{\s*company\s*\}\}|\{\s*company\s*\}|\[\[\s*company\s*\]\]|\[\s*company\s*\]|<\s*company\s*>)", re.IGNORECASE),
}

DEFAULT_FILENAME_TEMPLATE = "{firstname} {lastname} - {date|yy-mm-dd} - {company} Cover Letter.pdf"

DATE_TOKEN_RE = re.compile(r"\{\s*date(?:\|([^}]+))?\s*\}", re.IGNORECASE)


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


def apply_variables(text: str, role: str | None = None, company: str | None = None) -> str:
    """Replace placeholders with provided values.

    If --role is provided but no role placeholder exists, the script tries one
    conservative Swedish fallback replacement:
      "tjänsten som utvecklare" -> "tjänsten som <role>"
    This keeps old generic cover letters useful without forcing a rewrite.
    """
    replacements = {
        "role": role.strip() if role else None,
        "company": company.strip() if company else None,
    }

    role_replacements = 0
    company_replacements = 0

    if replacements["role"]:
        text, role_replacements = PLACEHOLDER_PATTERNS["role"].subn(replacements["role"], text)

    if replacements["company"]:
        text, company_replacements = PLACEHOLDER_PATTERNS["company"].subn(replacements["company"], text)

    # Backward-compatible convenience for the generic Swedish template.
    if replacements["role"] and role_replacements == 0:
        fallback_patterns = [
            (re.compile(r"tjänsten som utvecklare", re.IGNORECASE), f"tjänsten som {replacements['role']}"),
            (re.compile(r"rollen som utvecklare", re.IGNORECASE), f"rollen som {replacements['role']}"),
        ]
        for pattern, replacement in fallback_patterns:
            text, n = pattern.subn(replacement, text, count=1)
            if n:
                role_replacements += n
                break

    if replacements["role"] and role_replacements == 0:
        print(
            "Warning: --role was provided, but no {role} placeholder or generic Swedish role phrase was found.",
            file=sys.stderr,
        )

    if replacements["company"] and company_replacements == 0:
        print(
            "Warning: --company was provided, but no {company} placeholder was found.",
            file=sys.stderr,
        )

    return text


def split_blocks(text: str) -> list[str]:
    # Split on one or more blank lines, keeping manual line breaks inside blocks.
    return [block.strip() for block in re.split(r"\n\s*\n+", text) if block.strip()]


def block_to_paragraph_html(block: str) -> str:
    lines = [line.strip() for line in block.split("\n")]
    # Escape text, then turn manual line breaks into real PDF line breaks.
    return "<br/>".join(html.escape(line) for line in lines if line)


def build_pdf(text: str, output: str, title: str | None = None) -> None:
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


def format_date_token(match: re.Match[str]) -> str:
    raw_format = (match.group(1) or "yyyy-mm-dd").strip().lower()

    # Token mapping intentionally treats "mm" as month because this is only for dates.
    # Replace longest tokens first.
    replacements = [
        ("yyyy", "%Y"),
        ("yy", "%y"),
        ("mm", "%m"),
        ("dd", "%d"),
    ]
    strftime_format = raw_format
    for token, strftime_token in replacements:
        strftime_format = strftime_format.replace(token, strftime_token)

    return datetime.now().strftime(strftime_format)


def sanitize_filename(filename: str) -> str:
    """Make the generated filename safe while keeping normal Swedish/Unicode letters."""
    # Remove characters that are invalid on Windows/macOS/Linux filenames.
    filename = re.sub(r'[<>:"/\\|?*\x00-\x1F]', "", filename)

    # Clean up whitespace and separators created by empty placeholders.
    filename = re.sub(r"\s+", " ", filename).strip()
    filename = re.sub(r"\s+-\s+-\s+", " - ", filename)
    filename = re.sub(r"\s+-\s+Cover Letter", " Cover Letter", filename)
    filename = re.sub(r"\s+\.pdf$", ".pdf", filename, flags=re.IGNORECASE)

    if not filename.lower().endswith(".pdf"):
        filename += ".pdf"

    return filename


def render_filename_template(
    template: str,
    *,
    firstname: str,
    lastname: str,
    role: str | None,
    company: str | None,
) -> str:
    values = {
        "firstname": firstname,
        "first_name": firstname,
        "lastname": lastname,
        "last_name": lastname,
        "role": role or "",
        "company": company or "",
    }

    filename = template
    filename = DATE_TOKEN_RE.sub(format_date_token, filename)

    for key, value in values.items():
        filename = re.sub(r"\{\s*" + re.escape(key) + r"\s*\}", value, filename, flags=re.IGNORECASE)

    # Remove any unknown placeholders rather than leaving braces in the filename.
    filename = re.sub(r"\{[^}]+\}", "", filename)
    return sanitize_filename(filename)


def resolve_output_path(args: argparse.Namespace) -> Path:
    if args.output:
        return Path(args.output)

    filename = render_filename_template(
        args.filename_template,
        firstname=args.firstname,
        lastname=args.lastname,
        role=args.role,
        company=args.company,
    )
    return Path(args.out_dir) / filename


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert a plain-text cover letter to PDF.")
    parser.add_argument("input", help="Input .txt file, or '-' to read from stdin")
    parser.add_argument("-o", "--output", default=None, help="Output PDF path. Overrides dynamic filename generation.")
    parser.add_argument("--out-dir", default=".", help="Directory for dynamically generated PDFs. Default: current directory")
    parser.add_argument("--filename-template", default=DEFAULT_FILENAME_TEMPLATE, help="Dynamic filename template")
    parser.add_argument("--firstname", default="Christoffer", help="First name for filename templates")
    parser.add_argument("--lastname", default="Isenberg", help="Last name for filename templates")
    parser.add_argument("--title", default=None, help="Optional printed title. Omit for no visible title.")
    parser.add_argument("--role", default=None, help="Role to inject into {role} placeholders, e.g. 'Backendutvecklare'")
    parser.add_argument("--company", default=None, help="Company to inject into {company} placeholders, e.g. 'VX Fiber'")
    args = parser.parse_args()

    output_path = resolve_output_path(args)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    text = normalize_text(read_text(args.input))
    text = apply_variables(text, role=args.role, company=args.company)
    build_pdf(text, str(output_path), args.title)

    print(f"Created: {output_path}")


if __name__ == "__main__":
    main()
