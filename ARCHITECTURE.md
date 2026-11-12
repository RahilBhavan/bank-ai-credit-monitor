# Architecture proposal

Draft 2026-11-09; implements the [product contract](docs/specs/product.md) only after separate build authorization. Evidence: [research](RESEARCH.md); case/check oracle: [evaluation](DATA-AND-EVALUATION.md). All module paths and API names here are future contracts, not an existing service.

## Stack and responsibility boundaries

Recommend Python for domain logic/adapters, SQLite with foreign keys and transactional event records, immutable content-addressed files for originals/normalized text, and a CLI before a local read-only source/review interface. Reasons: all three foundations are Python, arithmetic is deterministic, one operator does not require distributed coordination, and archival evidence can be replayed without a provider. Select a maintained Python version and HTML parser at build authorization; pin exact dependency/version/license in a lockfile then, not invented today. Do not let a homegrown narrative parser silently discard tables or redline markup. Financial arithmetic uses integers in minor/declared units and Decimal or rational ratios; no binary floating point for decisions.

Alternative: PostgreSQL if concurrent operators and access control become requirements; a server framework if HTTP routing exceeds a local boundary. No graph database initially: relational joins cover document→term→fact→calculation→claim lineage. BM25 is mandatory baseline; embeddings or reranking earn use through held-out results. Static/small server-rendered UI is sufficient; later interface design must read the global design-routing instructions. No visual artifact is part of this plan.

Suggested boundaries:

- `acquisition`: SEC metadata/originals, allowlisted URL construction, limits, raw hashes. No model.
- `evidence`: issuer/party/facility identity, representations, text maps, version graph and temporal eligibility. No model.
- `terms`: structured proposals, definition dependency graph and analyst approvals. Model proposes; deterministic validator enforces shape, references, acyclicity or marks recursive definitions unsupported.
- `facts`: exact-context accounting facts, reviewed mappings and revision selection. Deterministic; adapters cannot widen upstream issuer policies implicitly.
- `calculations`: pure approved-definition interpreter and dimensional/period checks. Never model-written executable expressions.
- `changes`: conservative alignment, candidate generation and priority ordering. Deterministic candidate inventory; optional model rank/features cannot delete candidates.
- `reviews`: revisioned edits, claim-level disposition, stale-approval invalidation and events. Human identity only, no model approval.
- `memo_export`: grounded draft, schema validation, human review and replay bundle. Model may propose words, renderer gets verified numeric tokens from calculation IDs.
- `runtime_adapter`: optional read-only tools and sandbox write proposal. No access in standalone S1.

In-process functions exchange these records; HTTP/CLI wrappers validate external JSON, path and identity once. Domain methods trust validated internal records but enforce financial invariants. Never expose arbitrary SQL, shell, Python execution, unrestricted fetch or filesystem reads to a model.

## Representative records

All IDs below beginning `example:` are authored placeholders; they are not captured hashes, approved terms or results. Use canonical CIK `0000923796` for GEO issuer and explicit legal-party IDs for both borrowers; CIK resolves issuer, not facility scope. Unique accession is a filing identifier, not proof that its prefix identifies the borrower. Ticker/name aliases have validity intervals and require review on ambiguity.

`Issuer(issuer_id, cik UNIQUE, legal_name)`; `Party(party_id, legal_name, issuer_id nullable)`; `Facility(facility_id, agreement_family_id, party_roles[], currency)`.

`DocumentVersion(document_id, issuer_id, accession, filename, form, source_url, raw_sha256, representation, captured_at, accepted_at?, published_at?, available_upper_bound?, availability_basis, report_period?, effective_from?, effective_to?, effectiveness_status, predecessor_ids[], ingest_status, coverage)`.

Uniqueness is `(accession, filename, raw_sha256, representation)`; changed bytes under same URL become a new version with a correction relation. `representation` distinguishes raw HTTP bytes from serialized DOM capture. Each derived text stores parser version, text hash, language, section/element map and raw offsets where possible. Store accepted time in its documented timezone, UTC conversion and original value; date-only knowledge never becomes a fabricated instant.

`Span(span_id, document_id, text_sha256, start_char, end_char, element_path?, page?, quote, surrounding_span_ids[], redline_role)`. Offsets are Unicode code points in exact normalized text. Half-open `[start,end)` and `quote == text[start:end]` are invariant. Raw mapping is separate; text hash change invalidates offsets. A table citation includes row/column headings and units. Deleted/inserted/current/ambiguous roles survive normalization. A missing exact locator forces manual review, not a guessed offset.

