from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from glovogdoc import GDoc, utf16_len


class TestGlovoGDoc(unittest.TestCase):
    def test_utf16_len_handles_surrogate_pairs(self) -> None:
        self.assertEqual(utf16_len('hello'), 5)
        self.assertEqual(utf16_len('€'), 1)  # BMP char = 1 UTF-16 code unit
        self.assertEqual(utf16_len('🚀'), 2)  # astral emoji = 2 UTF-16 code units
        self.assertEqual(utf16_len('A🚀B'), 4)

    def test_find_marker_offsets_with_emoji_and_reverse_order(self) -> None:
        body = {
            'content': [
                {
                    'paragraph': {
                        'elements': [
                            {
                                'startIndex': 10,
                                'textRun': {'content': '🚀 Launch [[IMG_001]] and [[IMG_002]]\n'},
                            }
                        ]
                    }
                }
            ]
        }
        # '🚀 Launch ' = 2 + 8 = 10 UTF-16 units -> offset 20
        # '🚀 Launch [[IMG_001]] and ' = 10 + 11 + 5 = 26 UTF-16 units -> offset 36
        placements = GDoc._find_marker_offsets(body, {'[[IMG_001]]', '[[IMG_002]]'})
        self.assertEqual(placements, [(36, '[[IMG_002]]'), (20, '[[IMG_001]]')])

    def test_inline_markup_parsing(self) -> None:
        d = GDoc('Test Doc', kit_assets_dir='/nonexistent')
        runs = d._coerce_runs('Normal **bold** and ==green==.')
        self.assertEqual([r['text'] for r in runs], ['Normal ', 'bold', ' and ', 'green', '.'])
        self.assertTrue(runs[1]['bold'])
        self.assertTrue(runs[3]['bold'])
        self.assertEqual(runs[3]['text_color'], '#006B58')

    def test_external_guard_blocks_mascots(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            kit = Path(td)
            (kit / 'logo.png').write_bytes(b'x')
            (kit / 'mascot.png').write_bytes(b'x')
            (kit / 'manifest.json').write_text(
                '{"assets": ['
                '{"key": "logo-glovo-wordmark", "category": "logo", "file": "logo.png"},'
                '{"key": "mascot-thinking", "category": "mascot", "file": "mascot.png"}'
                ']}',
                encoding='utf-8',
            )
            d = GDoc('External Doc', external=True, kit_assets_dir=kit)
            # Logo allowed
            m = d.register_image('logo-glovo-wordmark', 90, 30)
            self.assertEqual(m, '[[IMG_001]]')
            # Internal mascot blocked when Resolved via _resolve_image_path
            with self.assertRaises(ValueError):
                d.register_image('mascot-thinking', 50, 50)

    def test_polish_ops_shrinks_spacers_and_compacts_data_tables(self) -> None:
        d = GDoc('Test', footer='Footer text', kit_assets_dir='/nonexistent')
        d.footer_line()
        fake_body = {
            'content': [
                {'startIndex': 1, 'endIndex': 50, 'table': {}},  # cover table (skipped)
                {'startIndex': 50, 'endIndex': 51, 'paragraph': {'elements': [{'textRun': {'content': '\n'}}]}},
                {'startIndex': 51, 'endIndex': 120, 'table': {}},  # KPI/data table (compacted)
                {'startIndex': 120, 'endIndex': 135, 'paragraph': {'elements': [{'textRun': {'content': 'Footer text\n'}}]}},
                {'startIndex': 135, 'endIndex': 136, 'paragraph': {'elements': [{'textRun': {'content': '\n'}}]}},
            ]
        }
        ops = d._build_polish_ops(fake_body, compact_tables=True)
        self.assertTrue(any(o.get('op') == 'delete-range' for o in ops))
        table_pad_ops = [
            o for o in ops if 'updateTableCellStyle' in o.get('raw_request', {})
        ]
        self.assertEqual(len(table_pad_ops), 1)
        self.assertEqual(
            table_pad_ops[0]['raw_request']['updateTableCellStyle']['tableStartLocation']['index'],
            51,
        )


if __name__ == '__main__':
    unittest.main()
