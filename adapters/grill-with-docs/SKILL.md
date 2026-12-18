---
name: grill-with-docs
description: A relentless interview to sharpen a plan or design, which also creates docs (ADR's and glossary) as we go.
---

# Grill with docs

Run the grilling workflow and the domain-modeling workflow together.
Read the installed grilling and domain-modeling SKILL.md files before starting.
Explicit invocation authorizes the interview and its glossary documentation,
not implementation, commits, publication, or issue-tracker changes.

First interview the user in rounds until the design tree is resolved. During
the interview, sharpen overloaded terms against the repository's existing
GLOSSARY.md or existing CONTEXT.md glossary, test the proposed model against concrete edge cases,
and distinguish facts from decisions.

When a term is resolved, update the appropriate glossary lazily. Use GLOSSARY.md
for a new project, and retain an existing project's glossary name. Offer an
ADR only for a hard-to-reverse, surprising decision that resulted from a real
trade-off. Use the repository's existing ADR and glossary formats. Do not
implement the design or publish external changes until the user confirms the
shared understanding.
