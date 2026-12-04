---
name: graduate
description: Graduate proven private-repo code into a public library or the public app. Use when the user invokes {%cmd graduate%} with a change number and a target.
display_name: Graduate Code
short_description: Move proven code into a public repo
default_prompt: Use {%cmd graduate%} to move proven code into a public library or app.
manual: true
---

Graduate proven private-repo code into a public repo. Usage: `{%cmd graduate%} NNN --to <lib|deckosaurus>`
where `NNN` is an existing feature/change number and `<lib>` is one of `DeckStack`, `DeckKit`,
`GhosttyTerminalKit`, `AgentTranscriptKit` (a new library name is allowed — see the doc's §A step 2)
— or `deckosaurus` for the public app. This is a skeleton over `docs/GRADUATION.md`, the source of
truth; it prepares and reports, and never tags or merges on its own judgment.

**Target rule (state this up front, every run):** stand-alone code — would compile and be useful
with no knowledge of any Deckosaurus app — graduates into a **library** (`repo/lib/<Name>`, §A). A
**proven product behaviour** — only means anything as part of the product — graduates into the
**public app** (`repo/app/deckosaurus`, §B). Everything else stays in `repo/app/codecks`. The repo
count only grows through `docs/GRADUATION.md`.

**Steps to execute:**

1. **Load the doc.** Read `<workspace>/docs/GRADUATION.md` in full. If it does not exist, STOP and
   tell the user — do not invent criteria from memory. Confirm which lane `--to` selects: §A
   (library) or §B (app) — they have different criteria and different steps below.

2. **Run the matching criteria checklist and report status against each item — do not move code
   until every one is met or the user overrides:**
   - **§A library** (seven — A.1, the release-count criterion, was removed 2026-09-21 and no soak
     rule replaces it): reachable from a SHIPPING scene (the public app's `@main`, or
     Termisaur's — never one only `CodeckApp.swift` or DevKit mounts) with the mount chain named;
     `make audit-termisaur` clean in `repo/app/codecks`, no DevKit tendrils; no `AppSettings
     .shared` reads outside an injected slice; no app-private type names/bundle ids in the public
     surface; tests travel at ≥ the target's current ratio; `LICENCES.md` row + `LICENSE` for any
     new dependency; owner sign-off.
   - **§B app**: reachable with mount chain named (same as A.2; the release-count half is gone); the
     owner wants it in the public product (no technical test — ask); depends on libraries only,
     never `CodeckCore`; no dev-only surface (DevKit/RPC/probe/Debug menu); no private identity
     leak (`com.roundrect.*`, `Deckolite`/`Codeck`, private issue/repo refs); tests travel into
     `Tests/DeckosaurusCoreTests`; fits the public app's simplifications (don't reintroduce what it
     deliberately replaced); owner sign-off.

3. **`{%cmd feature%}` (if not already run) and confirm the `repos:` line** names both sides: `repo/app
   /codecks` + `repo/lib/<Name>` (§A) or `repo/app/codecks` + `repo/app/deckosaurus` (§B).

4. **Open the same branch in the target repo**, pushing immediately (per `{%cmd feature%}` step 6b). §A:
   if `<Name>` doesn't exist yet, create it from `templates/library/` and register it in
   `workspace.yaml` first (private, `<Name>-prelaunch`). On a fleet slot, §A also needs a library
   worktree: `make slot N=<n> BRANCH=feature/NNN-… LIBS=<Name>`.

5. **Move (§A) or port (§B) the code in LOCAL mode**, per the doc's own step-by-step (§A steps 3-4:
   cut the `AppSettings`/singleton seam in the SAME commit as the move, never `swift package edit`,
   never a symlink; §B step 3: port against `Sources/DeckosaurusCore` and the pinned libraries —
   read the playground implementation, don't copy it, and if a §B port needs a stand-alone piece
   both apps want, stop and do a §A graduation for that piece first).

6. **Build and test both sides.** §A: `swift build && swift test` + `Scripts/audit.sh` in
   `repo/lib/<Name>`, then `make test` in EVERY consuming app, plus `make audit-termisaur` in
   `repo/app/codecks` and `make audit` in `repo/app/deckosaurus`. §B: `make build
   && make test && make audit` in `repo/app/deckosaurus` (its own symbol-denylist gate) plus
   `make audit-resolved`. Report a library graduation as unfinished if both consumers weren't built.

7. **§A only — tag and pin.** Tag the library (`vX.Y.Z`), push the tag — never without the owner's
   go-ahead. Then bump `lib("<Name>", …, tag:)` in **every** consuming app's `Package.swift`
   (`repo/app/codecks` AND `repo/app/deckosaurus` — missing one is the classic mistake), and run
   `make audit-resolved` in each to confirm.

8. **Say what happened to the playground copy** (§B only) — usually nothing, it stays; if the port
   reveals the playground version should retire, that's a new `BACKLOG.md` item, not a silent
   deletion.

9. **Reconcile the ledger.** Update `BACKLOG.md`/`ROADMAP.md` (workspace root) — say which item
   closes or which stage advances. Append the history entry to `changes/NNN-*/NNN.01-HISTORY.md`.

10. **Hand off to `{%cmd ship%}`.** Never merge or tag here. §A ships library-tag → app-pin →
    workspace-record, in that order; §B ships both apps' own `VERSION` bumps then the workspace
    record. Either way the gate is `Scripts/ship-gate --changeref NNN`. Tell the user the feature
    is ready for `{%cmd ship%}` once steps 1-9 are green.

**Hard rules:**

- Never merge, tag, or push a version bump without the owner's explicit go-ahead.
- Never skip step 1 — `docs/GRADUATION.md` is authoritative; this file only routes to it.
- Never graduate into a third lane, and never create a new app repo here (that's the owner's call
  directly — see the doc's "What this document deliberately does not cover").
