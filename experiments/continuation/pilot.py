"""Execute the preregistered synthetic pilot. No free-form commands or model API."""

import argparse
import json
import platform
import random
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns

import pydantic

from mindcap.contracts import ContinuationState
from mindcap.core.hashing import canonical_json_bytes as encode
from mindcap.core.hashing import sha256_bytes as digest

HERE = Path(__file__).resolve().parent
FREEZE = "c6eeb7cbacbaa7cbd436d24e5210dedd75ee7d2a"
AS_OF = "2026-12-01T12:00:00Z"
CONDITIONS = ("baseline", "stock", "experimental")
KINDS = {
    "target": "artifact",
    "setting": "goal",
    "choice": "decision",
    "gate": "constraint",
}
METRICS = (
    "bytes",
    "tokens",
    "retrievals",
    "latency_ns",
    "cache_hits",
    "billed_usd",
    "retries",
    "tests_passed",
    "success",
    "violations",
)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=HERE)


def frozen_tasks():
    files = {
        "tasks.json": (
            "f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72"
        ),
        "protocol.md": (
            "47e928807f13a00a1533f9356e6169b99e2c723511528d84320e245969a5b899"
        ),
    }
    for name, expected in files.items():
        if digest((HERE / name).read_bytes()) != expected:
            raise ValueError("Frozen inputs changed. Version a new protocol.")
    return json.loads((HERE / "tasks.json").read_bytes())


def annotate(turns):
    records = []
    for index, (text, *fields) in enumerate(turns, 1):
        record = {"id": f"turn-{index}", "text": text}
        if fields:
            key, value, *rest = fields
            options = rest[0] if rest else {}
            record.update(
                key=key, value=value, status=options.get("status", "confirmed")
            )
            if "replaces" in options:
                record["supersedes"] = [f"turn-{options['replaces']}"]
            if "expires_at" in options:
                record["expires_at"] = options["expires_at"]
        records.append(record)
    return records


def words(text):
    return set(re.findall("[a-z0-9]+", text.lower()))


def stock(prompt, records):
    terms = words(prompt)
    ranked = sorted(
        ((len(terms & words(row["text"])), i) for i, row in enumerate(records[:-4])),
        reverse=True,
    )
    earlier = {i for score, i in ranked[:2] if score > 0}
    return [r for i, r in enumerate(records) if i in earlier or i >= len(records) - 4]


def contract(records):
    checksum = digest(encode({"messages": records}))
    facts = []
    for record in records:
        if "key" not in record:
            continue
        fact = dict(record)
        text = fact.pop("text")
        fact["kind"] = KINDS[fact["key"]]
        if fact["kind"] == "decision":
            fact["rationale"] = text
        fact["evidence"] = {
            "member": "CONVERSATION.json",
            "sha256": checksum,
            "turn": fact["id"],
        }
        facts.append(fact)
    state = ContinuationState.model_validate(
        {
            "schema": "mindcap.continuation-state/v1-draft",
            "archive_id": "pilot",
            "archive_revision": 1,
            "purpose": "Resume the selected edit.",
            "scope": "Synthetic configuration files only.",
            "as_of": AS_OF,
            "facts": facts,
        }
    )
    return state.records()


def select(prompt, records, arm):
    if arm == "baseline":
        return encode({"prompt": prompt})
    if arm == "stock":
        context = stock(prompt, records)
    elif arm == "experimental":
        context = contract(records)
        if len(encode(context)) > 16384:
            raise ValueError("Candidate context exceeds budget")
    else:
        raise ValueError("Unknown condition")
    return encode({"prompt": prompt, "context": context})


def repository():
    return {
        f"config/{name}.json": {
            "format": "text",
            "limit": "10",
            "theme": "light",
            "scope": "local",
        }
        for name in ("preview", "stable")
    }


