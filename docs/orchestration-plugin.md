# Local orchestration plugin

The plugin exposes three explicit workflows. Use `orchestrate-work-plugin`
for delivery, `design-work` for an engineering decision and
`configure-orchestration` for settings. Only delivery activates helpers.
All three use the same bundled Python core. Dependencies under
`support/skills/` stay private resources. Independent review uses its own
plugin. All four workflows are also available as standalone skills. Use Python 3.14
or later to run the shared core.

## Build offline

From the repository root, run:

```powershell
python scripts/build_plugin.py --dest work/plugin-package/halkliff-orchestration-0.3.1
```

To validate sources and destination safety without writing the package, add
`--dry-run`. The builder reads the exact selected files from `dependencies.json`
and stores each upstream file from the manifest-pinned Git commit. It does not
fetch, change submodule checkouts, run setup scripts, or install anything.

The result is self-contained. `build-info.json` records the repository revision,
upstream pins, SHA-256 for every package file except itself, and a package
fingerprint derived from the sorted hash map. An identical destination is safe
to rebuild. A conflicting destination is left untouched; choose a fresh output
directory when package inputs change.

## Install and verify hooks

Register this checkout once, using its absolute path.

```powershell
codex plugin marketplace add "<repository-root>" --json
```

For each update, bump the version in `plugin/plugin.json`, build into a fresh
`work/plugin-package/halkliff-orchestration-<version>` directory and point
the orchestration entry in `.agents/plugins/marketplace.json` there. After
checking the packaged commands, install the build and verify it in Codex.

```powershell
python scripts/check_plugin_hooks.py --install
```

| Exit | Meaning | Next step |
| --- | --- | --- |
| 0 | The installed package matches the build. All four hooks passed. | Record the version and fingerprint with the update. |
| 1 | A prerequisite or live check failed. | Inspect the reported failure. An installed update stays in place until you change it. |
| 2 | Codex needs the author's trust decision. | Refresh **Settings > Hooks** or open `/hooks`. Review the four hooks, then rerun without `--install`. |

To verify the current installation after trust review or a Codex upgrade, run
`python scripts/check_plugin_hooks.py`. It checks the current sources, pinned
dependencies and installed files. It leaves hook trust and active runs alone.

The check runs the installed Codex app server in a temporary project with its
own session registry and runtime data. A loopback provider supplies scripted
model replies. Codex must block missing model settings in a policy-free session
and a stale task name under a selected policy. Each session must start and stop
one authorized worker. The selected run must deliver the pinned recovery context
in the first model request after compaction. Codex loads the current profile,
so other trusted hooks may also run. Only events from the installed orchestration
package count. The check does not exercise the desktop UI or evaluate a hosted model.

## Invoke and activate explicitly

