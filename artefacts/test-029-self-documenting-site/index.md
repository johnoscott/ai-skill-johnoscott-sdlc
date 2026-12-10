# Test 029: the self-documenting site

Feature 029 (issue #48): the public site opens on a welcome page that links into everything. Run on 2026-12-10 on
the feature branch, with `artefacts.py site preview` (served as GitHub Pages will) in the headless shell.

| Check | Result |
|---|---|
| Home's showcase leads with the welcome page (`featured: welcome`) | pass ([screenshot](home.png)) |
| The welcome page: 22 links, every one on the site answers 200 (views, slide shows, artefact pages, searches) | pass ([screenshot](welcome.png)) |
| `?view=grid&q=%23lantern` opens the cards narrowed to the Lantern demo (7) | pass |
| No failed requests on Home | pass |
| `featured` reaches the viewer; one not on the site is refused | pass (test) |
| `tests/test_artefacts_site.py`, the render tests, ruff | 34 passed; clean |

Live check after the merge: the Pages site's Home and the welcome page's links.
