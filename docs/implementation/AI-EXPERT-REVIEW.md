# Independent AI review — November 10, 2026

**Verdict: approve with conditions for the bounded local research prototype and its developer evidence.** This is not approval of real covenant validity, analyst usefulness, sealed generalization, production deployment or bank use. The numerical-language control finding below remains open. All six human gates remain pending.

Reviewer: a separate gpt-6.1-sol AI execution requested by Rahil. The reviewer inherited the preceding conversation and saw exposed development examples. This is a separate critical review, not a blinded experiment, a second provider, a professionally qualified human opinion or independent human labels. No implementation, historical evidence or approval state was changed. No API spend, external action, sibling write or nested agent was used.

## Finding AI-R1 — medium: numeric words bypass the model number guard

`credit_monitor/model_boundary.py:97` rejects digit characters with `re.search(r'\d', claim['text'])`. It does not prevent a model from stating a numerical result in words. The new manual subscription path uses this same validator.

**Observed reproducer:** `python3 artifacts/ai-expert-review/20261110/reproduce_numeric_words.py`. In a fresh reviewer-owned store, import the real GEO excerpts, prepare a subscription packet, and submit the observation `The leverage ratio is three.` with an exact quote about revolving credit commitments and no calculation reference. The run returns `completed` and retains the invented numerical assertion. The citation is text-exact but does not support that ratio. See `numeric-words-result.json` in the reviewer evidence directory.

This contradicts the broad statement in RUN-MODEL.md that the model cannot supply numerical claims. The concrete code guarantee is narrower: it rejects digits and verifies citation integrity, not numerical-language semantics. Existing tests exercise digit-form numbers and do not cover this bypass.

**Mitigation:** the claim stays `proposed`, semantic review remains required, no deterministic calculation is created and no approval or lending action occurs. This is therefore not a demonstrated covenant-approval bypass. It is still a material boundary/claim mismatch in a financial research application.

**Condition:** repair the number-authority mechanism and test this case, or explicitly narrow the documented claim to the enforced digit restriction and require semantic review of all model-authored quantitative language. A keyword list alone cannot prove that arbitrary natural-language numbers are absent. A stronger design separates server-rendered quantitative assertions from model narrative. Do not describe an exact source quote as proof of entailment.

## Evidence that survived review

- Independent reviewer arithmetic on the retained TELUS transcription gives net-debt/adjusted-denominator pairs `1350/465 = 90/31` and `1411/498 = 17/6`, rounding to `2.9` and `2.8`. The cash offset cap and signed agreement adjustments are included. All three manifest file hashes match. The code uses exact fractions and preserves a distinct `published_reconstruction` tier; it does not claim operative validity.
- Two attempts to reopen the [official SEC exhibit](https://www.sec.gov/Archives/edgar/data/1825155/000162828024021939/q12024exhibit992.htm) timed out in this review. Consequently this reviewer confirms retained-transcription arithmetic and integrity, not a fresh independent transcription of the original or the operative agreement. The developer's earlier successful source check is not substituted for this limitation.
- GEO partial sources cannot satisfy the complete-document/definition/approval gates. Inspection of `TermService.source_issues`, `decide` and `calculate`, plus the focused partial-source test, supports abstention. Exact source/definition bindings and local operator attestations remain distinct from authenticated professional qualifications.
- Accounting is separate from contractual EBITDA: the accounting path only accepts the reviewed Apple issuer/period and explicit USD/context/sign conventions. Contractual calculations require their own complete approved terms. No accounting proxy was found in the reviewed GEO path.
- Temporal code separates conservative filing-date availability from actual system knowledge. Contract calculations check source eligibility, current approval, and proposal/decision timing in system-known mode. The inspected design remains bounded by date-level availability and captured-source coverage; it is not proof of true intraday dissemination.
- Sixteen amendment/dependency tests passed, including source changes with unchanged numerical value, transitive impact, availability/effectiveness ordering, missing predecessors, stale approvals and cross-scope rejection. These are development fixtures, not real amendment interpretation validation.
- Four subscription-exchange tests passed. Request/source binding, response scope, citation integrity, extra-field denial and distinct response/provenance identity work on those cases. Provenance is operator-attested and forgeable by the trusted operator; the documentation says so. The single operator-captured current-session sample is not unattended application performance, prediction accuracy, a robustness benchmark or independent semantic approval.

## Checks performed and exact scope

Reviewer-owned evidence: `artifacts/ai-expert-review/20261110/`.

- `python3 -m unittest discover -s tests/acceptance -p test_subscription_exchange.py`: 4 passed (`targeted.log`).
- `python3 -m unittest discover -s tests/acceptance -p test_formula_dependencies.py`: 16 passed (`dependencies.log`).
- `python3 -m unittest discover -s tests/acceptance -p test_published_ratios.py`: 9 passed (`published-corrected.log`). An initial wrong discovery pattern ran zero tests; that log is retained as `published.log` and is not counted as validation.
- Two explicit `TermsAcceptance` cases covering partial real-like sources and temporal cutoffs: 2 passed (`term-gates.log`).
- `check_sources_and_arithmetic.py`: passed retained-input hashes and independent exact arithmetic (`arithmetic.json`).
- `reproduce_numeric_words.py`: reproduced AI-R1; this adversarial check demonstrates a failure, not a pass.

These are 31 targeted test executions, not a rerun of the full suite. The parent-reported 142-test suite is not counted as independently rerun here. No browser, Safari, physical iPhone, accessibility, user-study or production exercise was performed. Ongoing UI changes are outside this verdict.

Exact SHA-256 values for reviewed source, contract, tests and inputs are in `reviewed-source-hashes.json`. Those bytes, rather than future working-tree contents or an older archive, define this review. Any later implementation change needs its own verification.

## Approval limits and remaining human gates

The engineering evidence is suitable for an honestly labelled local research demonstration, subject to AI-R1's condition. It does not justify a compliance determination, a model-quality score, analyst-savings claim, unseen-cohort result or public release.

`H-DOMAIN`, `H-STUDY`, `H-COHORT`, `H-PROVIDER`, `H-RIGHTS` and `H-RUNTIME` all remain pending under VALIDATION.md. A separate AI reviewer cannot supply professional qualifications, actual analyst observations/consent, independent-custodian secrecy, provider/data-policy decisions, redistribution rights or real two-service effects. No assumed person, session, approval or expertise was recorded.
