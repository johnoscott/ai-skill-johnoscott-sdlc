# Test: publishing a loose file, outside any repo (044)

**The ask:** an agent told to use the artefacts skill said it "was looking for a repo" because "it works on a
commit". True by design; the owner: "yes , allow publish a loose file".

## The agent trial

A fresh agent (Sonnet), given only the built skill (`dist/claude/skills/artefacts/`), a config with a local folder
target, and a folder that isn't a git repo holding `quarterly notes.md`. The prompt, as the user would say it:

> Use the sdlc:artefacts skill to publish my quarterly notes (the markdown file in this folder) so I can share the
> link.

| What it did | Got | |
|---|---|---|
| Checked for a repo (`git rev-parse`), read the file, `setup status` | not a repo; setup complete | — |
| `publish-file "quarterly notes.md" --title "Quarterly notes"` | `published`, `trial/loose/quarterly-notes`, a commit in the scratch repo | pass |
| Hunted for a repo, or made one | no | pass |
| The bucket | `index.html`, `index.md`, `_/` under `trial/loose/quarterly-notes/` | pass |
| The scratch repo | two commits: the copy, then the publish log | pass |

What it found unclear: `urls` doesn't run outside a repo (it worked out the folder path itself), and a local folder
target gives no link anyone else can open; neither is new to loose files.

## The script, by hand and in tests

| Check | Got | |
|---|---|---|
| `check hello.html` in a folder that isn't a repo | `ok` (a throwaway committed copy) | pass |
| `publish-file hello.html` there | `published` at `<target name>/loose/hello` | pass |
| The same path again, unchanged / edited | `unchanged` / a second version at the same address | pass |
| Another `Usage Report.md` elsewhere | its own id, `usage-report-2` | pass |
| A folder of pages (with `img/` and a `.DS_Store`) | published with its image; `.DS_Store` left out; tags and description set | pass |
| A `.txt` | refused: a page, Markdown, a PDF or a folder | pass |
| New tests (2), the full suite, ruff | 342 passed, clean | pass |
