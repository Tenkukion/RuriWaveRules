# RuriWaveRules

Public activation authorized on 2026-10-21 for Tenkukion/RuriWaveRules and GitHub
Pages. Actual publication/signature status is proved by the repository and its
signed immutable releases, not by this authorization statement.

Initial signed publication: `2026.10.21-1`, sequence `1`, from source
`b79a2b912cd34e234e34d94e4c205c60df85cd5b`. The protected publication and Pages
workflow completed on 2026-10-21. Distribution is available at
<https://tenkukion.github.io/RuriWaveRules/latest.json>; immutable release files
are under `releases/2026.10.21-1/`. Always verify signatures and validity instead
of treating this README as a freshness assertion. Ordinary commits still do not
publish a new rules release.

Data-only source rules for the RuriWave NativeRule interpreter.
The application source, user data, internal reports and build/signing material
do not belong in this repository.

`rules/` contains the editable rule documents. The ordered `rules` array in
`catalog.json` defines each member's stable ID, compatibility and installation
default. The builder includes every listed member in the manifest and bundle,
and records withdrawals in `retired`. Edit the source documents and catalog
together. When comparing against the previous manifest, the builder requires
every earlier source ID to remain in the active catalog or in `retired`.
To restore a retired source, move its ID back to the active catalog.
Never edit a generated release by hand.

Validate: `python tools/build_release.py validate`

Regression: `python -B -m unittest discover -s tests -v`.
Validation checks the data-only contract and current retained rules; the private
client's NativeRule interpreter tests additionally validate its generated App
snapshot. This is not a live website availability test.

Prepare an unsigned **local-only** snapshot:
`python tools/build_release.py build --output dist/local --sequence 0 --version local-1 --revision LOCAL_PREPARATION --issued-at 2026-10-21T00:00:00Z --expires-at 2026-10-28T00:00:00Z`

Publishing is a separate explicit workflow, not an ordinary commit. All rule
documents must pass the client interpreter contract before application bundling.
Rules are not executable scripts and cannot grant new browser/network powers.

The MXdm configuration (`native:mxdm`) was authored from the public search
form, result links and episode lists at <https://www.dcc3.com/>. The short
and long lists on <https://www.dcc3.com/detail/20336/> and
<https://www.dcc3.com/detail/2742/> use the same per-line container.
This configuration is covered by the repository MIT license.

