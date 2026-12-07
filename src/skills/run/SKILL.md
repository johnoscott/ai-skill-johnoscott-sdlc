---
name: run
description: Build and launch the project's app or dev server with its configured run command. Use when the user invokes {%cmd run%}.
display_name: Run App
short_description: Build and launch the project's app
default_prompt: Use {%cmd run%} to build and launch the app.
manual: false
scripts: [ledger.py]
---

Build and launch the app (or dev server). Usage: `{%cmd run%}` or `{%cmd run%} <repo>` in a workspace.
{%if claude%}(Claude Code has a built-in `/run`; the plugin's namespace keeps the two apart.){%endif%}

**The script.** `LEDGER` stands for `uv run <this skill's folder>/scripts/ledger.py`, run from anywhere in the
repo or workspace; add `--json` to read the result.

1. **Which repo.** A plain repo: itself. **In a workspace:** the repo named, else the child the current folder
   is in, else `default_repo` from `LEDGER where --json`, else ask.
2. **The command:** `LEDGER cmd run` (`--repo <name>` in a workspace). If it prints one, run it from that
   repo's folder.
3. **None configured:** look for the obvious one (a Makefile `dev` or `run` target, a `package.json` `dev` or
   `start` script, a `Procfile`, a README's "run" section). Say what you found and run it if it's plainly
   right; then offer to record it in `sdlc.yaml` at the ledger root (`commands: {run: <command>}`, or a child's
   `commands:` in `workspace.yaml`). Ask before writing either file.
4. **Look at it.** A change that compiles isn't done: launch it and check the thing that changed. Never stop or
   relaunch an instance you didn't start.
5. **Report:** "launched" (and where: a URL, a window) on success; the errors on failure.
