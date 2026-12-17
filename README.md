# `glovo-google-docs` — Native Google Docs Skill in Glovo Style

Create **native, editable Google Docs** with the Glovo look and feel — Glovo Yellow (`#F2CC38`) cover banners, `Montserrat` typography, Mint (`#E9F6F2`) KPI cards, Teal (`#00A082`) data tables, Glopi mascot callouts, Coral/Mint Before-vs-After cards, and inline icons from `Glovo/google-presentation-kit`.

| Deliverable | Skill |
|---|---|
| **Editable Google Doc** (collaborative review, comments, tabs) | **`glovo-google-docs`** *(this repo)* |
| **Static A4 PDF** rendered locally via Chrome | `glovo-docs` |
| **Native Google Slides deck** | `glovo-google-slides` |

---

## Features

- **Zero-boilerplate Python builder (`glovogdoc.py`)**: Compose `cover()`, `section()`, `text()`, `kpis()`, `table()`, `callout()`, `comparison()`, `icon_bullets()`, `steps()`, `checkboxes()`, `figure()`, and `footer_line()`.
- **Drift-free inline Glovo icons**: Automatically pre-scales assets from `~/google-presentation-kit` at `96 DPI`, computes exact UTF-16 code-unit offsets (`len(s.encode('utf-16-le')) // 2`), inserts images from highest index to lowest so offsets never shift, and strips marker tokens in a single batched `gdocs mutate sed` call.
- **Google Docs spacing polish**: Shrinks auto-inserted blank lines between tables to `2pt`, compacts table cell padding (`3.5pt`), and cleans trailing footer newlines so 1-pagers and 2-pagers fit cleanly without spilling onto an extra page.
- **Safety guardrails**:
  - Blocks overwriting documents with unresolved stakeholder comments unless explicitly approved (or directed to a new tab).
  - Enforces `external=True` asset restrictions (only Glovo wordmarks allowed on external docs).

---

## Prerequisites

1. **`gdocs` CLI** installed and authenticated (via the Antigravity / Claude Google Docs plugin).
2. **Python 3.10+** with **Pillow**:
   ```bash
   python3 -m pip install Pillow
   ```
3. *(Optional, recommended for Glovo icons/mascots)* Clone Glovo's internal asset kit to `~/google-presentation-kit`:
   ```bash
   git clone https://github.com/Glovo/google-presentation-kit.git ~/google-presentation-kit
   ```
   *(Custom local PNG paths also work without the kit.)*

---

## Installation

### Claude Code

```bash
mkdir -p ~/.claude/skills
git clone https://github.com/paubartoli-cloud/glovo-google-docs.git ~/.claude/skills/glovo-google-docs
```

### Antigravity / Gemini

```bash
mkdir -p ~/.gemini/skills
git clone https://github.com/paubartoli-cloud/glovo-google-docs.git ~/.gemini/skills/glovo-google-docs
```

*(If you use the migrated `claude-code` plugin directory in Antigravity, copy or symlink into `~/.gemini/config/plugins/claude-code/skills/glovo-google-docs`.)*

---

## Quick Start

Run a local dry-run test (generates `gdoc_batch.json` and resized 96-DPI PNG icons without touching Google Drive):

```bash
python3 examples/example_onepager.py --dry-run
```

Create and publish a live Glovo-formatted Google Doc (and export `/tmp/example_onepager.pdf` for visual inspection):

```bash
python3 examples/example_onepager.py --create
```

Or publish into an existing Google Doc ID (or specific tab):

```bash
python3 examples/example_onepager.py --doc-id <DOCUMENT_ID> [--tab <TAB_ID>]
```

---

## Building Blocks Overview

| Method | Visual Output |
|---|---|
| `d.cover(title, subtitle, kicker, pills, mascot, flag)` | Glovo Yellow (`#F2CC38`) 2-column header with Glovo wordmark, optional flag, white pill badges, and Glopi mascot |
| `d.section(title, icon)` | Numbered `13.5pt` bold `#006B58` section header with 26px inline Glovo icon |
| `d.text(content)` | `START`-aligned `Montserrat` body paragraph supporting `**bold**` and `==deep-green==` inline markup |
| `d.kpis([(value, caption, icon), ...])` | 2–4 Mint (`#E9F6F2`) KPI cards separated by `3pt` white borders |
| `d.table(headers, rows, col_widths, row_highlights)` | Teal (`#00A082`) header table with zebra rows and `'cream'` / `'mint'` / `'coral'` highlights |
| `d.callout(title, body, icon, source, tone)` | Cream (`#FDF4D6`) or Mint (`#E9F6F2`) callout box with left mascot and italic source line |
| `d.comparison(left_title, left_body, right_title, right_body)` | Coral (`#FCE8E6`) vs Mint (`#E9F6F2`) Before/After cards |
| `d.icon_bullets([(icon, label, body, color), ...])` | Indented guardrail/scope rows with 18px Glovo stickers/spots |
| `d.steps([(title, body, icon), ...])` | Horizontal grey-to-mint rollout step cards |
| `d.checkboxes([(lead, body), ...])` | Native interactive `BULLET_CHECKBOX` stakeholder alignment items |
| `d.figure(path_or_key, crop, blur, caption)` | Centered chart/screenshot with optional crop & PII Gaussian blur |

---

## Repository Structure

```text
glovo-google-docs/
├── SKILL.md                  # Agent skill instructions & trigger metadata
├── glovogdoc.py              # Reusable Glovo Google Docs builder & gdocs publisher
├── examples/
│   └── example_onepager.py   # End-to-end illustrative 2-page one-pager (--dry-run / --create)
└── README.md                 # Setup, installation & API reference
```
