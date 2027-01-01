"""Candidate continuation state. The caller authors every claim and reference."""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import Annotated, Any, Literal, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from mindcap.contracts.source_bundle import Digest, portable_member
from mindcap.core.hashing import canonical_json_bytes, sha256_bytes


def _line(value: str) -> str:
    if not value.strip() or any(
        unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in value
    ):
        raise ValueError("Expected a single visible line.")
    return value


Line = Annotated[str, Field(min_length=1, max_length=1024), AfterValidator(_line)]
Key = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")]


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class Reference(_Record):
    member: Annotated[Line, AfterValidator(portable_member)]
    sha256: Digest
    turn: Line | None = None


class Fact(_Record):
    id: Key
    key: Key
    kind: Literal[
        "goal",
        "success",
        "constraint",
        "exclusion",
        "decision",
        "current",
        "completed",
        "question",
        "risk",
        "artifact",
        "next",
    ]
    status: Literal[
        "confirmed", "proposed", "uncertain", "conflicting", "open", "withheld"
    ]
    value: Line | None
    rationale: Line | None = None
    evidence: Reference
    expires_at: AwareDatetime | None = None
    supersedes: tuple[Key, ...] = Field(default=(), max_length=64)

    @model_validator(mode="after")
    def check_status(self) -> Self:
        if self.status == "withheld":
            if self.value is not None or self.rationale is not None:
                raise ValueError("Remove withheld material before packaging.")
        elif self.value is None or (self.kind == "decision" and self.rationale is None):
            raise ValueError("Supply a summary and the rationale for each decision.")
        if self.supersedes and self.status != "confirmed":
            raise ValueError("Only a confirmed replacement can retire a fact.")
        if self.kind in {"next", "question", "risk"} and self.status == "confirmed":
            raise ValueError("Open questions, risks and suggestions need review.")
        return self


class ContinuationState(_Record):
    schema_: Literal["mindcap.continuation-state/v1-draft"] = Field(alias="schema")
    archive_id: Line
    archive_revision: int = Field(strict=True, ge=1)
    as_of: AwareDatetime
    purpose: Line
    scope: Line
    facts: tuple[Fact, ...] = Field(min_length=1, max_length=64)

    @model_validator(mode="after")
    def check_history(self) -> Self:
        seen: dict[str, Fact] = {}
        kinds: dict[str, str] = {}
        for fact in self.facts:
            if (
                fact.id in seen
                or kinds.setdefault(fact.key, fact.kind) != fact.kind
                or len(set(fact.supersedes)) != len(fact.supersedes)
                or any(
                    old not in seen or seen[old].key != fact.key
                    for old in fact.supersedes
                )
            ):
                raise ValueError(
                    "Require distinct IDs and earlier same-key references."
                )
            seen[fact.id] = fact
        return self

    def records(self) -> list[dict[str, Any]]:
        """Resolve once for both outputs. Expiry never revives a retired entry."""
        retired = {old for fact in self.facts for old in fact.supersedes}
        statuses: dict[str, str] = {}
        values: dict[str, set[str | None]] = {}
        blocked = set()
        for fact in self.facts:
            if fact.id in retired:
                status = "superseded"
            elif fact.expires_at is not None and fact.expires_at <= self.as_of:
                status = "expired"
            else:
                status = fact.status
            statuses[fact.id] = status
            if status == "confirmed":
                values.setdefault(fact.key, set()).add(fact.value)
            elif status in {"conflicting", "withheld"}:
                blocked.add(fact.key)
        result = []
        for fact in self.facts:
            status = statuses[fact.id]
            if status == "confirmed" and (
                fact.key in blocked or len(values[fact.key]) != 1
            ):
                status = "conflicting"
            item = fact.model_dump(mode="json", exclude={"evidence"}, exclude_none=True)
            if not fact.supersedes:
                del item["supersedes"]
            item["status"] = status
            # The compact view has internal provenance labels only. Path and
            # provider turn identifiers belong exclusively in the private view.
            item["source"] = sha256_bytes(
                canonical_json_bytes(fact.evidence.model_dump())
            )[:16]
            result.append(item)
        return result


class BootstrapCommand(_Record):
    archive: Path
    state: Path
    output: Path


class CheckBootstrapCommand(_Record):
    archive: Path
    expected_sha256: Digest | None = None


class BootstrapReceipt(_Record):
    mode: Literal["knowledge-only", "continuation"]
    sha256: Digest
    size_bytes: int
    inventory_checked: bool
    facts: int
