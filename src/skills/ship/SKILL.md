---
name: ship
description: Ship the accepted current feature through versioning, pull request, merge, archive, and return to main. Use when the user invokes {%cmd ship%} or {%cmd ship%} force.
display_name: Ship Feature
short_description: Merge an accepted feature and return to main
default_prompt: Use {%cmd ship%} to release the current accepted feature.
manual: true
---

Ship the current feature across every repo it touches: libraries tag, apps bump + pin, the
workspace records. Usage: `{%cmd ship%}` (or `{%cmd ship%} force` — see the acceptance gate).

> **Run this from the WORKSPACE root** (`<workspace root>`). After 601 Phase 6 a feature is
> one branch name shared by the workspace and by each child repo it touches, and shipping is a
> **kind-aware fan-out in dependency order**:
>
> ```
> libraries (repo/lib/*)   test → tag → push            a library ships by TAG
>        ↓
> apps (repo/app/*)        bump own VERSION → pin gate → PR → merge
>        ↓
> workspace                CHANGELOG → pins in workspace.yaml → merge → acceptance → archive → close the issue
> ```
>
> The order is not stylistic. An app pins a library by tag, so the tag must exist and be pushed
> before the app's manifest can name it; and the workspace records what the children did, so it
> goes last. Each app keeps its **own `VERSION`**; `CHANGELOG.md` is product-level and lives in
> the workspace.

> **Number-allocation exception (active, 2026-08-31):** feature numbers are filling the 500s while
> **600** stands reserved (see {%skill feature%} step 2a for the full rule). A 5xx feature number on the
> branch being shipped is correct — do not "fix" it toward 600+, and do not treat the 600/601-era
> branches as evidence the sequence has moved on.

**Steps to execute:**

1. Confirm the **workspace** is on a feature branch (`feature/NNN-FEATURE-NAME` or
   `feature/NNN-iM-FEATURE-NAME`). If not, warn and stop. Derive `NNN` — the LEADING number only,
   never including an `iM` segment (`feature/467-i12-FOO` → `NNN` is `467`).

   **Detect the linked GitHub issue `M` (feature 466)**: if the slug has an `iM` segment right
   after the change number, use that. Otherwise look for a `GitHub issue: #M` line in
   `changes/NNN-FEATURE-NAME/NNN.00-PROMPT.md`. If neither exists, there is no linked issue — skip
   the `Closes` line and board move in step 6 below. The issue lives in the **workspace** repo
   (`johnoscott/deck-factory`); a child PR references it as `johnoscott/deck-factory#M`.

2. **Commit outstanding work in EVERY repo.** `git status` in the workspace and in each child that
   carries the branch; stage and commit anything left with a short `wip: final cleanup` message,
   or remind the user to commit first. A dirty library is a hard block in step 2.5 anyway — do it
   now rather than discovering it there.

