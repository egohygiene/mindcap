import json
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import pytest
from typer.testing import CliRunner

from mindcap.contracts.source_bundle import MANIFEST, CapturedSourceBundle
from mindcap.core.errors import NormalizationError
from mindcap.plugins.chrome_bookmarks.archive.verifier import (
    verify_chrome_bookmarks_bundle,
)
from mindcap.plugins.chrome_bookmarks.handoff import bookmark_source_bundle
from mindcap.plugins.chrome_bookmarks.html_export import parse_export
from mindcap_cli.app import app

FIXTURE = Path(__file__).parent / "fixtures/chrome_bookmarks/export.html"


def capture(source, tmp_path):
    return CliRunner().invoke(
        app,
        [
            "capture",
            "chrome-bookmarks",
            str(source),
            "--strategy",
            "netscape-html",
            "--output",
            str(tmp_path),
            "--quiet",
            "--json",
        ],
    )


def test_export_offline_archive_and_handoff(tmp_path):
    source = tmp_path / "my bookmarks.html"
    body = b"\xef\xbb\xbf" + FIXTURE.read_bytes().replace(b"\n", b"\r\n")
    source.write_bytes(body)
    with (
        patch("socket.socket", side_effect=AssertionError("network attempted")),
        patch(
            "mindcap.plugins.chrome_bookmarks.plugin.discover_profiles",
            side_effect=AssertionError("profile discovery attempted"),
        ),
    ):
        result = capture(source, tmp_path)
        assert result.exit_code == 0, result.output
        folder = next(tmp_path.rglob("v1"))
        verify_chrome_bookmarks_bundle(folder)
        index = json.loads((folder / "raw/index.json").read_text())
        (unit,) = index["units"]
        raw = folder / unit["path"]
        assert raw.read_bytes() == body
        assert unit["safe_metadata"] == {
            "sha256": sha256(body).hexdigest(),
            "source_format": "netscape-html",
        }
        data = json.loads((folder / "normalized/bookmarks.json").read_bytes())
        assert data["profiles"] == []
        first, second, last = data["bookmark_records"]
        assert first["title"] == "Café ☕"
        assert first["url"] == second["url"] == "https://Example.org/%2f?A=1&b=2"
        assert first["attributes"]["tags"] == "X,Y"
        assert first["date_added_raw"] == "1704067200"
        assert first["date_added"] == "2024-01-01T00:00:00Z"
        assert second["date_last_used"] == "1970-01-01T00:00:01Z"
        assert second["folder_path"] == ["Work & play", "日本語"]
        assert last["folder_path"] == [] and last["title"] == "Off <line>"
        assert [
            first["source_order"],
            second["source_order"],
            last["source_order"],
        ] == [1, 3, 4]
        assert last["position"] == 1
        assert data["folder_records"][1]["date_modified_raw"] == "1704153600"
        for item in [*data["bookmark_records"], *data["folder_records"]]:
            assert (
                item["profile_id"]
                is item["source_guid"]
                is item["source_node_id"]
                is None
            )
        kwargs = dict(
            source_id="offline-export",
            producer_revision="a" * 40,
            profile_identities={},
        )
        bundle = bookmark_source_bundle(folder, **kwargs)
        assert bookmark_source_bundle(folder, **kwargs) == bundle
        with ZipFile(BytesIO(bundle)) as archive:
            manifest = CapturedSourceBundle.model_validate_json(archive.read(MANIFEST))
            assert len({unit.identity for unit in manifest.units}) == 3
            assert all(
                unit.identity_basis == "snapshot-local" for unit in manifest.units
            )
            assert archive.read("capture/" + unit["path"]) == body
        same = capture(source, tmp_path)
        assert same.exit_code == 0 and "unchanged" in same.output
        # Byte-level evidence changed even though all bookmark values are identical.
        source.write_bytes(body + b"\n")
        assert capture(source, tmp_path).exit_code == 0
        verify_chrome_bookmarks_bundle(folder.with_name("v2"))
        assert raw.read_bytes() == body


@pytest.mark.parametrize(
    "content",
    [
        b"{}",
        b"\xff",
        b"<DL></DL>",
        b"<DL><A HREF='a'>lost",
        b"<DL><A HREF='a'>one</A><A>two</A></DL>",
        b"<DL><A HREF='a'>one</A><DT></DL>",
        b"<DL><H3>missing list</H3><A HREF='a'>one</A></DL>",
        b"<DL><A HREF='a'>one</A><DD>notes</DL>",
        b"<DL><A HREF='a' HREF='b'>one</A></DL>",
        b"<DL><A HREF='a'>one</A><script>alert()</script></DL>",
    ],
)
def test_bad_or_lossy_exports_fail_closed(content):
    with pytest.raises(NormalizationError):
        parse_export(content)


def test_bad_timestamp_is_partial_and_malformed_input_does_not_publish(tmp_path):
    source = tmp_path / "bad.html"
    source.write_bytes(b"<DL><A HREF='a'>one</A>")
    assert capture(source, tmp_path).exit_code != 0
    assert capture(tmp_path, tmp_path).exit_code != 0
    assert not list(tmp_path.rglob("manifest.json"))
    source.write_bytes(b"<DL><A HREF='about:blank' ADD_DATE='bad'>one</A></DL>")
    result = capture(source, tmp_path)
    assert '"capture_complete": false' in result.output
    folder = next(tmp_path.rglob("v1"))
    doc = json.loads((folder / "normalized/bookmarks.json").read_text())
    assert doc["warnings"] and doc["bookmark_records"][0]["date_added_raw"] == "bad"
    bundle = bookmark_source_bundle(
        folder, source_id="partial", producer_revision="a" * 40, profile_identities={}
    )
    with ZipFile(BytesIO(bundle)) as archive:
        assert json.loads(archive.read(MANIFEST))["status"] == "partial"
