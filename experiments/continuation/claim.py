"""Bind the recorded run log to an immutable source revision for Observatory."""

import json
from datetime import datetime, timedelta
from pathlib import Path
from statistics import mean

from .pilot import HERE, digest, git, write


def source(name, file):
    return {
        "id": name,
        "version": "1.0.0",
        "sha256": digest((HERE / file).read_bytes()),
    }


def claim(folder: Path, evidence_revision: str):
    log = (folder / "runs.json").read_bytes()
    transcript = json.loads((folder / "transcripts.json").read_bytes())
    env = transcript["environment"]
    runs = json.loads(log)["runs"]
    measured = [
        r["values"]["success"]["value"]
        for r in runs
        if r["condition"] == "experimental" and r["status"] == "completed"
    ]
    when = env["measured_at"]
    fixture = source("synthetic-edits", "tasks.json")
    if env["fixture"] != fixture["sha256"] or any(
        r["revision"] != env["revision"] for r in runs
    ):
        raise ValueError("Run provenance differs from the selected experiment.")

    def until(days):
        return (datetime.fromisoformat(when) + timedelta(days=days)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )

    url = f"https://github.com/egohygiene/mindcap/blob/{evidence_revision}/experiments/continuation/results/runs.json"
    return {
        "schema": "egohygiene.claim-provenance/v1",
        "version": "1.0.0-alpha.1",
        "id": "benchmark.continuation-v1",
        "kind": "benchmark",
        "state": "measured",
        "visibility": "public",
        "subject": {
            "id": "mindcap",
            "repository": "egohygiene/mindcap",
            "component": "continuation",
            "revision": env["revision"],
            "tag": None,
            "released_version": None,
        },
        "statement": "Candidate success on the synthetic configuration checks.",
        "environment": {
            "id": env["id"],
            "architecture": env["architecture"],
            "platform": env["platform"],
            "runtime": {"id": "python", "version": env["python"]},
            "dependencies": [source("tokenizer-lock", "package-lock.json")],
        },
        "procedure": {
            "id": "paired-continuation",
            "version": "1.0.0",
            "kind": "command",
            "command": [
                "python",
                "-m",
                "experiments.continuation.pilot",
                "experiments/continuation/results",
            ],
            "configuration": source("protocol", "protocol.md"),
            "dataset": fixture,
            "task": source("pilot", "pilot.py"),
            "fixture": fixture,
            "seed": 3100,
        },
        "measurement": {
            "metric": "success",
            "definition": "All three checks passed in the experimental condition.",
            "unit": "fraction",
            "aggregation": "mean",
            "sample_count": len(measured),
            "value": mean(measured),
            "uncertainty": None,
        },
        "evidence": [
            {
                "id": "run-log",
                "reference": {"access": "public", "locator": url},
                "sha256": digest(log),
                "captured_at": when,
                "retained_until": until(365),
            }
        ],
        "verification": {
            "at": when,
            "responsible": "local-pilot",
            "method": "measurement",
            "evidence_ids": ["run-log"],
        },
        "valid_until": until(90),
        "superseded_by": None,
        "limitations": ["Ten purposive tasks with no model or population inference."],
        "exclusions": [
            "Network, extraction quality, provider billing and human intervention."
        ],
        "confounders": [
            "Annotated synthetic inputs, one host, runtime warmup and scheduling."
        ],
    }


if __name__ == "__main__":
    folder = HERE / "results"
    revision = (
        git("log", "-1", "--format=%H", "--", "results/runs.json").decode().strip()
    )
    for name in ("runs.json", "transcripts.json", "decision.json"):
        expected = git("show", f"{revision}:experiments/continuation/results/{name}")
        if expected != (folder / name).read_bytes():
            raise ValueError("Commit evidence before binding the claim.")
    write(folder / "claim.json", claim(folder, revision))
