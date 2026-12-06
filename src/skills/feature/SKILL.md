---
name: feature
description: Start a tracked feature branch, change directory, GitHub issue, and project-board entry. Use when the user invokes {%cmd feature%} with a new feature name or issue reference.
display_name: Start Feature
short_description: Create and track a new feature branch
default_prompt: Use {%cmd feature%} to start a tracked feature.
manual: true
---

Start a new feature. Usage: `{%cmd feature%} FEATURE-NAME` or `{%cmd feature%}` (will prompt for name). Say
`no issue` anywhere in the arguments to skip GitHub-issue linkage; reference an existing issue
with `#12` / `issue 12` / `i12`. Name the repos it touches with `--repos codecks,DeckKit` (or just
say so in the description) — see step 5b.

> **Run this from the WORKSPACE root** (`<workspace root>`). Feature numbers, the
> `changes/` ledger and the GitHub issue all live here now (601 Phase 6). The CODE lives in a
> child repo under `repo/app/*` or `repo/lib/*`; this skill claims the number and opens the
> workspace branch, and the same branch name is then used in each child the feature touches.

**Steps to execute:**

1. Determine the feature name from the arguments provided, or ask the user if none given.

2. **Parse the slug shape.** Two cases:
   - **Pre-formed slug** — if the argument already matches `^\d+[a-z]*-` (e.g. `004-FOO` for a regular feature, or `257a-FOO` for a sub-branched-loop step), use it verbatim as the feature slug. Skip auto-allocation. This is the path `{%cmd loop-next-sub-branch%}` takes when it passes step slugs like `257a-LEFT-SIDEBAR-SPIKE` from `STEPS.md`.
   - **Name only** — if the argument is just `FEATURE-NAME` with no digits prefix, allocate the next number per step 2a below. Construct slug as `NNN-FEATURE-NAME`.

