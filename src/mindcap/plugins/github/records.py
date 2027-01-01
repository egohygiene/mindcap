"""Allowlist source fields before retaining any page or normalizing identities."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any
from urllib.parse import quote

from mindcap.core.errors import InvalidSourceError
from mindcap.core.hashing import sha256_bytes

type Row = dict[str, Any]
PROFILE = "github-work-history/v1"
REPOSITORY = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_.-]{1,100}")


def repository(value: str) -> str:
    if not REPOSITORY.fullmatch(value) or value.split("/")[1] in {".", ".."}:
        raise InvalidSourceError("Select exactly one GitHub owner/repository.")
    return value


def positive(value: Any) -> int:
    if type(value) is not int or not 0 < value < 2**63:
        raise ValueError
    return value


def revision(value: str) -> str:
    if not re.fullmatch("[0-9a-f]{40}", value):
        raise ValueError
    return value


def timestamp(value: str) -> str:
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", value):
        raise ValueError
    datetime.fromisoformat(value)
    return value


def ref_name(value: str) -> str:
    if (
        not re.fullmatch(r"[\w./+@-]{1,200}", value)
        or ".." in value
        or value.startswith("/")
        or "//" in value
    ):
        raise ValueError
    return value


def _references(text: str | None) -> list[int]:
    # Only bare local references. Do not retain prose or third-party names.
    return sorted(
        {int(n) for n in re.findall(r"(?<![\w./-])#([1-9][0-9]{0,9})\b", text or "")}
    )[:32]


def select(surface: str, item: Row) -> Row:
    """Discard messages, emails, patches, titles, response URLs and auth state."""
    if surface == "tags":
        return {
            "kind": "tag",
            "ref": ref_name(item["name"]),
            "sha": revision(item["commit"]["sha"]),
        }
    result: Row
    if surface == "commits":
        commit = item["commit"]
        actor = item["author"]
        result = {
            "kind": "commit",
            "sha": revision(item["sha"]),
            "updated_at": timestamp(commit["committer"]["date"]),
            "references": _references(commit["message"]),
        }
    elif surface == "issues":
        actor = item["user"]
        state = item["state"]
        if state not in ("open", "closed"):
            raise ValueError
        is_pr = "pull_request" in item
        if is_pr and item["pull_request"]["merged_at"] is not None:
            timestamp(item["pull_request"]["merged_at"])
            if state != "closed":
                raise ValueError
            state = "merged"
        result = {
            "kind": "pull-request" if is_pr else "issue",
            "id": positive(item["id"]),
            "number": positive(item["number"]),
            "updated_at": timestamp(item["updated_at"]),
            "state": state,
            "references": _references(item["body"]) if is_pr else [],
        }
    elif surface == "releases":
        if item["draft"] is not False:
            raise ValueError
        actor = item["author"]
        result = {
            "kind": "release",
            "id": positive(item["id"]),
            "ref": ref_name(item["tag_name"]),
            "updated_at": timestamp(item["published_at"]),
        }
    else:
        raise ValueError
    result["actor_id"] = positive(actor["id"]) if actor is not None else None
    return result


def normalize(source: str, name: str, item: Row) -> Row:
    """Map the minimal page evidence to stable, repository-local units."""
    kind = item["kind"]
    base = f"https://github.com/{name}"
    if kind == "repository":
        identity, url = source, base
    elif kind == "commit":
        identity = item["sha"]
        url = f"{base}/commit/{identity}"
    elif kind == "tag":
        identity = sha256_bytes(item["ref"].encode())[:32]
        url = f"{base}/tree/{quote(item['ref'], safe='')}"
    elif kind == "release":
        identity = str(item["id"])
        url = f"{base}/releases/tag/{quote(item['ref'], safe='')}"
    else:
        identity = str(item["id"])
        route = "pull" if kind == "pull-request" else "issues"
        url = f"{base}/{route}/{item['number']}"
    return {
        **item,
        "id": identity,
        "repository": source,
        "url": url,
        "profile": PROFILE,
    }
