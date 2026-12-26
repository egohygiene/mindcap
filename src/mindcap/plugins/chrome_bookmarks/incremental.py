"""Private, rebuildable Chrome comparisons over explicit captured-source bundles."""

from __future__ import annotations

import json
import math
import re
import stat
from dataclasses import dataclass
from io import BytesIO
from typing import Any, Final, Literal
from zipfile import ZIP_STORED, BadZipFile, ZipFile

from pydantic import AwareDatetime, Field, ValidationError

from mindcap.contracts.source_bundle import (
    MANIFEST,
    MAX_BYTES,
    MAX_MEMBERS,
    CapturedSourceBundle,
    ClosedModel,
    Digest,
    Identity,
    Producer,
    portable_member,
)
from mindcap.core.hashing import canonical_json_bytes, sha256_bytes
from mindcap.plugins.chrome_bookmarks.parser import normalize_chrome_timestamp

NORMALIZED = "capture/normalized/bookmarks.json"
NORMALIZED_SCHEMA: Final = "mindcap.chrome-bookmarks.normalized/v0.1"
Basis = Literal[
    "provider-guid", "provider-node", "fallback-created", "fallback-content"
]
Reason = Literal[
    "added",
    "removed",
    "moved",
    "title_changed",
    "folder_renamed",
    "url_changed",
    "reordered",
    "metadata_changed",
    "unchanged",
    "ambiguous",
]


class ProfileCoverage(ClosedModel):
    identity: Digest
    channel: Identity
    status: Literal["complete", "partial"]


class SnapshotBinding(ClosedModel):
    bundle_sha256: Digest
    normalized_sha256: Digest
    content_sha256: Digest
    identity_sha256: Digest
    source_id: Identity
    normalized_schema: Literal["mindcap.chrome-bookmarks.normalized/v0.1"]
    producer: Producer
    captured_at: AwareDatetime
    status: Literal["complete", "partial"]
    profiles: tuple[ProfileCoverage, ...]


class BookmarkCursor(ClosedModel):
    schema_: Literal["mindcap.chrome-bookmarks.cursor/v1"] = Field(
        default="mindcap.chrome-bookmarks.cursor/v1", alias="schema"
    )
    source_id: Identity
    epoch: Digest
    sequence: int = Field(ge=1, le=2**63 - 1, strict=True)
    bundle_sha256: Digest
    content_sha256: Digest
    identity_sha256: Digest


class RecordEvidence(ClosedModel):
    record_type: Literal["bookmark", "folder"]
    locator: str
    sha256: Digest


class RecordChange(ClosedModel):
    identity: Digest
    identity_basis: Basis
    reasons: tuple[Reason, ...]
    before: tuple[RecordEvidence, ...]
    after: tuple[RecordEvidence, ...]


class BookmarkDelta(ClosedModel):
    schema_: Literal["mindcap.chrome-bookmarks.delta/v1"] = Field(
        default="mindcap.chrome-bookmarks.delta/v1", alias="schema"
    )
    sensitivity: Literal["private"] = "private"
    status: Literal["baseline", "reset", "complete", "partial", "ambiguous"]
    current: SnapshotBinding
    prior: SnapshotBinding | None
    cursor: BookmarkCursor | None
    diagnostics: tuple[str, ...]
    unavailable_profiles: tuple[Digest, ...]
    changes: tuple[RecordChange, ...]

    def to_bytes(self) -> bytes:
        """Canonical private artifact; contains no deletion instructions."""
        return canonical_json_bytes(self.model_dump(mode="json", by_alias=True))


@dataclass(frozen=True)
class _Record:
    basis: Basis
    content: dict[str, Any]
    evidence: RecordEvidence


@dataclass(frozen=True)
class _Snapshot:
    binding: SnapshotBinding
    previous: str | None
    records: dict[str, list[_Record]]
    diagnostics: tuple[str, ...]


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("INCREMENTAL_CORRUPT: duplicate JSON fields")
        result[key] = value
    return result


def _invalid_constant(value: str) -> None:
    raise ValueError("INCREMENTAL_CORRUPT: standard finite JSON values required")


