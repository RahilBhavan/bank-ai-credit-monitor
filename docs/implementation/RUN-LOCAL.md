# Run the local workbench

Python 3.14 and SQLite on the current Linux host are the exercised environment; the core uses the standard library. No install, account or API key is needed. Run from this project root. Keep source corpora/artifacts local pending rights review. No Git repository/commit exists; use immutable source snapshots and SHA256SUMS for this checkout.

1. `python3 -m credit_monitor --store artifacts/my-session import --manifest corpora/local/geo-web-excerpts/manifest.json`
2. `python3 -m credit_monitor.web_server --store artifacts/my-session --port 8765`
3. Open the printed loopback URL. Sources shows exact text, partial coverage and provenance. Select Terms for extraction/proposals/review; Financials for accounting/published reconstruction; Changes for the whole inventory; Memo for replay proposals and atomic claim review; Replay for offline export/verify. JSON payload controls accept pasted JSON or project-relative files. Saved IDs are under Evidence at hand. The local token/origin controls do not authenticate qualified expertise.

The UI server is local and temporary, not a scheduled daemon; stop with Ctrl-C. It uses a closed command allowlist, keeps paths under this workspace and never exposes fetch, providers, arbitrary shell or real bank writes. A real-source term decision still needs a competent person's actual review; tests only exercise clearly synthetic positive decisions. `reviewed` means local claim disposition, not qualified contract validity.

For an actual-source no-provider example: `python3 scripts/demo_memo.py --out artifacts/my-geo-demo` (fresh output required). This imports developer-captured partial GEO web excerpts, runs builder-authored replay events, preserves three unresolved investigations and verifies the resulting offline bundle. It is not a live-model test. See RUN-S1/S2/S3/PUBLISHED/BENCHMARK/DEPENDENCIES/INVENTORY/MODEL/MEMO/EVALUATION/COHORT/RUNTIME for individual interfaces and limitations.

Full checks must use admission:

```
/usr/bin/python3 /home/rahil/.t3/projects/main/scripts/workload_budget.py run --project /home/rahil/projects/bank-ai-credit-monitor -- python3 -W error::ResourceWarning -m unittest discover -s tests/acceptance -v
/usr/bin/python3 /home/rahil/.t3/projects/main/scripts/workload_budget.py run --project /home/rahil/projects/bank-ai-credit-monitor -- node scripts/verify_ui.cjs artifacts/ui-proof-fresh
```

The browser driver uses installed system Chromium152 and Playwright1.64.1 read-only at /home/rahil/scratch/idme-verify-fail-map/browser/node_modules/playwright. Override CREDIT_PLAYWRIGHT with a compatible installed module path. It now runs source/memo/conflict checks followed by the complete form workflow in fresh stores at1440/390. Exact current logs/screens are in artifacts/loop/S5-UI/user-correction-1 and the S8 integrated run. [Handoff](HANDOFF.md) gives clean-local restore and the full reproduction entry point. No Safari/Windows/native-phone, independent design approval or human usability claim follows. Public design lint findings remain explicit. All full suites/browser batches still require the shared workload gate; root hashes prove integrity, not semantic validity.
