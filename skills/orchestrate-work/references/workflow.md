# Native response workflow

Use this procedure for bounded text results that a trusted controller can
receive and verify directly. The controller alone runs the commands, checks
message provenance and owns the coordination directory. Reject any request
for a worker filesystem grant. This command cannot authenticate a chat or
sandbox an arbitrary process. Use an independently protected workspace for
untrusted inputs or writers. Hold the affected work if protection is missing.

## Prepare a run

Use Python 3.14 or later and absolute paths. The caller supplies one UTF-8
JSON object on stdin and receives JSON on stdout. A refusal exits 2. Use a
fresh, controller-owned directory with no other filesystem writers. Keep
the contract, SQLite state and retained native results together.

```text
python -B <skill>/scripts/workflow.py preview
python -B <skill>/scripts/workflow.py init --coord <directory>
python -B <skill>/scripts/workflow.py status --coord <directory>
```

Supply absolute paths to regular TOML files in `layers`. Exclude parent
traversal, symlinks and reparse points throughout the path.
Keys are `personal`, `project`, `run` and
`workstream`, in increasing precedence. A later route replaces the whole
pair. Omitted limits stay absent. For example, an author might approve this
run file.

```toml
version = 1

[limits]
threshold = 9
rounds = 3

[routes]
lead = {role = "coordinator", model = "gpt-6.2-sol", effort = "high"}
code = {role = "worker", model = "gpt-6.2-sol", effort = "low"}
review = {role = "reviewer", model = "gpt-6.2-sol", effort = "high"}
verify = {role = "verifier", model = "gpt-6.2-sol", effort = "high"}
```

`preview` takes `layers` (scope to absolute file path), `host`, `project`
(stable ID), `roots` (complete list), `checkout`, `coord`, `controller`
and `contract` (SHA-256 of the accepted contract). Inspect `config`, including
its origins and actual Git HEAD. Confirm authorization separately. Pass
the same object as `settings` to `init` alongside a unique `run` ID,
the returned `revision` and an `approval` reference. A changed preview or
existing database stops initialization. Recover with read-only `status`.
Keep an interrupted database for reconciliation.

## Keep the selected installation