def _finite_float(value: str) -> float:
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("INCREMENTAL_CORRUPT: finite JSON numbers required")
    return result


def _json(content: bytes) -> dict[str, Any]:
    value = json.loads(
        content,
        object_pairs_hook=_object,
        parse_constant=_invalid_constant,
        parse_float=_finite_float,
    )
    if not isinstance(value, dict):
        raise ValueError("INCREMENTAL_CORRUPT: JSON object required")
    return value


def _verified_package(content: bytes) -> tuple[CapturedSourceBundle, dict[str, bytes]]:
    """Bound and verify the existing v1 wire without extracting any paths."""
    if not isinstance(content, bytes) or len(content) > MAX_BYTES:
        raise ValueError("INCREMENTAL_BUDGET: supply a bounded source bundle")
    try:
        with ZipFile(BytesIO(content)) as archive:
            entries = archive.infolist()
            if not 1 < len(entries) <= MAX_MEMBERS:
                raise ValueError("INCREMENTAL_BUDGET: invalid package inventory")
            names = [portable_member(entry.filename) for entry in entries]
            if len(set(name.casefold() for name in names)) != len(names):
                raise ValueError("INCREMENTAL_CORRUPT: duplicate package members")
            if sum(entry.file_size for entry in entries) > MAX_BYTES:
                raise ValueError("INCREMENTAL_BUDGET: package payload limit exceeded")
            for entry in entries:
                mode = stat.S_IFMT(entry.external_attr >> 16)
                if (
                    entry.is_dir()
                    or mode not in (0, stat.S_IFREG)
                    or entry.compress_type != ZIP_STORED
                    or entry.flag_bits & 1
                ):
                    raise ValueError(
                        "INCREMENTAL_CORRUPT: ordinary stored members required"
                    )
            files = {entry.filename: archive.read(entry) for entry in entries}
        document = _json(files.pop(MANIFEST))
        if document.get("schema") != "mindcap.captured-source-bundle/v1":
            raise ValueError("INCREMENTAL_VERSION: select a supported v1 source bundle")
        manifest = CapturedSourceBundle.model_validate(document)
        if {item.path for item in manifest.artifacts} != files.keys():
            raise ValueError("INCREMENTAL_CORRUPT: package inventory differs")
        for item in manifest.artifacts:
            if (
                len(files[item.path]) != item.size_bytes
                or sha256_bytes(files[item.path]) != item.sha256
            ):
                raise ValueError("INCREMENTAL_CORRUPT: package hash or size differs")
        return manifest, files
    except (BadZipFile, KeyError, UnicodeError, ValidationError, RuntimeError):
        raise ValueError(
            "INCREMENTAL_CORRUPT: verify or recreate the selected source bundle"
        ) from None
    except (ValueError, OSError) as error:
        if str(error).startswith("INCREMENTAL_"):
            raise
        raise ValueError(
            "INCREMENTAL_CORRUPT: verify or recreate the selected source bundle"
        ) from None


