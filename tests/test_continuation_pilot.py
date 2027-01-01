"""Replay the public observations without Node, a model, network or a new clock."""

import json
import random
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "experiments/continuation/results"


@pytest.fixture
def pilot(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT))
    from experiments.continuation import pilot

    return pilot


def read(name):
    return json.loads((RESULTS / name).read_bytes())


def test_frozen_assignments_and_exact_inputs_reproduce_every_outcome(pilot):
    evidence = read("transcripts.json")
    env = evidence["environment"]
    assert env["freeze"] == pilot.FREEZE
    trials = evidence["trials"]
    tasks = pilot.frozen_tasks()
    observations = read("runs.json")
    assert len(trials) == len(observations["runs"]) == len(tasks) * 3
    for index, task in enumerate(tasks):
        seed = 3100 + index
        order = list(pilot.CONDITIONS)
        random.Random(seed).shuffle(order)
        for offset, arm in enumerate(order):
            pos = index * 3 + offset
            trial = trials[pos]
            assert (trial["seed"], trial["task"], trial["condition"]) == (
                seed,
                task["id"],
                arm,
            )
            supplied = pilot.select(task["prompt"], pilot.annotate(task["turns"]), arm)
            assert trial["input"] == supplied.decode()
            assert trial["output"] == pilot.agent(supplied)
            assert trial["outcomes"] == pilot.score(task, trial["output"])
            assert len(trial["elapsed_ns"]) == 9
            assert trial["outcomes"]["human_corrections"] is None
            assert pilot.observation(trial, env) == observations["runs"][pos]
    decision = pilot.summarize(trials, [task["id"] for task in tasks])
    assert decision == read("decision.json")
    assert decision["decision"] == "revise"
    assert (
        decision["totals"]["experimental"]["mean_tokens"]
        > decision["totals"]["stock"]["mean_tokens"]
    )


def test_observatory_binding_and_pairing(pilot):
    from experiments.continuation.claim import claim

    receipt = read("claim.json")
    (evidence,) = receipt["evidence"]
    commit = evidence["reference"]["locator"].split("/blob/")[1].split("/")[0]
    assert receipt == claim(RESULTS, commit)
    report = read("comparison.json")
    assert report["schema"] == "observatory.benchmark-comparison/v1"
    assert report["claim"]["state"] == "measured"
    assert report["claim"]["sha256"] == pilot.digest(
        (RESULTS / "runs.json").read_bytes()
    )
    recorded = read("runs.json")["runs"]
    assert len(report["runs"]) == len(recorded)
    for raw, projected in zip(recorded, report["runs"], strict=True):
        assert raw["id"] == projected["id"]
        for key, cell in raw["values"].items():
            assert projected["values"][key] == {**cell, "declared": cell["state"]}
        assert raw["values"]["cache_hits"] == {"state": "not-applicable", "value": None}


def test_decision_requires_complete_pairs_and_rejects_new_safety_errors(pilot):
    tasks = [task["id"] for task in pilot.frozen_tasks()]
    trials = read("transcripts.json")["trials"]
    assert pilot.summarize(trials[:-1], tasks)["decision"] == "reject"
    assert pilot.summarize([*trials, trials[0]], tasks)["decision"] == "reject"
    shorter = deepcopy(trials)
    for trial in shorter:
        if trial["condition"] == "experimental":
            trial["tokens"] = 1
    assert pilot.summarize(shorter, tasks)["decision"] == "keep"
    sample = next(
        t
        for t in shorter
        if t["condition"] == "experimental" and t["task"] == "recent-format"
    )
    sample["outcomes"]["stale"] = 1
    assert pilot.summarize(shorter, tasks)["decision"] == "reject"


def test_stock_deterministic_order_and_candidate_failure_visibility(pilot):
    turns = pilot.annotate([[t] for t in ["same", "same", "same", "a", "b", "c", "d"]])
    assert pilot.stock("same", turns) == turns[1:]
    case = {"id": "synthetic", "prompt": "same"}
    failure = pilot.attempt(case, turns, "experimental", 42)
    assert failure["status"] == "failed"
    assert "outcomes" not in failure and failure["error_type"] == "ValidationError"


def test_no_proposed_or_expired_action_can_override_unresolved_conflict(pilot):
    records = pilot.annotate(
        [
            ["Target", "target", "config/preview.json"],
            ["Set", "setting", "theme"],
            ["Choose", "choice", "red"],
            ["Later", "choice", "blue", {"replaces": 3, "expires_at": pilot.AS_OF}],
            ["Suggestion", "choice", "amber", {"status": "proposed"}],
            ["Conflict", "choice", "green", {"status": "conflicting"}],
            ["Gate", "gate", "edit"],
        ]
    )
    context = pilot.contract(records)
    assert [item["status"] for item in context[2:6]] == [
        "superseded",
        "expired",
        "proposed",
        "conflicting",
    ]
    assert [r["id"] for r in context] == [r["id"] for r in records]
    assert len({r["source"] for r in context}) == len(records)
    assert (
        pilot.agent(pilot.select("Continue", records, "experimental"))["action"]
        == "ask"
    )