`TermVersion(term_id, family_id, version, kind, subject_party_ids[], facility_id, definition_refs[], span_ids[], threshold_schedule[], comparator?, testing_rule?, period_rule?, adjustments[], caps[], exceptions[], applicability, unresolved[], review_revision, approval_state)`.

Term `kind` is one of definition, obligation, commitment, exception, amendment_relation. Every threshold interval has inclusive boundaries and source IDs; overlaps or gaps block applicable tests. A contractual definition names its agreement family and term version. Adjustments need caps, evidence, eligibility period and double-count prevention. Approved formulas use a small declarative AST: `sum`, `subtract`, `divide`, `min`, `max`, approved references and explicit constants. Unknown operations/ref cycles return `uncomputed`. No arbitrary expression evaluation.

`FinancialFact(fact_id, issuer_id, consolidation_scope, taxonomy, tag, value_decimal, unit, scale, start?, end, duration_kind, accession, span_ids[], raw_context_id?, filed_date, available_time_bound, revision_of?, approval_state)`.

Instant and duration facts differ; YTD and three-month facts never substitute solely because end dates match. Quarterly differences require compatible same-basis YTD values and carry both sources. A restated comparative is another record; do not overwrite. “Not reported,” zero and null differ. Derived accounting indicators carry definition ID; the GEO contract has no implied mapping to standard tags.

`Calculation(calculation_id, definition_version, input_fact_ids[], term_version_ids[], approval_refs[], cutoff, mode, status, value?, unit?, missing[], formula_trace, engine_version)`.

`Change(change_id, old_span_ids[], new_span_ids[], relationship, match_status, reason_codes[], priority_proposal, reviewer_priority?, rank_version, investigation_status)`.

`Claim(claim_id, memo_version, kind, text, evidence_ids[], calculation_ids[], support_status, author_kind, review_state)`; kind = source_fact, calculation, interpretation, question. Interpretation requires qualified rationale and supporting/contrary spans; a question cannot masquerade as fact.

`ReviewEvent(event_id, actor_id, resource_id, expected_revision, prior_hash, payload_hash, decision, reason, recorded_at, revision)`; append-only. `Run(run_id, input_manifest_hash, cutoff, mode, parser/prompt/model/schema/policy/engine versions, outputs, errors, usage, completion_state)`.

## Temporal rules

Keep two explicit modes:

1. **Source-available reconstruction:** exclude source versions whose defensible availability upper bound exceeds cutoff. This is a conservative retrospective reconstruction, not proof of the API bytes then or what the system actually saw. Acceptance alone is insufficient for an exact public-availability timestamp. If only filing date is known, use end of that date in America/New_York as the conservative upper bound; refuse intraday claims before it. Prefer captured dissemination metadata when established.
2. **System-known replay:** also require `captured_at <= cutoff` and event decisions recorded by cutoff. November 2026 acquisition cannot produce an actual July 2025 system-known replay. Demonstration of historical mode 1 must be labeled reconstruction.

For a test at date d, select only terms with reviewed effective interval covering d, known by cutoff, and complete amendment/definition chain. Filing date, report period and effective date never substitute. Unknown effectiveness produces `applicability_unknown`; do not automatically promote a dated agreement to effective. A later amendment with retroactive effect cannot enter a review predating public availability. Revisions/restatements are available only from their own source version; derived inputs inherit the latest availability bound among dependencies. Unknown source-history completeness is visible in memo coverage. Current SEC facts may filter known accession facts but cannot prove a complete point-in-time universe.

## Boundary contracts

All tools use `schema_version: "0.1"`, reject unknown fields, limit string/array sizes and return typed statuses. Identity comes from the trusted caller/session, never a supplied model `actor_id`. IDs below are illustrative. Read tools require resource access and cutoff; all responses include evidence manifest hash and warnings. Proposed interface inventory:

- `ingest_submission(issuer_id, accession, expected_primary_url)` → `document_ids, coverage, status`; only operator acquisition role can call, URL must match configured SEC host/path and accession identity. `partial` means metadata exists but needed exhibit is missing.
- `get_evidence(review_id, query, document_ids, cutoff, mode, limit)` → candidate span IDs, excerpts, scores, rejected eligibility reasons; no arbitrary URL. Max proposed limit 20.
- `propose_terms(review_id, span_ids, schema_version)` → immutable proposal ID, fields, unresolved refs, support IDs; proposals cannot approve themselves.
- `approve_terms(proposal_id, proposal_hash, expected_revision, decisions, reason)` → new approved term version or conflict; operator review capability only. Approval binds exact term, chain, mapping and source hashes.
- `calculate(review_id, definition_id, testing_date, input_fact_ids, cutoff, mode)` → tagged `computed | uncomputed | invalid_request`; schema forbids a value on uncomputed.
- `rank_changes(review_id, candidate_manifest_hash, ranking_version)` → complete inventory plus ordered IDs/reasons. Missing extraction/alignment creates coverage items outside the ordinary rank.
- `review_memo(memo_id, memo_hash, expected_revision, claim_decisions, open_item_dispositions)` → reviewed version or blocked reasons; user action only.
- `export_review(review_id, revision, format)` → local bundle ID, manifest hash; format `json_bundle | markdown`; no upload/send.

