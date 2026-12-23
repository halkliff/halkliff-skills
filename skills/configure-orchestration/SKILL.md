---
name: configure-orchestration
description: Preview the effective settings of an orchestration or apply an approved change to a specific existing run. Invoke explicitly.
---

# Configure orchestration

Translate the request into the smallest proposed TOML edit. Identify the
owner, layer and scope. Resolve factual details directly. Clarify only
unsettled consequential choices. Keep the author's words and reference
separate from the proposed values. An estimate is never an author limit.

Resolve the sibling `orchestrate-work` from this installation. Use its
[settings and request formats](../orchestrate-work/references/workflow.md).
Run `python -B <skill>/scripts/configure.py ACTION` with a UTF-8 JSON request
on stdin. Exit 2 indicates refusal. These commands cannot start a run,
enroll a participant, activate hooks or grant work.

1. Inspect all layers, in order of increasing precedence, from personal and
   project to run and workstream. Omit unused layers. The effective JSON
   contains origins and a deterministic revision. Use the accepted pin for
   an existing run. Preserve the old execution bytes.
2. Use `propose` for a simple numeric assignment in a `[limits]` table.
   Pass the absolute file `path`, SHA-256 of its original bytes as `before`,
   the limit `key`, integer `value` and original `request`. Check the returned
   TOML, differences and digest. The helper edits no file. For a route
   change, new key or unsupported form, prepare a minimal edit with the
   owner's editor preserving comments, line endings and unrelated text.
   A route replaces the entire role, model and effort together.
3. Use a private proposed layer inside the approved directory. Use `preview`
   with the same settings object as the workflow. Check the effective
   result against the request, especially higher-priority overrides. At
   setup, hand the revision to the orchestrator for confirmation and stop.
4. For a running workflow, send `impact` with the absolute `coord` and a
   `command` containing `actor`, `run`, current `revision` and
   `args.settings`. Show owners, current and proposed values, affected
   outcomes, risks, placement requirements and suspended actions. A
   setting alone confers no authority. Hold a missing guarantee.
   After a runtime switch or cancellation, include the current
   `command.epoch` from `status.runtime.epoch` for both `impact` and
   `configure`.
5. After the approved controller confirms the exact change, use `configure`
   with the same envelope, a fresh stable `command.operation`, and
   `args.expected` from impact plus `args.approval` referencing the
   decision. The controller checks approval provenance. Never apply
   a different edit with that approval. Keep proposals separate from
   accepted files. Editing a personal default requires separate scope.
6. On response loss, replay the identical operation for its receipt.
   Read back the current revision, limit history and affected work.
   Confirm cessation, refresh changed placements, resolve corrections
   and revalidate before reuse. A settings change cannot clear a pause,
   erase a review round or add investigation capacity.

## Move a paused workflow

Use this procedure when an existing native workflow needs a separately
qualified version of its Python code. Installing a new package leaves
existing work on the old version. The workflow checks the selected
installation and command generation before an effect. That prevents an
old command from taking effect after a switch or a rollback.

### Choose a path

Keep both installations immutable at their original absolute locations.
Verify both packages, dependency revisions, settings, caller behavior,
controller identity and still-applicable approvals. Protect the coordination
directory and installation trees against other writers. Check the actual
caller and sender. An actor name or approval string cannot authenticate them.

Use a direct switch only for a compatible native workflow with a recorded
`runtime` in `status` and the same controller, state format, guard code,
project and checkout. Verify compatibility independently. Matching guard
bytes alone cannot certify a changed dependency. Use the successor procedure
below for older controllers, changed guards, different owners, desktop hook
sessions or unverifiable compatibility. Never edit a live database to upgrade it.

### Direct switch

1. At the approved boundary, suspend dispatch, subscriptions that might
   launch work and scheduled monitors. Confirm each worker has stopped.
   Reconcile in-flight effects, target refs, landing authority, reservations
   and charges. Hold every open outcome. Keep existing holds and unconsumed
   notices. Preserve the old pin, a consistent backup and the evidence.
2. Keep three separate, nonempty regular files in the coordination root.
   The plan maps work, owners, gates, consumed rounds, exceptions, pending
   decisions and withdrawals. Verification lists claims, candidates,
   objections, cases, evidence and unresolved proof. Custody records exact
   paths, digests, receiving owners, recovery and cleanup obligations.
   Use simple local filenames ending in `.md`, `.json` or `.txt` up to 8 MiB
   each. Check linked artifacts separately.
3. Use `configure.py` from the indicated installation for each step. Send
   the existing `coord` and `command` envelope. Use the current `run` and
   `revision`, the controller as `actor` except at verification, and a
   distinct stable `operation` for each step after preview.

| Action | Caller and command arguments |
|---|---|
| `migration-preview` | Current installation. Pass `target` as the absolute directory containing the target skills and `records` as a map from `plan`, `verification` and `custody` to filenames. Inspect both pins, current epoch, record digests and operational snapshot. |
| `migration-stage` | Current installation. Supply the exact returned `proposal` and `approval` referencing the author's decision on that proposal. Save the returned `id` and `expected`. Ordinary writes, including dashboard publication, are suspended. |
| `migration-verify` | Target installation. An independent enrolled verifier compares the staged facts and proof with the original records. Pass that verifier's identity, the stage `id`, `expected` and the report reference as `source`. Hold on any discrepancy. |
| `migration-apply` | Target installation. Supply the same `id` and `expected`, with the controller's decision as `source`. The workflow rechecks the checkpoint and switches the selected runtime in one transaction. |
| `migration-abort` | Current installation before selection. Supply the stage `id`, `expected` and cancellation `source`. This ends a pending transfer and retains the old selection. |

On a lost reply, retry the same migration request from the same installation
with its original operation ID. A receipt describes history. Confirm the
actual selection, pending transfer and `runtime_history` through `status`
at the current pin. If uncertain, try read-only status at each retained
pin. Hold on contradictory or missing results. Both cancellation and
selection advance `runtime.epoch`. Reconcile the saved plan and evidence
with the operational state before authorizing further work.

For rollback after selection, repeat the same approved, independently
verified procedure in reverse against the **current** state. Restoring a
stale copy could lose charges, withdrawals and other intervening decisions.
Preserve the original history. Recheck affected claims on the new inputs
prospectively. Only a separate, applicable resumption decision can release
a hold. Recheck the actual authority for each launch.

### Verified successor

Keep an unsafe or legacy workflow paused on its own pin. Prove that old
workers, delayed commands and monitors can no longer act. Reconcile both
sides of each pending effect and charge exactly once. Deliver the three
records, archived evidence, original authority and withdrawal history to
the receiving owner. Independently compare every outcome, rule, count,
exception, open obligation and digest with the original. Record unknowns
and block decisions that depend on them.

Obtain explicit acceptance of the handoff and a separate grant before
starting a successor. Keep it inactive if exclusive control, historical
limits, custody or any other necessary guarantee cannot be established.
Do not initialize a fresh allowance for existing work. A return to the
original owner also requires cessation, reconciliation and a verified
handoff in the other direction. Neither direction grants resumption.
