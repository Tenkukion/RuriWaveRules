"""Data-only NativeRule release builder. No private application imports.

Signing delegates to OpenSSL Ed25519 (RFC8032), never an in-house primitive.
Ordinary validation/build does not create keys, publish, or access the network.
"""
import argparse
import base64
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
TOP = {'schema','id','name','version','baseUrl','allowedOrigins','search','catalog',
       'headers','verificationSelector','resolver','blockAds','mediaReferer'}
SEARCH = {'path','method','parameters','root','items','title','reference','format','acquisition'}
CATALOG = {'root','roads','episodes','title','reference','format','subject','delimited',
           'episodeGroups','nextDataKeys','acquisition','roadSelector'}
FIELD = {'selector','kind','attribute','template','httpUrl'}
SOURCE_ID = re.compile(r'native:[a-z0-9][a-z0-9.-]{0,95}')

def encoded(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode('utf-8')

def digest(value):
    return hashlib.sha256(value).hexdigest()

def read(path):
    # Duplicate JSON keys are invalid, including signed metadata.
    def pairs(items):
        result = {}
        for k,v in items:
            if k in result: raise ValueError('Duplicate JSON key')
            result[k] = v
        return result
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=pairs)

def check(condition, message):
    if not condition: raise ValueError(message)

def validate_road_selector(rule):
    catalog = rule['catalog']
    selector = catalog['roadSelector']
    check(isinstance(selector, dict) and set(selector) == {'parameter', 'lines'}
          and selector['parameter'] in ('source', 'line'), 'Road selector contract')
    lines = selector['lines']
    check(isinstance(lines, dict) and 1 <= len(lines) <= 32, 'Road selector lines')
    for name, code in lines.items():
        # Match the interpreter's UTF-16 length and trim semantics, including BOM.
        check(isinstance(name, str) and 0 < len(name.encode('utf-16-le')) <= 128
              and not re.search(r'^[\s\ufeff]|[\s\ufeff]$|[\x00-\x1f\x7f]', name), 'Road name')
        check(isinstance(code, str) and re.fullmatch(r'[a-zA-Z0-9_-]{1,32}', code), 'Road code')
    check(len(set(lines.values())) == len(lines), 'Duplicate road code')
    check(urlsplit(rule['baseUrl']).scheme == 'https' and rule.get('resolver', 'browser') == 'browser'
          and catalog.get('format') == 'json' and 'delimited' not in catalog and 'episodeGroups' not in catalog
          and catalog.get('subject', {}).get('kind') == catalog['reference']['kind'] == 'json',
          'Road selector requires an HTTPS browser rule with a JSON catalog')
    slug = r'[a-zA-Z][a-zA-Z0-9_-]{0,31}'
    template = catalog['reference'].get('template')
    check(isinstance(template, str) and re.fullmatch('/' + slug + r'/\{subject\}/' + slug + r'/\{value\}', template),
          'Road selector episode template')

def text_field(value, path, limit=2048):
    check(isinstance(value, str) and re.search(r'[^\s\ufeff]', value)
          and '\x00' not in value and len(value.encode('utf-16-le')) <= 2 * limit,
          f'{path}: expected nonempty text up to {limit} UTF-16 units')


def locator_origin(value, path):
    check(isinstance(value, str) and not re.search(r'[\x00-\x20\\#]', value),
          f'{path}: expected HTTP(S) URL without fragment')
    try:
        uri = urlsplit(value)
        port = uri.port
    except ValueError as exc:
        raise ValueError(f'{path}: invalid authority') from exc
    check(uri.scheme in ('https', 'http') and uri.hostname and uri.username is None
          and port != 0, f'{path}: expected HTTP(S) origin without credentials')
    return f'{uri.scheme}://{uri.netloc}'


def unknown_fields(data, allowed, path=''):
    for key in data:
        if key not in allowed:
            raise ValueError(f'{path}{key}: not in the official distribution profile')


def json_path(value, path):
    # Deliberately a distribution subset, not a JSONPath evaluator.
    # Leave parsing/evaluation to the actual client in the compatibility check.
    text_field(value, path)
    check(re.fullmatch(r'\$(?:\.[a-zA-Z_][a-zA-Z_0-9]*|\[(?:0|[1-9][0-9]{0,8}|\*)\])*', value),
          f'{path}: expected root, simple property, array index or wildcard')


