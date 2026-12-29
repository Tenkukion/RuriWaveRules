# Native rule distribution checks

Run these commands from the rule repository. The export creates a new file outside the repository. Use a fresh name on each run.

```sh
python -B tools/build_release.py validate
python -B -m unittest discover -s tests -v
python -B tests/test_rule_contract.py --export ../rule-cases.json
```

The export contains ordered member metadata, rule documents, retired IDs and independent cases derived from a fresh copy of one document. Each case gives the publisher decision, the field expected in a rejection, and whether a current reader should understand the document. Run the exported data through the target client's reader before distribution. That step checks actual CSS selectors, document hashes and client capabilities. Passing either check alone cannot demonstrate playback.

## Profile

| Stage | Supported combinations |
| --- | --- |
| Inventory | Preserve ID and name. Use an integer document schema matching the member's `ruleSchema`. A changed document needs a higher dotted decimal `version`. Batch sequence, document revision, schema and engine are separate. |
| Request | Declare 1–16 HTTP(S) origins. Base, resolved search and explicit Referer must stay in scope. No credentials or fragments. Header names are case-insensitively unique. |
| Search | HTTP GET or form POST. Browser mode requires GET and HTML. Use up to 32 parameter values including a whole `{query}`. Fixed values cannot contain braces. |
| Search and catalog | Set the format independently at each stage. Browser acquisition requires HTML. HTML uses CSS and text, ownText or attribute extraction. JSON uses json extraction with root `$`, simple dot properties, numeric indices or array wildcards. |
| Catalog | HTML supports 1–32 unique `episodeGroups`. For embedded JSON use 1–8 distinct `nextDataKeys` matching `[a-zA-Z][a-zA-Z0-9_]{0,63}`. Delimited JSON uses `roadNames` and `roadEpisodes` and excludes embedded keys. |
| Templates | Include `{value}`. Only `catalog.reference` can also use `{subject}`, with a corresponding `catalog.subject` extraction. Unknown or unmatched braces fail. |
| Media | Browser and embedded resolvers. Schema 1 forbids `catalog.roadSelector` and `mediaReferer`. A publisher supporting schema 2 can declare either or both. A schema-1-only publisher must reject these inputs. |
| Size | Maximum 64 KiB per serialized rule, 4 MiB for the bundle, 160 KiB for the manifest and 256 KiB for the signed envelope. |

Both schema generations use engine 1. Use an inclusive engine range. A schema-1 reader can skip a schema-2 member even if the engine matches. Test both a clean installation and an upgrade with the prior inventory. Keep the last working document available to older installations. Never infer that editing a revision preserves behavior derived from the exact bytes of an old document.

Current readers also have features outside this distribution profile. Older readers with the same engine number can reject the entire compatible update on an unknown field. Keep these out until a discriminating compatibility boundary has been verified.

| Field | Additional behavior requiring compatibility coverage |
| --- | --- |
| `search.minIntervalMs` | Search pacing and cancellation between aliases |
| `catalog.roadLabels` | Alignment of HTML labels with independent episode lists |
| `mediaHeaders` | Separate page and media requests, including header scope |
| `resolver=json` with `jsonMedia` | Origin and permission checks before using a media URL |

For a correction use a higher batch sequence, pass the previous manifest to the builder and increment every changed document's revision. Preserve prior immutable artifacts. An explicit retirement is different from skipping an incompatible member. Verify the new batch, local edits, disabled and deleted entries, and retry after an interrupted update before publishing.
