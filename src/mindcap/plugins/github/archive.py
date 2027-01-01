"""Private, content-addressed handoffs with verified parent selection."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from zipfile import ZIP_STORED, BadZipFile, ZipFile

from mindcap import __version__
from mindcap.contracts.source_bundle import (
    MANIFEST,
    MAX_MEMBERS,
    CapturedSourceBundle,
    HandoffUnit,
    Producer,
    build_source_bundle,
)
from mindcap.core.errors import VerificationError
from mindcap.core.hashing import canonical_json_bytes, sha256_bytes
from mindcap.core.models import CaptureEnvelope, CaptureRequest, StoredBundle

from .records import Row, normalize, revision, timestamp

MAX_PACKAGE = 8 * 1024 * 1024


def normalized_pages(pages: dict[str, list[Row]]) -> dict[str, Any]:
    (repo,) = pages["repository"]
    result = {}
    for key, items in pages.items():
        if key == "selection":
            continue
        for item in items:
            row = normalize(repo["source"], repo["name"], item)
            identity = f"{row['kind']}:{row['id']}"
            if identity in result:
                raise ValueError("Duplicate work history identity.")
            result[identity] = (key, row)
    return result


def _package(
    pages: dict[str, list[Row]],
    records: dict[str, Any],
    *,
    producer: Producer,
    captured_at: datetime,
    previous: str | None,
    warnings: tuple[str, ...],
) -> bytes:
    files = {
        f"raw/{key}.json": canonical_json_bytes(value) for key, value in pages.items()
    }
    units = []
    for identity, (key, row) in sorted(records.items()):
        member = f"normalized/{identity.replace(':', '-')}.json"
        files[member] = canonical_json_bytes(row)
        units.append(
            HandoffUnit(
                identity=identity,
                member=member,
                media_type="application/json",
                locators=("artifact",),
                identity_basis="observed",
                original_members=(f"raw/{key}.json",),
            )
        )
    return build_source_bundle(
        source_id=pages["repository"][0]["source"],
        source_type="github",
        producer=producer,
        captured_at=captured_at,
        status="partial" if warnings else "complete",
        files=files,
        normalized_members={u.member for u in units},
        units=tuple(units),
        previous_bundle_sha256=previous,
        warnings=warnings,
    )


@dataclass(frozen=True)
class Parent:
    source: str
    visibility: str
    digest: str
    head: str
    captured_at: datetime
    watermark: str | None
    retry_commits: bool
    partial: bool


def _inspect(payload: bytes) -> Parent:
    """Rebuild from the retained page boundaries, including the entire inventory."""
    if len(payload) > MAX_PACKAGE:
        raise ValueError
    with ZipFile(BytesIO(payload)) as archive:
        entries = archive.infolist()
        if (
            len(entries) > MAX_MEMBERS
            or any(e.compress_type != ZIP_STORED or e.flag_bits & 1 for e in entries)
            or sum(e.file_size for e in entries) > MAX_PACKAGE
        ):
            raise ValueError
        manifest = CapturedSourceBundle.model_validate_json(archive.read(MANIFEST))
        pages = {
            e.filename[4:-5]: json.loads(archive.read(e))
            for e in entries
            if e.filename.startswith("raw/") and e.filename.endswith(".json")
        }
    rows = normalized_pages(pages)
    if payload != _package(
        pages,
        rows,
        producer=manifest.producer,
        captured_at=manifest.captured_at,
        previous=manifest.previous_bundle_sha256,
        warnings=manifest.warnings,
    ):
        raise ValueError
    (repo,) = pages["repository"]
    since = pages["selection"][0]["issues_since"]
    if since is not None:
        timestamp(since)
    if not any(w.startswith("ISSUES_") for w in manifest.warnings):
        times = [
            record["updated_at"]
            for key, record in rows.values()
            if key.startswith("issues-")
        ]
        if times:
            # GitHub's since is exclusive. Re-read ties at the page boundary.
            latest = datetime.fromisoformat(max(times)) - timedelta(seconds=1)
            since = max(since or "", latest.strftime("%Y-%m-%dT%H:%M:%SZ"))
    return Parent(
        manifest.source_id,
        repo["visibility"],
        sha256_bytes(payload),
        revision(repo["revision"]),
        manifest.captured_at,
        since,
        any(w.startswith("COMMITS_") for w in manifest.warnings),
        manifest.status == "partial",
    )


def _receipt(digest: str) -> bytes:
    return canonical_json_bytes(
        {"provider": "github", "sha256": digest, "member": "source.zip"}
    )


def read_parent(path: Path) -> Parent:
    try:
        folder = Path(path)
        if (
            folder.is_symlink()
            or {f.name for f in folder.iterdir()} != {"manifest.json", "source.zip"}
            or any(f.is_symlink() or not f.is_file() for f in folder.iterdir())
        ):
            raise ValueError
        with (folder / "source.zip").open("rb") as f:
            payload = f.read(MAX_PACKAGE + 1)
        digest = sha256_bytes(payload)
        with (folder / "manifest.json").open("rb") as f:
            if folder.name != digest or f.read(1024) != _receipt(digest):
                raise ValueError
        return _inspect(payload)
    except (
        ValueError,
        TypeError,
        OSError,
        BadZipFile,
        KeyError,
        IndexError,
        RecursionError,
        RuntimeError,
        AttributeError,
        OverflowError,
    ):
        raise VerificationError("Invalid GitHub source bundle.") from None


def source_pages(envelope: CaptureEnvelope) -> dict[str, list[Row]]:
    return {u.unit_id: json.loads(u.body) for u in envelope.response_units}


class GitHubStorage:
    def persist(
        self,
        request: CaptureRequest,
        envelope: CaptureEnvelope,
        normalized: dict[str, Any],
        transcript: str,
    ) -> StoredBundle:
        payload = _package(
            source_pages(envelope),
            normalized,
            producer=Producer(
                version=__version__, revision=request.options["producer_revision"]
            ),
            captured_at=envelope.captured_at,
            previous=envelope.safe_metadata["previous_bundle_sha256"],
            warnings=tuple(envelope.warnings),
        )
        digest = sha256_bytes(payload)
        root = request.artifact_root / "github"
        if root.is_symlink():
            raise VerificationError("Choose a private archive root.")
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        target = root / digest
        exists = target.exists()
        if not exists:
            with TemporaryDirectory(dir=root) as tmp:
                staging = Path(tmp) / digest
                staging.mkdir(mode=0o700)
                for name, content in [
                    ("source.zip", payload),
                    ("manifest.json", _receipt(digest)),
                ]:
                    fd = os.open(
                        staging / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600
                    )
                    with os.fdopen(fd, "wb") as stream:
                        stream.write(content)
                self.verify(staging)
                staging.rename(target)
        self.verify(target)
        return StoredBundle(
            source_id=envelope.canonical_identifier,
            version=1,
            path=target,
            status="unchanged" if exists else "complete",
            canonical_content_hash=digest,
        )

    def verify(self, bundle_path: Path) -> None:
        read_parent(bundle_path)
