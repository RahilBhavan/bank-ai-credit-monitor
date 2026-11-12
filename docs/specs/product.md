# Corporate credit review workbench

**One sentence:** A corporate-credit analyst can turn a newly available public-company filing or debt amendment into a reviewed, source-backed investigation memo.

Owner: Rahil, proposed product owner; domain reviewer unassigned. Date: 2026-11-09. Status: local implementation authorized 2026-11-09; domain assumptions and effectiveness remain unvalidated. Vocabulary: [glossary](../../GLOSSARY.md). Authority: [brief](../../BRIEF.md). No customer interview or domain approval is claimed. S1–S3 implementation evidence is recorded in the loop reports.

## Persona, occasion and present alternative

One analyst at a desk who understands financial statements and can identify when credit/legal expertise is needed. The minute before opening: a filing notification or manual EDGAR discovery for a monitored public-company borrower. The minute after: the analyst has a memo and explicit follow-up questions, rather than a lending decision. Initial capacity proposal: one local analyst, one active review per borrower, a fixture corpus plus bounded additional issuers; multi-user scale is unmeasured.

Current alternative is hypothesized manual comparison of EDGAR originals, spreadsheet calculations and a written memo, plus the three existing portfolio tools. Commercial cited-research tools already exist ([research S9](../../RESEARCH.md)); actual analyst practice and pain remain Q1. No claimed time baseline.

## Assumed decisions — exactly three, all 2026-11-09

1. **ASSUMED D1:** One public-company review occasion is the unit of work; initial demonstration uses the accessible GEO predecessor/amendment, with Apple used separately to verify accounting calculations and TELUS added as an exposed published-ratio reconstruction, separately from operative-contract validation. This does not establish a target customer or borrower sector.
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

The original criteria below remain stable. Some now have slice-specific engineering evidence; remaining and new checks are requirements, not observed domain proof. [Evaluation case IDs](../../DATA-AND-EVALUATION.md#case-register) and the exact proposed test/report paths below define where an implementer must retain proof. See the current slice reports for actual paths and execution status; historical proposed paths remain traceability targets.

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

## Council upgrade criteria — additions preserve AC-1–12

- **AC-13 / CREDIT-U1 / C12:** Reproduce TELUS March 31, 2024 `(1436+7+57-min(150,150))/(594-129)=90/31`, disclosed one decimal `2.9`; December 31, 2023 `(1463+7+68-min(127,150))/(582-84)=17/6`, disclosed `2.8`, USD millions. Retain displayed-input rounding limits, field/footnote/period spans, source hashes, filing availability and actual ingestion. Missing adjustment, cap or period locator and naive `1350/594` must be unresolved or rejected. Result tier is `published_reconstruction`, never `operative_contract_validated`. Check C12 at `tests/acceptance/test_published_ratios.py`, evidence owned by S3-PUBLISHED; independent transcription and operative review stay separate.
- **AC-14 / CREDIT-U2 / C13–14:** A typed, source-bound acyclic formula graph traces amendment changes to affected draft calculations/claims/review obligations. Unknown/circular/superseded/unapproved dependencies block computation. A synthetic one-node change invalidates only transitive dependent drafts, retaining unaffected hashes, while all stale approvals remain invalid. Available-before-effective and effective-before-available produce distinct states. Check `tests/acceptance/test_formula_dependencies.py`; independent real same-borrower semantics review remains pending.
- **AC-15 / CREDIT-U3/F1 / C15:** Predeclare inclusion/exclusions, issuer/family group split and proposed ≥12 unseen issuer/≥3 family/≥2 period floor; external custodian seals component/ratio oracles before tuning, formulas/prompts freeze before input reveal, one run records exposure. Exclude TELUS/GEO/Apple and every exposed case; retain incomplete negatives. No custodian or insufficient coverage is reported explicitly, never sealed success. Published arithmetic does not substitute for operative-contract or importance labels. Check `tests/evaluation/test_sealed_cohort.py`; external custodian owns real holdout evidence.
- **AC-16 / CREDIT-U4/F2 / C16:** Export passive `credit-evidence.import.v1` only; forbid authority/instructions and reject it at an action endpoint. Runtime independently validates, allocates local IDs/ACLs and creates its own `case-proposal.v2`. Changed source/review invalidates proposal/approval. Local paired fixtures prove credit-side schema/denial only; both owners must observe actual service effects before cross-project proof. Check `tests/contracts/test_credit_evidence_import.py`. Old `credit-review.v0.1` command export is historical.

Full finding dispositions, evidence owners, failure cases and version migrations: [council integration register](../implementation/COUNCIL-INTEGRATION.md). No additional spending/external authority follows.

## Decisions still open and change control

[OPEN-QUESTIONS.md](../../OPEN-QUESTIONS.md) is the sole detailed register: Q1 persona workflow; Q2 domain reviewers/label rubric; Q3 source rights; Q4 model/data policy; Q5 corporate scope; Q6 operator approval and deployment; Q7 data cohort and release targets; Q8 contract applicability/private inputs; Q9 reuse/version ownership; Q10 sibling integration. No optional answer blocks drafting this packet. Q2/Q3/Q4/Q8 block relevant build claims or capabilities.

Change log: 2026-11-09 — initial draft from supplied thick brief, current local source inspection and accessible primary documents; 12 criteria; no application built, no estimate/deadline set. Changes require explicit criterion/fixture impact and owner decision; never silently widen reviewed issuer/term policies.

2026-11-09 — Rahil requested the project build loop. Local implementation and its recurring continuation are authorized; the 12 criteria and domain/external-action boundaries remain unchanged. See [loop contract](../implementation/LOOP.md).

2026-11-09 — Explicit owner-thread council handoff integrates CREDIT-U1–U4/F1–F2 with AC-13–16, without weakening AC-1–12. Final correction bytes parent-checked only; current S1–S3 evidence preserved.

## Evidence-first extension — explicit user delta November 9

**AC-17 / CREDIT-E1 / C17:** Immutable `financial-reasoning-input.v1` contains only allowed report text/table and question (or prior conversation questions), never program/answer/gold/retrieval labels. Private `financial-reasoning-oracle.v1` binds external task/version/file hash/index/program/result, grammar/rounding/equivalence and exposure. Author test/oracle expectations before behavior. Deliberate gold-field injection is excluded; nested nontext payloads fail; swapped issuer/period context cannot share evaluation IDs; unsupported operators/refusals remain in denominator. Check `tests/acceptance/test_benchmark_adapter.py` and actual external development-program replay. Compare current deterministic and candidate model under same visible inputs only when model permitted; absent model means model reasoning pending. Public benchmark ≠ sealed holdout, and numerical reasoning ≠ ratio reconstruction ≠ operative validity. No benchmark submission authorized.

CREDIT-E2 strengthens AC-14: executable amendment-impact regression is the differentiated output, with a normative approved graph, one-change synthetic catalogue authored before run, minimal dependency slice and explicit cause. Fixed facts isolate definition changes; fixed definitions isolate source/period admissibility. Same displayed value cannot hide stale approval. CREDIT-E3 strengthens integrated acceptance: reconstruct one actual source, abstain validly and show one synthetic amendment impact; unaided candidate drill remains unobserved until performed. [Evidence-first register](../implementation/EVIDENCE-FIRST.md).
