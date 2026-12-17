"""Glovo-styled native Google Docs builder via the gdocs CLI.

Sibling of `glovo-google-slides` (Google Slides) and `glovo-docs` (local A4 PDF).
Builds editable, stakeholder-ready Google Docs with Glovo Yellow cover banners,
Montserrat typography, Mint KPI tiles, Teal data tables, Glopi mascot callouts,
Before/After cards, and inline icons from `google-presentation-kit` (read-only).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Iterable, Sequence

# Glovo Brand & Document Palette
FONT = 'Montserrat'
GLOVO_YELLOW = '#F2CC38'
GLOVO_GREEN = '#00A082'
GLOVO_DEEP = '#006B58'
GLOVO_MINT = '#E9F6F2'
GLOVO_CREAM = '#FDF4D6'
CORAL_BG = '#FCE8E6'
CARD_GREY = '#F4F6F8'
ZEBRA_GREY = '#F8F9FA'
BORDER_GREY = '#DADCE0'
INK = '#202124'
DARK_INK = '#1D1D1D'
MUTED = '#5F6368'
RED = '#C5221F'
WHITE = '#FFFFFF'

TONE_COLORS = {
    'cream': (GLOVO_CREAM, GLOVO_YELLOW),
    'mint': (GLOVO_MINT, GLOVO_GREEN),
    'coral': (CORAL_BG, RED),
    'grey': (CARD_GREY, BORDER_GREY),
}

ROW_HIGHLIGHT_MAP = {
    'cream': GLOVO_CREAM,
    'mint': GLOVO_MINT,
    'coral': CORAL_BG,
    'grey': ZEBRA_GREY,
}


def run(
    text: str,
    bold: bool = False,
    italic: bool = False,
    size: float = 9.5,
    color: str = INK,
    font: str = FONT,
    bg: str | None = None,
    link: str | None = None,
) -> dict:
    """Create a styled text run for `gdocs mutate batch` (`rich-text` / `table_rich_data`)."""
    r: dict = {
        'text': text,
        'bold': bold,
        'italic': italic,
        'font_family': font,
        'font_size': size,
        'text_color': color,
    }
    if bg:
        r['background_color'] = bg
    if link:
        r['link'] = link
    return r


def pill(label: str, color: str = GLOVO_DEEP, bg: str = WHITE, size: float = 8.0) -> dict:
    """Create a pill-styled inline badge run (useful in cover banners and mockups)."""
    return run(f'  {label.strip()}  ', bold=True, size=size, color=color, bg=bg)


def utf16_len(text: str) -> int:
    """Return length in UTF-16 code units (exact index unit used by Google Docs API)."""
    return len(text.encode('utf-16-le')) // 2


def _default_kit_assets() -> Path:
    kit_root = Path(os.environ.get('GLOVO_KIT', Path.home() / 'google-presentation-kit'))
    return kit_root / 'google-slides-kit' / 'assets'


class GDoc:
    """Composable builder for Glovo-formatted native Google Docs."""

    def __init__(
        self,
        title: str,
        footer: str = '',
        external: bool = False,
        font: str = FONT,
        font_size: float = 9.5,
        line_spacing: int = 114,
        margins_pt: tuple[float, float, float, float] = (26, 24, 40, 40),
        content_width: int = 515,
        kit_assets_dir: str | Path | None = None,
    ) -> None:
        self.title = title
        self.footer = footer
        self.external = external
        self.font = font
        self.font_size = font_size
        self.line_spacing = line_spacing
        self.margins_pt = margins_pt  # (top, bottom, left, right)
        self.content_width = content_width

        self.assets_dir = Path(kit_assets_dir) if kit_assets_dir else _default_kit_assets()
        self.manifest: dict[str, dict] = {}
        manifest_path = self.assets_dir / 'manifest.json'
        if manifest_path.exists():
            data = json.loads(manifest_path.read_text(encoding='utf-8'))
            self.manifest = {a['key']: a for a in data.get('assets', [])}

        self.ops: list[dict] = []
        self._images: dict[str, tuple[Path, int, int, tuple | None, Sequence[tuple] | None]] = {}
        self._img_seq = 0
        self._sec_seq = 0
        self._footer_added = False

        top, bottom, left, right = self.margins_pt
        self.ops.append(
            {
                'op': 'raw',
                'raw_request': {
                    'updateDocumentStyle': {
                        'documentStyle': {
                            'marginTop': {'magnitude': top, 'unit': 'PT'},
                            'marginBottom': {'magnitude': bottom, 'unit': 'PT'},
                            'marginLeft': {'magnitude': left, 'unit': 'PT'},
                            'marginRight': {'magnitude': right, 'unit': 'PT'},
                        },
                        'fields': 'marginTop,marginBottom,marginLeft,marginRight',
                    }
                },
            }
        )
        self.ops.append(
            {
                'op': 'set-default-style',
                'font_family': self.font,
                'font_size': self.font_size,
                'text_color': INK,
                'alignment': 'START',
                'line_spacing': self.line_spacing,
            }
        )

    # ------------------------------------------------------------------
    # Asset resolution & inline marker registration
    # ------------------------------------------------------------------
    def _resolve_image_path(self, key_or_path: str | Path) -> Path:
        p = Path(key_or_path).expanduser()
        if p.exists():
            return p.resolve()

        key = str(key_or_path)
        if not self.manifest:
            raise FileNotFoundError(
                f'Cannot resolve asset "{key}": manifest not found at {self.assets_dir / "manifest.json"} '
                'and path does not exist locally. Clone Glovo/google-presentation-kit to ~/google-presentation-kit '
                'or set GLOVO_KIT.'
            )
        if key not in self.manifest:
            raise KeyError(
                f'Unknown Glovo asset key "{key}". Search keys with: '
                'node ~/google-presentation-kit/google-slides-kit/preview/assets.js search <word>'
            )
        meta = self.manifest[key]
        if self.external and not (meta.get('category') == 'logo' and 'glovo' in key):
            raise ValueError(
                f'Asset "{key}" blocked: internal Glovo library assets are not cleared for external docs '
                '(external=True allows only Glovo logos).'
            )
        return (self.assets_dir / meta['file']).resolve()

    def register_image(
        self,
        key_or_path: str | Path,
        max_w_px: int,
        max_h_px: int,
        crop: tuple[int, int, int, int] | None = None,
        blur: Sequence[tuple[int, int, int, int]] | None = None,
    ) -> str:
        """Register an image for post-batch insertion and return its unique ASCII marker token.

        Google Docs sizes uploaded PNGs at 96 DPI: `1 px = 0.75 pt` (e.g. 26 px -> 19.5 pt).
        """
        src = self._resolve_image_path(key_or_path)
        self._img_seq += 1
        marker = f'[[IMG_{self._img_seq:03d}]]'
        self._images[marker] = (src, max_w_px, max_h_px, crop, blur)
        return marker

    def _coerce_runs(
        self,
        content: str | Sequence[dict | str | tuple],
        default_size: float | None = None,
        default_color: str = INK,
        default_italic: bool = False,
    ) -> list[dict]:
        sz = default_size if default_size is not None else self.font_size
        if isinstance(content, str):
            return self._parse_inline_markup(content, size=sz, color=default_color, italic=default_italic)

        out: list[dict] = []
        for item in content:
            if isinstance(item, dict):
                out.append(item)
            elif isinstance(item, str):
                out.extend(self._parse_inline_markup(item, size=sz, color=default_color, italic=default_italic))
            elif isinstance(item, tuple):
                txt = item[0]
                opts = item[1] if len(item) > 1 and isinstance(item[1], dict) else {}
                out.append(
                    run(
                        txt,
                        bold=opts.get('bold', False),
                        italic=opts.get('italic', default_italic),
                        size=opts.get('size', sz),
                        color=opts.get('color', default_color),
                        font=opts.get('font', self.font),
                        bg=opts.get('bg'),
                        link=opts.get('link'),
                    )
                )
        return out

    def _parse_inline_markup(
        self,
        text: str,
        size: float,
        color: str = INK,
        italic: bool = False,
    ) -> list[dict]:
        """Lightweight markup parser: `**bold**` -> bold INK, `==accent==` -> bold GLOVO_DEEP."""
        pattern = re.compile(r'(\*\*[^*]+\*\*|==[^=]+==)')
        parts = pattern.split(text)
        runs: list[dict] = []
        for part in parts:
            if not part:
                continue
            if part.startswith('**') and part.endswith('**'):
                runs.append(run(part[2:-2], bold=True, italic=italic, size=size, color=color, font=self.font))
            elif part.startswith('==') and part.endswith('=='):
                runs.append(run(part[2:-2], bold=True, italic=italic, size=size, color=GLOVO_DEEP, font=self.font))
            else:
                runs.append(run(part, bold=False, italic=italic, size=size, color=color, font=self.font))
        return runs or [run('', size=size, color=color, font=self.font)]

    # ------------------------------------------------------------------
    # Glovo Document Building Blocks
    # ------------------------------------------------------------------
    def cover(
        self,
        title: str,
        subtitle: str = '',
        kicker: str = '',
        pills: Sequence[str | tuple[str, str]] = (),
        mascot: str | Path | None = None,
        flag: str | Path | None = None,
        logo: str | Path | None = 'logo-glovo-wordmark',
    ) -> 'GDoc':
        """Add a Glovo Yellow (`#F2CC38`) top cover banner with optional wordmark, flag, pills, and mascot."""
        left_runs: list[dict] = []

        if logo:
            try:
                logo_m = self.register_image(logo, 94, 29)
                left_runs.append(run(f'{logo_m}\n', size=6, color=GLOVO_YELLOW, font=self.font))
            except (FileNotFoundError, KeyError):
                if logo != 'logo-glovo-wordmark':
                    raise

        if flag or kicker:
            if flag:
                flag_m = self.register_image(flag, 16, 16)
                left_runs.append(run(f'{flag_m}  ', size=8, color=GLOVO_YELLOW, font=self.font))
            if kicker:
                left_runs.append(run(f'{kicker.upper()}\n', bold=True, size=8, color=GLOVO_DEEP, font=self.font))

        left_runs.append(run(f'{title}\n', bold=True, size=19, color=DARK_INK, font=self.font))
        if subtitle:
            left_runs.append(run(f'{subtitle}\n', bold=False, size=9.4, color=DARK_INK, font=self.font))

        for idx, p in enumerate(pills):
            if idx > 0:
                left_runs.append(run('  ', size=8, font=self.font))
            if isinstance(p, tuple):
                lbl, p_color = p
                left_runs.append(pill(lbl, color=p_color))
            else:
                left_runs.append(pill(p, color=GLOVO_DEEP if idx % 2 == 0 else DARK_INK))

        if mascot and not self.external:
            mascot_m = self.register_image(mascot, 115, 125)
            right_cell = [run(mascot_m, size=8, color=GLOVO_YELLOW, font=self.font)]
            col_widths = [self.content_width - 100, 100]
            cells = [[left_runs, right_cell]]
            colors = [[GLOVO_YELLOW, GLOVO_YELLOW]]
            aligns = [['START', 'CENTER']]
        else:
            col_widths = [self.content_width]
            cells = [[left_runs]]
            colors = [[GLOVO_YELLOW]]
            aligns = [['START']]

        self.ops.append(
            {
                'op': 'insert-table',
                'table_rich_data': cells,
                'table_cell_colors': colors,
                'table_cell_alignments': aligns,
                'table_col_widths': col_widths,
                'table_border_color': GLOVO_YELLOW,
                'table_border_width': 0.5,
            }
        )
        return self

    def section(
        self,
        title: str,
        icon: str | Path | None = None,
        numbered: bool = True,
        space_above: float = 9,
        space_below: float = 3,
    ) -> 'GDoc':
        """Add a Glovo Deep Green (`#006B58`) section heading with optional 26px Glovo icon."""
        if numbered:
            self._sec_seq += 1
            heading_txt = f'{self._sec_seq}. {title}'
        else:
            heading_txt = title

        runs: list[dict] = []
        if icon and not self.external:
            ic_m = self.register_image(icon, 26, 26)
            runs.append(run(f'{ic_m}  ', size=13, font=self.font))
        runs.append(run(heading_txt, bold=True, size=13.5, color=GLOVO_DEEP, font=self.font))

        self.ops.append(
            {
                'op': 'rich-text',
                'alignment': 'START',
                'space_above': space_above,
                'space_below': space_below,
                'runs': runs,
            }
        )
        return self

    def text(
        self,
        content: str | Sequence[dict | str | tuple],
        space_above: float = 0,
        space_below: float = 4,
        italic: bool = False,
        color: str = INK,
        size: float | None = None,
    ) -> 'GDoc':
        """Add a left-aligned paragraph supporting `**bold**`, `==green accent==`, or explicit `run()` list."""
        self.ops.append(
            {
                'op': 'rich-text',
                'alignment': 'START',
                'space_above': space_above,
                'space_below': space_below,
                'runs': self._coerce_runs(content, default_size=size, default_color=color, default_italic=italic),
            }
        )
        return self

    def caption(self, text: str, space_above: float = 3, space_below: float = 2) -> 'GDoc':
        """Add a muted italic lead-in or table/chart caption."""
        return self.text(text, space_above=space_above, space_below=space_below, italic=True, color=MUTED, size=8.8)

    def kpis(self, items: Sequence[tuple]) -> 'GDoc':
        """Add a row of 2–4 Mint (`#E9F6F2`) KPI tiles separated by thick white borders.

        Each item is `(big_number, caption)` or `(big_number, caption, icon_key)`.
        """
        n = len(items)
        if not 1 <= n <= 4:
            raise ValueError('kpis() expects between 1 and 4 tiles.')

        base_w = self.content_width // n
        widths = [base_w] * n
        widths[-1] += self.content_width - sum(widths)

        row_cells: list[list[dict]] = []
        for it in items:
            val, cap = it[0], it[1]
            icon = it[2] if len(it) > 2 else None
            cell_runs: list[dict] = []
            if icon and not self.external:
                m = self.register_image(icon, 33, 33)
                cell_runs.append(run(f'{m}\n', size=8, font=self.font))
            cell_runs.append(run(f'{val}\n', bold=True, size=14.2, color=GLOVO_GREEN, font=self.font))
            cell_runs.append(run(cap, bold=False, size=8.0, color=INK, font=self.font))
            row_cells.append(cell_runs)

        self.ops.append(
            {
                'op': 'insert-table',
                'table_rich_data': [row_cells],
                'table_cell_colors': [[GLOVO_MINT] * n],
                'table_cell_alignments': [['CENTER'] * n],
                'table_col_widths': widths,
                'table_border_color': WHITE,
                'table_border_width': 3.0,
            }
        )
        return self

    def table(
        self,
        headers: Sequence[str],
        rows: Sequence[Sequence[str]],
        col_widths: Sequence[int] | None = None,
        row_highlights: dict[int, str] | None = None,
        col_highlights: dict[int, str] | None = None,
        bold_cols: Iterable[int] = (0,),
        bold_rows: Iterable[int] = (),
        font_size: float = 8.4,
    ) -> 'GDoc':
        """Add a Glovo Teal-header (`#00A082`) data table with zebra striping and optional row/column highlights.

        `row_highlights` / `col_highlights` map 0-based data row index (or col index) to
        `'cream'`, `'mint'`, `'coral'`, `'grey'`, or a `#RRGGBB` hex color.
        """
        ncols = len(headers)
        if col_widths is None:
            w = self.content_width // ncols
            widths = [w] * ncols
            widths[0] += self.content_width - sum(widths)
        else:
            widths = list(col_widths)

        row_hl = row_highlights or {}
        col_hl = col_highlights or {}
        bold_col_set = set(bold_cols)
        bold_row_set = set(bold_rows)

        cell_colors: list[list[str]] = [[''] * ncols]  # header handled by table_header_bg_color
        cell_bold: list[list[bool]] = [[True] * ncols]

        for r_idx, _ in enumerate(rows):
            base_bg = ZEBRA_GREY if r_idx % 2 == 1 else ''
            if r_idx in row_hl:
                hl = row_hl[r_idx]
                base_bg = ROW_HIGHLIGHT_MAP.get(hl, hl)

            row_c: list[str] = []
            row_b: list[bool] = []
            for c_idx in range(ncols):
                bg = base_bg
                if c_idx in col_hl and r_idx not in row_hl:
                    chl = col_hl[c_idx]
                    bg = ROW_HIGHLIGHT_MAP.get(chl, chl)
                row_c.append(bg)
                row_b.append((c_idx in bold_col_set) or (r_idx in bold_row_set))
            cell_colors.append(row_c)
            cell_bold.append(row_b)

        self.ops.append(
            {
                'op': 'insert-table',
                'table_data': [list(headers)] + [list(r) for r in rows],
                'table_header_bg_color': GLOVO_GREEN,
                'table_header_text_color': WHITE,
                'table_header_bold': True,
                'table_font_family': self.font,
                'table_font_size': font_size,
                'table_cell_colors': cell_colors,
                'table_cell_bold': cell_bold,
                'table_col_widths': widths,
                'table_border_color': BORDER_GREY,
                'table_border_width': 0.5,
            }
        )
        return self

    def callout(
        self,
        title: str,
        body: str | Sequence[dict | str | tuple],
        icon: str | Path | None = 'mascot-thinking',
        source: str = '',
        tone: str = 'cream',
    ) -> 'GDoc':
        """Add a Glovo Cream (`#FDF4D6`) or Mint (`#E9F6F2`) callout card with optional mascot/icon."""
        bg_color, border_color = TONE_COLORS.get(tone, (GLOVO_CREAM, GLOVO_YELLOW))

        text_runs: list[dict] = []
        if title:
            text_runs.append(run(f'{title}: ', bold=True, size=8.9, color=DARK_INK, font=self.font))
        text_runs.extend(self._coerce_runs(body, default_size=8.7, default_color=INK))
        if source:
            text_runs.append(run(f'\n{source}', italic=True, size=7.9, color=MUTED, font=self.font))

        if icon and not self.external:
            m = self.register_image(icon, 52, 66)
            cells = [[[run(m, size=8, color=bg_color, font=self.font)], text_runs]]
            colors = [[bg_color, bg_color]]
            aligns = [['CENTER', 'START']]
            widths = [55, self.content_width - 55]
        else:
            cells = [[text_runs]]
            colors = [[bg_color]]
            aligns = [['START']]
            widths = [self.content_width]

        self.ops.append(
            {
                'op': 'insert-table',
                'table_rich_data': cells,
                'table_cell_colors': colors,
                'table_cell_alignments': aligns,
                'table_col_widths': widths,
                'table_border_color': border_color,
                'table_border_width': 1.0,
            }
        )
        return self

    def comparison(
        self,
        left_title: str,
        left_body: str | Sequence[dict | str | tuple],
        right_title: str,
        right_body: str | Sequence[dict | str | tuple],
        left_icon: str | Path | None = 'sticker-cross-circle-red',
        right_icon: str | Path | None = 'sticker-check-circle-green',
    ) -> 'GDoc':
        """Add side-by-side Coral (Current/Problem) vs Mint (Proposed/Solution) comparison cards."""
        w_left = self.content_width // 2
        w_right = self.content_width - w_left

        l_runs: list[dict] = []
        if left_icon and not self.external:
            lm = self.register_image(left_icon, 21, 21)
            l_runs.append(run(f'{lm}  ', size=10, font=self.font))
        l_runs.append(run(f'{left_title}\n', bold=True, size=9.3, color=RED, font=self.font))
        l_runs.extend(self._coerce_runs(left_body, default_size=8.4, default_color=INK))

        r_runs: list[dict] = []
        if right_icon and not self.external:
            rm = self.register_image(right_icon, 21, 21)
            r_runs.append(run(f'{rm}  ', size=10, font=self.font))
        r_runs.append(run(f'{right_title}\n', bold=True, size=9.3, color=GLOVO_DEEP, font=self.font))
        r_runs.extend(self._coerce_runs(right_body, default_size=8.4, default_color=INK))

        self.ops.append(
            {
                'op': 'insert-table',
                'table_rich_data': [[l_runs, r_runs]],
                'table_cell_colors': [[CORAL_BG, GLOVO_MINT]],
                'table_col_widths': [w_left, w_right],
                'table_border_color': WHITE,
                'table_border_width': 3.0,
            }
        )
        return self

    def icon_bullets(self, items: Sequence[tuple]) -> 'GDoc':
        """Add indented custom Glovo-icon bullet rows.

        Each item is `(icon_key_or_none, bold_label, body)` or `(icon, bold_label, body, label_color)`.
        """
        total = len(items)
        for idx, it in enumerate(items):
            icon, label, body = it[0], it[1], it[2]
            lbl_color = it[3] if len(it) > 3 else GLOVO_DEEP
            runs: list[dict] = []
            if icon and not self.external:
                m = self.register_image(icon, 18, 18)
                runs.append(run(f'{m}  ', size=8.9, font=self.font))
            if label:
                sep = '' if label.endswith((' ', ':')) else ': '
                lbl_txt = f'{label} ' if label.endswith(':') else f'{label}{sep}'
                runs.append(run(lbl_txt, bold=True, size=8.9, color=lbl_color, font=self.font))
            runs.extend(self._coerce_runs(body, default_size=8.9, default_color=INK))

            self.ops.append(
                {
                    'op': 'rich-text',
                    'alignment': 'START',
                    'space_above': 1,
                    'space_below': 3 if idx == total - 1 else 1.5,
                    'indent_start': 18,
                    'indent_first_line': 0,
                    'runs': runs,
                }
            )
        return self

    def steps(self, items: Sequence[tuple]) -> 'GDoc':
        """Add 2–4 horizontal step cards (grey progression ending on a Mint target card).

        Each item is `(title, body)` or `(title, body, icon_key)`.
        """
        n = len(items)
        if not 2 <= n <= 4:
            raise ValueError('steps() expects between 2 and 4 steps.')

        base_w = self.content_width // n
        widths = [base_w] * n
        widths[-1] += self.content_width - sum(widths)

        cells: list[list[dict]] = []
        for idx, it in enumerate(items, 1):
            st_title, st_body = it[0], it[1]
            icon = it[2] if len(it) > 2 else None
            c_runs: list[dict] = []
            if icon and not self.external:
                m = self.register_image(icon, 35, 35)
                c_runs.append(run(f'{m}\n', size=8, font=self.font))
            prefix = '' if re.match(r'^\d+\.', st_title.strip()) else f'{idx}. '
            c_runs.append(run(f'{prefix}{st_title}\n', bold=True, size=8.9, color=GLOVO_DEEP, font=self.font))
            c_runs.append(run(st_body, bold=False, size=7.9, color=INK, font=self.font))
            cells.append(c_runs)

        bg_row = [CARD_GREY] * (n - 1) + [GLOVO_MINT]
        self.ops.append(
            {
                'op': 'insert-table',
                'table_rich_data': [cells],
                'table_cell_colors': [bg_row],
                'table_cell_alignments': [['CENTER'] * n],
                'table_col_widths': widths,
                'table_border_color': WHITE,
                'table_border_width': 3.0,
            }
        )
        return self

    def checkboxes(self, items: Sequence[tuple[str, str] | str]) -> 'GDoc':
        """Add interactive Google Docs checklist items (`BULLET_CHECKBOX`) for decisions/next steps."""
        total = len(items)
        for idx, it in enumerate(items):
            if isinstance(it, tuple):
                lead, rest = it[0], it[1]
                sep = ' ' if lead.endswith(':') else ': '
                runs = [run(f'{lead}{sep}', bold=True, size=8.5, font=self.font)]
                runs.extend(self._coerce_runs(rest, default_size=8.5, default_color=INK))
            else:
                runs = self._coerce_runs(it, default_size=8.5, default_color=INK)

            self.ops.append(
                {
                    'op': 'rich-text',
                    'alignment': 'START',
                    'bullet_preset': 'BULLET_CHECKBOX',
                    'space_above': 1,
                    'space_below': 2 if idx == total - 1 else 1,
                    'runs': runs,
                }
            )
        return self

    def figure(
        self,
        path_or_key: str | Path,
        max_w_px: int = 620,
        max_h_px: int = 360,
        caption: str = '',
        crop: tuple[int, int, int, int] | None = None,
        blur: Sequence[tuple[int, int, int, int]] | None = None,
    ) -> 'GDoc':
        """Add a standalone chart or screenshot (supports optional crop and PII Gaussian blur boxes)."""
        marker = self.register_image(path_or_key, max_w_px=max_w_px, max_h_px=max_h_px, crop=crop, blur=blur)
        self.ops.append(
            {
                'op': 'rich-text',
                'alignment': 'CENTER',
                'space_above': 3,
                'space_below': 1 if caption else 4,
                'runs': [run(marker, size=8, color=WHITE, font=self.font)],
            }
        )
        if caption:
            self.ops.append(
                {
                    'op': 'rich-text',
                    'alignment': 'CENTER',
                    'space_above': 0,
                    'space_below': 4,
                    'runs': [run(caption, italic=True, size=7.8, color=MUTED, font=self.font)],
                }
            )
        return self

    def page_break(self) -> 'GDoc':
        """Insert an explicit page break."""
        self.ops.append({'op': 'page-break'})
        return self

    def footer_line(self, text: str | None = None) -> 'GDoc':
        """Append the centered italic Glovo footer line at the bottom of the document."""
        foot = text or self.footer or f'Glovo · Internal — {self.title}'
        self._footer_added = True
        self.ops.append(
            {
                'op': 'append',
                'text': foot,
                'alignment': 'CENTER',
                'font_family': self.font,
                'font_size': 7.5,
                'text_color': '#9AA0A6',
                'italic': True,
            }
        )
        return self

    # ------------------------------------------------------------------
    # Rendering & Publishing via `gdocs` CLI
    # ------------------------------------------------------------------
    def _prepare_icons(self, icon_dir: Path) -> dict[str, Path]:
        if not self._images:
            return {}
        from PIL import Image, ImageFilter

        icon_dir.mkdir(parents=True, exist_ok=True)
        out_map: dict[str, Path] = {}
        for marker, (src, mw, mh, crop, blur) in self._images.items():
            slug = marker.strip('[]').lower()
            out_path = icon_dir / f'{slug}.png'
            im = Image.open(src).convert('RGBA')
            if blur:
                rgb = im.convert('RGB')
                for box in blur:
                    rgb.paste(rgb.crop(box).filter(ImageFilter.GaussianBlur(9)), box)
                im = rgb.convert('RGBA')
            if crop:
                im = im.crop(crop)
            im.thumbnail((mw, mh), Image.Resampling.LANCZOS)
            im.save(out_path, format='PNG', dpi=(96, 96))
            out_map[marker] = out_path
        return out_map

    def build_artifacts(self, work_dir: str | Path) -> tuple[Path, dict[str, Path]]:
        """Render resized 96-DPI PNG assets and write `gdoc_batch.json` into `work_dir` (dry-run safe)."""
        wdir = Path(work_dir).expanduser().resolve()
        wdir.mkdir(parents=True, exist_ok=True)
        if self.footer and not self._footer_added:
            self.footer_line(self.footer)

        rendered = self._prepare_icons(wdir / 'icons')
        batch_path = wdir / 'gdoc_batch.json'
        batch_path.write_text(json.dumps(self.ops, ensure_ascii=False, indent=2), encoding='utf-8')
        return batch_path, rendered

    @staticmethod
    def create_doc(title: str, pageless: bool = False) -> tuple[str, str]:
        """Create a new Google Doc via `gdocs mutate create` and return `(doc_id, url)`."""
        cmd = ['gdocs', 'mutate', 'create', '--title', title, f'--pageless={"true" if pageless else "false"}']
        res = subprocess.run(cmd, check=True, capture_output=True, text=True)
        output = (res.stdout or '') + '\n' + (res.stderr or '')
        m_url = re.search(r'https://docs\.google\.com/document/d/([a-zA-Z0-9_-]+)[^\s]*', output)
        if not m_url:
            raise RuntimeError(f'Could not parse document URL from gdocs output:\n{output}')
        return m_url.group(1), m_url.group(0)

    @staticmethod
    def _check_open_comments(doc_id: str) -> list[dict]:
        res = subprocess.run(['gdocs', 'readonly', 'read', doc_id, '--json'], check=True, capture_output=True, text=True)
        doc = json.loads(res.stdout)
        return [c for c in doc.get('comments', []) if not c.get('resolved', False)]

    @staticmethod
    def _find_marker_offsets(body: dict, valid_markers: set[str]) -> list[tuple[int, str]]:
        placements: list[tuple[int, str]] = []
        marker_re = re.compile(r'\[\[IMG_\d{3,}\]\]')

        def walk(node: object) -> None:
            if isinstance(node, dict):
                if 'textRun' in node and 'content' in node['textRun']:
                    content = node['textRun']['content']
                    start = node.get('startIndex', 0)
                    for m in marker_re.finditer(content):
                        token = m.group(0)
                        if token in valid_markers:
                            # Exact UTF-16 code unit offset (handles emojis/surrogates safely)
                            offset = start + utf16_len(content[: m.start()])
                            placements.append((offset, token))
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for item in node:
                    walk(item)

        walk(body)
        placements.sort(key=lambda x: x[0], reverse=True)
        return placements

    def publish(
        self,
        doc_id: str,
        tab: str | None = None,
        work_dir: str | Path | None = None,
        export_pdf: str | Path | None = None,
        allow_overwrite_comments: bool = False,
        compact_tables: bool = True,
    ) -> str:
        """Apply batch layout, insert Glovo images in reverse UTF-16 order, strip markers, and polish spacing."""
        if not allow_overwrite_comments:
            open_comments = self._check_open_comments(doc_id)
            if open_comments:
                raise RuntimeError(
                    f'Document {doc_id} has {len(open_comments)} unresolved comment(s). '
                    'Create/target a new tab (`tab=...`) or pass `allow_overwrite_comments=True` after user approval.'
                )

        cleanup_tmp = work_dir is None
        wdir = Path(tempfile.mkdtemp(prefix='glovogdoc-')) if cleanup_tmp else Path(work_dir).expanduser().resolve()
        tab_args = ['--tab', tab] if tab else []

        try:
            batch_path, rendered = self.build_artifacts(wdir)

            # 1. Replace document/tab content with structured Glovo batch
            subprocess.run(
                ['gdocs', 'mutate', 'batch', doc_id, '--replace-all', *tab_args, '-f', str(batch_path)],
                check=True,
                capture_output=True,
                text=True,
            )

            # 2. Insert all registered images from highest UTF-16 index to lowest so earlier indices never shift
            if rendered:
                dump = subprocess.run(
                    ['gdocs', 'readonly', 'dump-body', doc_id, *tab_args],
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout
                body = json.loads(dump)
                placements = self._find_marker_offsets(body, set(rendered.keys()))

                for idx, token in placements:
                    subprocess.run(
                        [
                            'gdocs',
                            'mutate',
                            'insert-image-from-file',
                            doc_id,
                            str(rendered[token]),
                            '--index',
                            str(idx),
                            *tab_args,
                        ],
                        check=True,
                        capture_output=True,
                        text=True,
                    )

                # 3. Strip all [[IMG_...]] tokens in a single batched sed call
                sed_path = wdir / 'strip_markers.sed'
                sed_path.write_text('\n'.join(f's/{m}//' for m in rendered.keys()) + '\n', encoding='utf-8')
                subprocess.run(
                    ['gdocs', 'mutate', 'sed', doc_id, *tab_args, '-f', str(sed_path)],
                    check=True,
                    capture_output=True,
                    text=True,
                )

            # 4. Polish spacer paragraphs between tables, table vertical padding, and centered footer
            live_dump = subprocess.run(
                ['gdocs', 'readonly', 'dump-body', doc_id, *tab_args],
                check=True,
                capture_output=True,
                text=True,
            ).stdout
            live_body = json.loads(live_dump)
            polish_ops = self._build_polish_ops(live_body, compact_tables=compact_tables)
            if polish_ops:
                polish_path = wdir / 'polish.json'
                polish_path.write_text(json.dumps(polish_ops, indent=2), encoding='utf-8')
                subprocess.run(
                    ['gdocs', 'mutate', 'batch', doc_id, *tab_args, '-f', str(polish_path)],
                    check=True,
                    capture_output=True,
                    text=True,
                )

            # 5. Optional PDF export for visual layout audit
            if export_pdf:
                pdf_out = Path(export_pdf).expanduser().resolve()
                pdf_out.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run(
                    ['gdocs', 'readonly', 'export', doc_id, '--format', 'pdf', '--output', str(pdf_out)],
                    check=True,
                    capture_output=True,
                    text=True,
                )

            url_res = subprocess.run(
                ['gdocs', 'readonly', 'get-url', doc_id, *tab_args],
                check=True,
                capture_output=True,
                text=True,
            )
            return url_res.stdout.strip()
        finally:
            if cleanup_tmp:
                import shutil

                shutil.rmtree(wdir, ignore_errors=True)

    def _build_polish_ops(self, body: dict, compact_tables: bool = True) -> list[dict]:
        content = body.get('content', [])
        ops: list[dict] = []
        if not content:
            return ops

        # Keep footer centered and remove trailing blank line if `append` left one
        if self._footer_added and len(content) >= 2:
            last_p = content[-2]
            tail_p = content[-1]
            tail_txt = ''.join(x.get('textRun', {}).get('content', '') for x in tail_p.get('paragraph', {}).get('elements', []))
            if 'paragraph' in last_p and 'paragraph' in tail_p and tail_txt == '\n':
                s, e = last_p['startIndex'], last_p['endIndex']
                ops.append({'op': 'delete-range', 'start': e - 1, 'end': e})
                ops.append(
                    {
                        'op': 'raw',
                        'raw_request': {
                            'updateParagraphStyle': {
                                'range': {'startIndex': s, 'endIndex': e},
                                'paragraphStyle': {
                                    'alignment': 'CENTER',
                                    'spaceAbove': {'magnitude': 3, 'unit': 'PT'},
                                    'spaceBelow': {'magnitude': 0, 'unit': 'PT'},
                                },
                                'fields': 'alignment,spaceAbove,spaceBelow',
                            }
                        },
                    }
                )

        limit = len(content) - 2 if self._footer_added and len(content) >= 2 else len(content)
        table_idx = 0
        for el in content[:limit]:
            s, e = el.get('startIndex'), el.get('endIndex')
            if s is None or e is None:
                continue
            if 'table' in el:
                table_idx += 1
                # Skip cover banner (table 1); compact data/card tables if requested
                if compact_tables and table_idx > 1:
                    ops.append(
                        {
                            'op': 'raw',
                            'raw_request': {
                                'updateTableCellStyle': {
                                    'tableStartLocation': {'index': s},
                                    'tableCellStyle': {
                                        'paddingTop': {'magnitude': 3.5, 'unit': 'PT'},
                                        'paddingBottom': {'magnitude': 3.5, 'unit': 'PT'},
                                    },
                                    'fields': 'paddingTop,paddingBottom',
                                }
                            },
                        }
                    )
            elif 'paragraph' in el:
                elems = el['paragraph'].get('elements', [])
                if any('pageBreak' in x for x in elems):
                    continue
                txt = ''.join(x.get('textRun', {}).get('content', '') for x in elems)
                # Shrink empty spacer paragraphs auto-inserted by Google Docs between adjacent tables
                if txt == '\n':
                    ops.append(
                        {
                            'op': 'raw',
                            'raw_request': {
                                'updateTextStyle': {
                                    'range': {'startIndex': s, 'endIndex': e},
                                    'textStyle': {'fontSize': {'magnitude': 2, 'unit': 'PT'}},
                                    'fields': 'fontSize',
                                }
                            },
                        }
                    )
        return ops
