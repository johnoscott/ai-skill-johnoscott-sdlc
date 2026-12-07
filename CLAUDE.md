# CLAUDE.md

The SDLC skill pack: vendor-neutral sources in `src/`, built per vendor into `dist/` and installed into a
vendor's user or project prefs by the `sdlc` CLI (UV + Click). See README.md for the full picture.

## Commands

```bash
uv sync --extra dev
uv run pytest -q                    # render + install + end-to-end hook tests (must stay green)
uv run ruff check .
uv run sdlc build -v all            # → dist/<vendor>/
uv run sdlc install -v <vendor> --scope user|project [--project-dir DIR] [-n]
make dev                            # local preview: this repo's artefacts at http://localhost:8790/, viewer linked to src/
```

## Rules

- **Preview new features and changes locally first** (the owner's standing wish, 2026-12-07): run `make dev`
  in the background and give the owner its `preview at …` URL. The viewer there is linked to
  `src/scripts/artefacts_viewer/`, so an edit shows on a reload. Update the live site (`artefacts.py viewer`)
  only when the owner asks.

- **Record every test or trial, and its results, as an artefact in this repo, and publish it** (the owner's
  standing wish, 2026-12-08): agent trials, manual test runs, review results. One Markdown artefact per trial
  (`artefacts.py new <id> --kind md`, tagged `agent-trial` or `test`), with how it was run, the prompts or steps,
  a results table and what it led to; add a re-run to the same artefact and republish. Publishing it is part of
  the request: no separate yes needed for these.

- **Edit `src/`, never `dist/`** — `dist/` is regenerated on every build/install and is gitignored.
- **Vendor facts live only in `sdlc/vendors.py`.** A skill body never hard-codes `/x` or `$x`: use
  `{%cmd x%}`, `{%skill x%}`, `{%rules%}`, and `{%if <vendor>%}` for genuinely vendor-specific text.
- **No project facts in a skill.** The pack serves any repo or workspace (`docs/proposals/generic.md`): a
  skill reads the project's shape and settings from `ledger.py where` (`sdlc.yaml`, `workspace.yaml`) and
  never names a project, a path like `repo/app/x`, a feature number or a dated ruling.
- **`src/hooks/log_history.py` is stdlib-only and Python 3.9-compatible** (it runs under the system
  `python3`), prints nothing to stdout, and always exits 0. `tests/test_hook.py` runs it under `/usr/bin/python3`.
- Never run `sdlc install --scope user` against the real home directory in tests — pass `--home`.
