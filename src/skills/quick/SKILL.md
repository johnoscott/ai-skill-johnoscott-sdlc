---
name: quick
description: The small-change loop — make a small fix on the open rolling FIXES feature, run only the affected tests, push so CI runs while the owner looks; no issue or acceptance list per change. Use when the user invokes {%cmd quick%} or asks for a small fix.
display_name: Quick Change
short_description: A small change in minutes on a rolling fixes branch
default_prompt: Use {%cmd quick%} to make a small change on the rolling fixes branch.
manual: true
scripts: [ledger.py]
---

The small-change loop. Usage: `{%cmd quick%} <what to change>`, or `{%cmd quick%} open` to start a new rolling
FIXES feature.

**Only for a small change.** That means:
- one repo;
- no change to a stored format;
- no new dependency;
- in a workspace, no library;
- roughly under 100 lines.

Anything larger is a {%cmd feature%}. The point is speed: you do the work yourself, and the whole loop takes
minutes.

**The script.** `LEDGER` stands for `uv run <this skill's folder>/scripts/ledger.py`. Run it from anywhere in the
repo or workspace, and add `--json` to read its results.

**Steps to execute:**

1. **Where am I.** Run `LEDGER where --json` and `LEDGER status`.

2. **Find the rolling FIXES feature.** It is the newest `changes/NNN-*FIXES/` folder whose `feature/NNN-*FIXES`
   branch still exists, locally or on origin.
   - Only one is open at a time.
   - If there is none, or the owner said `open`, start one with `{%cmd feature%} FIXES`. Its prompt says "rolling
     feature for small fixes", and it gets one issue for the whole batch.
   - Then open a **draft** PR for it at once (`gh pr create --draft`). CI usually runs on pull requests, not on
     pushes to a branch. Without the PR, a quick push runs no CI.
   - In a workspace, open the branch in the child the fix belongs to, and the draft PR there.

3. **Work on it directly.** Check out the FIXES branch in the repo the change belongs to.
   - If that checkout is on another feature's unshipped branch, don't touch it: use a separate `git worktree`.
     Never edit someone else's working tree.
   - Make the change yourself. No subagent.

4. **Verify the small way.**
   - For anything visible, run the repo's run command (`LEDGER cmd run [--repo R]`).
   - Run only the affected tests: `LEDGER cmd test [--repo R]`, narrowed to the suite or file the change touches.
   - Don't run the full gates here. CI is the independent full run.

5. **Commit and push.** Commit `fix(NNN): <what>` (or `feat(NNN): …`) with the usual trailers, then `git push`.
   CI starts **alongside** step 6; never wait for it before step 6.

6. **The owner looks** at the running build, if the change is visible. Say in one line what to look at.
   - Record nothing in an acceptance list.
   - A change that needs a recorded verdict belongs in a {%cmd feature%}.

7. **Shipping belongs to the batch, not the change.** When the owner says ship, {%cmd ship%} ships the FIXES
   feature once.
   - The CHANGELOG entry gets one line per fix, taken from the commit subjects.
   - A red CI run on the batch is fixed on the batch before the ship, never bypassed.

**What this skips, and why that's safe.** Each change skips its own issue, its own acceptance list (the owner saw
it live), a second gate run (CI is the second run) and a separate worktree (the change is small enough to read in
a diff). The FIXES feature is still a feature. It has a number, a branch, a history, and it ships through
{%cmd ship%} with every gate. Only the ceremony for each change is gone.
