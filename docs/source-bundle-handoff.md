# Proposed captured-source handoff checkpoint

Refs #35; consumer egohygiene/mindgarden#11 and #48. This is a bounded draft
contract/producer proof, not full incremental capture or accepted integration.

`mindcap.contracts.source_bundle` defines `CapturedSourceBundle`, `HandoffUnit`,
`Producer`, `build_source_bundle`, and its generated JSON Schema in
`schemas/captured-source-bundle.v1.schema.json`. This provider-neutral ZIP owns
explicit source identity, captured-at time, producer version/commit, private
sensitivity, complete/partial status, prior-package digest, fixed diagnostic
codes, exact payload inventory and normalized unit/evidence declarations.

`CAPTURED-SOURCE.json` inventories every other member by relative path, role,
size and SHA-256. It has no recursive self-hash; downstream capture computes the
immutable whole-package digest. Raw and normalized payloads remain distinct.
Unit identities are scoped by the logical source ID; identical content and IDs
can be reused across captures while new observations retain their own package.
Unknown/ambiguous identities are never resolved by title or URL similarity.

The initial capabilities explicitly declare delta, remote fetching and knowledge
review unavailable. A prior digest records lineage, not proof that the prior
package exists or that a complete delta has been computed. Removed source records
never request deletion of knowledge. Incomplete capture remains partial. The
schema and hashes validate shape/integrity, not producer authenticity or truth.

The generic builder accepts captured byte mappings and typed declarations. It
does not know browser fields, fetch URLs, discover plugins, write canonical
knowledge, choose garden scope, or invoke a model. Consumer adapters validate
each supported evidence locator before application. Paths, duplicate identities,
case/Unicode ambiguity, counts and bytes are bounded before packaging.

## Existing bookmark producer

`mindcap.plugins.chrome_bookmarks.handoff.bookmark_source_bundle` exports an
explicit existing verified capture without changing it. Provider-specific record
mapping remains inside the plugin. Every original file is retained under
`capture/`; a separate normalized record projection removes capture time and
machine profile labels and uses caller-supplied logical profile identities.
Native IDs remain observed; missing IDs are explicitly snapshot-local.
URLs and bookmarklets are untrusted source strings, never acquisition requests.

```python
from mindcap.plugins.chrome_bookmarks.handoff import bookmark_source_bundle

payload = bookmark_source_bundle(
    captured_directory,
    source_id="my-explicit-browser-source",
    producer_revision=reviewed_mindcap_commit,
    profile_identities=explicit_logical_profile_map,
)
```

The operator supplies the logical profile map; physical directory names or path
hashes cannot silently become portable identity. Keep the returned private ZIP
outside public repositories. There is no automatic capture/export/upload step.

## Verification and remaining work

The synthetic suite covers exact raw bytes, deterministic packages, required
profile mappings, an actual multi-profile fixture through the existing capture
plugin, unsafe paths, duplicate/dangling declarations, partial status, explicit
unsupported capabilities and symlink refusal with acquisition sockets blocked.
No real browser profile, archive or credential is accessed.

The first full local run passed 620 tests; two existing loopback endpoint tests
were blocked by the execution sandbox. A socket-enabled full rerun is recorded
in the PR. Ruff passes repository-wide. No GitHub workflow is manually launched.

The Chrome plugin now has a separate [private incremental comparison API](chrome-bookmarks-incremental.md)
for selected verified exports, identity/delta evidence and cursor/reset handling.
It does not change this v1 wire's advertised capabilities. Full #35 still owns
cross-platform recurrence, neutral delta adoption and actual consumer acceptance.
The new schema is proposed until reviewed. Mindgarden must pin this draft's exact
source/schema and prove its own adapter without importing Mindcap internals.

See the [offline Apify comparison](apify-evaluation.md) for differences between a saved page and a dataset export.

## GitHub work history

