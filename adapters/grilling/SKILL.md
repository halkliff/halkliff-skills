---
name: grilling
description: Interview the user when they request grilling or a design decision session. Resolve dependencies in rounds with contextual options.
---

# Grilling

Start from the current discussion. For “any open decisions? $Grill me”, resume the unresolved decisions. Preserve settled answers and constraints. Look up facts directly or give a worker a bounded research question. Identify unknowns honestly.

Map decisions and their prerequisites. Ask independent, answerable questions together in numbered rounds. For large trees, group related decisions into manageable rounds. Hold dependent questions until their prerequisites are settled. Wait for the answers after each round.

## Design choices

Explain what happens today, who is affected and what the choice changes. Give the relevant evidence or a concrete example. Offer distinct feasible options with comparable consequences. Include keeping current behavior when viable. Give a recommendation after the options and say what would change it. Leave room for another answer or deferral. Never infer consent from a default.

For a difficult interface question, use [codebase-design’s alternative interface exercise](../codebase-design/DESIGN-IT-TWICE.md) when useful. Bring back the trade-offs the caller will notice.

> **1. What happens to a late worker result?** A retry has already started. The old result may still help debugging.
>
> A. Discard it. Storage stays small, but the investigation loses evidence.
>
> B. Archive it separately. Reviewers can inspect it, at the cost of retention rules.
>
> I recommend B if the evidence can be retained safely. Neither option lets the old result complete the retry.

## Quick decisions

For a genuine binary choice, ask a short yes/no question and explain both outcomes. Keep the recommendation separate. Never turn a multi-way decision into agreement with a preferred answer.

Accept shorthand such as “1B, 2 yes, 3 defer”. Recompute the remaining branches. Clarify ambiguous answers. Finish with decisions, deferrals and their consequences, or say when no decisions remain. An interview alone grants no implementation authority.
