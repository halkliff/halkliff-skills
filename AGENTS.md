# Working in this repository

For an installation request, read README.md and run `python scripts/install.py`
from this checkout. It installs the complete dependency set. Do not install only
`skills/orchestrate-work`, overwrite a conflicting destination, or execute upstream
setup scripts. Use `--dest` for isolated checks.

Apply pstack-principles for changes. Invoke `unslop`, `benchmark-checklist` or
`no-prose` only on an explicit user request for that skill. Relay the request
when delegating it.

`dependencies.json` owns the file mapping and upstream revisions. Keep upstream
submodules unchanged except for an explicit dependency update. Codex adaptations
belong in `adapters/`.
Preserve `orchestrate-work`'s explicit-only invocation policy and upstream notices.

Verify installer changes with `python -m unittest discover -s tests -v`, followed
by a dry-run and real install into a temporary destination. Exercise the installed
artifacts; checking the source manifest alone is insufficient. Report runtime
orchestration as untested unless a live hierarchy was actually exercised.

For the local plugin, build the selected dependency blobs at manifest revisions
with `scripts/build_plugin.py`; preserve the upstream working checkouts. The
plugin wrapper is explicit-only and packaged dependencies are resources, not
additional discoverable skills. Keep run JSON mechanical; the existing skill
owns requirements, holds and acceptance. Verify packaged commands and supported
hook behavior before installation.

For an authorized local orchestration plugin install or update, follow the
[live hook check](docs/orchestration-plugin.md#install-and-verify-hooks).
Run `python scripts/check_plugin_hooks.py --install` after building. Exit 2
means Codex needs the author's trust review. Never grant or bypass trust.
After review, rerun without `--install`. Require exit 0 on the exact installed
build before reporting a verified update or pushing a release that requires
live checks. Report any skipped or failed check. Desktop chat interception
needs separate evidence. A source-only change needs no installation.

Build the separate review plugin with `scripts/build_plugin.py --plugin review`.
Its wrapper loads `review-work` and bundled resources directly; it has no session
activation or hooks. Follow `docs/review-work.md` for this package's installation
and calibration limits. Keep the builder's default orchestration profile intact.