def _snapshot(content: bytes, identities: dict[str, str]) -> _Snapshot:
    manifest, files = _verified_package(content)
    try:
        archive = _json(files["capture/manifest.json"])
        document = _json(files[NORMALIZED])
        if (
            manifest.source_type != "bookmark-collection"
            or archive.get("schema") != "mindcap.chrome-bookmarks.archive/v0.1"
            or archive.get("normalized_path") != "normalized/bookmarks.json"
            or document.get("schema") != NORMALIZED_SCHEMA
            or document.get("provider") != "chrome-bookmarks"
        ):
            raise ValueError(
                "INCREMENTAL_VERSION: export a supported verified bookmark capture"
            )
        if document.get("strategy") == "netscape-html":
            raise ValueError(
                "INCREMENTAL_PROFILE: HTML exports have no native profile identity"
            )
        profiles = document["profiles"]
        if not isinstance(profiles, list) or not profiles:
            raise ValueError("INCREMENTAL_PROFILE: recapture unavailable profiles")
        coverage: list[ProfileCoverage] = []
        logical_profiles: dict[str, tuple[str, str]] = {}
        for profile in profiles:
            physical = profile["profile_id"]
            logical = identities.get(physical)
            channel = profile["channel"]
            # Validate the supplied portable identity without retaining machine labels.
            item = ProfileCoverage(
                identity=sha256_bytes(canonical_json_bytes([channel, logical])),
                channel=channel,
                status="partial" if profile.get("warnings") else "complete",
            )
            if (
                not isinstance(logical, str)
                or not logical
                or len(logical) > 512
                or re.fullmatch(r"[a-zA-Z0-9:._-]{1,512}", logical) is None
                or physical in logical_profiles
                or item.identity in {entry.identity for entry in coverage}
            ):
                raise ValueError(
                    "INCREMENTAL_PROFILE: supply distinct logical profile identities"
                )
            logical_profiles[physical] = (channel, logical)
            coverage.append(item)
        if set(identities) != logical_profiles.keys():
            raise ValueError(
                "INCREMENTAL_PROFILE: map the available profiles exactly; "
                "recapture missing ones"
            )
        records: dict[str, list[_Record]] = {}
        diagnostics = set()
        count = 0
        record_fields: tuple[tuple[str, Literal["bookmark", "folder"]], ...] = (
            ("bookmark_records", "bookmark"),
            ("folder_records", "folder"),
        )
        for field, kind in record_fields:
            rows = document[field]
            if not isinstance(rows, list):
                raise ValueError("INCREMENTAL_CORRUPT: invalid normalized record list")
            count += len(rows)
            if count > 20000:
                raise ValueError("INCREMENTAL_BUDGET: normalized record limit exceeded")
            for index, record in enumerate(rows):
                channel, logical = logical_profiles[record["profile_id"]]
                if record.get("schema_version") != "mindcap.normalized-bookmark/v0.1":
                    raise ValueError(
                        "INCREMENTAL_VERSION: supported normalized record "
                        "schema required"
                    )
                if (
                    record.get("record_type") != kind
                    or record.get("browser_channel") != channel
                    or not isinstance(record.get("title"), str)
                    or not isinstance(record.get("root_kind"), str)
                    or record.get("source_root") != record["root_kind"]
                    or not isinstance(record.get("folder_path"), list)
                    or not all(isinstance(part, str) for part in record["folder_path"])
                    or type(record.get("position")) is not int
                    or record["position"] < 0
                    or (kind == "bookmark" and not isinstance(record.get("url"), str))
                    or any(
                        record.get(key) is not None and not isinstance(record[key], str)
                        for key in ("source_guid", "source_node_id")
                    )
                ):
                    raise ValueError("INCREMENTAL_CORRUPT: invalid normalized record")
                stable = {
                    key: value
                    for key, value in record.items()
                    if key
                    not in {
                        "captured_at",
                        "profile_id",
                        "profile_name",
                        "profile_directory",
                    }
                }
                stable["profile_id"] = logical
                basis: Basis
                if record.get("source_guid"):
                    basis, provider_id = "provider-guid", record["source_guid"]
                elif record.get("source_node_id"):
                    basis, provider_id = "provider-node", record["source_node_id"]
                elif record.get("date_added_status") == "parsed":
                    raw_added = record.get("date_added_raw")
                    if (
                        not isinstance(raw_added, str)
                        or normalize_chrome_timestamp(raw_added)["status"] != "parsed"
                    ):
                        raise ValueError(
                            "INCREMENTAL_CORRUPT: invalid fallback creation timestamp"
                        )
                    basis, provider_id = "fallback-created", raw_added
                else:
                    basis = "fallback-content"
                    provider_id = [
                        record["root_kind"],
                        record["folder_path"],
                        record["title"],
                        record.get("url"),
                    ]
                if basis.startswith("fallback"):
                    diagnostics.add("INCREMENTAL_FALLBACK_IDENTITY")
                identity = sha256_bytes(
                    canonical_json_bytes(
                        [manifest.source_id, channel, logical, kind, basis, provider_id]
                    )
                )
                evidence = RecordEvidence(
                    record_type=kind,
                    locator=NORMALIZED + "#/" + field + "/" + str(index),
                    sha256=sha256_bytes(canonical_json_bytes(stable)),
                )
                records.setdefault(identity, []).append(
                    _Record(basis, stable, evidence)
                )
        ordered_coverage = tuple(sorted(coverage, key=lambda item: item.identity))
        identity_sha256 = sha256_bytes(
            canonical_json_bytes(
                [[item.identity, item.channel] for item in ordered_coverage]
            )
        )
        content_sha256 = sha256_bytes(
            canonical_json_bytes(
                [
                    [identity, sorted(item.evidence.sha256 for item in group)]
                    for identity, group in sorted(records.items())
                ]
            )
        )
        partial = (
            manifest.status == "partial"
            or bool(document.get("warnings"))
            or any(item.status == "partial" for item in coverage)
        )
        binding = SnapshotBinding(
            bundle_sha256=sha256_bytes(content),
            normalized_sha256=sha256_bytes(files[NORMALIZED]),
            content_sha256=content_sha256,
            identity_sha256=identity_sha256,
            source_id=manifest.source_id,
            normalized_schema=NORMALIZED_SCHEMA,
            producer=manifest.producer,
            captured_at=manifest.captured_at,
            status="partial" if partial else "complete",
            profiles=ordered_coverage,
        )
        return _Snapshot(
            binding,
            manifest.previous_bundle_sha256,
            records,
            tuple(sorted(diagnostics)),
        )
    except (KeyError, TypeError, ValidationError, UnicodeError, RecursionError):
        raise ValueError(
            "INCREMENTAL_CORRUPT: verify normalized records and profile mappings"
        ) from None


