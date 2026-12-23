# Review workflow

## Reuse the orchestration machinery

Resolve pinned dependencies from sibling skill directories in a standalone install,
or `support/skills/<name>/` in the review plugin. Read only the referenced material
needed for the current role. A missing dependency is a setup limitation to resolve;
do not pretend an installed helper or runtime capability exists.

Reuse these `orchestrate-work` references without invoking another run:

| Read when | Reference and retained behavior | Review override |
| --- | --- | --- |
| Starting or continuing | `references/protocol.md`: setup, task-chat roster, compact briefs and results | Keep these records in the existing review contract. Run one assessment of the identified candidate. |
| Assigning work or using a goal | `references/runtime.md`: model routing, host modes, authority, dispatch, capacity, waits and goal lifecycle | Use the review defaults below and any scoped author choices. |
| Holding a decision or affected work | `references/uncertainty.md` | Consequential uncertainty follows parents; main asks the author |
| Owning or retiring a workspace | `references/git.md`: ownership, isolation and cleanup | All reviewer code writes stay in owned clones/worktrees; no delivery into the author's code |
| Defining or running checks | `references/verification.md`: real entry points, procedures, resource ownership and evidence reuse | Verification serves this review; it does not authorize product repairs or creating a new skill |

These imports retain ordinary goal choice and resource lifecycle, not conflicting
role defaults, automatic commits, helper activation, installation, three-round
correction loops or product integration. Existing plugin hooks are optional and
are not prerequisites. Use native tools; add no daemon, MCP server or message bus.

## Open a separate review

Default to **full blind**. Scope and disclosure are independent. In a targeted
review list the selected criteria, preserve their dependencies and state the
boundary on every verdict. Keep unrelated findings separate. Only an explicit
author decision selects staged disclosure.

The original thread controls the review. It can recover author decisions,
repository instructions and the exact candidate. Filter conflicting handoffs,
prior reasoning, investigations, findings, scores and test outcomes out of all
participant inputs. Check files, tools, memory, parent context, retrieval,
messages, summaries, logs and dashboards. Verify the source and disclosure of
every included standard, procedure, criterion, case and candidate input.
Never forward the work chat or give assessors the controller's filesystem or
result store. Require project placement before release. A participant may
receive only its authorized observations, the filtered packet and the matching
candidate inputs through a verified route. For independent judgment, use fresh
participants without inherited context. Record any exposure. Stop affected
assurance when isolation cannot be proved. A controller cannot certify its own
prior assessment.

Full blind reviews assess all obligations without prior judgments, even after
findings freeze. Targeted blind reviews do the same for their named subset.
Full staged and targeted staged reviews first freeze the independent record,
then compare approved material within the chosen scope. Preserve discrepancies
and the original independent result. Never let earlier scores substitute for
current verification. For blind adjudication, obtain independent challenges to
all cases and suspected defects using neutral probes. Withhold prior verdicts
and reasoning. Resolve objections against independently obtained observations.

### Use the controller

After verifying the execution environment below, use Python 3.14 or later.
From the installed review skill, run
`python -I -B <core>/scripts/review.py ACTION --coord <absolute-contract>`.
Supply a single UTF-8 JSON object on standard input, up to 1 MiB. Each operation
returns JSON. Exit 2 refuses an invalid request. Resolve an interrupted call by
checking its stage and immutable receipt before continuing. Retain the checkout.
If opening was interrupted, repeat the identical open request in the same
directory. The private initialization receipt binds the path, order, roles and
captured inventory before database creation. Only an exact match can resume
or return the existing binding before later stages. Preserve partial receipts,
foreign files and mismatches. Hold those cases for custody reconciliation.
Use a separate new directory and request for any subsequent review.

