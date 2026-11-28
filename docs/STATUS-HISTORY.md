# Status history

The README's original status and planning prose, preserved unchanged from the repository's first commit (links adjusted to resolve from `docs/`). It is a record of earlier phases, not the current summary: see the [README](../README.md) for the current state.

---

# Corporate credit monitoring workbench

Local engineering is complete with **human validation pending**. The workbench imports source evidence, reviews versioned terms, calculates defined financial indicators, tracks amendment dependencies, retains the complete change queue and exports replayable claim memos. It is a local research application, not validated banking software.

The current integrated run passed 138 acceptance tests, 11 controller tests, four migration tests, actual-source CLI workflows and Chromium form workflows at 1440px and 390px. [Handoff and restore](../docs/implementation/HANDOFF.md), [criterion-by-criterion evidence](../docs/implementation/ACCEPTANCE.md), [current checkpoint](../docs/implementation/CURRENT.md) and [remaining review packet](../docs/implementation/VALIDATION.md) distinguish engineering results from unobserved outcomes. The controller's accepted reports and final delivery receipt are authoritative for completion.

November 10: [iPhone-web UI refinement](../docs/implementation/UI-REFINEMENT.md) adds draft retention, deliberate review choices, coherent source selection and per-form outcomes. Targeted browser checks, the test suites, CLI reproduction and corrected full browser workflow passed. Safari, physical iPhone behavior, VoiceOver and final design approval remain pending. The earlier delivery archive retains its original bytes; supplemental UI evidence is separate.

Run from this directory:

```
python3 -m credit_monitor --store artifacts/my-session import --manifest corpora/local/geo-web-excerpts/manifest.json
python3 -m credit_monitor.web_server --store artifacts/my-session --port 8765
```

Open the printed loopback URL. [Run guide](../docs/implementation/RUN-LOCAL.md) explains source/term/financial/change/memo/replay forms. The core requires Python 3.14 and SQLite on the exercised Linux host; no provider account is needed. Source corpora and delivery archives stay local pending rights review. No live-model provider, bank action, deployment or sibling service write is enabled.

Implemented interfaces:

- [Source import/replay](../docs/implementation/RUN-S1.md) and [versioned contract terms](../docs/implementation/RUN-S2.md). Actual GEO excerpts remain partial and the covenant remains uncomputed.
- [Accounting](../docs/implementation/RUN-S3.md): pinned Apple FY2025 FCF `98767000000` USD, kept separate from contractual EBITDA.
- [Published reconstruction](../docs/implementation/RUN-PUBLISHED.md): exposed developer-transcribed TELUS inputs reproduce `90/31 → 2.9` and `17/6 → 2.8`. Independent transcription and operative review remain pending.
- [Amendment impact](../docs/implementation/RUN-DEPENDENCIES.md): clearly synthetic definition/source mutations, minimal dependency traces and stale approval invalidation.
- [Complete change queue](../docs/implementation/RUN-INVENTORY.md), [restricted proposal replay](../docs/implementation/RUN-MODEL.md) and [atomic memo review/export](../docs/implementation/RUN-MEMO.md).
- [Evaluation/study tooling](../docs/implementation/RUN-EVALUATION.md), [sealed-cohort protocol](../docs/implementation/RUN-COHORT.md) and [passive runtime boundary](../docs/implementation/RUN-RUNTIME.md).
- [FinQA/ConvFinQA development component](../docs/implementation/RUN-BENCHMARK.md): 23 published reference programs execute correctly. This is not application-model reasoning accuracy or a sealed holdout.

Qualified contract/semantic/importance review, a consented analyst study, an independent cohort custodian, provider/egress/spend policy, source rights, actual Runtime adoption and independent design/usability review remain pending. No analyst savings, ranking superiority, real covenant compliance, bank readiness or candidate mastery is claimed.

## Contract and history

[Product](../docs/specs/product.md) preserves AC-1–12 plus additive AC-13–17. [Architecture](../ARCHITECTURE.md), [evaluation](../DATA-AND-EVALUATION.md), [glossary](../GLOSSARY.md), [threat model](../RISK-AND-THREAT-MODEL.md), [portfolio claims](../PORTFOLIO-PROOF.md) and [open decisions](../OPEN-QUESTIONS.md) remain linked. [Council dispositions](../docs/implementation/COUNCIL-INTEGRATION.md) and [evidence-first reconciliation](../docs/implementation/EVIDENCE-FIRST.md) preserve provenance and migration receipts; no new council score is implied.

The original planning packet and checksums are frozen in [planning-baseline](../docs/planning-baseline/README.md). Historical planning-only statements describe that earlier phase; November 9 local implementation authority superseded them. Public release, deployment, provider spending and real external actions retain separate authority.

November 10 subscription follow-up: [bounded subscription-assisted proposals](../docs/implementation/SUBSCRIPTION.md) and [assumptions/review agenda](../docs/implementation/VALIDATION-NEXT.md). The original accepted queue is preserved; all independent human gates remain pending.

Current AI execution decisions: [autonomous completion contract](../AUTONOMOUS-COMPLETION.md) (2026-11-10), including question dispositions, no-spend fallbacks and evidence-based stopping rules.
