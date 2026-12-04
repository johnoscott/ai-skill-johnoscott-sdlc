# Concepts

The ideas behind the SDLC skill pack: what it installs, the lifecycle the skills run, where
the work is recorded, and the ways a repo can be set up to use them.

> **Status key.** ✅ built in this repo · 🔶 exists in deck-factory, not yet ported ·
> 💡 proposed, not built anywhere.

---

## 1. The skill pack

The pack is **one set of vendor-neutral sources** (`src/`), rendered per agent and installed
into that agent's preferences.

```
src/skills/<name>/SKILL.md ─┐
src/shared/*.md             ├─ sdlc build ─▶ dist/<vendor>/ ─ sdlc install ─▶ user or project prefs
src/hooks/log_history.py   ─┘
```

| Concept | Meaning |
|---|---|
| **Vendor** | A coding agent: Claude Code, OpenAI Codex, Cursor, Google Antigravity. Every vendor-specific fact lives in `sdlc/vendors.py`. ✅ |
| **Template tags** | `{%cmd x%}` → `/x` or `$x`; `{%skill x%}`; `{%rules%}` → `CLAUDE.md` or `AGENTS.md`; `{%if vendor%}…{%endif%}`. A skill body never hard-codes a vendor. ✅ |
| **Scope** | **user**: every project the agent opens (`~/.claude/skills`, …). **project**: one repo (`.claude/skills`, …). ✅ |
| **Manifest** | `<skills-dir>/.sdlc-manifest.json` records the hash of each installed file. Re-installs update only unedited files, and uninstalls remove only what the pack placed. ✅ |
| **Manual-only** | Every skill is user-invoked. The skills push, tag and merge, so nothing should fire them on its own. ✅ |
| **Prefix** | `--prefix sdlc-` renames every skill (`/sdlc-feature`) and keeps the cross-references working. ✅ |
| **Importer** | `tools/import_deck_factory.py` regenerates `src/skills/` from deck-factory. While it exists, edit its `PATCHES`, not `src/skills/` directly. ✅ |

---

## 2. The lifecycle

The core path is **`feature → plan → (loop) → ship`**. Small changes use `quick` instead.

| Skill | Role |
|---|---|
| `feature` | Allocates the next feature number `NNN`, opens branch `feature/NNN-NAME`, creates `changes/NNN-NAME/`, and files a GitHub issue and board entry. |
| `plan` | Writes `NNN.MM-TITLE.md`, a plan with **acceptance items**. |
| `loop-prep` / `loop-next` / `loop-next-sub-branch` | Breaks a large plan into steps (`loops/NNN-NAME/STEPS.md`, `PROGRESS.md`, …) and runs one ready step at a time. |
| `ship` | Runs the **ship gate**, then handles the version, `CHANGELOG`, PR, merge and archive, and returns to `main`. |
| `quick` | The small-change loop: under ~100 lines in one repo, made on the release's rolling **umbrella** branch, with no issue of its own. |
| `sync` | The one sanctioned way to pull: fetch and fast-forward the workspace and every child. |
| `backlog` / `roadmap` / `diary` | Maintain `BACKLOG.md`, `ROADMAP.md` and `DIARY.md`. Each creates its file if missing. |
| `fleet` | Coordinates concurrent dev instances, worktree slots and acceptance lists (`Scripts/fleet`). |
| `graduate` / `promote` / `run` | Move proven code into a public repo, move a published build to a wider channel, and build and launch the app. These are still deck-factory-specific. |

### Gates

- **Feature number.** `Scripts/feature-number` picks the next free `NNN` by scanning local
  `changes/` and the `feature/*` branches on every remote, so separate clones can't collide. 🔶
- **Ship gate.** `Scripts/ship-gate --changeref NNN` reads the acceptance verdicts. `pending` and
  `accepted-with-issues` block the ship; only `ship force` overrides them. 🔶
- **Graceful degradation.** Where `Scripts/fleet` is absent, the acceptance gate is skipped and
  the acceptance items are just plan text.

---

## 3. The ledger

Every feature leaves a record in its own directory:

```
changes/NNN-FEATURE-NAME/
  NNN.00-PROMPT.md       what was asked; the repos it touches
  NNN.01-HISTORY.md      turn-by-turn log, written by the Stop hook
  NNN.02-INITIAL-PLAN.md plans, numbered MM = 02, 03, …
loops/NNN-FEATURE-NAME/  STEPS.md · PROGRESS.md · COMMON-CONTEXT.md · ITERATION-LOG.md
```

**The Stop hook** (`log_history.py`) runs after every agent turn. On a `feature/NNN-*` branch it
appends to `NNN.01-HISTORY.md` and makes a `wip(NNN)` commit, so the commit hash it records is
real. On any other branch it does nothing. It is on by default for project scope and off for
user scope. If a **workspace** is above the repo, it logs to the workspace's `changes/`. ✅

---

