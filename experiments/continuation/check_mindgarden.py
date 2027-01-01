"""Exercise the real local Mindgarden adapters against their own public fixtures."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from mindgarden.adapters.conversation_archive import ConversationArchiveAdapter
from mindgarden.adapters.legacy_archive import LegacyConversationArchiveAdapter
from tests.archive_fixture import FIXTURE_ROOT, package_bytes, package_members

from mindcap import MindcapApplication
from mindcap.contracts import BootstrapCommand, CheckBootstrapCommand
from mindcap.core.hashing import sha256_bytes


def main(root: Path) -> None:
    app = MindcapApplication.default()
    archive, state = root / "source.zip", root / "state.json"
    legacy = FIXTURE_ROOT / "legacy-v1"
    archive.write_bytes(
        package_bytes(
            {
                p.relative_to(legacy).as_posix(): p.read_bytes()
                for p in legacy.rglob("*")
                if p.is_file()
            },
            inventory=False,
            prefix="legacy/",
        )
    )
    original = archive.read_bytes()
    receipt = app.continuation(CheckBootstrapCommand(archive=archive))
    assert receipt.mode == "knowledge-only" and not receipt.inventory_checked
    assert archive.read_bytes() == original
    units = (
        LegacyConversationArchiveAdapter()
        .normalize(original, {"source_id": "synthetic", "manifest_version": "1.2.1"})
        .units
    )
    print("v1.2.1 unchanged", len(units), "units")
    for profile in ("full-source", "summary-journey"):
        files = package_members(profile)
        original = package_bytes(files, prefix="selected/")
        archive.write_bytes(original)
        adapter = ConversationArchiveAdapter()
        meta = {"manifest_version": "3.2.3"}
        before = adapter.normalize(original, meta)
        state.write_text(
            json.dumps(
                {
                    "schema": "mindcap.continuation-state/v1-draft",
                    "archive_id": "synthetic-conversation",
                    "archive_revision": 1,
                    "purpose": "Resume the fictional archive review.",
                    "scope": "Local only",
                    "as_of": "2026-12-01T12:00:00Z",
                    "facts": [
                        {
                            "id": "review",
                            "key": "review",
                            "kind": "next",
                            "status": "proposed",
                            "value": "Check the limits of the synthetic source.",
                            "evidence": {
                                "member": "CHAT-SUMMARY.md",
                                "sha256": sha256_bytes(files["CHAT-SUMMARY.md"]),
                            },
                        }
                    ],
                }
            )
        )
        output = root / f"{profile}.zip"
        built = app.continuation(
            BootstrapCommand(archive=archive, state=state, output=output)
        )
        assert built == app.continuation(
            CheckBootstrapCommand(archive=output, expected_sha256=built.sha256)
        )
        assert archive.read_bytes() == original
        after = adapter.normalize(output.read_bytes(), meta)
        assert all(unit in after.units for unit in before.units)
        (bridge,) = [u for u in after.units if u not in before.units]
        assert bridge.metadata["evidence_kind"] == "continuation-state"
        assert bridge.metadata["summary_derived"] is True
        assert bridge.metadata["original_selector"]["sha256"] == sha256_bytes(
            bridge.content
        )
        print(profile, len(before.units), "original units and one unreviewed handoff")


if __name__ == "__main__":
    with (
        TemporaryDirectory() as folder,
        patch("socket.socket", side_effect=AssertionError("network")),
        patch("subprocess.Popen", side_effect=AssertionError("execution")),
    ):
        main(Path(folder))
