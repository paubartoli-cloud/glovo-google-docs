"""Illustrative 2-page Glovo Google Doc one-pager example (ILLUSTRATIVE DATA ONLY).

Usage:
  python3 examples/example_onepager.py --dry-run
  python3 examples/example_onepager.py --create
  python3 examples/example_onepager.py --doc-id <DOC_ID>
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from glovogdoc import GLOVO_DEEP, GLOVO_GREEN, RED, GDoc


def build_demo_doc() -> GDoc:
    d = GDoc(
        title='[ILLUSTRATIVE] Smart Pickup Verification — One-Pager',
        footer='Glovo · Product & Operations — ILLUSTRATIVE DATA ONLY · Smart Pickup Verification',
        external=False,
    )

    d.cover(
        title='Smart Pickup Verification',
        subtitle='Illustrative one-pager demonstrating Glovo-styled native Google Docs components (ILLUSTRATIVE DATA).',
        kicker='GLOVO · OPERATIONS EXCELLENCE · ILLUSTRATIVE ONE-PAGER',
        pills=['Owners: Example Team', 'Review: Product & Ops', 'Illustrative Demo'],
        mascot='mascot-rocket-rider',
    )

    d.section('Problem Statement & Illustrative Context', icon='spot-growth-chart-stairs')
    d.text(
        'All figures in this template are **ILLUSTRATIVE DATA** for layout verification. '
        'Use `GDoc` to combine narrative context, ==highlighted business takeaways==, KPI tiles, and clean tables.'
    )

    d.kpis(
        [
            ('98.4%', 'Illustrative on-time\npickup accuracy', 'spot-shield-pin'),
            ('1.9×', 'Illustrative variance on\nmulti-bag orders', 'spot-bag-grey-padlock'),
            ('-35%', 'Target reduction in\nhandoff mismatches', 'spot-growth-chart-stairs'),
        ]
    )

    d.caption('Illustrative breakdown by order format (ILLUSTRATIVE DATA):')
    d.table(
        headers=['Order Format', 'Share of Volume', 'Handoff Check', 'Illustrative Defect Rate'],
        rows=[
            ['Single Sealed Bag', '72%', 'Order Code', '0.18%'],
            ['Multi-Bag Partner Order', '21%', 'Order Code + Bag Count', '0.42% (2.3×)'],
            ['Express / MFC Picked', '7%', 'QR Scan + Seal Check', '0.11% (Best-in-class)'],
        ],
        col_widths=[165, 100, 130, 120],
        row_highlights={1: 'cream', 2: 'mint'},
        bold_rows=(2,),
    )

    d.callout(
        title='Why Native Google Docs',
        body=(
            'Stakeholders can comment inline, suggest edits, and tag owners with smart chips while keeping '
            '==Glovo visual hierarchy== across 1-page and 2-page briefs.'
        ),
        icon='mascot-thinking',
        source='Note: ILLUSTRATIVE DATA — generated via glovo-google-docs.',
    )

    d.page_break()

    d.section('Proposed Workflow & Pilot Rollout', icon='spot-shield-pin', space_above=2)
    d.comparison(
        left_title='TODAY — Manual Visual Check',
        left_body='Counter handoff relies on reading free-text notes during peak store congestion.',
        right_title='PROPOSED — Structured Badge & QR Check',
        right_body='Clear ==bag-count badge== and single-scan confirmation at partner pickup.',
    )

    d.icon_bullets(
        [
            ('sticker-check-circle-green', 'In Scope', 'Partner & MFC pre-packed multi-bag orders.', GLOVO_GREEN),
            ('sticker-cross-circle-red', 'Out of Scope', 'Courier-shopped orders where item picking applies.', RED),
            ('spot-order-phone', 'Latency Guardrail', 'Zero extra taps on single-bag orders (< 2s pickup flow).', GLOVO_DEEP),
        ]
    )

    d.steps(
        [
            ('Surface Audit', 'Verify pickup screen states & partner bag-count metadata.', 'spot-order-phone'),
            ('2-City Pilot', 'Run controlled A/B experiment in two pilot cities.', 'spot-checklist'),
            ('Scale Decision', 'Validate neutral wait time before broader rollout.', 'mascot-superhero'),
        ]
    )

    d.checkboxes(
        [
            ('Product Alignment', 'Confirm badge placement on the Courier App pickup card.'),
            ('Analytics Sign-off', 'Lock primary metric and sample-size window for pilot.'),
        ]
    )

    return d


def main() -> None:
    parser = argparse.ArgumentParser(description='Build illustrative Glovo Google Doc one-pager.')
    parser.add_argument('--dry-run', action='store_true', help='Write batch JSON & icons to a temp folder only.')
    parser.add_argument('--create', action='store_true', help='Create a new Google Doc and publish.')
    parser.add_argument('--doc-id', help='Publish into an existing Google Doc ID.')
    parser.add_argument('--tab', help='Optional target tab ID.')
    args = parser.parse_args()

    doc = build_demo_doc()

    if args.dry_run or (not args.create and not args.doc_id):
        out_dir = Path(tempfile.mkdtemp(prefix='glovogdoc-dryrun-'))
        batch_path, icons = doc.build_artifacts(out_dir)
        print(f'Dry run OK -> {batch_path} ({len(doc.ops)} ops, {len(icons)} resized icons in {out_dir / "icons"})')
        return

    doc_id = args.doc_id
    if args.create:
        doc_id, created_url = GDoc.create_doc(doc.title)
        print(f'Created doc: {created_url}')

    assert doc_id is not None
    preview_pdf = Path('/tmp/glovo_google_docs_demo.pdf')
    final_url = doc.publish(doc_id, tab=args.tab, export_pdf=preview_pdf)
    print(f'Published URL: {final_url}')
    print(f'Exported PDF preview: {preview_pdf}')


if __name__ == '__main__':
    main()
