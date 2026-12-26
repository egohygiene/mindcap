"""Read one explicit Netscape export without profile discovery or URL access."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, NoReturn
from urllib.parse import urlsplit

from mindcap.core.errors import InvalidSourceError, NormalizationError
from mindcap.core.hashing import sha256_bytes
from mindcap.core.models import CaptureEnvelope, CaptureRequest, RawResponseUnit

FORMAT = "netscape-html"


class BookmarkHTMLStrategy:
    name = FORMAT

    def capture(self, request: CaptureRequest) -> CaptureEnvelope:
        source = (request.source or "").strip()
        if (
            source.lower() in {"", "auto", "local"}
            or request.options.get("profiles")
            or request.options.get("user_data_dirs")
        ):
            raise InvalidSourceError(
                "Select one local bookmark HTML export without profile selectors."
            )
        path = Path(os.path.expandvars(source)).expanduser()
        try:
            if not path.is_file():
                raise InvalidSourceError("Expected a regular bookmark export file.")
            body = path.read_bytes()
        except OSError as error:
            raise InvalidSourceError("Cannot read bookmark export file.") from error

        evidence = {"source_format": FORMAT, "sha256": sha256_bytes(body)}
        return CaptureEnvelope(
            provider="chrome-bookmarks",
            source_type="bookmark-collection",
            canonical_identifier=request.canonical_identifier,
            canonical_url=None,
            captured_at=datetime.now(UTC),
            strategy=self.name,
            response_units=[
                RawResponseUnit(
                    unit_id="bookmarks-export",
                    sequence=0,
                    media_type="text/html",
                    body=body,
                    safe_metadata=evidence,
                )
            ],
            safe_metadata=evidence,
            warnings=[],
        )


def _timestamp(raw: str | None, field: str) -> dict[str, str | None]:
    value = warning = None
    status = "missing"
    if raw is not None:
        try:
            if not raw.isascii() or not raw.isdecimal():
                raise ValueError
            stamp = datetime.fromtimestamp(int(raw), UTC)
            value = stamp.isoformat().replace("+00:00", "Z")
            status = "valid"
        except (ValueError, OverflowError, OSError):
            status = "invalid"
            warning = f"Invalid Unix seconds in {field}."
    return {
        field: value,
        field + "_raw": raw,
        field + "_status": status,
        field + "_warning": warning,
    }


class _ExportParser(HTMLParser):
    """Require a single balanced DL and an explicit list for each folder."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.bookmarks: list[dict[str, Any]] = []
        self.folders: list[dict[str, Any]] = []
        self.warnings: list[str] = []
        self.path: list[str] = []
        self.positions: list[int] = []
        self.pending_folder: str | None = None
        self.tag: str | None = None
        self.attrs: dict[str, str | None] = {}
        self.parts: list[str] = []
        self.finished = False
        self.awaiting_entry = False

    def fail(self, reason: str) -> NoReturn:
        raise NormalizationError(f"Bookmark HTML at line {self.getpos()[0]}: {reason}.")

    def handle_decl(self, decl: str) -> None:
        if decl.lower().split() != ["doctype", "netscape-bookmark-file-1"]:
            self.fail("unsupported document type")

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.tag:
            self.fail("unexpected markup inside a title")
        if self.awaiting_entry and tag not in {"a", "h3"}:
            self.fail("missing bookmark entry")
        if tag == "dl":
            if len(self.positions) >= 128:
                self.fail("unsupported folder depth")
            if self.finished:
                self.fail("multiple root lists")
            if self.positions:
                if self.pending_folder is None:
                    self.fail("nested list without a folder")
                self.path.append(self.pending_folder)
                self.pending_folder = None
            self.positions.append(0)
        elif tag in {"a", "h3"}:
            if not self.positions or self.pending_folder is not None:
                self.fail("entry outside a list or missing folder contents")
            self.tag = tag
            self.awaiting_entry = False
            self.parts = []
            self.attrs = dict(attrs)
            if len(attrs) != len(self.attrs):
                self.fail("ambiguous duplicate attributes")
        elif tag in {"title", "h1"} and not self.positions and not self.finished:
            self.tag = tag
        elif tag == "dt":
            self.awaiting_entry = True
            if not self.positions or self.pending_folder is not None:
                self.fail("unexpected item delimiter")
        elif tag not in {"p", "html", "head", "meta", "body"}:
            self.fail("unsupported element")

    def handle_data(self, data: str) -> None:
        if self.tag in {"a", "h3"}:
            self.parts.append(data)
        elif self.tag is None and data.strip():
            self.fail("unexpected text outside an entry")

    def handle_endtag(self, tag: str) -> None:
        if self.awaiting_entry:
            self.fail("missing bookmark entry")
        if self.tag:
            if self.tag != tag:
                self.fail("unbalanced entry")
            if tag in {"a", "h3"}:
                self._record(tag, "".join(self.parts))
            self.tag = None
        elif tag == "dl":
            if not self.positions or self.pending_folder is not None:
                self.fail("unbalanced folder list")
            self.positions.pop()
            if self.positions:
                self.path.pop()
            else:
                self.finished = True
        elif tag not in {"dt", "p", "html", "head", "body"}:
            self.fail("unexpected closing tag")

    def _record(self, tag: str, title: str) -> None:
        record: dict[str, Any] = {
            "schema_version": "mindcap.normalized-bookmark/v0.1",
            "source_provider": "chrome-bookmarks",
            "source_format": FORMAT,
            "browser": None,
            "browser_channel": None,
            "profile_id": None,
            "profile_name": None,
            "profile_directory": None,
            "source_guid": None,
            "source_node_id": None,
            "root_kind": "export",
            "source_root": "export",
            "folder_path": list(self.path),
            "position": self.positions[-1],
            "source_order": len(self.bookmarks) + len(self.folders),
            "title": title,
            "attributes": self.attrs,
        }
        self.positions[-1] += 1
        for key, field in (
            ("add_date", "date_added"),
            ("last_modified", "date_modified"),
            ("last_visit", "date_last_used"),
        ):
            stamp = _timestamp(self.attrs.get(key), field)
            if warning := stamp[field + "_warning"]:
                self.warnings.append(f"Entry {record['source_order']}: {warning}")
            record.update(stamp)
        if tag == "h3":
            self.pending_folder = title
            self.folders.append({**record, "record_type": "folder"})
            return
        url = self.attrs.get("href")
        if not url or not url.strip():
            self.fail("missing bookmark URL")
        try:
            scheme = urlsplit(url).scheme
        except ValueError:
            self.fail("malformed bookmark URL")
        self.bookmarks.append(
            {
                **record,
                "record_type": "bookmark",
                "url": url,
                "url_scheme": scheme or None,
            }
        )


def parse_export(body: bytes) -> _ExportParser:
    parser = _ExportParser()
    try:
        text = body.decode("utf-8-sig")
        if "\x00" in text:
            parser.fail("unexpected NUL")
        parser.feed(text)
        parser.close()
    except UnicodeDecodeError as error:
        raise NormalizationError("Expected UTF-8 bookmark HTML.") from error
    except (AssertionError, ValueError) as error:
        raise NormalizationError("Malformed bookmark HTML.") from error
    if not parser.finished or parser.tag or not parser.bookmarks:
        parser.fail("incomplete or empty bookmark export")
    return parser
