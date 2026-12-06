# Concepts

The ideas behind the SDLC skill pack: what it installs, the lifecycle the skills run, where
the work is recorded, and the ways a repo can be set up to use them.

> **Status key.** ✅ built in this repo · 💡 proposed, not built yet.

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
| **Manual-only** | `feature`, `ship` and `quick` push, tag and merge, so only a person typing them starts them. The rest an agent may run. ✅ |
| **Prefix** | `--prefix sdlc-` renames every skill (`/sdlc-feature`) and keeps the cross-references working. ✅ |
| **`ledger.py`** | Bundled with the ledger skills: the project's shape, the next feature number, sync, status, the ship gate, archiving, version bumps and the project's own commands. ✅ |
| **`sdlc.yaml`** | Optional, at the ledger root: what differs per project (GitHub repo and board, reserved numbers, commands, versioning, gates, hooks). ✅ |

---

## 2. The lifecycle

The core path is **`feature → plan → (loop) → ship`**. Small changes use `quick` instead.

| Skill | Role |
|---|---|
| `feature` | Allocates the next feature number `NNN`, opens branch `feature/NNN-NAME`, creates `changes/NNN-NAME/`, and files a GitHub issue and board entry. |
| `plan` | Writes `NNN.MM-TITLE.md`, a plan with **acceptance items**. |
| `loop-prep` / `loop-next` / `loop-next-sub-branch` | Breaks a large plan into steps (`loops/NNN-NAME/STEPS.md`, `PROGRESS.md`, …) and runs one ready step at a time. |
| `ship` | Runs the **ship gate**, then handles the version, `CHANGELOG`, PR, merge and archive, and returns to `main`. |
| `quick` | The small-change loop: small fixes batched on one rolling **umbrella** feature (`NNN-FIXES`) that ships as one. |
| `sync` | The one sanctioned way to pull: fetch and fast-forward the repo, or the workspace and every child. |
| `backlog` / `roadmap` / `diary` | Maintain `BACKLOG.md`, `ROADMAP.md` and `DIARY.md`. Each creates its file if missing. |
| `run` | Builds and launches the app with the project's `run` command. |
| `board` / `artefacts` | The work-tracks board, and publishing pages to the owner's own bucket. |

### Gates

- **Feature number.** `ledger.py number` picks the next free `NNN` by scanning local `changes/` and
  the `feature/*` branches on every remote, so separate clones can't collide. Numbers from
  `numbers.reserved_from` up are held back. ✅
- **Ship gate.** `ledger.py gate NNN`: the feature branch is pushed and clean in every repo that carries
  it, the plan's acceptance items are ticked, and the project's `gates:` commands pass. `ship force`
  overrides only the acceptance items. ✅
- **Hooks.** A project with its own tooling names it in `sdlc.yaml` (`hooks: {gate: …, ship: …}`) and
  the skill runs that instead of the built-in step. ✅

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

Two shapes, detected by `ledger.py` (a `workspace.yaml` at or above the repo makes it a workspace).

### A repo ✅

`sdlc install --scope project` (or at user scope). The repo is its own ledger root, and every skill
works with no setup: the GitHub repo comes from `origin`, and every setting has a default. Add
`sdlc.yaml` for a project board, reserved numbers, the project's commands or hooks.

### Workspace ✅

A **workspace** is a parent repo that holds the ledger and the orchestration and **no code**.
Sessions run from its root.

```
my-workspace/                 ← git repo, no code (enforced by CI)
  workspace.yaml              the child manifest
  CLAUDE.md  README.md  ROADMAP.md  BACKLOG.md  CHANGELOG.md
  sdlc.yaml                   optional settings and hooks
  changes/  loops/  probes/  acceptance/
  docs/  templates/{app,library}/
  repo/app/<name>/            ← children: their own clones, gitignored here (not submodules)
  repo/lib/<name>/
```

- **Child.** An app or library repo (by convention under `repo/<kind>/<name>`), listed in `workspace.yaml` with
  `kind`, `path`, `remote`, `default_branch`, and `pin` for a library. It keeps its own history;
  the workspace never owns it.
- **`default_repo`.** The child a command acts on when nothing else names one.
- **One feature branch name for all repos.** `feature/NNN-NAME` is opened in the workspace and
  in every child the feature touches.
- **Clone letter.** `.workspace-clone` identifies the clone (A, B, …). Several clones of one
  workspace can run concurrently.

### Child of a workspace ✅

The repo is listed in a workspace's `workspace.yaml`. A session started inside it still finds the
workspace's ledger (`ledger.py`, the Stop hook and `sdlc doctor` all look upwards for `workspace.yaml`).

---

## 5. Moving between setups

```
   repo ──── adopt ────▶ child of an existing workspace

   new workspace + first child  =  init --workspace <dir> --adopt <repo>
```

| Command | Does | Status |
|---|---|---|
| `sdlc init [dir]` | Writes a starter `sdlc.yaml` | 💡 |
| `sdlc init --workspace <dir>` | Creates an empty workspace | 💡 |
| `sdlc init --workspace <dir> --adopt <repo>` | Creates a new workspace with this repo as its first child and `default_repo` | 💡 |
| `sdlc adopt <repo> --workspace <dir> --kind app\|library` | Adds an existing repo to an existing workspace | 💡 |
| `sdlc init --child app\|library <name>` | Scaffolds a brand-new child from `templates/` | 💡 |

**Adopt** is the main operation. Starting a new workspace means creating an empty one, then
adopting the repo into it. Adopting:

1. **Places** the repo at `repo/<kind>/<name>`, by cloning it fresh (safer) or moving the directory.
2. **Registers** it in `workspace.yaml`, and sets `default_repo` if it is the first child.
3. **Freezes the ledger**: the repo's own `changes/` stays as an archive, and new work goes to
   the workspace's `changes/`. The hook already supports it.
4. **Keeps feature numbers unique**: `ledger.py number` must count the archived numbers too, or
   adopt reserves that range.
5. **Refuses** if the tree is dirty or a `feature/NNN-*` branch is active.
6. **Moves the install**: it runs `sdlc install` at the workspace root (where sessions run) and
   offers to uninstall it from the child.
7. **Moves the shared config**: `sdlc.yaml` (one board for all children) goes to the workspace, and
   so does `CHANGELOG.md`, which is product-level.

---

## 6. Glossary

| Term | Meaning |
|---|---|
| **NNN** | A feature number, three digits, unique across the workspace. Loop sub-steps add a letter (`257a`). |
| **MM** | A plan's number within a feature (`NNN.MM-*.md`). `00` is the prompt and `01` the history. |
| **Acceptance items** | The checks a plan lists, as a checklist. The ship gate refuses while any is unticked. |
| **Umbrella** | The rolling `NNN-FIXES` feature where `quick` changes land. |
| **Hook** | A project command named in `sdlc.yaml` that takes over a pack step (`ship: Scripts/ship`). |
| **Pin** | The version tag of a library child that consumers build against, recorded in `workspace.yaml`. |
