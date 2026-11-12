# Credit implementation loop

Authorized 2026-11-09 by “GO through and create a loop that will build out the entire project”. This authorizes building the local product described by the packet; it does not validate contractual interpretations, authorize deployment or establish effectiveness. The [original planning packet](../planning-baseline/README.md) is frozen with original hashes. The current [product ACs](../specs/product.md), [architecture](../../ARCHITECTURE.md) and [evaluation](../../DATA-AND-EVALUATION.md) remain the technical contract.

## Execution and scope

One T3 schedule, bound to this existing thread, activates the same gpt-6.1-sol owner with inherited settings every ten minutes. This is a continuation cadence, not a deadline, per-slice time budget or promise of background execution when T3/host is unavailable. Do not start new top-level threads, nested model loops, cron/systemd jobs or duplicate scheduled tasks. The local controller does not invoke an LLM or run arbitrary commands: T3 executes the skill, the controller serializes claims and records evidence.

Each activation resumes an unfinished slice or selects the next eligible engineering slice from [queue.json](queue.json), implements its end-to-end outcome, runs actual interface checks and records evidence. A slice may span activations; do not cut acceptance to finish before the next tick. Continue eligible engineering even when domain validation is pending, provided it does not use unapproved real inputs as truth. Never replace the model-bearing capability with a hardcoded demo; implement restricted proposals/tool adapters and replay/negative tests, while recording live-provider checks pending if authorization is absent.

Scope covers S1–S5 completely, S6 evaluation/reviewer/study tooling and local S7 runtime contracts. Optional research extensions (OCR, graph storage, new accounting regimes, hosted multi-user deployment) remain separately justified extensions; “entire project” does not authorize automatic banking actions or an unbounded feature hunt. The queue includes final integrated acceptance and a delivery pass. The loop cannot make independent practitioners or human study participants appear. It must stop with those gates pending rather than continually retrying or marking them passed.

## Durable control

Controller: `python3 scripts/build_loop.py`. State and lock: `.build-loop/state.json` and `.build-loop/lock`, intentionally ignored. Evidence: `artifacts/loop/<slice>/<attempt>/`. State uses OS file locking plus fsync/atomic replacement for mutations. Persistent active owner is an additional coordination guard; it has no timeout that silently permits a second builder. Claim concurrency is checked before any edit. This is a local coordination control, not a security boundary against an authorized agent changing the files.

Commands:

- `status`: show statuses, active owner, schedule ID, eligible work and human gates.
- `claim --owner <thread-id/run-label>`: claim first dependency-ready slice, or resume it for the same owner. Other owners receive `busy`. Read its description and requirements before editing.
- `finish --owner <owner> --report <path>`: complete only the claimed slice with passing command logs, verified artifact hashes, required AC coverage and explicit limitations. Report syntax below. Failure does not advance.
- `fail --owner <owner> --reason <specific-failure>`: consume the single corrective pass allowance for this slice, keep it active and record evidence. A second reported verification failure blocks the slice and releases ownership. Initial construction is not a failed verification. Do not hide a failing check or reset the allowance with another activation.
- `block --owner <owner> --reason <missing-input-or-decision>`: release a blocked slice without pretending it passed; independent eligible work may continue. Required dependency descendants stay blocked.
- `unblock --slice <id> --reason <actual-new-evidence>`: resume only after the cause changed; does not erase failure history/repair count. A second-failure block needs user direction, not automatic unblocking.
- `recover --owner <recorded-owner> --reason <evidence-no-writer-remains>`: release an interrupted claim only after reconciling the T3 run and checking work; never steal based on elapsed time. Already written artifacts remain for inspection.
- `bind --task-id <returned-id> --thread-id <existing-id> --next-run <returned-UTC>`: persist the actual schedule receipt.
- `pause` / `resume`: explicit user controls. Pause blocks fresh claims; it does not cancel a running provider/process. An active owner may checkpoint but must honor pause and stop implementation. Resume does not reset failures or create another schedule.
- `check`: validate configuration pins and stored accepted evidence hashes. This confirms integrity, not test truth or domain expertise. It never executes report commands.

