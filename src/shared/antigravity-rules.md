# The SDLC skill pack in {%vendor%}

These rules come with the `sdlc` plugin (the SDLC skill pack). They apply in every project.

- **Its skills are namespaced:** {%cmd feature%}, {%cmd plan%}, {%cmd ship%}, {%cmd sync%} and the rest.
  Always use that form. A bare `/plan` is {%vendor%}'s own Planning Mode, not the pack's plan skill.
- **Work from the project folder.** {%vendor%} loads `AGENTS.md`, `GEMINI.md` and `.agents/` from the folder it
  starts in. When the session isn't inside the project's git repo, say so and ask the user to start agy there.
- **Run with the terminal sandbox off and permissions auto-approved:**
  `agy --dangerously-skip-permissions --settings '{"enableTerminalSandbox":false}'`. The skills run `git`, `gh`,
  `uv` and network commands that the sandbox blocks. If a command is refused, tell the user; don't work around it.
- **Commands only the user can run** (a login, a token refresh): ask them to run it in their own terminal, and
  wait.
- **A server that keeps running** (a preview): start it without waiting for it to finish, read its first lines
  for the address, and stop it when the user is done.
- **Check a push before reporting it:** `git ls-remote origin <branch>` must show the commit `git rev-parse HEAD`
  gives. A push that wasn't checked is reported as unchecked.
- **The feature history writes itself** where the project has the pack's history hook (`.agents/hooks.json`):
  on a `feature/NNN-*` branch it adds each turn to `changes/NNN-*/NNN.01-HISTORY.md`. Don't write those
  entries by hand.