The girigiri 愛動漫 configuration (`native:giri`) uses API and playback-page
configuration from [Predidit/KazumiRules, giriGiriLove.json](https://github.com/Predidit/KazumiRules/blob/64ea35976c383a3a760eb23d744fcada076317ee/giriGiriLove.json).
The upstream MIT license and copyright notice are included in
[notices/LICENSE.KazumiRules](notices/LICENSE.KazumiRules). The NativeRule
uses the site's second catalog slot, observed as the simplified Chinese
track (`chs`) on the tested titles. A missing second slot yields no episodes.

The Black Cat rule (`native:heimao`) was authored from the public search form, result titles and episode links on <https://www.bmddm.com/>. It follows the site's playback links marked for 播放Ⅱ. The older bmmdmm.com name identifies the same site. This rule configuration is covered by the repository MIT license.

The 555 rule (`native:k91`) was authored from the public search form, the search card's Play link and the active episode panel on <https://555k91.com/>. The site chooses the default line per title. Line names observed include 极速蓝光-b and 极速蓝光-R. This rule configuration is covered by the repository MIT license.

Yinghua (`native:yinhuadm`) was retired following reports of advertising during playback. Previous signed batches retain the original MIT-licensed rule. Locally installed copies can be disabled in source management.

## Optional schema 2 fields

Use integer `schema` 2 in the rule and matching `ruleSchema` 2 in its catalog
entry when declaring either or both fields below. Keep the manifest schema and
engine range at 1. Older interpreters skip that member during installation.
Schema 1 accepts neither field.

This example shows only the changed fields in an HTTPS browser rule.

```json
{
  "schema": 2,
  "mediaReferer": "pageOnly",
  "catalog": {
    "format": "json",
    "subject": {"kind": "json", "selector": "$.id"},
    "reference": {"kind": "json", "selector": "$.id", "template": "/show/{subject}/play/{value}"},
    "roadSelector": {"parameter": "source", "lines": {"Main": "A-1", "Backup": "B_2"}}
  }
}
```

`pageOnly` keeps the implicit Referer on page requests and cannot accompany
an explicit Referer header. A JSON road selector maps 1–32 known names to
distinct codes for one query parameter, `source` or `line`. Rows use `code`
or, when absent, `name`. The client checks positive decimal IDs and the same
title across the item, catalog and episode page at runtime.

## Installation contract

- After first-run consent, current clients install and enable the compatible
  members of their offline snapshot in release order.
- On later launches, current clients check for missing compatible sources.
  They append new entries while preserving user ordering, disabled sources,
  groups, local edits and deletions. Older clients may require manual import.
- Updating installed rules keeps user preferences. Explicit reinstallation can
  restore a deleted source. Retiring a source ends its distribution and leaves
  installed copies under user control.
- Playback keeps its source snapshot across episode changes. New rules take
  effect on a subsequent viewing request.

## Trust, freshness, replacement and recovery

Signed manifests use Ed25519 over the exact UTF-8 payload bytes, carried as
base64 with a pinned key ID. Sequence/version, validity, compatibility, file
hashes and namespace are all inside the signed payload. Hash/TLS alone is not
publisher authentication. Private keys must remain outside Git and artifacts.

Clients reject lower accepted sequences and changed content at the same sequence;
expired/future manifests mean **cannot confirm latest state**, not up-to-date.
Local installed rules continue working when checks fail or expire. Freshness
uses the device clock: a detected backwards clock cannot establish freshness;
this does not claim resistance to replacing the entire local data root.

Rule-content recovery does not reset the accepted version floor. The existing
rule Owner serializes a separate security checkpoint before accepting metadata;
an unreadable checkpoint makes online maintenance fail closed while leaving local
playback available. Restoring .lkg content cannot make an older signed manifest
current. Replacing the entire data root or controlling the device clock/storage
is outside this network replay guarantee. Without a previously observed version,
an unexpired signed older release cannot be distinguished from the newest one;
the validity window bounds this freeze risk, it does not eliminate it.

For a rule recovery, restore reviewed earlier rule content, increase its source
version, then publish a new higher sequence with a new validity window. Never
overwrite an old release or lower the client's accepted floor. The normal user
confirmation applies the repair; website playback errors do not trigger rollback.

Trust-key replacement/recovery uses an explicitly reviewed **client release**:
update the pinned public-key configuration, validate old/new signature rejection
tests, build and accept a new client Candidate, then distribute manifests signed
by the approved key. A compromised key is removed, not remotely self-replaced.
The repository cannot declare its own untrusted key trusted. Keep the prior
working local rules during key rollout. Key creation, storage and workflow
permissions require separate owner approval. No production key is included here.

Executable replacement: after the owner approves the new public-key identity,
prepare a JSON map of approved key IDs to raw 32-byte base64 public keys (never
private keys), then run `python tools/replace_client_trust.py --current <client-trust.json> --approved-public-keys <approved-public-keys.json> --revision <old-plus-one> --output <new-client-trust.json>`.
The command creates a new review artifact, never merges old keys or activates it.
For a normal overlap rollout explicitly list both approved keys; for compromise
recovery explicitly omit the compromised key. Review/replace the client's single
`assets/official-rules/trust.json`, run old/new key acceptance/rejection and replay
tests, then use the separately authorized client Candidate/release process. Keep
the accepted sequence floor: key replacement is not a downgrade exemption. If
the signing key is lost, existing rules continue; a client release can pin a new
approved key without requiring a signature from the lost/compromised key.

Recovery limit: current sequence and source-version representations are bounded.
If an already trusted/compromised publisher exhausts those ranges, the public-key
replacement tool alone cannot repair them. An independently reviewed client
recovery release must extend the representation/acceptance policy for the exact
incident; no remote document is allowed to reset the stored floor. That emergency
client migration is not implemented or claimed by this local preparation.

## Workflow activation

Ordinary pushes and pull requests run read-only validation. `publish.yml`
supports manual publication and [scheduled renewal of unchanged releases](RENEWAL.md).
Publication requires `RULES_PUBLISH_ENABLED=true` and the exact
`OFFICIAL_RULES_REPOSITORY`. It uses a normal `published` branch commit for
append-only artifacts, uploads the complete `dist/` tree, then the official Pages
deployment action exposes that whole artifact. Never overwrite a release name;
repair with a higher batch sequence and higher changed-rule versions. A failed
deploy can be retried using the already persisted complete artifact.

Before activation approve public content/provenance/license, actual account,
repository/branch push, Pages configuration, signing identity and storage. The
workflow uses protected `rules-publish` and `github-pages`
environments, minimal job permissions, an encrypted environment secret
`RULES_ED25519_KEY_PEM`, and public `RULES_KEY_ID` / `RULES_PUBLIC_KEY` variables.
Those settings were configured only after the owner's explicit authorization.
Secret values are not part of this repository. Public-key bytes must match the
independently accepted client pin.
Actions are pinned to official release commits. Private keys only enter a
permission-restricted temporary runner file, never the artifact or Git tree.
Each independently downloadable release carries its recipient MIT notice and,
once the owner chooses it, the root license. Their paths, hashes and sizes are
bound by the signed manifest. Formal signing fails before key use if the root
LICENSE is missing; the file does not replace the separate owner approval gate.

The client maintains the offline snapshot exporter. It takes a complete
immutable signed release, verifies the publisher signature, approved manifest
digest, validity window, rule bytes and recipient notices, then preserves the
original bundle and publisher identity in the application. The publisher
builder no longer generates application assets or source code. Existing
signed releases remain immutable.

## Rights and public-operation gate

Ruri-authored contributions are MIT licensed by the owner's 2026-10-21 decision.
The Native configurations moonci, DM84 and sorani conservatively retain their
KazumiRules MIT configuration-input notice. Conversion makes no clean-room claim.
The girigiri configuration (`native:giri`) also uses KazumiRules inputs covered by
the [upstream MIT notice](notices/LICENSE.KazumiRules).
Other rules use selected public-page/API observations, without copying a client
implementation. This does not grant rights to websites, media or trademarks.
Scoped provenance review and the owner's content/license/account/public-operation
and dedicated-key permissions were obtained before initial activation. These do
not authorize publishing the private client or changing its existing license.
