import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).parents[1]
spec=importlib.util.spec_from_file_location('builder',ROOT/'tools/build_release.py')
builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)


def sample_rule():
    return {
        'schema': 2, 'id': 'native:sample', 'name': 'Sample', 'version': '1',
        'baseUrl': 'https://example.invalid/', 'allowedOrigins': ['https://example.invalid'],
        'search': {
            'path': '/find', 'method': 'GET', 'parameters': {'q': '{query}'},
            'root': 'body', 'items': 'a', 'title': {'kind': 'text', 'selector': ''},
            'reference': {'kind': 'attribute', 'selector': '', 'attribute': 'href'},
        },
        'catalog': {
            'format': 'json', 'root': '$', 'roads': '$.roads[*]', 'episodes': '$.episodes[*]',
            'subject': {'kind': 'json', 'selector': '$.id'},
            'title': {'kind': 'json', 'selector': '$.title'},
            'reference': {'kind': 'json', 'selector': '$.id', 'template': '/show/{subject}/play/{value}'},
            'roadSelector': {'parameter': 'source', 'lines': {'Main': 'A-1', 'Backup': 'B_2'}},
        },
    }


class RuleSchemaTests(unittest.TestCase):
    def test_extensions_are_independent_and_require_schema_two(self):
        rule = sample_rule()
        builder.validate_rule(rule)
        with self.assertRaises(ValueError):
            builder.validate_rule(dict(rule, schema=1))
        rule['mediaReferer'] = 'pageOnly'
        builder.validate_rule(rule)
        del rule['catalog']['roadSelector']
        rule['resolver'] = 'embedded'
        builder.validate_rule(rule)
        for schema in (True, 1, 2.0, '2', 3):
            with self.subTest(schema=schema), self.assertRaises(ValueError):
                builder.validate_rule(dict(rule, schema=schema))
        for policy in (None, False, 'inherit', 'pageOnly '):
            with self.subTest(policy=policy), self.assertRaises(ValueError):
                builder.validate_rule(dict(rule, mediaReferer=policy))
        with self.assertRaises(ValueError):
            builder.validate_rule(dict(rule, headers={'ReFeReR': rule['baseUrl']}))
        del rule['mediaReferer']
        with self.assertRaises(ValueError):
            builder.validate_rule(rule)
        builder.validate_rule(dict(rule, schema=1))

    def test_selector_requires_known_parameters_and_unique_bounded_lines(self):
        rule = sample_rule()
        selector = rule['catalog']['roadSelector']
        lines = {str(n): str(n) for n in range(31)}
        lines['😀' * 32] = 'a' * 32
        selector.update(parameter='line', lines=lines)
        builder.validate_rule(rule)
        invalid = [None, {}, {'lines': lines}, dict(selector, parameter='other'), dict(selector, extra=True)]
        for bad in (None, [], {}, dict(lines, more='more'), {'A': '1', 'B': '1'},
                    {'A': None}, {'A': []}, {'A': ''}, {'A': 'a' * 33}, {'A': 'a&b'}, {'A': 'a\n'}):
            invalid.append(dict(selector, lines=bad))
        for name in ('', ' X', 'X\u3000', '\ufeffX', 'A\x00B', 'A\x7fB', '😀' * 32 + '!'):
            invalid.append(dict(selector, lines={name: 'A'}))
        for value in invalid:
            with self.subTest(selector=value), self.assertRaises(ValueError):
                rule['catalog']['roadSelector'] = value
                builder.validate_rule(rule)

    def test_selector_requires_browser_json_and_a_bounded_episode_template(self):
        rule = sample_rule()
        for change in ({'resolver': 'embedded'}, {'baseUrl': 'http://example.invalid/',
                                                  'allowedOrigins': ['http://example.invalid']}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                builder.validate_rule(dict(rule, **change))
        catalog = rule['catalog']
        field = {'kind': 'text', 'selector': ''}
        for change in ({'format': 'html'}, {'delimited': {}}, {'episodeGroups': []},
                       {'subject': field}, {'reference': dict(catalog['reference'], kind='text')}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                builder.validate_rule(dict(rule, catalog=dict(catalog, **change)))
        for template in (None, '/1/{subject}/play/{value}', '/show/{value}/play/{subject}',
                         '/' + 'a' * 33 + '/{subject}/play/{value}', '/show/{subject}/play/{value}?line=A',
                         'https://other.invalid/show/{subject}/play/{value}'):
            with self.subTest(template=template), self.assertRaises(ValueError):
                catalog['reference']['template'] = template
                builder.validate_rule(rule)
        catalog['reference']['template'] = '/show_1/{subject}/play-2/{value}'
        builder.validate_rule(rule)
        del catalog['subject']
        with self.assertRaises(ValueError):
            builder.validate_rule(rule)


class BuilderTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='ruri-public-rules-test-',dir=os.environ.get('RURI_RULE_TEST_TMP'))
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        shutil.copytree(ROOT/'rules',self.root/'rules')
        shutil.copy2(ROOT/'catalog.json',self.root/'catalog.json')
        shutil.copytree(ROOT/'notices',self.root/'notices')
        self.scope=patch.object(builder,'ROOT',self.root);self.scope.start();self.addCleanup(self.scope.stop)

    def build(self,version='test-1',sequence='1',extra=()):
        args=['builder','build','--output',str(self.root/'out'),'--sequence',sequence,'--version',version,
          '--revision','LOCAL_TEST_NOT_PUBLISHED','--issued-at','2026-10-21T00:00:00Z','--expires-at','2026-10-28T00:00:00Z',*map(str,extra)]
        with patch('sys.argv',args),contextlib.redirect_stdout(io.StringIO()): builder.main()
        return self.root/'out'/'releases'/version/'manifest.json'

    def test_full_catalog_deterministic_and_no_unsigned_latest(self):
        manifest=self.build();first=manifest.read_bytes();self.build()
        self.assertEqual(manifest.read_bytes(),first)
        catalog = builder.read(self.root/'catalog.json')
        self.assertEqual(
            [row['id'] for row in json.loads(first)['rules']],
            [row['id'] for row in catalog['rules']])
        self.assertFalse((self.root/'out/latest.json').exists())

    def test_member_schema_matches_document_before_building_a_mixed_bundle(self):
        _, original, _ = builder.load()
        path = self.root/'catalog.json'
        catalog = builder.read(path)
        rule = sample_rule()
        entry = dict(id=rule['id'], file='rules/sample.json', defaultEnabled=False,
                     minimumEngine=1, maximumEngine=1, ruleSchema=1)
        catalog['rules'].append(entry)
        (self.root/entry['file']).write_bytes(builder.encoded(rule))
        for schema in (1, 2.0, True):
            entry['ruleSchema'] = schema
            path.write_bytes(builder.encoded(catalog))
            with self.subTest(schema=schema), self.assertRaisesRegex(ValueError, 'schema mismatch'):
                builder.load()
        entry['ruleSchema'] = 2
        path.write_bytes(builder.encoded(catalog))
        manifest = builder.read(self.build())
        self.assertEqual(manifest['schema'], 1)
        self.assertEqual([row['ruleSchema'] for row in manifest['rules']],
                         [row['ruleSchema'] for row in catalog['rules']])
        self.assertEqual(manifest['rules'][-1]['minimumEngine'], 1)
        self.assertEqual(manifest['rules'][-1]['maximumEngine'], 1)
        bundle = builder.read(self.root/'out'/manifest['bundlePath'])
        self.assertEqual(json.loads(bundle.pop(rule['id'])), rule)
        self.assertEqual(bundle, original)
        del rule['catalog']['roadSelector']
        rule['schema'] = 1
        (self.root/entry['file']).write_bytes(builder.encoded(rule))
        with self.assertRaisesRegex(ValueError, 'schema mismatch'):
            builder.load()

    def test_engine_bounds_require_ordered_metadata_integers(self):
        path = self.root/'catalog.json'
        catalog = builder.read(path)
        entry = catalog['rules'][0]
        for minimum, maximum in ((0, 0), (0, 0x7fffffff), (0x7fffffff, 0x7fffffff)):
            entry.update(minimumEngine=minimum, maximumEngine=maximum)
            path.write_bytes(builder.encoded(catalog))
            builder.load()
        for field in ('minimumEngine', 'maximumEngine'):
            for bad in (False, True, 1.0, 1.5, '1', None, -1, 0x80000000):
                with self.subTest(field=field, bad=bad), self.assertRaisesRegex(ValueError, 'Compatibility'):
                    entry.update(minimumEngine=0, maximumEngine=0x7fffffff)
                    entry[field] = bad
                    path.write_bytes(builder.encoded(catalog))
                    builder.load()
        entry.update(minimumEngine=2, maximumEngine=1)
        path.write_bytes(builder.encoded(catalog))
        with self.assertRaisesRegex(ValueError, 'Compatibility'):
            builder.load()

    def test_changed_content_cannot_overwrite_existing_release(self):
        manifest=self.build();first=manifest.read_bytes()
        path=self.root/'rules/libvio.json';rule=builder.read(path);rule['version']='99.0';path.write_bytes(builder.encoded(rule))
        with self.assertRaisesRegex(ValueError,'Immutable output'): self.build()
        self.assertEqual(manifest.read_bytes(),first)

    def test_sequence_and_source_version_advance(self):
        first=self.build()
        with self.assertRaisesRegex(ValueError,'sequence'): self.build('test-2','1',('--previous-manifest',first))
        path=self.root/'rules/libvio.json';rule=builder.read(path);rule['blockAds']=not rule.get('blockAds',False);path.write_bytes(builder.encoded(rule))
        with self.assertRaisesRegex(ValueError,'source version'):self.build('test-2','2',('--previous-manifest',first))
        rule['version']='99.0';path.write_bytes(builder.encoded(rule))
        self.build('test-2','2',('--previous-manifest',first))

    def assert_catalog_release(self, config, previous):
        (self.root/'catalog.json').write_bytes(builder.encoded(config))
        manifest = builder.read(self.build('test-2', '2', ('--previous-manifest', previous)))
        bundle = self.root/'out'/manifest['bundlePath']
        raw = bundle.read_bytes()
        self.assertEqual(len(raw), manifest['bundleBytes'])
        self.assertEqual(builder.digest(raw), manifest['bundleSha256'])
        members = builder.read(bundle)
        ids = [entry['id'] for entry in config['rules']]
        self.assertEqual(list(members), ids)
        self.assertEqual([entry['id'] for entry in manifest['rules']], ids)
        self.assertEqual(manifest['retired'], config['retired'])
        for source, entry in zip(config['rules'], manifest['rules']):
            self.assertEqual(entry['defaultEnabled'], source['defaultEnabled'])
            text = builder.encoded(builder.read(self.root/source['file']))
            self.assertEqual(members[entry['id']].encode(), text)
            self.assertEqual(entry['sha256'], builder.digest(text))

    def test_reordering_preserves_each_members_installation_default(self):
        previous = self.build()
        config = builder.read(self.root/'catalog.json')
        config['rules'].reverse()
        for i, entry in enumerate(config['rules']):
            entry['defaultEnabled'] = i % 2 == 0
        self.assert_catalog_release(config, previous)

    def test_new_member_uses_catalog_position_without_a_second_list(self):
        previous = self.build()
        config = builder.read(self.root/'catalog.json')
        source = config['rules'][0]
        added = dict(source, id='native:fixture-extra', file='rules/fixture-extra.json',
                     defaultEnabled=False)
        document = dict(builder.read(self.root/source['file']), id=added['id'], name='Fixture Extra')
        config['rules'].insert(1, added)
        (self.root/added['file']).write_bytes(builder.encoded(document))
        self.assert_catalog_release(config, previous)

    def test_retirement_keeps_existing_withdrawals_and_omits_old_member(self):
        previous = self.build()
        config = builder.read(self.root/'catalog.json')
        removed = config['rules'].pop(0)
        config['retired'].append(removed['id'])
        (self.root/removed['file']).unlink()
        self.assert_catalog_release(config, previous)

    def test_source_removed_from_disk_and_catalog_needs_explicit_retirement(self):
        previous = self.build()
        config = builder.read(self.root/'catalog.json')
        removed = config['rules'].pop(1)
        (self.root/removed['file']).unlink()
        (self.root/'catalog.json').write_bytes(builder.encoded(config))
        with self.assertRaisesRegex(ValueError, 'Previous IDs must remain active or retired') as error:
            self.build('test-2', '2', ('--previous-manifest', previous))
        self.assertIn(removed['id'], str(error.exception))
        self.assertFalse((self.root/'out/releases/test-2').exists())

    def test_retired_id_must_persist_until_explicitly_restored(self):
        config = builder.read(self.root/'catalog.json')
        rule_id = 'native:fixture-return'
        config['retired'].append(rule_id)
        (self.root/'catalog.json').write_bytes(builder.encoded(config))
        previous = self.build()
        config['retired'].remove(rule_id)
        (self.root/'catalog.json').write_bytes(builder.encoded(config))
        with self.assertRaisesRegex(ValueError, rule_id):
            self.build('test-2', '2', ('--previous-manifest', previous))
        self.assertFalse((self.root/'out/releases/test-2').exists())

        source = config['rules'][0]
        returned = dict(source, id=rule_id, file='rules/fixture-return.json')
        document = dict(builder.read(self.root/source['file']), id=rule_id, name='Fixture Return')
        config['rules'].append(returned)
        (self.root/returned['file']).write_bytes(builder.encoded(document))
        self.assert_catalog_release(config, previous)

    def test_active_catalog_must_be_nonempty_and_bounded(self):
        config = builder.read(self.root/'catalog.json')
        for count in (0, 257):
            with self.subTest(count=count):
                invalid = dict(config, rules=config['rules'][:1] * count)
                (self.root/'catalog.json').write_bytes(builder.encoded(invalid))
                with self.assertRaisesRegex(ValueError, 'Source limit'):
                    builder.load()

    def test_retired_ids_obey_client_format_and_limit(self):
        config = builder.read(self.root/'catalog.json')
        retired = ['native:fixture.' + str(i) for i in range(511)] + ['native:' + 'a' * 96]
        config['retired'] = retired
        (self.root/'catalog.json').write_bytes(builder.encoded(config))
        self.assertEqual(builder.load()[0]['retired'], retired)
        config['retired'] = retired + ['native:one-more']
        (self.root/'catalog.json').write_bytes(builder.encoded(config))
        with self.assertRaisesRegex(ValueError, 'Retired source limit'):
            builder.load()
        for bad in ('native:', 'native:Upper', 'native:-bad', 'native:' + 'a' * 97,
                    'author:foreign', 'native:space here', None):
            with self.subTest(bad=bad):
                config['retired'] = [bad]
                (self.root/'catalog.json').write_bytes(builder.encoded(config))
                with self.assertRaisesRegex(ValueError, 'Retired source identity'):
                    builder.load()

    def test_retired_id_cannot_also_be_distributed(self):
        config = builder.read(self.root/'catalog.json')
        config['retired'].append(config['rules'][0]['id'])
        (self.root/'catalog.json').write_bytes(builder.encoded(config))
        with self.assertRaisesRegex(ValueError, 'Retired/distributed overlap'):
            builder.load()

    def test_old_bootstrap_field_is_rejected(self):
        config = builder.read(self.root/'catalog.json')
        config['bootstrapIds'] = [config['rules'][0]['id']]
        (self.root/'catalog.json').write_bytes(builder.encoded(config))
        with self.assertRaisesRegex(ValueError, 'Unsupported catalog fields'):
            builder.load()

    def test_client_export_options_are_rejected_before_any_output(self):
        for option in ('--client-assets', '--client-dart'):
            with self.subTest(option=option):
                destination = self.root/'client'
                error = io.StringIO()
                with self.assertRaises(SystemExit) as failure, contextlib.redirect_stderr(error):
                    self.build(extra=(option, destination))
                self.assertEqual(failure.exception.code, 2)
                self.assertIn(option, error.getvalue())
                self.assertFalse(destination.exists())
                self.assertFalse((self.root/'out').exists())

    def test_duplicate_json_and_rule_path_scope_rejected(self):
        config=builder.read(self.root/'catalog.json');config['rules'][0]['file']='../outside.json'
        (self.root/'catalog.json').write_bytes(builder.encoded(config))
        with self.assertRaisesRegex(ValueError,'scope'):builder.load()
        (self.root/'bad.json').write_text('{"schema":1,"schema":2}')
        with self.assertRaisesRegex(ValueError,'Duplicate'):builder.read(self.root/'bad.json')

    def test_independent_release_carries_hash_bound_recipient_notices(self):
        manifest=builder.read(self.build())
        self.assertEqual(len(manifest['notices']),1)
        item=manifest['notices'][0]
        content=(self.root/'out'/item['path']).read_bytes()
        self.assertEqual(content,(ROOT/'notices/LICENSE.KazumiRules').read_bytes())
        self.assertEqual(builder.digest(content),item['sha256'])
        self.assertEqual(len(content),item['bytes'])
        # Simulated approved license input; never assigns the actual repository
        # a license or signs/publishes an artifact.
        (self.root/'LICENSE').write_text('TEST FIXTURE ONLY',encoding='utf-8')
        manifest=builder.read(self.build('test-2','2'))
        self.assertEqual([Path(n['path']).name for n in manifest['notices']],['LICENSE.KazumiRules','LICENSE'])

    def test_formal_publication_requires_owner_license_before_output_or_key_use(self):
        with patch.object(builder.subprocess,'run') as command:
            with self.assertRaisesRegex(ValueError,'owner-approved root LICENSE'):
                self.build(extra=('--key-file',self.root/'NOT_A_REAL_KEY'))
            command.assert_not_called()
        self.assertFalse((self.root/'out').exists())

    def test_first_publication_stages_only_explicit_ignored_distribution(self):
        # Reproduce the published branch inheriting main's ignored dist/.
        repo=self.root/'git-fixture';repo.mkdir()
        def git(*args):
            return subprocess.run(['git','-C',str(repo),*args],capture_output=True,check=False)
        self.assertEqual(git('init','--quiet').returncode,0)
        (repo/'.gitignore').write_text('dist/\n',encoding='utf-8')
        (repo/'dist').mkdir();(repo/'dist/rules.json').write_text('{}',encoding='utf-8')
        self.assertNotEqual(git('add','--','dist').returncode,0)
        self.assertEqual(git('add','-f','--','dist').returncode,0)
        self.assertEqual(git('diff','--cached','--name-only').stdout.decode().strip(),'dist/rules.json')
        workflow=(ROOT/'.github/workflows/publish.yml').read_text(encoding='utf-8')
        self.assertIn('git add -f -- dist',workflow)


if __name__=='__main__':unittest.main()
