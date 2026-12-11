# Test 032: install records, and Codex out of agy's sight

Feature 032 (issue #54). Two problems, one cause: Codex and agy both read `.agents/skills/`.

- A hook-only install (`--hook --no-skills`) left its record, `.sdlc-manifest.json`, in `.agents/skills/`. That
  folder held no skills. It tripped deck-factory's `make doctor`, and it made Codex installs there refuse ("already
  holds the antigravity build").
- After deck-factory took its copied pack skills out of `.agents/skills/` (agy showed them twice), Codex lost them,
  and a user-scope Codex install (`~/.agents/skills/`) brought the duplicates back in agy. The deck-factory clone G
  session asked, with the owner's approval, for a Codex install agy can't see.

Run on 2026-12-11 on this Mac, with Codex 0.160.1 and agy 1.5.28.

## 1. Which folders each agent reads

| Check | Result |
|---|---|
| A probe skill in `~/.codex/skills/`, `codex exec` | Listed |
| The same, agy | Not listed |
| A probe skill in a project's `.codex/skills/`, `codex exec` there | Listed |
| The same, agy there | "None." |

## 2. The change

- Codex installs into `.codex/skills/` at both scopes. A re-install moves an install found in `.agents/skills/`,
  keeping locally edited files.
- A hook-only install keeps its record beside the hook script (`.agents/hooks/sdlc/.sdlc-manifest.json`) and makes
  no skills folder. A re-install moves an old record and removes `.agents/skills/` if that leaves it empty.
- `status`, `doctor` and `uninstall` find a record in any of these places. `doctor` points a Codex install still
  in `.agents/skills/` at the re-install.

## 3. A scratch repo

The agy history hook (hook only) and Codex were installed for the project, each with its own `sdlc install`
command.

| Check | Result |
|---|---|
| `.agents/` | `hooks.json` and `hooks/sdlc/` (the script and its record) only; no `skills/` |
| `.codex/skills/` | The 14 pack skills |
| `codex exec`, "list every skill" | 11 of the 14. `feature`, `quick` and `ship` are manual-only (`allow_implicit_invocation: false`), so Codex keeps them out of the model's list; typed as `$feature` and so on, they still run |
| agy, "list every skill; any twice?" | Each pack skill twice: once from the plugin, once from `~/.agents/skills/`. A Codex user-scope install had been made there at 12:01 from the branch before this change. Re-running the Codex install moves it to `~/.codex/skills/` |

## 4. Tests

| Run | Result |
|---|---|
| `tests/test_install_records.py` (8): Codex at both scopes; an old Codex install moved with an edit kept; hook-only with no skills folder; an old hook-only record moved and the empty folder removed; Codex beside agy's hook-only install; the agy plugin, Codex and the hook with no conflicts; doctor's pointer | pass |
| Full suite, ruff | 327 passed; clean |

## 5. Clone G (deck-factory), from commit 9b080ae

The deck-factory clone G session installed from a detached worktree of the pack (later removed).

| Check | Result |
|---|---|
| `sdlc install -v codex --scope user` | Moved the pack's skills and record from `~/.agents/skills/` to `~/.codex/skills/`; `~/.agents/skills/` keeps only the user's own three |
| `sdlc install -v antigravity --scope project --hook --no-skills` | The record moved to `.agents/hooks/sdlc/.sdlc-manifest.json`; `.agents/skills/` keeps the workspace's own fleet, graduate and promote. deck-factory committed the move and dropped its `make doctor` skip |
| `codex exec` | Lists the pack's skills and the workspace's own; `$quick` loads `~/.codex/skills/quick/SKILL.md` |
| `agy -p`, every skill | 89 skills, no name twice |
| deck-factory's `make doctor` | Green |
