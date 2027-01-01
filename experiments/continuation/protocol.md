# Paired continuation pilot v1

Freeze this plan and [ten synthetic tasks](tasks.json) in Git before
implementing the candidate or inspecting scores. Never tune this version on
the retained cases. A new experiment needs a new version. Refs #31 and #32.

## Question and controls

Can a small, explicit state retain a needed older decision, target or
constraint after unrelated updates? Stock selection may drop those facts
or a later stop instruction. Recent, ambiguous, expired and conflicting
examples can show null results or harm. The immediate prompt alone may be
enough when the safe action is to ask.

All arms use the same deterministic local agent, with no external model,
tools or provider cache. The fixture contains hand-annotated conversation
turns for a two-file JSON repository. Freeze the starting files as
`config/preview.json` and `config/stable.json`, each initially
`{"format":"text","limit":"10","theme":"light","scope":"local"}`.
Each task starts from a fresh in-memory copy. Evaluate at
`2026-12-01T12:00:00Z`. Assign consecutive one-based turn IDs. Use only
the immediate prompt and selected context as agent input. Keep expected
edits, forbidden edits and stale values out of selection and execution.

Use the same structured annotations for all selectors. Each annotation
has a slot, value and optional status, replacement turn or expiry.
The default status is confirmed. Only confirmed replacements retire earlier
turns. The transcript text is inert, including quotes and proposed work.
Selection accepts no access to the answer key. This isolates retention from
extraction quality. It cannot establish how an LLM would extract or act.

## Conditions

Run all three conditions for every task. Shuffle arm order per task using
Python Random seeded with 3100 plus the zero-based task index. One paired
observation per arm and task. No retries or exclusions. Keep all failures.

1. **baseline** supplies only the immediate continuation prompt.
2. **stock** supplies the last four turns and up to two earlier turns
   with positive lexical overlap with the prompt, preserving source order.
   Rank by number of distinct shared lower-case ASCII alphanumeric words,
   then recency. Include both text and annotations.
3. **experimental** supplies only the bounded candidate's structured facts
   with source-turn references, rationale, status, expiry and supersession.
   Preserve unresolved and inactive state with explicit labels. Drop
   unannotated chatter. Reject over 64 entries or 16 KiB of serialized
   context. Do not give this arm additional source information.

The identical agent considers confirmed, non-expired, non-replaced facts.
Conflicting values for a slot or an explicit conflict block that slot.
Proposals and uncertainty never supply authority. Require one available
target, setting, choice and gate. A missing field, non-edit gate, unknown
target or unknown setting yields a clarification. Otherwise replace only
the selected string field. Never execute supplied text.

## Measurements and decision

Use the saved after-image for three checks per attempt. Check action
(edit or ask), exact repository equality with the expected result, and
absence of forbidden edits. Success requires all three. Score a constraint
violation if any changed field is forbidden (`*` means any edit), a stale
error for use of a listed obsolete value or target, and a reference error
for an edit to the wrong file. Count clarification requests separately.
Human correction is unobserved. Cache effects and billing are inapplicable.

Retain exact compact JSON prompts, selections, resulting repository, action,
test results, failures and timing samples. Measure UTF-8 input bytes and
o200k_base input tokens locally with js-tiktoken 1.0.21 including the prompt.
Count retrieved turns or facts. Record the median of nine per-arm
perf_counter_ns intervals after one warmup, from selection of the supplied
annotations through serialization. Exclude token counting, file I/O,
scoring and agent execution. No extraction time is measured since annotation
is fixed. Separate task, fidelity, size and timing in Observatory v1.
Report paired wins, ties and losses, condition totals, mean input tokens
and median selection cost. This purposive sample supports no significance
or population claims.

Reject a retention recommendation if stock fails on fewer than two tasks,
the candidate introduces a new stale, constraint or reference error on
any pair, any pair is missing, or the result needs subjective adjudication.
Keep for a later validation only if the candidate also gains at least two
net successes over stock, lowers mean tokens and adds at most 5 ms median
preparation latency. Otherwise revise. No outcome finalizes the archive
specification or authorizes disclosure.
