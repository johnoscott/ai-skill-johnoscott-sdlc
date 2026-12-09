# Install the SDLC pack for Claude Code

To install the pack on another machine, paste the prompt below into Claude Code there. It installs the
**plugin** build, so every command carries the `sdlc:` prefix (`/sdlc:feature`, `/sdlc:ship`, `/sdlc:board`, …)
and can't clash with Claude Code's own commands.

## The prompt

```
Install the SDLC skill pack for Claude Code on this machine.

1. Make sure git, uv and gh are installed (Homebrew on macOS: `brew install git uv gh`). If one is missing, ask before installing it.
2. Clone https://github.com/johnoscott/ai-skill-johnoscott-sdlc into ~/Developer/ai-skill-johnoscott-sdlc. If it's already there, run `git pull --ff-only` instead.
3. In that folder, run `uv sync --extra dev`.
4. Preview the install with `uv run sdlc install -v claude-plugin --scope user -n`. Then run it without `-n`. It installs to ~/.claude/skills/sdlc/. Don't add --hook.
5. Run `uv run sdlc status` and `claude plugin validate dist/claude-plugin`, and show me both outputs.
6. Tell me to restart Claude Code (or run /reload-plugins). After that, /sdlc:board, /sdlc:feature and /sdlc:ship should be listed.
7. Check whether `gh auth status` is signed in. If it isn't, tell me to run `! gh auth login`. Feature issues and backlog items need it.

Don't install the plain `-v claude` build as well: every skill would show up twice.
```

## Notes

- **No sign-in for the clone.** The repo is public.
- **Publishing artefacts** to a site you already have: don't run its setup again on the new machine. Copy the
  site's block from `~/.config/sdlc/artefacts.yaml` on your first machine into the same file on the new one (it
  holds no secrets), then run `wrangler login` there. With Cloudflare Access sign-in (`setup sso`), that's all.
  Without it, copy the signing key from your keychain as well: running `setup access` on a machine without the key
  makes a new one and ends every link already given out. The artefacts skill's setup section has the commands.
  A brand-new site is the skill's onboarding: `/sdlc:artefacts setup`.
- **Updating.** Run `git pull` in the clone, then step 4 again. A re-install updates the files you haven't
  edited and leaves the ones you have edited alone (`--force` overwrites them).
- **Removing.** `uv run sdlc uninstall -v claude-plugin --scope user`.
