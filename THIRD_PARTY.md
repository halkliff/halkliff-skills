# Upstream sources and adaptations

## pstack

Source: [cursor/plugins, pstack](https://github.com/cursor/plugins/tree/main/pstack),
checked out at `upstream/cursor-plugins`. Its pinned commit is recorded in
`dependencies.json` and the Git submodule entry.

The pstack directory includes an MIT license, copyright 2026 Lauren Tan.
The installer includes that exact text as `LICENSE.upstream.txt` in every
installed pstack-derived skill. The source notice remains at
`upstream/cursor-plugins/pstack/LICENSE`.

The collection preserves the previously reviewed Codex adaptations of `how`,
`why`, `blast-radius`, `unslop`, and `no-comments`. `pstack-principles` is a
consolidated entry point with selected principle notes, not the upstream Cursor
router. It includes `principle-explain-the-number` and its adapted
`benchmark-checklist` dependency. Both `unslop` and `benchmark-checklist`
require explicit user requests. The `no-prose` adaptation also requires an
explicit request and starts with a read-only proposal. The explicit `correct` adaptation preserves
the enforcement-first workflow without granting commits or broad instruction
edits. Cursor-specific agents, model settings, setup commands, and automations
are not part of this installation.
The consolidated principle notes use sibling Markdown links so their references
resolve in the installed aggregate rather than the upstream directory layout.
The `in-your-own-words`, `sharpen` and verification-generator adaptations use
native Codex tools and preserve author authority, real-path evidence and resource
ownership. Orchestration uses the generators' procedures without generating a
new skill unless requested. All selected `why` playbooks are mapped so their
installed relative links resolve.

The formal verification generators, `statechart` and `reframe` carry the reviewed
Codex instructions and metadata. Most statechart modules come directly from the
pinned source. Its runtime lookup and rendering notes are adapted for native
Windows, including a PowerShell guide. Development tests and their model corpora
remain in the submodule. The pinned Lean frontend, extractor, analysis and
rendering modules ship with the CLI. Java, TLC, Lean, Lake and the optional
SVG renderer remain external tools.

## Matt Pocock skills

Source: [mattpocock/skills](https://github.com/mattpocock/skills), checked out at
`upstream/mattpocock-skills`. The repository includes an MIT license, copyright
2026 Matt Pocock. The installer includes that exact text as `LICENSE.upstream.txt`
in each installed skill derived from this repository. The source notice remains
at `upstream/mattpocock-skills/LICENSE`.

Selected skill contents were previously installed and reviewed against commit
`3cca18b368ae95cdbdebbff572ccafa662551015`. This collection preserves those reviewed
semantics through explicit file mappings and overlays. Its current submodule pin
is a separate source snapshot; pulling upstream does not silently replace the
reviewed adaptations.

The explicit `grill-me` and `grill-with-docs` entry points reuse `grilling`.
They preserve contextual alternatives, brief answers and deferrals.
The second also uses `domain-modeling` for scoped glossary work.
`perfect-docs` adapts Matt’s documentation guidance for audits and
source-generated references. Issue-tracker setup and publishing are excluded.

The research adaptation lets an assigned worker investigate directly without
recursive delegation. Bounded findings may be returned in native messages;
substantial reusable findings and contract-required reports remain Markdown
artifacts. The writing-for-agents invocation reference describes Codex's
`agents/openai.yaml` policy. The latter preserves the required skill description
and does not treat another client's frontmatter as Codex configuration.

The `grilling` overlay keeps dependencies between questions and links to the
interface exercise in `codebase-design`. The ADR adaptation preserves earlier
decisions by default, subject to repository retention rules.

The domain-modeling overlay follows upstream `GLOSSARY.md` naming for new
projects while preserving existing `CONTEXT.md` glossaries. `handoff` uses
a requested destination, native skill references and scoped evidence pointers;
the orchestration completion contract selects its recorded coordination root.
Both `handoff` and `correct` retain explicit-only Codex invocation policies.
Matt renamed `chief-of-staff` to `skills/in-progress/ea`. The local
`chief-of-staff` entry point delegates to the adapted `ea` for compatibility.
It preserves the caller’s authority, routing, goal and hold rules. Neither
entry point grants permission for cleanup, publication or scheduling.

## define-goal

`skills/define-goal` preserves the local skill and its supplied Apache-2.0
`LICENSE.txt`. It is packaged directly because it is not supplied by either of
these upstream repositories. No additional provenance or copyright ownership
is inferred from the presence of that license file.

## Review and update policy

The earlier local adaptation work is the behavioral baseline. A manifest entry
uses an upstream file directly only when it matches that reviewed baseline, or
when an explicit compatibility change has been reviewed. Local overlays are
maintained here; upstream submodules remain separate Git repositories.

License texts for upstream work continue to apply regardless of the license
chosen for this collection's original work. Retain the included notices when
redistributing installed skills.

The author chose MIT for this collection's original work; see the root `LICENSE`.
This does not replace `define-goal`'s supplied Apache-2.0 license or upstream notices.
