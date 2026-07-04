#!/usr/bin/env python3
"""
Convert a plain-text cover letter to a clean A4 PDF, with role/company injection,
dynamic filenames, and optional TOML settings.

Basic usage:
  python3 text_to_pdf.py cover_letter.txt --role "Backendutvecklare" --company "VX Fiber"
  pbpaste | python3 text_to_pdf.py - --role "Junior Backendutvecklare" --company "Acme AB"

With a settings file:
  cp coverletter.config.example.toml coverletter.toml
  python3 text_to_pdf.py cover_letter.txt --company "VX Fiber" --role "Backendutvecklare"

Config lookup:
  By default, the script looks for one of these files in the current directory:
    coverletter.toml
    .coverletter.toml
    cover_letter.toml
    .cover_letter.toml

  You can also pass a config explicitly:
    python3 text_to_pdf.py cover_letter.txt --config ~/coverletter.toml

Precedence:
  CLI arguments override settings file values.
  Settings file values override built-in defaults.

Explicit output still works and overrides dynamic filename:
  python3 text_to_pdf.py cover_letter.txt -o cover_letter.pdf

Default dynamic filename:
  Christoffer Isenberg - {date|yy-mm-dd} - {company} Cover Letter.pdf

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
from typing import Any

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover - for older Python versions
    tomllib = None  # type: ignore[assignment]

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
DEFAULT_CONFIG_CANDIDATES = (
    "coverletter.toml",
    ".coverletter.toml",
    "cover_letter.toml",
    ".cover_letter.toml",
)

BUILTIN_DEFAULTS: dict[str, Any] = {
    "firstname": "Christoffer",
    "lastname": "Isenberg",
    "role": None,
    "company": None,
    "title": None,
    "out_dir": ".",
    "filename_template": DEFAULT_FILENAME_TEMPLATE,
    "author": "Christoffer Isenberg",
    "margin_mm": 25,
    "font_name": "Helvetica",
    "font_size": 10.5,
    "leading": 15.2,
}

CONFIG_DEFAULT_KEYS = {
    "firstname",
    "lastname",
    "role",
    "company",
    "title",
    "out_dir",
    "filename_template",
}

CONFIG_PDF_KEYS = {
    "author",
    "margin_mm",
    "font_name",
    "font_size",
    "leading",
}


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


def clean_optional_string(value: Any) -> str | None:
    if value is None:
        return None
    value = str(value).strip()
    return value if value else None


def find_default_config() -> Path | None:
    for filename in DEFAULT_CONFIG_CANDIDATES:
        path = Path(filename)
        if path.is_file():
            return path
    return None


def read_toml(path: Path) -> dict[str, Any]:
    if tomllib is None:
        raise RuntimeError(
            "TOML settings require Python 3.11+ or the 'tomli' package. "
            "Either upgrade Python or install tomli."
        )

    with path.open("rb") as f:
        loaded = tomllib.load(f)

    if not isinstance(loaded, dict):
        raise ValueError(f"Config file is not a TOML table: {path}")

    return loaded


def load_config_values(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {}

    data = read_toml(path)
    values: dict[str, Any] = {}

    # Allow both [defaults] and top-level keys for small personal configs.
    defaults_section = data.get("defaults", {})
    if defaults_section is None:
        defaults_section = {}
    if not isinstance(defaults_section, dict):
        raise ValueError("[defaults] must be a TOML table")

    for key in CONFIG_DEFAULT_KEYS:
        if key in data:
            values[key] = data[key]
        if key in defaults_section:
            values[key] = defaults_section[key]

    pdf_section = data.get("pdf", {})
    if pdf_section is None:
        pdf_section = {}
    if not isinstance(pdf_section, dict):
        raise ValueError("[pdf] must be a TOML table")

    for key in CONFIG_PDF_KEYS:
        if key in data:
            values[key] = data[key]
        if key in pdf_section:
            values[key] = pdf_section[key]

    return values


def coerce_settings(raw: dict[str, Any]) -> dict[str, Any]:
    settings = dict(raw)

    for key in ("firstname", "lastname", "out_dir", "filename_template", "font_name", "author"):
        if key in settings and settings[key] is not None:
            settings[key] = str(settings[key]).strip()

    for key in ("role", "company", "title"):
        if key in settings:
            settings[key] = clean_optional_string(settings[key])

    for key in ("margin_mm", "font_size", "leading"):
        if key in settings and settings[key] is not None:
            try:
                settings[key] = float(settings[key])
            except (TypeError, ValueError):
                raise ValueError(f"Config value '{key}' must be a number") from None

    return settings


def merge_settings(args: argparse.Namespace) -> dict[str, Any]:
    config_path: Path | None = None

    if not args.no_config:
        config_path = Path(args.config).expanduser() if args.config else find_default_config()

    settings = dict(BUILTIN_DEFAULTS)

    if config_path:
        config_values = coerce_settings(load_config_values(config_path))
        settings.update(config_values)

    # CLI overrides config, but only when the CLI arg was actually provided.
    cli_mapping = {
        "firstname": args.firstname,
        "lastname": args.lastname,
        "role": args.role,
        "company": args.company,
        "title": args.title,
        "out_dir": args.out_dir,
        "filename_template": args.filename_template,
        "author": args.author,
        "margin_mm": args.margin_mm,
        "font_name": args.font_name,
        "font_size": args.font_size,
        "leading": args.leading,
    }

    for key, value in cli_mapping.items():
        if value is not None:
            settings[key] = value

    settings = coerce_settings(settings)

    if config_path:
        settings["_config_path"] = str(config_path)

    return settings


def apply_variables(text: str, role: str | None = None, company: str | None = None) -> str:
    """Replace placeholders with provided values.

    If a role is provided but no role placeholder exists, the script tries one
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
            "Warning: role was provided, but no {role} placeholder or generic Swedish role phrase was found.",
            file=sys.stderr,
        )

    if replacements["company"] and company_replacements == 0:
        print(
            "Warning: company was provided, but no {company} placeholder was found.",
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


def build_pdf(text: str, output: str, settings: dict[str, Any]) -> None:
    margin = float(settings["margin_mm"]) * mm
    title = settings.get("title")

    doc = SimpleDocTemplate(
        output,
        pagesize=A4,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=margin,
        bottomMargin=margin,
        title=title or "Cover letter",
        author=settings.get("author") or "",
    )

    styles = getSampleStyleSheet()
    body = ParagraphStyle(
        "Body",
        parent=styles["BodyText"],
        fontName=settings["font_name"],
        fontSize=float(settings["font_size"]),
        leading=float(settings["leading"]),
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


def resolve_output_path(args: argparse.Namespace, settings: dict[str, Any]) -> Path:
    if args.output:
        return Path(args.output)

    filename = render_filename_template(
        settings["filename_template"],
        firstname=settings["firstname"],
        lastname=settings["lastname"],
        role=settings.get("role"),
        company=settings.get("company"),
    )
    return Path(settings["out_dir"]) / filename


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert a plain-text cover letter to PDF.")
    parser.add_argument("input", help="Input .txt file, or '-' to read from stdin")
    parser.add_argument("-o", "--output", default=None, help="Output PDF path. Overrides dynamic filename generation.")
    parser.add_argument("--config", default=None, help="Path to a TOML settings file")
    parser.add_argument("--no-config", action="store_true", help="Do not load any settings file")
    parser.add_argument("--out-dir", default=None, help="Directory for dynamically generated PDFs")
    parser.add_argument("--filename-template", default=None, help="Dynamic filename template")
    parser.add_argument("--firstname", default=None, help="First name for filename templates")
    parser.add_argument("--lastname", default=None, help="Last name for filename templates")
    parser.add_argument("--title", default=None, help="Optional printed title. Omit for no visible title.")
    parser.add_argument("--role", default=None, help="Role to inject into {role} placeholders, e.g. 'Backendutvecklare'")
    parser.add_argument("--company", default=None, help="Company to inject into {company} placeholders, e.g. 'VX Fiber'")
    parser.add_argument("--author", default=None, help="PDF metadata author")
    parser.add_argument("--margin-mm", type=float, default=None, help="A4 page margin in millimetres")
    parser.add_argument("--font-name", default=None, help="ReportLab font name, e.g. Helvetica")
    parser.add_argument("--font-size", type=float, default=None, help="Body font size")
    parser.add_argument("--leading", type=float, default=None, help="Line height / leading")
    args = parser.parse_args()

    settings = merge_settings(args)
    output_path = resolve_output_path(args, settings)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    text = normalize_text(read_text(args.input))
    text = apply_variables(text, role=settings.get("role"), company=settings.get("company"))
    build_pdf(text, str(output_path), settings)

    if settings.get("_config_path"):
        print(f"Using config: {settings['_config_path']}")
    print(f"Created: {output_path}")


if __name__ == "__main__":
    main()
