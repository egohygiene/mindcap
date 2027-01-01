"""Reproduce three offline handoffs from fictional, selected API pages."""

from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from mindcap.core.models import CaptureRequest
from mindcap.plugins.github.api import GitHubStrategy, Unavailable
from mindcap.plugins.github.plugin import GitHubPlugin

SECRET = "fictional_do_not_archive"
START = "2026-02-01T00:00:00Z"


class Fixture:
    def __init__(self, step=1, *, private=False):
        self.step = step
        self.private = private
        self.name = "fictional/grove" if step == 1 else "another/orchard"
        self.head = ("a" if step == 1 else "b") * 40
        self.calls = []
        self.more = set()
        self.fail = {}
        self.diverged = False
        self.repo_id = 42
        self.actor = {"id": 88, "login": SECRET, "email": SECRET}

    def __call__(self, path, headers):
        assert headers.get("Authorization") == (
            f"Bearer {SECRET}" if self.private else None
        )
        assert path.startswith(self.name)
        self.calls.append(path)
        parsed = urlsplit(path[len(self.name) :])
        route = parsed.path
        params = parse_qs(parsed.query)
        if route in self.fail:
            raise Unavailable(self.fail[route])
        if not route:
            return {
                "id": self.repo_id,
                "visibility": "private" if self.private else "public",
                "private": self.private,
                "full_name": self.name,
                "default_branch": "main",
            }, False
        if route == "/commits" and "sha" in params and params["sha"] == ["main"]:
            return [{"sha": self.head}], False
        commit = {
            "sha": self.head,
            "author": self.actor,
            "commit": {
                "committer": {"date": START},
                "message": f"Refs #7, other/org#9 {SECRET}",
            },
        }
        if route.startswith("/compare/"):
            return {
                "status": "diverged" if self.diverged else "ahead",
                "merge_base_commit": {"sha": "a" * 40},
                "commits": [commit],
                "total_commits": 1,
            }, False
        issue = {
            "id": 101,
            "number": 7,
            "state": "open",
            "user": self.actor,
            "updated_at": START,
            "title": SECRET,
            "body": SECRET,
        }
        pr = {
            **issue,
            "id": 102,
            "number": 8,
            "body": f"Closes #7 {SECRET}",
            "pull_request": {"merged_at": None},
        }
        if self.step >= 2:
            pr.update(state="closed", updated_at="2026-02-02T00:00:00Z")
            pr["pull_request"]["merged_at"] = pr["updated_at"]
        if self.step == 3:
            issue.update(state="closed", updated_at="2026-02-03T00:00:00Z")
        response = {
            "/issues": [issue, pr],
            "/commits": [commit],
            "/releases": [
                {
                    "id": 201,
                    "author": self.actor,
                    "tag_name": "v1",
                    "body": SECRET,
                    "draft": False,
                    "published_at": START,
                }
            ],
            "/tags": [{"name": "v1", "commit": {"sha": "a" * 40}}],
        }[route]
        return response, route in self.more

    def capture(self, root, previous=None, producer="c" * 40, pages=1):
        plugin = GitHubPlugin()
        request = CaptureRequest(
            source_type="github",
            source=self.name,
            provider="github",
            canonical_identifier=self.name,
            strategy="api",
            artifact_root=root,
            options={
                "producer_revision": producer,
                "previous_bundle": previous,
                "github_pages": pages,
                "github_private": self.private,
            },
        )
        envelope = GitHubStrategy(self).capture(request)
        envelope.captured_at = datetime(2026, 2, self.step, 12, tzinfo=UTC)
        records = plugin.normalize(envelope, self.name)
        return (
            plugin.storage()
            .persist(request, envelope, records, plugin.render(records))
            .path
        )


if __name__ == "__main__":
    import sys
    from tempfile import TemporaryDirectory

    output = Path(sys.argv[1])
    previous = None
    with TemporaryDirectory() as tmp:
        for step in (1, 2, 3):
            api = Fixture(step)
            if step == 3:
                api.fail["/tags"] = "INACCESSIBLE"
            previous = api.capture(Path(tmp), previous, sys.argv[2])
            with (output / f"github-{step}.zip").open("xb") as f:
                f.write((previous / "source.zip").read_bytes())