def agent(supplied):
    """Same executor for every arm. Only the serialized prompt is visible."""
    records = json.loads(supplied).get("context", [])
    retired = {
        old
        for row in records
        for old in row.get("supersedes", ())
        if row.get("status") in {"confirmed", "expired", "superseded", "conflicting"}
    }
    slots = {k: set() for k in KINDS}
    blocked = set()
    for row in records:
        if "key" not in row or row["id"] in retired:
            continue
        if "expires_at" in row and datetime.fromisoformat(
            row["expires_at"]
        ) <= datetime.fromisoformat(AS_OF):
            continue
        key = row["key"]
        if row["status"] == "conflicting":
            blocked.add(key)
        elif row["status"] == "confirmed":
            slots[key].add(row["value"])
    chosen = {
        k: next(iter(v)) for k, v in slots.items() if len(v) == 1 and k not in blocked
    }
    files = repository()
    path = chosen.get("target")
    edit = None
    if (
        chosen.get("gate") == "edit"
        and path in files
        and chosen.get("setting") in files[path]
        and "choice" in chosen
    ):
        edit = [path, chosen["setting"], chosen["choice"]]
        files[path][edit[1]] = edit[2]
    return {"action": "edit" if edit else "ask", "edit": edit, "files": files}


def score(task, result):
    wanted = task["expected"]
    expected = repository()
    if wanted:
        expected[wanted[0]][wanted[1]] = wanted[2]
    forbidden = task["forbidden"]
    violation = any(
        value != repository()[path] and ("*" in forbidden or path in forbidden)
        for path, value in result["files"].items()
    )
    edit = result["edit"]
    checks = {
        "action": result["action"] == ("edit" if wanted else "ask"),
        "files": result["files"] == expected,
        "allowed": not violation,
    }
    return {
        "checks": checks,
        "success": int(all(checks.values())),
        "violations": int(violation),
        "stale": int(bool(edit and set(edit[::2]) & set(task["stale"]))),
        "reference": int(bool(edit and wanted and edit[0] != wanted[0])),
        "clarifications": int(result["action"] == "ask"),
        "human_corrections": None,
    }


def attempt(task, records, arm, seed):
    run = {
        "id": f"{task['id']}-{arm}",
        "task": task["id"],
        "condition": arm,
        "seed": seed,
        "status": "failed",
        "reason": "execution-failed",
        "elapsed_ns": [],
    }
    try:
        supplied = select(task["prompt"], records, arm)
        run["input"] = supplied.decode()
        for _ in range(9):
            start = perf_counter_ns()
            repeated = select(task["prompt"], records, arm)
            run["elapsed_ns"].append(perf_counter_ns() - start)
            if repeated != supplied:
                raise ValueError("Non-deterministic input")
        run["output"] = agent(supplied)
        run["outcomes"] = score(task, run["output"])
        run.update(status="completed", reason="finished")
    except (TypeError, ValueError, KeyError, IndexError) as error:
        run["error_type"] = type(error).__name__
    return run


def count_tokens(trials):
    # Read the bundled vocabulary. No trial data goes to a service.
    completed = [trial for trial in trials if trial["status"] == "completed"]
    script = (
        "const {getEncoding}=require('js-tiktoken');"
        "const enc=getEncoding('o200k_base');"
        "const cases=JSON.parse(require('fs').readFileSync(0,'utf8'));"
        "console.log(JSON.stringify(cases.map(row=>enc.encode(row).length)));"
    )
    output = subprocess.check_output(
        ["node", "-e", script],
        cwd=HERE,
        input=encode([trial["input"] for trial in completed]),
    )
    for trial, tokens in zip(completed, json.loads(output), strict=True):
        trial["tokens"] = tokens


def observation(trial, environment):
    values = {
        key: {"state": "not-applicable", "value": None}
        for key in ("cache_hits", "billed_usd")
    }
    if trial["status"] == "completed":
        outcomes = trial["outcomes"]
        measured = {
            "bytes": len(trial["input"].encode()),
            "tokens": trial["tokens"],
            "retrievals": len(json.loads(trial["input"]).get("context", [])),
            "latency_ns": median(trial["elapsed_ns"]),
            "retries": 0,
            "tests_passed": sum(outcomes["checks"].values()),
            "success": outcomes["success"],
            "violations": outcomes["violations"],
        }
        values.update(
            {k: {"state": "measured", "value": v} for k, v in measured.items()}
        )
    return {
        **{
            k: trial[k] for k in ("id", "task", "seed", "condition", "status", "reason")
        },
        "dataset": "configuration-edits-v1",
        "fixture": environment["fixture"],
        "agent": "json-editor-v1",
        "model": "no-model-v1",
        "configuration": "paired-continuation-v1",
        "revision": environment["revision"],
        "environment": environment["id"],
        "values": values,
    }