def validate_extraction(field, path, fmt, has_subject):
    check(isinstance(field, dict), f'{path}: expected extraction object')
    unknown_fields(field, FIELD, path + '.')
    kind = field.get('kind')
    check(kind in ('text', 'ownText', 'attribute', 'json'), f'{path}.kind: unsupported extraction')
    check((kind == 'json') == (fmt == 'json'), f'{path}.kind: incompatible with {fmt} document')
    selector = field.get('selector')
    check(isinstance(selector, str), f'{path}.selector: expected string')
    if kind == 'json':
        json_path(selector, path + '.selector')
    check((kind == 'attribute') == ('attribute' in field), f'{path}.attribute: requires attribute kind')
    if kind == 'attribute':
        text_field(field['attribute'], path + '.attribute')
    check(type(field.get('httpUrl', False)) is bool, f'{path}.httpUrl: expected boolean')
    if 'template' in field:
        template = field['template']
        text_field(template, path + '.template')
        rest = template.replace('{value}', '')
        if path == 'catalog.reference' and has_subject:
            rest = rest.replace('{subject}', '')
        check('{value}' in template and not re.search(r'[{}]', rest),
              f'{path}.template: require {{value}} and allow {{subject}} only for an episode with catalog.subject')


def validate_catalog_shape(catalog, fmt):
    if 'nextDataKeys' in catalog:
        keys = catalog['nextDataKeys']
        check(fmt == 'json' and 'delimited' not in catalog and isinstance(keys, list)
              and 1 <= len(keys) <= 8
              and all(isinstance(key, str) and re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_]{0,63}', key)
                      for key in keys) and len(set(keys)) == len(keys),
              'catalog.nextDataKeys: require 1-8 distinct identifiers in non-delimited JSON')
    if 'episodeGroups' in catalog:
        groups = catalog['episodeGroups']
        check(fmt == 'html' and isinstance(groups, list) and 1 <= len(groups) <= 32
              and all(isinstance(s, str) and s.strip() for s in groups)
              and len(set(groups)) == len(groups),
              'catalog.episodeGroups: require 1-32 distinct HTML selectors')
    if 'delimited' in catalog:
        fields = catalog['delimited']
        check(fmt == 'json' and isinstance(fields, dict)
              and set(fields) == {'roadNames', 'roadEpisodes'},
              'catalog.delimited: require JSON roadNames and roadEpisodes')
        for key, path in fields.items():
            json_path(path, 'catalog.delimited.' + key)