2.5. **THE GATE — one command, every repo (601 Phase 6).**

   ```bash
   Scripts/ship-gate --changeref NNN          # add --json for the machine-readable form
   ```

   **`Scripts/ship` (step 3–5 below) runs this itself and stops on any block** — run it by hand
   first anyway when you want to READ the block before deciding, which is exactly the case the
   acceptance rule below is about. What it reports, exiting non-zero on any block:
   - **workspace branch** — `feature/NNN-*` exists here. **If it does not, STOP.** The number was
     claimed in the workspace and the CHANGELOG entry lands here; a feature with only child
     branches is not shippable, it is a stray branch. Open the workspace branch and its
     `changes/NNN-*` dir first (that is `{%cmd feature%}`'s job — do it by hand if the feature predates
     the move).
   - **touched repos** — every child carrying the branch, split by kind. This IS the fan-out plan,
     derived rather than declared (it does not trust the PROMPT's `repos:` line; a repo is touched
     iff it has the branch **with at least one commit ahead of `origin/main`** — 570). A branch
     with nothing on it, the kind `fleet lane` leaves behind when a lane does no work in that
     repo, prints `… is 0 commits ahead of origin/main — an empty (lane) branch, NOT touched` and
     is skipped; on 563 one such codecks branch cost a 5-minute suite, a VERSION bump committed
     onto the primary's `main`, and a failed PR. `fleet release` deletes an empty branch its lane
     created. (A library the ship itself already merged and tagged is 0 ahead too — while its
     newest release is not yet the `workspace.yaml` pin it still counts, so a re-run after the
     CHANGELOG pause still re-pins the apps.)
   - **libraries** — clean working tree, a semver tag at HEAD, and that tag present on the remote.
     Each of the three is a hard block. Dirty means the app would ship pinned to a tag that does
     not contain the code it was tested against; untagged means there is nothing to pin to; not
     pushed means the pin cannot resolve anywhere but this machine. The fix is always in the
     library repo (commit → tag → push), then re-run.
     **One exemption (558): `[ok ] library X: CI/docs-only, merges untagged`** — a library whose
     branch changes nothing that ships takes no tag, so the missing tag is the CORRECT state and
     does not block. A DIRTY tree still blocks. See the source-change rule under step 3 below.
   - **apps** — `make audit-resolved` in each: every `lib(name, url:, tag:)` names an exact tag,
     that tag exists upstream, and it agrees with any `Package.resolved` entry. Never edit
     `Package.resolved` by hand to get past this, and never bump a manifest `tag:` to a tag that
     has not been pushed. The classic cause of a failure here is a `DECK_LOCAL_PACKAGES=0` run
     having rewritten `Package.resolved` (`--scratch-path` moves the build tree, not that file):
     `git checkout Package.resolved` and re-run.
   - **the statistics Worker (Dozer only, 628)** — when `repo/app/dozable` is touched, every agent id in
     its `UsageSchema.agents` must be on the LIVE statistics Worker's list (`GET /v1/schema`): one id the Worker
     does not know rejects a Mac's whole daily batch. A missing id is a hard block naming the ids and the deploy
     (dozer-cloud's `worker/src/schema.js`, then `npm run deploy` — the owner's word). A Worker without the route
     is checked against the dozer-cloud checkout (`DOZ_CLOUD_PACKAGE`) and says so; no answer at all blocks.
   - **acceptance** — `fleet accept status --changeref NNN --json`'s verdict:
     - **`accepted`** / **`none`** / **`dismissed`** — proceed silently.
     - **`pending`** / **`accepted-with-issues`** — **STOP THE SHIP. HARD BLOCK** (user ruling
       2026-07-29: "gate {%cmd ship%} with any pending or outstanding acceptance and have a way to force
       it"). List the outstanding items (`Scripts/fleet accept show <file-or-changeRef>`) and end
       the turn. Do NOT proceed. Do NOT treat the `{%cmd ship%}` invocation itself, conversational
       context, or any prior "sounds good" as acceptance — verdicts happen on the list (HUD/CLI),
       or the user forces.

   Also run, for the human record and because they are cheap:
   ```bash
   cd repo/app/<app> && make packages-status     # per lib: branch / dirty / latest tag / manifest pin / resolved pin
   ```

   **The force mechanism — the ONLY way past a hard block**: the user invoked `{%cmd ship%} force` (or
   `{%cmd ship%} --force`), or — after seeing the block message — replies with the literal word "force".
   When forced, `Scripts/ship --force` does the first three of these for you (feature 558) — and
   they are still the contract, whoever executes them:
   - add a comment to every unresolved acceptance item:
     `shipped by force YYYY-MM-DD — verdict outstanding`;
   - close the list as-is, so the archived record shows the true state. One verb does both, in one
     revision per list: `Scripts/fleet accept force-close --changeref NNN [--date YYYY-MM-DD]`
     (it skips items the human already passed, and refuses when no pending list is left);
   - the acceptance publish uses `--allow-open`;
   - a forced **pin** must name the specific library and tag that was floating;
   - the final ship report MUST lead with "FORCED SHIP — <what was overridden>".

   A blanket instruction like "mark them all as accepted" remains something only the USER can say,
   and it is acceptance (record it verbatim as the verdict note) — force is for shipping WITHOUT
   acceptance, and the record must never blur the two. Record it with:
   ```bash
   Scripts/fleet accept pass-remaining NNN --including-working --note "<the owner's words>"
   ```
   **`--including-working` is not optional there (560).** Plain `pass-remaining` deliberately
   skips items still `status: working` — they are mid-rework, not awaiting a fresh look — and on
   550 and again on 559 that left the record reading `accepted-with-issues` after the owner had
   said "all pass", until somebody repaired it by hand. The note is what makes the record say
   whose verdict it was.

3–5. **THE FAN-OUT — one command** (feature 558). Everything the gate just approved is
   mechanical, and it is now executed rather than typed:

   ```bash
   Scripts/ship --changeref NNN                       # the whole fan-out
   Scripts/ship --dry-run --changeref NNN             # print it first, touch nothing
   Scripts/ship --changeref NNN --force               # only after the USER forces (see 2.5)
   Scripts/ship --changeref NNN --minor DeckKit       # that library takes a MINOR, not a patch
   Scripts/ship --changeref NNN --prose-file <path>   # resume past the CHANGELOG pause
   Scripts/ship --changeref NNN --skip-offbranch-pins # report an off-branch app's pins, move none
   ```

   **`--dry-run` prints the plan a real run would execute**, and that is a tested property, not a
   hope: every decision the ship makes is recorded above the dry-run branch that would change how
   it is printed, and `Scripts/test_ship.py`'s `DryRunAgreementTests` runs one fixture through
   both modes and diffs the two decision logs. What a dry run cannot know is what GitHub will
   ANSWER — `mergedAt`, a check's bucket, the sha a push lands on — and it says so rather than
   inventing it.

   It runs, in order, exactly the three phases this skill has always described — and
   `Scripts/ship`'s own comments cite these step numbers, so they keep their names:

   - **step 3 — libraries** (`repo/lib/*` carrying the branch), in dependency order (DeckStack
     before DeckKit before AgentTranscriptKit; GhosttyTerminalKit depends on neither).
     `swift build -j 8 && swift test -j 8` (**never `--parallel`**), `Scripts/audit.sh` if
     present, merge to `main`, tag the next patch (or `--minor`), push `main` and THAT tag (never `--tags`: it pushed the pre-launch tags to the public repo).

     **On a RESUME, the question is asked from the previous TAG (560).** Once the branch is
     merged, `origin/main...branch` is empty for every library, so "did this library change?"
     cannot be re-asked from the branch — the ship asks `<previous tag>..HEAD` instead (falling
     back to `origin/main@{1}`), which answers the same whatever the merge SHAPE was. It used to
     inspect `HEAD^1..HEAD`, which only ever speaks for a two-parent merge commit: on 558 run 1
     fast-forwarded four CI-only library branches, run 2 saw "not a merge, nothing to say", and
     tagged all four. (Those tags are kept, by the owner's ruling.)

     **A CI change is not a library release.** A library branch with no SOURCE diff vs
     `origin/main` — nothing under `Sources/`, `Tests/`, `Vendor/`, no `Package.swift`/
     `Package.resolved`, no `*.swift`/`*.c`/`*.h`/`*.m`/`*.metal`, nothing in an `*.xcframework`;
     the one definition is `Scripts/_ship_common.is_source_path`, which both this step and the
     step-2.5 gate import — is **merged UNTAGGED**: `Scripts/audit.sh` if present (cheap, and a
     CI-only branch can still break the import rules it guards), merge to `main`, push `main`,
     delete the remote branch, report `merged untagged (no source change)`. No build, no test, no
     tag, and therefore **no pin bump in any app**. Observed on 558 itself, where all four
     libraries carried a `.github/**`-only branch and the un-fixed tools would have cut four
     releases for code nobody had touched.
   - **step 4 — apps: ONE commit, ONE push, at most ONE CI wait.** 4a re-pins
     `lib("<Name>", …, tag:)` in **EVERY** app under `repo/app/*`, not just the ones on the branch
     — an app that does NOT carry the branch gets its bump on a `chore/pin-<libs>-<date>` branch
     of its own, as one commit (manifest + doc tables), pushed, with a PR the ship reports and
     **does not merge** (that repo's own CI and cadence decide when it lands); 560, after two
     ships left a pin written into `repo/app/codecks`'s primary checkout, uncommitted, for the
     next agent to find. `--skip-offbranch-pins` reports the line and writes nothing at all;
     4a′ rewrites the **doc pin tables** beside each manifest — the README/LICENCES/CLAUDE rows
     the app's own `make audit-docs` (`Scripts/audit-doc-pins.py`) asserts against it, read the
     same way that gate reads them, and only in files that exist and rows that already claim a
     pin; 4b merges `origin/main` forward, then bumps `VERSION` from **max(local, `origin/main`)**
     and `BUILD` if the app has one — **unless `{%cmd feature%}` step 6c already claimed them**, in which
     case a VERSION already `sort -V`-greater than `main`'s is left alone; 4c commits all of that
     as ONE commit and pushes it **only if the head actually moved**, then opens the PR (title
     `feat: NNN-NAME (vX.Y.Z)`, body = the feature's `NNN.01-HISTORY.md` tail + the plan + the
     library tags + `Closes johnoscott/deck-factory#M`) and moves the board item to "In Review";
     4c′ waits on CI **at most once** (see below); 4d re-checks the version collision and merges,
     one app at a time — and **PROVES the merge** (see below) before anything downstream of it
     runs.

     **It works only in the checkout that HAS the branch (570).** Before a byte is written into
     any app, each touched app is checked: a branch checked out in another worktree (a fleet
     slot) is refused, naming that worktree — release or detach it, then re-run — and a
     `git checkout` that does not land on the branch is fatal. The bump commit stages **by name**
     — `VERSION`, `BUILD`, `Package.swift` and the doc pin tables, only those that exist — and
     refuses an index already holding anything else, or a gitlink. On 563 a failed checkout left
     the ship committing a bump (carrying a `.claude/worktrees/slot-A2` gitlink) onto 561's
     branch; on 561 `add -A` swept the untracked `.fleet/4.yaml` and `.instance` into the app.
     The workspace commit names its files too (`CHANGELOG.md`, `workspace.yaml`, the feature's
     `changes/` dir). Nothing in the ship runs `git add -A` any more.

     **The bump skips every `claim/v*` (and `claim/b*`) tag and reserves its own — atomically,
     when both move (570, 572.B1).** `max(local, origin/main)` cannot see a number another
     feature claimed on its own branch: shipping 561 (claimed 0.2.8, `main` since moved to 0.2.9)
     would have taken 0.2.10, which the 565 umbrella held. So the ship reads every `claim/v*` and
     `claim/b*` tag (`ls-remote`, plus any fetched), bumps past them, and pushes
     `claim/v<VERSION>` and `claim/b<BUILD>` before its commit — in ONE atomic push when this
     ship moves both numbers, so a lost race on either costs no half-reserved pair. An existing
     tag, a failed local `git tag` or a rejected push is a collision (566's rule): drop the
     colliding tag(s) only, bump again, retry up to 5 times. Before committing, a BUILD that is
     not strictly ahead of `origin/main`'s is refused outright — BUILD is what Sparkle keys on,
     and a naive local-only bump can still land behind another clone's.

     **The ship waits on CI at most once per app**, and prints which of three paths it took:
     | path | when | what it costs |
     |---|---|---|
     | `pushed … → one watch` | the head moved (a commit, or the PR was just opened — a `pull_request` trigger is a run) | one wait |
     | `no push → already green` | nothing was owed, and the checks on that EXACT head sha passed (`gh pr view --json headRefOid` + `gh pr checks --json name,bucket`) | nothing |
     | `no push → pending → one watch` | nothing was owed but a run is still going | one watch |

     A repo with no `.github/workflows` runs the app's own `make test` locally instead, as before.
     When no check has registered yet the ship **polls for up to 2 minutes** before declaring "no
     checks" — `gh pr checks` says "no checks reported" for a few seconds after a push, and that
     is indistinguishable from "this repo has no CI" unless you wait. A red check stops the ship
     on every path.

     **The wait is a JSON poll, never `--watch` (570).** `gh pr checks --json name,bucket` every
     15 s until every check has a verdict (a ceiling of 90 minutes); pass/pending/fail comes from
     the buckets. On 561 `gh pr checks --watch` printed "Refreshing checks status every 10
     seconds…" and exited 8 while the checks were still pending, and the ship read that human
     text as "not green" and stopped — a false stop on a run that went green minutes later.

     This shape is the fix for a measured three-run ship (2026-09-23): the PR was green on its
     branch head, the ship's bump commit started a second ~7-minute run, and that run went RED
     because the bump had missed the three doc pin tables. Everything the ship changes in an app
     now lands in one commit, so the head moves once and CI runs once for it — and with
     `{%cmd feature%}` step 6c claiming the version up front, usually not at all.
   - **step 5 — the workspace**: first checks the workspace checkout onto the feature branch
     (568.B1 — a run started from `main` used to splice the CHANGELOG onto LOCAL main instead; the
     branch always exists, `{%cmd feature%}` opened and pushed it, so anything in the way is a refusal,
     never a commit on the wrong branch), merges `origin/main` **forward** (exactly as step 4 does
     for an app — another clone lands on the workspace `main` just as readily, and on 558 one
     did), then scaffolds the `CHANGELOG.md` entry, updates `workspace.yaml` pins, commits, PRs
     (`Closes #M`), merges, and — before moving on — re-fetches `origin/main` and asserts its
     `CHANGELOG.md` actually carries the heading just merged (568.B1: `mergedAt` proves the PR
     merged, not that the entry survived it; a mismatch is a loud stop, never a silent loss), then
     runs `archive-changes --commit` + `changes-index`, publishes the acceptance record
     (`--allow-open` when forced) — or, when the verdict is `none` (an umbrella by design), reports
     `acceptance: none` plainly and publishes nothing — pushes, and releases any fleet slot on the
     branch.

   **A MERGE IS ONLY MERGED WHEN GITHUB SAYS SO (560, 570).** Every merge — app and workspace
   alike — names the PR **by number** and is read back **by number** with
   `gh pr view <N> --json mergedAt,state,isDraft`, **polling up to 30 s** for `mergedAt`. A DRAFT
   is readied (`gh pr ready`) BEFORE the first attempt. gh's exit code is advisory: a non-zero
   exit gets the same read-back before anything is declared, because gh fails on LOCAL steps
   after a server-side merge — 563 (deleting a branch a slot worktree held), 565 (checking out
   `main` over a dirty file; #73's `mergedAt` landed one second after the old ship had stopped).
   And by branch name a PR whose branch `--delete-branch` just removed is "not found" — which is
   how 563 read a good merge as a failure.

   **…and only when the BRANCH'S HEAD is on main (648).** GitHub marks a PR merged as soon as main
   holds its head of the day — even when another PR carried those commits there. 649's fix was
   committed on top of 648's branch and merged as #14, which marked 648's #13 merged; the next ship of
   648 read "already merged", skipped the merge and tagged + released `main` (0.37.19's code) as
   0.37.20. So a MERGED PR is reused only when the local branch is an ancestor of `origin/main`
   (`stale_merged_pr`); otherwise the ship opens a NEW PR for the branch, and `merge_pr` refuses to
   step over a merged PR whose branch head is not on main (exit 1, nothing tagged or released).

   | gh refused with | the ship |
   |---|---|
   | a DRAFT PR (readied first, but gh still says draft) | runs `gh pr ready` and retries the merge **once** |
   | a conflict / "not mergeable" | **exit 2** with the conflicted files (`git merge-tree`) and the `git merge origin/main` hint |
   | anything else — and `mergedAt` still empty after 30 s | **exit 1**, carrying gh's own words |
   | nothing — but `mergedAt` is empty after 30 s | **exit 1**: rc 0 is not proof |

   After a proven merge the checkout goes back to `main` — VERIFIED: if that checkout fails the
   ship stops (exit 1) before any post-merge step, and a re-run finds the merge done.

   Nothing downstream of a merge — `archive-changes`, `changes-index`, the acceptance publish,
   the final push — can run past that stop, and the report's "merged" is the `mergedAt`
   timestamp, never the fact that the command was issued. Before this, 558 (the workspace branch
   conflicted with another clone's merge) and 559 (the app PR was a DRAFT) each printed
   `merged … → main` and then ran every post-merge step against a `main` the feature had never
   reached. The `Closes #M` that "did not auto-close" #45 was the same bug seen from the issue's
   side: the PR never merged.

   **It is idempotent — re-running IS the resume mechanism.** Every step asks "already done?"
   first: an existing tag is not re-cut, an open PR is reused (and an already-MERGED one is found
   by `gh pr list --state all`, not re-created), a merged PR is not re-merged, a
   `VERSION` already ahead of `main` is not bumped again, an existing CHANGELOG entry stands. So
   after any stop, fix the one thing and re-run the SAME command.

   **Its three stops, and what you do at each:**

   | exit | it stopped because | you |
   |---|---|---|
   | 1 | the gate is closed, a suite is red, a VERSION collision landed mid-ship, or **a PR did not merge** | fix it (or, only if the USER forces, re-run with `--force`) |
   | 2 | a merge conflicted — merging `origin/main` forward into an app **or the workspace**, or on the PR itself; it prints the files | resolve them in that repo (`git merge origin/main`), commit, push, re-run |
   | 3 | the `CHANGELOG.md` entry is scaffolded and wants its prose | **write the prose yourself**, then re-run with `--prose-file <path>` |

   **What stays yours, by design** — the script does not do these and will not pretend to:
   - **the CHANGELOG prose.** It writes the heading, the versions, the library tags and the PR
     links, and leaves a `<!-- prose: write the entry here -->` marker. Read `NNN.01-HISTORY.md`
     and the plans and write the entry the way every other entry in that file is written.
   - **reading a merge conflict.** It lists the files and stops; it never resolves one.
   - **the decision to force**, which is the USER's alone (step 2.5).
   - **any visual smoke.** A green build is not a smoke test; see the repo's own {%rules%}.
   - **merging an off-branch app's pin PR.** It opens one on `chore/pin-<libs>-<date>` and
     reports the URL; reviewing and landing it belongs to that repo. (With
     `--skip-offbranch-pins` it does not even write the pin — it prints what it would move.)
   - any board/slot step it reports as skipped (a token without the `project` scope, a slot it
     could not enumerate) — do those by hand.

   Also run, for the human record and because they are cheap:
   ```bash
   cd repo/app/<app> && make packages-status     # per lib: branch / dirty / latest tag / pins
   ```

   **If `Scripts/ship` is missing** (a checkout predating feature 558), fall back to running its
   phases by hand in the order above — and to `Scripts/ship-gate` for step 2.5. The order is not
   stylistic: an app pins a library by tag, so the tag must exist and be pushed before the app's
   manifest can name it, and the workspace records what the children did, so it goes last.

6. **Report**: per repo — library tags cut and pushed; each app's new version, PR URL and the
   `mergedAt` its merge was PROVEN by; the pins and doc pin tables rewritten, plus any
   `chore/pin-*` PR opened in an off-branch app; which CI path each app took
   (`pushed → one watch` / `no push → already green` / …); the workspace PR URL and its
   `mergedAt`; the CHANGELOG entry and the pins updated in `workspace.yaml`; the acceptance line
   (`published acceptance/NNN/`, or `none` — plainly, for an umbrella); any repo skipped for a
   0-commits-ahead branch; the linked issue and that it closed on merge; the slots released. If
   anything was forced, lead with it.
   `Scripts/ship` ends with exactly this shape — relay it, adding anything it reported as skipped
   and anything you did by hand.

**If `Scripts/ship-gate` or `Scripts/fleet` is missing or not executable** (a checkout predating
those features), say so and fall back to the manual checks they encode rather than skipping them
silently — it is a gate, not a convenience.
