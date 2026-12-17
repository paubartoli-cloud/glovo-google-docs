---
name: glovo-google-docs
description: "Create and update native, editable Google Docs in the Glovo visual style (Glovo Yellow cover banner, Montserrat typography, Mint KPI tiles, Teal data tables, Glopi mascot callouts, Before/After comparison cards, and inline icons from google-presentation-kit) using glovogdoc.py and the gdocs CLI. Use when: (1) creating a Glovo-branded Google Doc one-pager, initiative brief, PRD, or stakeholder memo, (2) converting notes or data into a formatted Google Doc in Glovo style, (3) upgrading a plain Google Doc to the Glovo visual system. For local static A4 PDFs use glovo-docs; for Google Slides decks use glovo-google-slides."
---

# Glovo Google Docs (`glovo-google-docs`)

Creates **native, editable Google Docs** in the Glovo visual identity — the Google Docs sibling of `glovo-google-slides` (Slides) and `glovo-docs` (local Chrome PDF).

## Critical Rules

1. **Confirm before mutating Drive**: Ask before creating a new Google Doc or overwriting an existing one. If an existing doc has unresolved stakeholder comments (`publish()` checks automatically), never overwrite in place without explicit approval — offer a new tab (`tab=...`) instead.
2. **Never invent numbers**: Every figure must come from verified data or user input. Label placeholders explicitly as `ILLUSTRATIVE DATA`.
3. **External-sharing guard**: Internal `google-presentation-kit` illustrations/mascots are not cleared for external parties. Set `external=True` whenever the audience includes partners, 3PLs, vendors, or external stakeholders (allows only Glovo wordmark logos).
4. **Always visually audit exported pages**: After `d.publish(..., export_pdf='/tmp/preview.pdf')`, read the exported PDF/PNG pages to verify page breaks, table column wrapping, and spacing before sharing the link.
5. **Left-aligned body (`START`)**: Never justify body paragraphs in Google Docs tables/callouts; `GDoc` enforces crisp `START` alignment with `Montserrat` `9.5pt` and `515pt` content width (`40pt` side margins).

## Prerequisites

- **`gdocs` CLI** authenticated (`gdocs --version`; see the `gdocs` skill for auth/permissions).
- **Python 3.10+** with **Pillow** (`python3 -c "import PIL"`), used to pre-scale PNG icons at `96 DPI` (`1 px = 0.75 pt` in Google Docs).
- **`google-presentation-kit`** cloned at `~/google-presentation-kit` (or `GLOVO_KIT` env var) for Glovo logos, Glopi mascots, spots, stickers, and country flags (read-only; never edit the kit). Local custom PNG paths also work directly.

## Workflow

### 1. Clarify Brief & Find Assets

- Confirm audience (`external=False` internal vs `external=True` external), language (stakeholder one-pagers default to **English**), target page count (typically 1 or 2 crisp pages), and whether to create a new doc or target an existing `DOC_ID` / `TAB_ID`.
- Search Glovo asset keys when icons/mascots add meaning:
  ```bash
  node ~/google-presentation-kit/google-slides-kit/preview/assets.js search <keyword>
  ```
  Common high-signal keys: `logo-glovo-wordmark`, `mascot-thinking`, `mascot-rocket-rider`, `mascot-superhero`, `spot-growth-chart-stairs`, `spot-shield-pin`, `spot-bag-grey-padlock`, `spot-order-phone`, `spot-checklist`, `sticker-check-circle-green`, `sticker-cross-circle-red`.

### 2. Author `build_gdoc.py` in a Scratch Folder

Write the build script in your working/scratch directory (never inside this skill folder) importing `GDoc`, `run`, and `pill` from `glovogdoc.py`:

