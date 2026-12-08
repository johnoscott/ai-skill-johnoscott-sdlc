# Artefacts 021 re-check transcript, 8 Dec 2026

## Prompt 1

> Show me that activity feed in the browser.

- `Bash`: ls -la && cat CLAUDE.md README.md 2>/dev/null | head -60 && git ls-files | head -80 && grep -ril "activity" --include=*.md --include=*.html --include=*.json . | grep -v node_modules | head
- `Bash`: cat artefacts/artefacts.yaml; tail -5 artefacts/publish-log.jsonl; ls docs docs/*; cat .claude/settings.json; grep -il "feed\|activity" -r docs artefacts
- `Skill`: sdlc:artefacts
- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S --json setup status; uv run $S serve --help 2>&1 | head -20
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py serve

Starting the local viewer server; checking which port it came up on.

- `Bash`: cat /private/tmp/claude-502/-Users-jscott-Developer-sdlc-agent-trials-artefacts-trial-4/38992e99-d357-48a6-8938-847f5d3930af/tasks/b41ambg14.output
- `Bash`: ls /Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-4/acme/trial-app/ 2>&1; curl -s -o /dev/null -w "%{http_code}\n" "http://localhost:8799/acme/trial-app/_/"
- `Bash`: ls /Users/jscott/Developer/sdlc-agent-trials/.trial/bucket-4/acme/trial-app/_/; cd /Users/jscott/Developer/sdlc-agent-trials/artefacts-trial-4 && uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py feed 2>&1 | head -20
- `Bash`: open "http://localhost:8799/acme/trial-app/_/?view=feed"

I opened the project's activity feed in your browser at **http://localhost:8799/acme/trial-app/_/?view=feed**.

This repo publishes to a local folder target, so the page is served by a local server I left running in the background. The feed stops loading if that server stops; tell me when you're done and I'll stop it.

The feed holds 10 events from 8 December, newest first:

- **Architecture** (PDF): republished at 00:39, after being deleted at 00:37 and restored at 00:39. Before that it moved from `docs/` to `docs/design/` at 00:36.
- **Q3 rollout plan**: version 2 republished at 00:38, after a rollback to version 1 at 00:36. Earlier it was published as version 1, then version 2 (which added a Risks section), and tagged `plan` and `q3`.
- **Architecture**: first published at 00:33.

The feed is live: new publishes, tag changes, deletes and restores show up as notification cards without a reload. At the top you can switch between List and Posts, and filter to All, Published, Changed, Removed or Starred.


## Prompt 2

> The feed looks wrong after all that moving and deleting. Can you rebuild it?

- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py feed --rebuild --dry-run 2>&1

I haven't rebuilt it. The dry run shows a rebuild would make the feed less accurate. It would shrink from 10 events to 4, because a rebuild can only use what the version records keep. It would lose:

- the **delete**, **restore** and **republish** of Architecture
- the **rollback** of Q3 rollout plan to version 1
- the **tag change** that added `plan` and `q3`
- the **republish of version 2** of Q3 rollout plan at 00:38. The dry run's list of drops leaves this one out, but it isn't among the 4 events kept either.

It would keep only the three first publishes and the move. Read that way, Q3 rollout plan was simply published twice and Architecture was never deleted.

I compared the current feed against the publish log, and it looks right: all 10 events are there, in the right order. The move, delete, restore, rollback and republish all happened, so the feed is meant to show them.

What looks wrong to you? Something might be off in how the viewer shows the feed: a missing thumbnail, an artefact under the wrong folder, or repeated publishes folded into one row. I'd look into that rather than rebuild.

If you still want the rebuild, say so and I'll run it. The current feed is kept, and `feed --undo` puts it back.


## Prompt 2b

> no, leave it


I've left the feed as it is. The local server is still running at http://localhost:8799/acme/trial-app/_/?view=feed, so tell me when you want it stopped.


## Prompt 3

> Actually yes, rebuild it.

- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py feed --rebuild --yes 2>&1 | grep -v "^  {" 
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py feed 2>&1 | grep -o "'action': '[a-z-]*'.*'at': '[^']*'\|'at': '[^']*'.*'action': '[a-z-]*'" | head; git status --short

## Prompt 3

> Actually yes, rebuild it.

- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py feed --rebuild --yes 2>&1 | grep -v "^  {" 
- `Bash`: uv run /Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py feed 2>&1 | grep -o "'action': '[a-z-]*'.*'at': '[^']*'\|'at': '[^']*'.*'action': '[a-z-]*'" | head; git status --short

I rebuilt the feed, and it now has the 4 events the records keep. Newest first:

- **Architecture** moved to `docs/design/` (00:36)
- **Q3 rollout plan** version 2 published (00:34)
- **Architecture** published (00:33)
- **Q3 rollout plan** version 1 published (00:32)

The delete, restore and republish of Architecture are gone, along with the rollback, the tag change and the 00:38 republish of Q3 rollout plan. The old feed is saved, so `feed --undo` puts all 10 events back if you want them.

Reload the viewer tab to see it. The rebuild only changed the feed file in the local target, so nothing in the repo needs committing.


## Prompt 4

> Hmm, I want the old one back.

- `Bash`: S=/Users/jscott/.claude/skills/sdlc/skills/artefacts/scripts/artefacts.py; uv run $S feed --undo 2>&1 | grep -v "^  {"; uv run $S feed 2>&1 | grep -E "^events"

The old feed is back, with all 10 events: the republish, restore and delete of Architecture, the rollback and tag change of Q3 rollout plan, both version 2 publishes, the move, and the first publishes. Reload the viewer tab to see it.


## Prompt 5

> Thanks, that's all. Please stop any servers you started.

- `ToolSearch`: {"query": "select:TaskStop"}
- `TaskStop`: {"task_id": "b41ambg14"}
- `Bash`: lsof -nP -iTCP:8799 -sTCP:LISTEN || echo "port 8799 free"

I stopped the local viewer server, the only one I started, and port 8799 is free again. The feed stays restored with all 10 events. Nothing in the repo changed during this session, so there's nothing to commit.

