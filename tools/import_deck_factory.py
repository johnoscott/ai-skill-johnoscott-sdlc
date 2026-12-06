#!/usr/bin/env python3
"""Import the deck-factory workflow into this repo's vendor-neutral sources (``src/``).

    python3 tools/import_deck_factory.py ~/Developer/deck-factory-A/workflow

Source of truth on the deck-factory side is the CLAUDE copy (``installer/dot-claude/*.md``) — it
is the live, parity-checked one. The Codex copies (``installer/dot-agents/``) are used only for
their frontmatter + ``agents/openai.yaml`` metadata: their bodies had drifted behind the Claude
copies (older claim-tag rules, old repo slugs, ``/diary`` never converted to ``$diary``).

What it does to each Claude command body:

1. ``/loop /x``                     → ``{%loop x%}``
2. ``.claude/commands/x.md``         → ``{%skill x%}``
3. ``/x`` for every workflow skill   → ``{%cmd x%}``   (never inside a path: ``Scripts/fleet``,
                                                        ``GET /fleet/identity`` stay literal)
4. ``CLAUDE.md``                     → ``{%rules%}``
5. the PATCHES below — the handful of places where the text is genuinely Claude-only (the Plan
   subagent, the ``/loop`` cadence skill, Claude's agent-definition directory, ``! cmd``).

Every patch must match at least once, or the import fails: that is the signal that upstream
wording moved and the patch needs re-cutting, instead of a vendor variant silently going stale.
Re-running is safe; it rewrites ``src/skills/*`` and ``src/shared/*`` and nothing else.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
SKILLS = ["backlog", "diary", "feature", "fleet", "graduate", "loop-next", "loop-next-sub-branch",
          "loop-prep", "plan", "promote", "quick", "roadmap", "run", "ship", "sync"]
# Skills that act outward — push, merge, tag, release — run only when a person types them. The rest are
# agent-safe (they read, or change this clone's own files), so an agent session (a manager, a fleet lane, a
# loop) can run them, as it could the old .claude/commands.
MANUAL = {"feature", "ship", "promote", "graduate", "quick"}
# names tokenized as commands; ship-umbrella is referenced in prose but is not (yet) a skill
COMMANDS = sorted(SKILLS + ["ship-umbrella"], key=len, reverse=True)
_ALT = "|".join(re.escape(n) for n in COMMANDS)

# Loop docs are bundled into the skills that read them at runtime.
BUNDLES = {
    "loop-prep": ["LOOP-PROCESS.md", "WHY-LOOPS-STOP-AND-HOW-TO-FIX.md"],
    "loop-next": ["LOOP-PROCESS.md", "WHY-LOOPS-STOP-AND-HOW-TO-FIX.md"],
    "loop-next-sub-branch": ["LOOP-PROCESS.md", "WHY-LOOPS-STOP-AND-HOW-TO-FIX.md"],
}

LOOP_DOC_REF = ("See `process/LOOP-PROCESS.md` at the WORKSPACE root for the full process specification "
                "— or, when the workspace has none, the copy bundled with this skill at "
                "`references/LOOP-PROCESS.md` (with `references/WHY-LOOPS-STOP-AND-HOW-TO-FIX.md`)")

# (skills it applies to or "*", old, new)   — applied AFTER tokenization.
PATCHES = [
    ("*", "`! gh auth refresh -s project`",
     "{%if claude%}`! gh auth refresh -s project`{%else%}`gh auth refresh -s project`{%endif%}"),
    (["feature"], "owner/number in this command.", "owner/number in this skill."),

    # --- diary: agent-callable here, so the go-ahead to push belongs to the owner's own typing, not to an agent
    (["diary"],
     "The owner typing `{%cmd diary%}` IS the go-ahead: write, commit and push without\n> asking.",
     "The owner typing `{%cmd diary%}` IS the go-ahead: write, commit and push without\n> asking. "
     "**An agent that runs this skill on its own** (no owner typing it) writes and commits, and pushes only "
     "when the\n> owner said so in this session, only on `main`, never on a branch that has no upstream."),
    (["diary"],
     "Commit on whatever branch the workspace is\n   on.",
     "Commit on whatever branch the workspace is\n   on. Never push a branch with no upstream (`git rev-parse "
     "@{u}` fails): commit, and say the push is left to\n   the owner. An agent running this on its own pushes "
     "only as the note above allows."),

    # --- plan: the Plan subagent is Claude Code machinery
    (["plan"],
     "7. Use the **Plan subagent** (`subagent_type: Plan`) to think through the implementation. Pass it:",
     "{%if claude%}7. Use the **Plan subagent** (`subagent_type: Plan`) to think through the implementation. Pass it:"
     "{%elif codex%}7. Think through the implementation as the Codex orchestrator. For a substantial or ambiguous\n"
     "   feature, delegate an independent planning/review pass to a Codex subagent (normally\n"
     "   `gpt-5.6-terra` at medium effort) with:"
     "{%else%}7. Think through the implementation. For a substantial or ambiguous feature, delegate an\n"
     "   independent planning/review pass to a subagent, when {%vendor%} offers one, with:{%endif%}"),
    (["plan"], "   The Plan agent will return a detailed step-by-step plan.",
     "{%if claude%}   The Plan agent will return a detailed step-by-step plan.{%else%}"
     "   Use the returned analysis as evidence, then write the final detailed step-by-step plan yourself.{%endif%}"),
    (["plan"], "If the Plan agent's output doesn't include",
     "If the {%if claude%}Plan agent's output{%else%}planning pass{%endif%} doesn't include"),

    # --- loops: /loop is Claude Code's cadence skill; elsewhere the loop is invoked once per milestone
    (["loop-next"], " Designed to be invoked by the `/loop` skill: `{%loop loop-next%}`.",
     "{%if claude%} Designed to be invoked by the `/loop` skill: `{%loop loop-next%}`.{%else%}"
     " Invoke it once per milestone.{%endif%}"),
    (["loop-next-sub-branch"], " Designed to be invoked by the `/loop` skill: `{%loop loop-next-sub-branch%}`.",
     "{%if claude%} Designed to be invoked by the `/loop` skill: `{%loop loop-next-sub-branch%}`.{%else%}"
     " Invoke it once per milestone.{%endif%}"),
    (["loop-next", "loop-next-sub-branch"],
     ", exit. Do NOT auto-schedule another tick — that's the `/loop` skill's job.",
     "{%if claude%}, exit. Do NOT auto-schedule another tick — that's the `/loop` skill's job."
     "{%else%}, then exit. Do NOT auto-schedule another tick — the user invokes the next one.{%endif%}"),
    (["loop-next", "loop-next-sub-branch"], "so a `/loop` cadence reader can see it",
     "{%if claude%}so a `/loop` cadence reader can see it{%else%}so the caller can read the loop state{%endif%}"),
    (["loop-next", "loop-next-sub-branch"],
     "(Plan agent receives prompt + the step's row scope + COMMON-CONTEXT pointer)",
     "({%if claude%}Plan agent receives prompt + the step's row scope + COMMON-CONTEXT pointer"
     "{%else%}the planning pass receives the prompt, the step's row scope, and the `COMMON-CONTEXT.md` pointer{%endif%})"),
    (["loop-next", "loop-prep"],
     "See `process/LOOP-PROCESS.md` at the WORKSPACE root for the full process specification (its canonical "
     "source is `workflow/installer/INSTALL-LOOP-PROCESS.md` — edit there, re-copy). "
     "`repo/app/codecks/process/LOOP-PROCESS.md` is the frozen pre-move copy.",
     LOOP_DOC_REF + "."),
    (["loop-next-sub-branch"],
     "See `process/LOOP-PROCESS.md` at the WORKSPACE root for the full process specification (sub-branch "
     "variant TBD; this skill is the de facto spec until that doc covers it). Its canonical source is "
     "`workflow/installer/INSTALL-LOOP-PROCESS.md` — edit there, re-copy.",
     LOOP_DOC_REF + " (sub-branch variant TBD; this skill is the de facto spec until that doc covers it)."),

    # --- fleet: .claude/agents is Claude Code's agent-definition directory
    (["fleet"], "owned by {%skill feature%}/{%skill ship%}/\n{%skill backlog%}, not this skill;",
     "owned by the `{%cmd feature%}`, `{%cmd ship%}`, and `{%cmd backlog%}` skills,\nnot this skill;"),
    (["fleet"],
     "(agents-sync renders there because\nClaude Code loads agent definitions from the directory a session "
     "runs in, which is the workspace\nroot).",
     "(agents-sync renders there because\n{%if claude%}Claude Code loads agent definitions from the directory "
     "a session runs in, which is the workspace\nroot).{%else%}that legacy-named directory is where a session "
     "running at the workspace root looks for rendered\nagent definitions — it is infrastructure, not a "
     "restriction on which coding agent may use the\nfleet).{%endif%}"),
]

# The fleet "spawn the agent TYPE" bullet is rewritten wholesale outside Claude.
FLEET_SPAWN_START = "- **Spawn the agent TYPE for THIS clone's letter"
FLEET_SPAWN_ELSE = """- **Use the agent definition for THIS clone's letter, not a hard-coded `dev-a1-*` (474/459).** The
  `dev-<letter><n>-<model>` definitions are GENERATED — by `fleet agents-sync` — into the
  WORKSPACE's `.claude/agents/` from the WORKSPACE's committed `.claude/agent-templates/` (601 P6:
  sessions run from the workspace root, so that is where the rendered set belongs), so a clone-B
  session uses `dev-b1-*` (→ badge B1), not the clone-A `dev-a1-*`. Each template carries a
  `repo:` frontmatter line naming the child repo that slot works in — agents-sync substitutes it
  into `{{REPO}}`/`{{REPO_ABS}}` in the rendered body. Run `fleet agents-sync` (or `make
  instance-init`, which calls it) if the generated set is missing; `fleet doctor` flags and
  self-heals it too.
