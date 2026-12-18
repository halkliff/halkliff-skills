# Reference

Reference describes what each public export does, for a reader who already understands the library. Choose one authoritative home per API. A site can render checked documentation from source comments or use native pages. Verify examples, anchors, cross-references and export coverage in the rendered result. Preserve detailed function and type documentation, including parameter behavior and examples. Keep private details out of public navigation.

## Entries

Each public export has exactly one **entry**: a heading whose anchor is the export's name. An entry holds:

1. **The signature**, as a checked code block (see [`examples.md`](examples.md)). When the signature changes, the build fails until the entry is updated.
2. **What it does**: parameters, the return value, and the errors it raises.
3. **Links to Learn**: at least one, to the concept behind the export.

An entry describes. The why and the teaching live in Learn, behind a link.

Things with no export (configuration files, CLI flags, environment variables) get hand-written entries too. Each needs a coverage check against the place its options are defined.

## The coverage check

The check runs both ways:

- It lists the package's public exports from its entry points, with the language's own tooling (the compiler, a module graph). Every export with no entry fails.
- It lists every entry. Every entry whose name is not a public export fails, so a rename or a deletion cannot leave a stale entry.

"Public" means what the package exposes to its users, not every symbol in the source. The check reads the code's exports, never its comments.