def _cursor(
    current: SnapshotBinding,
    prior: BookmarkCursor | None = None,
    epoch: str | None = None,
) -> BookmarkCursor:
    return BookmarkCursor(
        source_id=current.source_id,
        epoch=prior.epoch if prior else (epoch or current.bundle_sha256),
        sequence=prior.sequence + 1 if prior else (2 if epoch else 1),
        bundle_sha256=current.bundle_sha256,
        content_sha256=current.content_sha256,
        identity_sha256=current.identity_sha256,
    )


def _changes(before: _Snapshot | None, after: _Snapshot) -> tuple[RecordChange, ...]:
    changes = []
    prior_records = before.records if before else {}
    for identity in sorted(prior_records.keys() | after.records.keys()):
        old = prior_records.get(identity, [])
        new = after.records.get(identity, [])
        if before is None and len(new) <= 1:
            continue
        exemplar = (new or old)[0]
        reasons: list[Reason] = []
        if len(old) > 1 or len(new) > 1:
            reasons.append("ambiguous")
        elif not old:
            reasons.append("added")
        elif not new:
            reasons.append("removed")
        else:
            left, right = old[0].content, new[0].content
            if left["title"] != right["title"]:
                reasons.append(
                    "folder_renamed"
                    if exemplar.evidence.record_type == "folder"
                    else "title_changed"
                )
            if left.get("url") != right.get("url"):
                reasons.append("url_changed")
            if (left["root_kind"], left["folder_path"]) != (
                right["root_kind"],
                right["folder_path"],
            ):
                reasons.append("moved")
            if left["position"] != right["position"]:
                reasons.append("reordered")
            fields = {
                "title",
                "url",
                "root_kind",
                "source_root",
                "folder_path",
                "position",
            }
            if {key: value for key, value in left.items() if key not in fields} != {
                key: value for key, value in right.items() if key not in fields
            }:
                reasons.append("metadata_changed")
            if not reasons:
                reasons.append("unchanged")
        changes.append(
            RecordChange(
                identity=identity,
                identity_basis=exemplar.basis,
                reasons=tuple(reasons),
                before=tuple(item.evidence for item in old),
                after=tuple(item.evidence for item in new),
            )
        )
    return tuple(changes)


