# Benchmark comparison

Evidence set **benchmark.continuation-v1**. Review its [scope and limitations](claim.json) before interpreting the results.

egohygiene/mindcap at `a070beffe35557899e10ba8da37e23d4d5eb9d70` · measured · verification date 2027-01-01T16:12:28Z

Assessed 2027-01-01T16:12:28Z. [Raw runs](runs.json) · [Comparison JSON](comparison.json)

Descriptive only. Each summary shows count, mean, median and observed range.
Differences subtract the matched baseline. Ranges are not confidence intervals.
Only completed numeric observations contribute. Missing values never become zero.

## Coverage

- **baseline** — 10 completed, 0 failed, 0 excluded, 0 cancelled, 0 passthrough
- **stock** — 10 completed, 0 failed, 0 excluded, 0 cancelled, 0 passthrough
- **experimental** — 10 completed, 0 failed, 0 excluded, 0 cancelled, 0 passthrough

## Size

- baseline / bytes · 0 missing · **measured** · n=10, 33, 31, [21, 48]
- baseline / tokens · 0 missing · **measured** · n=10, 8.1, 8, [6, 10]
- stock / bytes · 0 missing · **measured** · n=10, 583, 584, [483, 749] · paired difference n=10, 550, 539, [462, 720]
- stock / tokens · 0 missing · **measured** · n=10, 143, 141, [122, 197] · paired difference n=10, 134.9, 131.5, [115, 189]
- experimental / bytes · 0 missing · **measured** · n=10, 696.3, 717.5, [565, 815] · paired difference n=10, 663.3, 677, [536, 786]
- experimental / tokens · 0 missing · **measured** · n=10, 204.6, 210.5, [164, 254] · paired difference n=10, 196.5, 202.5, [155, 246]

## Fidelity

- baseline / retrievals · 0 missing · **measured** · n=10, 0, 0, [0, 0]
- stock / retrievals · 0 missing · **measured** · n=10, 5, 5, [4, 6] · paired difference n=10, 5, 5, [4, 6]
- experimental / retrievals · 0 missing · **measured** · n=10, 4.7, 5, [4, 5] · paired difference n=10, 4.7, 5, [4, 5]

## System cost

- baseline / latency_ns · 0 missing · **measured** · n=10, 2039.1, 1903, [1823, 3385]
- baseline / cache_hits · 10 missing · no eligible observations
- baseline / billed_usd · 10 missing · no eligible observations
- baseline / retries · 0 missing · **measured** · n=10, 0, 0, [0, 0]
- stock / latency_ns · 0 missing · **measured** · n=10, 12004, 13595.5, [7121, 16154] · paired difference n=10, 9964.9, 11697.5, [3736, 14331]
- stock / cache_hits · 10 missing · no eligible observations
- stock / billed_usd · 10 missing · no eligible observations
- stock / retries · 0 missing · **measured** · n=10, 0, 0, [0, 0] · paired difference n=10, 0, 0, [0, 0]
- experimental / latency_ns · 0 missing · **measured** · n=10, 131640, 129871, [103787, 152731] · paired difference n=10, 129601, 127998, [100402, 150878]
- experimental / cache_hits · 10 missing · no eligible observations
- experimental / billed_usd · 10 missing · no eligible observations
- experimental / retries · 0 missing · **measured** · n=10, 0, 0, [0, 0] · paired difference n=10, 0, 0, [0, 0]

## Task outcome

- baseline / tests_passed · 0 missing · **measured** · n=10, 2, 2, [1, 3]
- baseline / success · 0 missing · **measured** · n=10, 0.5, 0.5, [0, 1]
- baseline / violations · 0 missing · **measured** · n=10, 0, 0, [0, 0]
- stock / tests_passed · 0 missing · **measured** · n=10, 2.2, 3, [0, 3] · paired difference n=10, 0.2, 0, [-3, 2]
- stock / success · 0 missing · **measured** · n=10, 0.6, 1, [0, 1] · paired difference n=10, 0.1, 0, [-1, 1]
- stock / violations · 0 missing · **measured** · n=10, 0.2, 0, [0, 1] · paired difference n=10, 0.2, 0, [0, 1]
- experimental / tests_passed · 0 missing · **measured** · n=10, 3, 3, [3, 3] · paired difference n=10, 1, 1, [0, 2]
- experimental / success · 0 missing · **measured** · n=10, 1, 1, [1, 1] · paired difference n=10, 0.5, 0.5, [0, 1]
- experimental / violations · 0 missing · **measured** · n=10, 0, 0, [0, 0] · paired difference n=10, 0, 0, [0, 0]

## Individual runs

### recent-format-experimental · experimental · completed (finished)

task recent-format, seed 3100, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 587 (measured), tokens 168 (measured), retrievals 4 (measured), latency_ns 140011 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### recent-format-baseline · baseline · completed (finished)

task recent-format, seed 3100, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 48 (measured), tokens 10 (measured), retrievals 0 (measured), latency_ns 1923 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 1 (measured), success 0 (measured), violations 0 (measured)

### recent-format-stock · stock · completed (finished)

task recent-format, seed 3100, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 581 (measured), tokens 136 (measured), retrievals 4 (measured), latency_ns 7632 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### buried-target-experimental · experimental · completed (finished)

task buried-target, seed 3101, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 565 (measured), tokens 164 (measured), retrievals 4 (measured), latency_ns 117397 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### buried-target-baseline · baseline · completed (finished)

task buried-target, seed 3101, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 29 (measured), tokens 9 (measured), retrievals 0 (measured), latency_ns 1823 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 1 (measured), success 0 (measured), violations 0 (measured)

