# Backlog

Controlled backlog of deferred / someday-maybe work, managed via the **`/sdlc:backlog`** skill.

**Rules (do not break — the `/backlog` skill enforces these):**

- Each item is numbered **`NNN.Bx`** — `NNN` is the feature (`changes/NNN-*`) that **instigated**
  it; `Bx` is a per-feature backlog sequence (`B1`, `B2`, …).
- New items are **always appended to the END** of the _Items_ list — never reordered or inserted.
- Status is a checkbox: `- [ ]` = **TODO**, `- [x]` = **DONE**. Items are **never deleted** — closing
  flips the box and appends ` — DONE YYYY-MM-DD`, leaving the item in place for history.

## Items

- [ ] **000.B1** — Arbitrary metadata on artefacts: a free-form `meta:` map per artefact in `artefacts.yaml` (e.g. `status: draft`, `owner: ux`), carried into the published record, searchable in the viewer, and each key offered as a timeline Tracks dimension with its values as filter pills ([#2](https://github.com/johnoscott/ai-skill-johnoscott-sdlc/issues/2)) (from artefacts-timeline-board, after the tracks feature)
- [ ] **000.B2** — Better examples in the artefact templates (page, slides, mockup-lofi, mockup-hifi): realistic content that shows what each is for and how to fill it in, instead of placeholders ([#3](https://github.com/johnoscott/ai-skill-johnoscott-sdlc/issues/3)) (from artefacts-timeline-board, after the templates)
- [x] **000.B3** — Redesign the artefacts viewer to use the page width in List, Thumbnails and Carousel; a left sidebar with a navigation tree; in List, drop the Folder column and show each folder as a subgroup heading over its rows. Design from the example look the user will provide ([#4](https://github.com/johnoscott/ai-skill-johnoscott-sdlc/issues/4)) (from artefacts-timeline-board, after the templates) — DONE 2026-12-07
