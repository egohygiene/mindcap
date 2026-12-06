"""Synthetic private captures only; comparison must work with sockets blocked."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from io import BytesIO
from unittest.mock import patch
from zipfile import ZIP_STORED, ZipFile

import pytest

from mindcap.contracts.source_bundle import (
    MANIFEST,
    CapturedSourceBundle,
    build_source_bundle,
)
from mindcap.core.hashing import canonical_json_bytes, sha256_bytes
from mindcap.core.models import CaptureEnvelope, CaptureRequest, RawResponseUnit
from mindcap.plugins.chrome_bookmarks.handoff import bookmark_source_bundle
from mindcap.plugins.chrome_bookmarks.incremental import (
    BookmarkCursor,
    compare_bookmark_bundles,
)
from mindcap.plugins.chrome_bookmarks.plugin import ChromeBookmarksPlugin

CAPTURED_AT = datetime(2026, 11, 4, tzinfo=UTC)
REVISION = "a" * 40
PRIVATE_TITLE = "Synthetic private title must stay inside captured evidence"
PRIVATE_URL = "javascript:alert('synthetic-private')"


@pytest.fixture(autouse=True)
def no_network():
    with patch("socket.socket", side_effect=AssertionError("Network attempted")):
        yield


def bookmark(identifier, title=PRIVATE_TITLE, url=PRIVATE_URL, **overrides):
    return {
        "id": identifier,
        "guid": "guid-" + identifier if identifier else None,
        "type": "url",
        "name": title,
        "url": url,
        "date_added": "13370000000000000",
        **overrides,
    }


def folder(identifier, title, children):
    return {
        "id": identifier,
        "guid": "guid-" + identifier,
        "type": "folder",
        "name": title,
        "date_added": "13370000000000000",
        "children": children,
    }


def package(
    tmp_path,
    nodes,
    *,
    day=0,
    warnings=(),
    profiles=1,
    source_id="synthetic-browser",
    previous=None,
):
    """Run actual normalization, archive verification and the existing exporter."""
    plugin = ChromeBookmarksPlugin()
    units = []
    metadata = []
    identities = {}
    for index in range(profiles):
        physical = "synthetic-physical-" + str(index)
        unit_id = "response-" + str(index)
        profile_dir = tmp_path / "synthetic-profile" / str(index)
        metadata.append(
            {
                "channel": "stable",
                "user_data_dir": str(profile_dir.parent),
                "profile_dir": str(profile_dir),
                "profile_directory_name": "Synthetic " + str(index),
                "profile_id": physical,
                "profile_name": "Synthetic display label",
                "bookmarks_path": str(profile_dir / "Bookmarks"),
                "selected_unit_id": unit_id,
                "selected_source": "primary",
                "warnings": list(warnings),
            }
        )
        identities[physical] = "logical-profile-" + str(index)
        raw = canonical_json_bytes(
            {
                "version": 1,
                "roots": {"bookmark_bar": {"children": nodes}},
            }
        )
        units.append(
            RawResponseUnit(
                unit_id=unit_id,
                sequence=index,
                media_type="application/json",
                body=raw,
            )
        )
    envelope = CaptureEnvelope(
        provider="chrome-bookmarks",
        source_type="bookmark-collection",
        canonical_identifier="local",
        canonical_url=None,
        captured_at=CAPTURED_AT + timedelta(days=day),
        strategy="filesystem",
        response_units=units,
        safe_metadata={"profiles": metadata},
        warnings=list(warnings),
    )
    request = CaptureRequest(
        source_type="chrome-bookmarks",
        source="",
        provider="chrome-bookmarks",
        canonical_identifier="local",
        canonical_url=None,
        strategy="filesystem",
        artifact_root=tmp_path,
    )
    document = plugin.normalize(envelope, "local")
    stored = plugin.storage().persist(
        request, envelope, document, plugin.render(document)
    )
    content = bookmark_source_bundle(
        stored.path,
        source_id=source_id,
        producer_revision=REVISION,
        profile_identities=identities,
        previous_bundle_sha256=previous,
    )
    return content, identities


def unpack(content):
    with ZipFile(BytesIO(content)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def rewrite(content, name, value, *, seal=False):
    files = unpack(content)
    files[name] = value
    if seal:
        manifest = CapturedSourceBundle.model_validate_json(files.pop(MANIFEST))
        return build_source_bundle(
            source_id=manifest.source_id,
            source_type=manifest.source_type,
            producer=manifest.producer,
            captured_at=manifest.captured_at,
            status=manifest.status,
            files=files,
            normalized_members={
                item.path for item in manifest.artifacts if item.role == "normalized"
            },
            units=manifest.units,
            warnings=manifest.warnings,
        )
    output = BytesIO()
    with ZipFile(output, "w", compression=ZIP_STORED) as archive:
        for member, body in files.items():
            archive.writestr(member, body)
    return output.getvalue()


def test_no_change_is_deterministic_and_cursor_is_portable(tmp_path, capsys):
    prior, identities = package(tmp_path / "prior", [bookmark("1")])
    current, current_ids = package(
        tmp_path / "different-machine-root", [bookmark("1")], day=1
    )
    baseline = compare_bookmark_bundles(prior, profile_identities=identities)
    cursor = BookmarkCursor.model_validate_json(
        baseline.cursor.model_dump_json(by_alias=True)
    )
    arguments = {
        "profile_identities": current_ids,
        "prior": prior,
        "prior_profile_identities": identities,
        "cursor": cursor,
    }
    delta = compare_bookmark_bundles(current, **arguments)
    assert delta.to_bytes() == compare_bookmark_bundles(current, **arguments).to_bytes()
    assert delta.status == "complete"
    assert [change.reasons for change in delta.changes] == [("unchanged",)]
    assert delta.current.bundle_sha256 == sha256_bytes(current)
    assert delta.prior.bundle_sha256 == sha256_bytes(prior)
    assert delta.current.content_sha256 == delta.prior.content_sha256
    assert delta.current.normalized_sha256 != delta.prior.normalized_sha256
    assert delta.current.producer.revision == REVISION
    assert delta.cursor.sequence == 2 and delta.cursor.epoch == sha256_bytes(prior)
    assert delta.cursor.bundle_sha256 == sha256_bytes(current)
    assert delta.sensitivity == "private"
    assert PRIVATE_TITLE.encode() not in delta.to_bytes()
    assert PRIVATE_URL.encode() not in delta.to_bytes()
    assert str(tmp_path).encode() not in delta.to_bytes()
    assert capsys.readouterr() == ("", "")


def test_all_changes_and_folder_evidence_remain_distinct(tmp_path):
    old = [
        folder(
            "10",
            "Old folder",
            [
                bookmark("1", "Old title"),
                bookmark("2", url="chrome://version"),
                bookmark("3"),
                bookmark("4"),
            ],
        ),
        folder("20", "Destination", []),
        bookmark("5"),
    ]
    new = [
        folder(
            "10",
            "Renamed folder",
            [
                bookmark("1", "New title"),
                bookmark("2", url="data:text/plain,synthetic"),
            ],
        ),
        folder("20", "Destination", [bookmark("3")]),
        bookmark("5"),
        bookmark("6", url="file:///synthetic/source"),
    ]
    prior, identities = package(tmp_path / "prior", old)
    current, _ = package(tmp_path / "current", new, day=1)
    delta = compare_bookmark_bundles(
        current, profile_identities=identities, prior=prior
    )
    reasons = [reason for change in delta.changes for reason in change.reasons]
    for reason in (
        "added",
        "removed",
        "moved",
        "title_changed",
        "folder_renamed",
        "url_changed",
        "unchanged",
    ):
        assert reason in reasons
    assert delta.status == "complete"
    assert all(change.identity_basis == "provider-guid" for change in delta.changes)
    assert any(
        change.before and change.before[0].record_type == "folder"
        for change in delta.changes
    )
    removed = next(change for change in delta.changes if change.reasons == ("removed",))
    assert removed.before and not removed.after
    assert "delete" not in json.loads(delta.to_bytes())


def test_guid_identity_survives_provider_node_id_change(tmp_path):
    prior, identities = package(tmp_path / "prior", [bookmark("1")])
    current, _ = package(
        tmp_path / "current",
        [bookmark("different-node", guid="guid-1")],
        day=1,
    )
    delta = compare_bookmark_bundles(
        current, profile_identities=identities, prior=prior
    )
    assert len(delta.changes) == 1
    assert delta.changes[0].identity_basis == "provider-guid"
    assert delta.changes[0].reasons == ("metadata_changed",)


@pytest.mark.parametrize("date", ["13370000000000000", "0"])
def test_fallback_collisions_are_explicit_and_never_advance_cursor(tmp_path, date):
    node = bookmark(None, date_added=date)
    content, identities = package(tmp_path, [node, node])
    baseline = compare_bookmark_bundles(content, profile_identities=identities)
    assert baseline.status == "ambiguous" and baseline.cursor is None
    assert baseline.changes[0].reasons == ("ambiguous",)
    assert not baseline.changes[0].before
    assert len(baseline.changes[0].after) == 2
    delta = compare_bookmark_bundles(
        content, profile_identities=identities, prior=content
    )
    assert delta.status == "ambiguous"
    assert delta.changes[0].reasons == ("ambiguous",)
    assert len(delta.changes[0].before) == len(delta.changes[0].after) == 2
    assert "INCREMENTAL_IDENTITY_COLLISION" in delta.diagnostics


def test_fallback_created_identity_is_stable_but_explicit(tmp_path):
    prior, identities = package(tmp_path / "prior", [bookmark(None)])
    current, _ = package(tmp_path / "current", [bookmark(None, "Changed title")], day=1)
    delta = compare_bookmark_bundles(
        current, profile_identities=identities, prior=prior
    )
    assert delta.changes[0].identity_basis == "fallback-created"
    assert delta.changes[0].reasons == ("title_changed",)
    assert "INCREMENTAL_FALLBACK_IDENTITY" in delta.diagnostics


@pytest.mark.parametrize("partial_side", ["current", "prior"])
def test_partial_capture_never_emits_removals_or_advances(tmp_path, partial_side):
    prior, identities = package(
        tmp_path / "prior",
        [bookmark("1")],
        warnings=("Synthetic unavailable record",) if partial_side == "prior" else (),
    )
    cursor = compare_bookmark_bundles(prior, profile_identities=identities).cursor
    current, _ = package(
        tmp_path / "current",
        [],
        day=1,
        warnings=("Synthetic unavailable record",) if partial_side == "current" else (),
    )
    delta = compare_bookmark_bundles(
        current, profile_identities=identities, prior=prior, cursor=cursor
    )
    assert delta.status == "partial" and delta.changes == ()
    assert delta.cursor == cursor
    assert "INCREMENTAL_PARTIAL_RECAPTURE_OR_RESET" in delta.diagnostics


def test_missing_profile_is_unavailable_evidence_and_retains_cursor(tmp_path):
    prior, identities = package(tmp_path / "prior", [bookmark("1")], profiles=2)
    cursor = compare_bookmark_bundles(prior, profile_identities=identities).cursor
    current, current_ids = package(tmp_path / "current", [], day=1)
    delta = compare_bookmark_bundles(
        current,
        profile_identities=current_ids,
        prior=prior,
        prior_profile_identities=identities,
        cursor=cursor,
    )
    assert delta.status == "partial" and delta.changes == ()
    assert delta.cursor == cursor
    assert len(delta.unavailable_profiles) == 1
    assert len(delta.prior.profiles) == 2 and len(delta.current.profiles) == 1
    assert "INCREMENTAL_PROFILE_UNAVAILABLE" in delta.diagnostics


def test_lineage_missing_prior_cursor_mismatch_and_explicit_rebaseline(tmp_path):
    prior, identities = package(tmp_path / "prior", [bookmark("1")])
    cursor = compare_bookmark_bundles(prior, profile_identities=identities).cursor
    current, _ = package(
        tmp_path / "current",
        [bookmark("1")],
        day=1,
        previous=sha256_bytes(prior),
    )
    with pytest.raises(ValueError, match="INCREMENTAL_PRIOR_MISSING"):
        compare_bookmark_bundles(current, profile_identities=identities)
    with pytest.raises(ValueError, match="INCREMENTAL_PRIOR_MISSING"):
        compare_bookmark_bundles(prior, profile_identities=identities, cursor=cursor)
    wrong = cursor.model_copy(update={"bundle_sha256": "b" * 64})
    with pytest.raises(ValueError, match="INCREMENTAL_CURSOR"):
        compare_bookmark_bundles(
            current, profile_identities=identities, prior=prior, cursor=wrong
        )
    delta = compare_bookmark_bundles(
        current, profile_identities=identities, prior=prior, cursor=cursor
    )
    assert delta.status == "complete" and delta.cursor.sequence == 2
    reset = compare_bookmark_bundles(current, profile_identities=identities, reset=True)
    assert reset.status == "reset" and reset.prior is None and reset.changes == ()
    assert reset.cursor.sequence == 1
    assert reset.cursor.epoch == sha256_bytes(current)
    with pytest.raises(ValueError, match="INCREMENTAL_RESET"):
        compare_bookmark_bundles(
            current, profile_identities=identities, prior=prior, reset=True
        )
    bad_lineage, _ = package(tmp_path / "bad-lineage", [], day=1, previous="b" * 64)
    with pytest.raises(ValueError, match="INCREMENTAL_LINEAGE"):
        compare_bookmark_bundles(
            bad_lineage, profile_identities=identities, prior=prior
        )


def test_wrong_source_reverse_order_and_mapping_have_actionable_errors(tmp_path):
    prior, identities = package(tmp_path / "prior", [bookmark("1")])
    other, _ = package(
        tmp_path / "other", [bookmark("1")], day=1, source_id="other-source"
    )
    with pytest.raises(ValueError, match="INCREMENTAL_SOURCE"):
        compare_bookmark_bundles(other, profile_identities=identities, prior=prior)
    later, _ = package(tmp_path / "later", [bookmark("1")], day=1)
    with pytest.raises(ValueError, match="INCREMENTAL_ORDER"):
        compare_bookmark_bundles(prior, profile_identities=identities, prior=later)
    with pytest.raises(ValueError, match="INCREMENTAL_PROFILE"):
        compare_bookmark_bundles(prior, profile_identities={})
    with pytest.raises(ValueError, match="INCREMENTAL_PROFILE"):
        compare_bookmark_bundles(
            later,
            profile_identities=identities,
            prior=prior,
            prior_profile_identities={},
        )


def test_corruption_versions_and_errors_do_not_reveal_private_values(tmp_path):
    content, identities = package(tmp_path, [bookmark("1")])
    files = unpack(content)
    corrupted = rewrite(
        content, "capture/normalized/bookmarks.json", b'{"synthetic": "corrupt"}'
    )
    with pytest.raises(ValueError, match="INCREMENTAL_CORRUPT") as caught:
        compare_bookmark_bundles(corrupted, profile_identities=identities)
    assert PRIVATE_TITLE not in str(caught.value)
    assert PRIVATE_URL not in str(caught.value)
    manifest = json.loads(files[MANIFEST])
    manifest["schema"] = "mindcap.captured-source-bundle/v999"
    unsupported = rewrite(content, MANIFEST, canonical_json_bytes(manifest))
    with pytest.raises(ValueError, match="INCREMENTAL_VERSION"):
        compare_bookmark_bundles(unsupported, profile_identities=identities)
    document = json.loads(files["capture/normalized/bookmarks.json"])
    document["schema"] = "mindcap.chrome-bookmarks.normalized/v999"
    unsupported = rewrite(
        content,
        "capture/normalized/bookmarks.json",
        canonical_json_bytes(document),
        seal=True,
    )
    with pytest.raises(ValueError, match="INCREMENTAL_VERSION"):
        compare_bookmark_bundles(unsupported, profile_identities=identities)
    with pytest.raises(ValueError, match="INCREMENTAL_CORRUPT"):
        compare_bookmark_bundles(b"invalid ZIP", profile_identities=identities)


def test_provider_node_identity_and_exhausted_cursor(tmp_path):
    nodes = [bookmark("1", guid=None)]
    prior, identities = package(tmp_path / "prior", nodes)
    baseline = compare_bookmark_bundles(prior, profile_identities=identities)
    current, _ = package(tmp_path / "current", nodes, day=1)
    delta = compare_bookmark_bundles(
        current, profile_identities=identities, prior=prior
    )
    assert delta.changes[0].identity_basis == "provider-node"
    assert delta.changes[0].reasons == ("unchanged",)
    exhausted = baseline.cursor.model_copy(update={"sequence": 2**63 - 1})
    with pytest.raises(ValueError, match="INCREMENTAL_CURSOR"):
        compare_bookmark_bundles(
            current, profile_identities=identities, prior=prior, cursor=exhausted
        )


def test_record_schema_and_nonfinite_json_are_rejected(tmp_path):
    content, identities = package(tmp_path, [bookmark("1")])
    document = json.loads(unpack(content)["capture/normalized/bookmarks.json"])
    document["bookmark_records"][0]["schema_version"] = "unsupported/v999"
    unsupported = rewrite(
        content,
        "capture/normalized/bookmarks.json",
        canonical_json_bytes(document),
        seal=True,
    )
    with pytest.raises(ValueError, match="INCREMENTAL_VERSION"):
        compare_bookmark_bundles(unsupported, profile_identities=identities)
    nonfinite = rewrite(
        content,
        "capture/normalized/bookmarks.json",
        b'{"untrusted": NaN}',
        seal=True,
    )
    with pytest.raises(ValueError, match="INCREMENTAL_CORRUPT"):
        compare_bookmark_bundles(nonfinite, profile_identities=identities)


@pytest.mark.parametrize("number", [b"1e999", b"-1e999"])
def test_exponent_overflow_has_fixed_corruption_diagnostic(tmp_path, number):
    content, identities = package(tmp_path, [bookmark("1")])
    corrupted = rewrite(
        content,
        "capture/normalized/bookmarks.json",
        b'{"untrusted": ' + number + b"}",
        seal=True,
    )
    with pytest.raises(ValueError, match="INCREMENTAL_CORRUPT"):
        compare_bookmark_bundles(corrupted, profile_identities=identities)


def test_deep_manifest_has_fixed_corruption_diagnostic(tmp_path):
    content, identities = package(tmp_path, [bookmark("1")])
    nested = (
        b'{"schema":"mindcap.captured-source-bundle/v1","unknown":'
        + b"[" * 2000
        + b"0"
        + b"]" * 2000
        + b"}"
    )
    corrupted = rewrite(content, MANIFEST, nested)
    with pytest.raises(ValueError, match="INCREMENTAL_CORRUPT"):
        compare_bookmark_bundles(corrupted, profile_identities=identities)


@pytest.mark.parametrize("raw", [None, "", 0, "0", "nonnumeric", "9" * 30])
def test_forged_parsed_timestamp_cannot_establish_or_advance_cursor(tmp_path, raw):
    prior, identities = package(tmp_path / "prior", [bookmark(None)])
    cursor = compare_bookmark_bundles(prior, profile_identities=identities).cursor
    current, _ = package(
        tmp_path / "current",
        [bookmark(None, "Unrelated title", url="chrome://synthetic-unrelated")],
        day=1,
    )
    document = json.loads(unpack(current)["capture/normalized/bookmarks.json"])
    document["bookmark_records"][0]["date_added_status"] = "parsed"
    document["bookmark_records"][0]["date_added_raw"] = raw
    corrupted = rewrite(
        current,
        "capture/normalized/bookmarks.json",
        canonical_json_bytes(document),
        seal=True,
    )
    with pytest.raises(ValueError, match="INCREMENTAL_CORRUPT") as caught:
        compare_bookmark_bundles(corrupted, profile_identities=identities)
    assert "Unrelated title" not in str(caught.value)
    assert "chrome://synthetic-unrelated" not in str(caught.value)
    with pytest.raises(ValueError, match="INCREMENTAL_CORRUPT"):
        compare_bookmark_bundles(
            corrupted, profile_identities=identities, prior=prior, cursor=cursor
        )


@pytest.mark.parametrize("raw", [None, "0"])
def test_canonical_missing_and_zero_timestamps_retain_content_fallback(tmp_path, raw):
    nodes = [bookmark(None, date_added=raw)]
    prior, identities = package(tmp_path / "prior", nodes)
    baseline = compare_bookmark_bundles(prior, profile_identities=identities)
    current, _ = package(tmp_path / "current", nodes, day=1)
    delta = compare_bookmark_bundles(
        current,
        profile_identities=identities,
        prior=prior,
        cursor=baseline.cursor,
    )
    assert delta.status == "complete"
    assert delta.changes[0].identity_basis == "fallback-content"
    assert delta.changes[0].reasons == ("unchanged",)
    assert delta.cursor.sequence == 2