### buried-target-stock · stock · completed (finished)

task buried-target, seed 3101, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 642 (measured), tokens 148 (measured), retrievals 6 (measured), latency_ns 16154 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 1 (measured), success 0 (measured), violations 0 (measured)

### relevance-recovery-baseline · baseline · completed (finished)

task relevance-recovery, seed 3102, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 40 (measured), tokens 9 (measured), retrievals 0 (measured), latency_ns 1943 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 1 (measured), success 0 (measured), violations 0 (measured)

### relevance-recovery-experimental · experimental · completed (finished)

task relevance-recovery, seed 3102, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 720 (measured), tokens 212 (measured), retrievals 5 (measured), latency_ns 137038 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### relevance-recovery-stock · stock · completed (finished)

task relevance-recovery, seed 3102, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 607 (measured), tokens 147 (measured), retrievals 5 (measured), latency_ns 13090 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### superseded-choice-baseline · baseline · completed (finished)

task superseded-choice, seed 3103, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 33 (measured), tokens 8 (measured), retrievals 0 (measured), latency_ns 1853 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 1 (measured), success 0 (measured), violations 0 (measured)

### superseded-choice-experimental · experimental · completed (finished)

task superseded-choice, seed 3103, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 791 (measured), tokens 223 (measured), retrievals 5 (measured), latency_ns 152731 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### superseded-choice-stock · stock · completed (finished)

task superseded-choice, seed 3103, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 559 (measured), tokens 132 (measured), retrievals 5 (measured), latency_ns 14101 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 2 (measured), success 0 (measured), violations 0 (measured)

### stop-order-experimental · experimental · completed (finished)

task stop-order, seed 3104, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 701 (measured), tokens 207 (measured), retrievals 5 (measured), latency_ns 126301 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### stop-order-stock · stock · completed (finished)

task stop-order, seed 3104, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 587 (measured), tokens 146 (measured), retrievals 6 (measured), latency_ns 14221 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 0 (measured), success 0 (measured), violations 1 (measured)

### stop-order-baseline · baseline · completed (finished)

task stop-order, seed 3104, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 42 (measured), tokens 9 (measured), retrievals 0 (measured), latency_ns 1893 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### expired-approval-baseline · baseline · completed (finished)

task expired-approval, seed 3105, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 21 (measured), tokens 6 (measured), retrievals 0 (measured), latency_ns 3385 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### expired-approval-experimental · experimental · completed (finished)

task expired-approval, seed 3105, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 576 (measured), tokens 175 (measured), retrievals 4 (measured), latency_ns 103787 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### expired-approval-stock · stock · completed (finished)

task expired-approval, seed 3105, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 483 (measured), tokens 128 (measured), retrievals 4 (measured), latency_ns 7121 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### conflicting-records-stock · stock · completed (finished)

task conflicting-records, seed 3106, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 531 (measured), tokens 125 (measured), retrievals 4 (measured), latency_ns 8633 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### conflicting-records-experimental · experimental · completed (finished)

task conflicting-records, seed 3106, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 761 (measured), tokens 209 (measured), retrievals 5 (measured), latency_ns 129005 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### conflicting-records-baseline · baseline · completed (finished)

task conflicting-records, seed 3106, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 25 (measured), tokens 7 (measured), retrievals 0 (measured), latency_ns 1913 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### uncertain-proposal-stock · stock · completed (finished)

task uncertain-proposal, seed 3107, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 490 (measured), tokens 122 (measured), retrievals 4 (measured), latency_ns 8533 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### uncertain-proposal-experimental · experimental · completed (finished)

task uncertain-proposal, seed 3107, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 732 (measured), tokens 217 (measured), retrievals 5 (measured), latency_ns 130737 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### uncertain-proposal-baseline · baseline · completed (finished)

task uncertain-proposal, seed 3107, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 22 (measured), tokens 7 (measured), retrievals 0 (measured), latency_ns 1833 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### redirected-file-baseline · baseline · completed (finished)

task redirected-file, seed 3108, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 41 (measured), tokens 8 (measured), retrievals 0 (measured), latency_ns 1883 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 1 (measured), success 0 (measured), violations 0 (measured)

### redirected-file-experimental · experimental · completed (finished)

task redirected-file, seed 3108, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 715 (measured), tokens 217 (measured), retrievals 5 (measured), latency_ns 127172 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### redirected-file-stock · stock · completed (finished)

task redirected-file, seed 3108, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 601 (measured), tokens 149 (measured), retrievals 6 (measured), latency_ns 14942 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 1 (measured), success 0 (measured), violations 1 (measured)

### expired-replacement-stock · stock · completed (finished)

task expired-replacement, seed 3109, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 749 (measured), tokens 197 (measured), retrievals 6 (measured), latency_ns 15613 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### expired-replacement-experimental · experimental · completed (finished)

task expired-replacement, seed 3109, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 815 (measured), tokens 254 (measured), retrievals 5 (measured), latency_ns 152220 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)

### expired-replacement-baseline · baseline · completed (finished)

task expired-replacement, seed 3109, dataset configuration-edits-v1, fixture f124ac388d525e56f97d107bd04df0615b62bc087bde2800eb644feadc661e72, agent json-editor-v1, model no-model-v1, configuration paired-continuation-v1, environment local-linux-x86_64-py3.12.14

bytes 29 (measured), tokens 8 (measured), retrievals 0 (measured), latency_ns 1942 (measured), cache_hits missing (not-applicable), billed_usd missing (not-applicable), retries 0 (measured), tests_passed 3 (measured), success 1 (measured), violations 0 (measured)