Initialization binds the physical skills directory and the Python entry
points and modules used by the native workflow. Keep that snapshot intact.
Use [the transfer procedure](../../configure-orchestration/SKILL.md#move-a-paused-workflow)
to change installations. Do not substitute another installation in place.

Check `status.runtime` before any effect. After a switch or cancellation,
include the current integer `epoch` at the top of each workflow request
that can change state or publish a dashboard. The default is zero for
a newly initialized run. A coordinator can read the current epoch from
`recover`. An old command remains old even if a rollback selects its
original installation. Read back the effect and reconcile it before issuing
a new operation. Never replace the generation on an old command to replay it.

## Verify local Codex placement

Set `author_constraints.project` in the selected operation policy to an
object with the approved project `id` and all its absolute `roots`. Bind
these from the author's decision before requesting a local project target.
A policy without this binding cannot authorize placement.

Where the selected plugin supports it, run the following before creation
and again with the actual host observations before release.

```text
python -B <pinned-cli> placement --plugin-data <data> --session <parent> --run-id <id> --request <absolute-json>
```

The request supplies the selected `grant`, `role`, policy `revision`,
approved `project_id`, `roots`, `head` and the matching `project` row from
`list_projects`. Use the returned target, model and thinking for the
authorized placement-only chat. To verify, add the resolved `thread_id`,
its `thread` row from `list_threads` and a separate child `report` with
`thread`, initial `cwd`, Git `checkout`, `head`, `coord` and `source` turn
reference. The result is an observation for enrollment. Recheck on reuse
or change. Never fabricate an observation for a missing host field.
This comparison neither launches a thread nor intercepts desktop calls.

## Prepare the assignment and the challenge

On `open` send `responsibilities` with exactly the keys from `criteria`.
Repeat the map alongside revised criteria in a semantic `resolve` review.
For each key supply a credible `failure` and an `observe` procedure distinct
from the expected result. Declare mandatory validation before dispatch.
For example, the following fields belong together in `open`.

```json
{
  "owner": "lead",
  "authority": "approved-menu",
  "criteria": {"close": "no input changes a closed menu"},
  "responsibilities": {
    "close": {
      "failure": "queued keyboard input arrives after dismissal",
      "observe": "change a value while open, close, deliver input and read value and action count",
      "inputs": ["menu", "events", "assertions"],
      "checks": ["journey"],
      "integration": ["application"],
      "reconcile": true,
      "independent": true
    }
  }
}
```

Optional `checks`, `integration` and `assumptions` are nonempty lists of check
IDs. A shared ID denotes the same check across responsibilities. Use different
IDs for distinct observations. Optional `inputs` names every relevant entry in
a canonical native inventory or protected Git paths, including dependencies and supporting evidence
inputs. Omit it when the boundary cannot be determined. That claim then
requires the exact candidate. Include all required formal assumptions.

Use `inputs` for the common boundary. If the two roles rely on different
evidence, add `role_inputs` to the responsibility before assignment.
For example, `{"inputs":["handler"],"role_inputs":{"reviewer":["journey"],"verifier":["fixture"]}}`
keeps the handler essential to both. Editing the fixture reopens verifier
support. The reviewer can independently confirm an unchanged journey. A
bounded correction must leave both roles' supporting inputs intact.

Every `ready` and `submit` carries `readiness`. Supply an observed `behavior`,
the list `changed_tests`, `exercised` mapping every listed test to its result
reference, and a nonempty list of `affected` behavior check references. With
no changed tests send an empty list and empty map. Reconcile that list with
the actual change. A declaration cannot detect an omitted test by itself.
With `reconcile` true the coordinator sends `confirm-readiness` with
`candidate`, `reference` to that reconciliation and `criterion` (empty string
for a single submission) before the verifier starts.

Collect the verifier's private `probe` from the original task before giving
access to worker evidence. It contains `main`, `alternate` and `expected`.
Include it on `start-check` or a single-delivery `begin-assessment`. The
controller binds the probe to the verifier and candidate before returning
the payload. A planned rollup reuses earlier examinations. Keep prior
exposure explicit and replace a compromised assessor. The controller cannot
guarantee isolation outside its own delivery route.

## Record a delivery

Replace `status` in the command above with the desired action. Each request
includes the `run` and configuration `revision` from initialization, observed
`actor`, and an `args` object. For task actions, include the stable `task`
and current integer `attempt`, initially zero. Record evidence references
to actual messages and checks. Never copy a worker's claimed actor into
the controller request without verifying the sender.

| Action | Actor and arguments |
|---|---|
| `enroll` | Controller supplies `subject`, selected `route` key and verified `observation` containing subject, host, project, roots, cwd, checkout, head, coord, model, effort and source. Enroll each person once. |
| `open` | Controller names the coordinator as `owner`, the `authority` reference and nonempty `criteria` mapping case IDs to expected observations. Set them before assignment. See the [review gate](protocol.md#review-gate) for the workload and its joins. |
| `assign` | Coordinator supplies `worker`, fresh `observation`, unique `grant`, canonical exclusion ID `resource`, `mode` set to `native`, and estimated additional `memory` in bytes. With an explicit `memory_floor`, supply observed `available` bytes even when the estimate is zero. For positive estimates leave the floor and outstanding reservations free. Use the returned attempt for subsequent actions. |
| `interrupt`, `stopped` | Coordinator or controller supplies a `source` for each transition. Confirm actual cessation before releasing capacity. On confirmation include any partial `observed` cases and separate `primary` and `reporter` failures, even during a hold or withdrawal. Never supply a completed total. Confirm each verifier has released its examination. The same worker can return on a fresh grant. |
| `submit` | Controller records the worker's completed `payload`, `source`, `grant` and `candidate` (lowercase SHA-256 of the exact UTF-8 text). The controller retains the file and releases the reservation. |
| `begin-assessment` | On a single delivery, the verifier supplies the submitted `candidate` before examining it. A successful start returns the snapshot and a numbered `examination`. It spends one examination. Supply that number when the same verifier calls `assess` or `abandon-assessment`. With a complete partial plan, the observations are already available and the response says to reuse them. |
| `abandon-assessment` | The active verifier supplies the same `candidate`, `examination` and a `reason` for stopping. A stopped examination stays charged. Release the reader even if a hold or a correction intervenes. |
| `assess` | Each independent assessor supplies its `role`, exact `candidate`, integer `scores` for `overall` and every criterion, `cases` mapping each criterion to `actual` and `reference`, and a list of material `objections`. Both assessments share a round. Record each task's result even when one reviewer covers many outputs. Reconcile the reviewer's independent findings with verifier reports before recording a final pass. A failure closes the attempt. A rework state still requires a separate authorized assignment. |
| `improve` | After both pass and before acceptance, the coordinator names the passing `candidate`, an actionable `finding` and the decision `source`. Keep the current commissioned `review` binding when required. Protect this delivery and open rework. A worker still needs a separate assignment and grant. |
| `keep-pass` | After stopping and releasing rival readers and writers, the coordinator addresses the current attempt with the earlier `candidate`, decision `source` and its original `review` when required. This accepts the retained delivery if still valid. Continue with the returned attempt number. |
| `hold`, `resume` | Controller supplies the unique matching `hold` ID and decision `source`. A hold allows stopping and confirming a stop. |
| `accept`, `integrate`, `retire` | Coordinator accepts, controller integrates and accounts for retirement. Supply `candidate` and `source` each time. Integration returns the checked text. Confirm its use separately. Retirement requires a reconciled inbox. It removes delivery history. A live dependent retains only the prerequisite and its current authority until that dependency ends. |

Score each criterion independently. A mismatch rules out 10 for that
criterion. A failed assessment rules out 10 overall. Record a valid adverse
assessment even when other criteria fully pass. It uses a round.

Resource IDs name controller-defined exclusions. Resolve physical aliases
before assignment. A recorded stop, evidence reference, or matching string
cannot prove the referenced event. Verify those effects independently.
The database serializes local decisions. It supplies no atomic guarantee
over a remote launch, file mutation by another principal or repository merge.

## Continuous verification

Use a new controller database for new runs. Keep an older live run on its
original pin until its owners have accounted for live readers, outstanding
effects and a compatible handoff. Never scan old directories for cleanup.

Choose the smallest obligations with independently observable acceptance
criteria. Plan prerequisites first. Keep each criterion stable through repairs,
transfers and renaming. A controller must confirm a genuinely distinct outcome
before opening another allowance. Configure `verification_rounds` (default 3)
separately from formal `rounds`. Propose `verification_reserve` at planning.
It defaults to zero. Only author approval can raise it. An optional
`verification_ceiling` covers all starts and protects the reserve.

| Action | Actor, arguments and effect |
|---|---|
| `plan-check` | During an assignment the coordinator names a `criterion`, enrolled `verifier`, prerequisite criterion IDs in `requires`, boolean repair permission `repair` and a `source`. Plan every criterion once incremental verification begins. |
| `ready` | Worker sends `grant`, `criterion`, exact cumulative `payload`, its SHA-256 `candidate` and observable change in `source`. The notification returns a ticket with criterion, serial and candidate. Replace queued notifications freely. The assignment remains live. |
| `start-check` | Assigned verifier presents that ticket just before examination. Read the returned snapshot and expectation. Only a successful start spends capacity. Keep the running ticket even if a newer one arrives. |
| `finish-check` | Send the ticket plus `actual`, `reference` and independent `challenge`. A failure also requires a short `failure` description and minimum `reproducer`. A superseded reply cannot approve the replacement. Replacing a prerequisite invalidates downstream proofs and queued deliveries. |
| `abandon-check` | Verifier returns the running ticket with a `reason` even during a stop. Release the reader before migration or replacement. A started check stays charged. |
| `repair`, `strategy-proof` | The coordinator may allow bounded repair of the failed `criterion` with a decision `source`. On recurrence, the verifier must supply the criterion, common `cause`, changed `approach`, discriminating `control`, observed `before` failure and expected `after` result before another check. |
| `charge-check` | Before a start, the controller may bind the ticket to another existing allowance. In `args` supply the ticket, paying `task`, paying criterion as `obligation`, `source` and `reason` of `regression`, `rebase`, `retarget` or `correction`. Keep the open child in the outer task field. A routine dependency refresh stays with the child. A regression belongs to its introducing change. A pre-existing defect stays with its original obligation. |
| `grant-check` | Controller reserves one authorized extra check for the named `criterion` with a `reason`. Expenditure occurs on start. Escalate exhaustion to the author. |
| `investigate`, `resolve-finding` | Reviewer supplies the `criterion`, `purpose`, `finding`, `evidence` and boolean `systemic`. A material finding blocks acceptance. Its author resolves it with the criterion and new evidence. |
| `suspend`, `release-group` | Only the coordinator can suspend its workload on a systemic finding. Use the same task and give a decision `source` for each action. Other holds remain effective. |

For a planned delivery, `submit` requires all current proofs for the submitted
bytes. The formal verifier aggregates the exact recorded observations and
references. This spends no additional verification. For a single delivery, record
the start before examining the work. Record both independent judgments against
the same candidate. A verdict spends the formal round separately.

Before correcting a premise, let active verifiers finish or release their
reads. If a planned criterion changes name, include `mapping` in the
criteria review on `resolve`. Map every old criterion to one distinct
current criterion. Carry its spent checks, unresolved findings and dependent
criteria forward. If a live dependent still relies on a retired prerequisite,
keep its allowance and dependency keys until that reliance ends. Reopening
the same prerequisite requires a fresh verifier assignment and current evidence.
It cannot renew the allowance. Recheck the new expectations against current work.

## Concurrent validation

Start review and expensive checks together by default after focused work
passes. Orchestrator can sequence them differently. The reviewer records a
preliminary judgment before seeing verifier conclusions. Record a valid
adverse judgment immediately. Reconcile the evidence before approval.

Use `validation` with the exact `candidate`, declared `stage` and `check`,
`passed` and an observation `reference`. Send true or false for an executed
check. For an unavailable check send JSON null and explain the blocker and
impact in the reference. Only a definitive result can resolve it. The coordinator records
`checks` after submission and before acceptance, and `integration` against
the joined candidate after acceptance and before confirming integration.
An independent verifier records `assumptions` before acceptance. Include
`challenge` with `model_author`, `assumption`, `counterexample`, `consumer`,
`observed` and `limits`. The assumption ID must match the declared check.
Confirm actual independence and examine the evidence.
The reviewer checks that each challenge reaches the promised boundary.

A result belongs to one check and revision. A failed result cannot be
overwritten. Use `catch-up` for pending, unavailable or failed obligations. A favorable
score cannot release work while a required result is absent or adverse.

## Compare live evidence

Apply this procedure to incremental additions and corrections. Work with two
live, immutable deliveries. For native payloads use flat JSON objects mapping input names
to string contents, encoded with sorted keys, literal UTF-8, no insignificant
whitespace. Compare every addition, deletion and replacement. Check the actual
consumer, assumptions and support for the original claim. If any relevant
input changed, recheck that claim and its dependents. Unknown impact holds
the affected work. Never infer independence from file type.

For a completed prerequisite the coordinator sends `compare-check` with its
`criterion`, current `serial`, `previous` candidate, new `candidate`, exact
`payload`, decision `source` and `impact` mapping every changed name to the
reason it leaves the claim intact. Move prerequisites first. Supply
`confirmation` with `verifier`, `source`, `previous` and `candidate` when the
decision-maker wrote the change, evidence was touched or impact required
independent resolution. Set `independent` on a responsibility to require
confirmation for every comparison. Never reuse an unresolved claim. The new
slice and the combined behavior still require their own checks.

For formal comparisons, include each retained claim's prerequisites in
the same role's confirmation. The controller checks their inputs transitively.
Changing dismissal logic invalidates a dependent keyboard judgment even
when the handler is unchanged. A new verifier check cannot replace that
reviewer judgment.

While a passing delivery is protected, each original assessor can confirm
applicability of their own intact judgment through `compare-assessment`.
Send `role`, `original`, `candidate`, `impact` for every changed input,
`support` for every criterion and the basis of the surviving `overall` mark.
Use the original evidence, including the original observations, objections,
formal proof and external inputs. These confirmations do not issue scores,
start examinations, supply missing evidence or replace separately commissioned
exact reviews. They use ordinary resources. An actual new examination requires
an authorized start. A changed judgment requires a formal round.

During ordinary improvement, send only the intact criteria in `support`
and omit `overall` when part of a judgment needs reassessment. The same
assessor then uses `assess` for the remaining cases and scores, a fresh
overall score and any required proof. The controller retains the original
observations, proofs and marks for the confirmed criteria. The normal
verification start and shared formal round apply to new work.

A qualifying mixed result can become the protected pass for the next
authorized improvement. The live decision keeps each observation's author,
original revision, score and proof. Compare the entire change at every
step. A later edit to the original support requires reassessment, even
after several unrelated additions. A rejected revision leaves the strongest
applicable pass available and consumes its actual starts and rounds.

For a protected Git replacement, keep the same approved target revision,
rules, delivery specification, generation and authority. The maintainer
prepares a new exact preview. The controller compares every regular file's
mode and blob in both the contribution and the merged tree. It checks
the two original pins and current delivery refs before relying on a
comparison. Changed or missing boundaries require fresh assessment.

## Bounded correction

For a late isolated error under existing edit authority, even with no
assessment rounds left, Orchestrator can use `correct` on an open verified
delivery. Supply `candidate`, decision `source`, `finding`, existing
inventory `paths` to correct, `worker` and a single-use `grant`. All assessed
input boundaries must be known and disjoint from the edit. Declare a
mandatory correction check in the original brief. Use normal exact assessment
for opaque payloads and commissioned exact reviews. Only the registered
maintainer may receive a Git correction grant.

The coordinator assigns that worker with that grant and normal reservations.
Compare planned proofs to the new bytes before submission. Exercise the
correction and all mandatory checks. Require both original confirmations and
current evidence before accepting. Never weaken a requirement, assertion,
gate or formal guarantee. Earlier work with a failed mandatory check cannot
be restored as a pass.

If a late check fails on an improvement, keep the earlier validated
delivery while correcting the improved one. For example, a test fixture
can have the wrong input even though both assessors exercised the improved
behavior through independent consumers. Compare the repair against the
improvement. Any edit to either assessor's supporting inputs requires fresh
assessment. A correction grant covers one attempt and cannot be nested.

During this correction, the owner's `catch-up` identifies the improvement
in `passing` and the earlier delivery in `fallback`. Both deliveries and
their Git references stay protected. On success, accept the corrected
candidate after both confirmations and current validation. If the improvement
still lacks validation, the coordinator can select the earlier eligible
candidate through `keep-pass`. A failed repair cannot refund either allowance.
Recheck the selected delivery and its evidence before restoring it.

If a failed validation or invalid correction requires fresh assessment, stop
the writer and readers. Reassess the cause. For native work or Git work
before a landing permit, Orchestrator sends `reassess` with the current
`candidate`, `reason` and decision `source` to return the work to ordinary
rework or exhaustion. Recovery consumes the correction grant. Keep the improved
delivery if its own mandatory checks passed and its evidence is current. If
its checks failed, remain pending or are unavailable, keep the earlier
validated delivery when one exists. A failure confined to the correction
does not invalidate its base. Recheck the selected result before approval.
Use the original allowances. A repeated problem requires independent strategy challenge.
After approval, comparisons expire with the private observations. Later
claims must use the current implementation.

## Scoring and improvement

The [default scale](protocol.md#review-gate) applies unless an approved
verification plan replaces it. The floor is `limits.threshold`. A floor in
the rework band stops setup. Each layer replaces the whole `scoring` table.
Use a complete set of disjoint integer bands. Start a band at `good_from`.
Name at least one top-score proof. For example, this project could use
`threshold = 5` in its limits with the following approved scale.

```toml
[scoring]
plan = "verification.md#acceptance, approved by the author"
good_from = 5
bands = { "0-4" = "rework", "5-9" = "good", "10" = "excellent" }
top_proof = { journey = "all agreed journeys in the target environment" }
```

Use the resolved scale from `preview` for all assessors. For each 10, add
an `assurance` entry under that score's key containing a reference per
`top_proof` label. For example, a default 10 for content requires
`{"content":{"paths":"journeys 1–4","formal":"model, invariant and assumptions"}}`.
An overall 10 also requires every criterion at 10 and no outstanding refinement.
The controller checks the supplied references. Assessors check what they prove.

Use `refinements` on `assess` for a list of actionable, nonblocking findings.
The final judgment returns those notes and whether review rounds, verification
capacity and each required resource pool allow another revision. This offer
reserves nothing. `improve` checks again under the controller lock. The worker
still needs the full assignment reservation. Follow the [review gate](protocol.md#review-gate). When
capacity remains, address the findings through `improve` or explain in
`stop_reason` on `accept` why no useful authorized change remains. No action
grants extra rounds. Reserve use still requires an explicit allocation.

`status.passing` lists protected deliveries by task, newest first.
Protection alone cannot establish eligibility. Check a distinct revision
with the ordinary commands. A lower score for either role blocks promotion
even above the floor. Compare every scored dimension of a commissioned
review too. Use `accept` to release the qualifying replacement or `improve`
to protect it for another change. Use `keep-pass` to select the original
after an unsuccessful attempt. Verify the original inputs, bytes, review
and Git pair are still current. A changed premise invalidates affected
approvals. Escalate if neither version remains eligible. Dispose of the
losing delivery and private review material on approval, retaining any
shared bytes needed by other consumers. When transferring ownership, revalidate
the retained candidate. If a second delivery is submitted or verified, include
its digest as `candidate` and the earlier digest as `retained` in `revalidation`.
During correction of an improvement, also include the original validated
digest as `fallback`. All three identities must match at transfer.

For a Git improvement, the controller keeps the exact contribution and preview
commits under private `refs/workflow/passing/` names. Both matter for squash
because the preview need not descend from the contribution. The controller
records a cleanup intent before creating the pair together. A stop between
Git and SQLite leaves the original delivery verified. Use `cleanup` for
pending private refs. A replaced ref or repository stays held for inspection.

After a rejected revision, read `status.passing[].refs`. If the movable refs
still name the rival, have the authorized maintainer reconcile that work and
restore the exact retained contribution and preview in the private repository
before `keep-pass`. This command never rewrites the working refs. A changed
target or policy still requires reconciliation. Promotion, selection of the
original, or invalidation releases only the matching private refs.

## Artifact lifetimes

Allocate temporary directories through `scratch` as controller or coordinator.
Keep the implementation and the author's files outside disposable evidence.
Use `failure` for diagnostics, `review` for current review material and
`delivery` for private builds or tests needed until integration. Put generated
files inside their assigned directories. Avoid links and shared object stores.

- At exhaustion discard failed diagnostics. Keep code, the short explanation
  and smallest reproducer while the decision is open.
- When the worker finishes and verification passes, discard prior attempts and
  captures. Keep one current summary of failure, change and demonstrated result
  and the evidence for the pending review.
- On acceptance remove private review materials and observations. Keep the
  current delivery and the minimum authority to integrate. If a separate full
  independent review was commissioned, set `independent_review` true on `open`.
  Allocate review scratch while the worker is active. Use it as the isolated
  checkout. For native delivery submit the inventory as canonical JSON
  (UTF-8, sorted keys, no extra whitespace). For protected Git delivery,
  check out the preview in both copies, use the target tip as the baseline
  and include every changed path. The controller compares each selected
  file, deletion and executable bit with the protected preview tree. Bind
  the review cases to the task expectations. A supplied package label cannot
  establish that the two inventories match.
  Include `review` with the absolute review contract `path`, `binding` and
  latest `decision` on `accept`. A missing or adverse decision holds release.
- Verify the live integrated result before `retire`. Remove remaining scratch,
  private copies, summaries, replay data and expired links. Recheck the live
  result for later claims. Shared files survive through their last consumer.
- Bind shared results through the input manifest. A registered input holds
  the producer's bytes until the consuming attempt releases them. An expired
  receipt or preview awaiting removal cannot be reassigned.
- A submission reserves its output before creating the file. If interrupted,
  inspect `publication_pending` in `status`. Retry the same operation ID
  or use `cleanup`. Restore any replaced allocation before retrying. The
  controller refuses to adopt unrelated files even if their contents match.
  If an interruption precedes the first identity receipt, check the exact
  name under `unconfirmed_creations`. An existing entry at that name
  has uncertain ownership. Leave it untouched until its owner independently
  identifies and moves it aside. Replay the operation after the name is clear.
- Inspect `cleanup_pending` on a response or `status`. Release locks and retry
  `cleanup` as controller with task, attempt zero and empty arguments.
  Never delete a replacement to clear a failed removal. Reconcile its owner.

After a close, pass the current `status.next_generation` as `args.cycle` on a
new `open`. Use the opened outcome's fixed `cycle` at request level thereafter.
This rejects old callbacks even when a task name is reused.

## Change scope and recover

Use the same controller and absolute coordination path for every action.
Keep an existing run on the build that created it. A new schema does not
upgrade an active run. The controller authenticates the sender, authority,
independent evidence, placement and current host facts before each call.
Only this trusted controller may use the filesystem and the full `status`
view. Native participants receive the narrow response they need.

For a retryable command include a unique `operation` at the top level.
At the same selected pin and epoch, an identical retry returns a historical receipt, even after a subsequent
hold. It cannot publish a second result, release a hold or grant a new
assignment. Changing the request under that identifier fails. Treat
a missing receipt as unresolved until the actual effect is reconciled.
Verify the named bytes before crediting a recovered publication. An
interrupted publication can leave a result file before SQLite commits.
Reconcile identical bytes under current authority. Preserve conflicts.

After authorized continuation, call `recover` with `actor`, `run` and
`revision` only. It reads state without launching work. A replay returns the recorded consequence, such as the stop decision for
an earlier measurement or the original acknowledgement serial. It never
issues a stop for a newer attempt or reopens a delivered notice. Recheck each direct
report and any outstanding effects before resuming. A coordinator receives
its outcomes, relevant upstream states and pending notices. Check
`dependency_pending` for indirect holds or incomplete prerequisites.
A held ancestor suspends monitoring as well as dispatch and publication.
Keep live reservations until physical cessation is confirmed. The controller
also sees grants, charges, terminal records and corrections. Keep prior
versions and rejected evidence. Never infer a resumed assignment from a
new capacity reading, successful recovery or idle chat.

### Controller actions without a task

All use the same run, revision, actor and arguments as `enroll`.

- `impact` resolves `settings` exactly as at setup. Inspect the proposed
  configuration, changed routes and limits, affected tasks, owners and risk.
  `configure` takes the same settings, the returned `expected` digest and
  fresh `approval`. An altered preview, affected set or base revision fails.
  A changed round default applies only to newly opened outcomes. Each
  existing outcome keeps its original cap and scoped extensions.
  Subsequent calls use the returned revision. A different checkout, project,
  controller, contract or coordination root needs a separate transition.
  `refresh` uses the enrollment shape, the same role and a new verified
  placement observation when the selected route changes.
- `record` accepts a stable `id`, `scope`, `owner`, original `wording`,
  dated message `source`, `kind`, `previous` version (zero initially),
  `verifier` and independent semantic `attestation` reference. Only
  `author` records have owner `author`. Identify other records as
  `estimate`, `observation` or `proposal`. Check the original reply and
  observable cases independently. Recording an inference cannot confer
  authority. A correction invalidates all known dependents transitively.
  Before a dependent acts, check its entire prerequisite chain for holds,
  unresolved corrections and incomplete work.
- `allocate` defines an explicit hard limit by `id`, `unit`, `ceiling`
  and `authority`. An optional `parent` must have unallocated capacity in
  that unit. Omit allocations and usage tracking unless authorized.

### Task controls

Supply the stable task ID and current attempt. A label is for display.

| Action | Required effect |
|---|---|
| `depend` | Before dispatch the coordinator binds `premise`, `version` and `source`, or a prerequisite `upstream` with `source` and counterpart `agreement`. Include tests, guides and models in the declared dependencies. |
| `subscribe`, `wake`, `ack` | The coordinator can also follow `upstream` with a `source`. A wake consumes the pending `topic` and `serial` once, only if actionable. Unreconciled reservations defer the wake. Recover lost replies through `awaiting_ack` or replay the original operation for its historical receipt. The current coordinator confirms receipt with `ack` using the same topic, serial and a `source`. Each delivery survives newer events until acknowledged. It confers no assignment. Recheck capacity and placement at dispatch. |
| `reconcile` | After integration, the coordinator evaluates an undelivered update. When it needs no further work, record its exact `topic`, current `serial` and decision `source`. If it changes the result, correct the premise first. This procedure cannot clear delivered notices. Retirement waits for all pending updates and acknowledgements. Closed recipients stop receiving updates. Corrections still propagate through their dependencies. |
| `revoke`, `resolve` | Main withdraws the current `grant` with a `source`. Affected live work keeps its reservation until confirmed stopped. After reconciliation, resolve the current correction `generation` with a `source` in dependency order. For a premise correction also provide `review` with the full revised or reaffirmed `criteria`, an enrolled independent `verifier` and an `attestation` reference. Inspect `criteria_history` before reuse. Explicit holds still require their own matching release. |
| `rename`, `transfer` | Main assigns a display `label` with `source`. A transfer requires the new coordinator `owner`, receiving `receipt` and controller `source`. For a submitted or verified result include `revalidation` with stage `delivery`, exact `candidate`, independent `verifier` and comparison `source`. Invalidate affected work if equivalence is uncertain. |
| `challenge`, `strategy` | A coordinator requests an independent check with a `reason`. Repeated failures also trigger checks. The verifier supplies `source`, common `cause`, new `approach`, discriminating `control`, failing `before` and passing `after` observations. This adds no capacity. |
| `extend` | Only after explicit author approval for an exhausted delivery. Supply the exact `outcome` ID, `stage` of `delivery`, `extra` rounds and unique grant `source`. |
| `budget` | Main binds a leaf `pool` for its unit before the first assignment. Each assignment reserves positive amounts by unit in `reserve`. Concurrent reservations share the limit. |
| `sample` | Main records measured `available` and `used` bytes and sample `source` for a live job. A breached explicit floor requires an actual stop and confirmation. The controller owns monitoring and physical cessation. |
| `failed` | Record worker `grant`, `source`, `disposition` of `failed`, `cancelled` or `truncated` and `observed` case IDs. Keep the `primary` failure and any `reporter` failure as separate references. No complete total is permitted. |
| `settle` | For explicit allocations pass measured `charges` by unit on `submit`, `failed` or `stopped`. An unknown final charge after failure or interruption retains the reservation. Reconcile it with this controller action and a `source`. |

An optional assignment `inputs` object uses version 2 with separate
`current`, `historical` and `shared` maps of names to `file` and `sha256`.
Use private regular files directly within the controller directory with
simple base names and `.txt`, `.json` or `.bin` extensions. Version 1 can
supply `prior_tree` or `original_stock` as its single historical namespace.
Admission checks the bytes and records the normalized version 2 bindings
before committing a reservation. Submission checks them again. For a
complete population, pass unique `observed` IDs and a matching `total`
on submission. Independently compare against the expected population and
actual assertions before making a coverage claim.

## Protected local delivery

The default `inspect-delivery` arguments `{"mode":"local"}` require no Git
protection work. To exercise a stack locally, a trusted controller can use
a disconnected bare repository directly under the run directory. Keep
repository administration, hooks and storage exclusive to the controller.
No remote, shared object store, redirected path or external Git writer is
supported. Coordinate competing ref updates through Git. The adapter
covers ref changes and lost controller replies. Hold operations requiring
hosted PR enforcement, arbitrary writer isolation or recovery from a crash
inside Git's own ref transaction.

Use a dedicated `refs/workflow/` namespace. Its `rules` ref must already
point to a JSON blob such as the following.

```json
{"version":1,"pattern":"refs/workflow/heads/*","methods":["merge","squash"],"signers":null}
```

When required, set `signers` to the SHA-256 of the repository's
`allowed_signers` file. The adapter verifies SSH signatures on both
the contribution and the actual preview against the approved bytes.
The adapter never edits protections. Use a fresh task and bind the
contribution before assignment.

1. Main sends `inspect-delivery` with `spec` as shown below, then
   `bind-change` with that spec, the exact returned `expected` value
   and the approval reference `authority`. The repository is `sample.git`.
   One task owns each contribution. Use `depend` for prerequisites.
2. Assign the maintainer. Prepare the exact `heads/main`, `heads/rate`
   and `previews/rate` refs in the private namespace. The preview must
   have the merged tree and ordered target and contribution parents.
   A squash has only the target parent.
3. For the worker, request `preview-change` with `grant` and `source`.
   Submit its unchanged `payload` and `candidate` under that grant.
   Both independent assessments and coordinator acceptance apply.
4. Main issues `authorize-land` with `candidate`, a unique `permit` and
   `source`. Only the maintainer can request `land` with that candidate
   and permit. Main can `withdraw-land` with both and `source`. Withdrawal
   before the effect invalidates the attempt. Resolve and reassess.
5. Git compares the target, contribution, preview, protection and
   supersession refs in the transaction that writes the target and
   `receipts/<candidate>`. A squash records `superseded/rate` without
   moving `heads/rate`. Recover a lost reply with `observe-landing` using
   the candidate and source. This records an existing effect only.
6. Main uses `sync-target` with a source on movement. Hold stops monitoring.
   On sync, landing observation or a refused stale pair, compare other live
   previews in this repository with their own inputs. A contribution may
   itself be another target. Check repository rules across targets. Record
   authorized Git receipts first and compare outstanding landed obligations
   with the landed tip. Completed history stays closed unless a dependency
   changes or the controller explicitly rechecks the integrated tip.
   Coalesce changes while blocked. Keep historical receipts, resolve
   the current generation, rebind under fresh authority where needed,
   and validate the latest pair. Retarget every survivor of a squash.
   A refresh keeps the original assessment count. The preview list shows
   only the current attempt for each child. A valid replacement releases
   the superseded, unexamined snapshot after its readers have stopped.
   A shared file survives until its last user leaves. Keep actual landing
   receipts separate until the replacement passes verification.
7. Run the landed consumer. For `check-landed` the verifier supplies
   `candidate`, `commit`, `tree`, `consumer`, `boundary` equal to
   `local-git`, `cases` with actual observations and references, and
   `source`. Confirm the exact assertions before `integrate`. Check
   installed, hosted, instrumented and registry variants independently.
   A local Git receipt cannot establish those results.

```json
{"repo":"sample","stream":"totals","change":"rate","target":"main",
 "method":"merge","consumer":"screen.py","maintainer":"one"}
```

## Catch up without resuming work

Use the pinned `scripts/workflow.py` with `--coord` and a JSON request on stdin.
Use the same actor, run and revision envelope for each view. For example, replace
the example run and revision with the exact values from setup.

```json
{"actor":"main","run":"example","revision":"current-configuration-digest","args":{}}
```

Call `catch-up` on demand as controller or coordinator. Start with the
decisions and time-sensitive risks. Report demonstrated outcomes, open
work, gaps and next owners. A coordinator can see other owners’ public
status and dependencies. Only that team's own projection and the controller
can see its attempt detail and flags. The controller mediates access. Keep
the database, raw status, rendered files and other teams' evidence private.
Never route these views to blind reviewers. A catch-up reads current records.
It cannot dispatch a worker, acknowledge a notice, resolve a flag or resume a run.

- Read each idle owner's outstanding list, last disposition, holds, notices
  and charges. A failed or missing delivery remains open. Find the original
  attempt before replacing a worker. Resolve a choice with the author and
  investigate factual questions with the responsible owner.
- Count a demonstrated outcome only with an integrated decision, current
  independent clearance, readable matching result and proven dependencies.
  Check the checkout revision and the current landed tip for a Git delivery.
  Native evidence covers the agreed artifact on the recorded base. A matching
  HEAD alone does not verify unrelated changes or a live product. Recheck
  external evidence before relying on it. Reconcile drift via the applicable
  correction or delivery operation.
- The longest unproved path counts incomplete dependencies. Use it to locate
  the earliest missing proof. No duration model is available. Give no ETA.
- Check live reservations, unsettled charges, retained evidence and incoming
  users before proposing cleanup. Follow the [workspace procedure](git.md).
  A view grants no cleanup authority. Preserve original failures and distinct
  receipts even when repeated payloads share the same bytes.

Ordinary submissions within one run share one digest-named UTF-8 payload.
The controller stores gzip only when it saves space. It limits both stored
and expanded data to 1 MiB, verifies the expanded digest and returns the
original text at integration. Use `artifact` for the stored name. Each live attempt
has its own worker, source (`result_ref`), accounting and outstanding decisions.
Git landing snapshots and independent review records have separate custody.
Check the bound inputs again at assessment and delivery. Changed or missing
inputs prevent a current proof claim even if the submitted bytes still match.

### Offline dashboard

Use `dashboard` as controller with `{"previous":null}` on first publication.
The command writes one private `progress.html` in the coordination directory.
Open it locally to filter by owner and outcome, expand a row and follow a
recorded result. Treat evidence as text. The dashboard has no server or
automatic refresh. It cannot see later events while open.

Run `dashboard-check` with `{}` before relying on the view. A false
`current` means the snapshot is missing or no longer represents this
projection. Investigate unexplained edits first. To refresh, pass
`{"previous":"<last verified snapshot digest>"}` to `dashboard` under
exclusive controller ownership. Reopen the same file. Check again after
interruption. Retain unrecognized files for reconciliation.

### Selective context and decisions

Controller actions use the same envelope. The following examples show
only `args`. Each source identifies a real instruction or observation.

| Action | Example |
|---|---|
| `recall-policy` | `{"enabled":true,"source":"setup/permission"}` |
| `select-fact` | `{"task":"billing","premise":"size","version":1,"role":"worker","source":"intake/size"}` |
| `recall` as the assigned worker | `{"task":"billing","project":"skills","subjects":["size"]}` |
| `flag` | `{"task":"billing","attempt":1,"generation":0,"kind":"author","detail":"Change the default currency?","source":"issue/6"}` |
| `clear-flag` | `{"task":"billing","flag":"issue/6","source":"decision/12"}` |

Use the attempt and generation at observation time for each flag. Preserve a
refused observation at its source and reconcile it with the current owner.
Never relabel it as fresh. Retirement closes intake. A correction reaches
remaining live dependents through the prerequisite. Once the last dependent
closes, recheck new claims against the integrated result.

Recall starts disabled. Select only relevant, disclosable observations,
estimates and proposals for a worker or coordinator. Exclude secrets,
hidden findings and prior permissions. Repeated preferences remain proposals
until confirmed by the author for a specific scope. Record that decision
separately. Rejection creates no obligation. A superseding premise removes
the old version from recall. Reselect a new version explicitly. Disabling
recall preserves the contract and history. Review selections when evidence,
audience or assignment changes. Age alone removes nothing.

Use `fact` for an internal question, `risk` for a time-sensitive warning
and `author` for a reserved decision. Record an actual hold separately
before dependent work. An `aging` flag opens an independent strategy
challenge. Require its resolution before further dispatch or retirement.
An integrated outcome still has an owner. Distinguish the lead who owns
delivery from the controller who resolves a hold or corrects an invalidated
premise, the independent verifier who answers a strategy request and the
author who resolves a reserved decision. Clearing a flag
cannot answer a challenge, change authority or release a hold.
