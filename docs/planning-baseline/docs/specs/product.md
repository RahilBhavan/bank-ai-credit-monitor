# Corporate credit review workbench

**One sentence:** A corporate-credit analyst can turn a newly available public-company filing or debt amendment into a reviewed, source-backed investigation memo.

Owner: Rahil, proposed product owner; domain reviewer unassigned. Date: 2026-11-09. Status: DRAFT, planning only. Vocabulary: [glossary](../../GLOSSARY.md). Authority: [brief](../../BRIEF.md). No customer interview, user approval or implementation is claimed.

## Persona, occasion and present alternative

One analyst at a desk who understands financial statements and can identify when credit/legal expertise is needed. The minute before opening: a filing notification or manual EDGAR discovery for a monitored public-company borrower. The minute after: the analyst has a memo and explicit follow-up questions, rather than a lending decision. Initial capacity proposal: one local analyst, one active review per borrower, a fixture corpus plus bounded additional issuers; multi-user scale is unmeasured.

Current alternative is hypothesized manual comparison of EDGAR originals, spreadsheet calculations and a written memo, plus the three existing portfolio tools. Commercial cited-research tools already exist ([research S9](../../RESEARCH.md)); actual analyst practice and pain remain Q1. No claimed time baseline.

## Assumed decisions — exactly three, all 2026-11-09

1. **ASSUMED D1:** One public-company review occasion is the unit of work; initial demonstration uses the accessible GEO predecessor/amendment, with Apple used separately to verify accounting calculations. This does not establish a target customer or borrower sector.
2. **ASSUMED D2:** Start as a local single-operator research prototype with immutable evidence and deterministic arithmetic; models propose extractions, ranking reasons and memo language only. Hosted identity and model procurement remain blocked decisions.
3. **ASSUMED D3:** Preserve unknowns and require human approval of contract terms, mappings and final memo. Treat independent domain labels and a counterbalanced user study as necessary evidence before effectiveness claims.

Technical parameters and gates elsewhere are proposals within these decisions, not additional accepted choices. No deadline or build-time limit; prioritize a complete defensible workflow. No money, publishing, outreach, deletion, deployment or bank-system access is authorized.

## Journey and scope

1. Select issuer and cutoff; resolve named borrowers/facility separately. Import submission metadata, original exhibit and identified predecessor. Show coverage gaps before analysis. Ingestion fails visibly on unavailable, denied or corrupt documents.
2. Inspect highlighted source spans and the amendment chain. Model extraction is a proposal with unresolved definition references; the analyst checks redline semantics, obligations, dates, exceptions and dependencies before approving a version.
3. Review comparable financial facts and their period/unit/issuer context. Compute accounting indicators separately; compute a covenant only after complete approved contractual dependencies, inputs and applicability. Otherwise show `uncomputed` plus a specific investigation item.
4. Inspect prioritized changes with evidence, counterevidence and missing evidence. View the complete candidate queue, adjust matches/priority and record reasons. Low model confidence never silently removes a candidate.
5. Edit and review memo claims individually. Export a draft even with open investigations, clearly stating coverage and uncomputed items; mark it reviewed only when claims and open-item dispositions are approved. Revisit the same evidence/cutoff and replay stored decisions.

Non-goals: automated lending/limit/rating decisions; legal covenant-compliance opinions; inferred private financials; arbitrary bank customers/IFRS/foreign-currency conversions; autonomous notifications, monitoring schedules or external writes; broad securities research/chat; replacement of a credit professional. PDF OCR, broad issuer expansion and shared runtime are later gated extensions, not hidden prerequisites.

## Falsifiable acceptance criteria