def compare_bookmark_bundles(
    current: bytes,
    *,
    profile_identities: dict[str, str],
    prior: bytes | None = None,
    prior_profile_identities: dict[str, str] | None = None,
    cursor: BookmarkCursor | None = None,
    reset: bool = False,
) -> BookmarkDelta:
    """Compare selected v1 exports locally; never open a browser or write state.

    Persist the returned private delta/cursor explicitly. A partial or ambiguous
    result retains the supplied cursor and cannot establish a new baseline.
    """
    after = _snapshot(current, profile_identities)
    if reset and (prior is not None or cursor is not None):
        raise ValueError("INCREMENTAL_RESET: rebaseline with only the current bundle")
    if (
        prior is None
        and not reset
        and (cursor is not None or after.previous is not None)
    ):
        raise ValueError(
            "INCREMENTAL_PRIOR_MISSING: supply the selected prior bundle "
            "or reset explicitly"
        )
    before = (
        _snapshot(
            prior,
            profile_identities
            if prior_profile_identities is None
            else prior_profile_identities,
        )
        if prior is not None
        else None
    )
    diagnostics = set(after.diagnostics)
    unavailable_profiles: tuple[str, ...] = ()
    if before:
        diagnostics.update(before.diagnostics)
        if after.binding.source_id != before.binding.source_id:
            raise ValueError(
                "INCREMENTAL_SOURCE: select the same logical source or reset"
            )
        if (
            after.previous is not None
            and after.previous != before.binding.bundle_sha256
        ):
            raise ValueError(
                "INCREMENTAL_LINEAGE: select the declared prior bundle or reset"
            )
        if after.binding.captured_at < before.binding.captured_at:
            raise ValueError(
                "INCREMENTAL_ORDER: select a later capture or reset explicitly"
            )
        if cursor and (
            cursor.source_id != before.binding.source_id
            or cursor.bundle_sha256 != before.binding.bundle_sha256
            or cursor.content_sha256 != before.binding.content_sha256
            or cursor.identity_sha256 != before.binding.identity_sha256
        ):
            raise ValueError(
                "INCREMENTAL_CURSOR: select the cursor's exact prior bundle "
                "or reset explicitly"
            )
        if after.binding.identity_sha256 != before.binding.identity_sha256:
            diagnostics.add("INCREMENTAL_PROFILE_COVERAGE_CHANGED")
            unavailable_profiles = tuple(
                sorted(
                    {item.identity for item in before.binding.profiles}
                    - {item.identity for item in after.binding.profiles}
                )
            )
            if unavailable_profiles:
                diagnostics.add("INCREMENTAL_PROFILE_UNAVAILABLE")
    status: Literal["baseline", "reset", "complete", "partial", "ambiguous"]
    partial = (
        after.binding.status == "partial"
        or (before is not None and before.binding.status == "partial")
        or "INCREMENTAL_PROFILE_COVERAGE_CHANGED" in diagnostics
    )
    changes = _changes(before, after) if not partial else ()
    ambiguous = any(len(group) > 1 for group in after.records.values()) or (
        before is not None and any(len(group) > 1 for group in before.records.values())
    )
    if partial:
        status = "partial"
        diagnostics.add("INCREMENTAL_PARTIAL_RECAPTURE_OR_RESET")
    elif ambiguous:
        status = "ambiguous"
        diagnostics.add("INCREMENTAL_IDENTITY_COLLISION")
    elif reset:
        status = "reset"
        diagnostics.add("INCREMENTAL_REBASELINED")
    elif before is None:
        status = "baseline"
        diagnostics.add("INCREMENTAL_BASELINE")
    else:
        status = "complete"
    next_cursor = cursor
    if not partial and not ambiguous and cursor and cursor.sequence >= 2**63 - 1:
        raise ValueError("INCREMENTAL_CURSOR: sequence exhausted; reset explicitly")
    if not partial and not ambiguous:
        next_cursor = _cursor(
            after.binding, cursor, before.binding.bundle_sha256 if before else None
        )
    return BookmarkDelta(
        status=status,
        current=after.binding,
        prior=before.binding if before else None,
        cursor=next_cursor,
        diagnostics=tuple(sorted(diagnostics)),
        unavailable_profiles=unavailable_profiles,
        changes=changes,
    )
