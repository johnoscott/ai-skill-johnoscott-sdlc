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
```

## Rules

- **Edit `src/`, never `dist/`** — `dist/` is regenerated on every build/install and is gitignored.
- **Vendor facts live only in `sdlc/vendors.py`.** A skill body never hard-codes `/x` or `$x`: use
  `{%cmd x%}`, `{%skill x%}`, `{%rules%}`, and `{%if <vendor>%}` for genuinely vendor-specific text.
- **No project facts in a skill.** The pack serves any repo or workspace (`docs/proposals/generic.md`): a
  skill reads the project's shape and settings from `ledger.py where` (`sdlc.yaml`, `workspace.yaml`) and
  never names a project, a path like `repo/app/x`, a feature number or a dated ruling.
- **`src/hooks/log_history.py` is stdlib-only and Python 3.9-compatible** (it runs under the system
  `python3`), prints nothing to stdout, and always exits 0. `tests/test_hook.py` runs it under `/usr/bin/python3`.
- Never run `sdlc install --scope user` against the real home directory in tests — pass `--home`.