2a. **Allocate the number with `Scripts/feature-number`.** Run `make sync` (`{%cmd sync%}`) first so the
   workspace and every child are current — its report ends with the same scan. Do not hand-roll it:

   ```bash
   Scripts/feature-number --dry-run     # the number PLUS every source it scanned
   NNN=$(Scripts/feature-number)        # just the number, zero-padded to 3 digits
   ```

   What it does, and why it is a script: a number is taken if it appears in **any** of this
   workspace's local `changes/` dirs, `feature/*` branches on the **workspace** remote, or
   `feature/*` branches on **every child remote in `workspace.yaml`** — because the other clones'
   in-flight work lives on branches in the child repos, and a scan that missed those hands out a
   number someone is already using. It also encodes the reserved-900 exception below, and it
   reports an unreachable remote as UNREACHABLE rather than as "no branches" (those look
   identical, and that is exactly how two clones end up sharing a number).

   **⚠️ NUMBER-ALLOCATION EXCEPTION — ACTIVE (user ruling 2026-12-02, replacing 2026-11-17's
   "800"): 900 is the reserved major.** Sharing & Collaboration (#595) was claimed early as 600,
   renumbered to 700 on 2026-10-02 because the owner is not ready for it, to 800 on 2026-11-17
   when the sequence reached 699 ("change the 700 ruling to 800 and continue"), and to **900** on
   2026-12-02 when it reached 799 ("move reserve again to 900"); allocation continues from **800**.
   The maximum is computed **EXCLUDING every number ≥ 900**, then incremented.
   `Scripts/feature-number` does this; if the sub-900 maximum ever reaches 899 it REFUSES and tells
   you to ask the user, because 900 is taken and its successor is their call. Do not renumber an
   existing feature, and do not treat 900 as the max.
   (`--no-exception` computes the plain maximum, for the day the ruling is revoked.)

   If a remote is unreachable (offline), the script says so explicitly — repeat that warning to
   the user: the number is unverified and may clash.

2b. **GitHub issue sync (feature 466)** — skip this step entirely if the user said "no issue", OR
   if this is the **pre-formed-slug path** from step 2 (loop-step slugs like `257a-LEFT-SIDEBAR-SPIKE`
   never get an issue — see "Deliberately not ported" below). **The issue belongs to the WORKSPACE
   repo** (`johnoscott/deck-factory`) — one issue per feature, however many child repos it
   touches; a child PR references it as `johnoscott/deck-factory#M`. Run `gh` from the workspace
   root (or pass `--repo johnoscott/deck-factory` explicitly). Board config lives in
   `.claude/github-project.json` (`{"owner": "johnoscott", "number": 3, "title": "Deck Factory"}`).
   This legacy-named file is shared workflow data. Read it when present; never hardcode the
   owner/number in this skill. Project 3 is a USER-level project, so it accepts items from any
   repo — that is what makes one board work across the whole workspace. If the config file is
   absent, continue creating or linking the issue but skip project-board synchronization and
   report that no board is configured. Resolve every project/field/option ID at runtime; only the
   owner/number are fixed config.
   - If the user referenced an existing issue (`#12`, `issue 12`, `i12`), use that number `M`.
     Verify it exists with `gh issue view M` and use its title in the report. If `BACKLOG.md`
     (workspace root) lists `#M` (a `{%cmd backlog%}` item graduating to a feature), remove that bullet.
   - Otherwise **create** one: humanize the feature name into a natural title (title case, spaces,
     keep sensible compounds like "Re-Enable") and append the change number in parentheses — e.g.
     `RE-ENABLE-AUTO-SUSPEND` → `"Re-Enable Auto-Suspend (466)"`:
     ```bash
     gh issue create --repo johnoscott/deck-factory \
       --title "Re-Enable Auto-Suspend (466)" \
       --body "<one-paragraph summary from the user's description. Repos: repo/app/codecks. Tracked in changes/466-.../ on branch feature/466-iM-FEATURE-NAME in the workspace and in each repo it touches.>"
     ```
     Parse the issue number `M` from the URL that `gh issue create` prints.
   - If `gh` fails (missing, unauthenticated, no remote, issues disabled), tell the user and fall
     back to the no-issue slug (step 3 below) rather than blocking.
   - **Move the issue to "In Progress" on the board.** Resolve IDs at runtime, don't hardcode:
     ```bash
     OWNER=$(python3 -c "import json;print(json.load(open('.claude/github-project.json'))['owner'])")
     NUM=$(python3 -c "import json;print(json.load(open('.claude/github-project.json'))['number'])")
     gh project item-add "$NUM" --owner "$OWNER" --url <issue-url> --format json     # idempotent; returns the item id even if automation already added it
     gh project view "$NUM" --owner "$OWNER" --format json                          # .id → PROJECT_ID
     gh project field-list "$NUM" --owner "$OWNER" --format json --limit 200        # Status field id + its option ids (avoids the 30-result default truncation)
     gh project item-edit --id <ITEM_ID> --project-id <PROJECT_ID> --field-id <STATUS_FIELD_ID> --single-select-option-id <IN_PROGRESS_OPTION_ID>
     ```
     Match the Status option by normalized name (case/hyphen/space-insensitive — our board's live
     option is literally "In Progress"). If the token lacks the `project` scope, tell the user to
     run {%if claude%}`! gh auth refresh -s project`{%else%}`gh auth refresh -s project`{%endif%} and continue without blocking.

3. The resulting feature slug is uppercase, hyphenated. Examples: `004-MY-FEATURE` (regular, no
   issue), `004-i12-MY-FEATURE` (regular, linked to issue #12 — note **no brackets**: `[` is not a
   valid git branch character, so `004-[i12]-...` would be rejected), `257a-LEFT-SIDEBAR-SPIKE`
   (sub-branched loop step, never has an issue segment). The numeric prefix may include an
   alphabetic suffix (e.g. `257a`); treat `257a` as a single token for slug purposes — the
   directory is `changes/257a-LEFT-SIDEBAR-SPIKE/`, files within use `257a.MM-*.md` (where `MM`
   still increments per plan). The `iM` segment, when present, always sits immediately after the
   leading number and before the feature name — every parser in this workspace that keys off the
   leading number (changeRef, acceptance, `archive-changes`, `fleet doctor`'s rogue-branch check,
   `Scripts/feature-number`, `Scripts/ship-gate`) takes only the leading digit run, so the `iM`
   segment rides along unnoticed by design.

4. Create the directory **in the workspace**: `changes/NNN-FEATURE-NAME/` (or
   `changes/NNN-iM-FEATURE-NAME/` when an issue is linked).

5. Write the feature prompt to `changes/<slug>/NNN.00-PROMPT.md`. If the user included a
   description in their `{%cmd feature%}` message, use that as the content. Otherwise write a short stub
   and ask the user to fill it in. When an issue is linked, include a line near the top:
   `GitHub issue: #M — <url>`.

5b. **Record the repos the feature touches — a `repos:` line, immediately under the title.**
   This is new in 601 Phase 6 and it is load-bearing, not documentation:

   ```markdown
   repos: repo/app/codecks, repo/lib/DeckKit
   ```

   - Two things read it. `fleet slot <N> BRANCH=feature/<slug>` (with no `--libs`) consults it to
     decide which **library slot worktrees** to create alongside the app's, so a lane builds
     against its own checkout of the library instead of silently falling back to the pin. And
     `{%cmd ship%}` fans out in the order it implies.
   - Take the list from the user's `--repos` argument, or from the description, or ask. Default
     to `repo/app/codecks` when the feature is plainly app-only. Paths are workspace-relative;
     bare library names (`DeckKit`) are accepted by the tooling but write the full path.
   - It is a starting position, not a contract — if the work turns out to touch a library nobody
     expected, add it to this line (and `Scripts/ship-gate` will pick the repo up anyway, since it
     derives "touched" from which repos actually carry the branch).

6. Create and switch to a git feature branch **in the workspace**, then **push it immediately to
   claim the number**:
   ```bash
   git checkout -b feature/<slug>
   git add changes/<slug>
   git commit -m "chore(<slug>): claim feature number"
   git push -u origin feature/<slug>
   ```

   The push is not optional and must not be deferred to `{%cmd ship%}`. An unpushed branch is invisible
   to the other clones' `{%cmd feature%}` runs, which is exactly how two features end up sharing a
   number. Claim first, work second.

   If the push is rejected because the branch already exists on the remote, another clone took the
   number between the scan and the push: re-run step 2a, rename the branch and directory
   (`git branch -m`, `git mv`), and push again. (The linked issue, if any, is unaffected — it's
   keyed by its own number `M`, not by the feature slug.)

6b. **Open the SAME branch in each child repo the feature touches**, when you already know you
   will be editing code there. Same name, so every tool can correlate them:
   ```bash
   git -C repo/app/codecks checkout -b feature/<slug> && git -C repo/app/codecks push -u origin feature/<slug>
   git -C repo/lib/DeckKit  checkout -b feature/<slug> && git -C repo/lib/DeckKit  push -u origin feature/<slug>
   ```
   A child branch can also be opened later, the first time that repo is touched — `Scripts/ship-gate`
   derives the fan-out from whichever repos actually carry the branch **with at least one commit
   ahead of `origin/main`** (570: an empty branch is reported and skipped, and `fleet release`
   deletes an empty one its lane created). What must exist from the start is the WORKSPACE
   branch: `{%cmd ship%}` refuses without it.

6c. **Claim the version in each APP the feature touches — `Scripts/feature-bump`.** For every
   `repo/app/*` on the `repos:` line, right after its branch is open and pushed:

   ```bash
   Scripts/feature-bump repo/app/deckosaurus --changeref NNN
   ```

   It bumps `VERSION` from **max(local, `origin/main`)** by `sort -V` (the same guard `{%cmd ship%}`
   step 4b uses, because bumping from LOCAL alone lets two branches write the SAME string to
   `VERSION` — which git auto-merges cleanly, landing a duplicate version on `main`), runs
   `make bump`, runs `make bump-build` when the app has a `BUILD` file, commits
   `chore(NNN): bump to X.Y.Z (build N) — claimed at feature start` with the co-author trailer,
   and pushes. Do not hand-roll it: "bump from max(local, main)" is exactly the instruction that
   gets typed wrong, and the script is where that arithmetic already lives.

   **It RESERVES the number, not just writes it (560) — BOTH numbers, when both moved (572.B1).**
   Before committing, it pushes lightweight **`claim/v<VERSION>`** and, when a `BUILD` file
   exists, **`claim/b<BUILD>`** tags to the app's remote — in ONE atomic `git push` when both
   moved this run, so a lost race on either number leaves no half-reserved pair. A tag push
   refuses to clobber, so if another clone claimed that number from the same base its push is
   REJECTED, it bumps again (through the app's own `make bump`/`make bump-build`) and retries —
   only the number that collided, not the one that was free — up to 5 times, then it stops and
   tells you to look. That is the whole mechanism — `max(local, origin/main)` cannot see a number
   that exists only on somebody else's branch, which is exactly how 559 and another clone's 556
   both claimed 0.2.6, and how BUILD collided silently before 572.B1 (Sparkle keys on it).

   **`claim/*` tags accumulate, and that is fine.** One per claimed version, forever; nothing
   prunes them, and nothing should — a tag is 40 bytes of ref and a stale reservation is
   harmless, while an expiring one would re-open the race. They are informational only:
   `Scripts/ship` and `Scripts/ship-gate` read "the previous release" through
   `_ship_common.is_release_tag`, which excludes them, so a `claim/*` tag is never a release,
   never a pin, and never a version to bump from. `git tag -l 'claim/*'` is the list of numbers
   currently spoken for.

   With `--no-push` nothing is reserved (there is no remote to race on) and it says so.

   **A tag that already exists is a collision, wherever it is (566).** `make sync` fetches other
   features' `claim/*` tags; `git tag` then failed unchecked and pushing the existing tag
   answered "Everything up-to-date" — read as "reserved", which handed 0.2.8 and 0.2.10 to two
   features each. The reservation now checks the remote first and counts a failed local
   `git tag` as taken. `{%cmd ship%}` applies the same rule whenever it still has to bump: it skips
   every `claim/v*` number and reserves its own (570).

   **Why here rather than at ship time, in two lines.** The app's CI carries a `version-check`
   job (`VERSION` strictly greater than `main`'s by `sort -V`, `BUILD` not behind), so a version
   bumped only at ship time leaves every PR run RED on that job for the feature's whole life.
   And the ship's bump commit is a NEW head, which starts a second full CI run the ship then
   waits on — claim it up front and the PR is green from its FIRST run while `{%cmd ship%}` has nothing
   left to push.

   **The consequence, and it is fine:** an abandoned feature SPENDS a version number. Nothing
   recycles it — the next feature bumps from `max(local, origin/main)`, so the abandoned number is
   simply never released. `VERSION` on `main` is monotonic either way; a gap costs nothing, a
   duplicate costs a silent bad merge.

   It is idempotent (a second run sees a VERSION already ahead of `main` and does nothing but
   confirm the reservation exists — making it, if an earlier run stopped between the commit and
   the tag push — so re-running `{%cmd feature%}` never spends two numbers) and it refuses to run on
   `main`.
   `Scripts/ship` honours it: a branch `VERSION` already `sort -V`-greater than `origin/main`'s is
   not bumped again, and with nothing else owed that app gets **no commit, no push and no new CI
   run**. Libraries are not versioned here — a library ships by TAG, cut by `{%cmd ship%}` at merge time.

7. Report: show the branch name and that it is **pushed** (so the number is claimed), the prompt
   file path (a workspace path), the `repos:` line, which child branches you opened, the linked
   issue (`#M` + URL + board status, or "no issue"), the version (and build) each app claimed
   **and the `claim/v*` / `claim/b*` tag(s) that reserved them** (step 6c — including a bump
   that had to retry, which means another clone took the number first), and
   remind the user that:
   - `{%cmd plan%}` will generate and save an implementation plan (including a "## Acceptance items" section)
   - All work will be logged to `changes/NNN-FEATURE-NAME/NNN.01-HISTORY.md` **in the workspace**
   - `NNN` IS the acceptance gate's `changeRef` — `{%cmd fleet%} accept present` / `fleet accept status
     --changeref NNN` / `Scripts/ship-gate --changeref NNN` and `{%cmd ship%}`'s step 2.5 all key off
     this same number
   - `{%cmd ship%}` will close the linked issue (`Closes #M`) and merge each repo in dependency order

**Deliberately not ported from the source pattern** (see `repo/app/codecks/changes/000-ARCHIVED/400-499/466-GITHUB-ISSUE-SYNC/`):
- The pre-formed-slug / sub-branched-loop path (`257a-...`) never gets a GitHub issue. Those are
  sub-steps of an already-tracked parent feature, not independent units of work worth a standalone
  issue — and giving every loop step its own issue would flood the board with noise no human is
  meant to triage individually.
- No auto-creation of the board itself — it's a one-time setup step (already done for
  `johnoscott/projects/3`), not something `{%cmd feature%}` should attempt or verify beyond reading the
  config file.
- **No per-child-repo issue.** One issue per feature, in the workspace. A feature that moves code
  from an app into a library is ONE piece of work; splitting its tracking across repos was
  considered and rejected when the ledger moved up.
