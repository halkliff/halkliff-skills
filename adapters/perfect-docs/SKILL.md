---
name: perfect-docs
description: Audit, write or organize library documentation sites, including quick starts, learning paths, task guides, API coverage, examples and link checks.
---

# Perfect Docs

Use this as a review framework within the request. Preserve local conventions and published URLs. For audits, report evidence, reader impact and proposed fixes only. Do not restructure the site, change CI or introduce tooling without scope. The topic files describe targets. Adapt them to the project and distinguish proposed checks from executed results.

## Vocabulary

Map these roles to the site's vocabulary.

- **Learn**: the reader's first journey through the library. It names the problems the library solves, then teaches every **concept** in **learning-graph** order.
- **Quick start**: the shortest path from install to working code, for one **mode** of use.
- **Mode**: a distinct way to use the library, such as a CLI and a library API, or one framework among several.
- **Guide**: one task, titled the way a developer searches for it.
- **Reference**: one **entry** per public export, from authored pages or checked source documentation.
- **Concept**: an idea a reader must hold to use the library. Its **home** is a heading in Learn.
- **Learning graph**: concepts as nodes, with an edge from A to B when B makes sense only after A. It has no cycles.
- **Forward mention**: a mention of a concept before its home in reading order. Check whether the reader actually needs the concept yet.
- **Home**: the one place a fact lives. Every other place links to it.
- **Entry**: the Reference heading for one export. Its anchor is the export's name.
- **Aside**: a collapsible block in Learn that holds depth a first-time reader can skip.
- **Fold**: lines of a code example hidden until the reader expands them.

## The sections

The site has three sections, and each owns one kind of fact:

| Section   | Owns                                                       | Links out to                              |
| --------- | ---------------------------------------------------------- | ----------------------------------------- |
| Learn     | what each concept is, why it exists, the order to learn it | Reference, on every export mention        |
| Guides    | the steps and choices of one task                          | Learn for concepts, Reference for exports |
| Reference | what each export does                                      | Learn, for the concept behind it          |

A fact lives in exactly one home. Every other page that needs it links there, with at most a one-line gloss. A change to a behaviour is then a one-place edit, and the site cannot contradict itself.

Every site has a quick start for each mode of use, first in the navigation, before Learn. A quick start takes the shape of a Guide (see [`guides.md`](guides.md)): it ends with working, checked code and teaches nothing, so every concept links to its home in Learn and every export to its entry.

The quick starts, Learn and Reference are complete: every mode has a quick start, every concept has a home in Learn, and every public export has an entry in Reference. Guides are extra and never needed for completeness.

## Topic files

Read a topic file when the work touches that area.

- [`learn.md`](learn.md): turning the learning graph into a reading order, breadth and depth, the problem-first arc, asides.
- [`guides.md`](guides.md): choosing Guide topics and the shape of a Guide.
- [`reference.md`](reference.md): the shape of an entry, and the coverage check.
- [`examples.md`](examples.md): concise examples, folds, and the examples check.
- [`links.md`](links.md): cross-link rules, the link check, the URL list and redirects.
- [`style.md`](style.md): the prose style, glossary terms, and the style review.

## Automated checks

Look for existing checks first. Propose missing coverage where useful. Distinguish compilation from successful execution.

1. **Examples**: every code block is checked by the project's compiler or type checker against the current source. See [`examples.md`](examples.md).
2. **Coverage**: every public export has an entry, and every entry names a public export. See [`reference.md`](reference.md).
3. **Cross-links**: every export mention in Learn and Guides links to its entry, and every entry links to Learn. See [`links.md`](links.md).
4. **Links**: every internal link and anchor resolves. See [`links.md`](links.md).
5. **Redirects**: every page or anchor that leaves the URL list has a redirect or alias. See [`links.md`](links.md).

What no check can judge (reading order, the problem each section opens with, the prose) is the job of the **style review** in [`style.md`](style.md).