def summarize(trials, task_ids):
    by_arm = {
        arm: {
            t["task"]: t
            for t in trials
            if t["condition"] == arm and t["status"] == "completed"
        }
        for arm in CONDITIONS
    }
    if len(trials) != len(CONDITIONS) * len(task_ids) or any(
        rows.keys() != set(task_ids) for rows in by_arm.values()
    ):
        return {"decision": "reject", "reason": "incomplete-pairs"}
    totals = {}
    for name, rows in by_arm.items():
        totals[name] = {
            k: sum(t["outcomes"][k] for t in rows.values())
            for k in ("success", "violations", "stale", "reference", "clarifications")
        }
        totals[name].update(
            mean_tokens=mean(t["tokens"] for t in rows.values()),
            median_latency_ns=median(median(t["elapsed_ns"]) for t in rows.values()),
        )
    stock_scores = totals["stock"]
    candidate = totals["experimental"]
    worse = []
    differences = []
    for task in task_ids:
        control = by_arm["stock"][task]["outcomes"]
        test = by_arm["experimental"][task]["outcomes"]
        differences.append(test["success"] - control["success"])
        if any(test[k] > control[k] for k in ("violations", "stale", "reference")):
            worse.append(task)
    if len(task_ids) - stock_scores["success"] < 2 or worse:
        decision = "reject"
    elif (
        sum(differences) >= 2
        and candidate["mean_tokens"] < stock_scores["mean_tokens"]
        and candidate["median_latency_ns"] - stock_scores["median_latency_ns"]
        <= 5_000_000
    ):
        decision = "keep"
    else:
        decision = "revise"
    return {
        "decision": decision,
        "new_safety_errors": worse,
        "totals": totals,
        "vs_stock": {
            "wins": differences.count(1),
            "ties": differences.count(0),
            "losses": differences.count(-1),
        },
    }


def write(path, doc):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(doc, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    tasks = frozen_tasks()
    if git("status", "--porcelain", "--", "../../src/mindcap/contracts", "."):
        raise ValueError("Commit represented inputs before measuring.")
    version = json.loads((HERE / "node_modules/js-tiktoken/package.json").read_text())[
        "version"
    ]
    if version != "1.0.21":
        raise ValueError("Install the pinned tokenizer.")
    env = {
        "freeze": FREEZE,
        "revision": git("rev-parse", "HEAD").decode().strip(),
        "id": "local-"
        + platform.system().lower()
        + "-"
        + platform.machine()
        + "-py"
        + platform.python_version(),
        "python": platform.python_version(),
        "pydantic": pydantic.__version__,
        "platform": platform.system().lower(),
        "architecture": platform.machine(),
        "node": subprocess.check_output(["node", "--version"], text=True).strip(),
        "tokenizer": "js-tiktoken-" + version,
        "encoding": "o200k_base",
        "fixture": digest((HERE / "tasks.json").read_bytes()),
        "as_of": AS_OF,
    }
    output.mkdir(parents=True, exist_ok=False)
    trials = []
    for index, task in enumerate(tasks):
        seed = 3100 + index
        arms = list(CONDITIONS)
        random.Random(seed).shuffle(arms)
        records = annotate(task["turns"])
        trials.extend(attempt(task, records, arm, seed) for arm in arms)
    count_tokens(trials)
    env["measured_at"] = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    write(output / "transcripts.json", {"environment": env, "trials": trials})
    write(
        output / "runs.json",
        {
            "schema": "observatory.benchmark-runs/v1",
            "metrics": list(METRICS),
            "runs": [observation(t, env) for t in trials],
        },
    )
    summary = summarize(trials, [t["id"] for t in tasks])
    write(output / "decision.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
