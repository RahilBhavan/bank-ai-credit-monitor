# Corporate credit monitoring workbench: a local, evidence-backed research prototype

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A local workbench that imports public-company credit documents, tracks versioned contract terms, calculates defined financial indicators, traces amendment impact and exports replayable claim memos. It is a research prototype, not validated banking software.

## Who it is for and the problem

Credit analysts monitoring a borrower must find which source change matters, tell a published ratio from a contractual covenant, and show a reviewer exactly where each number came from. This project explores that workflow with strict provenance: every figure traces to a source span and a formula, calculations stay "uncomputed" when inputs are missing, and nothing a model proposes counts as approved until a person reviews it.

## Review the TELUS filing

Why did leverage rise while net debt fell? Run the [filing-to-memo demo](docs/implementation/ASTRA-REVIEW.md) in a fresh directory.

```bash
python3 -m scripts.demo_telus artifacts/telus-review
python3 -m credit_monitor.web_server --store artifacts/telus-review/store --port 8765
```

Open **Financials → Reconstruct published ratio → Open review memo**. The demo verifies the June retrospective draft and refuses both a pre-filing review and a replay before local ingestion. The disclosure alone leaves compliance uncomputed.

## Individual commands

Needs Python 3.14 (the version exercised; `pyproject.toml` allows 3.11 or later, untested). The core uses only the standard library, so there is nothing to install and no account or key.

```bash
# Reproduce a published leverage ratio from a tracked source transcription (90/31 -> 2.9, 17/6 -> 2.8)
python3 -m credit_monitor --store artifacts/demo published-reconstruct \
  --fixture fixtures/source-backed/telus-2024q1/manifest.json \
  --as-of 2024-06-01T00:00:00Z --mode source_available

# Import a clearly synthetic amendment and open the local review UI (loopback only)
python3 -m credit_monitor --store artifacts/syn import --manifest evals/fixtures/synthetic-impact/manifest.json
python3 -m credit_monitor.web_server --store artifacts/syn --port 8765
```

## Check reported figures against SEC XBRL

Run `python3 -m credit_monitor.xbrl` offline. Each row gives the reported value,
source and disposition. A mismatch, conflicting values or missing mapped context
returns `review` and exit code 1. Invalid inputs and acquisition errors exit 2.
The scope is reported financial figures. GEO contract terms and synthetic
amendments are outside this check. The audit never edits inputs or approves claims.

- The [TELUS 6-K index](https://www.sec.gov/Archives/edgar/data/1825155/0001628280-24-021939-index.html)
  lists no XBRL files. The shared cash cap and both periods of the reconciliation
  get `no tag` for this accession only. This says nothing about other filings.
- The U.S. fallback covers both inputs to the existing Apple FY2025 free cash flow
  calculation. The [10-K cash flow statement](https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm)
  reports operating cash of 111,482 and PP&E payments of (12,715) in USD millions.
  Compare in dollars using positive payment magnitude. Both filing pages were
  checked December 27, 2026. The tracked extract keeps JSON pointers into the
  [pinned snapshot](docs/implementation/metrics-pin.json). Its hash identifies
  the original Companyfacts file. This is a transcription check, not independent review.

By default the audit reads the selected inputs and fact metadata saved from
`calculate-fcf` in `fixtures/source-backed/apple-fy2025-inputs.json`. Pass
`--calculation artifacts/calculation.json` to check your own Apple FY2025
real-source calculation output. Both the selected value and the underlying
fact must agree with the statement transcription and SEC extract. The
calculation and extract share the same pinned Companyfacts source.

Use `--companyfacts PATH` to repeat against the full Apple Companyfacts JSON,
or `--fetch artifacts/apple.json` to download a fresh copy with an authorized
contact in `SEC_USER_AGENT`. A fresh snapshot may change pointers and hashes.
Run `python3 -m unittest discover -s tests/acceptance -p test_xbrl.py` for the
planted digit and context checks.

## What is proven and what is not

Observed on 2026-11-28 with Python 3.14.8 on Linux, from a clean clone:

```bash
python3 -m unittest discover -s tests/acceptance   # includes cutoff and review-history regressions
python3 -m unittest discover -s tests/loop         # 11 tests, OK
python3 -m unittest tests.test_council_migration   # 4 tests, OK
```

- The browser workflow script `scripts/verify_ui.cjs` passed in Chromium at 1440 px and 390 px. It needs Node and Playwright (set `CREDIT_PLAYWRIGHT` to the module path) and local source excerpts that are not in this repository.
- 23 published FinQA/ConvFinQA reference programs execute correctly in the bounded interpreter. This tests the arithmetic adapter, not model reasoning.

Not proven:

- No qualified contract review, analyst study, independent labels, bank integration, Safari or physical-phone check has happened. No analyst time saved, ranking quality, covenant compliance or bank readiness is claimed.
- The TELUS inputs are a developer transcription of a public exhibit, not independently checked.
- No live language model is called; replay uses builder-authored events.

See [remaining validation](docs/implementation/VALIDATION.md) and [acceptance evidence](docs/implementation/ACCEPTANCE.md).

## How it works

- `credit_monitor/`: Python package with a SQLite ledger, source import and replay, term extraction and review, exact-fraction accounting, dependency and amendment-impact tracing, change inventory and memo export.
- Arithmetic uses integers and exact rationals, never binary floats, and records the source span for each input.
- `credit_monitor/web_server.py` and `credit_monitor/web/`: a loopback-only, token-protected review UI with a closed command allowlist.
- `evals/` and `fixtures/`: synthetic cases and source-backed fixtures. `contracts/`: schemas.

## Documentation

- [Run guide](docs/implementation/RUN-LOCAL.md) and [handoff and restore](docs/implementation/HANDOFF.md).
- Per-feature guides: [source import](docs/implementation/RUN-S1.md), [terms](docs/implementation/RUN-S2.md), [accounting](docs/implementation/RUN-S3.md), [published ratios](docs/implementation/RUN-PUBLISHED.md), [amendment impact](docs/implementation/RUN-DEPENDENCIES.md), [memos](docs/implementation/RUN-MEMO.md), [benchmark adapter](docs/implementation/RUN-BENCHMARK.md).
- [Architecture](ARCHITECTURE.md), [evaluation design](DATA-AND-EVALUATION.md), [threat model](RISK-AND-THREAT-MODEL.md) and [product specification](docs/specs/product.md).
- [Status history](docs/STATUS-HISTORY.md): the earlier README prose, kept unchanged.

## Sources

Source corpora and delivery archives stay local pending a rights review and are not in this repository. Tracked data is limited to synthetic fixtures, a compact Apple SEC fact extract, one short developer transcription of a public SEC exhibit (TELUS, accession 0001628280-24-021939, filed 2024-05-09), and FinQA/ConvFinQA licence and README files. Filing text is not licensed by this project's licence.

## Scope and limits

- Independent personal project, not affiliated with or endorsed by any bank, issuer or data provider.
- Some docs and scripts record the author's machine paths; commands above use repository-relative paths.
- Third-party data and sources keep their own licences and terms.

## License

Code is released under the [MIT License](LICENSE). The licence covers this project's code and authored fixtures, not third-party filings or data. `docs/implementation/METRICS-LICENSE.txt` and the files in `docs/implementation/benchmark-sources/` retain the notices of reused components.

Part of [Rahil Bhavan's projects](https://github.com/RahilBhavan).

## Roadmap

Planned features and how each will be proven: [ROADMAP.md](ROADMAP.md).