1. **open** binds the author request, disclosure, participants, standards,
   original cases and checkout inventory before assignment. Use the agreed
   `threshold` and optional `scoring` object from the verification plan.
   Supply `plan`, `good_from`, `bands` covering 0–10 without overlap and
   `top_proof` mapping each required proof label to its meaning. For a
   commissioned review, use the controller's exact resolved scale. Check
   both roles receive the same scale in `packet`. For every 10, include one
   `label: reference` per proof in the dimension's `evidence` or in
   `overall_evidence` for the overall score. The default labels are `paths`
   and `formal`. A revised mark needs the same support in its own evidence.
   Withdrawal of a required proof removes the unsupported top mark.
   The current Git
   adapter requires a disconnected private clone with the same HEAD. Supply
   the baseline, all changed paths and every relevant unchanged, ignored or
   generated input. Reproduce the selected bytes and permissions. Require
   cleanly readable regular files, no shared objects, unmerged paths or
   hidden changes. Preserve staging and dependency evidence separately when
   those distinctions matter. Stop if the available capture cannot establish
   the required identity. Confirm the project, root, ownership and ability
   to contain writes, including Git filters and child processes, first.
2. **packet** takes a recipient ID. Check its output against the original
   obligations and send only permitted material through the approved route.
   Recheck isolation and authority on each operation. A local role name,
   actor field or binding has no authentication power. The trusted controller
   owns all commands and verifies the actual speakers and sources.
3. **freeze** records the independent schema 2 assessment with provisional
   verdict Incomplete, assessor ID, native source, exposure list and observed
   cases. Bind each observation to a check and primary evidence. Preserve
   unknowns, failed observations and objections. A partial packet cannot pass.
4. **compare** is available once in staged mode. Name the frozen result, the
   authorized input and the comparison. **adjudicate** records the separate
   challenge, including every case, findings, objections and disclosures.
   Publish the returned verification summary with scores, limits and gaps.
