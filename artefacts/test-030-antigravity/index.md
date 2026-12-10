# Trial 030: the pack in Google Antigravity (agy)

Feature 030 (issue #50) makes agy a first-class target: an `antigravity-plugin` build, the history hook under
agy, and Claude Code and agy working in one project. Run on 2026-12-10 and 2026-12-11 on this Mac, with
**agy 1.5.28** and Claude Code. agy always ran with the terminal sandbox off and permissions auto-approved:
`agy --dangerously-skip-permissions --settings '{"enableTerminalSandbox":false}'`.

## 1. Probes: how agy loads a plugin

Throwaway plugins (`sdlcprobe`, `sdlcprobe2`) were installed into agy and removed. The agy config file was
backed up first and checked to be byte-for-byte the same afterwards.

| Probe | Result |
|---|---|
| `agy plugin validate --strict --json` on a plugin with `plugin.json`, `skills/`, `rules/AGENTS.md`, `hooks.json` | Passes; a note asks for a logo |
| `agy plugin install <dir>` | Copies it to `~/.gemini/config/plugins/<name>/` |
| A plugin copied there by hand and switched on in `~/.gemini/config/config.json` | `agy plugin list` shows it enabled with its skills; its rule applied |
| `agy -p "/sdlcprobe:plan"` | The plugin's `plan` skill ran |
| `agy -p "/plan"` | agy's own Planning Mode ("I'm ready to plan…"); the plugin's skill was not reached |
| `agy -p "/hello"` (a name agy doesn't use) | The plugin's skill ran |
| The plugin's `hooks.json`: `Stop` and `SessionStart` | Both fired, with JSON on stdin |
| The hook's environment | Working folder is the plugin folder; `PLUGIN_ROOT` and `PLUGIN_DATA` are set; the validator warns that older agy versions don't set `PLUGIN_ROOT`, so the pack uses `./hooks/…` |
| `Stop`'s stdin | `conversationId`, `cwd`, `workspacePaths`, `lastUserInput`, `executionNum`, `fullyIdle`, `terminationReason`, `transcriptPath` |
| The transcript | JSONL at `~/.gemini/antigravity-cli/brain/<conversation>/.system_generated/logs/transcript_full.jsonl`; steps `USER_INPUT` (prompt in `<USER_REQUEST>`) and `PLANNER_RESPONSE` |
| `executionNum`, two turns in one process (`--input-format stream-json`) | 0 and 0. The clone A session also saw 0 and 0 across a resume (`agy -c`) |
| A project with `.claude/skills/zzclaude`, `.agents/skills/zzagents`, `CLAUDE.md` and `AGENTS.md` | agy ran `/zzagents`, said `/zzclaude` "is not a recognized slash command", and saw only `AGENTS.md`'s secret word |
| A skill body over 24,000 bytes (the artefacts skill, 69 KB) | The validator warns that only the first 24,000 bytes are loaded |

Another session on this Mac, the deck-factory clone A session, checked a workspace `.agents/hooks.json` separately.
It fires `SessionStart`, `PreInvocation` and `Stop`.

## 2. The pack's plugin

`uv run sdlc install -v antigravity-plugin --scope user`, then:

| Check | Result |
|---|---|
| `agy plugin list --json` | `sdlc`, enabled, 14 skills, version 0.1.0 |
| `agy plugin validate --strict ~/.gemini/config/plugins/sdlc` | Validation passed (14 skills, 1 rule, 1 hook) |
| `~/.gemini/config/config.json` | Only `"sdlc": {"enabled": true}` added; the other 8 plugins untouched |
| The artefacts skill's agy build | `SKILL.md` 17 KB with a list of `parts/2.md`…`parts/4.md` (16–19 KB each); joined, they are exactly the full skill |

## 3. A scratch repo on a feature branch, agy then Claude Code

The repo had `changes/001-DEMO-WIDGET/001.00-PROMPT.md` and was on the branch `feature/001-DEMO-WIDGET`.

| Step | Result |
|---|---|
| `agy -p "/sdlc:plan explain"`, plugin without the hook | The pack's plan skill ran in explain mode: an approach, the files and `## Acceptance items`, with nothing written. No history entry, because the hook was off (user-scope default) |
| Re-installed with `--hook`, `agy -p "/sdlc:plan explain"` again | The same answer, and an entry in `001.01-HISTORY.md` with the prompt `/sdlc:plan explain` |
| `agy -c -p "Reply with exactly: second agy turn ok"` | A second entry, separate from the first: turns are told apart by their transcript step, not by `executionNum` |
| `claude -p "/sdlc:plan explain"` with the pack's hook for Claude | Claude's plan skill (explain) answered, and a third entry went into the same file |
| `git log` | One wip commit per turn, holding only the ledger |

Claude Code wrote its slash command to the transcript wrapped in `<command-name>` tags. The hook skipped that
text, so the third entry said "(no prompt captured)". The hook now reads the command and its arguments, and has a
test for it.

Afterwards the plugin was re-installed **without** the hook. At user scope the hook runs in every project opened
in agy, and other agy sessions on this Mac were working in deck-factory. Turning it on is the owner's choice
(`--hook`).

## 4. The test suite

| Run | Result |
|---|---|
| `tests/test_antigravity.py` (14 tests): layout, the split losing nothing, `config.json` merged and taken back, project scope refused, the `/plan` warning, plain + plugin, Codex vs agy, both plugins side by side with no conflicts, doctor, `agy plugin validate --strict` | pass |
| `tests/test_hook.py`: agy's two-turn transcript, agy's prompt from its transcript, Claude and agy writing one history, Claude's slash command as the prompt | pass |
| Full suite (`uv run pytest -q`), ruff | 318 passed; clean (after section 6) |

## What it led to

- The `antigravity-plugin` target, the agy rules, the split of long skills, and the `{%term%}` tag. No agy build
  tells the user to type `! command`.
- The [agy support page](../antigravity-support/), with how agy compares with Claude Code.
- Still to do: the deck-factory clone G session tries the plugin in its clone. That covers deck-factory feature
  854's item 3.

## 5. Re-run in a deck-factory clone (clone G session, 2026-12-11)

The deck-factory clone G session ran this with agy 1.5.28, started in the clone, using `-p`. Its record is
deck-factory `changes/854-i776-ANTIGRAVITY-WORKFLOW-SUPPORT/854.05-SDLC-PLUGIN-CHECK.md`.

| Check | Result |
|---|---|
| `agy plugin list` | sdlc 0.1.0, enabled, 14 skills, 1 rule |
| `/sdlc:plan` | Loaded the plugin's plan skill. A bare `/plan` opened Planning Mode |
| `/sdlc:artefacts status` (the session's hand-made links removed first) | Loaded `SKILL.md`, then `parts/2.md` for section 4, and ran the plugin's `artefacts.py status`: exit 0 |
| `/sdlc:board status` | Ran the plugin's `board.py status`: exit 0, showed the clone's in-progress milestones |
| Files changed in the workspace | None |
| Finding | When agy picks a skill by itself, it sees the plugin's skills by their bare names (`plan`, `feature` and so on); the `sdlc:` namespace only exists for slash commands. In a project whose `.agents/skills/` holds other copies of these skills (deck-factory's old Codex copies), agy sees each one twice |
| Still open | deck-factory removing its 12 duplicated copies, which Codex also reads: the owner decides |

## 6. No machine-wide hook (the owner, 2026-12-11)

The owner: "dont use the hook if its system wide (thats dumb) ; look again for a per-project scoped way". So the
agy plugin carries no hook any more, and `sdlc install … --hook --no-skills` installs only the history hook, into
one project.

| Check | Result |
|---|---|
| `sdlc install -v antigravity --scope project --project-dir <scratch repo> --hook --no-skills` | Only `.agents/hooks.json` (`sdlc-history`) and `.agents/hooks/sdlc/log_history.py`; no skills |
| The plugin re-installed without its hook; `agy -p "Reply with exactly: project hook turn"` in that repo | A fourth entry in `001.01-HISTORY.md`, written by the project's hook |
| `sdlc install -v antigravity-plugin --scope user --hook` | Refused, pointing to the per-project command |
| `agy plugin validate --strict` on the plugin | Passes (14 skills, 1 rule, no hook) |
| The same for Claude Code: `-v claude --scope project --hook --no-skills` | Only `.claude/settings.json` and the hook script |

The deck-factory clone G session re-checked after removing deck-factory's 12 duplicated copies (its commit
5f9a5aac). agy listed every skill once ("No skill name appears more than once"). The pack's skills load only from
the plugin.
