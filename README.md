# halkliff-skills

Personal Codex skills for implementation orchestration and independent code review.
`orchestrate-work` defaults to Sol coordinators and Luna workers. `review-work`
defaults to Astra coordination and Sol reviewers, producing requirement evidence,
quality scores, and an offline report. Each workflow asks for role and workstream
model preferences during setup. Both require explicit invocation.

Original work is [MIT licensed](LICENSE). Upstream adaptations retain their
notices, and `define-goal` retains its supplied Apache-2.0 license.

The upstream [pstack skills](https://github.com/cursor/plugins/tree/main/pstack)
and [Matt Pocock skills](https://github.com/mattpocock/skills) are Git submodules.
Their revisions are pinned. The installer combines selected upstream files with
reviewed Codex adaptations; it does not install either entire plugin or run their
setup scripts.

## Install

Use Git and Python 3.14 or later for the workflows. The installer itself
works with Python 3.10 or later. Run from a Git checkout of this
repository, not a source archive that omits the submodules and Git metadata.

```sh
git clone --recurse-submodules <repository-url> halkliff-skills
cd halkliff-skills
python scripts/install.py
```

Replace `<repository-url>` with the location where this repository is hosted.
A plain Git clone also works: the installer initializes missing submodules at
their pinned revisions. It does not advance them to the latest upstream commit.

The destination is `$CODEX_HOME/skills`, or `~/.codex/skills` when `CODEX_HOME`
is unset. You can inspect the plan or choose an isolated destination:

```sh
python scripts/install.py --dry-run
python scripts/install.py --dest ./work/installed-skills
python scripts/install.py --offline --dest ./work/installed-skills
```

Dry-run performs no installation or download. If dependencies are missing, it
reports what must be initialized. Offline mode requires them to be present.
Existing identical skills are skipped. A different existing skill stops the
installation before any skill is changed. There is no force-overwrite option;
compare or back up an existing customization before choosing to replace it.

To ask an agent to do the installation, give it this repository and say:

> Install orchestrate-work, review-work, and their selected dependencies from this repository. Follow its
> README and use the bundled installer. Preserve existing customized skills and
> report any conflicts.

The installer is the dependency entry point. Copying only a workflow's skill
folder through a generic single-skill downloader does not install its dependencies.
`AGENTS.md` directs installation agents to the same procedure.

## Local plugin

The separate [review plugin](docs/review-work.md) assesses delivered code against
the approved plan, reports requirement evidence and quality scores, and produces
an offline HTML breakdown and work-thread handoff. Use `$review-work` or
`$review-work-plugin` explicitly. Each invocation performs one review; request a
re-review in the same chat after the work thread implements fixes. A new
installation needs fresh calibration before regular reliance on its Ready verdict.

Build the review package with:

```sh
python scripts/build_plugin.py --plugin review --dest work/plugin-package/halkliff-review-0.3.0
```

Build the local plugin with its selected dependency resources:

```sh
python scripts/build_plugin.py --dest work/plugin-package/halkliff-orchestration-0.3.0
```

The orchestration plugin exposes `$orchestrate-work-plugin`, `$design-work`
and `$configure-orchestration`. Both plugins carry the shared Python core and
their dependencies as private resources. You can still invoke all four workflows
as standalone skills.

Explicitly activated runs use pinned runtime snapshots, dispatch checks,
compact recovery context, observed event counters and checkout retirement
preflight. The existing skill retains goal definition, coordination, holds and
acceptance. Retirement preflight reports whether a checkout can be retired;
cleanup remains its owner's action.

After [registering the local marketplace](docs/orchestration-plugin.md#install-and-verify-hooks),
run the following command to install or update the orchestration plugin and
check its hooks through Codex.

```sh
python scripts/check_plugin_hooks.py --install
```

If Codex needs a trust review, open **Settings > Hooks**. After review,
run `python scripts/check_plugin_hooks.py` to verify without reinstalling.
The check exercises worker dispatch, startup, completion and context recovery
with local model replies. The separate review plugin has no hooks.

## Use

Invoke `$design-work` to evaluate an engineering decision or explain a trace.
Invoke `$configure-orchestration` to preview settings or apply an approved
change to an existing run. For upgrades, follow the
[transfer and rollback guide](skills/configure-orchestration/SKILL.md#move-a-paused-workflow).
Neither starts implementation. Use `$review-work`
for a separate assessment. Both plugins use their own pinned resources.

Invoke `$orchestrate-work` with the work you want to pursue. Setup uses
`in-your-own-words`, `sharpen` and `define-goal`. The
[skill](skills/orchestrate-work/SKILL.md) defines communication and escalation.

Confirm the understood outcome and proposed verification process before goal
activation or implementation. One setup proposal covers requirements, reserved
decisions, workspace, workstreams and verification; continuing a confirmed run
does not repeat that approval. Coordinators reuse the agreed process and refine
methods within its criteria and resource boundaries. See
[setup](skills/orchestrate-work/references/protocol.md#setup) and
[verification](skills/orchestrate-work/references/verification.md).

The verification generators contribute launch, readiness, real user journeys,
evidence and cleanup procedures. Orchestration records a process in its existing
plan or one linked `verification.md`, rather than creating a skill for every run.
`ea` supports scoped delegation and environment improvements under the same
authority, goal and hold rules. Existing `chief-of-staff` calls forward to `ea`.

Setup settles [live-goal or goal-free execution](skills/orchestrate-work/references/runtime.md#goals).
Each new run explicitly chooses its mode, recommending a live goal defined with
`define-goal`. Reuse an explicit choice supplied for that run; otherwise ask with
the setup proposal. Live-goal execution requires confirmed activation before
implementation; token budgets require an explicit request.

The orchestrator chooses [coordinator placement](skills/orchestrate-work/references/runtime.md#dispatch-and-workspace)
and concurrency from workstream independence, dependencies, task size and runtime
capacity. Substantial autonomous workstreams normally use separate coordinator task
threads with worker subagents; smaller tasks may use coordinator subagents.
An explicit author choice takes precedence. Suggested invocation prompts authorize
the needed task creation and coordination messages when sent by the author.
Task creation has no separate setup confirmation: invoking orchestration requests
substantial parallel work, with subagent-only execution when the task proves light.
Host creation and messaging rules still apply to the actual human request.

Main-thread workers can deliver findings and factual clarifications directly to
coordinator task threads listed in their briefs. Each coordinator answers in its own thread and the
worker retrieves the reply there. Decisions, consequential uncertainty, holds
and acceptance remain with the assigning parent; the main context receives
conclusions and evidence pointers instead of every exchange.

Before implementation dispatch, the orchestrator records a compact
[workstream plan](skills/orchestrate-work/references/protocol.md#workstream-plan)
in the existing `plan.md`, covering ownership, dependencies, workspace boundaries,
acceptance, integration order and concurrency. It includes the agreed model and
effort for each role and any workstream exceptions. Its rows track each spawned chat's
parent, host, ID, status and requested model/effort alongside the settings
observed by the host. Unavailable observations stay marked unverified. Coordinators
refine their worker assignments. `/plan` is optional; choosing it defers setup
and implementation until the host transitions to execution.

Goal setup asks for any review score threshold or assessment limit you have not
already supplied, offering **9/10 and three total assessments**. Substantial
deliverables pass coordinator review and independent verification (GPT-6.2 Sol High by default).
All agreed functional and non-functional requirements still need evidence;
a high score cannot waive them. Failed batches receive bounded corrections, then
a scoped hold at the limit. See the [review gate](skills/orchestrate-work/references/protocol.md#review-gate).

During setup, choose the models and reasoning efforts for the main orchestrator,
coordinators and workers together. The main chat's model selector controls its
actual model. The orchestration defaults are GPT-6.2 Astra High or GPT-6.2 Sol
xHigh for the main chat, GPT-6.2 Sol High/xHigh for coordinators and complex
implementation, and GPT-6 Luna xHigh for most implementation, research and summaries.
For example, you can assign one workstream a GPT-6.2 Sol High coordinator,
GPT-6.1 Terra High implementation workers and GPT-6 Luna xHigh for summaries
and simple bulk work. Other workstreams use their agreed routes.

Reversible internal decisions stay with the responsible agent. Questions about
public behavior, scope, compatibility, security, irreversible actions or conflicting
requirements escalate. Native messages carry routine coordination; only holds
require explicit ACKs. Current-state ledgers stay compact. The orchestrator chooses
shared main-checkout work or isolated clones/worktrees for each phase; the author's
choice prevails. Shared workers have explicit nonoverlapping scopes. Agents commit
in owned isolated checkouts and leave main-checkout changes uncommitted. The author
owns commits, branches and pushes there. Coordinators report completed isolated
work; the orchestrator confirms integration and releases checkouts for cleanup
once no further work needs them.

Workflow revision 2 is a repository update. Existing installations and live runs
are not migrated automatically. See the [revision and rollout notes](docs/orchestration-v2.md)
before adopting it in an existing run. Workers load a compact worker guide and
their brief. Packaged Git helpers handle dirty baseline capture and scoped delivery;
run their `--help` through the skill's Git reference.

See the [workflow diagrams](docs/orchestrate-work.md) for the goal loop,
uncertainty escalation, and artifact handoffs. The editable Mermaid blocks render
directly in GitHub's Markdown preview.

The orchestration runtime targets Codex: it needs the model, goal, task, and
subagent capabilities described in its runtime reference. Installing Markdown
does not grant unavailable tools or models. Other agent runtimes need a reviewed
runtime adapter before executing this hierarchy.

Invoke `unslop`, `benchmark-checklist` and `no-prose` explicitly. A delegated
assignment must carry the author's request. The first `no-prose` audit is
read-only and returns a proposal. Use `grill-me` for a design interview or
`grill-with-docs` for an interview with glossary work. Neither starts
implementation. Reload the client if the skill inventory needs a refresh.

## Continuous verification

Workers can hand an immutable snapshot to an independent verifier while they
continue other work. The [controller actions](skills/orchestrate-work/references/workflow.md#continuous-verification)
separate started checks from formal workload reviews. Each distinct obligation
defaults to three checks. Extra capacity needs author approval. A new commit or
replacement worker preserves the existing allowance.

Use [artifact lifetimes](skills/orchestrate-work/references/workflow.md#artifact-lifetimes)
to remove failed attempts, private reports and duplicate deliveries when their
last use ends. Use the [Git rules](skills/orchestrate-work/references/git.md#integration-under-target-movement)
to recheck affected open children when a target moves.

## Completion

Accepted runs end with one `<coord-root>/handoff.md`, linked to the existing
evidence and delivered changes. After completing the goal, the Orchestrator asks
whether you want an optional `/correct` session. Declining leaves the goal complete;
accepting authorizes only the correction scope you choose. Skill/plugin improvements
remain proposals until you request their implementation. Existing runs keep their
pinned instructions until you explicitly migrate them.

## Included skills

| Source | Selected skills |
| --- | --- |
| This collection | `orchestrate-work`, `design-work`, `configure-orchestration`, `review-work`, `define-goal` |
| pstack, adapted for Codex | `pstack-principles`, `unslop`, `how`, `why`, `blast-radius`, `no-comments`, `benchmark-checklist`, `correct`, `in-your-own-words`, `sharpen`, `no-prose`, `create-verification-skill`, `maintain-verification-skill` |
| Matt Pocock, with selected compatibility adaptations | `grilling`, `grill-me`, `grill-with-docs`, `writing-for-agents`, `domain-modeling`, `codebase-design`, `research`, `handoff`, `ea`, `chief-of-staff`, `perfect-docs`, `diagnosing-bugs` |
| Additional pstack skills | `create-formal-verification-skill`, `maintain-formal-verification-skill`, `statechart`, `reframe` |

Use the formal verification pair to create or maintain a repeatable check for a
specific invariant. The existing verification pair exercises the application's
public behavior. For TLA+ work, `statechart` runs TLC and writes a Mermaid chart
and a report of counterexamples. It needs a supported TypeScript runtime, Java
and TLC when invoked. For Lean 4 proofs it can inspect steps, dependencies,
gaps and trusted axioms. See the [Windows runtime guide](adapters/statechart/references/windows.md)
for the separate Lean and Lake prerequisites. `reframe` helps turn an ambiguous description into a
precise prompt using terminology from the relevant field.

The exact file list and pinned revisions live in [dependencies.json](dependencies.json).
Unchanged files come directly from submodules. Adapted files live under `adapters/`.
Each imported skill receives its upstream license text. See
[THIRD_PARTY.md](THIRD_PARTY.md) for provenance and attribution.

## Maintain

Run the installer tests with:

```sh
python -m unittest discover -s tests -v
```

Update dependencies deliberately: inspect upstream changes, update the submodule
gitlink and its matching manifest commit, review affected overlays and file
mappings, then run the tests and an isolated installation. Include both gitlinks
and `dependencies.json` in the same change. Do not use `git submodule update --remote`
as part of ordinary installation.

Keep contributor guidance in [AGENTS.md](AGENTS.md). The installer has no package
dependencies and runs no upstream build scripts.
