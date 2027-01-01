"""Network-free coverage of the GitHub provider and the standard application path."""

import json
from email.message import Message
from io import BytesIO
from urllib.error import HTTPError
from zipfile import ZipFile

import pytest
from github_history_fixture import SECRET, Fixture
from typer.testing import CliRunner

from mindcap.contracts.source_bundle import MANIFEST
from mindcap.core.errors import InvalidSourceError, VerificationError
from mindcap.plugins.github import api
from mindcap.registry import build_registry
from mindcap.storage import verify_bundle
from mindcap_cli.app import app


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("Live network is forbidden in this fixture")

    monkeypatch.setattr("socket.socket.connect", blocked)
    monkeypatch.setenv("MINDCAP_GITHUB_TOKEN", SECRET)


def unpack(folder):
    verify_bundle(folder)
    payload = folder / "source.zip"
    assert not payload.stat().st_mode & 0o077
    assert SECRET.encode() not in payload.read_bytes()
    with ZipFile(payload) as z:
        manifest = json.loads(z.read(MANIFEST))
        return manifest, {
            u["identity"]: json.loads(z.read(u["member"])) for u in manifest["units"]
        }


def test_capture_is_verifiable_and_reproducible(tmp_path):
    fixture = Fixture()
    path = fixture.capture(tmp_path)
    manifest, rows = unpack(path)
    assert manifest["source_id"] == "github-42"
    assert manifest["sensitivity"] == "private"
    assert manifest["status"] == "complete"
    assert manifest["producer"]["revision"] == "c" * 40
    assert len(rows) == 6
    assert rows["repository:github-42"]["visibility"] == "public"
    assert rows["commit:" + "a" * 40]["references"] == [7]
    assert rows["pull-request:102"]["references"] == [7]
    assert rows["release:201"]["ref"] == "v1"
    assert rows["issue:101"]["url"] == "https://github.com/fictional/grove/issues/7"
    assert fixture.capture(tmp_path) == path
    assert len(list(path.parent.iterdir())) == 1


def test_refresh_reuses_ids_and_pins_the_parent(tmp_path):
    first = Fixture().capture(tmp_path)
    original, baseline = unpack(first)
    repeat = Fixture()
    manifest, same = unpack(repeat.capture(tmp_path, first))
    assert manifest["previous_bundle_sha256"] == first.name
    assert not any(
        "/compare" in path or "/commits?sha=aaaa" in path for path in repeat.calls
    )
    assert any("since=2026-01-31T23%3A59%3A59Z" in url for url in repeat.calls)
    assert all(baseline[k] == v for k, v in same.items())
    second = Fixture(2)
    changed, rows = unpack(second.capture(tmp_path, first))
    assert any("/compare/" in path for path in second.calls)
    assert changed["source_id"] == original["source_id"]
    assert rows["repository:github-42"]["name"] == "another/orchard"
    assert rows["pull-request:102"]["state"] == "merged"
    assert rows["commit:" + "b" * 40]["actor_id"] == 88
    assert unpack(first) == (original, baseline)
    second.repo_id = 99
    with pytest.raises(InvalidSourceError):
        second.capture(tmp_path, first)


@pytest.mark.parametrize("reason", ["RATE_LIMIT", "INACCESSIBLE", "NETWORK_FAILURE"])
def test_partial_results_are_not_deletions(tmp_path, reason):
    fixture = Fixture()
    fixture.fail["/issues"] = reason
    partial = fixture.capture(tmp_path)
    manifest, rows = unpack(partial)
    assert "ISSUES_" + reason in manifest["warnings"]
    assert rows["repository:github-42"]["state"] == "partial"
    assert "issue:101" not in rows
    assert ("RELEASES_NOT_ATTEMPTED" in manifest["warnings"]) == (
        reason == "RATE_LIMIT"
    )
    retry = Fixture()
    assert (
        "INCOMPLETE_LINEAGE" in unpack(retry.capture(tmp_path, partial))[0]["warnings"]
    )
    assert not any("since=" in url for url in retry.calls)


def test_divergence_and_page_gaps_remain_partial(tmp_path):
    first = Fixture().capture(tmp_path)
    fixture = Fixture(2)
    fixture.diverged = True
    fixture.more.add("/issues")
    manifest, rows = unpack(fixture.capture(tmp_path, first, pages=2))
    assert set(manifest["warnings"]) == {
        "HISTORY_DIVERGED",
        "ISSUES_PAGINATION_GAP",
        "ISSUES_PAGE_LIMIT",
    }
    assert len(rows) == 6


