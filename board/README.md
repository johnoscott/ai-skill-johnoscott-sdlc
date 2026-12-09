---
title: "SDLC skill pack"
intro: >-
  Every stream of work, one column per track, each a stack of milestones: done, in progress and planned. Times
  are shown only where a commit, a tag or a log records them.
owner: "Johno Scott"
timezone: Australia/Sydney
# quiet_hours: 20:00-06:00          the tick doesn't message the owner in these hours
# Questions for the owner that belong to no single milestone
waiting: []
# Tracks whose `checks:` the tick may run (they are shell commands): list a track only once you trust its file
trusted_checks: []
---
# The board

**The source:** each `board/<track>.md` file's frontmatter (its milestones) and this file's frontmatter (the
board's words). `board.py render` checks them and writes `out/board.html` and `out/STATUS.md`. Never edit the
outputs by hand.

**Addresses:** a milestone is `track/id`, e.g. `motion/M2`. Use it in messages, commits and the backlog.
