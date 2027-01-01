# Continuation pilot v1

**Decision — revise.** The explicit state passed four more tasks than the
stock selector, with no new safety errors. It used more input tokens on
every task. The lower-cost hypothesis failed the [frozen rule](protocol.md).
Keep the [archive capability](../../docs/continuation.md) optional. Next,
test a smaller representation on newly frozen tasks while preserving
provenance, uncertainty and replacement history.

| Condition | Tasks passed | Checks passed | Violations | Stale uses | Wrong files | Asked | Mean tokens | Mean items read | Median prep |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Prompt alone | 5/10 | 20/30 | 0 | 0 | 0 | 10 | 8.1 | 0 | 1.90 µs |
| Recent and relevant turns | 6/10 | 22/30 | 2 | 2 | 1 | 5 | 143.0 | 5.0 | 13.60 µs |
| Explicit state | 10/10 | 30/30 | 0 | 0 | 0 | 5 | 204.6 | 4.7 | 129.87 µs |

Each task started with two in-memory JSON files. The same deterministic
editor received only the selected context and prompt. Asking was correct
in five cases. The prompt-only editor asked every time and completed no
edits. The stock selector lost a target, retained a superseded format,
missed a stop instruction and chose an old destination. Error categories
overlap. Against stock the candidate won four pairs, tied six and lost
none. Its added median preparation cost was about 116 µs. The average
token increase was 61.6, or 43.1%.

All 30 attempts completed. No exclusions or retries occurred. Incorrect
actions remain completed observations with zero outcome credit. The
agent used manual annotations shared across arms. The candidate received
the structured fact projection, excluding the Markdown wrapper. Tokens
measure exact serialized input with o200k_base. Provider cache and billing
were inapplicable. Extraction time and human corrections were unmeasured.
These ten purposive cases support only a retention test. Live model
behavior, extraction quality and population uncertainty remain unknown.

## Evidence

- [Frozen tasks](tasks.json) and [protocol](protocol.md) at [c6eeb7c](https://github.com/egohygiene/mindcap/commit/c6eeb7cbacbaa7cbd436d24e5210dedd75ee7d2a)
- [Runner](pilot.py) at [a070bef](https://github.com/egohygiene/mindcap/commit/a070beffe35557899e10ba8da37e23d4d5eb9d70)
- [Inputs, transcripts, outputs, checks, errors and timing samples](results/transcripts.json)
- [Paired decision](results/decision.json) · [Run log](results/runs.json) · [Bound claim](results/claim.json)
- [Observatory report](results/comparison.md) · [Machine-readable comparison](results/comparison.json)

The [Observatory #14 renderer](https://github.com/egohygiene/observatory/blob/0b5ed7b4c991c0ec3eac0db612119a392e4f9665/src/observatory/benchmarks.py)
reports each condition against the prompt-only baseline. The decision
above compares the candidate directly with stock. The renderer was run
locally on this public synthetic evidence. No external publishing service
is needed.

## Reproduce

From the Mindcap checkout with Python 3.12 and development dependencies
installed, replay the saved evidence without a network, Node or a model.

```sh
python -m pytest -q tests/test_continuation.py tests/test_continuation_pilot.py
```

For new measurements use a clean checkout and an unused output path.
Node supplies the tokenizer only. Install its locked dependency before
going offline. Times, dates and the recorded checkout revision will vary.

```sh
npm ci --prefix experiments/continuation --ignore-scripts --no-audit --no-fund
python -m experiments.continuation.pilot .cache/new-continuation-run
```

The runner verifies the frozen protocol and task digests. Keep all new
results separately. The original claim binds the immutable run-log commit.
To regenerate the comparison without changing the originals, set
`observatory` to a checkout of the renderer revision linked above.

```sh
report="$(mktemp -d)"
cp experiments/continuation/results/claim.json experiments/continuation/results/runs.json "$report/"
PYTHONPATH="$observatory/src" python -m observatory.benchmarks "$report" --as-of 2027-01-01T16:12:28Z
cmp "$report/comparison.json" experiments/continuation/results/comparison.json
cmp "$report/comparison.md" experiments/continuation/results/comparison.md
```

Set `mindgarden` to a checkout of the [consumer pin](https://github.com/egohygiene/mindgarden/tree/f753be65637006d16b48a7aa367e940b25f0f988)
to exercise the separate archived-source adapter boundary. Use only the
included synthetic examples.

```sh
PYTHONPATH="$mindgarden/src:$mindgarden" python -B experiments/continuation/check_mindgarden.py
```
