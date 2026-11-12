# Local delivery and reproduction

Current combined delivery (including subscription exchange and authorized UI fixes): `artifacts/completion/20261110-final/delivery/`. Its manifest and restore-verification bind current sources. The original S9 package discussed below is historical. No independent design approval or domain validation is implied.

Engineering is delivered with human validation pending. Start with [ACCEPTANCE](ACCEPTANCE.md) for actual criterion statuses and [VALIDATION](VALIDATION.md) for the remaining evidence owners. There is no Git commit in this workspace; immutable snapshots and SHA-256 manifests identify delivered bytes. The original planning baseline remains frozen.

## Run and demonstrate

Use [RUN-LOCAL](RUN-LOCAL.md) to start a fresh store and the loopback interface. Sources loads the GEO manifest and exposes exact excerpts/coverage. Terms accepts proposals and explicit local decisions; approve only the clearly synthetic C05 fixture in an engineering demo. Financials keeps Apple accounting and TELUS published reconstruction separate from GEO contract questions. Changes retains the complete queue and coverage gaps. Memo runs builder-authored replay, atomized review, investigation disposition and history. Replay exports a local bundle and verifies it offline. Stop the temporary server with Ctrl-C.

For the evidence-first demonstration, inspect these independent outputs from [the current integrated run](../../artifacts/loop/S8-ACCEPTANCE/attempt-1/fresh/summary.json):

1. `published/summary.json`: actual developer-transcribed TELUS displayed-input arithmetic, exact fractions `90/31` and `17/6`; never operative-contract validation.
2. `terms/summary.json` and `memo/memo-view.json`: actual incomplete GEO evidence remains uncomputed and the memo retains three open investigations. Do not silently insert Apple facts or a convenient EBITDA proxy.
3. `synthetic-impact/summary.json`: explicitly synthetic definition mutation changes `3.00` to `2.40`, retains the unaffected draft hash, emits the minimal `leverage` dependency slice and invalidates old whole-version review authority.
4. `numeric-component/summary.json`: 23 external author-program execution matches, 23 deterministic baseline scope refusals, application-model reasoning not evaluated. Public development data is exposed.
5. `runtime-passive.json`: untrusted passive evidence with no action authority; the actual sibling service has not adopted it.

These are separate evidence lanes, not a joined borrower analysis. Rahil's unaided mapping-change drill remains unobserved; the existing [portfolio tasks](../../PORTFOLIO-PROOF.md) can be used later with assistance recorded. No video or publication was produced.

## Repeat the complete current checks

From this project root, choose a fresh output directory:

```
/usr/bin/python3 /home/rahil/.t3/projects/main/scripts/workload_budget.py run --project /home/rahil/projects/bank-ai-credit-monitor --wait-seconds 1800 -- python3 scripts/reproduce.py --out artifacts/my-fresh-reproduction --browser
```

The runner executes acceptance/controller/migration suites, the source-backed CLI drivers, synthetic impact, queue/memo/passive export and the full browser workflows. `commands.json` retains every command, return code and log hash; failure stops the runner. `summary.json` explicitly leaves human/model/operative/cohort/runtime outcomes pending. Output directories must be fresh; do not erase old evidence to rerun.

Exercised dependencies: Python 3.14/SQLite, Node and system Chromium 152.0.7977.82 on Linux; the browser scripts load Playwright 1.64.1 read-only at `/home/rahil/scratch/idme-verify-fail-map/browser/node_modules/playwright`. Set `CREDIT_PLAYWRIGHT` to a compatible installed module path if that path disappears. This is clean-local reproduction on this host, not an untested portable installer or cross-platform claim. Core CLI operations need only Python's standard library. The workspace also needs the ignored `corpora/local/` inputs; the delivery archive preserves them locally, with redistribution rights unresolved.

## Restore the delivery

`artifacts/loop/S9-HANDOFF/attempt-1/delivery-local.tar.gz` contains the source snapshot and local public-development inputs, with `delivery-manifest.json` and `delivery-sha256.txt` alongside it. Keep this archive private/local pending rights review. It contains no live operator databases, credentials, provider configuration or build-loop ownership state. Accepted reports and historical failures remain in the original workspace; `evidence-index.json` records their hashes.

Extract into a new owned directory under `~/scratch/bank-ai-credit-monitor/`; never `/tmp` for a build. Verify every extracted file against the delivery manifest before running. Then run the reproduction command above from the extracted root, with the workload gate's project set to the original project path. No network acquisition or model account is needed. The actual clean restore and reproduction receipt is `artifacts/loop/S9-HANDOFF/attempt-1/restore-verification.json`; command logs and output summaries are retained beside it. The isolated verification directory is removed after those results are saved.

A memo bundle can be verified independently with `python3 -m credit_monitor memo-verify BUNDLE_DIRECTORY`. SHA-256 verifies transport/content integrity; it does not establish source authenticity, semantic entailment, operative validity or reviewer competence. Keep the source archive and final evidence manifest together for recovery. No persistent backup service was installed.

## Completion control

The existing schedule is disabled (`nextRunAt=null`), with its actual receipt retained in S9. The controller must report `engineering_complete_human_validation_pending`, no active claim and no eligible autonomous slice. It preserves all repair counters and human gates. The local stop marker prevents idle scheduled work. New human/provider/runtime evidence should be handled as an explicit follow-up scope; never mark it passed from these fixtures or automatically re-enable the retired build loop.