The core [setup](../skills/orchestrate-work/references/protocol.md#setup) presents
one understanding, goal and verification proposal for author confirmation before
helper activation, live-goal creation or implementation. It uses
`in-your-own-words`, `sharpen` and `define-goal`; a confirmed continuation reuses
those decisions. The wrapper reads the bundled core before activating helpers.

Coordinators/verifiers follow the agreed
[verification process](../skills/orchestrate-work/references/verification.md),
adapting the bundled verification generators into procedures rather than creating
new skills. Source inspection can fan out; one owner drives each shared live
instance. The bounded `ea` adaptation supports environment readiness
and recurring-friction improvements within authorized scope. Hooks do not evaluate
understanding, semantic verification coverage or author confirmation.

The core [goal setup](../skills/orchestrate-work/references/runtime.md#goals)
explicitly confirms live-goal or goal-free execution for each new run, recommending
`define-goal` and a live goal. Helper activation
does not activate a live goal; the orchestrator confirms that through the goal tool.

The core chooses [coordinator placement](../skills/orchestrate-work/references/runtime.md#dispatch-and-workspace)
and useful concurrency without a placement question. Substantial autonomous work
normally uses separate coordinator task threads. Suggested invocations authorize task
creation and scoped coordination explicitly; existing runs
retain their pinned instructions and chosen placement.

Invocation requests the necessary parallel task creation without a separate setup
question, subject to the host's actual authorization requirements. Main-thread
subagents can send findings and factual clarifications to the coordinator task threads
listed in their briefs and retrieve replies from those threads. Parent authority
over decisions, uncertainty, holds and acceptance is preserved. These routes are
native messages; the plugin adds no private cross-tree agent bus.

The bundled workflow requires a compact workstream plan before implementation
dispatch, kept in the existing `<coord-root>/plan.md`. Parents check brief
completeness through the core [protocol](../skills/orchestrate-work/references/protocol.md#workstream-plan);
hooks do not assess semantic ownership, dependencies or acceptance. If the author
chooses Plan mode, the wrapper presents the plan in chat and defers directory
creation, helper activation and implementation until execution resumes.

The core [review gate](../skills/orchestrate-work/references/protocol.md#review-gate)
asks about missing score/assessment-limit preferences during setup, defaulting
to 9/10 and three total assessments. Independent verification, using GPT-6.2 Sol
High by default, applies
to substantial acceptance batches; all functional and non-functional requirements
remain mandatory. The skill owns scores, evidence and scoped holds. Hooks do not
score artifacts or enforce the review counter.

Invoke `$orchestrate-work-plugin` when you want this workflow. The plugin does
not infer orchestration intent or start a run by itself. Before helpers can use
the pinned workflow, explicitly activate the real host session with the absolute
coordination root, author checkout, and chosen plugin data directory:

During goal definition, record one absolute coordination root. For new runs, use
`<author-repository-root>/.orchestration/<run-name>/` unless the author chooses
another location. Reuse the recorded root on continuation and pass that exact
path to every participant. Create the directory before activation, outside agent
clones and excluded from code delivery. The core
[protocol](../skills/orchestrate-work/references/protocol.md#current-state) owns
this convention. Task records and evidence live there; plugin runtime data stays
in its separate data root.

```text
python "<plugin-root>/scripts/orchestration.py" activate --session "<session_id>" --coord-root "<absolute-path>" --author-repo "<absolute-path>" --plugin-data "<absolute-path>" --policy "<versioned-Root-policy>"
```

Use a dedicated data root outside the author checkout and coordination root.
The recommended location is `<user-home>/.codex/orchestration-plugin/data`,
resolved to an absolute path and supplied through `--plugin-data`. It keeps
session bindings and retained runtime snapshots together across shell commands.
The example starts a new run with selected controls in a supporting package.
Prepare its policy from the confirmed inputs through the controls reference below.
Existing runs use their recorded CLI and `--run-id` without a replacement policy;
older packages keep their actual capabilities and enforcement limits.

## Selected policy and operations

New packages with the selected-controls commands can bind a Root-owned policy
during new-run activation with `--policy <absolute-file>`. The bundled
[controls reference](../skills/orchestrate-work/references/controls.md) defines
the policy, dispatch marker, operation request and limits. Existing plan/briefs
continue to own requirements, the ordered integration backlog, review counters
and acceptance; the backend stores mechanical selection and invocation facts.

The active dispatch guard checks role, grant and revision against the selected
policy. Use a native task name such as `ow_2_worker_trial_classify` when the
host hides message text. The model, effort and fork arguments must match.
An ordinary follow-up preserves current
chat settings. For a new coordinator chat, pass the model and effort agreed
for that workstream to `create_thread(model=..., thinking=...)`. If the plan
has no workstream exception, use its run-wide **coordinator** choice. A main
chat running Astra can therefore create a Sol coordinator with Terra workers
and a Luna summarizer. Record the child ID and host along with the requested
settings and any execution settings the host reports.

For selected execution, `operation --session <id> --request <absolute-file>`
validates the grant and current candidate, acquires only its declared resource
exclusions, and invokes the approved adapter once with checked, data-derived
inputs through argv. `--reuse <receipt>` compares named inputs, consumer, claim,
procedure and adapter; it does not rescan every provider or discover evidence
automatically. Source/commit/build/installed/integrated/hosted claims stay distinct.

Author resource limits and Root headroom choices retain separate source
references. The approved adapter owns domain-specific preflight, actual memory
monitoring, launch and cleanup. In particular, it must validate its own output,
cancel and profile relationships before writes or product launch; generic hashes
cannot establish those relationships. A started adapter can reject setup before
the product starts, and its actual partial side effects still belong in evidence.

Root alone selects prospective policy replacements through compare-and-swap.
Grant invocation counts, failure and unresolved-attempt state survive revisions.
Registered integration owner/path remain fixed for that run in this version.
Shared declared resource IDs exclude across runs in one data root; they do not
establish physical isolation or coordinate separate data roots. This adds no
general scheduler, arbitrary-shell interception or per-message artifact protocol.

Recovery enrollment uses the existing `activate --run-id` route and reuses the
pin and selection. Check binding, policy validity and observed events separately.
Legacy/unbound sessions have not acquired these new guards, and empty counters
do not prove no event ever ran. A source patch, copied-package test or build is
not installation or real desktop interception. Adoption of an active run needs
its explicit rollout boundary; editing state cannot upgrade its pinned code.

Use the exact `session_id` from a real host hook event when available. A
`CODEX_THREAD_ID` value is only a candidate; do not treat it as observed hook
coverage until a matching event arrives. The activation result returns the
selected run ID, package fingerprint, plugin data path, pinned CLI, core
instructions, worker guide, and support-skill directory. Use those returned
paths for the run.

To join an existing run, activate another session with its existing run ID and
the same coordination root, author checkout, and plugin data path:

```text
python "<pinned-cli>" activate --session "<coordinator-session-id>" --run-id "<existing-run-id>" --coord-root "<absolute-path>" --author-repo "<absolute-path>" --plugin-data "<absolute-path>"
```

Omit `--run-id` to start a new run. A run keeps the package snapshot selected
at activation. Follow the core workflow's hold/resume protocol at an
author-chosen migration boundary before deactivating and enrolling sessions
against a new package. Preserve current work, evidence, and unresolved holds.

## Inspect and deactivate

The CLI supports `status --session <id>`, `status --run-id <id>`,
`deactivate --session <id>`, and `deactivate --run-id <id>`. Deactivation
removes the corresponding active bindings and keeps content-addressed runtime
snapshots. The local locator maps an explicitly activated session ID to the
selected data root, so session status and deactivation can resolve it without
scanning the working directory. Set `ORCHESTRATE_WORK_LOCATOR` only for an
isolated test or an intentionally separate locator file.

Deactivation revokes helper bindings. Worker stops and external operations
still follow the core workflow's hold protocol.

Ordinary shell processes may not inherit the hook's `PLUGIN_DATA` setting.
Supply `--plugin-data <absolute-path>` to direct commands when needed; the
activation result includes the chosen path. The default user locator is
`<CODEX_HOME>/orchestration-plugin/locator.json` when `CODEX_HOME` is set, or
`~/.codex/orchestration-plugin/locator.json` otherwise.

## Observed events

Status reports `session_observed`, `observed_events`, `guard_denials`,
`observation_incomplete`, and the deduplication window size. `session_observed`
means the runtime received an event for that registered session. Record whether
the event came from the real host when reporting live coverage.

Counters cover events with stable IDs that the runtime received. Missing or
oversized IDs leave the observation incomplete. Recent duplicate IDs are
deduplicated in a bounded window; duplicates outside that window may count
again. These observations do not establish live worker capacity, tokens, cost,
or task completion.

## Retirement preflight

Register an isolated workspace explicitly with the pinned CLI:

```text
python "<pinned-cli>" workspace-register --session "<id>" --path "<absolute-workspace>" --kind worker --target refs/heads/<branch> --base-commit <full-commit-id>
```

Worker registration requires a target. For the integration checkout, use
`--kind integration` and omit `--target`.
Use the branch chosen by the integration owner. The release must name the
same branch even if another branch points to the same commit. The target
cannot be changed through a release statement or a repeated registration.

The owner records a release statement with `workspace-release --session <id>
--path <absolute-workspace> --attestation <absolute-json-file>`. Include
`retained_repo`, full `base_ref` and `result_ref`, `result_commit` and the
booleans `delivery_resolved`, `operations_clear` and `reports_resolved`.
Use the selected integration checkout or, by default, the author repository.
For a worker use a `delivery` object with the live `target` under `refs/heads/`.

- For `mode` equal to `integrated`, supply `landed`. The live target must
  resolve to that integration commit. Verify the actual combined result.
- For `mode` equal to `child-pr`, name the published child `branch`. Supply
  `published`, `verified` and `reviewed` matching the latest result, and
  `base`, `verified_base` and `reviewed_base` matching the target tip.
  Confirm publication separately with the authorized provider. The local
  adapter checks the observed refs and records the owner's attestation.
  It cannot establish a hosted push, approve a feature PR or authorize a merge.

These modes require no private review archive. Only the integration workspace
uses external `integration_result` and `evidence` paths on this controller.
An older run keeps its original pin and release contract. A worker cannot
select the older contract by omitting the target or delivery statement.
Recheck the directory identity, incoming users across runs and current refs
immediately before removal. Only the registered owner may run
`workspace-forget --session <id> --path <absolute-workspace>` after confirming
the released copy is absent. Delete its temporary release statement then.

The release statement must also identify the preservation method. Use
`method` equal to `retained` for direct retention. For `squash`, preserve
the original source as `result_ref` and provide the distinct `landing_ref`
and `landing_commit`. The registered base must be the actual parent of
the squash. Preflight computes the combined tree in a disposable object store
inside the coordination directory. It checks all workspace objects against
objects reachable from retained refs. This includes private branches, stashes
and unreferenced objects. A missing object keeps the workspace, even if HEAD
and the index match. Establish custody or obtain a separate owner disposition
before retirement. Keep the repositories quiescent throughout the check and
cleanup. A preflight result is a point-in-time observation.

Include a `custody` object with the following fields.

| Field | Required evidence |
|---|---|
| `inventory` | Reference to the owner's current, complete inventory of checkouts and operations. |
| `consumers` | Absolute checkout paths for other potential Git users, in addition to registered workspaces and the author checkout. |
| `users` | Open jobs, readers, writers, handoffs and outstanding evidence dependencies. Only an empty list qualifies for release. |
| `authority` | Reference to the specific current release approval. |
| `sha256` | Map from each absolute evidence and integration result path to the digest of its retained bytes. |

Reissue older statements with verified custody evidence before cleanup.
Check incoming alternates separately from the independence of the retained
repository. The helper can inspect only registered and declared consumers.
Hold release when that list may be incomplete, an external consumer is
unavailable, or storage or authority is uncertain. Recheck the inventory
immediately before cleanup under exclusive ownership. Keep a denial in
force until new authority arrives. Record the result and measure actual
reclamation separately from the sum of file lengths.

For an integration workspace, also provide either `author_commit` with `repo`,
`commit`, and `delivery_association_attested: true`, or an
`early_retirement_author_ref` pointing to an existing author decision document.
The helper checks commit and reference existence; the release statement attests
delivery association and reported operation status.

Run `workspace-preflight --session <id> --path <absolute-workspace>` before the
assigned owner's cleanup operation. The result is `retain` with reasons or
`ready`. It checks the exact registered path, retained references and evidence,
reported active use, and uncommitted or ignored files. It does not stop
processes or delete or archive the workspace. Core acceptance and the owner's
cleanup authority still govern retirement.

The retained repository's Git common directory and object directory must also
be outside the retiring workspace. A repository with nonempty object alternates
returns `retain` because the helper cannot prove independent object retention.
The helper does not repack, copy, or repair Git objects.

## Current hook behavior and evidence

The installed hook bootstrap is read-only until an exact active session binding
is found. It then verifies the pinned package before routing to the pinned CLI.
The bootstrap maps Codex's flattened `collaborationspawn_agent` name to
`spawn_agent` before forwarding the event. This keeps existing runtime pins
intact. For supported local `spawn_agent` and `Agent` events the guard requires explicit
model/effort and `fork_turns: "none"`. A policy-free run uses the default
Luna/xHigh or GPT-6.2 Sol/High or xHigh guard; a selected-policy run checks its
actual role/grant/revision instead. The core resolves author run overrides and
checks exposed execution settings. Prompt text alone does not select a model,
and this hook does not validate separate-chat dispatch or later UI changes.
An unsupported route requires resolution, not a silent fallback. Resume and
compact session starts can receive a recovery pointer whose complete hook
output stays within 1 KiB. Inactive or unrelated sessions receive no injected
context and cause no state writes.

Only observed real host events establish that this host delivered the corresponding
hook. Installation does not prove trust review, desktop interception, or live
workflow behavior. Report those separately from source tests, package build,
marketplace discovery, and installation results. The wrapper and core workflow
remain responsible for explicit invocation, work authorization, holds, review,
and acceptance; hooks do not replace those decisions.

See the [Codex plugin build documentation](https://developers.openai.com/plugins/build/plugins)
and [Codex hooks documentation](https://learn.chatgpt.com/docs/hooks) for the
host-managed plugin and hook lifecycle.

## Completion resources in version 0.1.2

The package includes the refreshed pinned pstack and Matt Pocock dependencies,
`benchmark-checklist`, `handoff`, and `correct`. The core protocol owns completion:
one handoff under the recorded coordination root, then goal completion and an
optional `/correct` offer. These support resources are loaded only when needed;
the plugin exposes three explicit skills. Only `orchestrate-work-plugin`
activates the delivery helpers. Publishing or installing the package leaves
active runs on their original pins. Follow the
[transfer and rollback guide](../skills/configure-orchestration/SKILL.md#move-a-paused-workflow)
for compatible native state. Desktop hook sessions require an independently
verified handoff. A package update cannot start a correction session.
