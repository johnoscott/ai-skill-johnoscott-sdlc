# Test: dark posters for poster pages (016), by another session

Some pages name a fixed image as their thumbnail (`<meta name="artefact:thumbnail" content="poster.webp">`). One
image has one look, so after 016 these pages had no dark thumbnail. The pack now lets a page name a second image
for dark mode:

```html
<meta name="artefact:thumbnail" content="poster.webp">
<meta name="artefact:thumbnail" content="poster-dark.webp" media="(prefers-color-scheme: dark)">
```

This trial had the session that owns those pages add the dark posters, using only the pack as installed. That
tests the new thumbnails from outside this repo.

## How it was run

- **When:** 2026-12-10, on the m1max.
- **Pages:** the 15 published pages with a poster, found by sorting every page on the site that had no dark
  thumbnail by why (163 pages: about 107 with no dark look, 21 that came out the same in both modes, 15 with a
  poster).
- **Who:** the owner asked for the posters to be made by the session that owns those repos (DFA). This session sent
  it the request: for each page, make `poster-dark.webp` with the headless shell in dark mode
  (`preferredColorScheme=0`, plus `data-theme="dark"` for pages with their own theme switch), add the `media` meta
  line, commit, and republish with the installed `artefacts.py`.
- **Checks:** each page's record on the site (is `thumbs_dark` set, and `thumbs_at`), and one light and dark pair
  compared by eye.

## Results

| Page | Repo | Dark poster | Published | Dark thumbnails on the site |
|---|---|---|---|---|
| i666-06-unify-component | deck-factory | made | 4a8c624 | yes: a close match to the light poster |
| engine-site | private-isometric-diagrams | made | 23fa519 | yes; the carousel shows pause where the light poster shows play |
| town-by-time | private-iso-town | made | 6b2b6c8 | yes |
| unify-component | private-iso-studies | made | 0fe5c97 | yes |
| isodiag-site | private-iso-motion | made | f5db715 | yes |
| editor | private-iso-agent-editor | made | 28bcf0b | yes; Save shows enabled where the light poster has it disabled |
| i670-01 … i670-09 (9 pages) | deck-factory | not attempted | — | no: see below |

- All 6 republished pages have a dark set in all three sizes, and the time they were made (`thumbs_at`), so the
  installed pack made them.
- Publishing printed some warnings ("a script mentions a path outside the artefact"); they were advisory, and every
  publish succeeded.

## What it found

1. **The i670 pages can't be republished from main.** Their source, `changes/812-i670-PRE-ISODIAG-DIAGRAMS/`, exists
   only on the branch `feature/812-i670-PRE-ISODIAG-DIAGRAMS`; main's `artefacts.yaml` lists them, but main doesn't
   have their files. Either that feature merges first, or they're published from the branch. This is the owner's
   decision.
2. **A stateful page's dark poster can show a different moment from its light one.** The engine site's carousel, and
   the editor's Save button, were in a different state when the dark poster was taken. A recipe kept beside the
   poster (the URL, the clicks, the wait) would let both be taken at the same moment.
3. **A generated page loses the meta line.** The editor's `index.html` is written by `scripts/build-artefact.mjs`,
   which doesn't emit the dark meta yet, so its next rebuild drops it. That fix belongs in that repo.

## What it led to

- The poster rule works end to end from another repo with the installed pack.
- The i670 pages wait on the owner's decision about feature 812.