def test_explicit_private_capture_never_retains_tokens(tmp_path, monkeypatch, caplog):
    fixture = Fixture(private=True)
    path = fixture.capture(tmp_path)
    manifest, rows = unpack(path)
    assert manifest["sensitivity"] == "private"
    assert rows["repository:github-42"]["visibility"] == "private"
    assert SECRET not in caplog.text
    monkeypatch.delenv("MINDCAP_GITHUB_TOKEN")
    with pytest.raises(InvalidSourceError):
        fixture.capture(tmp_path)


def test_unsafe_or_changed_lineage_rejected_before_network(tmp_path):
    path = Fixture().capture(tmp_path)
    alias = tmp_path / "alias"
    alias.symlink_to(path, target_is_directory=True)
    fixture = Fixture(2)
    with pytest.raises(VerificationError):
        fixture.capture(tmp_path, alias)
    (path / "source.zip").write_bytes(b"changed")
    with pytest.raises(VerificationError):
        fixture.capture(tmp_path, path)
    assert not fixture.calls


def test_plugin_cli_and_offline_verification(tmp_path, monkeypatch):
    plugin = build_registry().get("github")
    for value in [
        "https://github.com/owner/name",
        "owner/..",
        "owner/a?secret",
        "a/b/c",
    ]:
        assert not plugin.supports(value)
    fixture = Fixture()
    monkeypatch.setattr(
        api.GitHubStrategy, "__init__", lambda obj: setattr(obj, "fetch", fixture)
    )
    runner = CliRunner()
    result = runner.invoke(
        app,
        [
            "capture",
            "github",
            fixture.name,
            "--producer-revision",
            "c" * 40,
            "--output",
            str(tmp_path),
            "--json",
        ],
    )
    assert result.exit_code == 0, result.output
    (path,) = (tmp_path / "github").iterdir()
    assert runner.invoke(app, ["verify", str(path)]).exit_code == 0
    assert SECRET not in result.output


@pytest.mark.parametrize(
    ("code", "reason"),
    [
        (429, "RATE_LIMIT"),
        (301, "RESELECT_REPOSITORY"),
        (404, "INACCESSIBLE"),
        (503, "NETWORK_FAILURE"),
    ],
)
def test_http_diagnostics_are_fixed_codes(monkeypatch, code, reason):
    def fail(*args, **kwargs):
        raise HTTPError(SECRET, code, SECRET, Message(), BytesIO(SECRET.encode()))

    monkeypatch.setattr("urllib.request.OpenerDirector.open", fail)
    with pytest.raises(api.Unavailable) as error:
        api.get("fictional/grove", {"Authorization": SECRET})
    assert str(error.value) == reason


def test_partial_compare_and_removed_objects_do_not_manufacture_deletions(tmp_path):
    class ShortPage(Fixture):
        def __call__(self, path, headers):
            data, more = super().__call__(path, headers)
            if "/compare/" in path:
                data["total_commits"] = 3
            if "/tags?" in path:
                data = []
            if "/issues?" in path:
                data = [data[1]]
            return data, more

    first = Fixture().capture(tmp_path)
    manifest, rows = unpack(ShortPage(2).capture(tmp_path, first))
    assert "COMMITS_PAGINATION_GAP" in manifest["warnings"]
    assert "issue:101" not in rows
    assert not any(row.get("state") == "deleted" for row in rows.values())
    assert "issue:101" in unpack(first)[1]


def test_malformed_rows_stay_out_of_the_archive(tmp_path):
    class Corrupt(Fixture):
        def __call__(self, path, headers):
            data, more = super().__call__(path, headers)
            if "/issues?" in path:
                data[0]["id"] = True
                data[1]["state"] = SECRET
            return data, more

    manifest, rows = unpack(Corrupt().capture(tmp_path))
    assert manifest["warnings"] == ["ISSUES_INVALID_RECORD"]
    assert not {"issue:101", "pull-request:102"}.intersection(rows)


def test_private_access_requires_explicit_matching_visibility(tmp_path):
    class Unexpected(Fixture):
        def __call__(self, path, headers):
            data, more = super().__call__(path, headers)
            if path == self.name:
                data.update(visibility="private", private=True)
            return data, more

    fixture = Unexpected()
    with pytest.raises(InvalidSourceError):
        fixture.capture(tmp_path)
    assert fixture.calls == [fixture.name]
    assert not list(tmp_path.iterdir())
