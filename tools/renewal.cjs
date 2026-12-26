'use strict';
// Expiry-only maintenance. The existing builder owns rule encoding and signing.
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const {execFileSync} = require('node:child_process');

const DAY = 86400000;
const KEY_ID = 'ruri-rules-20261021';
const PUBLIC_KEY = '8mXfze6TCAuQBca4/r7fYRKu0yGv0tYUB5Wbe7UFpV4=';
const sha = data => crypto.createHash('sha256').update(data).digest('hex');

function verify(bytes, key = PUBLIC_KEY) {
  const envelope = JSON.parse(bytes);
  assert.equal(envelope.algorithm, 'Ed25519');
  assert.equal(envelope.keyId, KEY_ID);
  const pub = crypto.createPublicKey({format: 'jwk', key: {
    kty: 'OKP', crv: 'Ed25519', x: Buffer.from(key, 'base64').toString('base64url')
  }});
  const raw = Buffer.from(envelope.payload, 'base64');
  assert(crypto.verify(null, raw, pub, Buffer.from(envelope.signature, 'base64')), 'invalid signature');
  const data = JSON.parse(raw);
  assert.equal(data.schema, 1);
  assert.equal(data.namespace, 'ruriwave.official');
  assert.match(data.version, /^[a-zA-Z0-9][a-zA-Z0-9.-]{0,63}$/);
  assert.match(data.gitRevision, /^[0-9a-f]{40}$/);
  assert(Number.isInteger(data.sequence) && data.sequence > 0 && data.sequence <= 0x7fffffff);
  return {raw, data};
}

// Only release identity, UTC interval and the version prefix of asset paths may change.
function content(data) {
  const {sequence, version, gitRevision, issuedAt, expiresAt, ...body} = data;
  const prefix = 'releases/' + version + '/';
  assert.equal(body.bundlePath, prefix + 'rules.json');
  body.bundlePath = 'rules.json';
  body.notices = body.notices.map(entry => {
    assert(entry.path.startsWith(prefix + 'notices/'));
    const relative = entry.path.slice(prefix.length);
    assert.match(relative, /^notices\/[A-Za-z0-9][A-Za-z0-9._-]*$/);
    return {...entry, path: relative};
  });
  return body;
}

function plan(previous, now) {
  const start = Date.parse(previous.issuedAt);
  const end = Date.parse(previous.expiresAt);
  assert(start <= now && end > start && end - start <= 31 * DAY, 'invalid prior window');
  const sequence = previous.sequence + 1;
  assert(sequence <= 0x7fffffff, 'sequence exhausted');
  return {
    due: end - now <= 10 * DAY,
    sequence, version: 'renew-' + sequence,
    issued: new Date(now).toISOString(), expires: new Date(now + 31 * DAY).toISOString()
  };
}

function run(dist, phase, revision, expected, key = PUBLIC_KEY) {
  assert(['check','prepare','verify'].includes(phase));
  assert.match(revision, /^[a-f0-9]{40}$/);
  const file = (...parts) => fs.readFileSync(path.join(dist, ...parts));
  const signed = file('latest.json');
  const {data, raw} = verify(signed, key);
  const dir = 'releases/' + data.version;
  assert.deepEqual(signed, file(dir, 'manifest.signed.json'));
  assert.deepEqual(raw, file(dir, 'manifest.json'));
  const body = content(data);
  for (const item of [...body.notices, {path:body.bundlePath, bytes:body.bundleBytes, sha256:body.bundleSha256}]) {
    const asset = file(dir, item.path);
    assert(asset.length === item.bytes && sha(asset) === item.sha256, 'changed release asset');
  }
  if (phase === 'verify') {
    assert.equal(sha(raw), expected, 'signed result differs from approved preview');
    return;
  }
  if (phase === 'prepare') assert.equal(sha(signed), expected, 'published baseline changed');
  const next = plan(data, Math.floor(Date.now()/1000)*1000);
  if (phase === 'prepare') assert(next.due, 'not due');
  assert(!fs.existsSync(path.join(dist, 'releases', next.version)), 'immutable version collision');
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'rules-preview-'));
  try {
    execFileSync(process.platform === 'win32' ? 'python' : 'python3', [
      '-B', path.join(__dirname,'build_release.py'), 'build', '--output', temp,
      '--sequence', String(next.sequence), '--version', next.version, '--revision', revision,
      '--issued-at', next.issued, '--expires-at', next.expires,
      '--previous-manifest', path.join(dist, dir, 'manifest.json')
    ], {stdio: 'inherit'});
    const preview = fs.readFileSync(path.join(temp,'releases',next.version,'manifest.json'));
    assert.deepEqual(content(JSON.parse(preview)), body, 'rule or notice changes require manual publication');
    console.log('Verified', data.version, 'expires', data.expiresAt, 'renewal due:', next.due);
    const result = {...next, baseline:sha(signed), preview:sha(preview)};
    if (process.env.GITHUB_OUTPUT) {
      for (const [name,value] of Object.entries(result))
        fs.appendFileSync(process.env.GITHUB_OUTPUT, name + '=' + value + '\n');
    }
    return result;
  } finally {
    fs.rmSync(temp,{recursive:true,force:true});
  }
}

if (require.main === module) {
  run(process.argv[3], process.argv[2], process.env.GITHUB_SHA, process.env.EXPECTED_HASH);
}
module.exports = {plan, content, verify, run};
