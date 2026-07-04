# Cover Letter PDF Generator

A small command-line tool for turning a plain-text cover letter into a clean A4 PDF.

It supports reusable templates, role/company injection, dynamic filenames, and optional TOML configuration so you do not have to rewrite or rename the same cover letter manually for every job application.

## Features

- Convert a `.txt` cover letter to PDF
- Read text from a file or from stdin
- Inject values such as `{role}` and `{company}` into your template
- Generate filenames automatically from your name, date, company, and role
- Keep personal defaults in a local TOML config file
- Preserve manual line breaks, including signatures
- Works well for Swedish and English cover letters

## Requirements

- Python 3.11+
- `reportlab`

Install the dependency:

```bash
python3 -m pip install reportlab
```

If you use a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install reportlab
```

## Quick start

Create a cover letter template:

```txt
Hej,

Jag vill gärna söka tjänsten som {role} hos {company}.

Jag har skrivit kod sedan början av 2000-talet och trivs med att arbeta med backend, API:er, databaser och hållbara tekniska lösningar.

Vänliga hälsningar,
Your Name
```

Generate a PDF:

```bash
python3 text_to_pdf_v5.py cover_letter.txt \
  --role "Backendutvecklare" \
  --company "Example AB"
```

The script will create a PDF using the configured filename template.

## Using clipboard input

On macOS, you can copy your cover letter text and run:

```bash
pbpaste | python3 text_to_pdf_v5.py - \
  --role "Junior Backendutvecklare" \
  --company "Example AB"
```

Use `-` as the input path to read from stdin.

## Configuration file

Copy the example config:

```bash
cp coverletter.config.example.toml coverletter.toml
```

Edit `coverletter.toml`:

```toml
[defaults]
firstname = "YourFirstName"
lastname = "YourLastName"
out_dir = "generated"
filename_template = "{firstname} {lastname} - {date|yy-mm-dd} - {company} Cover Letter.pdf"

# Optional defaults. Leave these commented out if you prefer passing them per application.
# role = "Backendutvecklare"
# company = "Example AB"
# title = ""

[pdf]
author = "Your Name"
margin_mm = 25
font_name = "Helvetica"
font_size = 10.5
leading = 15.2
```

Then run:

```bash
python3 text_to_pdf_v5.py cover_letter.txt \
  --role "Backendutvecklare" \
  --company "VX Fiber"
```

CLI arguments override values from the config file.

## Config lookup

By default, the script looks for one of these files in the current directory:

```txt
coverletter.toml
.coverletter.toml
cover_letter.toml
.cover_letter.toml
```

You can also pass a config file explicitly:

```bash
python3 text_to_pdf_v5.py cover_letter.txt \
  --config ~/coverletter.toml \
  --role "Backendutvecklare" \
  --company "Example AB"
```

Disable config loading:

```bash
python3 text_to_pdf_v5.py cover_letter.txt --no-config
```

## Template placeholders

The script supports these placeholders inside the cover letter text:

```txt
{role}
{{role}}
[role]
[[role]]
<role>

{company}
{{company}}
[company]
[[company]]
<company>
```

Example:

```txt
Jag vill gärna söka tjänsten som {role} hos {company}.
```

With:

```bash
--role "Backendutvecklare" --company "Example AB"
```

The line becomes:

```txt
Jag vill gärna söka tjänsten som Backendutvecklare hos Example AB.
```

## Dynamic filenames

If you do not pass `-o` or `--output`, the script creates the output filename from the configured filename template.

Default template:

```txt
{firstname} {lastname} - {date|yy-mm-dd} - {company} Cover Letter.pdf
```

Supported filename placeholders:

```txt
{firstname}
{first_name}
{lastname}
{last_name}
{role}
{company}
{date}
{date|yy-mm-dd}
{date|yyyy-mm-dd}
{date|dd-mm-yyyy}
```

Example:

```bash
python3 text_to_pdf_v5.py cover_letter.txt \
  --firstname "Ada" \
  --lastname "Lovelace" \
  --role "Backend Developer" \
  --company "Example AB"
```

May create:

```txt
Ada Lovelace - 26-07-04 - Example AB Cover Letter.pdf
```

You can override the filename completely:

```bash
python3 text_to_pdf_v5.py cover_letter.txt -o cover_letter.pdf
```

## Optional visible title

By default, the PDF has no visible title. This is usually best for cover letters.

To add one:

```bash
python3 text_to_pdf_v5.py cover_letter.txt --title "Cover Letter"
```

## Recommended project structure

```txt
.
├── text_to_pdf_v5.py
├── coverletter.config.example.toml
├── cover_letter_template.txt
├── README.md
└── generated/
```

## Recommended `.gitignore`

```gitignore
# Local config / generated files
coverletter.toml
generated/

# Python
.venv/
venv/
__pycache__/
*.py[cod]
.pytest_cache/
.mypy_cache/
.ruff_cache/

# OS / editor
.DS_Store
.vscode/
.idea/
```

Commit the example config, but keep your personal `coverletter.toml` out of Git.

## CLI reference

```txt
usage: text_to_pdf_v5.py input [options]

positional arguments:
  input                 Input .txt file, or '-' to read from stdin

options:
  -o, --output          Output PDF path. Overrides dynamic filename generation.
  --config              Path to a TOML settings file
  --no-config           Do not load any settings file
  --out-dir             Directory for dynamically generated PDFs
  --filename-template   Dynamic filename template
  --firstname           First name for filename templates
  --lastname            Last name for filename templates
  --title               Optional printed title. Omit for no visible title.
  --role                Role to inject into role placeholders
  --company             Company to inject into company placeholders
  --author              PDF metadata author
  --margin-mm           A4 page margin in millimetres
  --font-name           ReportLab font name, e.g. Helvetica
  --font-size           Body font size
  --leading             Line height / leading
```

## Notes

- Blank lines separate paragraphs.
- Manual line breaks inside a paragraph are preserved.
- The script removes copied ChatGPT hard-line-break backslashes before rendering.
- If a role is provided but no role placeholder exists, the script tries a conservative Swedish fallback replacement:
  - `tjänsten som utvecklare` -> `tjänsten som <role>`
  - `rollen som utvecklare` -> `rollen som <role>`

## License

This project is licensed under the MIT License. See [LICENSE](./LICENSE) for details.