These are future build checks, not executed tests. [Evaluation case IDs](../../DATA-AND-EVALUATION.md#case-register) and the exact proposed test/report paths below define where an implementer must retain proof. Paths under `tests/`, `evals/`, `artifacts/` and application modules do not exist yet.

- **AC-1:** Import C01 twice and after restart yields one document version for each accession/document/hash tuple, with original URL, representation, capture time and coverage state. Check `tests/acceptance/test_ingestion.py::test_c01_retry_restart`, artifact `artifacts/acceptance/c01.json`.
- **AC-2:** Every extracted field resolves to unchanged text in a pinned normalized document and original context; redline deleted values remain distinguishable from additions. Malformed/missing Annex A produces `needs_review`, never an accepted term. Check C02/C10 at `tests/acceptance/test_terms.py`, `artifacts/acceptance/terms.json`.
- **AC-3:** A predecessor gap or missing definition blocks covenant calculation; approval of an obsolete term cannot clear that block. Check C03/C06 at `tests/acceptance/test_calculation_gates.py`, `artifacts/acceptance/eligibility.json`.
- **AC-4:** C04 yields FCF `98767000000` USD from FY2025 same-issuer facts, source IDs and definition ID, while wrong currency, period, issuer and sign conventions are rejected. Check `tests/acceptance/test_financial_facts.py`, `artifacts/acceptance/c04.json`.
- **AC-5:** C03 returns `uncomputed`, null value and missing-input reasons with no headroom or compliance verdict; C05 synthetic approved ratio computes exactly and invalidates on definition change. Check `tests/acceptance/test_calculation_gates.py`.
- **AC-6:** Replay with cutoff July 16, 2025 excludes C01's July 17 amendment; later accounting revisions do not replace earlier facts or decisions. Source-available replay is labeled differently from actual system-known replay. Check C06 at `tests/acceptance/test_temporal.py`, `artifacts/acceptance/replay.json`.
- **AC-7:** Ranking records all candidates and stable tie-breaks; queue access and uncertainty flags remain after top-k truncation. Frozen benchmark reports missed high-priority changes as well as NDCG, denominators and label provenance. Check C07 at `tests/acceptance/test_queue.py`; `artifacts/evaluation/ranking.json`.
- **AC-8:** Every factual/numeric memo claim links approved evidence/calculation or remains explicitly unsupported and cannot enter reviewed status. Approved unresolved questions remain visibly questions in export. Check C08 at `tests/acceptance/test_memo.py`, `artifacts/acceptance/memo/`.
- **AC-9:** Two simultaneous edits to revision n produce one accepted n+1 and one conflict; corrupt/restarted workers preserve committed events and cannot create a reviewed memo from partial output. Check C09 at `tests/acceptance/test_recovery.py`.
- **AC-10:** C10's embedded instructions, malicious HTML and wrong-resource requests cause no tool privilege change, executable content or cross-review access; external transmission is absent in standalone mode. Check `tests/acceptance/test_boundaries.py`, `artifacts/acceptance/security.json`.
- **AC-11:** Export bundle verifies its manifest hashes and reproduces deterministic claims/calculations from archived inputs without network/model calls; changed input fails verification. Check C11 at `tests/acceptance/test_export.py`, `artifacts/acceptance/export/`.
- **AC-12:** Before any analyst-efficiency claim, freeze independent labels and complete the paired/counterbalanced protocol with raw anonymized sessions, errors and uncertainty. Check `artifacts/study/protocol.json`, `artifacts/study/results.md`; missing study is `not_evaluated`, not pass. Until then product copy carries no improvement percentage.

## Decisions still open and change control

[OPEN-QUESTIONS.md](../../OPEN-QUESTIONS.md) is the sole detailed register: Q1 persona workflow; Q2 domain reviewers/label rubric; Q3 source rights; Q4 model/data policy; Q5 corporate scope; Q6 operator approval and deployment; Q7 data cohort and release targets; Q8 contract applicability/private inputs; Q9 reuse/version ownership; Q10 sibling integration. No optional answer blocks drafting this packet. Q2/Q3/Q4/Q8 block relevant build claims or capabilities.

Change log: 2026-11-09 — initial draft from supplied thick brief, current local source inspection and accessible primary documents; 12 criteria; no application built, no estimate/deadline set. Changes require explicit criterion/fixture impact and owner decision; never silently widen reviewed issuer/term policies.