[Mindcap #33](https://github.com/egohygiene/mindcap/issues/33) supplies one
selected GitHub.com repository per capture. Use a reviewed Mindcap checkout
and a private directory outside version control. The public mode sends no
GitHub credentials. Run the first capture, verify the returned directory, and
use it as the parent of the next capture.

```bash
umask 077
root="$(mktemp -d)"
producer="$(git rev-parse HEAD)"
mindcap capture github egohygiene/mindcap --github-pages 5 \
  --producer-revision "$producer" --output "$root" --json
# Set parent to the path printed by the first command.
mindcap verify "$parent"
mindcap capture github egohygiene/mindcap --github-pages 5 \
  --producer-revision "$producer" --previous-bundle "$parent" --output "$root" --json
```

The plugin saves `github/<archive-sha256>/source.zip` plus a small dispatch
receipt. Verification checks the directory name, receipt and complete bytes
against a rebuild from the retained pages. A digest checks integrity. Trust
in the selected producer and the supplied commit still comes from the
operator. Keep the root and the full chain for replay. A partial capture
returns exit code 2 with a verified archive. A missing repository identity
or default branch head stops capture before a bundle can be issued.

Use `--github-private` only with explicit authority for a private repository
and an externally provided `MINDCAP_GITHUB_TOKEN` scoped to read its
metadata, contents, issues and pull requests. Never paste credentials into
the command. The access mode must match the returned visibility. The
strategy refuses redirects, keeps the host fixed, and never follows a
response URL. Repository selectors can appear in shell history and process
listings. Use the Python API on a private host when that would disclose
a name. All bundles are private, including captures of public work.

### What the reader receives

The existing [v1 contract](../schemas/captured-source-bundle.v1.schema.json)
carries `source_type=github` and `source_id=github-<numeric repository ID>`.
Each normalized JSON unit declares `profile=github-work-history/v1`,
`repository`, `kind`, `id` and `url`. The unit identity is `<kind>:<id>`,
the member is `normalized/<kind>-<id>.json`, and its locator is `artifact`.
The manifest supplies producer revision, capture time, parent ZIP digest,
coverage, warnings, file digests and the original member for each unit.
The `raw/` members preserve the allowlisted fields of each page separately.
Original HTTP responses, credentials, titles, messages, bodies, email
addresses, patches, comments and attachments are excluded. Identifiers,
repository names, branch names, tags and references can still be sensitive.

| Kind | Stable identity within the repository | Observed fields |
| --- | --- | --- |
| repository | Source ID | Current name, visibility, default branch, head SHA and coverage |
| commit | Full SHA | Committer time, GitHub author ID when available and local issue references |
| issue or pull-request | ID from the issues API | Number, author ID, updated time, open/closed/merged state and PR references |
| release | Release ID | Tag, publication time and author ID |
| tag | First 32 hexadecimal digits of the tag name's SHA-256 | Tag name and observed target SHA |

The reference list takes up to 32 distinct bare local numbers from the
commit message or PR body. These are mentions. They do not prove a
relationship, closure, capability or expertise. Interpretation belongs to
the downstream review process.

### Bounded refresh and recovery

- Select one to five pages of 50 items per surface. The default is one.
  The selection member records the bound and issue cursor. Commit history
  starts at a pinned default branch head. Issues include PRs in all states.
  Releases and tags are observed again on each pass.
- With a verified parent, GitHub compares changed heads and skips unchanged
  commit history. An issue refresh overlaps the last complete update by one
  second to preserve ties. Reuse identities and normalized hashes on replay.
  Individual packages are observations. The v1 generic delta capability
  remains disabled.
- A transfer or rename requires selecting the new name with the same
  numeric ID. A changed visibility or ID requires a fresh reviewed root.
  Edits and moved tags keep their identities. A divergent history starts
  a bounded observation at the new head and reports the gap.
- Page limits, duplicate identities, invalid rows, access failures, rate
  limits and incomplete comparisons leave coverage partial. A rate limit
  stops subsequent requests. Earlier gaps remain visible in descendants.
  To re-establish coverage, start a fresh capture with a sufficient bound.
  Missing objects never issue tombstones or erase an earlier observation.
  GitHub list pages can change during a read. Completeness is limited to
  the observed profile, with no atomic snapshot or deleted-branch history.

The [offline fixture generator](../tests/github_history_fixture.py) writes
three synthetic packages to a new empty directory when given that path and
a producer commit. Run `pytest tests/test_github_history.py` without network
access. A public two-pass rehearsal on egohygiene/mindcap observed 82 commits,
25 PRs and 24 issues. Both archives verified, and the second added no new
or changed units. Releases, tags and private access were exercised with
fictional responses. A real private canary, wider inventory selection and
time-window controls remain open in #33.
