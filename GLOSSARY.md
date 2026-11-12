# Corporate credit monitoring

Language for reviewing public-company debt disclosures. These are working product definitions, not legal interpretations of an agreement.

## Parties and occasions

**Issuer**: The public reporting entity associated with a filing. An issuer can differ from the borrower or guarantor named in an agreement.
_Avoid_: company as a substitute for every legal party

**Borrower**: A legal person obligated under a specified credit agreement.
_Avoid_: ticker, issuer when the parties differ

**Facility**: A particular lending arrangement governed by an agreement, such as a revolving facility or term loan.

**Review occasion**: A bounded analyst review triggered by a newly available filing or debt amendment for one borrower context.
_Avoid_: continuous credit decision

**Investigation item**: A question or potentially relevant change requiring analyst follow-up, with evidence and an explicit unresolved reason.
_Avoid_: alert as a synonym for a proven breach

## Evidence and time

**Source span**: A locatable excerpt of a specific document version, including the context needed to interpret it.

**Available time**: The earliest supported time a source was publicly accessible through the selected acquisition route. Acceptance time and public dissemination time need not coincide.

**Effective date**: The date an agreement provision takes effect, possibly conditional on events that public evidence does not establish.
_Avoid_: filing date, signature date

**Reporting period**: The interval or instant described by a financial fact.

**Knowledge cutoff**: The time boundary on evidence permitted in a review or replay.

**Amendment**: A modification to an existing agreement. It does not necessarily replace all preceding provisions.

**Restatement**: A correction or revision explicitly established by a source; a changed reported value alone is a revision candidate.

## Terms and measurements

**Accounting indicator**: A financial quantity calculated under an explicitly named analytical definition from comparable financial facts.
_Avoid_: covenant ratio unless contract definitions are met

**Contractual definition**: The meaning assigned to a term by a particular agreement version, including incorporated definitions, exclusions and adjustments.

**Contractual EBITDA**: EBITDA under the applicable agreement's definition and adjustment rules; it is not interchangeable with operating income, a US-GAAP tag or management's non-GAAP measure.

**Addback**: An adjustment permitted by a contractual definition subject to its own caps, periods, evidence and exceptions.

**Testing date**: The date on which an obligation's financial test is applied under its terms.

**Covenant calculation**: Reproducible arithmetic using approved applicable terms and complete approved inputs. It is not a legal compliance opinion.

**Uncomputed**: A requested calculation withheld because one or more necessary definitions, inputs, applicability conditions or approvals are unresolved.
_Avoid_: zero, passed, estimated compliant

**Headroom**: Distance between a calculated measure and an approved threshold in the same units and direction. It has no meaning when the calculation or threshold is unresolved.

**Importance**: A reviewer's task-specific judgment that a change deserves investigation. It is distinct from text difference, legal materiality and predicted default.

**Reviewed memo**: A versioned analyst-approved account of findings and unresolved items, with evidence attached to every factual claim.
_Avoid_: autonomous lending recommendation

**Published ratio reconstruction**: Exact arithmetic on an issuer's displayed reconciliation inputs under the issuer's stated definition and rounding, with source support. It does not establish the operative contract or unrounded underlying truth.

**Operative contract validation**: Qualified review establishing the applicable agreement version, definitions, testing conditions and complete approved inputs for a contractual computation. A published ratio reconstruction alone does not provide it.

**Evidence tier**: The distinction between a source-backed published reconstruction, an independently reviewed operative-contract computation and an unsupported or uncomputed request.

**Sealed ratio cohort**: Previously unexposed issuer/family cases selected and held by an independent custodian under frozen inclusion, split, reveal and run rules. Developer-selected examples are not sealed evidence.
