# Implemented interface map

The authoritative current acceptance map is [S8 acceptance.json](../../artifacts/loop/S8-ACCEPTANCE/attempt-1/acceptance.json). Module names below describe local engineering, not independent financial validation.

- Source acquisition/import and immutable normalized evidence: `credit_monitor/acquisition.py`, `evidence.py`, `store.py`, `research.py`, `export.py`; [source guide](RUN-S1.md), C01/C03/C06/C09/C10/C11.
- Closed term proposals, reviewed source/definition closure and exact contractual interpreter: `term_extraction.py`, `terms.py`, `term_store.py`; [term guide](RUN-S2.md), C02/C03/C05/C06. Actual-source incomplete covenants abstain; positive approvals are synthetic tests.
- Accounting facts and pinned read-only adapter: `metrics_adapter.py`, `financial.py`, `financial_store.py`; [accounting guide](RUN-S3.md), C04. Published displayed-input reconstruction is a separate `published.py` interface: [ratio guide](RUN-PUBLISHED.md), C12.
- Typed amendment/formula dependency graph, minimal impact and stale authority: `dependencies.py`, `dependency_engine.py`; [impact guide](RUN-DEPENDENCIES.md), C13/C14. Mutation evidence is synthetic.
- Full normalized queue, gaps, overrides and label/miss metrics: `inventory.py`; [queue guide](RUN-INVENTORY.md), C07. Importance effectiveness remains unvalidated.
- Scoped model protocol, bounded tool events and replay traces: `model_boundary.py`; [proposal guide](RUN-MODEL.md), C02/C03/C08/C10. Only no-spend replay is enabled.
- Atomic memo claims, question dispositions, CAS/history, invalidation and offline arithmetic receipts: `memo.py`, `memo_export.py`; [memo guide](RUN-MEMO.md), C08/C09/C11.
- Loopback analyst forms and inert source inspection: `web_server.py`, `web/index.html`, `web/app.js`, `web/style.css`; [local guide](RUN-LOCAL.md). `scripts/verify_ui.cjs` includes `verify_ui_workflow.cjs`, exercising fresh stores at1440/390.
- Evaluation split/exposure/field/span/numeric/ranking/semantic-label transport, adjudication and paired-study analysis: `evaluation.py`; [evaluation guide](RUN-EVALUATION.md), C07/C15 and AC-12 tooling. `sealed.py` separately implements custody/freeze/reveal/run-once receipts: [cohort guide](RUN-COHORT.md).
- Public-development allowed-input/private-oracle adapter and bounded reference interpreter: `benchmark.py`, `benchmark_sources.py`; [benchmark guide](RUN-BENCHMARK.md), C17. This validates external programs and the adapter, not application-model predictions.
- Passive evidence export and credit-owned local counterpart: `runtime_contract.py`; [runtime guide](RUN-RUNTIME.md), C16. Actual Runtime adoption remains pending.
- Durable engineering queue, immutable reports, ownership and one-pass failure history: `scripts/build_loop.py`, `packet_slice.py`, `record_check.py`; [loop contract](LOOP.md). `scripts/reproduce.py` is the complete current check entry point.

[Council finding dispositions](COUNCIL-INTEGRATION.md), [evidence-first dispositions](EVIDENCE-FIRST.md), migration receipts and failed checks remain inspectable. The final archive manifest binds exact delivered sources/inputs; [handoff](HANDOFF.md) explains restore and the remaining review packet.
