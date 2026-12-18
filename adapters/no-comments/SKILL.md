---
name: no-comments
description: Default for writing or editing code. Avoid unsolicited comments and docstrings. Preserve existing documentation and follow explicit documentation requests.
---

Write clear names and direct control flow. Skip narration, restatements and unsolicited API documentation. Respect project requirements and preserve directives, licenses, existing contracts and non-obvious constraints. Leave unrelated comments alone. In review, report issues without deleting text.

When the user requests comprehensive code documentation, cover every function and type in scope, including private ones. Follow the project's native documentation format. Explain purpose, behavior, inputs and their effects, outputs, errors, side effects and relevant invariants. Give realistic usage examples with expected results and link related types and operations using native cross-references. Check examples and links when possible and identify anything unverified. Follow narrower requests as given. Do not introduce a project-wide documentation policy implicitly.
