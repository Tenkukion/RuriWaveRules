"""Cross-reader corpus. Export only public rule data and decisions, never client code."""
import argparse
import copy
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('builder', ROOT / 'tools/build_release.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


def examples():
    base = builder.read(ROOT / 'rules/moonci.json')

    def case(label, changes, field=None, client=True):
        rule = copy.deepcopy(base)
        for path, value in changes.items():
            keys = path.split('.')
            parent = rule
            for key in keys[:-1]:
                parent = parent[key]
            parent[keys[-1]] = value
        return dict(label=label, rule=rule, client=client, field=field)

    yield case('search interval', {'search.minIntervalMs': 3000}, 'search.minIntervalMs')
    yield case('road labels', {'catalog.roadLabels': '.tab'}, 'catalog.roadLabels')
    yield case('media headers', {'mediaHeaders': {'Accept': '*/*'}}, 'mediaHeaders')
    yield case('gated JSON', {'resolver': 'json', 'jsonMedia': {
        'origin': base['allowedOrigins'][0], 'permissionPath': '$.allowed', 'urlPath': '$.url'
    }}, 'jsonMedia')
    yield case('browser POST', {'search.acquisition': 'browser', 'search.method': 'POST'},
               'search.method', False)
    yield case('unknown token', {'catalog.reference.template': '/play/{value}/{other}'},
               'catalog.reference.template', False)
    # Isolate key cardinality from the unrelated HTML/JSON check.
    yield case('empty keys', {'catalog': {
        'format': 'json', 'nextDataKeys': [], 'root': '$', 'roads': '$.roads[*]',
        'episodes': '$.episodes[*]', 'title': {'kind': 'json', 'selector': '$.name'},
        'reference': {'kind': 'json', 'selector': '$.url'}
    }}, 'catalog.nextDataKeys', False)
    yield case('HTTP POST', {'search.method': 'POST', 'search.acquisition': 'http'})
    # The schema-1 publisher must refuse v2 even if the target reader supports it.
    yield case('page only', {'schema': 2, 'mediaReferer': 'pageOnly'},
               None if 'mediaReferer' in builder.TOP else 'mediaReferer')
    yield case('missing keyword', {'search.parameters': {'wd': 'fixed'}},
               'search.parameters', False)
    yield case('v1 media policy', {'mediaReferer': 'pageOnly'}, 'mediaReferer', False)


def decision(rule):
    try:
        builder.validate_rule(rule)
    except ValueError as exc:
        return str(exc)
    return None


def export_cases(path):
    config, rules, entries = builder.load()
    rows = [dict(label=entry['id'], rule=json.loads(rules[entry['id']]), metadata=entry,
                 field=None, client=True) for entry in entries]
    rows.extend(examples())
    for row in rows:
        row['rejection'] = decision(row['rule'])
    with path.open('x', encoding='utf-8') as out:
        json.dump(dict(namespace=config['namespace'], retired=config['retired'], cases=rows),
                  out, ensure_ascii=False, indent=2)


class ContractTests(unittest.TestCase):
    def test_official_distribution(self):
        for row in examples():
            with self.subTest(case=row['label']):
                error = decision(row['rule'])
                if row['field']:
                    self.assertIsNotNone(error)
                    self.assertIn(row['field'], error)
                else:
                    self.assertIsNone(error)

    def test_shape_boundaries(self):
        base = builder.read(ROOT / 'rules/moonci.json')
        embedded = next(row['rule'] for row in examples() if row['label'] == 'empty keys')
        catalog = embedded['catalog']
        for keys in (['a'], ['a' + str(i) for i in range(8)], ['a' * 64]):
            builder.validate_rule(dict(base, catalog=dict(catalog, nextDataKeys=keys)))
        for keys in (None, {}, [0], ['a', 'a'], ['_a'], ['x-y'], ['a' * 65],
                     ['a' + str(i) for i in range(9)]):
            with self.subTest(keys=keys):
                self.assertIn('catalog.nextDataKeys', decision(dict(
                    base, catalog=dict(catalog, nextDataKeys=keys))))
        fields = {'roadNames': '$.names', 'roadEpisodes': '$.items'}
        cat = dict(catalog, delimited=fields)
        self.assertIn('catalog.nextDataKeys', decision(dict(base, catalog=cat)))
        del cat['nextDataKeys']
        builder.validate_rule(dict(base, catalog=cat))
        for bad in ({}, [], dict(fields, extra='$.extra'), dict(fields, roadEpisodes=3)):
            with self.subTest(delimited=bad):
                self.assertIn('catalog.delimited', decision(dict(base, catalog=dict(cat, delimited=bad))))
        for bad in ([], ['a'] * 2, [' '], ['a' + str(i) for i in range(33)]):
            with self.subTest(groups=bad):
                self.assertIn('catalog.episodeGroups', decision(dict(
                    base, catalog=dict(base['catalog'], episodeGroups=bad))))

    def test_locator_and_metadata_boundaries(self):
        base = builder.read(ROOT / 'rules/moonci.json')
        params = {'k' + str(i): '{query}' for i in range(32)}
        builder.validate_rule(dict(base, search=dict(base['search'], parameters=params)))
        for section, field, value in [
            ('search', 'path', 'https://outside.invalid/'),
            ('search', 'path', '/find#term'),
            ('search', 'path', '/find#'),
            ('search', 'path', 'https:/find'),
            ('search', 'path', '//[bad'),
            ('search', 'root', True),
            ('search', 'parameters', dict(params, extra='x')),
            ('catalog', 'episodes', ''),
            ('catalog', 'reference', dict(base['catalog']['reference'], attribute='')),
        ]:
            with self.subTest(section=section, field=field):
                rule = copy.deepcopy(base)
                rule[section][field] = value
                self.assertIn(section + '.' + field, decision(rule))
        for field, value in [('name', ' A'), ('name', '😀' * 129), ('version', '١'),
                             ('baseUrl', base['baseUrl'] + '#a'), ('verificationSelector', 42),
                             ('headers', {'Referer': '/relative'}),
                             ('headers', {'Referer': 'https://outside.invalid/'})]:
            with self.subTest(field=field, value=value):
                self.assertIn(field, decision(dict(base, **{field: value})))

    def test_manifest_limit_before_writing(self):
        config, rules, entries = builder.load()
        oversized = [dict(entries[0], name='界' * 240 + str(i)) for i in range(256)]
        args = ['builder', 'build', '--output', 'unused', '--sequence', '1', '--version', 'test',
                '--revision', 'LOCAL_TEST', '--issued-at', '2026-10-21T00:00:00Z',
                '--expires-at', '2026-10-28T00:00:00Z']
        with patch('sys.argv', args), patch.object(builder, 'load', return_value=(config, rules, oversized)), \
                patch.object(builder, 'write') as write, self.assertRaisesRegex(ValueError, 'manifest limit'):
            builder.main()
        write.assert_not_called()

    def test_extractions_follow_the_document_format(self):
        base = next(row['rule'] for row in examples() if row['label'] == 'empty keys')
        base['catalog']['nextDataKeys'] = ['data']
        builder.validate_rule(base)
        for section, field in [('search', 'title'), ('search', 'reference'),
                               ('catalog', 'title'), ('catalog', 'reference'), ('catalog', 'subject')]:
            with self.subTest(section=section, field=field):
                rule = copy.deepcopy(base)
                rule[section][field] = ({'kind': 'json', 'selector': '$.title'} if section == 'search'
                                        else {'kind': 'text', 'selector': ''})
                self.assertIn(section + '.' + field + '.kind', decision(rule))

    def test_bounded_json_selectors(self):
        base = next(row['rule'] for row in examples() if row['label'] == 'empty keys')
        base['catalog']['nextDataKeys'] = ['data']
        for value in ('$..url', '$.episodes[?(@.vip)]', '$.items[0:2]', '$.a()'):
            with self.subTest(selector=value):
                base['catalog']['reference']['selector'] = value
                self.assertIn('catalog.reference.selector', decision(base))

    def test_templates_require_a_value_and_the_correct_binding(self):
        base = builder.read(ROOT / 'rules/moonci.json')
        for section, field, template in [('catalog', 'reference', '{subject}/{value}'),
                                         ('catalog', 'reference', 'no-value'),
                                         ('search', 'reference', '{value}/{subject}'),
                                         ('catalog', 'title', '{{value}}')]:
            with self.subTest(template=template):
                rule = copy.deepcopy(base)
                rule[section][field]['template'] = template
                self.assertIn(section + '.' + field + '.template', decision(rule))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--export', type=Path)
    args = parser.parse_args()
    if args.export:
        export_cases(args.export)
    else:
        unittest.main(argv=[__file__])
