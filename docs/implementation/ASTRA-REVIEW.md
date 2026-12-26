# Filing to memo · December 21, 2026

Local follow-up to aa202b08. The original implementation loop is disabled and unchanged. This run used isolated stores. The TELUS case is development evidence.

## Replay the decision

From the project root, run `python3 -m scripts.demo_telus artifacts/telus-review` with a fresh destination. Read `bundle/memo.md` inside it. Run `python3 -m credit_monitor memo-verify artifacts/telus-review/bundle` to verify the draft offline. For the interactive path run `python3 -m credit_monitor.web_server --store artifacts/telus-review/store --port 8765`. Open Financials, choose Reconstruct published ratio, then Open review memo. The form starts on June 1, 2024 UTC in retrospective mode. Inspect the SEC exhibit, both periods and unresolved questions. Only an explicit local review can change claim state.

**What changed in the filing?** TELUS International (Cda) Inc. reported 2.9× in March 2024 and 2.8× in December 2023. Net debt fell from $1,411m to $1,350m. The adjusted denominator fell proportionally more, from $498m to $465m, even as trailing EBITDA rose. Investigate why the deductions grew from $84m to $129m. Both columns, the $150m cash cap and the USD presentation matched an unblinded check against [Exhibit 99.2, page 18](https://www.sec.gov/Archives/edgar/data/1825155/000162828024021939/q12024exhibit992.htm). The [filing index](https://www.sec.gov/Archives/edgar/data/1825155/0001628280-24-021939-index.html) gives May 9, 2024. The local transcription still needs independent review. Management's target provides no authority to compute covenant headroom or compliance.

## Regression and policy

The original saved June reconstruction appeared in a May 8 draft and a June 1 system-known draft. Both bundles verified. The first regression run failed six subcases across memo reuse, offline replay with rebuilt hashes, and saved reads after source deletion or change. Run `python3 -m unittest discover -s tests/acceptance -p test_memo_cutoff.py`. The demo repeats both refusals through the normal services.

A memo may reuse an earlier calculation under the same knowledge policy. A later calculation or a mode change requires recalculation. Archival reads replay the published inputs and their recorded ingestion time. System-known document reviews require local import events as well as capture dates. The memo bundles only selected documents. Older bundles containing unrelated family documents or lacking required ingestion evidence may need re-export from the original store. An invalid historical memo cannot be approved or exported. Create a fresh one with eligible evidence. An approved published claim is restricted to the disclosure reconciliation. Free-text proposals still require human review. Offline replay checks internal consistency and cannot authenticate a fully rewritten archive or establish legal validity.

## Extraction probe

Two new public excerpts were selected by this session from SEC search results. Neither accession appeared in the tracked project search. Prior model exposure is unknown. I read both sources before running the fixed rules. These cases are now exposed and excluded from independent evaluation. No source archive was redistributed.

Run `python3 -m scripts.probe_schedule ACCESSION < excerpt.txt` on each indicated web-reader excerpt. The script strips outer whitespace and reports a SHA-256 digest of UTF-8 text. Changes in reader formatting may change the digest. The existing deterministic parser needs the named covenant section and a following first-lien heading. Both excerpts returned zero candidates with incomplete section and coverage warnings.

- [Gorman-Rupp, section 6.12(a)](https://www.sec.gov/Archives/edgar/data/42682/000119312524153098/d799601dex101.htm), accession 0001193125-24-153098. From the financial covenants heading through the acquisition proviso. Model reading in this session identified a 3.50× base maximum from December 2025 and a conditional 3.75× election for four quarters. Check acquisition timing, default status, election count and spacing before applying it. Digest `983f76321c4940d212152e0c59b5639793c0511291f875b175269fdbfa825677`.
- [Cooper Companies, Maximum Total Leverage Ratio definition](https://www.sec.gov/Archives/edgar/data/711404/000071140424000024/a2024creditagreement.htm), accession 0000711404-24-000024. One definition paragraph. Model reading identified a 3.75× base and an acquisition exception starting at 4.75× for two quarters including the acquisition quarter, followed by 4.50×, 4.25× and 4.00×. Check the qualifying event and applicable amendments. Digest `51aefc4c52014a98056cb8fb92a9d3097039d7415621dd6e9973cc30b7fd635a`.

This is an unblinded comparison of section-rule abstentions and manual GPT-6.3 Astra proposals. The model saw search snippets and extra context. The application did not call a live provider. Neither clause establishes the applicable limit on a specific date. No accuracy, superiority or analyst-efficiency estimate follows. A future comparison needs identical windows, unseen families and independent labels for periods, exceptions and correct abstention. The existing sealed cohort remains pending.

## Verification and handoff

December 21 local run, Python 3.14.8. Under the shared workload gate, acceptance passed 149 tests, loop 11 and council migration 4. The acceptance run emitted a SQLite ResourceWarning for an unclosed connection. The allocation site remains unknown. An intermediate verifier rejected contract receipts because their ID is outside the recorded result. The corrected check verifies the content hash for every kind and the embedded ID for published and accounting records.

The first isolated UI copy lacked the metrics pin. Restoring the project pin allowed the full browser test to run. Chromium 158 with Playwright 1.66.1 passed the draft, refusal, review and replay journeys at 390 and 1440 CSS pixels. Both bridge views were inspected. This does not establish physical-device usability. For reproduction, use the three README test commands under the shared gate. Run `node scripts/verify_ui_workflow.cjs "$PWD/artifacts/fresh-ui"` under that gate in an isolated project copy with the local GEO and pinned metrics corpora, the metrics pin, and CREDIT_PLAYWRIGHT pointing to Playwright.

Local receipts live in ignored `artifacts/astra-20261221/`. Read `checked.log` for the final results, `red` for the original failures, `final.log` for the intermediate regression, `probe0` and `probe1` for the extraction results and `demo/bundle/memo.md` for the draft. The next independent work is to confirm the transcription and agreement chain with qualified reviewers. Neither the AI reading nor local approval replaces that evidence.