def validate_rule(rule):
    check(isinstance(rule, dict), 'Expected rule object')
    if rule.get('schema') == 1:
        check('mediaReferer' not in rule, 'mediaReferer: requires schema 2')
        check('roadSelector' not in rule['catalog'], 'catalog.roadSelector: requires schema 2')
    unknown_fields(rule, TOP)
    check(type(rule.get('schema')) is int and rule['schema'] in (1, 2), 'Unsupported native schema')
    check(isinstance(rule.get('id'), str) and SOURCE_ID.fullmatch(rule['id']), 'id: invalid source identity')
    check(isinstance(rule.get('version'), str)
          and re.fullmatch(r'[0-9]{1,9}(?:\.[0-9]{1,9}){0,5}', rule['version']),
          'version: expected dotted decimal components')
    text_field(rule.get('name'), 'name', 256)
    check(not re.search(r'^[\s\ufeff]|[\s\ufeff]$', rule['name']), 'name: must be trimmed')
    text_field(rule.get('baseUrl'), 'baseUrl')
    origins = rule.get('allowedOrigins')
    check(isinstance(origins, list) and 1 <= len(origins) <= 16, 'allowedOrigins: expected 1-16 origins')
    scope = set()
    for value in origins:
        origin = locator_origin(value, 'allowedOrigins')
        check(value in (origin, origin + '/') and origin not in scope, 'allowedOrigins: invalid or duplicate origin')
        scope.add(origin)
    check(locator_origin(rule['baseUrl'], 'baseUrl') in scope, 'baseUrl: outside scope')
    check(rule.get('resolver', 'browser') in ('browser', 'embedded'), 'resolver: unsupported profile')
    check(type(rule.get('blockAds', False)) is bool, 'blockAds: expected boolean')
    if 'verificationSelector' in rule:
        text_field(rule['verificationSelector'], 'verificationSelector')
    headers = rule.get('headers', {})
    check(isinstance(headers, dict) and len({k.lower() for k in headers}) == len(headers), 'headers: invalid or duplicate')
    for key, value in headers.items():
        check(key.lower() in ('user-agent', 'accept', 'accept-language', 'referer')
              and isinstance(value, str) and '\r' not in value and '\n' not in value,
              'headers: unsupported request header')
        if key.lower() == 'referer':
            check(locator_origin(value, 'headers.Referer') in scope, 'headers.Referer: outside scope')
    for kind, allowed, selectors in [('search', SEARCH, ('root', 'items')),
                                     ('catalog', CATALOG, ('root', 'roads', 'episodes'))]:
        section = rule.get(kind)
        check(isinstance(section, dict), f'{kind}: expected object')
        unknown_fields(section, allowed, kind + '.')
        fmt = section.get('format', 'html')
        check(fmt in ('html', 'json'), f'{kind}.format: expected html or json')
        acquisition = section.get('acquisition', 'http')
        check(acquisition in ('http', 'browser'), f'{kind}.acquisition: expected http or browser')
        check(acquisition != 'browser' or fmt == 'html', f'{kind}.format: browser requires HTML')
        if kind == 'catalog':
            validate_catalog_shape(section, fmt)
        for key in selectors:
            validate = json_path if fmt == 'json' else text_field
            validate(section.get(key), f'{kind}.{key}')
        for key in ('title', 'reference', 'subject'):
            if key == 'subject' and key not in section:
                continue
            validate_extraction(section.get(key), f'{kind}.{key}', fmt, 'subject' in section)
        if kind == 'search':
            text_field(section.get('path'), 'search.path')
            path = section['path']
            check('#' not in path and '\\' not in path and path == path.strip()
                  and not path.startswith('///'), 'search.path: ambiguous path or fragment')
            if re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', path):
                locator_origin(path, 'search.path')
            try:
                target = urljoin(rule['baseUrl'], path)
            except ValueError as exc:
                raise ValueError('search.path: invalid locator') from exc
            check(locator_origin(target, 'search.path') in scope,
                  'search.path: outside scope')
            method = section.get('method')
            check(method in ('GET', 'POST'), 'search.method: expected GET or POST')
            check(acquisition != 'browser' or method == 'GET', 'search.method: browser requires GET')
            params = section.get('parameters')
            check(isinstance(params, dict) and len(params) <= 32 and '{query}' in params.values(),
                  'search.parameters: expected at most 32 parameters and a {query} value')
            check(all(isinstance(v, str) and (v == '{query}' or not re.search(r'[{}]', v))
                      for v in params.values()), 'search.parameters: unsupported query template')
    # Older clients skip incompatible members before parsing the rule document.
    selector = 'roadSelector' in rule['catalog']
    check((rule['schema'] == 2) == (selector or 'mediaReferer' in rule), 'Rule schema and fields disagree')
    if 'mediaReferer' in rule:
        check(rule['mediaReferer'] == 'pageOnly' and not any(k.lower() == 'referer' for k in headers),
              'Invalid media Referer policy')
    if selector:
        validate_road_selector(rule)
    check(len(encoded(rule)) <= 64*1024, 'Rule size')

