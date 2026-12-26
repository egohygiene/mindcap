"""Offline comparison for #45. The dataset is invented, never sent or fetched."""

import json
from datetime import UTC, datetime
from html.parser import HTMLParser
from io import BytesIO
from zipfile import ZipFile

import pytest

from mindcap.contracts.source_bundle import (
    MANIFEST,
    CapturedSourceBundle,
    HandoffUnit,
    Producer,
    build_source_bundle,
)
from mindcap.core.hashing import sha256_bytes

URL = "https://example.invalid/guide"
HTML = b"<main>Read the guide</main>\r\n"
DATASET = b'[{"url":"https://example.invalid/guide","text":"Read the guide"}]'
TIME = datetime(2026, 1, 1, tzinfo=UTC)
SOURCE = "url:" + sha256_bytes(URL.encode())


class SinglePage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text = ""

    def handle_data(self, data):
        self.text += data


def example(dataset=None, *, interrupted=False):
    if dataset is None:
        raw, member = HTML, "raw/page.html"
        page = SinglePage()
        page.feed(raw.decode())
        text = page.text.strip()
    else:
        raw, member = dataset, "raw/dataset.json"
        rows = json.loads(raw)
        if len(rows) != 1 or rows[0].get("url") != URL or not rows[0].get("text"):
            raise ValueError("NO_VERIFIED_CAPTURE")
        text = rows[0]["text"]
    normalized = "units/guide.txt"
    content = build_source_bundle(
        source_id=SOURCE,
        source_type="synthetic-public-page",
        producer=Producer(version="0.1.0", revision="a" * 40),
        captured_at=TIME,
        status="partial" if interrupted else "complete",
        warnings=("RUN_INTERRUPTED",) if interrupted else (),
        files={member: raw, normalized: text.encode()},
        normalized_members={normalized},
        units=(
            HandoffUnit(
                identity=SOURCE,
                identity_basis="observed",
                member=normalized,
                media_type="text/plain",
                locators=(URL,),
                original_members=(member,),
            ),
        ),
    )
    with ZipFile(BytesIO(content)) as archive:
        bundle = CapturedSourceBundle.model_validate_json(archive.read(MANIFEST))
        assert bundle.captured_at == TIME and bundle.source_id == SOURCE
        assert bundle.sensitivity == "private" and not bundle.capabilities.remote_fetch
        assert bundle.units[0].original_members == (member,)
        assert archive.read(member) == raw
        for artifact in bundle.artifacts:
            assert artifact.sha256 == sha256_bytes(archive.read(artifact.path))
        return bundle, archive.read(normalized)


def test_equivalent_text_does_not_prove_original_html_fidelity():
    manual, local = example()
    export, hosted = example(DATASET)
    assert local == hosted == b"Read the guide"
    assert export.status == manual.status == "complete"
    assert export.units[0].identity == manual.units[0].identity
    assert export.units[0].original_members != manual.units[0].original_members
    assert sha256_bytes(HTML) != sha256_bytes(DATASET)


def test_interrupted_export_preserves_partial_evidence():
    export, _ = example(DATASET, interrupted=True)
    assert export.status == "partial"
    assert export.warnings == ("RUN_INTERRUPTED",)


@pytest.mark.parametrize("dataset", [b"[]", b'[{"url":"other","text":"ok"}]', b"[{}]"])
def test_empty_or_unrelated_result_cannot_be_reported_as_complete(dataset):
    with pytest.raises(ValueError, match="NO_VERIFIED_CAPTURE"):
        example(dataset)
