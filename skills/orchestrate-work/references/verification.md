# Consistent verification

## Agree the process

During setup, Orchestrator and coordinators derive verification from the accepted
requirements and actual repository entry points. Reuse an existing verifier and
documented commands where sufficient. Use `create-verification-skill` as a
procedure template and `maintain-verification-skill` for source/live reconciliation;
in this workflow the deliverable is a verification process, not a new skill.
Generators' skill-authoring steps apply only to an explicit skill-creation request.

Present the proposed user journeys, observable pass conditions, independent
evidence, target environments, coverage limits and resource/side-effect boundaries
with the setup proposal. Obtain the author's confirmation before implementation
or executing the new process. Already approved equivalent verification needs no
separate approval. Record detailed procedures once in
`<coord-root>/verification.md`, owned by Orchestrator with coordinator input;
link it from `plan.md` and briefs. For a small
run, the plan's acceptance rows suffice; create no duplicate map or message files.

Methods may be refined within the confirmed criteria and resource authority.
Changing required journeys, expected behavior, pass thresholds, environments or
resource permissions requires Orchestrator reconciliation and author confirmation
when reserved. Hold only affected work. Preserve frozen expectations.
Change a selected run method prospectively through its owner; its current
conditions remain binding until reconciled. A lighter future method cannot
upgrade an earlier partial observation or erase failed evidence.

## Scoring at setup

Ask once during setup, “Does the default scale describe good work in this
project, and what floor should each assessor require?” Reuse a settled answer.
Show the [default meanings](protocol.md#review-gate) and an example at the
requested floor. A floor of 5 would accept work the default scale calls poor.
Resolve that conflict with the author before dispatch.

Record any custom scale in this verification plan. Include all integer bands
from 0 through 10, the first good mark, what distinguishes each band, the
proof required for a top mark and the approval source. Use the same
[settings](workflow.md#scoring-and-improvement) in the controller and the
review packet. A change to the scale requires impact review and fresh
judgments on affected work. Keep previous charges. No scale waives required
behavior, evidence, independent assessment or material objections.

## Choose meaningful evidence

Choose a check that would distinguish the required behavior from a plausible
failure on this project. A focused unit test may settle a local rule. Use a
joined exercise when the promise depends on several owners or transitions.
Test counts and coverage percentages cannot show which effects were checked.

Before a worker hands off a behavior, exercise the changed paths and directly
affected behavior. Run each relevant added or edited test, including cases whose
inputs alone changed. The coordinator may reconcile the actual change against
the results before verification. Record unavailable checks and effects on claims.

For example, render a menu, open it, change a value and observe the change.
Close it, try to change the value again and check that neither the value nor
the action count changes. Include relevant alternate inputs such as a keyboard
shortcut. Showing the action worked while open rules out a permanently broken
handler passing the closed-state check.

Record what each execution observed. Describe separately what a model or proof
establishes and under which assumptions. Retain agreed mandatory checks. For
required formal properties, have someone independent of the model and code
challenge the actors, bounds and assumptions. Exercise a negative control
such as removing a guard in isolation and replay the trace at the real entry
point. For every consequential assumption, describe how the model could pass
while the actual system fails. Identify the consumer, check the concrete fact
that would make the assumption true and state the observation and limits.
For example, after a rejected replacement, exercise both earlier Git commits
after collection in a disposable repository. Recording the commit IDs alone
cannot show that Git kept them. When an interaction is essential to a formal
claim, model it or obtain complementary proof. The reviewer checks that evidence
and names the challenger. Choose an architecture, testing layer and formal
method suited to the project.

## Define each procedure

Use one compact row or recipe per distinct requirement/journey:

- **Entry and expectation:** real user/API/CLI/library path, accepted behavior,
  independently specified result and the defect the check could detect.
- **Consequential boundary cases:** owning registration/retirement or publication
  path, callout/replacement boundary, authority before and after it, required
  variants, positive outcome and forbidden effects. Exercise meaningful alternate
  exits through the public path while the containing owner remains live; check
  that cleanup failures reach the original completion. Reuse representative cases
  only where they establish the same owning transition.
- **Launch and doctor:** observed host-native command, supported initialization,
  auth/seed prerequisites and a readiness check for the correct build/instance.
- **Drive and observe:** concrete actions, visible output and persisted effects;
  name the check's owner, exact commands, evidence location and coverage limits.
- **Resources and cleanup:** owned process/port/data/profile, shared-resource
  serialization or verified isolation, teardown and retained evidence.

API/CLI/library procedures need no UI harness. A useful procedure may be drafted
before the app runs; label it unexecuted until observed. Verify a new launch/drive/
capture/cleanup recipe on a real journey before relying on it. A stand-in proves
only its exercised behavior; disclose target differences and blocked prerequisites.

Apply `test-audit` when available for test changes. Every check needs an observable
contract, credible failure, distinct coverage and a real production boundary.
Use existing fixtures and commands; a test-only production seam or source-mirroring
assertion does not prove the user's result. Installing dependencies, migrations on
user data or external writes require their own authority.

Where package CI selects changed paths, reconcile them with the package manifest
or verified archive inventory. Prefer that inventory as the selector's source;
otherwise extend the existing selector test for an omitted shipped path, such as
docs, with an unshipped guidance control. Preserve any existing full-suite
exemption. Causal source proof can establish a static selector claim without
implying a hosted docs-only run.

## Execute and reconcile

Workers execute assigned meaningful checks once. The coordinator reconciles their evidence;
independent verifiers inspect the candidate and evidence, then address a specific
gap or contradictory claim. Orchestrator checks combined behavior. Reuse valid
results for unchanged inputs; required integration checks still exercise the
integrated candidate. A review score never substitutes for missing proof.
Bind reuse to the actual consumer, claim, procedure and relevant input identities.
Join each accepted criterion to its declared scope, public entry point, covered
cases, actual candidate/tree/package facts where relevant, observed outcome and
limits. A matching identity cannot expand a narrow control into integrated proof.
Measurements and process exit codes are observations; assertion success needs the
actual expected/observed comparison. Keep uncovered required cases unverified and
address them at the existing integration checkpoint, preserving unrelated ready
children and all other accepted work.
Before a broad rescan, name its changed input, contradiction, first admission or
new claim and the threatened invariant. Invalidate affected claims only. Explicitly
mark post-execution provider/profile state unverified when it was not observed;
metadata or a continuing internal hold is not retrospective byte-identity proof.

One named owner drives each shared live instance; source inspection can fan out.
Parallel drives require demonstrated isolation of mutable data, ports and profiles.
Doctor before driving and after a surprising result. Reset a broken session to a
known state instead of continuing on uncertain state. Keep ownership in the plan.

Reconcile affected procedures with source changes before acceptance, then exercise
the affected required journeys live. Treat a verifier/harness mismatch separately
from a product failure. Correct the owned procedure within approved expectations
and re-drive it; escalate conflicting contracts instead of rewriting the expected
result. Verification-only assignments report proposed procedure corrections;
the assigned edit owner applies them within scope. Unreachable or unattempted
required paths remain blocked, not passing.

Reports map criteria to source, executed evidence and limits; identify failures,
unmet prerequisites and unverified environments. Teardown exact owned resources,
check containment and keep observations available for the open decision.
Apply [artifact lifetimes](workflow.md#artifact-lifetimes) as soon as each
decision clears. Preserve the author's instances and project tests.
Changes to inputs invalidate affected claims. Record results in the current handoff.
Keep source review, private commits, build, installed public callers, integrated
acceptance and hosted CI/Golden/publication distinct. Exercise the real caller
required by the claim; a private helper or manifest cannot substitute for it.