def load():
    config=read(ROOT/'catalog.json')
    check(set(config)=={'schema','namespace','rules','retired'}, 'Unsupported catalog fields')
    check(config['schema']==1 and config['namespace']=='ruriwave.official', 'Repository namespace')
    check(isinstance(config['rules'], list) and 1 <= len(config['rules']) <= 256, 'Source limit')
    rules={}; entries=[]; names=set()
    for meta in config['rules']:
        path=(ROOT/meta['file']).resolve()
        check(path.is_relative_to((ROOT/'rules').resolve()) and path.suffix=='.json', 'Rule path scope')
        try:
            rule = read(path)
            validate_rule(rule)
        except ValueError as error:
            raise ValueError(f'{path.name}: {error}') from error
        check(rule['id']==meta['id'] and rule['id'] not in rules and rule['name'].lower() not in names,'Duplicate identity/name')
        check(type(meta.get('ruleSchema')) is int and meta['ruleSchema']==rule['schema'], 'Rule schema mismatch')
        minimum, maximum = meta.get('minimumEngine'), meta.get('maximumEngine')
        check(type(meta['defaultEnabled']) is bool and type(minimum) is int and type(maximum) is int
              and 0 <= minimum <= maximum <= 0x7fffffff, 'Compatibility/default')
        text=encoded(rule).decode('utf-8');rules[rule['id']]=text;names.add(rule['name'].lower())
        entries.append({k:meta[k] for k in ('id','defaultEnabled','ruleSchema','minimumEngine','maximumEngine')} |
                       {'name':rule['name'],'version':rule['version'],'sha256':digest(text.encode('utf-8'))})
    retired=config['retired']
    check(isinstance(retired, list) and len(retired) <= 512, 'Retired source limit')
    check(all(isinstance(k, str) and SOURCE_ID.fullmatch(k) for k in retired), 'Retired source identity')
    check(len(set(retired))==len(retired) and not set(retired)&rules.keys(), 'Retired/distributed overlap')
    check(not ({p.name for p in (ROOT/'rules').glob('*.json')} - {Path(m['file']).name for m in config['rules']}), 'Unreferenced rule file')
    return config,rules,entries

def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists(): check(path.read_bytes()==data, 'Immutable output already exists: '+str(path))
    else: path.write_bytes(data)

def release_notices(formal):
    # Explicit allowlist only: never copy repository documentation, credentials
    # or arbitrary files into a public artifact. Root LICENSE is an owner choice.
    check(not formal or (ROOT/'LICENSE').is_file(),
          'Formal publication requires an owner-approved root LICENSE')
    names=['notices/LICENSE.KazumiRules']
    if (ROOT/'LICENSE').is_file(): names.append('LICENSE')
    result={}
    for name in names:
        path=ROOT/name
        check(path.is_file(), 'Required recipient notice missing: '+name)
        content=path.read_bytes()
        check(0 < len(content) <= 64*1024, 'Recipient notice size')
        content.decode('utf-8')
        result['notices/'+path.name]=content
    return result

