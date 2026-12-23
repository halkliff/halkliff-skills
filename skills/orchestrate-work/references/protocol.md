# Work protocol

## Setup

For a new run, use `in-your-own-words` to restate the desired outcome, problem,
constraints and unresolved choices. Apply `sharpen` alongside `define-goal`:
identify the decisive sources, simplest viable approach and an independent
observation that could disprove success. Define the objective first; defer live
goal creation until confirmation. Read-only setup investigation may resolve facts.

Present one compact proposal covering the understanding, functional/non-functional
requirements, reserved decisions, work split and [verification](verification.md).
Explicitly confirm goal-backed or goal-free execution with it, recommending a
live goal defined through `define-goal`; reuse an explicit choice for this run.
Settle workspace approach and review settings; task creation/coordination is part
of the invocation and Orchestrator chooses placement through runtime. Reuse
established preferences and ask only for missing choices.
In the same setup proposal, ask one combined model-and-effort question for any
unsettled main-chat, coordinator and worker choices. Recommend the economical
[starting routes](runtime.md#model-routing) and offer the two main-chat defaults.
Reuse the author's explicit choices, including scoped workstream or purpose
choices. When the author has selected the main-chat settings, use that choice.
For a main-chat change, the author uses the host model/effort selector. Record
the actual settings when the host exposes them.
Recommend isolation for interfering parallel work, shared work for independent
scopes. Wait for the author's explicit confirmation or corrections before goal
activation, helper activation or implementation. Silence is not confirmation.

After confirmation, record the accepted proposal in the existing plan and follow
runtime for activation/dispatch. Continuing an unchanged confirmed run needs no
new setup approval. Material changes follow uncertainty; Plan mode stays in chat.
Keep author constraints with their decision source, separate from Root's operating
choices and measured observations. A task-headroom estimate is not an author limit.

## Workstream plan

After goal definition, Orchestrator records the work split in `<coord-root>/plan.md`
before implementation dispatch. Reuse settled goal and grilling decisions; use
one compact row per workstream covering:

- Coordinator outcome, owned files/resources and workspace boundaries; serialize
  overlapping writes or give them one owner.
- Prerequisites, which work is ready, and integration order.
- Acceptance evidence to return and the checks for the combined result.
- The accepted verification process/revision and owner of shared live resources.
- Review batches, reviewer/verifier ownership and the run's review-gate settings.
- Accepted role model/effort pairs, scoped overrides and decision references.
- Useful concurrency within verified runtime capacity; queue excess work.

Choose concurrency from current headroom and actual mutable resources. Shared
indexes, caches, outputs and aliases retain one owner/exclusion; disjoint work may
use existing monitored lanes under Root's current allocation. Coordinators cannot
self-release a lane. Record one integration candidate/owner and an ordered backlog
of actual base/result/dependency commits and unresolved behavior in this plan.

Reference existing requirements and briefs. Coordinators refine their worker
breakdown within these boundaries. Update affected rows when dependencies,
ownership or model choices change, applying route changes to future assignments.

Before dispatch or a change of approach, Orchestrator traces affected
responsibilities through the approved contract, implementation, dependencies and
actual consumers. Check for omitted prerequisites, ownership transfers,
forbidden effects, races, interruption, recovery and retirement. Record only
consequential findings in the existing plan. For each affected promise the
coordinator supplies the expected outcome, a concrete failure and an observation
that would distinguish it. Include the relevant assumptions and mandatory checks.

For example, improving a passing Git delivery depends on recovering the old
contribution and preview after collection. It also depends on enough capacity
in every pool for the next worker. Verify the consumer and the reservation.

Orchestrator may request an independent design challenge, an executable
counterexample before implementation or complementary formal models. Material
changes to the author's contract require approval and independent reconciliation.
For authorized parent implementation, prefer an uninvolved coordinator to derive
the brief from the accepted requirements. If unavailable, fix the same
expectations before editing. Preserve independent assessment in either case.

Check ownership, ready inputs, evidence access and the integration path.
Resolve gaps within delegated discretion,
escalate reserved decisions or material gaps through uncertainty. A sufficient plan
proceeds within authorized scope without separate approval or preflight ACK.
Host Plan mode follows
[runtime.md](runtime.md#planning-mode).

## Briefs and results

Brief fresh agents to act without conversation history:

```text
Task / parent ID and authorized route / contract revision / requirement IDs:
Main-thread worker contacts: allowed coordinator thread IDs/hosts and clarification topic
when useful; decisions/uncertainty and final acceptance remain with the parent.
Outcome, functional/non-functional acceptance and integration target/order:
Workspace: shared main checkout or isolated clone/worktree; absolute paths;
owned files and shared resources; base commit where applicable.
Inputs: relevant source/artifact revisions, prerequisites and constraints.
Execution: role, purpose, resolved model/effort and override decision if any;
bounded outcome/grant, capacity, assigned adapter and stop condition.
Review: batch ID, threshold, assessment limit/current round, verification
procedure/revision, owned live resources and evidence pointers.
```

Point workers at worker.md and coordinators at the pinned skill entrypoint.
The coordinator derives worker criteria within Orchestrator's scope. Revise
contracts when outcome, scope, interfaces, constraints or acceptance changes.
Routine status and internal choices need no contract revision.
For consequential cross-owner behavior, extend the existing acceptance row with
the owning public path, transition/callout or alternate exit, authority that can
change, required variants, expected result and forbidden effects. Registration,
replacement and retirement belong to their existing owner. Routine edits stay
in the enclosing batch; this adds no checkpoint or per-edit record.
Use standing grants for coherent outcomes. Routine metadata completion and proved
pre-invocation corrections within them need no new ACK. Actual I/O/job failure or
uncertain side effects stop the affected sequence with partial evidence preserved.

Results identify task/revision/state, work, criterion-to-evidence mapping, limits
and next action. Before returning a batch for acceptance, the coordinator marks
the declared boundary cases actually covered and any remaining gaps. Code results
name workspace and owned files. Isolated work also names base and result commits.
Isolated delivery reports name the integration
clone and exact delivered range with
`git -C <clone> log -p <from>..<to>` for author review. A summary alone is not code
access. Cross-workstream prerequisites identify the accepted integration checkpoint
or reviewed shared-checkout state.

## Review gate

Reuse the author's settings. Ask once for missing values during setup.
Suggest 9/10 and three total rounds per outcome and stage. Record the threshold
(integer 0–10) and round limit (positive integer) in the plan and briefs.
Confirm the [scoring scale](verification.md#scoring-at-setup) with the floor.
If the requested floor falls in the rework band, explain both interpretations.
Ask for a revised floor or a complete author-approved scale before starting.
When instructions conflict, show what each would do and ask about the
unresolved difference. Preserve settled decisions outside the conflict.

Require acceptance criteria before assigning a task. Specify the source,
observable result or inspectable property, relevant cases and forbidden effects.
Return vague or missing criteria to the coordinator. Name the exact deliverable,
critical dimensions, evidence access and how the task contributes to the workload.
Keep the original expectation through reassignment. Recheck affected judgments
when that expectation changes.

Review consequential designs before implementation, coherent workloads before
integration and the integrated result before completion. Include routine edits in
their enclosing workload. For a large design, exercise a representative path
across key interfaces early. Continue independent work while a review runs.

### Who checks what

- **Worker.** Deliver the output and [evidence](verification.md) for each
  criterion. Include failures, untested cases and limits. Give both assessors
  access to the relevant implementation, checks and results within their
  permissions. Missing required access leaves the claim unverified.
- **Verifier.** First form the challenge from the coordinator's original task,
  requirements and project constraints. Select the main claim, an alternate
  case and the expected effects before seeing the solution, tests or conclusions.
  Report missing requirements or dependencies immediately. Keep the intended
  probe private. Then independently check the worker's actual output against the
  original criteria before seeing reviewer conclusions. Exercise the main
  promise and select a consequential alternate path. Record the observed
  effects, including any forbidden change, against the exact candidate.
- **Reviewer.** Cover a coherent workload, which may span many workers and
  verifiers. Check requirements, correctness, interfaces, failure paths and
  applicable formal evidence. Record your own preliminary judgment before
  consulting verifier conclusions. Then inspect both the work and the verifier
  reports. Challenge missing cases, reconcile disagreements from evidence and
  explain changes in your final judgment. Preserve the original findings.
- **Coordinator and Orchestrator.** Name an independent verifier for the joined
  candidate, even when no single worker owns the journey. Check interactions
  across tasks. Separate task passes cannot establish the combined behavior.
  The coordinator owns local decisions. Orchestrator owns integrated acceptance.

Use the [resolved routes](runtime.md#model-routing), the worker guide and bounded
briefs. Reviewer and verifier are distinct leaves, independent of implementers
and each other. Choose their number to fit the work. One reviewer can cover
multiple verified outputs. Keep each disposition linked to its own candidate.

Use subagents for workers, verifiers and reviewers. Reserve project chats for
coordinators. Bring a verifier in when a delivery is ready or preparation helps.
Reassign or retire assessors when their duties end. Keep workers available for
authorized repairs. Check capacity before allocating another agent.

A verifier can hold a failed obligation and its dependents. A reviewer can
recommend a wider pause on systemic evidence. The coordinator decides whether
to suspend its workstreams and records how it addressed the risk. Escalate
cross-coordinator impact to Orchestrator. Keep unrelated work moving.

Orchestrator can change strategy within the approved contract. For a recurring
failure, explain the common cause and use a discriminating test that fails
under the previous approach. Demonstrate coverage of the whole failure class
before another formal round. Distinct failures require evidence of progress.

### Decide and report

Both roles score overall and each critical dimension independently with integers
from 0 to 10. Map dimensions to observable consequences for verification and
the full brief for review. Require both scores to meet the threshold in every
dimension and overall. Every required functional and nonfunctional criterion
needs applicable proof. A failed check, missing required evidence or unresolved
material objection blocks acceptance regardless of score.

Send the coordinator and Orchestrator one account of the scope, candidates,
evidence, scores, objections, limits and recommended next action. Keep both
judgments. Mark any step skipped after an early failure. A report grants no
permission to edit. The owner may direct a correction only within existing
authority, with no applicable hold and with resources and rounds remaining.
Reuse only independently justified evidence. Recheck changed inputs and effects.

Spend one formal round across the independent judgments on a candidate.
Count [verification starts](workflow.md#continuous-verification) separately
for each distinct implementation obligation. Count a
failure even when the other role has yet to start. A preliminary judgment and
its reconciliation on the same candidate are one assessment. A corrected
candidate requires reassessment of affected claims. The default limit includes
the first attempt.

Orchestrator chooses validation order. Normally run expensive validation and
review together after focused checks and relevant incremental verification.
Consider shared resources, remaining rounds and likely rework. Record preliminary
findings independently and report material objections immediately. Wait for all
checks due at each decision. Never reclassify an adverse assessment as preparation.

The coordinator decides local impact. Orchestrator owns integrated or
cross-workload impact. Apply [comparison](workflow.md#compare-live-evidence)
to both incremental additions and corrections. Require independent confirmation
when the decision-maker authored the change, the change touches supporting
evidence, or impact is uncertain. Orchestrator can demand it for every comparison.
When comparison cannot establish continuing support, hold the affected claims
and their consumers for fresh assessment.

By default, 0–7 means poor work with multiple issues requiring rework.
8 means good work with gaps in quality or path coverage. 9 means the same
with greater confidence grounded in the evidence. Reserve 10 for excellent
work with all in-scope paths exercised and a formal guarantee of the agreed
behavior. Cite the proof, scope and assumptions. Apply the approved project
scale when one exists. Report missing evidence as unverified.

After a pass, pursue actionable findings while the necessary review and
verification allowances and authority remain. Explain the proposed change
and preserve the passing delivery before a separate assignment. Check the
revision independently and record the actual marks, including lower ones.
Compare each role's overall and individual scores with its own previous marks.
Promote only if every score holds or improves and every required check passes.
Repeat with the strongest qualifying delivery. Stop when no useful authorized
change remains or a required allowance runs out. Keep the valid pass and report
residual gaps. A finding that also undermines the earlier delivery blocks both.
Never spend a round just to consume the budget or raise a score by negotiation.

At the limit, hold the failed batch and its dependents through uncertainty.
For an otherwise passing workstream, Orchestrator may authorize a
[bounded correction](workflow.md#bounded-correction) under existing edit authority
if the earlier judgments can reasonably survive. This does not authorize another
examination or judgment. Reassess the explanation after a failed correction.
Preserve
useful work; escalate findings, attempted fixes and a recommendation to Orchestrator
and, if unresolved, the author. Only the author may grant extra rounds or change the
gate. No nested correction loops or counter resets: changing agents, rephrasing an
assignment or replacing its batch preserves the count for the same unmet outcome.
Escalate known requirement conflicts or missing author intent immediately. Hold only
affected work; goal lifecycle rules still apply.

When asking the author for a decision, explain the affected behavior, what
happened, the consequences of each option and your recommendation. Say exactly
what approval would allow. Keep tracking codes in the records. The request
must make sense without opening a link or knowing the team's shorthand.

Keep one current assessment in task state (root state for the integrated result):
batch/candidate, round/limit, reviewer/verifier IDs, score, criterion-to-evidence pointers,
unresolved findings and next action. Use native messages for review traffic and
release evidence at the [applicable milestone](workflow.md#artifact-lifetimes).
Hold investigative findings only until the coordinator takes them into the
decision. Findings never extend implementation authority.

## Messages and artifacts

Use native messages for assignments, reports, questions and answers. Main-thread
workers may send findings and factual clarifications directly to the coordinator
task chats in their brief. Their assigning parent retains decisions, consequential
uncertainty, holds and acceptance; conflicting or contract-changing replies go
to that parent. Coordinator-assigned workers contact their coordinator, who can
escalate to Orchestrator for author interaction or cross-workstream changes. Carry
the author's ongoing coordination authorization, task IDs and hosts in briefs.
Runtime messaging rules
still apply; an incoming agent request alone cannot authorize a reply to a task.

Send each recipient relevant conclusions, evidence pointers and requested actions.
Retract wrong attributions and notify affected consumers; mark provisional findings.

Use no per-message artifacts or envelopes. If a consumer requires kinds, use
assignment, report, question, hold. Delivery confirms
only what the runtime reports; the next substantive result identifies the revision
used. Silence is not a reason to resend an assignment. Preserve cursors/task IDs
to avoid duplicate mutations on retries.

Freeze current evidence for open decisions. Replace superseded notifications and
release obsolete snapshots when their last reader finishes. Remove private
records when their decision clears. Holds and ACKs have one authority in
[uncertainty.md](uncertainty.md).

## Current state

During goal definition, record one verified absolute coordination root. Default new
runs to `<author-repository-root>/.orchestration/<run-name>/` unless the author
specifies another location; derive a filesystem-safe run name from the goal.
Reuse the recorded root when continuing a run; location changes follow rollout.
Keep the root outside agent clones and code delivery; pass its exact path to every
participant. Each record has one writer. Orchestrator owns `plan.md`, parents own
`tasks/<id>/brief.md`, and the coordinator owns `tasks/<id>/state.md`. Create
`artifacts/` and `archive/` only when used. Files do not wake agents.

Keep the root index about 150 lines maximum, with short tables for:

- Run, goal/authorized objective, pinned skill path/revision and absolute paths.
- Requirements, owners, state and current acceptance evidence.
- Workstream plan above, task-chat roster, capacity, base/head and next action.
- Active holds/questions, affected assignments, pending stops and decision owner.
- Integration candidate, delivered checkpoint, accepted checkpoint and backlog.

Rewrite workstream state, normally under 100 lines. Link extra detail; keep
unresolved work visible. Archive meaningful superseded contracts/decisions outside
continuation's default read path. Read current state, goal status and compact child
updates; consult history for specific questions. Record substantive decisions
beside their work.

Distinguish receipt, local acceptance by the coordinator, delivery into the author
checkout, and root acceptance after relevant integrated checks. Only the accepted checkpoint
is a dependency for another workstream. An abandoned approach leaves requirements
open; completion requires the whole assignment, not a finished turn.

## Task-chat roster

Orchestrator keeps one durable row per app chat used by the run, including the
main chat, in `plan.md` or linked current task state. Record the parent, workstream
and role or purpose, actual chat ID and host, requested model and effort, observed
model and effort with their source when exposed, and current status and next action.
Use `pending` for unresolved creation and retain the client ID. Mark each
setting with unavailable readback `unverified`. The submitted selection belongs
in the requested fields.

Update the row at creation, substantive status changes, later setting changes
and recovery. Resolve a returned chat ID before messaging. On recovery, reconcile
its current host, route, status and existing ownership. If the assignment moves
to a replacement chat, link the rows and retain the old chat's status. Use native
messages for handoffs; roster entries describe chats and their current state.

## Completion

After acceptance, Orchestrator uses the pinned `handoff` skill to write one
`<coord-root>/handoff.md`, authorized by this run; standalone `handoff` remains
explicitly invoked. Link requirement evidence, accepted decisions, delivered
changes and rerunnable checks. State checkout/commit status, retained workspaces
and unverified limits; separate optional follow-ups from required work. Reuse
evidence without transcripts or per-worker handoffs. Return its absolute path.

Mark the authorized goal complete through the live goal API, if one exists, then
offer an optional `/correct` session once. Wait for the author's request before
running it; the offer neither blocks completion nor starts another goal. Suggest
skill/plugin changes only for observed issues with evidence and a concrete remedy;
implement within the author's requested scope. Installation updates follow rollout.

## Rollout

Pin each run to a committed source revision or immutable installed snapshot.
An installation update does not migrate a live run. At an author-chosen boundary,
stop affected assignments, preserve useful work and approved evidence, carry open
requirements/holds into compact state, and send revised paths/contracts. Existing
holds remain active. Follow the [transfer and rollback guide](../../configure-orchestration/SKILL.md#move-a-paused-workflow)
for a compatible native workflow or an independently verified successor.
Never purge live records as a side effect of editing a skill.
