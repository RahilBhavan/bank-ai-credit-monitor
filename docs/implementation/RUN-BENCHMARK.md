# External financial-reasoning component panel

CREDIT-E1 implemented November 9, 2026. Python standard library only; no model/API call, upstream Python execution, dependency install or external submission. This is numerical component evidence, separate from issuer-ratio reconstruction and operative-contract validity.

```bash
python3 -m credit_monitor benchmark-prepare --out artifacts/my-dev-panel
python3 -m credit_monitor benchmark-evaluate --panel artifacts/my-dev-panel
python3 -m credit_monitor benchmark-input --panel artifacts/my-dev-panel --task <task-id-from-manifest>
```

Use a fresh output directory. Preparation refuses overwrite; all task identities bind the source commit/file/example index and model-visible input hash. Re-reading or evaluating the saved bundle produces the same result. `benchmark-input` returns only the allow-listed input, and rejects evaluator paths, unknown IDs and changed bytes. `benchmark-evaluate --predictions <json>` accepts caller replay programs keyed by task ID, each with exactly `input_hash` and `program`. These are untrusted caller predictions, never automatically labeled model outputs. Missing predictions remain refusals in the denominator.

The ignored local sources under `corpora/local/benchmarks/` must match [the source pin](benchmark-pin.json). The accepted evidence snapshot archives selected development files for local reproduction. [Explicit acquisition script](../../scripts/acquire_benchmark_dev.py) is separate from preparation/evaluation: it downloads only fixed author-source URLs with size/Git-blob checks, without execution or installation. Do not use it to refresh versions silently. Underlying reports' redistribution rights remain pending, so retain data/oracles privately.

## Sources and exposure

- [FinQA author repository](https://github.com/czyssrs/FinQA), commit `0f16e2867befa6840783e58be38c9efb9229d742`, `dataset/dev.json`, SHA-256 `a847fb7e0d61a3125a1e2909852df6b89f1ee64d2c5ff1bf689e332214deee51`. First 12 of 883 development examples.
- [ConvFinQA author repository](https://github.com/czyssrs/ConvFinQA), commit `cf3eed2d5984960bf06bb8145bcea5e80b0222a6`. Public `data.zip` SHA-256 `d764271fae60d81b62e6d58dfc481807ebc8cfbcd633811241723c4a2101072a`; selected `data/dev.json` SHA-256 `9665dd60f106e5cd41d37537edac97bbd26eb7629ad63ca2390b19d4619ba51b`. First three of 421 conversations, every turn: 11 tasks. Other archive members were not extracted or evaluated.

Selection was written into the acquisition script before answer inspection and retained in the acquisition receipt. All selected tasks are exposed public development, not a secret/fresh holdout; pretraining contamination is unknown. Source-file acquisition, first-row schema inspection, tests and output exposure are retained. Source authors supplied the programs and execution answers. Individual annotator identity/qualification is not authenticated here. This gpt-6.1-sol owner authored the adapter, bounded interpreter and synthetic attack/replay tests; it did not author the external target programs/results. The application ran no language model. No model-generated labels, independent practitioner review or coordinator benchmark run is claimed.

Before data acquisition, the author README/LICENSE and exact repository version were saved. Both repository notices are MIT, with notices retained under [benchmark-sources](benchmark-sources/FinQA-LICENSE); this alone does not clear every underlying report's redistribution rights. FinQA's README describes a historical table-to-text label leak. This adapter avoids that preprocessing and all gold/retrieved/model-input metadata. ConvFinQA's documented private test path requires external evaluation; no test answer was invented or submitted.

Resources checked before acquisition: FinQA dev 10,954,658 bytes; ConvFinQA ZIP 17,512,756 bytes, selected dev member 5,730,210 bytes. Sequential bounded download and JSON reads; no training, model download or full benchmark run. Host admission was below the 4096 MiB full-job floor. Only small focused tests, bounded source work and CLI proofs ran directly. Full suites/builds remain subject to the shared workload gate.

## Schemas and evaluation rules

`financial-reasoning-input.v1` has only schema version, pre-text, post-text, table and question list. FinQA forwards the question; ConvFinQA forwards question turns only through the current turn, excluding gold answer history and annotation HTML. All source text/cells must be bounded plain strings; nested gold dictionaries in those fields fail. Unknown metadata is dropped, not flattened. Input text remains untrusted evidence. These checks establish structural label separation; they cannot prove that arbitrary source strings contain no encoded answer or eliminate pretraining contamination.

`financial-reasoning-oracle.v1` is private local evaluator data: external dataset/example/turn identity, source commit/hash/index/exposure, allowed-input hash, program, result, label hash, grammar and evaluation rules. Missing labels remain unavailable. Private files use 0600 inside 0700 directories. This is a same-account local discipline, not isolation from an authorized operator who can read the filesystem. Future model tools must expose only `benchmark-input`, never evaluator files or the evaluation command.

`bounded-financial-program-v1` supports direct numeric selection and at most 32 binary add/subtract/multiply/divide operations, bounded decimal constants, `const_m1`, and references to earlier results. Fractions keep arithmetic exact. Unknown/table/exp operators, malformed programs, forward references, zero division and size overflow return typed refusal. No `eval`, upstream runtime, table-name guessing or inferred unit conversion. Unsupported cases stay in task denominators.

Reference execution match uses absolute tolerance 0.00001 against the externally published execution result. Percentage scaling is not repaired automatically. Program match is strict normalized token equality, distinct from execution match and narrower than official symbolic program equivalence. This is a local adapter validation panel, not an official leaderboard implementation. Unstructured unit/period semantics are retained in input text and hash binding, not independently adjudicated by this arithmetic interpreter.

Observed final result: 23/23 reference-program executions match published development results; no missing labels or unsupported operations occurred in this fixed selection. Synthetic tests separately exercise unsupported operators, hostile programs and denominator retention. The current accounting-scope baseline produces 23 refusals because it has no question-to-issuer/period/metric request adapter. This is a declared scope policy, not a demonstrated language-reasoning baseline. Candidate-model comparison remains `not_evaluated`; feeding the gold program to the interpreter is not candidate question-answering accuracy.

## Exact checks and limits

Twelve focused adapter tests passed. The final ten-command CLI proof covers preparation, public input, restart/replay, overwrite/path/context denial, a builder-authored wrong prediction and source tampering/restoration. Five-command TELUS CLI regression passed; its source remains developer web transcription with independent operative validation pending.

Initial CLI proof failed on the proof driver's Python import path after six successful subprocesses. Traceback/partial command logs were saved before consuming the single corrective pass. Corrected import path; final checks passed without resetting history. No full suite or independent technical review was run in this slice.

Evidence: `artifacts/loop/CREDIT-E1/attempt-1/` includes initial/final logs, actual command records, acquisition metadata, private panel, reference report, source snapshot and finish report. The next slice is S4-DEPS: executable amendment-impact regression with an approved graph, minimal dependency/cause slice and explicitly synthetic one-change mutations. Domain, importance, sealed-cohort custodian, study, rights, provider/live-model and real runtime gates stay pending.
