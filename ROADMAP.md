# Roadmap: Corporate credit monitoring workbench

Draft, 2026-11-28. Planning only; no repo edits. Effort: S up to 3 days, M 1–2 weeks, L 3+ weeks.

**Current state.** Standard-library Python. 142 acceptance tests, 11 loop tests and 4 council-migration tests pass. Arithmetic uses exact fractions. There is one source-backed fixture (TELUS 2024 Q1, a developer transcription of a public exhibit) plus synthetic amendments. A loopback review UI passed in Chromium at 1440 and 390 px. No live model and no qualified contract review.

**The bar.** 9fin turns bond and loan documents into structured data. It has a covenant explorer with 100+ data points and raised a $170M Series C in March 2026. Octus CovenantAI flags liability-management vulnerabilities (uptiering, drop-downs) using analyst-trained covenant analysis. Moody's CreditLens automates covenant document tracking and early-warning signals. Vendor-written 2026 guides say AI reads standard agreements well but **struggles on amendments, springing covenants and bespoke definitions**, which a credit person validates by hand ([Hebbia guide](https://www.hebbia.com/resources/ai-tools-for-leveraged-finance-research), [MightyBot guide](https://mightybot.ai/compare/best-covenant-monitoring-software/); vendor-written, accessed 2026-11-28). The same sources say J.Crew blockers appeared in 83% of new loans in Q1 2026. That figure is vendor-cited; check it against Octus/9fin before reuse.

**Where it can win.** Not coverage. The opening is the place vendors admit is weak: **amendment impact with an auditable dependency trace**. "This amendment changed the EBITDA definition's addback cap; here are the three covenant tests and two ratios it touches, each recomputed exactly from cited spans, or marked uncomputed."

## Single change that most raises the ceiling

Go from one transcribed borrower to a **source-backed panel of about 20 public borrowers** with credit agreements and amendments filed on EDGAR (8-K and 10-Q exhibit 10s). Cross-check every reported input against SEC XBRL company facts. Then one TELUS anecdote becomes an evaluation set with a second, machine-readable source for every number.

## Ranked features

| # | Feature | Impact | Effort | Needs |
|---|---|---|---|---|
| 1 | XBRL cross-check of every reported input | 4 | S–M | No (SEC free API; follow fair-access rate limits) |
| 2 | EDGAR borrower panel with amendments | 5 | L | No spend. Panel choice is Rahil's |
| 3 | Amendment redline and impact trace | 5 | M | No |
| 4 | Static demo of one memo with clickable provenance | 4 | S | Rahil approves publishing |
| 5 | Live-model extraction against the exact oracle | 4 | M | Rahil: model spend |
| 6 | Liability-management flags as candidate checks | 3 | M | Legal reviewer before any claim |
| 7 | Independent check of the TELUS transcription | 3 | S | A second person |

1. **XBRL cross-check.** *Problem:* the inputs are hand-transcribed and unchecked. *Build:* fetch `companyfacts` for each borrower and reconcile every transcribed figure that has an XBRL tag. Mismatches become review items, never silent overrides. *Proof:* on TELUS (if it files in a form XBRL covers; otherwise use a US filer), every input is matched or listed as "no tag", and a planted wrong digit is caught.
2. **EDGAR panel.** *Build:* a frozen list chosen before any search tuning (follow the H-COHORT custodian rule), with full exhibits, amendment chains and as-of replay. *Proof:* a manifest with hashes. Each borrower's amendment chain is either complete or marked with a named gap. An issuer/family split keeps the held-out set clean.
3. **Amendment impact.** *Build:* a section-level redline between agreement versions and a dependency trace from changed definitions to covenant tests and ratios. Recompute both before and after. *Proof:* on synthetic amendments with known effects, every affected test is found and no unaffected test is flagged. On real amendments, the output is a candidate list for review, not a finding.
4. **Static demo.** One memo where every number opens its span and formula. *Proof:* a zero-egress browser test, and the digests match the CLI export.
5. **Live-model extraction.** *Build:* the model proposes term spans; exact arithmetic and the reviewer decide. *Proof:* span precision and recall on the panel, plus downstream ratio error. Report "uncomputed" honestly and separately from "wrong".
6. **Liability-management flags.** J.Crew, Serta and Chewy-style blocker presence as explicit, cited text checks, labelled "candidate, unreviewed". *Proof:* a legal or credit reviewer signs off a sample before any public statement.
7. **Independent TELUS check.** A second person verifies fields, footnotes, periods and rounding, and leaves a dated receipt.

## Non-goals

No covenant-compliance determination, rating or lending decision. No licensed or private loan documents. Do not compete with 9fin or Octus on breadth.
