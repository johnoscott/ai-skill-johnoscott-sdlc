# Google Antigravity (agy) and the SDLC pack

The pack runs in Google Antigravity's CLI, `agy`, as a plugin. It has the same skills, the same commands and the same
feature ledger as in Claude Code: `/sdlc:feature`, `/sdlc:plan`, `/sdlc:ship` and the rest. This page covers how to
install it, how to run agy, how to use agy and Claude Code in the same project, and how the two agents compare.

Everything here was checked with **agy 1.5.28** on 2026-12-11 (see "How this was checked" below).

## Install

```bash
uv run sdlc install -v antigravity-plugin --scope user                                       # the skills, once
uv run sdlc install -v antigravity --scope project --project-dir ~/Developer/my-repo --hook --no-skills   # history, per project
```

- **What it does.** It copies the plugin to `~/.gemini/config/plugins/sdlc/` and switches it on in
  `~/.gemini/config/config.json` (`"plugins": {"sdlc": {"enabled": true}}`). No other plugin or setting is changed.
  The next agy session loads it.
- **What it contains.** `plugin.json`, the 14 skills under `skills/` and the pack's rules for agy in
  `rules/AGENTS.md` (always on). It carries **no hook**.
- **Check it.** `agy plugin list` shows `sdlc`, enabled, with 14 skills. `agy plugin validate --strict
  ~/.gemini/config/plugins/sdlc` passes. `uv run sdlc doctor` reports it, and warns if it has been switched off.
- **The history hook goes into each project, not the plugin.** A plugin's hook would run in every agy session on
  the machine, so the agy plugin refuses `--hook`. The second command above adds only the hook to one repo:
  `.agents/hooks.json` (a named hook, `sdlc-history`, merged beside any hooks already there) and
  `.agents/hooks/sdlc/log_history.py`. It installs no skills, so nothing clashes with the plugin. agy runs it at
  the end of each turn in that project only. Remove it with
  `uv run sdlc uninstall -v antigravity --scope project --project-dir <repo>`.
- **Take it out:** `uv run sdlc uninstall -v antigravity-plugin --scope user`. This removes the plugin's files and its
  entry in `config.json`. `agy plugin disable sdlc` only switches it off.
- **User scope only.** agy loads plugins only from `~/.gemini/config/plugins/`, so `--scope project` is refused.

### Why a plugin and not the plain install

The plain `antigravity` target installs the skills into `.agents/skills/` with bare names: `/feature`, `/plan`.
agy has its own `/plan`, which opens **Planning Mode**, and that wins: in a check, `/plan` opened Planning Mode
and never reached the pack's skill. Plugin skills are namespaced, so `/sdlc:plan` always reaches the pack.
`sdlc install` and `sdlc doctor` warn about this when they find a plain install that has a `plan` skill.

## Run agy

Start agy **in the project folder**, with the terminal sandbox off and permissions auto-approved:

```bash
cd ~/Developer/my-repo
agy --dangerously-skip-permissions --settings '{"enableTerminalSandbox":false}'
```

- agy loads `AGENTS.md`, `GEMINI.md` and `.agents/` from the folder it starts in. A session started elsewhere,
  in your home folder for example, doesn't see the project.
- The skills run `git`, `gh`, `uv` and network commands that the terminal sandbox blocks.
- The first time agy opens a folder, it asks whether to trust it. To skip that question for a single session, add
  `"trustedWorkspaces":["<folder>"]` to the `--settings` object. This applies to that session only and is not
  saved.
- One prompt, no conversation: `agy -p "/sdlc:plan explain" --dangerously-skip-permissions --settings '…'`.

The plugin's rules (`rules/AGENTS.md`) tell agy the same things:

- use the `/sdlc:` names;
- work from the project folder;
- ask you to run logins in your own terminal;
- check a push with `git ls-remote` before reporting it.

## Claude Code and agy in one project

Both agents can work in the same repo, and both write to the same feature ledger. The setup:

```bash
uv run sdlc install -v claude-plugin --scope user                     # the skills, for Claude Code
uv run sdlc install -v antigravity-plugin --scope user                # the skills, for agy
uv run sdlc install -v claude --scope project --project-dir . --hook --no-skills       # Claude's history hook, this repo
uv run sdlc install -v antigravity --scope project --project-dir . --hook --no-skills  # agy's history hook, this repo
```

- **The same commands in both:** `/sdlc:feature`, `/sdlc:plan`, `/sdlc:ship` and the rest.
- **The skills are installed for your user account; the hooks for this project only.** The project gets
  `.claude/settings.json` and `.agents/hooks.json` with their hook scripts, and no skills.
- **Separate configuration.** In a check, agy ignored `.claude/skills/` and `CLAUDE.md`, and loaded only
  `.agents/skills/` and `AGENTS.md`. Claude Code reads `.claude/` and `CLAUDE.md`. Neither agent loads the other's
  install.
- **One ledger.** Both read the same `sdlc.yaml` and `changes/`. Each agent's Stop hook writes its own entry to the
  same `NNN.01-HISTORY.md`, newest first. Repeated turns are skipped for each agent and conversation separately,
  so one agent never hides the other's entries.
- **Project instructions belong in both rules files.** Claude Code reads `CLAUDE.md` and agy reads `AGENTS.md`.
  Keep the rules in `AGENTS.md` and have `CLAUDE.md` import them with a line holding `@AGENTS.md`, so they are
  written once.
