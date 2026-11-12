# Run the S2 term and calculation workflow

S2 adds local, persistent term proposals, decisions and exact contractual arithmetic. It runs with the existing Python standard-library CLI; no provider or server is involved. [S1](RUN-S1.md) remains the evidence acquisition/import layer. The positive fixture below is entirely synthetic, unrelated to GEO and not an expert-reviewed contract.

## Reproduce the observed engineering workflow

```sh
python3 -B scripts/verify_s2.py --out artifacts/my-s2-proof --real-manifest corpora/local/geo-web-excerpts/manifest.json
```

Choose a fresh output directory. The driver actually runs 18 CLI commands and retains their outputs: imports a synthetic agreement, extracts two cited schedule candidates, proposes definitions, observes uncomputed before approval, records a `synthetic_test` decision, computes 600m/200m=3.00 with 0.50 numerical headroom to a 3.50 maximum, creates a changed version, rejects reuse of the old approval, checks history/idempotency and leaves the actual GEO excerpt request uncomputed. It executes no real-source approval, network request or provider call. Omit `--real-manifest` to exercise only the committed synthetic fixture.

For individual commands:

```sh
python3 -m credit_monitor --store artifacts/s2-data import --manifest evals/fixtures/synthetic-c05/manifest.json
python3 -m credit_monitor --store artifacts/s2-data extract-terms --document <imported_document_id>
python3 -m credit_monitor --store artifacts/s2-data propose-terms --proposal evals/fixtures/synthetic-c05/proposal.json --expected-revision 0 --key my-proposal
python3 -m credit_monitor --store artifacts/s2-data terms --version <version_id>
python3 -m credit_monitor --store artifacts/s2-data decide-terms --version <version_id> --proposal-hash <proposal_hash> --expected-revision <revision> --decision approve --scope synthetic_test --reason 'Synthetic engineering test only' --key my-decision --attest-reviewed
python3 -m credit_monitor --store artifacts/s2-data calculate-contract --version <version_id> --testing-date 2025-06-30 --as-of 2026-11-09T23:59:59+00:00 --mode source_available
python3 -m credit_monitor --store artifacts/s2-data term-history --version <version_id>
python3 -m credit_monitor --store artifacts/s2-data contract-calculation --id <calculation_id>
```

Use returned IDs, hashes and current revision, not literal placeholders. `propose-terms` accepts an exact current family revision and idempotency key. Same subject/action/resource/key plus the same canonical payload returns the original version; changed payload conflicts. Two concurrent writes at one revision commit one edit and return one conflict. Each successful proposal or decision increments the family revision. Revising any definition/input/threshold/exception creates another immutable term version, superseding the previous one. Rejection records history and removes current calculation eligibility. A later recorded result view reports current vs stale/unapproved eligibility without rewriting the historical result.

## Proposal contract

The committed [C05 proposal](../../evals/fixtures/synthetic-c05/proposal.json) is a complete schema example, not a template for inferring a real borrower's inputs. Root fields include canonical issuer, explicit borrower names and consolidation scope, agreement family/facility, source kind/document IDs, effective interval, explicit testing dates, four-quarter measurement interval, terms, threshold schedule, exceptions and unresolved items. No issuer-to-borrower equivalence is inferred.

Every term declares its kind (`input`, `definition`, `addback`), unit, source spans, unresolved fields and applicable input period. Definitions use a closed JSON AST and exact dependency references. The root must be an explicit ratio definition, not a supplied ratio value. Inputs distinguish instant observations from four-quarter durations. Addbacks require a cap and eligibility interval; caps are enforced and repeated addback dependencies are blocked. Exception effects needing interpretation remain unresolved; S2 only accepts an explicitly reviewed `resolved_no_effect` disposition. It does not implement every possible contract feature.

Operations: `sum`, `subtract`, `divide`, `min`, `max`; references and explicitly unit-tagged constants. No arbitrary Python/expression evaluation. Formula/reference depth and size are bounded. Missing definitions/formulas, cycles, unsupported operations, absent evidence/caps, unresolved applicability/exceptions, overlapping schedules or a gap at a testing date prevent approval/calculation. Period mismatches, incompatible units, unsupported testing dates or nonpositive denominators return `uncomputed` with null value, never a default zero or headroom.

Arithmetic uses exact fractions. Results expose numerator/denominator and a two-decimal display. Threshold comparison preserves literal `<=` or `>=`; headroom direction follows that comparator. An `arithmetic_satisfied` boolean is a numerical relation only, not covenant compliance. Source facts, contractual definitions and accounting indicators remain separate. S3 supplies broader comparable-financial-fact integration; S2 input records are explicitly proposed/reviewed contractual inputs.

## Source binding, approvals and time

Every evidence span must match the exact normalized text/hash/offsets of its source. Proposal closure is bound to the complete currently imported family source inventory, declared definition graph and input mappings. Partial/quarantined documents, missing predecessors, mixed origins or missing span documents prevent approval. New source bytes/inventory changes stale the binding. Old approved versions and stored calculations remain inspectable but cannot be reused as current authority. SHA hashes protect integrity; they do not authenticate legal authorship, semantic support or completeness of all borrower information.

The local CLI records the OS uid as subject. Actor identity cannot be injected through proposal JSON. `TermService(role="proposal_only")` can submit/read proposals but cannot record decisions; future model tools must use that capability and exclude the approval command. `decide-terms` is a trusted local-operator interface. It does not secure the machine against another process/agent with the same OS account or authenticate qualifications. The trusted agent must not call it to impersonate human review.

Synthetic sources require `synthetic_test` scope. Real sources require `human_review` scope plus explicit attestation of competence and reviewed applicability/definitions/inputs/exceptions; the record remains `operator_attested_not_authenticated`, not independent validation. No real-source approval was executed during this slice. Today's actual GEO captures are excerpts, so their source/definition coverage cannot pass the gate. The real request stays `uncomputed` and human validation pending. A real pilot still needs the qualified reviews in OPEN-QUESTIONS.md.

`source_available` uses the existing conservative filing-date eligibility and can perform an explicitly retrospective calculation using later operator review. It does not claim the decision existed at the historical cutoff. `system_known` additionally excludes captures, proposal creation or approval decisions after cutoff. Full historical reconstruction of changing decision state and integrated memo replay remain later work.

## Extraction and limits

`extract-terms` is a conservative heuristic candidate reader for Section 6.09(a) total-leverage schedules with supported date/table forms. It keeps row and surrounding covenant-section source spans, comparator/testing-rule evidence and unresolved reference markers. It cannot infer contractual EBITDA, private inputs, legal effects or complete amendment applicability. Missing/malformed/unsupported section structure returns `needs_review`; candidates never become approvals automatically. Synthetic tables have been exercised; no real full-document extraction accuracy, large-document performance or broad agreement coverage is claimed. The real GEO excerpt contains no complete covenant section, and the observed output correctly has no threshold candidates.

S1 memo/export behavior remains unchanged. Contractual calculation records are inspectable through the CLI but are not yet integrated into memo export/replay; S5 owns that integration. No UI, model proposals, general XBRL selector, independent labels or user study is delivered by S2.
