"""Keep the editable examples, offline checker and README index in sync."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
try:
    import build_release
    import update_readme
finally:
    sys.path.pop(0)


class ContributorToolsTest(unittest.TestCase):
    def run_check(self, path):
        return subprocess.run(
            [sys.executable, '-B', '-X', 'utf8', str(ROOT / 'tools/check_rule.py'), str(path)],
            capture_output=True, encoding='utf-8', cwd=path.parent, timeout=10)

    def test_examples_are_readable_and_not_distributed(self):
        _, rules, _ = build_release.load()
        for fmt in ('html', 'json'):
            path = ROOT / 'examples' / (fmt + '.json')
            result = self.run_check(path)
            self.assertEqual(result.returncode, 0, result.stderr)
            doc = build_release.read(path)
            self.assertIn(doc['id'], result.stdout)
            self.assertNotIn(doc['id'], rules)
            for section in ('search', 'catalog'):
                self.assertEqual(doc[section].get('format', 'html'), fmt)

    def test_invalid_drafts_are_rejected_without_traceback(self):
        sample = (ROOT / 'examples/html.json').read_text(encoding='utf-8')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'draft.json'
            for text, hint in [
                (sample.replace('{query}', '星灯'), 'search.parameters'),
                ('{"schema": 1, "schema": 2}', 'Duplicate JSON key'),
                ('{"schema":', 'JSON'),
                ('{"schema": 1, "search": {}}', 'catalog'),
                ('[]', 'JSON'),
            ]:
                path.write_text(text, encoding='utf-8')
                result = self.run_check(path)
                self.assertEqual(result.returncode, 1)
                self.assertIn(hint, result.stderr)
                self.assertNotIn('Traceback', result.stderr)
                self.assertEqual(path.read_text(encoding='utf-8'), text)

    def test_index_tracks_catalog_even_in_shallow_ci_checkout(self):
        # CI may only have a single commit. Verify metadata and ordering here.
        # update_readme.py --check also checks the dates against full Git history.
        config, _, entries = build_release.load()
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        dated = re.sub(r'\| \d{4}-\d{2}-\d{2} \|$', '| DATE |', readme, flags=re.M)
        body = update_readme.table(config, entries, lambda _: 'DATE')
        self.assertEqual(update_readme.replace_table(dated, body), dated)

    def test_index_preserves_manual_text_and_rejects_missing_markers(self):
        text = 'intro\n<!-- sources:start -->\nold\n<!-- sources:end -->\nend'
        self.assertEqual(update_readme.replace_table(text, 'new'), text.replace('old', 'new'))
        for invalid in ('', text + text, update_readme.END + update_readme.START):
            with self.assertRaises(ValueError):
                update_readme.replace_table(invalid, 'new')

    def test_documented_second_generation_rule(self):
        body = (ROOT / 'RULE_CONTRACT.md').read_text(encoding='utf-8')
        snippets = re.findall(r'```json\n(.*?)\n```', body, re.S)
        self.assertTrue(snippets)
        for example in snippets:
            build_release.validate_rule(json.loads(example))


if __name__ == '__main__':
    unittest.main()
