# Orchestrate-work

These Mermaid diagrams summarize [workflow revision 2](../skills/orchestrate-work/SKILL.md).
They inherit the renderer's light or dark theme. Edit the blocks directly;
GitHub renders them in Markdown previews.

## Roles and goal loop

The diagram shows the defaults. At setup, confirm models and efforts by role,
including any choices specific to a workstream or kind of worker. The agreed
plan also tracks spawned chats and the execution settings the host reports.

```mermaid
flowchart TB
    author([Author])
    orchestrator["Orchestrator<br/>Astra 6.2 High / Sol 6.2 xHigh"]
    research["Luna · xHigh<br/>Research · claim checks"]
    sol["Sol 6.2 · High / xHigh<br/>Decompose · delegate · verify"]
    luna["Luna · xHigh<br/>Research · implement · test"]
    complex["Sol 6.2 · High / xHigh<br/>Complex implementation"]
    verifier["Independent Sol 6.2 · High<br/>Verify evidence · critique"]
    confirmation{"Confirm outcome, models<br/>and verification?"}
    activation["Activate agreed goal / helpers"]
    acceptance{"Goal criteria met?"}
    complete([Complete])

    author -->|Outcome / constraints| orchestrator
    orchestrator -->|Understanding + sharpened goal + verification| confirmation
    confirmation -->|Corrections| orchestrator
    confirmation -->|Yes| activation
    orchestrator -->|Research question| research
    research -.->|Findings / uncertainty| orchestrator
    research -.->|Direct findings / clarifications| sol
    activation -->|Workstream plan + contract| sol
    sol -->|Worker guide + brief| luna
    sol -->|Worker guide + complex brief| complex
    luna -.->|Results / questions| sol
    complex -.->|Results / questions| sol
    sol -->|Reviewed candidate| verifier
    verifier -.->|Score / findings| sol
    sol -.->|Accepted slices / escalation| orchestrator
    orchestrator -->|Integrated checks| acceptance
    orchestrator -->|Integrated candidate| verifier
    verifier -.->|Integration assessment| orchestrator
    acceptance -->|Yes| complete
    acceptance -->|Remaining work| orchestrator
    orchestrator -.->|Author decision needed| author
```

Before dispatch, the orchestrator records the
[workstream plan](../skills/orchestrate-work/references/protocol.md#workstream-plan)
in the existing ledger. `/plan` is optional; when selected, setup and implementation
wait for the host to transition to execution.

New runs obtain one [setup confirmation](../skills/orchestrate-work/references/protocol.md#setup)
before activation or implementation. Coordinators and verifiers share the agreed
[verification process](../skills/orchestrate-work/references/verification.md):
real entry points, independently specified results, owned live resources and
retained evidence. Methods can improve within the confirmed criteria.
Goal-backed versus goal-free execution is explicitly confirmed, recommending a
live goal defined with `define-goal`. Coordinator placement is autonomous; there
is no separate task-creation setup question. Main-thread workers can clarify facts
directly with authorized Sol task threads while escalating decisions and uncertainty
to their assigning parent.

Goal setup asks for missing review settings, suggesting 9/10 and three total
assessments. The [review gate](../skills/orchestrate-work/references/protocol.md#review-gate)
requires both the agreed score and all functional/non-functional requirements.
Each verifier is independent of that candidate's implementer and reviewer.
Correct concrete deficiencies within the limit, then hold the failed batch and
its dependents. Routine edits share a batch; passing work proceeds without
another round for optional polish.

Repeat the coordinator and worker branches for each needed workstream. Each coordinator
owns an autonomous workstream and reviews its workers against the parent
contract and its derived criteria. Implementation workers remain leaves.
Research and summaries default to Luna. Separate coordinator tasks and a top-level goal each
require the author's explicit request. There is no fixed coordinator count;
concurrent coordinators and workers follow runtime capacity, with excess work
queued. xHigh is an effort setting, not a termination guarantee.

## Decisions and scoped holds

```mermaid
flowchart TB
    question["Worker encounters uncertainty"]
    bounded{"Reversible internal choice<br/>within accepted requirements?"}
    choose["Choose · record reason · verify"]
    sol["Sol reviews the question"]
    fact["Luna investigates a missing fact"]
    orchestrator["Orchestrator resolves shared decisions"]
    author["Author resolves intent or conflict"]
    hold["Hold affected work and dependents<br/>Track stopped ACKs"]
    resume["Update affected contracts<br/>Resume resolved scope"]

    question --> bounded
    bounded -->|Yes| choose
    bounded -->|No or unclear| hold
    hold --> sol
    sol -->|Fact needed| fact
    fact -.->|Evidence| sol
    sol -->|Resolved| resume
    sol -->|Unresolved| orchestrator
    orchestrator -->|New factual question| fact
    fact -.->|Evidence to assigning parent| orchestrator
    orchestrator -->|Resolved| resume
    orchestrator -->|Missing intent / conflicting requirements| author
    author -->|Decision| resume
```

Known requirement conflicts go promptly to the author; agents do not repeat
research to avoid that decision. Independent work may continue only when none of
the unresolved alternatives affects it. Only holds require ACKs. An explicit goal
pause stops all goal work. See [uncertainty](../skills/orchestrate-work/references/uncertainty.md)
and [goal lifecycle](../skills/orchestrate-work/references/runtime.md#goals).

## Work and evidence handoff

This sequence shows isolated clone work. Workers may instead share the main
checkout with assigned nonoverlapping scopes; the author's workspace choice prevails.

```mermaid
sequenceDiagram
    participant W as Worker
    participant S as Producing Sol
    participant A as Orchestrator
    participant I as Integration clone
    participant M as Author checkout
    participant B as Dependent Sol

    W->>W: Implement and test in agent clone
    W->>S: Commit + results + remaining limits
    S->>S: Review diff and behavior against criteria
    S->>A: Accepted slice + base + prerequisites
    A->>I: Integrate small accepted slice
    A->>M: Apply scoped changes, uncommitted
    A->>M: Check integrated acceptance
    A->>B: Accepted checkpoint + relevant findings
    B->>B: Sync own clone and continue assigned work
    Note over W,B: Native messages carry questions and reports.<br/>Files hold reusable work
    Note over I,M: Agents commit in their clones.<br/>The author commits in their repository
```

Workers run local checks, Sol reviews their evidence and behavior, and Orchestrator
checks the integrated result. Repeat checks only when changed inputs or missing
evidence justify it. Research reports can travel independently of code commits.
Receipt, local acceptance, integration and goal acceptance remain distinct.

Use one absolute coordination directory with a compact current ledger and
rewritten workstream state. Archive meaningful history outside the default read
path. Apply pstack-principles throughout. Use `unslop` only when the author
explicitly requests it for the output. See [work protocol](../skills/orchestrate-work/references/protocol.md) and
[Git isolation](../skills/orchestrate-work/references/git.md) for the operational rules.
