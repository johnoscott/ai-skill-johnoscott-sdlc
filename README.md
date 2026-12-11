# ai-skill-johnoscott-sdlc

My software development lifecycle — `feature → plan → (loop) → ship`, with the ledger, gates and
Stop-hook history behind it — packaged as an **installable skill pack**. You write it once,
vendor-neutrally, then **build** it for a coding agent and **install** it into that agent's
**user** prefs (every project) or **project** prefs (one repo).

**See it:** the pack's documentation and a demo of its artefacts viewer are published at
**[johnoscott.github.io/ai-skill-johnoscott-sdlc](https://johnoscott.github.io/ai-skill-johnoscott-sdlc/)**:
start with the welcome page, then the feed, the timeline and the sample slide show.

[![The artefacts sample site: Home, led by the welcome page](docs/images/artefacts-site.png)](https://johnoscott.github.io/ai-skill-johnoscott-sdlc/)

| vendor | invoke | user scope | project scope |
|---|---|---|---|
| **Claude Code** | `/feature` | `~/.claude/skills/` · hook in `~/.claude/settings.json` | `.claude/skills/` · `.claude/settings.json` |
| **OpenAI Codex** | `$feature` | `~/.codex/skills/` · `~/.codex/hooks.json` | `.codex/skills/` · `.codex/hooks.json` |
| **Cursor** | `/feature` | `~/.cursor/skills/` · `~/.cursor/hooks.json` | `.cursor/skills/` · `.cursor/hooks.json` |
| **Claude Code plugin** | `/sdlc:feature` | `~/.claude/skills/<namespace>/` (hook inside the plugin) | — |
| **Google Antigravity** | `/feature` | `~/.gemini/config/skills/` · `~/.gemini/config/hooks.json` | `.agents/skills/` · `.agents/hooks.json` |
| **Google Antigravity plugin** | `/sdlc:feature` | `~/.gemini/config/plugins/<namespace>/`, switched on in `~/.gemini/config/config.json` (hook inside the plugin) | — |

It works in any git repo, and in a **workspace** that manages several related repos. See "Projects:
a repo or a workspace" below.

## Quick start

```bash
uv sync --extra dev

uv run sdlc install -v claude --scope user                 # every project, Claude Code
uv run sdlc install -v codex  --scope project --project-dir ~/Developer/my-repo
uv run sdlc install -v all    --scope user --prefix sdlc-  # /sdlc-feature … avoids name clashes
uv run sdlc status                                         # what is installed where
uv run sdlc doctor --project-dir ~/Developer/my-repo       # check one repo's installs + readiness
uv run sdlc uninstall -v claude --scope user
```

Working on the pack itself: `make dev` previews this repo's artefacts locally (http://localhost:8790/) with the
artefacts viewer linked to its source in `src/`, so a viewer change shows on a reload.

### `sdlc doctor`

`sdlc doctor` is a read-only check of every install that affects one repo. It recommends exact
commands for anything wrong, and exits 1 on an error. `-q` shows only the problems. It checks:

- **Installs.** Each install is compared against a fresh render of `src/` to find files that are
  behind, edited locally or missing. It also catches a Stop-hook entry removed from settings, and
  plain Claude skills that collide with Claude Code's own commands (`/ship`, `/run`).
- **Conflicts.** The plain Claude install beside the plugin, more than one Claude Stop hook
  (Claude Code runs hooks in parallel, so the de-dupe can race), and duplicate skill directories.
- **Repo.** Whether the repo is a git repo, a workspace root, a workspace child (and listed in
  `workspace.yaml`) or neither. It also lists which skills can actually run given the `Scripts/`
  and files present at the ledger root.
- **Board.** When the ledger root has `board/`: it passes the board's checks, `board/out/` matches a
  fresh render, and no in-progress milestone's track file has sat unchanged for over 7 days.
- **Tools.** `git`, an authenticated `gh`, and Python 3.9+ when a hook is installed.

### As a Claude Code plugin (namespaced skills)

Plain skills share one flat namespace with Claude Code's own commands. A built-in `/ship`, for
example, collides with ours. The `claude-plugin` target builds the pack as a **plugin** instead,
so every skill is invoked as `/<namespace>:<skill>`, which can never collide:

```bash
uv run sdlc install -v claude-plugin --scope user                    # /sdlc:feature, /sdlc:ship …
uv run sdlc install -v claude-plugin --scope user --namespace dv     # /dv:feature … side by side
uv run sdlc uninstall -v claude-plugin --scope user --namespace dv
```

- It installs as one directory, `~/.claude/skills/<namespace>/`, which Claude Code loads as
  `<namespace>@skills-dir` (`/reload-plugins` or a restart). No marketplace is involved.
- `--namespace` (default `sdlc`) is the plugin name, and every cross-reference inside the skills
  follows it. It must be kebab-case. Several namespaces can be installed at once to compare them.
- The Stop hook ships inside the plugin (`hooks/hooks.json`, using `${CLAUDE_PLUGIN_ROOT}`), so
  nothing is merged into `settings.json`. It is off by default at user scope; `--hook` adds it.
- **User scope only.** Claude Code does not load a skills-dir plugin from a project's
  `.claude/skills/`, so `--scope project` is refused. For a one-off session, use
  `claude --plugin-dir dist/claude-plugin`.
- `-v all` means the four plain agents. The plugin is an alternative to the plain Claude install,
  so it is always named explicitly. Installing both warns, because every skill would then appear
  twice.
- `claude plugin validate dist/claude-plugin` passes. Its LICENSE and icon warnings only matter
  for submitting to the public plugin directory.

### As a Google Antigravity (agy) plugin

```bash
uv run sdlc install -v antigravity-plugin --scope user               # in agy: /sdlc:feature, /sdlc:plan …
uv run sdlc install -v antigravity --scope project --project-dir REPO --hook --no-skills   # agy's history hook, one repo
```

agy's own `/plan` (Planning Mode) wins over a plain skill called `plan`, so for agy the plugin is the
recommended install. It goes to `~/.gemini/config/plugins/<namespace>/`, is switched on in
`~/.gemini/config/config.json`, carries the pack's agy rules in `rules/AGENTS.md`, and passes
`agy plugin validate --strict`. It carries no hook, because a plugin's hook would fire in every agy session on the
machine. `--no-skills` installs only the history hook, into one repo's `.agents/hooks.json`, with its install
record beside the hook script and no skills folder (the same works for Claude Code:
`-v claude --scope project --hook --no-skills`). Run agy from the project folder:
`agy --dangerously-skip-permissions --settings '{"enableTerminalSandbox":false}'`.

**Claude Code and agy in one project:** install both plugins at user scope and both history hooks in the project
with `--no-skills`. The commands are identical, and each agent's Stop hook writes its own turns to the same
history. The full guide,
with how agy compares with Claude Code, is the
[agy support page](https://johnoscott.github.io/ai-skill-johnoscott-sdlc/antigravity-support/)
(`artefacts/antigravity-support/index.md`).

`install` always rebuilds first, so `src/` is the only thing you edit. Add `-n` / `--dry-run` to
preview. Restart the agent (or `/skills reload`) afterwards.

**The Stop hook** (`log_history.py`) logs each turn into `changes/NNN-*/NNN.01-HISTORY.md` on
`feature/NNN-*` branches and wip-commits the ledger. It is **on by default for `--scope project`
and off for `--scope user`**, because a user-scope hook fires in every repo you open. Override with
`--hook` / `--no-hook`.

### `--own-artefacts`: publish through our skill, not the vendor's

```bash
uv run sdlc install -v claude-plugin --scope user --own-artefacts      # on
uv run sdlc install -v claude-plugin --scope user --no-own-artefacts   # off again
```

This makes the artefacts skill **the** way to publish. Install doesn't touch this setting unless you
pass the flag, and uninstall removes it.

- **The rule.** A marked section (`<!-- sdlc:own-artefacts -->`, from `src/shared/own-artefacts.md`) goes
  into the rules file:
  - project scope: `CLAUDE.md` or `AGENTS.md`;
  - user scope: `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md` or `~/.gemini/GEMINI.md`;
  - Cursor keeps user rules in its settings, so it only warns.

  The rule says to publish through `artefacts`, never the vendor's own service. Design and diagram
  guidance (e.g. Claude's `/artifact-diagramming`) is fine to use. Hosted artifact runtime capabilities
  (`/artifact-capabilities`: connectors, uploads, asking the model, stored data) are not, because an
  artefact is static files in a bucket.
- **The deny (Claude Code).** `mcp__claude-artifacts__publish_version`, `publish_files` and `edit_version`
  are added to `permissions.deny` in `.claude/settings.json`. The read-only and guidance tools stay
  allowed. Uninstall removes only the entries it added. A deny you already had stays.

## The skills

`feature` · `plan` · `ship` · `quick` · `sync` · `backlog` · `roadmap` · `diary` · `run` ·
`loop-prep` · `loop-next` · `loop-next-sub-branch` · `artefacts` · `board`

The three that act outward — `feature`, `ship`, `quick` (they push, tag and merge) — are
**manual-only**: `disable-model-invocation: true` (Claude, Cursor) and
`allow_implicit_invocation: false` (Codex), so only a person typing them starts them. The rest read,
or change only the clone's own files, so an agent session — a manager, a worker, a loop — can
run them too. Antigravity has no equivalent flag; it may pick any skill up from its description.

The ledger skills carry `ledger.py` (`src/scripts/`, bundled by the `scripts:` frontmatter key; see
below). Two more carry their own scripts and may be picked up from what the user asks:

- **`artefacts`** publishes committed pages, documents and PDFs to the user's own bucket, every
  version kept, private behind a sign-in (Cloudflare Access, or signed links), with shares for people without an
  account; setting up a site is the skill's section 0 (`src/skills/artefacts/SKILL.md`). `artefacts.py` also:
  - **`adopt`** registers pages where they already live in feature folders, following archive moves
    and renumbers without changing their address. A folder of pages, or a folder named outright (a
    study with its rounds), is one artefact.
  - **`check`** tests that an artefact is self-contained: from its markup, and by loading each page in
    headless Chrome to catch what its scripts fetch. `publish` refuses what fails.
  - **`vendor`** makes a page self-contained. It snapshots what the page loads from outside: our files
    from their repo at a pinned commit, unpinnable web fonts, and npm modules at an exact version. These
    go into `_deps/` beside the page, and the references are rewritten.
  - **`publish --all|--changed [--dry-run] [--preview]`** publishes in batches. The preview serves a
    throwaway copy on localhost.
  - **`tag`** adds tags, and the viewer's `#tag` search and tag bar filter by them.
  - The viewer's folder pages nest everything below them by the repo's folders. Four views: Cards,
    List, Carousel, and a zoomable **Timeline**. The timeline places artefacts by when they were created
    (kept as `created` in `artefacts.yaml`, from git or set with `created <id> <date>`) over a calendar
    of years, months, weeks and days, using the whole page. A size slider and three card layouts (title
    below, title beside, pictures only) trade detail for how many fit. It interleaves close thumbnails
    in rows that fill the window,
    clustering only when the rows are full, shortens empty stretches, opens a full-page preview on click
    (Esc to close), and runs horizontally or vertically.
- **`board`** keeps the work-tracks board: each stream of work is a track (`board/<slug>.md`) of
  milestones that are done, in progress or planned, named by address (`motion/M2`). `board.py`
  checks the rules (times only from a record, only done has an end, …), makes every edit without
  disturbing the file, links milestones to features (`feature: 123`, `feature-done 123` on ship),
  runs only trusted tracks' `checks:`, and renders `board/out/board.html` and `STATUS.md`. The page
  is published as an artefact. `/loop /sdlc:board tick` runs it on a schedule in Claude Code
  (`docs/proposals/board.md`).

The `loop-*` skills carry `references/LOOP-PROCESS.md` and `references/WHY-LOOPS-STOP-AND-HOW-TO-FIX.md`.
A project's own `process/LOOP-PROCESS.md` still wins when present.

## Layout

```
src/                          ← THE SOURCE. Edit here.
  skills/<name>/SKILL.md        vendor-neutral skill: frontmatter + templated body
  shared/*.md                   docs bundled into skills (frontmatter `bundle:`)
  scripts/                      helpers copied into skills/<name>/scripts/ (frontmatter `scripts:`)
  hooks/log_history.py          the Stop hook (stdlib-only, Python 3.9+, all four vendors)
sdlc/                         ← the build + install tool (UV + Click)
  vendors.py                    every vendor fact: prefixes, paths, hook-config shapes
  render.py                     template engine + `build` → dist/<vendor>/
  installer.py                  manifest-tracked install / uninstall / status
  doctor.py                     `sdlc doctor`: install health + repo readiness
  cli.py                        `sdlc build|install|uninstall|status|doctor|vendors`
tests/                        ← render, install and end-to-end hook tests
dist/                         ← build output (gitignored)
```

### Source frontmatter

```yaml
---
name: plan                      # must equal the folder; kebab-case
description: Create and save a feature implementation plan … Use when the user invokes {%cmd plan%} …
display_name: Plan Feature      # → Codex agents/openai.yaml
short_description: …            # → Codex agents/openai.yaml
default_prompt: Use {%cmd plan%} to create an implementation plan.
manual: true                    # user-invoked only (the default when left out)
bundle: [LOOP-PROCESS.md]       # copy src/shared/<f> into references/
---
```

### Template language

`{% %}` is used because the bodies already contain literal `{{REPO}}`-style placeholders that
belong to other tools.

| tag | Claude | Codex | Cursor / Antigravity |
|---|---|---|---|
| `{%cmd feature%}` | `/feature` | `$feature` | `/feature` |
| `{%skill plan%}` | the `/plan` skill | the `$plan` skill | the `/plan` skill |
| `{%loop loop-next%}` | `/loop /loop-next` | `$loop-next` | `/loop-next` |
| `{%rules%}` | `CLAUDE.md` | `AGENTS.md` | `AGENTS.md` |
| `{%vendor%}` | Claude Code | OpenAI Codex | Cursor / Google Antigravity |
| `{%term gh auth login%}` | `` `gh auth login` in their own terminal (or `! gh auth login` in the prompt) `` | `` `gh auth login` in their own terminal `` | the same |
| `{%if claude%}…{%elif codex,cursor%}…{%else%}…{%endif%}` | per-vendor text; nests | | |

With `--prefix sdlc-`, every `{%cmd%}`/`{%skill%}`, every skill folder and every `name:` becomes
`sdlc-*`, so the cross-references still resolve.

## How install stays safe

Each install writes `<skills-dir>/.sdlc-manifest.json` with the hash of every file it placed.
That manifest drives four behaviours:

- **Re-install** updates files that are unchanged since the last install (`^`). It leaves a
  locally edited file alone (`~`, exit 3) unless you pass `--force`.
- **Removed skills.** Files a newer build no longer ships are deleted, but only if unedited.
- **Hook config** is *merged*: our entry is found by the `sdlc/log_history.py` marker and
  replaced in place, and every other hook in the file is kept. Uninstall removes only our entry,
  and deletes the file only if ours was all it held.
- **Directory conflicts.** Codex installs into `.codex/skills/`, which Codex reads and Antigravity
  doesn't. Both agents also read `.agents/skills/`, where an install for one would show up in the other.
  A Codex install made in `.agents/skills/` before 032 is moved by re-installing it. An install never
  replaces another vendor's in one folder unless `--force`. Cursor *also* reads `.agents/skills`,
  `.claude/skills` and `.codex/skills`, so installing Cursor beside another vendor in one project warns
  that every skill will appear twice.
- **Install records.** Each install records its files in `.sdlc-manifest.json`, in its skills folder; a
  hook-only install (`--no-skills`) keeps it beside the hook script and makes no skills folder.

The hook's de-dupe state now lives in `.git/sdlc-history-state.json`, which can't be committed.
The old hook wrote `.claude/hooks/.history-state.json` and needed `.gitignore` lines.

## Projects: a repo or a workspace

The skills read the project around them through `ledger.py` (`docs/proposals/generic.md`), so they name
no project of their own. Two shapes, detected rather than configured:

- **A repo.** One git repo. The ledger (`changes/NNN-*/`, `BACKLOG.md`, `ROADMAP.md`, `CHANGELOG.md`,
  `DIARY.md`, `board/`, `loops/`) sits at its top folder. Nothing to set up.
- **A workspace.** A repo whose `workspace.yaml` lists child repos (`name`, `kind: app|library`, `path`,
  `remote`, `default_branch`). The ledger is at the workspace root; one feature is one branch name in the
  workspace and in each child it touches; feature numbers are checked against every child's remote; ship
  goes libraries (tag) → apps → the workspace.

`ledger.py where|number|sync|status|gate|archive|bump|cmd` does the mechanical parts. An optional
`sdlc.yaml` at the ledger root holds what differs per project: the GitHub repo and project board, reserved
feature numbers, the `test`/`build`/`run` commands, versioning, extra ship gates, and **hooks**: a project
command that takes over a step (`ship: Scripts/ship`) for a project that already has its own tooling.
`sdlc doctor` checks the file and that every hook it names exists. Examples: `docs/examples/` (a repo, a
workspace, and deck-factory's own).

The pack began as deck-factory's own workflow commands. It is now the source: deck-factory installs it with
an `sdlc.yaml` that names its own scripts as hooks, and keeps its app-specific skills (`fleet`, `graduate`,
`promote`) in its own repo.

## Vendor reference (checked 2026-11)

- Claude Code: skills in `~/.claude/skills` / `.claude/skills`; hooks in `settings.json`.
- Codex: [skills](https://developers.openai.com/codex/skills) (`$HOME/.agents/skills`, `.agents/skills` up to the repo root; Codex 0.160.1 also reads `~/.codex/skills` and a project's `.codex/skills`, where the pack installs it, checked 2026-12-11) · [hooks](https://developers.openai.com/codex/hooks) (`~/.codex/hooks.json`, `<repo>/.codex/hooks.json`; project hooks need a trusted workspace).
- Cursor: [skills](https://cursor.com/docs/skills) (`.cursor/skills`, `~/.cursor/skills`; also reads `.agents`, `.claude`, `.codex` skill dirs; `name` must equal the folder) · [hooks](https://cursor.com/docs/hooks) (`hooks.json` with `"version": 1`, event `stop`; project hooks run from the project root).
- Antigravity: [skills](https://antigravity.google/docs/skills) (`.agents/skills`, global `~/.gemini/config/skills`) · [hooks](https://antigravity.google/docs/hooks) (`.agents/hooks.json`, `~/.gemini/config/hooks.json`; named hook objects with a `Stop` list).

**Checked live in agy 1.5.28 (2026-12-11, feature 030):** its plugin layout, its `Stop` hook and what it
receives, its transcript format, and that it reads `AGENTS.md` and `.agents/skills/` but not `.claude/` or
`CLAUDE.md`. It loads only the first 24,000 bytes of a skill, so a longer skill's agy build is split into
`parts/`.

**Unverified in a live agent:**

- Cursor's transcript format. The hook falls back to generic `role`/`content` records.
- The plain Antigravity target's user-scope paths (`~/.gemini/config/skills`, `~/.gemini/config/hooks.json`).

## Next steps

1. **Smoke each vendor live.** Install into a scratch repo, run `/feature`, and confirm the skill
   lists and the HISTORY entry lands.
2. **Move deck-factory over.** Its `sdlc.yaml` (hooks, reserved numbers, board) and its own copies of
   `fleet`, `graduate` and `promote`.
3. **`sdlc init`.** Write a starter `sdlc.yaml`, or a `workspace.yaml` for a new workspace.