The schedule prompt must begin with the project skill and controller status; it must not discover its own task by listing schedules. The actual task ID is stored by the setup owner and in the prompt. On no eligible autonomous work, completion, exhausted corrective allowance with no independent work, user pause or a required execution-owner decision, disable that task with `update_scheduled_task(enabled=false)`. If disable fails, retain `disable_pending`, retry only the disable on the next wake and do no implementation. Never create a replacement task to bypass a block.

## Evidence and gates

A finish report is local JSON with `slice_id`, `summary`, `covered_criteria`, `artifacts` (relative paths to SHA-256), `checks` (actual command, integer exit_code 0, nonempty log path), `limitations` and `human_validation: "pending"`. The controller hashes nonempty artifacts/logs and checks AC IDs. It does not execute or authenticate claimed tests. The agent must actually run commands first, inspect logs/failures and retain their provenance, environment and current source snapshot. No invented logs, fixture-only UI claims, copied upstream scores or independent-review claims.

Before finish, copy relevant implementation sources into the evidence directory or retain a reproducible source archive/manifest and actual Git commit if present. Source snapshots and logs remain immutable after acceptance. Future slices may edit working sources but must run affected regressions; old evidence describes its old source snapshot. Final integrated acceptance checks current sources across all implemented behavior. Current workspace initially has no Git repository; initializing a local repository is permitted for implementation, but no push/PR/publishing authority is implied.

Human gates in the queue never become passed automatically: domain interpretations/labels; user workflow study; source redistribution rights; provider egress/spend/live performance; and cross-project runtime integration. Real contract computation remains disabled for unresolved inputs/approvals. Tests can use clearly synthetic positive cases. A developer action during tests is not a practitioner's approval. Prepare review packets and import validation, not fake labels.

Controller-derived statuses distinguish `ready`, `running`, `blocked`, `paused` and `engineering_complete_human_validation_pending`. Even after all machine slices pass, AC-12 and effectiveness remain pending until observed. Final handoff lists implemented criteria, commands, artifacts, failures and pending gates. “Project validated” is not a synonym for “engineering queue complete”.

## Machine and design discipline

Read the local/global AGENTS instructions on each activation. Preserve existing files/unrelated work. No sibling writes. Read-only reuse needs license and exact pinned compatibility checks. Full test/build/browser batches use `/usr/bin/python3 /home/rahil/.t3/projects/main/scripts/workload_budget.py run --project /home/rahil/projects/bank-ai-credit-monitor -- <command>`; inspect capacity first and follow the CI policy. No model conversation/server holds that slot. Local light checks are direct. Use owned disk scratch, not heavy /tmp builds.

UI slice reads `/home/rahil/.agents/design-routing.md`, `rahil-design`, `design-system-workflow` and the appropriate single-page design skill before producing UI, plus language skills if TypeScript is introduced. Verify actual interface behavior with allowed local tools; T3 preview tools cannot verify the agent's own edit. Keep model instructions away from filing text; render source content inertly. No external messages, bank writes, deployment, provider purchase or autonomous lending/legal opinions.

## Explicit council contract upgrade — November 9, 2026

The owner-thread user directed incorporation of the reviewed addendum and overriding parent-checked corrections. [Integration register](COUNCIL-INTEGRATION.md) records stable CREDIT-U1–U4/F1–F2 and AC-13–16 without weakening AC-1–12. Additional pending slices S3-PUBLISHED, S4-DEPS and S6-SEALED extend the existing dependency queue. Accepted prior slices retain their original contracts/evidence and repair counters. Canonical optional runtime import is passive `credit-evidence.import.v1`; Runtime creates its own `case-proposal.v2`. Old command `credit-review.v0.1` is historical. No new schedule/provider/authority or scoring loop. The explicit before/after-pin migration receipt preserves owner, schedule, pause and history.