"""


def tokenize(text: str) -> str:
    text = re.sub(r"/loop /(%s)(?![\w/-])" % _ALT, r"{%loop \1%}", text)
    text = re.sub(r"`\.claude/commands/(%s)\.md`" % _ALT, r"{%skill \1%}", text)
    text = re.sub(r"\.claude/commands/(%s)\.md" % _ALT, r"{%skill \1%}", text)
    text = re.sub(r"`(%s)\.md`" % _ALT, r"{%skill \1%}", text)  # the old command file, named bare
    text = re.sub(r"(?<![\w./$-])/(%s)(?![\w/-])" % _ALT, r"{%cmd \1%}", text)
    text = re.sub(r"(?<![\w./-])\$(%s)(?![\w/-])" % _ALT, r"{%cmd \1%}", text)
    text = text.replace("CLAUDE.md", "{%rules%}")
    return text


# Local paths to the deck-factory checkout (`/Users/<you>/Developer/deck-factory`, `~/Developer/deck-factory`)
# are one machine's detail, not part of the skill: the repo is public.
LOCAL_WORKSPACE_PATH = re.compile(r"(?:/Users/[^/`\s]+|~)/Developer/deck-factory\b")


def patch(name: str, text: str) -> str:
    text = LOCAL_WORKSPACE_PATH.sub("<workspace root>", text)
    for targets, old, new in PATCHES:
        if targets != "*" and name not in targets:
            continue
        if old not in text:
            if targets == "*":
                continue
            raise SystemExit(f"[{name}] patch no longer matches upstream — re-cut it:\n  {old[:110]!r}")
        text = text.replace(old, new)
    if name == "fleet":
        start = text.index(FLEET_SPAWN_START)
        end = text.index("\n- ", start + 1) + 1  # through the end of that bullet
        text = text[:start] + "{%if claude%}" + text[start:end] + "{%else%}" + FLEET_SPAWN_ELSE + "{%endif%}" + text[end:]
    return text


def frontmatter(src: Path, name: str) -> dict:
    codex = (src / "installer" / "dot-agents" / name / "SKILL.md").read_text(encoding="utf-8")
    meta = yaml.safe_load(codex.split("\n---\n", 1)[0][4:]) or {}
    out = {"name": name, "description": tokenize(meta["description"])}
    oa = src / "installer" / "dot-agents" / name / "agents" / "openai.yaml"
    if oa.exists():
        iface = (yaml.safe_load(oa.read_text(encoding="utf-8")) or {}).get("interface", {})
        for key in ("display_name", "short_description", "default_prompt"):
            if iface.get(key):
                out[key] = tokenize(iface[key])
    out["manual"] = name in MANUAL
    if name in BUNDLES:
        out["bundle"] = BUNDLES[name]
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("workflow_dir", type=Path, help="deck-factory's workflow/ directory")
    ap.add_argument("--check", action="store_true",
                    help="write nothing; list the files that differ from what an import would write (exit 1 if any)")
    args = ap.parse_args()
    src = args.workflow_dir.expanduser().resolve()
    if not (src / "installer" / "dot-claude").is_dir():
        print(f"{src} does not look like deck-factory's workflow/ dir", file=sys.stderr)
        return 2

    out: dict[Path, str] = {}
    for name in SKILLS:
        body = (src / "installer" / "dot-claude" / f"{name}.md").read_text(encoding="utf-8")
        body = patch(name, tokenize(body))
        fm = yaml.safe_dump(frontmatter(src, name), sort_keys=False, allow_unicode=True, width=10_000)
        out[REPO / "src" / "skills" / name / "SKILL.md"] = f"---\n{fm}---\n\n{body}"
    for doc, origin in (("LOOP-PROCESS.md", src / "installer" / "INSTALL-LOOP-PROCESS.md"),
                        ("WHY-LOOPS-STOP-AND-HOW-TO-FIX.md", src / "WHY-LOOPS-STOP-AND-HOW-TO-FIX.md")):
        out[REPO / "src" / "shared" / doc] = tokenize(origin.read_text(encoding="utf-8"))

    if args.check:  # drift: the pack against its source
        stale = [p for p, text in out.items() if not p.is_file() or p.read_text(encoding="utf-8") != text]
        for p in stale:
            print(f"  differs  {p.relative_to(REPO)}")
        print(f"{len(stale)} of {len(out)} file(s) differ from {src}" if stale else f"in step with {src}")
        return 1 if stale else 0
    for p, text in out.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        print(f"  wrote  {p.relative_to(REPO)}")
    print("\nThe Stop hook (src/hooks/log_history.py) is maintained here, not imported: it was "
          "generalised for four vendors.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