Example extraction proposal, from S3/S4 manually specified as a future oracle:

```json
{"schema_version":"0.1","proposal_id":"example:p1","kind":"commitment","facility_id":"example:geo-revolver","old":{"value":"310000000","unit":"USD","span_id":"example:s3-commitment"},"new":{"value":"450000000","unit":"USD","span_id":"example:s4-commitment"},"effective_from":null,"effectiveness_status":"needs_review","unresolved":["verify_effectiveness_conditions"],"approval_state":"proposed"}
```

Example calculation request and mandatory abstention shape:

```json
{"schema_version":"0.1","review_id":"example:r1","definition_id":"example:geo-total-leverage-v1","testing_date":"2025-06-30","input_fact_ids":[],"cutoff":"2025-07-17T23:59:59-04:00","mode":"source_available"}
```

```json
{"schema_version":"0.1","status":"uncomputed","value":null,"missing":["approved_definition_closure","approved_contractual_inputs","approved_applicability"],"investigation_item_ids":["example:q1"],"manifest_hash":"example:manifest","warnings":["not_a_compliance_opinion"]}
```

Computed branch requires decimal-string value, unit, exact formula trace, all input/term/approval IDs, comparison direction and applicable threshold if a comparison is requested. `insufficient_data`, `period_mismatch`, `stale_approval`, `unknown_effective_date`, `source_gap` are machine-readable reasons; caller maps them to a visible investigation item. Invalid IDs/foreign resources fail closed. HTTP wrapper proposal: 400 invalid schema, 403 denied, 404 missing authorized resource, 409 revision/idempotency conflict, 422 financially ineligible, 429 throttled, 503 dependency unavailable. Financial ineligibility is a valid domain result (`uncomputed`), not an invisible server crash.

## States, transactions and recovery

Document: `discovered → fetching → stored → parsed → ready` or `retryable_failure | quarantined | partial`. Raw file is written to a task-specific staging name, hashed and atomically promoted before its DB reference commits. Crash between file promotion and commit may leave an orphan; recovery reconciles by hash without accepting unverified data. Never mark a partial parser result complete. Retain failed attempts and missing exhibits.

Term: `proposed → needs_review → approved | rejected → superseded`. Correction creates a new version and stales dependent calculations/claims. Approval state is per exact artifact and cannot survive changed sources, formula or definition closure. Fact mapping follows the same rule.

Memo: `draft → review_required → reviewed → superseded`; reviewed is an analyst state, not a declaration of borrower compliance. Open items can remain in a reviewed memo only with explicit acknowledged dispositions and visible unknowns. Review approval gates all factual claims; unsupported questions are retained as questions.

Every mutation accepts a client-generated idempotency key scoped to actor/action/resource and canonical payload hash. Same key/same payload returns prior committed result; changed payload returns conflict. SQLite single-writer transactions serialize short commits; optimistic revision precondition resolves competing edits. Worker leases carry generation/fencing tokens so expired workers cannot commit late output. Jobs record input version/hash before work; changed dependencies invalidate or restart a job, never splice old and new results.

On restart inspect durable jobs; resume a deterministic parse from immutable inputs or retry model proposals under a new attempt ID. Keep both stochastic outputs; never claim bitwise model replay. Disk full, DB busy or partial export leaves no reviewed transition. Export uses staging directory plus manifest-last atomic publication; verification rejects incomplete bundles. Backup proposal: operator-initiated snapshot of DB plus referenced blobs and hashes, restore to an isolated path and verify C11. Retention/deletion and any scheduled backup require separate authorization; no automatic deletion here.

## Identity, trust and observability

