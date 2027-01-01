"""Explicit authoring and inspection of a private continuation draft."""

from pathlib import Path
from typing import Annotated

import typer

from mindcap import MindcapApplication
from mindcap.contracts import BootstrapCommand, CheckBootstrapCommand
from mindcap.core.errors import MindcapError
from mindcap_cli.runtime import DiagnosticTyper, fail

app = DiagnosticTyper(no_args_is_help=True, help="Prepare private continuation drafts.")


def _run(command: BootstrapCommand | CheckBootstrapCommand) -> None:
    try:
        receipt = MindcapApplication.default().continuation(command)
    except MindcapError as error:
        fail(error)
    typer.echo(receipt.model_dump_json())


@app.command()
def build(
    archive: Path,
    state: Annotated[Path, typer.Option("--state", help="Reviewed state JSON.")],
    output: Annotated[Path, typer.Option("--output", help="New private ZIP path.")],
) -> None:
    """Add both bootstrap views to a copy of a v3.2.3 draft."""
    _run(BootstrapCommand(archive=archive, state=state, output=output))


@app.command()
def verify(
    archive: Path,
    sha256: Annotated[
        str | None, typer.Option("--sha256", help="External ZIP digest.")
    ] = None,
) -> None:
    """Check the handoff or identify a knowledge-only archive."""
    try:
        command = CheckBootstrapCommand(archive=archive, expected_sha256=sha256)
    except ValueError:
        fail(ValueError("BOOTSTRAP_DIGEST"))
    _run(command)
