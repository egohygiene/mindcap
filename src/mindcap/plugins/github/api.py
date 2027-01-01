"""Read one repository on github.com, without redirects or URL-based pagination."""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from http.client import HTTPException
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from mindcap.core.errors import CaptureFailedError, InvalidSourceError
from mindcap.core.hashing import canonical_json_bytes
from mindcap.core.models import CaptureEnvelope, CaptureRequest, RawResponseUnit

from .archive import read_parent
from .records import Row, positive, ref_name, repository, revision, select

type Fetch = Callable[[str, dict[str, str]], tuple[Any, bool]]
PAGE_SIZE = 50
MAX_RESPONSE = 8 * 1024 * 1024


class _NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


class Unavailable(Exception):
    """Only fixed diagnostics may cross the transport boundary."""


def get(path: str, headers: dict[str, str]) -> tuple[Any, bool]:
    request = Request(f"https://api.github.com/repos/{path}", headers=headers)
    try:
        with build_opener(_NoRedirects()).open(request, timeout=15) as reply:
            payload = reply.read(MAX_RESPONSE + 1)
            if len(payload) > MAX_RESPONSE:
                raise Unavailable("RESPONSE_LIMIT")
            return json.loads(payload), 'rel="next"' in reply.headers.get("Link", "")
    except HTTPError as error:
        with error:
            if error.code == 429 or (
                error.code == 403
                and (
                    error.headers.get("X-RateLimit-Remaining") == "0"
                    or error.headers.get("Retry-After")
                )
            ):
                raise Unavailable("RATE_LIMIT") from None
            if 300 <= error.code < 400:
                raise Unavailable("RESELECT_REPOSITORY") from None
            if error.code in {401, 403, 404, 410}:
                raise Unavailable("INACCESSIBLE") from None
            raise Unavailable("NETWORK_FAILURE") from None
    except (ValueError, OSError, HTTPException, RecursionError):
        raise Unavailable("NETWORK_FAILURE") from None