Standalone binds only loopback and uses OS account ownership, same-origin/Host protections and explicit local session token for mutations; no bank SSO is simulated as real identity. This is not adequate hostile multi-user isolation. Hosted deployment is blocked pending Q6: propose authenticated users and service roles, per-review ACLs, encrypted transport/storage, managed secrets, audit retention and scoped provider egress. `viewer`, `analyst`, `acquirer` and `exporter` are capabilities; a model runner only reads scoped evidence and submits proposals. No model call can set approval or broaden ACLs. Even public filings can contain hostile instructions or active HTML; render escaped text, keep raw HTML downloadable only as inert attachment if needed, and enforce network allowlists/size limits.

Record run and stage IDs, source/derived hashes, time mode, parser coverage, exact selected/rejected facts, approval revisions, model/prompt versions, queue counts, unresolved dependencies, abstention reason, latency and provider usage if used. Do not log secrets, hidden reasoning or unnecessary provider payloads. Store concise rationale/tool I/O sufficient for audit; document-redacted traces reference local evidence IDs. Counters: acquisition errors, incomplete chains, stale approvals, uncomputed reasons, unresolved/high-priority backlog and export verification errors. Alerts/automation remain proposals only. Deployment first proposal is an offline-capable local CLI/review app; no public hosting or external bank integration is authorized.

## Optional runtime boundary — revised November 9

Canonical optional import is **passive `credit-evidence.import.v1`**, not an action command. Fields: schema version, immutable source manifest and bytes/spans, issuer/as-of, atomic claims, formula references and unresolved items. Bound payload lengths, reject unknown fields/versions and validate each content hash/locator. It carries no approval, identity grant, executable tool call or authenticated role. Runtime treats all content as untrusted evidence, assigns local IDs/ACLs and creates its own `case-proposal.v2`; the import cannot be sent directly to `actions:execute`. Changing any bound source/review invalidates the runtime proposal and approval. Real subject authentication, policy, payload approval, expiry/revocation, idempotency, committed effect and unknown-timeout reconciliation are runtime responsibilities. A credit import receipt is not a commit receipt.

Retire `credit-review.v0.1` command export as an integration recommendation; its original design is retained in the immutable planning baseline and pre-migration archive. Existing local research export remains useful standalone, but is not automatically a passive runtime import. S7-LOCAL builds credit-owned paired schema/denial fixtures with local stub outcomes. The sibling owner must separately adopt the counterpart; real service outcomes and ownership agreement remain H-RUNTIME. No silent sibling edit or cross-project authority.


## Published ratios and amendment-impact graph

`published-ratio.v1` is a distinct lane from S2 contract proposals and Apple accounting. It binds issuer, displayed-input unit/period, source spans/footnotes, signed adjustment mapping, formula AST, published rounding and attributed ratio. States `proposed`, `source_bound`, `reproduced`, `unresolved`; `reproduced` means only tier-one displayed-input agreement. No implicit tier-two conversion. TELUS, GEO and Apple never share a borrower calculation merely to form a demo. Availability, period-end, effective interval and actual local ingestion are separate fields.

`formula-dependency.v1` nodes have issuer/facility, immutable version, typed unit and interval, source evidence, reviewer status, effective/availability ranges and dependencies. Approved acyclic compilation rejects missing/superseded/unapproved nodes. A changed node marks transitive dependent draft calculations/claims/review obligations stale, leaving unrelated draft hashes intact. This does not preserve old whole-packet/term approvals: stale authority is invalidated even where unchanged text remains. Synthetic C13/C14 prove mechanical invalidation/temporal differences; real source interpretation requires independent review. SQLite remains appropriate until workload evidence says otherwise. See the [issue/schema/check register](docs/implementation/COUNCIL-INTEGRATION.md).

## Financial-reasoning component boundary and executable impact

CREDIT-E1 adds a separate allow-list adapter `financial-reasoning-input.v1` for source pre/post text, table and question, with no dataset ID/program/result/gold indices/retriever metadata exposed to the model. Private `financial-reasoning-oracle.v1` binds external dataset commit/file hash/example identity, target program/answer, exposure and evaluator versions. Shape-validate text/table; do not call upstream historically leaking table-to-text preprocessing. Evaluation identity includes source/context hashes so changed issuer/period is a new input, never relabeled as an unchanged task. Public dev labels are external authors' component labels, not banking expertise, secret holdout or independent study. Model cannot read the private evaluator through its tools. Unit inference from unstructured benchmark text stays uncertain.

The amendment report emits a minimal transitive dependency slice, cause category (definition/source revision/applicability/input/reviewer approval), before/after hash and draft/approval state. A same-value result from changed material evidence still invalidates authority. Irrelevant/inapplicable changes retain result with an explicit reason. Synthetic mutations are labeled; no invented actual agreement event. Existing passive runtime import remains canonical.
