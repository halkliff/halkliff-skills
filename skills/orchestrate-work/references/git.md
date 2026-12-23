# Git ownership and delivery

Orchestrator chooses workspace mode for each phase, subject to the author's
instructions. Workers may share the main checkout with explicit nonoverlapping
scopes, or use isolated clones/worktrees when isolation helps parallel work.
Record mode, absolute path and ownership in the brief. The author's choice prevails.

Agents may commit in their owned isolated checkouts; worktrees must respect the
author's rules for shared refs. Orchestrator owns integration in either mode.
Never commit, create branches, fetch into refs or push in the author's repository;
deliver accepted slices there as uncommitted changes. The author reviews/commits.
An explicit author instruction can change this boundary. For non-Git work use
scoped versioned artifacts with one integration owner.
In a shared checkout, leave worker changes uncommitted and coordinate operations
that affect shared files or resources. A completed task never releases the main
checkout for removal.

## Choose delivery at setup

Recommend uncommitted delivery unless the author approves a different mode.
Record exceptions separately for each repository, stream and operation.
Private work needs no repository protection changes. For a change request,
inspect effective target rules, required signatures, available permissions
and the exact effect of switching modes. Ask before changing any rule and
verify applied settings. Stop if the provider cannot enforce the required
comparison at the protected operation.

Give each independently checkable change a maintainer, first consumer,
target, dependencies and retirement owner. Reuse an existing request for
that contribution. A coordinator may own a stack. Keep inseparable behavior
together and run the joined consumer with each side missing as a control.
Allow the assigned worker to maintain the request and execute only the
independently checked, accepted landing covered by a fresh grant. Publication
and final approval require separate authority. See the
[local adapter](workflow.md#protected-local-delivery).

## Helper

For isolated clone capture and delivery, use the packaged Python helper;
run `--help` for options:

```sh
python <skill>/scripts/git_workflow.py prepare --author <author-repo> --clone <new-integration-clone> --allow src --untracked src/new-file
python <skill>/scripts/git_workflow.py status --clone <integration-clone>
python <skill>/scripts/git_workflow.py deliver --clone <integration-clone> --candidate <commit>
```

Choose explicit delivery paths and initial untracked inputs. Keep coordination
records outside the selection. The helper captures dirty tracked content using
private index/object storage, commits that baseline only in the fresh clone,
and checks author state and permitted scope before plain working-tree delivery.
The helper refuses linked worktrees, submodules, sparse/assume-unchanged indexes,
custom filters, symlink deliveries and attribute-control changes. Stale state
also fails closed. Inspect the error,
preserve author work and reconcile in an owned clone; never force a patch/reset.
One integration owner serializes delivery. External author edits are not locked;
postchecks detect races but cannot promise rollback of concurrent work.

## Slices

Start workstream clones from the committed baseline; remove their push destination.
Retain source commits. The coordinator reviews base-to-result diffs and evidence. Orchestrator fetches
explicit source refs into its clone and integrates small accepted slices, recording
source-to-integration commit mapping. It reopens local review only for an integration
issue or evidence gap. Avoid ZIPs, whole-repo evidence copies and manual file transfers.

Delivery reports include clone and commit range for
`git -C <clone> log -p <from>..<to>`, preserving slice review in a dirty checkout.
Delivery is not behavioral acceptance: Orchestrator runs relevant integrated checks before
publishing that checkpoint as a dependency. Candidate/delivered/accepted state
lives in [protocol.md](protocol.md).

Workstreams fetch the accepted integration commit and rebase only their unaccepted
suffix using the recorded accepted source cutoff, or cherry-pick that suffix onto
a fresh branch. Checkpoint local work first. Reconcile conflicts within accepted
requirements or escalate; never treat dirty author files as a rebase target.

## Cleanup

Coordinator verifies when workers have finished their assigned work and reports readiness
to Orchestrator with the changes, evidence, remaining operations and any further
need for the isolated checkout. Worker completion alone does not release it.

For local delivery, confirm the actual tree and behavior in the live integration
body, including conflict resolution or squash. Preserve commits needed by live
users. Retire the duplicate once work, dependencies and operations are clear.
Inspect dirty and ignored files, linked worktrees and incoming object users.
Keep the integration body intact.

For autonomous CD, a worker with publishing authority may open a child PR on
the first commit and update that PR. Confirm publication of the exact final
head and local verifier and reviewer clearance against its current target.
Release the local copy then, even while CI delays merge. A failed push keeps
the local copy. Merge promptly into the coordinator feature branch only under
existing authority and current repository rules. Confirm the merge and test
the combined behavior. Keep merged children closed. The feature branch itself
still follows the author's approval and delivery rules.

The assigned owner removes a released clone only after verifying its exact
absolute path against the recorded workspace. Codex-managed worktrees use
`archive_worktree`; preserve needed ignored files separately. Report cleanup or
the retention reason in the existing result/state, without a separate ACK.

Retain the integration clone and delivery state until the run no longer needs
them and the author has committed the delivered work or explicitly authorized
earlier retirement. Release review evidence when its approval clears.

### Integration under target movement

Invalidate stale merge permission on every affected open sibling. Replace the
queued comparison with the newest target for free. Keep independent work moving.
Recheck behavior only for conflict or relevant dependency change. Use the
criteria, dependency contract and actual changes. A clean merge alone cannot
prove independence. Hold unknown impact. Charge ordinary rechecks to the open
child, required rebase, retarget or correction to the target-changing work,
then use authorized reserve or escalate. Charge only once on examination.

For the disconnected adapter, include a complete `dependencies` list of relative
paths in the approved change spec. Include shared contracts even when the child
does not edit them. After `sync-target`, withdraw outstanding permission and
prepare a current preview. Controller `refresh-preview` takes the old `candidate`
and decision `source`. Give `impact` with current `base`, `head`, `independent`
set to true, a `criteria` map explaining why each obligation is unaffected
and an `evidence` reference. Check indirect inputs such as dynamic imports
and configuration searches. If the impact is uncertain, hold that merge.
The adapter checks ancestry, protections, unchanged child,
consumer, changed paths and declared dependencies. Obtain a fresh landing order.
A retarget requires reassessment even at an identical tip. If a released open
child needs work, confirm it remains open, reconstruct from the published branch
and obtain renewed local sign-off. Never restore private history.

A refusal preserves an already executed Git effect as history, even on direct
retry before explicit synchronization. Reconcile a lost reply before granting
a new attempt. For integration the disconnected Git adapter prepares a
verification transaction on the rules, receipt, target and supersession refs.
It holds those locks across SQLite publication. A competing movement before
preparation prevents integration. Later movement requires reconciliation.
Treat the receipt as historical evidence of the checked instant.

This requires trusted local Git, a live lock holder, stable repository
ownership and an adapter that preserves prepared locks. Keep external writers
and changes to hooks or storage outside this protocol. On an interruption
check the protected refs, receipt and workflow decision before continuing.
If the lock holder or storage guarantees are unavailable, hold integration.
