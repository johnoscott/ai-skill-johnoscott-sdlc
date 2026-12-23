# Progress dashboards (043)

A dashboard is **one template filled with one subject's data**: a feature, a loop, the board, or the project.
It's drawn by one renderer as one self-contained HTML page at three sizes. That same page is the local view, the
published artefact, the Deckosaurus widget and the snapshot archived at ship. Unlike a free canvas, it's a fixed set
of templates, so two loops look alike and any dashboard can be rebuilt from its data, an archived one included.

## The pieces

| Piece | Where | What |
|---|---|---|
| The data | one JSON per dashboard | `sdlc.dashboard/1`, below; built from the ledger's own files, never edited by hand |
| The templates | `src/scripts/dashboard_templates/<name>.json` | a layout of shared parts at S, M and L |
| The renderer | `src/scripts/dashboard_template.html` | draws a layout over the data; light and dark; no network |
| The script | `src/scripts/dashboard.py` | `check`, `render`, `gallery` (Phase 0); `update`, `teardown`, `show`, `list` (Phase 1 on) |

## The data: `sdlc.dashboard/1`

At most 256 KB (`trim()` halves the longest lists, oldest first, and says what it cut under `trimmed`). Times
are ISO 8601 and come only from a record: a commit, `git blame`, a log heading or `gh`. Nothing is estimated.

| Field | Shape | |
|---|---|---|
| `schema` | `"sdlc.dashboard/1"` | required |
| `id` | `"feature-212"`, `"loop-212"`, `"attention"`, … | required; unique in the project |
| `template` | a template's name | required |
| `subject` | `{kind, id, short, title, repo, branch, issue}` | required; `kind` is feature, loop, board or project |
| `generated` | ISO time | required |
| `status` | `active`, `waiting`, `stalled`, `failed`, `ok` or `shipped` | the dot's colour |
| `final` | bool | the snapshot written at ship; never rebuilt |
| `sample` | bool | made-up data (the gallery, tests); times are read relative to `generated` |
| `options` | `{name: bool}` | overrides the template's option defaults |
| `summary` | `{label, done, total, needs}` | the S glance row, and the line that reads without the script |
| `progress` | `{label, done, total, active, waiting}` | a progress bar |
| `phase` | `{list: [...], now}` | the phase rail (feature → plan → build → gate → ship) |
| `steps` | `[{id, title, status}]` | status `done`, `active`, `wait`, `blocked` or pending |
| `checklist` | `[{group, items: [{text, done}]}]` | acceptance items, grouped by plan phase |
| `attention` | `[{level, title, detail, at, url}]` | level `bad`, `warn` or `info`; worst first |
| `metrics` | `[{label, value, unit, note}]` | |
| `lanes` | `[{track, done: [m], now: [m], next: [m]}]` | `m` = `{id, title, waiting, verify}` |
| `log` | `[{at, verb, text}]` | newest first; verb as the iteration log's (`started`, `progressed`, `shipped`, `blocked`, `failed`) |
| `releases` | `[{product, version, tag, at, pre, features: [{n, title}]}]` | newest first |
| `rows` | `[{status, title, repo, kind, phase, progress, needs, updated, url}]` | the Portfolio table |
| `links` | `[{title, url}]` | |
| `sources` | `{name: {ok, error, at}}` | what each collector read, and any error |

## A template

```json
{
  "template": "loop", "version": 1, "title": "Loop", "subject": "loop",
  "description": "…",
  "options": {"log": true, "milestones": true},
  "sizes": {
    "S": ["glance", "/summary"],
    "M": {"col": [["head", "/subject"], ["progress", "/progress"], ["steps", "/steps", {"max": 10}]]},
    "L": {"col": [["head", "/subject"], {"row": [{"box": "Steps", "col": [["steps", "/steps"]]},
                                                 {"box": "Iteration log", "when": "log", "col": [["log", "/log"]]}]}]}
  }
}
```

A node is a part, `[name, path, options]`, or a container, `{row: [...]}`, `{col: [...]}` or
`{box: "Title", col|row: [...]}`. Any node may carry `"when": "<option>"`. A part with nothing to show draws
nothing, and a box left empty disappears. `dashboard.py check` rejects unknown parts, paths outside the schema,
options a part doesn't take, and a `when` naming no option.

**The parts:** `head`, `glance`, `progress` (`mini`), `steps` (`max`), `phases`, `attention` (`max`, `quiet`),
`checklist`, `metrics`, `lanes`, `log` (`max`), `links`, `table` (`max`), `releases` (`max`), `timeline` (`max`).

**The size** comes from `#S`, `#M` or `#L` in the address, else `?size=`, else the width the page is given (a
widget's frame), else the template's default. The theme follows the system, or `?theme=light|dark`, or a
`data-theme` set on `<html>` by whatever shows the page (the artefacts viewer does).

## The first templates

| Template | Subject | Reads (Phase 1 on) |
|---|---|---|
| Feature | a feature | its folder: prompt, plans, acceptance items, history; git; `gh` (optional) |
| Loop | a loop | `loops/NNN-*/STEPS.md`, `PROGRESS.md`, `ITERATION-LOG.md`; the board |
| Milestones | the board | `board.py data --json` (read-only) |
| Attention | the project | everything above that needs the owner, worst first |
| Portfolio | the project | every open feature and loop |
| Ship | the project | `CHANGELOG.md` headings, git tags, `gh release list`, shipped features |

## Deckosaurus

Optional; nothing depends on it. With the `deckosaurus` output on, a dashboard is written as a Deckosaurus HTML
widget:
- `<widgets>/<name>.widget.json`: `{"title", "icon", "size", "sources": {"/d": "file:data/<name>.json"}}`;
- the page, the same renderer;
- `<widgets>/data/<name>.json`: the dashboard's data, rewritten in place on every refresh.

In the widget, the page reads `window.deckosaurus.data["/d"]` and redraws on `deckosaurus:data`. Without
Deckosaurus it falls back to its own embedded copy. It's removed at ship.