class GitHubStrategy:
    name = "api"

    def __init__(self, fetch: Fetch = get) -> None:
        self.fetch = fetch

    def capture(self, request: CaptureRequest) -> CaptureEnvelope:
        name = repository(request.canonical_identifier)
        options = request.options
        limit = options.get("github_pages", 1)
        private = options.get("github_private", False)
        try:
            revision(options.get("producer_revision", ""))
        except (ValueError, TypeError):
            raise InvalidSourceError("Supply a reviewed producer commit SHA.") from None
        if type(limit) is not int or not 1 <= limit <= 5 or type(private) is not bool:
            raise InvalidSourceError("Choose 1 to 5 pages and an explicit access mode.")
        previous = options.get("previous_bundle")
        parent = read_parent(previous) if previous is not None else None
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "mindcap",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        token = ""
        if private:
            token = os.environ.get("MINDCAP_GITHUB_TOKEN", "")
            if not token or not token.isascii() or not token.replace("_", "").isalnum():
                raise InvalidSourceError("Provide a read-only GitHub credential.")
            headers["Authorization"] = f"Bearer {token}"

        def read(route: str, **params: Any) -> tuple[Any, bool]:
            suffix = "?" + urlencode(params) if params else ""
            return self.fetch(name + route + suffix, headers)

        started = datetime.now(UTC)
        try:
            repo, _ = read("")
            source = f"github-{positive(repo['id'])}"
            current = repository(repo["full_name"])
            visibility = repo["visibility"]
            if (
                current.lower() != name.lower()
                or visibility not in {"private", "public", "internal"}
                or repo["private"] is not (visibility != "public")
                or private != (visibility != "public")
                or (
                    parent
                    and (
                        parent.source != source
                        or parent.visibility != visibility
                        or parent.captured_at > started
                    )
                )
            ):
                raise InvalidSourceError(
                    "Check repository identity, time and access mode."
                )
            branch = ref_name(repo["default_branch"])
            head_page, _ = read("/commits", sha=branch, per_page=1)
            head = revision(head_page[0]["sha"])
        except Unavailable as error:
            raise CaptureFailedError(
                f"Repository unavailable: {error.args[0]}"
            ) from None
        except (KeyError, ValueError, IndexError, TypeError):
            raise CaptureFailedError(
                "Repository identity or head unavailable."
            ) from None

        warnings: list[str] = (
            ["INCOMPLETE_LINEAGE"] if parent and parent.partial else []
        )
        units: list[RawResponseUnit] = []
        stopped = False

        def save(key: str, rows: list[Row]) -> None:
            body = canonical_json_bytes(rows)
            if token and token.encode() in body:
                raise CaptureFailedError("Credential in retained metadata.")
            units.append(
                RawResponseUnit(
                    unit_id=key,
                    sequence=len(units),
                    media_type="application/json",
                    body=body,
                )
            )

        def pages(
            surface: str, route: str, **params: str
        ) -> Iterator[tuple[int, list[Row]]]:
            nonlocal stopped
            if stopped:
                warnings.append(surface.upper() + "_NOT_ATTEMPTED")
                return
            for page in range(1, limit + 1):
                try:
                    data, more = read(route, per_page=PAGE_SIZE, page=page, **params)
                    if route.startswith("/compare/"):
                        if (
                            parent is None
                            or data["status"] != "ahead"
                            or data["merge_base_commit"]["sha"] != parent.head
                        ):
                            warnings.append("HISTORY_DIVERGED")
                            yield from pages("commits", "/commits", sha=head)
                            return
                        total = positive(data["total_commits"])
                        if (
                            not more
                            and (page - 1) * PAGE_SIZE + len(data["commits"]) != total
                        ):
                            warnings.append("COMMITS_PAGINATION_GAP")
                        data = data["commits"]
                    if (
                        not isinstance(data, list)
                        or len(data) > PAGE_SIZE
                        or (not data and (more or page > 1 or surface == "commits"))
                    ):
                        raise Unavailable("PAGINATION_GAP")
                    yield page, data
                    if not more:
                        return
                except Unavailable as error:
                    stopped = error.args[0] == "RATE_LIMIT"
                    warnings.append(f"{surface.upper()}_{error.args[0]}")
                    return
                except (ValueError, TypeError, KeyError):
                    warnings.append(surface.upper() + "_INVALID_PAGE")
                    return
            warnings.append(surface.upper() + "_PAGE_LIMIT")

        since = parent.watermark if parent else None
        queries: list[tuple[str, str, dict[str, str]]] = []
        if not parent or parent.retry_commits:
            queries.append(("commits", "/commits", {"sha": head}))
        elif head != parent.head:
            queries.append(("commits", f"/compare/{parent.head}...{head}", {}))
        issues = {"state": "all", "sort": "updated", "direction": "desc"}
        if since:
            issues["since"] = since
        queries.extend(
            [
                ("issues", "/issues", issues),
                ("releases", "/releases", {}),
                ("tags", "/tags", {}),
            ]
        )
        seen = set()
        for surface, route, params in queries:
            for page, items in pages(surface, route, **params):
                rows = []
                for item in items:
                    try:
                        row = select(surface, item)
                    except (KeyError, ValueError, TypeError, IndexError):
                        warnings.append(surface.upper() + "_INVALID_RECORD")
                        continue
                    identity = (
                        row["kind"],
                        row.get("id", row.get("ref", row.get("sha"))),
                    )
                    if identity in seen:
                        warnings.append(surface.upper() + "_PAGINATION_GAP")
                        continue
                    seen.add(identity)
                    rows.append(row)
                save(f"{surface}-{page}", rows)
        warnings = sorted(set(warnings))
        save(
            "repository",
            [
                {
                    "kind": "repository",
                    "name": current,
                    "source": source,
                    "branch": branch,
                    "revision": head,
                    "visibility": visibility,
                    "state": "partial" if warnings else "complete",
                }
            ],
        )
        save(
            "selection",
            [{"issues_since": since, "pages": limit, "page_size": PAGE_SIZE}],
        )
        return CaptureEnvelope(
            provider="github",
            source_type="github",
            canonical_identifier=source,
            canonical_url=f"https://github.com/{current}",
            captured_at=started,
            strategy=self.name,
            response_units=units,
            safe_metadata={
                "capture_complete": not warnings,
                "previous_bundle_sha256": parent.digest if parent else None,
            },
            warnings=warnings,
        )