def main():
    ap=argparse.ArgumentParser();ap.add_argument('command',choices=['validate','build'])
    ap.add_argument('--output',type=Path);ap.add_argument('--sequence',type=int);ap.add_argument('--version')
    ap.add_argument('--revision');ap.add_argument('--issued-at');ap.add_argument('--expires-at')
    ap.add_argument('--key-file',type=Path);ap.add_argument('--key-id');ap.add_argument('--expected-public-key')
    ap.add_argument('--previous-manifest',type=Path)
    args=ap.parse_args();config,rules,entries=load()
    if args.command=='validate': print('VALID_RULES',len(rules));return
    check(args.output is not None and args.sequence is not None and 0<=args.sequence<=0x7fffffff and args.version and args.revision,'Build identity required')
    check(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9.-]{0,63}',args.version), 'Release version')
    start=dt.datetime.fromisoformat(args.issued_at.replace('Z','+00:00'));end=dt.datetime.fromisoformat(args.expires_at.replace('Z','+00:00'))
    check(start.utcoffset()==dt.timedelta() and end.utcoffset()==dt.timedelta() and dt.timedelta() < end-start <= dt.timedelta(days=31), 'Manifest validity')
    notices=release_notices(bool(args.key_file))
    bundle=encoded(rules)
    check(len(bundle)<=4*1024*1024,'Client bundle limit')
    manifest={'schema':1,'namespace':config['namespace'],'sequence':args.sequence,'version':args.version,
              'gitRevision':args.revision,'issuedAt':args.issued_at,'expiresAt':args.expires_at,
              'bundlePath':f'releases/{args.version}/rules.json','bundleSha256':digest(bundle),'bundleBytes':len(bundle),
              'rules':entries,'retired':config['retired'],
              'notices':[{'path':f'releases/{args.version}/{name}','sha256':digest(content),'bytes':len(content)}
                         for name,content in notices.items()]}
    payload=encoded(manifest)
    check(len(payload) <= 160 * 1024, 'Client manifest limit')
    if args.key_file:
        text_field(args.key_id, 'keyId', 256)
    if args.previous_manifest:
        previous=read(args.previous_manifest)
        check(previous['namespace']==config['namespace'] and previous['sequence']<args.sequence, 'Release sequence must advance')
        by_id={e['id']:e for e in previous['rules']}
        # Every prior identity must still be distributed or explicitly retired.
        # Moving a retired ID back into the active catalog is an explicit return.
        missing = (set(by_id) | set(previous['retired'])) - rules.keys() - set(config['retired'])
        check(not missing, 'Previous IDs must remain active or retired: ' + ', '.join(sorted(missing)))
        for entry in entries:
            old=by_id.get(entry['id'])
            if old:
                check(old['name']==entry['name'], 'Stable source name changed')
                version=lambda e: tuple(int(p) for p in e['version'].split('.'))
                # Padding makes 1 and 1.0 the same version, like the client.
                left=version(entry);right=version(old);size=max(len(left),len(right))
                left+=tuple(0 for _ in range(size-len(left)));right+=tuple(0 for _ in range(size-len(right)))
                check(left>=right and (entry['sha256']==old['sha256'] or left>right), 'Changed rule requires a higher source version')
    release=args.output/'releases'/args.version
    for name,content in notices.items(): write(release/name,content)
    write(release/'rules.json',bundle);write(release/'manifest.json',payload)
    if args.key_file:
        now=dt.datetime.now(dt.timezone.utc)
        check(start<=now+dt.timedelta(minutes=5) and end>now,'Formal manifest must be current when published')
        check(args.sequence>0 and re.fullmatch(r'[a-f0-9]{40}',args.revision) and args.key_id and args.expected_public_key, 'Formal signing requires real Git revision/sequence/approved key identity')
        expected=base64.b64decode(args.expected_public_key,validate=True)
        check(len(expected)==32,'Expected approved raw Ed25519 public key')
        # No key creation, no secret copied to output, stdout or subprocess logs.
        with tempfile.TemporaryDirectory(prefix='ruri-rule-sign-') as temporary:
            inp=Path(temporary)/'payload';sig=Path(temporary)/'signature';pub=Path(temporary)/'public.der';inp.write_bytes(payload)
            public=subprocess.run(['openssl','pkey','-in',str(args.key_file),'-pubout','-outform','DER'],capture_output=True)
            # OpenSSL emits RFC8410 SubjectPublicKeyInfo; check the Ed25519 OID
            # and the independently approved public bytes before signing.
            check(public.returncode==0 and public.stdout==bytes.fromhex('302a300506032b6570032100')+expected,'Signing key does not match approved Ed25519 publisher')
            pub.write_bytes(public.stdout)
            result=subprocess.run(['openssl','pkeyutl','-sign','-rawin','-inkey',str(args.key_file),'-in',str(inp),'-out',str(sig)],capture_output=True)
            check(result.returncode==0, 'OpenSSL signing failed')
            signature=sig.read_bytes();check(len(signature)==64,'Ed25519 signature required')
            verify=subprocess.run(['openssl','pkeyutl','-verify','-rawin','-pubin','-keyform','DER','-inkey',str(pub),'-in',str(inp),'-sigfile',str(sig)],capture_output=True)
            check(verify.returncode==0,'Signature read-back verification failed')
        envelope=encoded({'algorithm':'Ed25519','keyId':args.key_id,'payload':base64.b64encode(payload).decode(), 'signature':base64.b64encode(signature).decode()})
        check(len(envelope) <= 256 * 1024, 'Client signed envelope limit')
        write(release/'manifest.signed.json',envelope)
        # A site deployment exposes the complete immutable tree and this entry
        # in one Pages artifact; no commit-triggered live update.
        latest=args.output/'latest.json';latest.write_bytes(envelope)
    print('BUILT',args.version,'SIGNED' if args.key_file else 'LOCAL_UNSIGNED_NOT_PUBLISHED')

if __name__=='__main__':main()