- **Codex as well?** The pack installs Codex into `.codex/skills/` (`~/.codex/skills/` for every project), which
  Codex reads and agy doesn't. agy never sees Codex's copy, with its `$plan` commands. Both agents also read
  `.agents/skills/`, so keep the pack out of there. A Codex install made there before feature 032 is moved by
  running `sdlc install -v codex` again, and `sdlc doctor` warns about one that hasn't been moved.

## How agy compares with Claude Code

### The same

| | Claude Code and agy |
|---|---|
| The skills | The same 14, built from the same source |
| Commands | `/sdlc:<skill>` in both |
| The ledger | `changes/NNN-*/`, `sdlc.yaml`, `BACKLOG.md`, the board and the artefacts are the same files |
| The feature history | A Stop hook that runs the same `log_history.py` and writes the same entries |
| The scripts the skills run | The same: `ledger.py`, `artefacts.py`, `board.py` and the rest |
| How it's installed | The skills as a plugin at user scope, checked by the agent's own validator; the history hook per project |

### Different

| | Claude Code | agy |
|---|---|---|
| Where the plugin lives | `~/.claude/skills/sdlc/`, loaded as `sdlc@skills-dir` | `~/.gemini/config/plugins/sdlc/`, switched on in `~/.gemini/config/config.json` |
| A built-in that takes a skill's name | `/ship`, `/run` | `/plan` (Planning Mode) |
| Project instructions | `CLAUDE.md` | `AGENTS.md` (and `GEMINI.md`) |
| The pack's own rules | None by default (`--own-artefacts` adds one) | `rules/AGENTS.md` inside the plugin, always on |
| The project's hook | In `.claude/settings.json` | In `.agents/hooks.json`, a named hook (`sdlc-history`), run from `.agents/` |
| What the hook receives | `session_id`, `cwd`, `transcript_path` | `conversationId`, `cwd`, `workspacePaths`, `lastUserInput`, `transcriptPath`, `executionNum` (always 0) |
| The transcript | JSONL of messages | JSONL of steps (`USER_INPUT`, `PLANNER_RESPONSE`) under `~/.gemini/antigravity-cli/brain/<conversation>/` |
| Telling one turn from the next | The response's message id | The final response's `step_index` |
| Skills only you can start | `disable-model-invocation` keeps a skill manual | No such flag: agy may pick a skill up from its description |
| How much of a skill is read | All of it | The first 24,000 bytes. The artefacts skill is longer, so its agy build is split into `parts/2.md`… which it reads when needed |
| Commands only you can run | Type `! gh auth login` in the prompt | Run them in your own terminal |
| A server left running | Bash with `run_in_background` | A command it doesn't wait for |
| Permissions | Permission modes, or `--dangerously-skip-permissions` | `--dangerously-skip-permissions`, plus the terminal sandbox off |
| Trusting a folder | A trust prompt once per folder | "Trust this folder?"; `trustedWorkspaces` in `--settings` skips it for one session |
| Checking the plugin | `claude plugin validate` | `agy plugin validate --strict` |

## How this was checked

These checks used agy 1.5.28 on macOS. A throwaway plugin was installed into this Mac's agy and removed afterwards.
The trial record has the commands and results.

| Check | Result |
|---|---|
| `/sdlc:plan` in agy | Reached the pack's plan skill |
| `/plan` in agy | Opened agy's Planning Mode |
| A plugin skill with a name agy doesn't use (`/hello`) | Reachable by its bare name too |
| A plugin's `hooks.json` | Fires `Stop` and `SessionStart` with JSON on stdin; runs in the plugin folder; `$PLUGIN_ROOT` and `$PLUGIN_DATA` are set |
| A workspace `.agents/hooks.json` (checked by the deck-factory clone A session) | Fires `SessionStart`, `PreInvocation` and `Stop` |
| The pack's hook installed in one project only (`--hook --no-skills`), the plugin without a hook | An agy turn there wrote its history entry |
| `executionNum` across two turns of one conversation, in one process and resumed | 0 every time |
| A plugin copied into place and switched on in `config.json` | Listed by `agy plugin list`, enabled, with its skills; its rule applied |
| agy with both `.claude/` and `.agents/` in a project | Loaded only `.agents/skills/` and `AGENTS.md` |
| The pack's plugin, `agy plugin validate --strict` | Passes (14 skills, 1 rule, 1 hook) |
| A scratch repo on a feature branch: `/sdlc:plan explain` in agy, a second agy turn, then `/sdlc:plan explain` in Claude Code | Three history entries, one per turn, in one `001.01-HISTORY.md` |

## Known gaps

- **The namespace only applies to slash commands.** When agy picks a skill by itself, it knows the plugin's
  skills by their bare names (`plan`, `feature` and so on). If the project's `.agents/skills/`, or
  `~/.agents/skills/`, holds other copies of these skills (a Codex install, or old copies), agy sees each one
  twice. Keep a single copy for agy: the plugin. A Codex install in `.agents/skills/` can't be hidden from agy,
  and `sdlc doctor` warns about it.

- A project can't have its own agy plugin: the skills are per user, and only the hook is per project.
- The plain `antigravity` target's user-scope paths (`~/.gemini/config/skills`, `~/.gemini/config/hooks.json`)
  come from agy's docs and were not checked live. The plugin's paths were.
