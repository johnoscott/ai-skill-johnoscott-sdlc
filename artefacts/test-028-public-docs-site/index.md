# Test 028: the public docs site

Feature 028 (backlog 000.B5, issue #43): a public, read-only site of chosen artefacts for GitHub Pages, built by
`artefacts.py site build` from `artefacts/site.yaml`, with every logged version; the viewer in site mode; Lantern
demos made for it; a GitHub Actions workflow. Run on 2026-12-10, on the feature branch.

## How it was run

1. **Automated tests**: `tests/test_artefacts_site.py` (5 tests) on throwaway repos: the choice (ids, patterns,
   folders, exclude, unknowns refused), the replay of logged versions at their logged times, the folder guard, slide
   show checks, and the new `title` command. Then the whole suite and ruff.
2. **A build with no user config** (`SDLC_ARTEFACTS_CONFIG` pointing nowhere, an empty home), as in CI.
3. **GitHub Actions**: the workflow's build job on the draft PR (#47), on `ubuntu-latest`; its Pages artifact
   downloaded and looked at.
4. **In a browser**: `artefacts.py site preview` serves the build under `/ai-skill-johnoscott-sdlc/`, as Pages will,
   driven in the headless shell: desktop light, phone dark.

## Results

| Check | Result |
|---|---|
| `site list` / `build` choose by id, pattern and folder; exclude; unknown ids and keys refused | pass |
| Logged versions replayed oldest first, each from its commit, at its logged time; same-second publishes in log order | pass (a flaky test found the ordering bug; fixed) |
| Today's tree published last, dated by its commit, not the build | pass |
| `_owner`, `_shares`, `_push`, `_prefs` never on the site; registry, log and git tree untouched; worktrees removed | pass |
| A build with no user config (as in CI) | 14 artefacts, 29 versions |
| CI build on `ubuntu-latest` with the runner's Chrome (`--no-sandbox`) | pass in about 1.5 min; thumbnails made in light and dark; deploy skipped on a PR, as designed |
| Served under a sub-path: no failed requests (no `_prefs`, `_owner/me`) | pass |
| Home: the site's title in the tab, brand and status bar; its intro | pass ([screenshot](home.png)) |
| Feed and timeline show the history at its real times | pass ([screenshot](feed.png)) |
| An artefact's page: 8 versions of the user guide; Compare the two selected | pass |
| Slide shows from `site.yaml`, view-only (no Add, Share, edits); a pinned slide ("pinned b040971"); presenting 1/2 → 2/2 | pass ([screenshot](slides-pinned.png)) |
| Stars kept in the browser | pass |
| Phone, dark | pass ([screenshot](phone-dark.png)) |
| The PDF artefact | its page and thumbnail work; the headless shell can't show a PDF inline (it has no PDF viewer) |

**Also done for it:** Lantern demo additions (a PDF station guide, a picture-tour slideshow, second versions of the
app mockups, wireframes and ridership chart, published to the owner's site so the log records them); an
`artefacts.py title` command (the PDF's title came from its file name, and there was no way to change it without
editing `artefacts.yaml`); `SDLC_CHROME_ARGS`; a Python 3.13 deprecation fixed.

## Not yet checked

- The real deploy: GitHub Pages must be set to "GitHub Actions" (on the owner's yes), then the workflow runs on
  `main` after the merge. Then the live Pages site on a phone and a desktop.
