# Corporate credit monitoring — draft planning packet

**Status: planning complete and self-checked; specification remains DRAFT. No application implemented.** Prepared 2026-11-09 by one gpt-6.1-sol planning owner with inherited settings. No deadline or build-time constraint was imposed.

Recommendation: compose the existing filing assistant, financial metrics analyst and filing tracker into a local, evidence-led workbench for a **corporate-credit analyst reviewing a newly available filing or debt amendment**. Outcome: a reviewed source-backed memo with an explicit investigation queue. Keep accounting indicators separate from contractual calculations; missing definitions, inputs or approvals produce `uncomputed`, never a compliance verdict.

The concrete development occasion is GEO's July 2025 debt amendment and accessible 2024 predecessor. A separate Apple filing provides an accounting-only calculation oracle. These are source-inspected examples, not observed application results or validated borrower assessments. Current repository source was inspected read-only; no code, tests or models from those repositories were run.

## Read the packet

- [Product specification](docs/specs/product.md): persona, journey, three assumed decisions, non-goals and 12 falsifiable criteria.
- [Research and reuse](RESEARCH.md): dated primary sources, alternatives, current local HEADs and factual limits; [source inspection receipts](docs/source-inspection.md).
- [Glossary](GLOSSARY.md): issuer/borrower, available/effective time, contractual EBITDA and uncomputed semantics.
- [Architecture](ARCHITECTURE.md): modules, records, tool payloads, temporal selection, review/recovery and optional runtime boundary.
- [Data and evaluation](DATA-AND-EVALUATION.md): acquisition, rights, held-out splits, independent labels, C01–C11 oracles, metrics, proposed gates and counterbalanced study.
- [Build plan and exact next task](BUILD-PLAN.md#first-build-task--ready-to-assign-not-executed): dependency-ordered flagship slices and optional extensions.
- [Risk and threat model](RISK-AND-THREAT-MODEL.md): causal failures, controls and residual limits.
- [Portfolio proof](PORTFOLIO-PROOF.md): demo, candidate-owned tasks and claim-to-evidence ledger.
- [Open decisions](OPEN-QUESTIONS.md): human/domain/model/rights/integration questions.
- [Review and hashes](REVIEW.md): actual checks, corrections and remaining review needs.

## Evidence and next action

Facts established here: accessible original SEC documents and current local static capabilities. Proposed: product/stack/contracts/thresholds, example expected outputs and study design. Unobserved: new-product performance, human expert labels, analyst time/quality gains, independent technical review, real demand, candidate unaided mastery and hiring effect. Existing tools already have retrieval/quote checking, deterministic metrics and review history; those are reused foundations.

The first later build task is `CREDIT-S1`: local original/amendment ingestion → immutable cited commitment comparison → uncomputed covenant investigation → verified offline memo bundle. It requires separate build authorization. No packages, application scaffold, deployment, external issues/PRs, account changes, provider spend or sibling edits were made. Human validation priorities are the operative contract/input mappings, independent importance labels, actual analyst workflow and data/model use policy.

[BRIEF.md](BRIEF.md) remains the assignment; [CONTEXT.md](CONTEXT.md) remains retained source context; its two inherited relative hub links are documented in REVIEW.md with existing original paths. Project creation and a checked plan do not imply approval to build or use this for lending.
