---
name: feature
description: Start a tracked feature — claim the next feature number, open its changes/ folder and branch (in every repo it touches, in a workspace), link or create a GitHub issue and put it on the project board. Use when the user invokes {%cmd feature%} with a new feature name or an issue reference.
display_name: Start Feature
short_description: Create and track a new feature branch
default_prompt: Use {%cmd feature%} to start a tracked feature.
manual: true
scripts: [ledger.py]
---

Start a new feature. Usage: `{%cmd feature%} FEATURE-NAME [description]`, or `{%cmd feature%}` alone (ask for the
name). Say `no issue` to skip the GitHub issue. `#12`, `issue 12` or `i12` links an existing issue. In a workspace,
name the repos it touches with `--repos <name>,<name>` (or say so in the description).

**The script.** `LEDGER` stands for `uv run <this skill's folder>/scripts/ledger.py`. Run it from anywhere in the
repo or workspace, and add `--json` to read its results.

**Hooks.** A project can hand a step to its own tooling. Before a step marked *(hook: X)*, run
`LEDGER cmd X --n NNN [--repo R]`. If it prints a command, run that from the ledger root instead of the built-in
step, and read its report the same way. If it prints nothing, do the built-in step.

**Steps to execute:**

1. **Where am I.** Run `LEDGER where --json`. It gives:
   - the shape (`repo` or `workspace`) and the ledger root;
   - the GitHub repo and project board;
   - the `version` settings;
   - the hooks;
   - in a workspace, the children.

   Run every step below from the ledger root. Get the feature name from the arguments, or ask.

2. **The slug.**
   - **An argument already shaped `NNN-NAME` or `257a-NAME`** (matches `^\d+[a-z]*-`; a loop step passes this):
     use it verbatim. It gets **no issue**: it is a step of a feature that is already tracked.
   - **Otherwise**, claim a number (step 3). The slug is `NNN-FEATURE-NAME`, or `NNN-iM-FEATURE-NAME` when an
     issue `M` is linked. Use upper case and hyphens.
   - **Never brackets** in a slug: `[` is not valid in a git branch name.
   - Every tool reads only the leading number, so `iM` rides along unnoticed.

3. **The number** *(hook: number)*. Run `{%cmd sync%}` first, so local and remote are current. Then run
   `LEDGER number --dry-run`. Don't work the number out by hand. A number is taken if it appears in any of:
   - `changes/` (archived ones included);
   - a `feature/*` branch on the ledger's remote;
   - in a workspace, a `feature/*` branch on any child's remote.

   **Reserved numbers.** If the project holds numbers back (`numbers.reserved_from`), the script skips them. When
   the numbers below run out, it stops and gives `reserved_note`: ask the owner what comes next.

   **Unreachable remotes.** If any remote is reported unreachable, tell the user the number is **unverified** and
   may clash. An unreachable remote looks exactly like an empty one.

4. **The issue.** Skip this step if the user said `no issue`, or the slug was pre-formed. Use the GitHub repo
   from step 1; in a workspace that is the workspace's repo, with one issue per feature however many repos it
   touches.
   - **An existing issue** (`#M`): check it with `gh issue view M`, and use its title. If `BACKLOG.md` lists `#M`
     (a {%cmd backlog%} item becoming a feature), remove that bullet.
   - **Otherwise, create one.** Make the title readable and add the number:
     `RE-ENABLE-AUTO-SUSPEND` → `Re-Enable Auto-Suspend (NNN)`.
     ```bash
     gh issue create --repo <owner/name> --title "<Title> (NNN)" --body "<one-paragraph summary. Tracked in changes/<slug>/.>"
     ```
     Take `M` from the URL it prints.
   - **When `gh` fails** (missing, signed out, no remote, issues off): say so, and carry on with the slug that
     has no issue.
   - **Project board.** When `github.project` is set, put the issue on it as **In Progress**. Look every ID up at
     run time:
     ```bash
     gh project item-add <number> --owner <owner> --url <issue-url> --format json    # idempotent; gives the item id
     gh project view <number> --owner <owner> --format json                         # .id → project id
     gh project field-list <number> --owner <owner> --format json --limit 200       # Status field and its option ids
     gh project item-edit --id <item> --project-id <project> --field-id <status> --single-select-option-id <in-progress>
     ```
     Match the option by name, ignoring case, spaces and hyphens. With no board configured, say so. If the token
     lacks the `project` scope, ask the user to run {%if claude%}`! gh auth refresh -s project`{%else%}`gh auth refresh -s project`{%endif%},
     and carry on.

5. **The ledger folder.**
   - Create `changes/<slug>/` with `NNN.00-PROMPT.md`.
   - Its content is the user's description, or a short stub they are asked to fill in.
   - With an issue, add a line near the top: `GitHub issue: #M — <url>`.
   - The Stop hook writes `NNN.01-HISTORY.md`. {%cmd plan%} writes `NNN.02-*.md` onwards.

   **In a workspace:** put a `repos:` line directly under the title, e.g. `repos: <child path>, <child path>`.
   - Use the child paths from `LEDGER where`.
   - Take the list from `--repos`, the description, or by asking.
   - It is a starting point, not a contract. The ship gate decides what is touched from which repos actually
     carry the branch with commits on it.

6. **Branch, and claim the number by pushing it now.**
   ```bash
   git checkout -b feature/<slug>
   git add changes/<slug>
   git commit -m "chore(<slug>): claim feature number"
   git push -u origin feature/<slug>
   ```
   - The push is not optional. Until it is pushed, other clones can't see the branch, and that is how two
     features end up with one number.
   - If the push is rejected because the branch already exists, someone took the number meanwhile. Run step 3
     again, rename with `git branch -m` and `git mv`, and push. A linked issue is unaffected.

   **In a workspace:** also open the same branch, by the same name, in each child you know you will edit, and
   push it:
   ```bash
   git -C <child path> checkout -b feature/<slug> && git -C <child path> push -u origin feature/<slug>
   ```
   A child branch can also be opened later, the first time that repo is touched. The workspace branch is the
   one that must exist from the start: {%cmd ship%} refuses without it.

7. **Version** *(hook: version_claim)*. Only when `version` is set and `version.claim_at_start` is true. For the
   repo, or each versioned child on the `repos:` line:
   - run `LEDGER bump [repo]`, then commit `chore(NNN): bump to X.Y.Z` and push;
   - the bump goes past both the local version and the default branch's on origin, so two branches don't write
     the same version;
   - it is idempotent: a version already ahead of origin is left alone.

   Claiming at the start keeps a CI version check green for the feature's whole life. An abandoned feature then
   spends a version, which is fine: a gap costs nothing, a duplicate costs a bad merge.

   Without `claim_at_start`, {%cmd ship%} bumps instead.

8. **Report.** Include:
   - the branch, and that it is pushed (so the number is claimed);
   - any number warning;
   - the prompt file;
   - in a workspace, the `repos:` line and the child branches opened;
   - the issue (`#M`, the URL and its board status), or "no issue";
   - any version claimed.

   Then remind the user:
   - {%cmd plan%} writes the implementation plan, with an `## Acceptance items` section;
   - every turn is logged to `changes/<slug>/NNN.01-HISTORY.md`;
   - {%cmd ship%} gates on the acceptance items, closes the issue (`Closes #M`) and merges.

**Not done here, on purpose.**
- Loop steps (pre-formed slugs) get no issue: they would flood the board with items nobody triages.
- The project board is never created here. It is set up once, and this skill only reads `github.project`.
- In a workspace, a child repo never gets an issue of its own: a feature is one piece of work wherever its code
  lives.