## 4. Ways to set up a repo

A repo can be set up in one of four ways. Today the skills assume the **workspace** setup.

### Surfaces only ✅

`sdlc install --scope project`. This installs the skills and the hook and nothing else. It's the
deck-factory `--target` mode. `backlog`, `roadmap`, `diary` and most of `plan` work like this.
`feature`, `ship`, `sync` and `quick` need the scripts and `workspace.yaml`, so they don't.

### Workspace 🔶

A **workspace** is a parent repo that holds the ledger and the orchestration and **no code**.
Sessions run from its root.

```
my-workspace/                 ← git repo, no code (enforced by CI)
  workspace.yaml              the child manifest
  CLAUDE.md  README.md  ROADMAP.md  BACKLOG.md  CHANGELOG.md
  Makefile  Scripts/          status · doctor · clone · feature-number · ship-gate · ship · fleet
  changes/  loops/  probes/  acceptance/
  docs/  templates/{app,library}/
  repo/app/<name>/            ← children: their own clones, gitignored here (not submodules)
  repo/lib/<name>/
```

- **Child.** An app or library repo under `repo/<kind>/<name>`, listed in `workspace.yaml` with
  `kind`, `path`, `remote`, `default_branch`, and `pin` for a library. It keeps its own history;
  the workspace never owns it.
- **`default_repo`.** The child a command acts on when nothing else names one.
- **One feature branch name for all repos.** `feature/NNN-NAME` is opened in the workspace and
  in every child the feature touches.
- **Clone letter.** `.workspace-clone` identifies the clone (A, B, …). Several clones of one
  workspace can run concurrently.

### Standalone 💡

The repo is its own ledger root. It's modelled as **a workspace with no children**, so the
skills keep one code path. It needs its own marker (e.g. `mode: standalone`) so it is never
mistaken for a parent workspace.

### Child of a workspace 🔶 / 💡

The repo is registered in some workspace's `workspace.yaml`.

---

## 5. Moving between setups

```
                   init --standalone
   plain repo ───────────────────────────▶ standalone
        │                                       │
        │ adopt                                 │ adopt
        ▼                                       ▼
   child of an existing workspace  ◀─────  (same operation)

   new workspace + first child  =  init --workspace <dir> --adopt <repo>
```

| Command | Does | Status |
|---|---|---|
| `sdlc init --standalone [dir]` | Makes the repo its own ledger root | 💡 |
| `sdlc init --workspace <dir>` | Creates an empty workspace | 🔶 (`install-workflow.sh --workspace`) |
| `sdlc init --workspace <dir> --adopt <repo>` | Creates a new workspace with this repo as its first child and `default_repo` | 💡 |
| `sdlc adopt <repo> --workspace <dir> --kind app\|library` | Adds an existing repo to an existing workspace | 💡 |
| `sdlc init --child app\|library <name>` | Scaffolds a brand-new child from `templates/` | 🔶 (`install-workflow.sh --child`) |

**Adopt** is the main operation. Starting a new workspace means creating an empty one, then
adopting the repo into it. Adopting:

1. **Places** the repo at `repo/<kind>/<name>`, by cloning it fresh (safer) or moving the directory.
2. **Registers** it in `workspace.yaml`, and sets `default_repo` if it is the first child.
3. **Removes the standalone marker**, so the child doesn't look like a workspace itself.
4. **Freezes the ledger**: the repo's own `changes/` stays as an archive, and new work goes to
   the workspace's `changes/`. deck-factory made this move in its feature 601, and the hook
   already supports it.
5. **Keeps feature numbers unique**: `feature-number` must count the archived numbers too, or
   adopt reserves that range.
6. **Refuses** if the tree is dirty or a `feature/NNN-*` branch is active.
7. **Moves the install**: it runs `sdlc install` at the workspace root (where sessions run) and
   offers to uninstall it from the child.
8. **Moves the shared config**: `.claude/github-project.json` (one board for all children) goes
   to the workspace. Where `CHANGELOG.md` belongs still needs checking against `Scripts/ship`.

---

## 6. Glossary

| Term | Meaning |
|---|---|
| **NNN** | A feature number, three digits, unique across the workspace. Loop sub-steps add a letter (`257a`). |
| **MM** | A plan's number within a feature (`NNN.MM-*.md`). `00` is the prompt and `01` the history. |
| **Acceptance items** | The checks a plan lists. The ship gate reads their verdicts. |
| **Umbrella** | The release's rolling `NNN-*-FIXES` branch where `quick` changes land. |
| **Lane / slot** | A concurrent dev instance and its worktree (`.claude/worktrees/slot-*`), managed by `fleet`. |
| **Graduation** | Moving proven private code into a public library or the public app. |
| **Unveil** | Making a `-prelaunch` repo public through a history-less push, never by flipping visibility. |
| **Pin** | The version tag of a library child that consumers build against, recorded in `workspace.yaml`. |
