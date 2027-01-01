# Optional private conversation handoff

[Mindcap #31](https://github.com/egohygiene/mindcap/issues/31) ·
[Paired pilot #32](../experiments/continuation/README.md) ·
[State schema](../schemas/continuation-state.v1-draft.schema.json) ·
[Authored example](../tests/fixtures/continuation/state.json)

This draft adds a handoff to a **new working copy** of one v3.2.3 archive.
The active archive contract remains unchanged. Original ZIPs stay intact.
An operator supplies the continuation state. Mindcap never infers goals,
runs transcript instructions, routes a repository or approves knowledge.

## Prepare and verify locally

Use a private folder outside version control. Start with a single-unit ZIP
in the full-source or summary-journey profile. Prepare a reviewed JSON
document following the example. Use the real archive identity, revision,
UTC snapshot time and exact SHA-256 of each cited member's uncompressed
bytes. Use paths relative to the unit, without its optional root folder.

```sh
umask 077
mindcap continuation build draft.zip --state reviewed.json --output handoff.zip
mindcap continuation verify handoff.zip
mindcap continuation verify handoff.zip --sha256 "$expected_zip_sha256"
```

The first command returns a JSON receipt with the final ZIP digest, size,
mode, inventory coverage and fact count. Save it separately. For the last
command use an independently retained digest. Internal checks establish
consistency. Someone able to replace the package could also replace all
internal checksums. Only a complete, reopened file is linked into place.
The destination must be new and on a filesystem supporting hard links.

### Start a new chat

Review the rendered text for disclosure before sharing anything. For a
standalone handoff, supply only `bootstrap-compact.md` to an approved
recipient. An example first message follows.

> Use this capsule as the only background for our work. Summarize the
> current goal and the last verified step. Flag unresolved decisions or
> expired permissions and propose the smallest useful next step.

For a verified package, start with `CHAT-SUMMARY.md` and then
`bootstrap-full.md`. Open individual cited members as needed. Only the
full view lists private evidence locators. Both views carry the same
snapshot, status labels and hash. Neither grants permission to act.

## Candidate contract

- `mindcap.continuation-state/v1-draft` carries purpose, scope, identity,
  revision, an offset-aware `as_of` and 1–64 authored entries in source
  order. The [schema](../schemas/continuation-state.v1-draft.schema.json)
  defines the structural vocabulary. Runtime checks enforce the following
  relationships and file bindings.
- Give each entry a distinct `id` and one stable `key` per decision or
  subject. Keep each key in one kind. Record goals, success conditions,
  constraints, exclusions, decisions with rationale, current and completed
  work, questions, risks, artifacts and suggested next actions separately.
  Link each entry to an exact member and hash. An optional `turn` must
  resolve once in `CONVERSATION.json`. Every entry needs a short summary
  that makes sense without its source. Include outcomes for completed
  checks. Do not claim that a historical check is still current.
- Only a confirmed entry can `supersede` earlier entries of the same key
  using the `supersedes` array. Replacement is permanent in the snapshot.
  Expiry is inclusive and never revives a retired entry. Conflicting
  active values, explicit conflicts and withheld evidence prevent a silent
  choice. Proposed, uncertain and open entries stay distinct. Check time,
  current authority and external state again when resuming.
- The state and both views remain private. Mark excluded entries
  `withheld`, use a neutral key and ID, set `value` to null and omit
  rationale. The views omit the private locator for such an entry. The
  private state retains evidence pointers. The original transcript,
  attachments, other references and authored summaries can still identify
  people. There is no automatic secret detection or general anonymization.
  Remove sensitive text before authoring and review each delivery.
- `capabilities.mindcap_bootstrap` declares profile
  `mindcap.bootstrap/v1-draft`, private sensitivity and exact hashes for
  `continuation-state.json`, `bootstrap-full.md`, `bootstrap-compact.md`
  and a short `CONTINUATION.md` compatibility pointer. The existing
  `summary_paths.continuation` names the pointer. Each source code in
  the views is the first 16 hex digits of the canonical locator digest.
  Full SHA-256 values in the state and inventory bind the evidence.
  Both projections place supplied content inside indented data blocks.
  Prose accuracy and self-sufficiency still require human review.
- The first pass checks the exact inventory, cited bytes, turn IDs and
  every regenerated projection. The builder records that check in
  `VALIDATION.json`, retaining the upstream overall status. It rebuilds
  `MANIFEST.sha256` over all other final members and verifies again.
  A missing asset, edited projection or pre-existing handoff stops the
  build. The verifier reads at most 100 MiB of ZIP bytes, 100 MiB expanded,
  64 MiB per member, 4,096 members and 512 KiB of authored state.
  Collections, multipart and encrypted ZIPs are outside this draft.

## Compatibility and release

The read-only check identifies the minimal v1.2.x layout, v2.0.0–2.0.2
and v3.2.2–3.2.3 packages without this capability as `knowledge-only`.
An older standalone continuation remains historical evidence. Inventory
checks apply where present in legacy packages and are mandatory for newer
envelopes. This checks the handoff boundary, not full producer conformance.

[Mindgarden #15](https://github.com/egohygiene/mindgarden/issues/15)
preserves earlier messages and attachment identities and treats
`CONTINUATION.md` as summary-derived evidence without assigning a speaker.
The [offline cross-repository check](../experiments/continuation/check_mindgarden.py)
uses the consumer's own authored fixtures. It preserved the four legacy
units and all five full-source and two journey units. Each opt-in profile
added only the unreviewed compatibility pointer. The complete new state
and Markdown views remain in the archive. Direct normalization of the new
files would require separate consumer approval.

The [pilot](../experiments/continuation/README.md) calls for revision of
the retained representation. Keep the two views optional. Before choosing
a final semantic version, incorporate the authorized legacy pilot under
[Mindgarden #20](https://github.com/egohygiene/mindgarden/issues/20) and
[its remaining acceptance](https://github.com/egohygiene/mindgarden/issues/213).
An additive capability could qualify for a minor release only after proving
existing reader compatibility. A required or incompatible change would need
a major version. Neither the global specification nor published versions
are changed by this draft.