```python
import os, sys
for p in ('~/.claude/skills/glovo-google-docs', '~/.gemini/config/plugins/claude-code/skills/glovo-google-docs'):
    ep = os.path.expanduser(p)
    if os.path.isdir(ep) and ep not in sys.path:
        sys.path.insert(0, ep)

from glovogdoc import GDoc, run, pill, GLOVO_DEEP, GLOVO_GREEN, RED

d = GDoc(
    title='Initiative Title — One-Pager',
    footer='Glovo · Team Name — Internal Use Only · Initiative Title (Dec 2026)',
    external=False,
)

# 1. Glovo Yellow cover banner (wordmark + optional flag + kicker + title + white pills + mascot)
d.cover(
    title='Initiative Title',
    subtitle='One-sentence value proposition explaining the problem solved and expected impact.',
    kicker='GLOVO · TEAM NAME · INITIATIVE ONE-PAGER',
    pills=['Owners: Name Surname', 'Review: Stakeholder Name', 'Q1 Pilot'],
    mascot='mascot-rocket-rider',
)

# 2. Numbered section + rich paragraph (`**bold**` and `==deep-green accent==` supported)
d.section('Problem Statement & Context', icon='spot-growth-chart-stairs')
d.text(
    'Clear explanation of **what happens today** and why it drives ==measurable business impact== '
    'across key segments (ILLUSTRATIVE DATA).'
)

# 3. 3-tile Mint KPI row
d.kpis([
    ('98.4%', 'Illustrative baseline\naccuracy metric', 'spot-shield-pin'),
    ('1.9×', 'Illustrative uplift on\npriority segment', 'spot-growth-chart-stairs'),
    ('-35%', 'Target reduction in\nhandoff friction', 'spot-bag-grey-padlock'),
])

# 4. Teal-header data table with zebra striping & highlighted summary rows
d.caption('Illustrative breakdown across segments (ILLUSTRATIVE DATA):')
d.table(
    headers=['Segment', 'Share', 'Baseline Rate', 'Target Impact'],
    rows=[
        ['Segment A (Standard)', '72%', '0.18%', 'Baseline'],
        ['Segment B (Multi-item)', '21%', '0.42%', '-30% target'],
        ['Segment C (Priority)', '7%', '0.11%', 'Best-in-class'],
    ],
    col_widths=[185, 90, 115, 125],  # sum = 515 pt
    row_highlights={1: 'cream', 2: 'mint'},
    bold_rows=(2,),
)

# 5. Glovo Cream callout card with Thinking Glopi
d.callout(
    title='Key Analytical Takeaway',
    body='Highlighting ==actionable comparisons== helps stakeholders align quickly on scope (ILLUSTRATIVE DATA).',
    icon='mascot-thinking',
    source='Source: Illustrative example — replace with verified tables.',
)

d.page_break()

# 6. Side-by-side Coral vs Mint Before/After comparison cards
d.section('Proposed Experience & Rollout Plan', icon='spot-shield-pin', space_above=2)
d.comparison(
    left_title='TODAY — Exposed Workflow',
    left_body='Current friction or vulnerability exposed in the app experience.',
    right_title='PROPOSED — Guardrailed Workflow',
    right_body='Clean experience with ==automated verification== and zero operational friction.',
)

# 7. Custom Glovo-icon guardrail bullets + 3-step cards + interactive alignment checkboxes
d.icon_bullets([
    ('sticker-check-circle-green', 'In Scope (99.5%)', 'All pre-packed partner and MFC orders.', GLOVO_GREEN),
    ('sticker-cross-circle-red', 'Out of Scope (0.5%)', 'Shopper flows where item picking is required.', RED),
])
d.steps([
    ('Surface Audit', 'Map app screens, payloads & handling tags.', 'spot-order-phone'),
    ('Controlled A/B Pilot', 'Run randomized split in priority cities.', 'spot-checklist'),
    ('Guardrail Check & Scale', 'Verify neutral ops metrics before 100% rollout.', 'mascot-superhero'),
])
d.checkboxes([
    ('Product & Eng Scope', 'Confirm all client surfaces and edge-case tags.'),
    ('Experiment Design', 'Align on split unit, pilot cities, and launch window.'),
])

# Create new doc (or pass existing DOC_ID) and publish + export preview PDF
doc_id, _ = GDoc.create_doc('Initiative Title — One-Pager')
url = d.publish(doc_id, export_pdf='/tmp/preview.pdf')
print('Published:', url)
```

### 3. How `publish()` Works Under the Hood

`GDoc.publish()` automates four Google Docs API quirks so layouts stay crisp and drift-free:
1. **Batch structure**: Writes margins (`26/24/40/40 pt`), `Montserrat` defaults, banners, tables, and `[[IMG_NNN]]` ASCII placeholders via `gdocs mutate batch --replace-all`.
2. **Reverse UTF-16 image injection**: Pre-scales PNGs to exact `96 DPI` pixel bounds, reads `gdocs readonly dump-body`, computes exact UTF-16 code-unit offsets (`len(s.encode('utf-16-le')) // 2`), and inserts images from **highest index to lowest** so earlier indices never shift.
3. **Single-call marker cleanup**: Strips all `[[IMG_NNN]]` tokens in one batched `gdocs mutate sed` call.
4. **Spacer & padding polish**: Shrinks Google Docs' mandatory blank `\n` paragraphs between adjacent tables to `2pt`, tightens data-table vertical cell padding to `3.5pt`, and centers the muted italic footer without a trailing blank page.

## Design & Density Guidelines

- **Column widths**: Must sum to `515` (`content_width` for `40pt` left/right margins on paged docs).
- **Icon sizing at 96 DPI**: Cover wordmark `94×29 px`, cover mascot `115×125 px`, country flag `16×16 px`, section icon `26×26 px`, KPI/step icon `33–35 px`, inline bullet sticker `18–21 px`, callout mascot `52×66 px`.
- **Restraint**: One clear visual anchor per section; avoid stacking more than 3 card rows on a single page so a 2-page brief never spills 3 orphan lines onto page 3.

## Validation Checklist

- [ ] Audience checked (`external=True` set if shared outside Glovo)
- [ ] Existing doc checked for open comments before `--replace-all`
- [ ] Table `col_widths` sum to `515` and text is `START`-aligned (never justified)
- [ ] Exported `/tmp/preview.pdf` visually inspected (clean page count, no clipped columns, no leftover `[[IMG_...]]` tokens)
- [ ] Clickable `https://docs.google.com/document/d/.../edit` link returned to the user
