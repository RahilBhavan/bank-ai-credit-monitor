# Accounting facts and point-in-time replay

S3 implemented November 9, 2026. This is local accounting research, with domain validation pending. Run from the project root with Python 3.11+; no package installation or network calls are needed.

```bash
python3 -m credit_monitor --store artifacts/s3-demo import-metrics --root corpora/local/metrics-pinned
python3 -m credit_monitor --store artifacts/s3-demo calculate-fcf --issuer 0000320193 --start 2024-09-29 --end 2025-09-27 --as-of 2025-11-02T00:00:00Z --mode source_available --source-kind real_source
python3 -m credit_monitor --store artifacts/s3-demo fact-history
```

Observed result: `98767000000` USD, using the named analytical FCF definition, exact source fact IDs, JSON pointers, unit, period, sign rule, accession and source hashes. This accounting result cannot approve or populate a contractual definition. GEO and other periods are outside this adapter's scope.

`import-metrics --root` accepts only the bytes pinned in [metrics-pin.json](metrics-pin.json), including policy, selection source, license, SEC snapshots and upstream reference values. The root can be the read-only existing metrics checkout or its project-local copy. No sibling code is imported/executed. The [MIT notice](METRICS-LICENSE.txt) is retained. This narrow adapter reuses the source snapshots, tag/period policy and selection design; it does not expose every upstream metric or establish complete runtime parity. It rejects drift rather than widening upstream issuer policy.

The local corpus is ignored/private. The accepted source snapshot under `artifacts/loop/S3/attempt-1/` includes the exact pinned copy for local restore. Retain those artifacts privately pending source rights review. Restore into an owned scratch folder, not over a newer working tree. No public redistribution or fresh SEC HTTP capture was performed in S3.

`source_available` reconstructs from the bounded loaded snapshot, using conservative end-of-filing-day New York time. A cutoff before October 31 filing availability is uncomputed. `system_known` additionally requires this project's actual import timestamp; upstream capture time never backdates local knowledge. Requests beyond the snapshot capture boundary are uncomputed, matching the upstream refusal to establish later facts. Consequently, this September 2026 snapshot imported in November cannot produce an actual historical system-known positive result; it can reproduce the earlier source-available accounting result. A future independently acquired/reviewed snapshot requires a new explicit compatibility review, not automatic re-pinning.

All imports are append-only, retry-safe transactions. Facts retain revision candidates, not invented restatement labels. A newer invalid same-end candidate, conflicting values on any eligible filing date, mismatched currency/context/duration/sign, or mixed filing versions blocks calculation. Missing values remain null. Calculations are immutable and retrievable with `accounting-calculation --id`; they describe the original loaded inputs, rather than a new current calculation. Source blobs are checked before current selection.

For clearly synthetic revisions and perturbations, `import-synthetic-facts --batch <file>` accepts a closed schema (see the fixture builder in [the checks](../../tests/acceptance/test_financial_facts.py)). Synthetic and real origins cannot satisfy one another. This import has no real-fact or approval authority.

```bash
python3 -m unittest discover -s tests/acceptance -p test_financial_facts.py -v
python3 scripts/verify_s3.py --out artifacts/my-fresh-s3-proof --root corpora/local/metrics-pinned
```

Full suites/builds must use the [loop's shared gate](LOOP.md). The proof driver requires a fresh output directory and records every subprocess command, exit code and output. It deliberately corrupts and restores its own isolated ledger blob to prove detection.

Next build task: S4, the complete change inventory, conservative alignment, ranking reasons and reviewer overrides, with independent importance labels pending. No application deadline was introduced.
