'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const {execFileSync} = require('node:child_process');
const {plan, content, verify, run} = require('../tools/renewal.cjs');

const day = 86400000;
const now = Math.floor(Date.now()/1000)*1000;
const rev = '1'.repeat(40);
const prior = {
  issuedAt: new Date(now - 21*day).toISOString(),
  expiresAt: new Date(now + 10*day).toISOString(),
  sequence: 9, version: 'test-9', gitRevision:rev
};
test('week before window, exact boundary, late recovery and next batch', () => {
  assert(!plan(prior,now-1).due);
  for (const time of [now, now + 12*day]) {
    const next = plan(prior,time);
    assert(next.due);
    assert.equal(next.sequence,10);
    assert.equal(Date.parse(next.expires)-time,31*day);
  }
  assert.throws(()=>plan(prior,now-22*day));
  assert.throws(()=>plan({...prior,sequence:2147483647},now));
  assert.throws(()=>plan({...prior,expiresAt:'bogus'},now));
  assert.throws(()=>plan({...prior,expiresAt:new Date(now+11*day).toISOString()},now));
});
test('compare all rule, ordering, notice and retirement fields', () => {
  const r = {...prior,bundlePath:'releases/test-9/rules.json',rules:[1,2],retired:[],
    notices:[{path:'releases/test-9/notices/LICENSE',sha256:'old'}]};
  const next = JSON.parse(JSON.stringify(r).replaceAll('test-9','renew-10'));
  assert.deepEqual(content(r),content({...next,sequence:10,gitRevision:'2'.repeat(40)}));
  for (const change of [{rules:[2,1]},{retired:['abc']},{extra:1},{notices:[]},{bundleSha256:'new'}])
    assert.notDeepEqual(content(r),content({...next,...change}));
  assert.throws(()=>content({...r,bundlePath:'releases/other/rules.json'}));
  assert.throws(()=>content({...r,notices:[{path:'releases/test-9/notices/../rules.json'}]}));
});
test('real builder and temporary test signature, mismatch, duplicate and post-sign guards', t => {
  // The test key never leaves memory. The CLI accepts only the publisher pin.
  const {publicKey, privateKey} = crypto.generateKeyPairSync('ed25519');
  const key = publicKey.export({format:'jwk'}).x;
  const root = fs.mkdtempSync(path.join(os.tmpdir(),'ruri-test-'));
  t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const original = process.env.GITHUB_OUTPUT;
  delete process.env.GITHUB_OUTPUT;
  t.after(()=>{if (original !== undefined) process.env.GITHUB_OUTPUT = original;});
  function build(version,sequence,issued,expires) {
    execFileSync(process.platform === 'win32' ? 'python':'python3',[
      '-B',path.resolve(__dirname,'../tools/build_release.py'),'build','--output',root,
      '--version',version,'--sequence',String(sequence),'--revision',rev,
      '--issued-at',issued,'--expires-at',expires
    ]);
    const dir = path.join(root,'releases',version);
    const raw = fs.readFileSync(path.join(dir,'manifest.json'));
    const env = Buffer.from(JSON.stringify({algorithm:'Ed25519',keyId:'ruri-rules-20261021',
      payload:raw.toString('base64'),signature:crypto.sign(null,raw,privateKey).toString('base64')}));
    fs.writeFileSync(path.join(dir,'manifest.signed.json'),env);
    fs.writeFileSync(path.join(root,'latest.json'),env);
    return env;
  }
  const env = build(prior.version,9,prior.issuedAt,prior.expiresAt);
  assert.throws(()=>verify(env));
  assert.throws(()=>verify(JSON.stringify({...JSON.parse(env),signature:'bad'}),key));
  const initial = run(root,'check',rev,null,key);
  assert.equal(initial.due,true);
  assert.throws(()=>run(root,'prepare',rev,'wrong',key),/baseline changed/);
  const p = run(root,'prepare',rev,initial.baseline,key);
  fs.mkdirSync(path.join(root,'releases',p.version));
  assert.throws(()=>run(root,'check',rev,null,key),/collision/);
  fs.rmdirSync(path.join(root,'releases',p.version));
  build(p.version,p.sequence,p.issued,p.expires);
  run(root,'verify',rev,p.preview,key);
  assert.throws(()=>run(root,'verify',rev,'wrong',key),/differs/);
  assert.equal(run(root,'check',rev,null,key).due,false);
  fs.appendFileSync(path.join(root,'releases',p.version,'rules.json'),' ');
  assert.throws(()=>run(root,'check',rev,null,key),/asset/);
});