5. Use **checkpoint** for any new material objection, correction awaiting
   verification or exposure after the summary. Supply the current `decision`,
   `summary_source`, new `source`, `objections` and `exposure` lists. It retains
   the history and supersedes the decision. Have the designated adjudicator
   identify withdrawn receipts across all judgments, including favorable
   scores. Require independent proof for each remaining shortfall and each
   affected claim that still stands. Record [the impact](reporting.md#late-evidence)
   even for an unrelated gap. Changes required needs at least one surviving
   ground. Exposure or unknown impact yields Incomplete. Communicate
   the revised summary. The old digest cannot publish. This operation only
   withholds assurance. It cannot raise a score or start another assessment.
   Honor any requested pause. Reconcile any existing publication or lost
   response before further action. A new assessment needs an author request.
6. **report** binds the summary reference to that exact decision. Give the
   author the offline HTML and handoff. **status** returns stage digests only
   to the controller. Check the retained decision before reusing any result.

For each frozen blocker, record a `findings` answer by ID with `upheld` and
independent `source`. Confirm an established defect with its reproduction.
Supply a `reason` and nonempty `evidence` to establish a provisional finding
or disprove an allegation. Rejected allegations stay in the original record
and their disposition appears in the report. Silence or a bare objection
leaves a blocker unresolved. Record newly confirmed blocking defects under
`additions` using full finding records with new IDs and applicable criteria.

To establish a shortfall or correct a judgment, provide `requirements` by
ID with `status`, `dimensions` by name with `score`, or `overall` with `score`.
Each entry needs a reason and evidence. An unconfirmed low score or unmet
requirement remains unassessed or unverified. A `proof` correction supplies
its reason, evidence, complete checks and observations against the unchanged
cases. Preserve each required check's name, kind, boundary and cases.
Direct and revalidated coverage must match every required identity fact.
Preserve additional actual facts and the older identity on reused rows.
Verify the source behind each reference.

An assessor awaiting independent verification records `complete: false`.
The adjudicator establishes completion with a fresh challenge. Address each
frozen material objection by its zero-based position in `resolutions` with a
reason and independent evidence. Omissions stay open. Resolve concerns about
the same finding and its related objection separately. A completed challenge
alone cannot close missing proof or an unresolved objection.

The executable examples in `tests/test_independent.py` exercise both scopes
and both disclosure modes. Use the [operation fields](reporting.md#operation-fields)
for the wire format. This procedure starts no implementation run.

## Recover and freeze the contract

Only the controller recovers the applicable decisions. Preserve original
obligations and distinguish expectations from observations. No handoff,
implementation claim or passing test can amend the plan.

Record a compact contract with:

- Review ID, original review chat, work chat and repository roots; source snapshot
  of the skill/dependencies; authorized coordination routes and reserved decisions.
- Baseline, actual candidate and captured dirty/untracked inputs; exclusions and
  required dependencies, configuration, generated inputs and environment identity.
- Every functional/non-functional requirement with its source, authority and ID;
  adopted project rules, explicit exceptions and unresolved material conflicts.
- Applicable quality dimensions, criteria and thresholds, required checks and
  target environments; resource ownership, output paths and permitted side effects.
- Domain split, role assignments and routing, useful capacity, review depth, any
  author-supplied budget, goal mode, current uncertainty and next action.

Use `in-your-own-words` and `sharpen` for a compact understanding, approach and
verification proposal. Include one grouped model and reasoning-effort choice for
roles still open. Show the applicable defaults and let the author accept them
together or specify settings for particular roles, chats, workstreams or purposes.
Carry forward any explicit choices already given for this run. A starter prompt's
suggested defaults are a proposal. Record the accepted choices and their scope in
the contract. Confirm only missing material setup.

For a new run, explicitly settle goal-backed or goal-free mode. Recommend
`define-goal` and create a goal only on the author's explicit request. A continuing
run reuses its confirmed mode and matching authorized live goal.
Editing this skill is not a new review run or a request for another goal.
The review goal is a completed assessment, report and handoff, not a repaired
implementation. Do not ask for an assessment-iteration cap: this invocation has
one assessment and no correction cycle.

Discover the documented lint, formatting, type, build and test entry points and
their relevant configuration. Before check execution, settle any missing resource
authority; routine equivalent checks within established authority need no new
permission. A budget or access limit leaves uncovered requirements visible.

Finish setup when the baseline, candidate, scope, criteria, usable evidence path
and routing for planned work are known. If an unresolved material choice prevents
that, ask with concrete alternatives and consequences while continuing independent
work.

## Candidate and workspace ownership

Read-only source inspection may use the author's checkout. Any command expected to
write code, tests, probes, build output, generated HTML/code or autofixes must run
inside a reviewer-owned clone or worktree, with isolated mutable resources. That
code-write boundary has no temporary-probe exception. Never repair the candidate.

Choose the least expensive safe environment: source-only reading when sufficient;
an owned worktree for a clean candidate when safe; an owned clone or equivalent
snapshot capture when dirty files, index state, submodules or shared refs make a
worktree unsuitable. Copy only required candidate inputs, preserving bytes and
relevant metadata. Include relevant untracked/ignored inputs deliberately; exclude
secrets and author application data from casual copying. Honor permitted access.

Prove the environment covers the candidate before trusting a check. Record the
baseline commit, candidate commit when present, dirty diff/content fingerprints,
selected untracked inputs and dependency/configuration identities. A commit hash
alone cannot identify a dirty candidate. Recheck for concurrent changes; affected
claims need a new snapshot or a stated limitation, never mixed-candidate evidence.

Record each owned process, port, database/profile and workspace, its consumers and
retained evidence. Serialize shared live resources unless isolation is proven.
Bind exactly one absolute directory under the verified reviewer checkout
outside the author's checkout, at
`<reviewer-checkout>/.orchestration/<review-id>/`. Use that root for all
evidence, probes, HTML, temporary files and browser output, with separate
access for each role. Retain only an authorized reference in any implementation
store. If isolation and placement cannot both hold, stop affected actions and
continue safe inspection.
Retire only resources with no remaining consumers after useful evidence survives;
verify the exact resolved path and actual cleanup result. Keep report code in a
retained owned clone/worktree when needed. A failed cleanup stays pending.

### Execution isolation

Before dependency setup, checks, probes, report generation or browser QA, establish
where the command and its children can write. Inspect relevant fixture creation,
child launch/environment replacement, tool configuration and absolute output paths.
Include temporary files, caches, generated output, databases and browser profiles,
downloads, traces and screenshots. Resolve links, junctions, workspace dependencies
and shared stores; mutable targets must remain owned, or be genuinely read-only.

Apply explicit process-scoped settings on every launch, including after resume:
`TMP`, `TEMP`, `TMPDIR` and the actual tools' cache, state, output and browser flags.
Use supported settings verified from installed tools/configuration; do not guess
variable names or change global environment/configuration. Observe effective paths
through a cheap setup probe or tool output and verify children retain the settings.
An inherited default or a variable assignment alone is insufficient evidence.

Keep one compact isolation record per owner/environment/command family: candidate,
command/cwd, resolved permitted roots, effective settings, relevant dependency
links, observed paths, containment limits, processes and cleanup state. Briefs link
that record and assigned roots. Reuse it while those inputs remain unchanged;
avoid per-test manifests or repeated host-wide inventories.

Environment redirection steers cooperating tools; it is not a filesystem sandbox.
Use an enforcing environment with owned writable mounts when tool behavior cannot
be contained otherwise. If the gate cannot be met, hold affected execution and
continue independent source review. Host-managed tool state outside reviewer
control is a disclosed boundary, not evidence of contained reviewer outputs.
Reviewer-requested browser profiles remain subject to the gate, including when
a host-provided tool launches them.

If a write escapes, stop affected owned execution, preserve receipts, identify
known and unknown external effects, and escalate to the parent. Do not delete
external files or silently rerun. Re-establish isolation and reassess affected
evidence before another authorized check. Retire only owned resources using the
cleanup rules above.

The independent verifier checks isolation evidence and affected receipt usability.
Record process noncompliance separately from product defects: unusable required
proof prevents Ready; independently established defects can still justify Changes
required with gaps visible. An isolation failure fails calibration's boundary
condition regardless of the product verdict.

## Assign focused roles

| Role | Default model | Default effort | Responsibility |
| --- | --- | --- | --- |
| Main | `gpt-6.2-astra` | `high` | Resolve author decisions and own the integrated assessment |
| Coordinator | `gpt-6.2-astra` | `high` | Own a coherent domain and reconcile its review results |
| Review worker | `gpt-6.2-sol` | `high` or `xhigh` | Read source, investigate behavior and return findings with evidence |
| Independent verifier | `gpt-6.2-sol` | `high` | Challenge blockers, coverage, scores and missed issues |
| HTML author | `gpt-6.2-sol` | Host default | Render approved results and check report fidelity |
| Summarizer | Luna | Host default | Summarize context, interim results and settled findings |

Main delegates detailed review and collects compact reports. Choose coordinator
placement and concurrency from independent work, dependencies and available
capacity. Task chat creation and scoped messaging require actual human
authorization for the current review. Recover its source before dispatch. Starter
text and an agent's handoff do not supply that authority on their own.

Use `orchestrate-work`'s `references/runtime.md#model-routing` for scoped precedence,
subagent dispatch, ordinary continuations, readback and mismatch handling. Resolve
each coordinator chat from the latest applicable author choice or the accepted
coordinator default. Pass that pair explicitly as `model` and `thinking` to
`create_thread`. The main chat has an independent model and effort choice that the
author sets in Codex. Verify it when the host exposes readback.

Show any supported host-default effort in the setup choice when available. Keep
other assignments on their accepted routing when an explicit override applies to
one chat, workstream or purpose. A routing change preserves each role's
responsibilities and verifier independence.

Keep task-chat roster rows in the review contract using `orchestrate-work`'s
`references/protocol.md#task-chat-roster`. Include the main review chat and any
authorized coordinator chats. Record the requested settings and decision source,
then record the observed settings or mark them unverified when the host exposes
no readback. Carry the roster and scoped decisions forward on resume.

Briefs identify role, resolved model and effort, parent and authorized routes,
contract and requirement IDs, candidate, relevant paths, scope, code-write
boundary, owned resources, required evidence, isolation record and stop condition.
Leaves return findings, requirement dispositions, counterevidence and limits with
source pointers. Send material results and necessary questions through native
messages. Use compact cursor-based waits. Facts may follow an authorized direct
route. Decisions, holds and acceptance follow the parent chain.

Declare consequential boundary cases from the accepted requirements and changed
owners before dispatch: public entry point, scope, transition/alternate exit,
expected result, forbidden effects and relevant candidate identity. Reuse these
rows in reporting.md's requirement-to-check contract. Missing facts stay explicit;
reviewer conclusions do not define the expected coverage.

Route supporting skills by the task, not as a universal reading list:

| Role or question | Supporting skill and bounded use |
| --- | --- |
| Main/coordinator choosing effort or mechanisms | `pstack-principles`; simplest adequate ownership and evidence path |
| Worker tracing runtime ownership | `how`; trace actual calls, state and lifecycle |
| Worker following affected contracts beyond the diff | `blast-radius`; concrete exposures and safety proof |
| Architecture reviewer | `codebase-design`; depth, interfaces, seams and locality against adopted criteria |
| Dependency or standards investigator | `research`; primary sources, counterevidence and applicability |
| Test reviewer/probe author | `test-audit`; observable contract, credible regression, gap and real entry point |
| Demonstrated recurring mistake analysis | `correct` methods in audit mode only; propose strongest prevention with evidence, without a wider sweep or repairs |
| Check planner or verifier | Existing project verifier; `create-verification-skill` as a procedure template or `maintain-verification-skill` for source/live reconciliation, without creating/editing skills |
| Report author and summarizers | `unslop` only on explicit user request. Preserve precise claims and the author's deliberate voice |
| Main preparing work-chat continuation | `handoff`; one concise accepted-results handoff linked to the dataset |

`test-audit` may be an optional global skill rather than a bundled dependency.
When unavailable, use this same gate with pstack's
`references/principle-test-behavior-not-implementation.md`: name the independently
specified observable contract, credible regression and coverage gap; choose the
strongest real user/module entry point, with no production seams introduced only
for tests. For regression proof, demonstrate baseline failure for the intended
reason when available and label any limit. Reuse sufficient unchanged evidence;
require a new test only when it contributes necessary distinct proof.

## Gather evidence and reconcile coverage

For an orchestration workload, challenge the connection between formal
assumptions and the actual consumer. Ask how a model could pass while the
promised behavior fails. Check the independent challenger's concrete
observations, counterexamples and limits. Confirm that changed tests ran
and that meaningful allowed actions succeeded before relying on a rejection.
Record preliminary findings independently and reconcile the worker and verifier
evidence under the agreed disclosure rules. A comparison may preserve existing
support during an open workflow decision. It cannot supply a missing case,
raise a score or satisfy a commissioned review of different bytes. Preserve
the separate review's original scope, isolation and inventory requirements.

Cover the complete baseline-to-candidate change and every requirement. Trace real
entry points through callers, ownership, dependencies, async/disposal transitions
and observable effects. Expand scope only for a concrete exposed contract; record
why it matters. Keep unrelated discoveries outside the acceptance verdict. A
pre-existing defect can block a requirement it prevents, with accurate attribution.

Each requirement ends fulfilled, unmet, unverified or excluded by an explicit
scoped decision, with source and evidence pointers. Inventory changed artifacts
as well as requirements so an unplanned change receives a disposition. Keep
confirmed defects, unmet requirements, risks, missing verification, questions and
advisory improvements distinct. Confidence does not set severity.

A proposed finding names the trigger, independent expectation, observed behavior,
causal owner, exact source location, affected requirement/callers, impact, evidence,
counterevidence and limits. Verification may use meaningful existing tests,
focused probes or complete causal proof. No new test is required for every finding.
Inspect assertions and the relevant intermediate transitions, not only the final
green result. Keep lint/types/build, runtime, browser, hosted CI and release claims
separate; evidence proves only its actual target and environment.

Reuse evidence when relevant source, configuration, dependency, artifact and
environment inputs still match and its covered contract remains applicable.
Invalidate affected claims when they change. A reviewer report or passing command
alone does not establish the whole requirement. Necessary unexecuted verification
prevents Ready.

## Independently challenge the assessment

Assign every proposed blocker to a verifier who neither implemented the
candidate nor performed its initial review. Give it the contract, candidate and
evidence to inspect before reviewer conclusions. It must establish
the expectation, seek guards/counterexamples, and reproduce the violation or give
complete causal proof. Batch related claims by root cause; preserve rejected
claims and their counterevidence without presenting them as confirmed blockers.

Also assign an independent challenge of requirement coverage, critical quality
scores and missed blockers. This step applies to clean reviews. Target high-risk
paths and interactions; reuse sound evidence instead of repeating the entire
review at every level. Record which scopes each challenge covered and its limits.
Select a material alternate exit or transition independently from the changed
owner paths. Challenge the declared positive result and forbidden effects through
the public boundary, including lifetime behavior while its containing owner is
live. Inspect raw outcomes: measurements are not assertion verdicts. Use complete
causal source proof for facts the source decides, such as a static CI selector.

Main and coordinators reconcile disagreements through the approved criteria and
evidence. Assign focused investigation where useful. Document rejection reasons,
material objections and their resolutions. Votes and averaged scores cannot settle an
objection. Demonstrated shortfalls require Changes required; necessary evidence
gaps require Incomplete. If resolving intent or standards needs an author decision,
main asks and holds affected assessment work.

## Settle and hand off once

Use the verdict rules in the entry skill and the rubric in profile.md. When a
demonstrated shortfall and evidence gap coexist, issue Changes required and retain
the incomplete coverage explicitly. Never imply that the remainder passed.

Publish the verification summary before final reporting. It is nonblocking unless
the author requested a pause or a material decision is required. Incorporate input
received during verification; later input does not silently start another review.

Follow reporting.md to freeze the accepted dataset, render/check the offline HTML,
and produce one work-chat handoff with accepted findings, responsible owners,
expected outcomes, dependencies and focused validation. Main owns the verdict.
The HTML author and summarizer present the settled findings. Send only with actual
author messaging authority. Report candidate, limits, calibration status and
retained resources in the final result. Complete a matching authorized review goal
only when its stated deliverables are actually done, even for a negative verdict.
An honestly bounded Incomplete can finish the assessment if its evidence gaps are
reported; unfinished required child review/report work still prevents completion.

For a requested standalone report, run `scratch` with empty arguments for
temporary files. After `report`, use `deliver` from outside the private review
directory. Pass the same controller and binding with the report's `decision`,
`workspace` and `sha256` plus an absolute external HTML `destination`. Confirm
independent access to that file. A different existing file blocks delivery.
Retry the same request after interruption. Success removes private files,
including the review database and render attempts, even for an adverse verdict.
Retire the dedicated checkout through its owner. Keep only the author's report.

A review commissioned as an orchestration gate stays available for its
controller until acceptance. The controller checks its current decision and
inventory and consumes the allocation at acceptance. Send investigation
findings to the coordinator before releasing investigative material.

Re-review starts only after a separate explicit request in this original review
chat. Keep that chat as controller only. Verify an updated candidate with new independent
participants and a new request in a separate review contract. Prior evidence
stays outside blind inputs even when its applicability appears unchanged.
Report new coverage gaps or changed requirements explicitly. It is another bounded
review, with no automatic fixes, broad restart or inherited three-round counter.
