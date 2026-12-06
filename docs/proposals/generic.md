# A generic pack: any repo, or a workspace of repos

Status: built (2026-12-06); deck-factory not yet moved over. Examples: `docs/examples/*.sdlc.yaml`. Owner decisions, 2026-12-06:

- **The pack owns the skills.** The importer (`tools/import_deck_factory.py`) is retired: deck-factory
  installs the pack like any other project and keeps its own facts in its config.
- **App-specific skills go home.** `fleet`, `graduate` and `promote` leave the pack; deck-factory keeps
  them as its own project skills (it still has the originals). `run` stays, generic: it runs the repo's
  configured run command.
- **Pack built-ins, project hooks.** The pack ships one script, `ledger.py`, covering numbers,
  sync, status, the ship gate and archiving. `sdlc.yaml` can name a project command for any step, so a project
  with heavier tooling (deck-factory's `Scripts/ship`) keeps it.

## Two shapes

| | **repo** (default) | **workspace** |
|---|---|---|
| What | one git repo | a git repo whose `workspace.yaml` lists child repos (apps, libraries) |
| Ledger root | the repo's top folder | the workspace root |
| Ledger | `changes/`, `BACKLOG.md`, `ROADMAP.md`, `CHANGELOG.md`, `DIARY.md`, `board/`, `loops/` | the same, at the workspace root |
| Code | in the repo | in the children; one feature = one branch name in the workspace and each child it touches |
| Feature numbers | local `changes/` + `feature/*` on `origin` | the same + `feature/*` on every child remote |
| Issue | in the repo's GitHub repo | in the workspace's GitHub repo; a child PR says `owner/ws#M` |
| Ship | gate → CHANGELOG → (bump) → PR → merge → archive → close | libraries first (tag), then apps (PR, merge), then the workspace records it all |

The shape is detected, never asked: a `workspace.yaml` at or above the repo makes it a workspace
(`ledger.py where` reports it). A plain repo needs **no config at all**: every setting below has a default.

## `sdlc.yaml` (optional, at the ledger root)

```yaml
github:
  repo: owner/name          # default: the ledger repo's origin
  issues: true              # create/close an issue per feature
  project: {owner: owner, number: 3}   # a GitHub Project board; omit for none
numbers:
  pad: 3
  reserved_from: 900        # numbers >= this are never allocated (a held-back feature); omit for none
  reserved_note: "900 is held for Sharing & Collaboration (owner, 2026-12-02)"
commands:                   # run from the repo they belong to; a workspace child can override in workspace.yaml
  test: make test
  build: make build
  run: make dev
  lint: make lint
version:                    # omit when the repo isn't versioned
  file: VERSION             # bump it at feature start or ship
  bump: make bump           # the command that writes the next version (default: patch bump of the file)
  claim_at_start: false     # bump when the feature starts (CI version-check stays green) vs at ship
gates:                      # extra commands that must pass before ship (each from the ledger root)
  - make lint
hooks:                      # a project's own command takes over a pack step entirely
  number: Scripts/feature-number
  sync: make sync
  status: make status
  gate: Scripts/ship-gate --changeref {n}
  ship: Scripts/ship
  version_claim: Scripts/feature-bump {repo} --changeref {n}
owner: {name: Sam, timezone: Europe/London}
```

`workspace.yaml` keeps its existing shape (deck-factory's): `workspace: {name, remote, default_repo}` and
`repos: [{name, kind: app|library|fork, path, remote, default_branch, commands?}]`. Ship order: libraries in
manifest order, then apps, then the workspace.

## `ledger.py` (shipped with every skill that needs it)

```
ledger.py where                     shape, ledger root, github repo, children, config in force (--json)
ledger.py number [--dry-run] [--no-fetch]      next feature number (hook: number)
ledger.py sync [--fetch-only]       fetch + tags, fast-forward the default branch where safe (hook: sync)
ledger.py status                    branch, ahead/behind, dirty — every repo (hook: status)
ledger.py gate N                    may feature N ship? (hook: gate)
ledger.py archive [--keep 20]       move old, finished changes/ into changes/000-ARCHIVED/<range>/
ledger.py bump [repo]               next patch version in the version file, past both local and origin's
ledger.py cmd <name> [repo]         print the configured command (test, build, run, lint, hook …) or nothing
```

It runs like `board.py`: `uv run <this skill's folder>/scripts/ledger.py …` (Python 3.10+, pyyaml declared
inline, so no install step). Git and `gh` are the only other tools.

## Skill rules

- No project facts in a skill: no repo names, paths like `repo/app/x`, feature-number history or dated
  rulings. A rule that matters to one project lives in its `sdlc.yaml` (e.g. `reserved_note`) or its
  `{%rules%}` file.
- Each skill reads `ledger.py where --json` first, and says what differs per shape in one short "In a
  workspace" paragraph rather than branching every step.
- Before a step a hook can take over, the skill runs `ledger.py cmd <hook>`; if it prints a command, run that
  instead of the built-in step.
- Missing tools (no `gh`, no remote, no board) never block: say so and continue, as today.

## Moving deck-factory over

deck-factory's `sdlc.yaml` names its hooks (`Scripts/feature-number`, `Scripts/ship-gate`, `Scripts/ship`,
`Scripts/feature-bump`, `make sync`, `make status`), its reserved 900 and its project board, so its behaviour
is unchanged. It keeps `fleet`, `graduate` and `promote` in its own `.claude/skills/`.
