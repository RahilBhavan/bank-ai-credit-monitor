# Run the S1 evidence CLI

S1 is a local Python standard-library slice, observed on Python 3.14.7. Runtime minimum is Python 3.11. No install, API key, model call or server is required for `python -m credit_monitor`. An optional packaging entry point is `credit-review`; editable installation has not been tested here.

From the project root:

```sh
python3 -m credit_monitor --store artifacts/my-review import --manifest corpora/local/geo-web-excerpts/manifest.json
python3 -m credit_monitor --store artifacts/my-review review --issuer 0000923796 --as-of 2025-07-17T23:59:59-04:00 --mode source_available
python3 -m credit_monitor --store artifacts/my-review export --review <review_id_from_previous_command> --out artifacts/my-export
python3 -m credit_monitor verify artifacts/my-export
```

`--store` is a global argument before the subcommand. Choose a new export directory; the CLI never overwrites an existing export. Every invocation prints JSON; successful operations exit 0, invalid/unsupported inputs exit 2. A financially unsupported covenant is a successful domain result with `status: uncomputed`, null value and missing requirements. It is not a CLI crash or a zero ratio.

The local `corpora/local/geo-web-excerpts/` capture is ignored working evidence: four short, source-attributed excerpts selected from original SEC pages via the web tool, with a capture receipt and explicit representation. They are **not original HTTP bytes**, complete exhibits or independently approved extracts. The agreement date and effective conditions remain distinct. The original predecessor index was inaccessible on this activation; its filing date is an operator declaration corroborated by the previously inspected S-4 exhibit reference. The manifest and memo expose this limited source scope; a reference to a source URL is not proof that all its contents were ingested.

Observed example: proposed commitments 310m → 450m USD, delta +140m (+45.16% relative to 310m); no claim about undrawn availability or covenant headroom. All real terms remain unreviewed. The original URLs are in [RESEARCH.md](../../RESEARCH.md). Broader document parsing and terms/approval work continue in S2.

## Import your own originals

Copy a local source file and an import manifest into a dedicated directory. The manifest requires `schema_version: "0.1"`, canonical issuer CIK/name, agreement `family_id`, explicitly declared `currency: "USD"` and a list of documents. Use the local example manifest as the exact field template. Each document has original accession/filename/SEC URL, relative local path, SHA-256, representation, role, filed/captured dates, source kind, coverage, predecessors, reporting/event dates and conservative availability basis. Unknown fields, unsafe paths, bad hashes, unsupported currencies and conflicting identity/metadata are rejected.

Representations: `html` for an explicitly imported HTML capture, `text` for imported text, `web_text_excerpt` for partial provider text (always excerpt coverage), `synthetic_html` for labeled synthetic test data. `source_kind` distinguishes real sources and synthetic fixtures; mixed-origin financial comparisons are blocked. Labels are operator assertions, not authenticated provenance. Do not label synthetic bytes as SEC originals. Full-document coverage is likewise an assertion about the imported file, not a guarantee every clause was understood.

The parser produces inert normalized text, basic table separators and deletion/insertion markers; hidden/script/style content is excluded. It is not a full legal-document or XBRL parser, does not execute HTML and does not establish semantic support. Encoding/redline failures quarantine the document. Ambiguous multiple amounts, multiple revisions or unlinked predecessors produce an investigation instead of a chosen value. No term-approval or positive contractual-computation capability is implemented in S1.

For explicit acquisition, `fetch --url <SEC-original-url> --out <new-local-file> --user-agent '<actual identification and contact email>'` performs one bounded request, refuses redirects and does not retry SEC denials. No real contact is inferred; `SEC_USER_AGENT` was absent and live scripted download was not run in S1. Commands in this project coordinate a 0.5-second gap, but other projects/hosts remain outside that limiter; the operator must coordinate shared-IP access. Acquisition alone does not create a reviewed import manifest or verify legal-party identity. Never bypass SEC denial/access policy.

## Time, recovery and replay

`source_available` is a retrospective reconstruction using end-of-filing-day America/New_York as a conservative second-precision bound. It is not exact dissemination or historical API-content proof. `system_known` also requires capture by cutoff. A November 2026 capture is correctly excluded from July 2025 system-known mode. Later file versions remain separate; ambiguous versions require investigation rather than implicit latest selection.

Import the same manifest again after process restart: document count stays unchanged. Metadata conflicts reject; a later recapture cannot backdate the stored capture. `reconcile` verifies referenced blobs and reports orphan/staging files from interrupted work without deleting them. SQLite transactions commit document metadata/events together; blobs publish atomically before metadata. A failed metadata commit can leave a reported orphan. This is local single-operator storage, not a hostile multi-user service.

Exports contain raw/normalized evidence blobs, original metadata, draft review JSON, memo and file checksum manifest. Offline verification checks inventory/hashes, normalized text/parser output, exact source spans, calculation trace, eligibility decisions and deterministic memo rendering. It also includes excluded/quarantined inputs so replay can reproduce cutoff refusals. Verification uses no network or model. Hashes detect changes relative to a manifest; they are not a cryptographic signature proving source authorship. Old parser/engine versions must remain available for old bundles; cross-version compatibility is not yet promised.

## Verification and evidence

```sh
python3 -B -m unittest discover -s tests/acceptance -p test_s1.py -v
python3 -B scripts/verify_s1.py --manifest corpora/local/geo-web-excerpts/manifest.json --out artifacts/new-s1-proof
```

The first command is the lightweight focused S1 suite (24 passing tests). The driver uses fresh CLI processes and a supplied four-document GEO manifest; its 12-command exercise retains all outputs and checks retry/restart, source cutoff, actual-system-knowledge refusal, offline export/replay and deliberate tampering. It never replaces an existing output directory.

Full tests/build/browser batches must use the shared workload gate per AGENTS.md. The gate reported insufficient available memory during S1; no full suite/heavy job was launched or bypassed. The focused suite and small CLI checks ran directly as lightweight checks. [S1 review](S1-REVIEW.md) records exact evidence and remaining criteria.
