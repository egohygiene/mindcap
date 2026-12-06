# Private incremental bookmark evidence

Refs #35; Roadmap-Step: MIC-Q05. The complete captured-source ZIP remains the
canonical evidence. This Chrome plugin API derives a separate, versioned private
index from explicitly selected exports. It reuses the existing
[CapturedSourceBundle v1](source-bundle-handoff.md) without changing its schema,
capabilities, normalized units, or original captured bytes.

`mindcap.plugins.chrome_bookmarks.incremental.compare_bookmark_bundles` accepts
current and optional prior ZIP bytes, explicit logical profile mappings, and an
optional `BookmarkCursor`. It verifies bounded ZIP inventories, portable paths,
member hashes/sizes and the supported handoff/normalized schemas in memory.
It does not extract ZIP members, discover a browser profile, follow URLs, write
state, schedule capture, or upload anything.

```python
from mindcap.plugins.chrome_bookmarks.handoff import bookmark_source_bundle
from mindcap.plugins.chrome_bookmarks.incremental import compare_bookmark_bundles

# Capture on the explicitly authorized local runner using the existing capture
# operation. Export that saved, verified capture without changing it.
current = bookmark_source_bundle(
    captured_directory,
    source_id=explicit_logical_source_id,
    producer_revision=reviewed_mindcap_commit,
    profile_identities=explicit_logical_profile_map,
)
delta = compare_bookmark_bundles(
    current,
    profile_identities=explicit_logical_profile_map,
    prior=explicitly_selected_prior_zip_bytes,
    prior_profile_identities=prior_logical_profile_map,
    cursor=prior_cursor,
)
# Persist delta.to_bytes() and delta.cursor explicitly outside public repositories.
# BookmarkCursor.model_validate_json(...) reads a saved cursor.
```

The comparison reads the preserved original capture document, whose profile IDs
remain capture identifiers. Pass the same physical-to-logical profile map used
for export. The separate normalized unit projections already contain logical
profile IDs; they are not the comparison input.

A first complete comparison without a prior produces `baseline`, sequence 1.
A selected prior without a cursor establishes an explicit two-observation lineage,
sequence 2; it does not claim older history. Subsequent comparisons validate the
cursor's exact prior package, stable content, source and profile identities before
advancing its sequence. The epoch is the baseline package digest. All cursor
fields are portable; there are no machine paths or hidden latest-state files.

Use `reset=True` with only the current ZIP and its profile map to establish an
explicit new epoch. This returns `reset` rather than inventing removals from a
missing or incompatible baseline. A missing declared prior, wrong cursor,
different source, reverse capture order or incompatible schema produces a fixed,
actionable `INCREMENTAL_*` error. To recover, select the matching verified inputs,
recapture unavailable profiles, or explicitly rebaseline. Corrupt inputs must be
recreated or verified; reset never bypasses integrity checks.

## Identity and change semantics

Identity is scoped by logical source, Chrome channel, explicit logical profile
and record type. Chrome GUIDs take precedence over Chrome node IDs; the basis is
recorded. If neither exists, the index uses the observed parsed creation timestamp
as an explicitly labeled fallback. Without that timestamp it hashes exact root,
folder path, title and URL evidence. It never uses similarity matching.

Fallback identity is weaker than provider identity. Content-based fallback edits
can appear as a removal plus addition; matching a fallback is not a claim of
provider-issued continuity. Every fallback emits a fixed diagnostic. Colliding
provider/fallback identities produce `ambiguous` evidence with all original
locators and hashes; no record is arbitrarily selected and no cursor advances.
The existing v1 exporter can also refuse duplicate native IDs before packaging;
that refusal retains the original capture for inspection.

The index covers bookmarks and folders, distinguishing additions, removals,
bookmark title changes, folder renames, URL changes, root/folder moves, position
changes, metadata changes and unchanged records. An ancestor rename changes a
descendant's observed folder path and therefore also appears as a move. Changes
contain opaque identities, normalized content hashes and JSON evidence locators.
Titles, URLs, physical profile labels and personal paths are not copied into the
delta or ordinary diagnostics. They remain in the private canonical snapshots.

Each record evidence hash covers the stable record projection: capture time and
physical profile labels are removed, and the supplied logical profile is
substituted. The original normalized member bytes have a separate exact digest.

Each binding records the exact whole ZIP digest, original normalized-document
digest, stable content digest, normalized schema, producer version/revision,
capture timestamp, channel/profile coverage and completeness. Stable content
excludes capture time and machine profile labels, so repeated unchanged sources
produce deterministic no-change evidence even when capture timestamps and machine
paths differ. A supplied prior-package declaration must match the selected prior.

Partial input, profile warnings, or changed profile coverage yields `partial`
with no record changes and no cursor advancement. Missing profiles have explicit
opaque identifiers in `unavailable_profiles`; their disappearance cannot become
a removal. A partial/ambiguous first observation cannot establish a baseline.
Recapture and compare against the last complete cursor, or explicitly reset once
the new scope is complete. Capture failures that produce no bundle remain capture
failures, not empty complete snapshots.

A removal is historical disappearance evidence. The artifact has no deletion,
garden routing, browser mutation, deduplication, or publication operation.
Deltas and cursors are sensitive by default. Keep them private even though the
index avoids copying source strings.

## Qualification and remaining boundaries

The synthetic suite exercises the actual capture normalizer, archive writer and
verifier, and existing v1 exporter with sockets blocked. It covers portable
no-change comparison, distinct edits and folders, stable GUID precedence,
fallback collisions, partial/missing profiles, exact digest bindings,
cursor continuity, explicit reset, schema incompatibility and corrupt inputs.
No real Chrome profile, credential, bookmark or network service is needed.

Existing capture/CLI behavior is unchanged. Local repeat capture uses the same
capture operation, followed by explicit export and comparison. Native macOS,
Windows and Linux profile recurrence and an actual downstream consumer remain
separate acceptance evidence; this change alone does not establish them.

The v1 provider-neutral handoff still advertises `delta: false`. This derived
Chrome delta is a separately versioned plugin artifact; it is not silently placed
in the v1 ZIP or advertised as an accepted Mindgarden capability. Downstream delta
discovery/adoption requires an explicit contract revision and consumer acceptance.
Mindgarden should keep consuming the existing pinned normalized-source adapter
boundary. Full #35 completion must account for those remaining acceptance gates.
