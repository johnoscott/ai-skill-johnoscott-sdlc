#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6", "ruamel.yaml>=0.18"]
# ///
"""The board: work tracks, each a stack of milestones (done, in progress, planned), kept as markdown under git.

Source of truth: board/README.md's frontmatter (the board's title, intro, owner, timezone, quiet hours, questions
that belong to no milestone, and which tracks' checks may run) and one board/<slug>.md per track, whose frontmatter
holds the track and its milestones; the markdown body is the track's notes, for people. Generated, never edited:
  board/out/board.html   the page (publish it with the artefacts skill)
  board/out/STATUS.md    the same facts as text, for terminals and git history

  board.py init [--title T] [--owner NAME] [--timezone Area/City]
  board.py migrate DIR [--owner NAME] [--timezone Area/City] [--move]
                                         bring an older tracks folder (tracks/*.md, loop/) into board/
  board.py check                         exit 1 on any problem
  board.py render                        check, then write board/out/ (only when something changed)
  board.py status                        what's in progress and what's waiting on the owner
  board.py track SLUG "Name" [--owner …] add a track
  board.py add SLUG/ID "Name" [--status next|now|done] [--feature N] [--verify owner] [--note …]
  board.py move SLUG/ID now|done|next [--source "commit abc1234"] [--at ISO] [--feature N]
  board.py item SLUG/ID "text" [d|n|t]   add a checklist item, or change its mark
  board.py wait SLUG/ID "question"       a question for the owner;  unwait SLUG/ID N|"text"
  board.py note SLUG/ID "text"
  board.py feature-done N --source "merge abc1234"   every milestone linked to feature N → done
  board.py checks                        run the trusted tracks' checks (board/README.md trusted_checks)

The rules (each one is a mistake that has been made by hand):
  - status is done, now (in progress) or next (planned);
  - a start or end time names the record it came from (start_source, end_source: a commit, a tag, a log, a
    report) and carries a time zone; times are never estimated, and not in the future; an end is not before its start;
  - only a done milestone has an end; a done milestone with a start has an end;
  - checklist items are [mark, text] with mark d (done), n (in progress) or t (to do); a done milestone has none unfinished;
  - waiting holds questions for the owner, on the milestone they belong to;
  - a milestone's id (M3, M4.5, M4.1-3) is unique in its track, so it can be named by address: motion/M2;
  - feature: N must name a feature folder, changes/N-*/ (or an archived one).
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import io
import json
import re
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "board_template.html"
STATUSES = {"done": "Done", "now": "In progress", "next": "Planned"}
MARKS = {"d", "n", "t"}
MILESTONE_KEYS = {"id", "verify", "by", "name", "status", "note", "start", "start_source", "end", "end_source", "items",
                  "waiting", "feature", "checks"}
TRACK_KEYS = {"track", "slug", "order", "owner", "workers", "milestones", "checks"}
BOARD_KEYS = {"title", "intro", "foot", "owner", "timezone", "quiet_hours", "waiting", "trusted_checks"}
VENDORS = {"claude", "antigravity", "gemini", "grok", "openai", "cursor", "human", "other"}
WORKER_KEYS = {"name", "vendor", "where", "role", "delegates"}
SLUG = re.compile(r"^[a-z][a-z0-9-]*$")
MID = re.compile(r"^M\d+(?:\.\d+)?(?:-(?:M?\d+)(?:\.\d+)?)?$")
FRONT = re.compile(r"\A---\n(.*?)\n---\n?(.*)\Z", re.S)
QUIET = re.compile(r"^([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-3]):[0-5]\d$")


class Fail(Exception):
    pass


# ----------------------------------------------------------------- where


def ledger_root(start: Path) -> Path:
    """The workspace root (nearest workspace.yaml), else the git toplevel, else the directory itself."""
    start = start.resolve()
    for d in (start, *start.parents):
        if (d / "workspace.yaml").is_file():
            return d
    proc = subprocess.run(["git", "-C", str(start), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return Path(proc.stdout.strip()) if proc.returncode == 0 and proc.stdout.strip() else start


# ----------------------------------------------------------------- reading (PyYAML; times stay text)


class _Loader(yaml.SafeLoader):
    """Timestamps stay text, so a zone-less time can be refused rather than silently read as UTC."""


_Loader.add_constructor("tag:yaml.org,2002:timestamp", lambda loader, node: loader.construct_scalar(node))


def front(path: Path) -> tuple[dict | None, str]:
    text = path.read_text(encoding="utf-8")
    m = FRONT.match(text)
    if not m:
        return None, text
    return (yaml.load(m.group(1), Loader=_Loader) or {}), m.group(2)


class Problems(list):
    def add(self, where: str, msg: str) -> None:
        self.append(f"{where}: {msg}")


def iso(t: dt.datetime) -> str:
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def dur(seconds: float) -> str:
    m = max(0, round(seconds / 60))
    h, m = divmod(m, 60)
    return (f"{h} h " if h else "") + f"{m} min"


def parse_time(raw) -> dt.datetime | None:
    try:
        t = dt.datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else None


def check_time(p: Problems, where: str, m: dict, key: str, now: dt.datetime) -> dt.datetime | None:
    if key not in m:
        if f"{key}_source" in m:
            p.add(where, f"{key}_source without {key}")
        return None
    t = parse_time(m[key])
    if t is None:
        p.add(where, f"{key} must be an ISO time with a zone, e.g. 2026-11-24T04:51:00Z (got {m[key]!r})")
        return None
    m[key] = t
    if not str(m.get(f"{key}_source", "")).strip():
        p.add(where, f"{key} has no {key}_source: say which commit, tag, log or report recorded it")
    if t > now + dt.timedelta(minutes=5):
        p.add(where, f"{key} {iso(t)} is in the future")
    return t


def feature_exists(root: Path, n) -> bool:
    num = str(n).zfill(3)
    changes = root / "changes"
    # live (changes/NNN-*), or archived by the ledger (changes/000-ARCHIVED/<range>/NNN-*)
    return changes.is_dir() and any(any(changes.glob(g)) for g in (f"{num}-*", f"*/{num}-*", f"*/*/{num}-*"))


def load(root: Path, now: dt.datetime) -> tuple[dict, list[dict], Problems]:
    bdir = root / "board"
    p = Problems()
    if not (bdir / "README.md").is_file():
        raise Fail(f"no board here ({bdir}/README.md) — run `board.py init`")
    board, _ = front(bdir / "README.md")
    board = board or {}
    for k in set(board) - BOARD_KEYS:
        p.add("README.md frontmatter", f"unknown key {k!r}")
    for k in ("title", "intro", "owner"):
        if not str(board.get(k, "")).strip():
            p.add("README.md frontmatter", f"missing {k}")
    try:
        ZoneInfo(str(board.get("timezone") or "UTC"))
    except (ZoneInfoNotFoundError, ValueError):
        p.add("README.md frontmatter", f"timezone {board.get('timezone')!r} is not a timezone name (e.g. Europe/London)")
    if board.get("quiet_hours") and not QUIET.match(str(board["quiet_hours"])):
        p.add("README.md frontmatter", "quiet_hours must look like 20:00-06:00")
    trusted = board.get("trusted_checks") or []
    if not isinstance(trusted, list):
        p.add("README.md frontmatter", "trusted_checks must be a list of track slugs")
        trusted = []

    tracks = []
    for f in sorted(bdir.glob("*.md")):
        if f.name == "README.md":
            continue
        where = f.name
        try:
            t, body = front(f)
        except yaml.YAMLError as e:
            p.add(where, f"frontmatter is not valid YAML: {e}")
            continue
        if t is None or "track" not in t:
            continue  # a plain note, not a track
        for k in set(t) - TRACK_KEYS:
            p.add(where, f"unknown frontmatter key {k!r}")
        for k in ("track", "owner"):
            if not str(t.get(k, "")).strip():
                p.add(where, f"missing {k}")
        if t.get("slug") != f.stem or not SLUG.match(str(t.get("slug", ""))):
            p.add(where, f"slug must be the file's name, {f.stem!r} (lower case, digits and hyphens)")
        if not isinstance(t.get("order"), int):
            p.add(where, "order must be a whole number (its place on the board)")
        _check_checks(p, where, t.get("checks"))

        def check_workers(ws, wh):
            if not isinstance(ws, list):
                p.add(wh, "workers must be a list")
                return
            for w in ws:
                if not isinstance(w, dict):
                    p.add(wh, f"a worker must be a mapping (got {w!r})")
                    continue
                for k in set(w) - WORKER_KEYS:
                    p.add(wh, f"worker {w.get('name', '?')}: unknown key {k!r} (a comma in an unquoted value splits it)")
                if not str(w.get("name", "")).strip():
                    p.add(wh, "a worker has no name")
                if w.get("vendor") not in VENDORS:
                    p.add(wh, f"worker {w.get('name', '?')}: vendor must be one of {', '.join(sorted(VENDORS))}")
                if "delegates" in w:
                    check_workers(w["delegates"], f"{wh} → {w.get('name', '?')}")
        check_workers(t.get("workers") or [], where)

        ms = t.get("milestones") or []
        if not ms:
            p.add(where, "no milestones")
        seen: set[str] = set()
        for i, m in enumerate(ms, 1):
            mw = f"{where} milestone {i} ({m.get('id') or m.get('name', '?')})"
            if "id" in m:
                mid = str(m["id"])
                if not MID.match(mid):
                    p.add(mw, f"id {mid!r} should look like M3, M4.5 or M4.1-3 (or leave it out)")
                if mid in seen:
                    p.add(mw, f"id {mid!r} is used twice in this track")
                seen.add(mid)
            for k in set(m) - MILESTONE_KEYS:
                p.add(mw, f"unknown key {k!r}")
            if not str(m.get("name", "")).strip():
                p.add(mw, "missing name")
            if m.get("verify", "auto") not in ("auto", "owner"):
                p.add(mw, "verify must be auto (checkable without the owner) or owner (needs their eyes)")
            st = m.get("status")
            if st not in STATUSES:
                p.add(mw, f"status must be one of {', '.join(STATUSES)} (got {st!r})")
            start = check_time(p, mw, m, "start", now)
            end = check_time(p, mw, m, "end", now)
            if end and st != "done":
                p.add(mw, "only a done milestone has an end")
            if st == "done" and start and not end:
                p.add(mw, "done with a start but no end")
            if start and end and end < start:
                p.add(mw, "ends before it starts")
            for j, it in enumerate(m.get("items") or [], 1):
                if not (isinstance(it, list) and len(it) == 2 and it[0] in MARKS and isinstance(it[1], str) and it[1].strip()):
                    p.add(mw, f"item {j} must be [d|n|t, text] (got {it!r})")
                elif st == "done" and it[0] != "d":
                    p.add(mw, f"done, but item {j} is not done: {it[1]!r}")
            w = m.get("waiting") or []
            if not (isinstance(w, list) and all(isinstance(q, str) and q.strip() for q in w)):
                p.add(mw, "waiting must be a list of questions")
            if "feature" in m:
                if not re.fullmatch(r"\d{1,4}", str(m["feature"])):
                    p.add(mw, f"feature must be a feature number (got {m['feature']!r})")
                elif not feature_exists(root, m["feature"]):
                    p.add(mw, f"feature {m['feature']} has no folder under changes/")
            _check_checks(p, mw, m.get("checks"))
        tracks.append({"file": f.name, "slug": t.get("slug", f.stem), "name": t.get("track", ""),
                       "owner": t.get("owner", ""), "order": t.get("order", 0), "milestones": ms, "notes": body,
                       "workers": t.get("workers") or [], "checks": t.get("checks") or []})
    for s in trusted:
        if not any(t["slug"] == s for t in tracks):
            p.add("README.md frontmatter", f"trusted_checks names {s!r}, which is not a track")
    tracks.sort(key=lambda t: (t["order"], t["file"]))
    return board, tracks, p


def _check_checks(p: Problems, where: str, checks) -> None:
    if checks is not None and not (isinstance(checks, list) and all(isinstance(c, str) and c.strip() for c in checks)):
        p.add(where, "checks must be a list of shell commands")


# ----------------------------------------------------------------- rendering


def page_data(board: dict, tracks: list[dict]) -> dict:
    out = []
    for t in tracks:
        ms = []
        for m in t["milestones"]:
            d = {"name": m["name"], "status": m["status"], "note": m.get("note", "")}
            if "id" in m:
                d["id"] = str(m["id"])
                d["address"] = f"{t['slug']}/{m['id']}"
            for k in ("start", "end"):
                if k in m:
                    d[k] = iso(m[k])
            for k in ("items", "waiting", "by", "feature"):
                if m.get(k):
                    d[k] = m[k]
            if m.get("verify") == "owner":
                d["verify"] = "owner"
            ms.append(d)
        out.append({"name": t["name"], "slug": t["slug"], "owner": t["owner"], "workers": t["workers"], "ms": ms})
    return {"tracks": out, "waiting": board.get("waiting") or [], "owner": board.get("owner", ""),
            "timezone": board.get("timezone") or "UTC"}


def zone(board: dict) -> ZoneInfo:
    return ZoneInfo(str(board.get("timezone") or "UTC"))


def local(t: dt.datetime, z: ZoneInfo) -> str:
    return t.astimezone(z).strftime("%-d %b %H:%M")


def render_html(board: dict, tracks: list[dict], now: dt.datetime, source: str) -> str:
    z = zone(board)
    data = json.dumps(page_data(board, tracks), ensure_ascii=False).replace("</", "<\\/")
    return (TEMPLATE.read_text(encoding="utf-8")
            .replace("/*@DATA@*/null", data)
            .replace("@TITLE@", html.escape(str(board["title"])))
            .replace("@INTRO@", html.escape(str(board["intro"])))
            .replace("@FOOT@", html.escape(str(board.get("foot") or "")))
            .replace("@SOURCE@", html.escape(source))
            .replace("@UPDATED@", now.astimezone(z).strftime("%-d %b %Y, %H:%M %Z"))
            .replace("@UPDATED_ISO@", iso(now)))


def collect(board: dict, tracks: list[dict], now: dt.datetime) -> tuple[list[str], list[str]]:
    z = zone(board)
    waiting = list(board.get("waiting") or [])
    running = []
    for t in tracks:
        for m in t["milestones"]:
            addr = f"{t['slug']}/{m['id']}" if "id" in m else t["slug"]
            waiting += [f"`{addr}` {q}" for q in m.get("waiting") or []]
            if m["status"] == "now":
                since = f" (since {local(m['start'], z)}, {dur((now - m['start']).total_seconds())})" if "start" in m else ""
                running.append(f"`{addr}` {m['name']}{since}")
    return running, waiting


def render_status(board: dict, tracks: list[dict], now: dt.datetime) -> str:
    z = zone(board)
    owner = board.get("owner") or "the owner"
    running, waiting = collect(board, tracks, now)
    lines = [f"# {board['title']}: status", "",
             f"Generated {now.astimezone(z):%-d %b %Y %H:%M %Z} from the frontmatter of board/*.md. Do not edit.", "",
             "## In progress", *([f"- {r}" for r in running] or ["- nothing"]), "",
             f"## Waiting on {owner}", *([f"- {q}" for q in waiting] or ["- nothing"]), ""]
    for t in tracks:
        lines += [f"## {t['name']} (`{t['slug']}`)", f"_{t['owner']}_", ""]

        def wl(ws, depth=0):
            out = []
            for w in ws:
                where = f" `{w['where']}`" if w.get("where") else ""
                role = f" ({w['role']})" if w.get("role") else ""
                out.append(f"{'  ' * depth}- {w['name']} [{w['vendor']}]{where}{role}")
                out += wl(w.get("delegates") or [], depth + 1)
            return out
        if t["workers"]:
            lines += wl(t["workers"]) + [""]
        lines += [f"| Id | Milestone | Status | When ({now.astimezone(z):%Z}) | Note |", "|---|---|---|---|---|"]
        for m in t["milestones"]:
            when = ""
            if "start" in m and "end" in m:
                when = f"{local(m['start'], z)} → {local(m['end'], z)} ({dur((m['end'] - m['start']).total_seconds())})"
            elif "start" in m:
                when = f"since {local(m['start'], z)}"
            elif "end" in m:
                when = f"finished {local(m['end'], z)}"
            note = str(m.get("note", "")).replace("|", "\\|").replace("\n", " ")
            feat = f" (feature {m['feature']})" if m.get("feature") else ""
            lines.append(f"| {m.get('id', '')} | {m['name']}{feat} | {STATUSES[m['status']]} | {when} | {note} |")
        lines.append("")
    return "\n".join(lines)


_STAMP = re.compile(r"(Generated .*? from the frontmatter|Updated <b>.*?</b>|data-at=\"[^\"]*\"|\d+ h \d+ min|\d+ min)")


def _same(a: str, b: str) -> bool:
    """Equal apart from the generation time and running durations: then nothing changed."""
    return _STAMP.sub("", a) == _STAMP.sub("", b)


def source_name(root: Path) -> str:
    proc = subprocess.run(["git", "-C", str(root), "remote", "get-url", "origin"], capture_output=True, text=True)
    m = re.search(r"[:/]([^/:]+/[^/]+?)(?:\.git)?$", proc.stdout.strip()) if proc.returncode == 0 else None
    return m.group(1) if m else root.name


def render(root: Path, now: dt.datetime) -> dict:
    board, tracks, problems = load(root, now)
    if problems:
        raise Fail(f"{len(problems)} problem(s) in board/:\n  " + "\n  ".join(problems))
    out = root / "board" / "out"
    out.mkdir(exist_ok=True)
    written = []
    for name, text in (("board.html", render_html(board, tracks, now, source_name(root))),
                       ("STATUS.md", render_status(board, tracks, now))):
        f = out / name
        if f.is_file() and _same(f.read_text(encoding="utf-8"), text):
            continue
        f.write_text(text, encoding="utf-8")
        written.append(str(f.relative_to(root)))
    n = sum(len(t["milestones"]) for t in tracks)
    return {"tracks": len(tracks), "milestones": n, "written": written}


# ----------------------------------------------------------------- editing (ruamel: comments and layout kept)


def _rt():
    from ruamel.yaml import YAML
    y = YAML()
    y.preserve_quotes = True
    y.width = 120
    y.indent(mapping=2, sequence=2, offset=0)
    return y


def _q(text: str):
    from ruamel.yaml.scalarstring import SingleQuotedScalarString
    return SingleQuotedScalarString(text)


class TrackFile:
    def __init__(self, root: Path, slug: str):
        self.path = root / "board" / f"{slug}.md"
        if not self.path.is_file():
            raise Fail(f"no track {slug!r} (board/{slug}.md)")
        m = FRONT.match(self.path.read_text(encoding="utf-8"))
        if not m:
            raise Fail(f"{self.path} has no frontmatter")
        self.yaml = _rt()
        self.data = self.yaml.load(m.group(1))
        self.body = m.group(2)

    def milestone(self, mid: str):
        for m in self.data.get("milestones") or []:
            if str(m.get("id")) == mid:
                return m
        raise Fail(f"{self.path.stem}/{mid}: no such milestone (ids: "
                   + ", ".join(str(m.get("id")) for m in self.data.get("milestones") or []) + ")")

    def save(self) -> None:
        buf = io.StringIO()
        self.yaml.dump(self.data, buf)
        self.path.write_text(f"---\n{buf.getvalue().rstrip()}\n---\n{self.body}", encoding="utf-8")


def split_addr(addr: str) -> tuple[str, str]:
    if "/" not in addr:
        raise Fail(f"{addr!r}: a milestone address is track/id, e.g. motion/M2")
    slug, mid = addr.split("/", 1)
    return slug, mid


def commit_time(root: Path, source: str) -> dt.datetime | None:
    """The commit time of a commit named in the source (e.g. "commit a1b2c3d", "merge 9f8e7d6")."""
    for sha in re.findall(r"\b[0-9a-f]{7,40}\b", source or ""):
        proc = subprocess.run(["git", "-C", str(root), "show", "-s", "--format=%cI", sha], capture_output=True, text=True)
        if proc.returncode == 0 and proc.stdout.strip():
            return parse_time(proc.stdout.strip())
    return None


def record_time(root: Path, source: str | None, at: str | None, now: dt.datetime) -> tuple[str, str] | None:
    """(time, source) for a start or end, or None when there is no record (then no time is written)."""
    if not source:
        if at:
            raise Fail("--at needs --source: say which commit, tag, log or report recorded that time")
        return None
    if at:
        t = parse_time(at)
        if not t:
            raise Fail(f"--at {at!r} must be an ISO time with a zone")
    else:
        t = commit_time(root, source) or now
    if t > now + dt.timedelta(minutes=5):
        raise Fail(f"{iso(t)} is in the future")
    return iso(t), source


def cmd_move(root: Path, addr: str, to: str, source: str | None, at: str | None, feature: str | None,
             now: dt.datetime) -> dict:
    slug, mid = split_addr(addr)
    tf = TrackFile(root, slug)
    m = tf.milestone(mid)
    if to not in STATUSES:
        raise Fail(f"move to now, done or next (got {to!r})")
    if feature:
        if not feature_exists(root, feature):
            raise Fail(f"feature {feature} has no folder under changes/")
        m["feature"] = int(feature)
    rec = record_time(root, source, at, now)
    if to == "done":
        open_items = [it[1] for it in m.get("items") or [] if it[0] != "d"]
        if open_items:
            raise Fail(f"{addr} has unfinished items: " + "; ".join(open_items))
        if rec:
            m["end"], m["end_source"] = _q(rec[0]), rec[1]
        elif "start" in m:
            raise Fail(f"{addr} has a start, so done needs an end: pass --source (the record of when it finished)")
    else:
        for k in ("end", "end_source"):
            m.pop(k, None)
        if to == "now" and rec and "start" not in m:
            m["start"], m["start_source"] = _q(rec[0]), rec[1]
    m["status"] = to
    tf.save()
    return {"address": addr, "status": to, **({"time": rec[0], "source": rec[1]} if rec else {})}


def cmd_feature_done(root: Path, feature: str, source: str, at: str | None, now: dt.datetime) -> dict:
    done, skipped = [], []
    for f in sorted((root / "board").glob("*.md")):
        if f.name == "README.md":
            continue
        tf = TrackFile(root, f.stem)
        for m in tf.data.get("milestones") or []:
            if str(m.get("feature", "")) == str(int(feature)) and m.get("status") != "done":
                addr = f"{f.stem}/{m.get('id')}"
                try:
                    cmd_move(root, addr, "done", source, at, None, now)
                    done.append(addr)
                except Fail as exc:
                    skipped.append(f"{addr}: {exc}")
    return {"feature": int(feature), "done": done, "skipped": skipped}


def cmd_add(root: Path, addr: str, name: str, status: str, feature: str | None, verify: str | None,
            note: str | None) -> dict:
    slug, mid = split_addr(addr)
    if not MID.match(mid):
        raise Fail(f"id {mid!r} should look like M3, M4.5 or M4.1-3")
    tf = TrackFile(root, slug)
    if any(str(m.get("id")) == mid for m in tf.data.get("milestones") or []):
        raise Fail(f"{addr} already exists")
    if status == "done":
        raise Fail("add it as next or now, then `move … done --source …`, so its end comes from a record")
    from ruamel.yaml.comments import CommentedMap
    m = CommentedMap([("id", mid), ("name", name), ("status", status)])
    if feature:
        if not feature_exists(root, feature):
            raise Fail(f"feature {feature} has no folder under changes/")
        m["feature"] = int(feature)
    if verify:
        m["verify"] = verify
    if note:
        m["note"] = note
    tf.data.setdefault("milestones", []).append(m)
    tf.save()
    return {"added": addr}


def cmd_item(root: Path, addr: str, text: str, mark: str) -> dict:
    if mark not in MARKS:
        raise Fail("mark is d (done), n (in progress) or t (to do)")
    slug, mid = split_addr(addr)
    tf = TrackFile(root, slug)
    m = tf.milestone(mid)
    items = m.setdefault("items", [])
    for it in items:
        if it[1] == text:
            it[0] = mark
            break
    else:
        from ruamel.yaml.comments import CommentedSeq
        s = CommentedSeq([mark, text])
        s.fa.set_flow_style()
        items.append(s)
    tf.save()
    return {"address": addr, "item": text, "mark": mark}


def cmd_wait(root: Path, addr: str, question: str, remove: bool) -> dict:
    slug, mid = split_addr(addr)
    tf = TrackFile(root, slug)
    m = tf.milestone(mid)
    qs = m.setdefault("waiting", [])
    if remove:
        hit = (int(question) - 1) if question.isdigit() else next((i for i, q in enumerate(qs) if question in q), None)
        if hit is None or not (0 <= hit < len(qs)):
            raise Fail(f"{addr}: no such question")
        gone = qs.pop(hit)
        if not qs:
            del m["waiting"]
        tf.save()
        return {"address": addr, "answered": gone}
    qs.append(question)
    tf.save()
    return {"address": addr, "waiting": question}


def cmd_note(root: Path, addr: str, text: str) -> dict:
    slug, mid = split_addr(addr)
    tf = TrackFile(root, slug)
    tf.milestone(mid)["note"] = text
    tf.save()
    return {"address": addr, "note": text}


def cmd_track(root: Path, slug: str, name: str, owner: str | None) -> dict:
    if not SLUG.match(slug):
        raise Fail(f"slug {slug!r}: lower case letters, digits and hyphens")
    path = root / "board" / f"{slug}.md"
    if path.exists():
        raise Fail(f"{path} already exists")
    if not (root / "board" / "README.md").is_file():
        raise Fail("no board here — run `board.py init` first")
    orders = []
    for f in (root / "board").glob("*.md"):
        t, _ = front(f)
        if t and isinstance(t.get("order"), int):
            orders.append(t["order"])
    order = max(orders, default=0) + 1
    path.write_text(f"""---
track: {json.dumps(name)}
slug: {slug}
order: {order}
owner: {json.dumps(owner or "unassigned")}
milestones:
- id: M1
  name: First milestone
  status: next
---
# {name}

What this track is for, its rules, and its next actions. The milestones above are the data; this is for people.
""", encoding="utf-8")
    return {"track": slug, "file": str(path.relative_to(root)), "order": order}


README_BODY = """# The board

**The source:** each `board/<track>.md` file's frontmatter (its milestones) and this file's frontmatter (the
board's words). `board.py render` checks them and writes `out/board.html` and `out/STATUS.md`. Never edit the
outputs by hand.

**Addresses:** a milestone is `track/id`, e.g. `motion/M2`. Use it in messages, commits and the backlog.
"""


def cmd_init(root: Path, title: str | None, owner: str | None, timezone: str | None) -> dict:
    bdir = root / "board"
    readme = bdir / "README.md"
    if readme.exists():
        return {"exists": str(readme.relative_to(root))}
    tz = timezone or "UTC"
    try:
        ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        raise Fail(f"timezone {tz!r} is not a timezone name (e.g. Europe/London)") from None
    bdir.mkdir(exist_ok=True)
    readme.write_text(f"""---
title: {json.dumps(title or f"Work tracks: {root.name}")}
intro: >-
  Every stream of work, one column per track, each a stack of milestones: done, in progress and planned. Times
  are shown only where a commit, a tag or a log records them.
owner: {json.dumps(owner or "the owner")}
timezone: {tz}
# quiet_hours: 20:00-06:00          the tick doesn't message the owner in these hours
# Questions for the owner that belong to no single milestone
waiting: []
# Tracks whose `checks:` the tick may run (they are shell commands): list a track only once you trust its file
trusted_checks: []
---
{README_BODY}""", encoding="utf-8")
    return {"created": str(readme.relative_to(root))}


def cmd_migrate(root: Path, src_dir: str, owner: str | None, timezone: str | None, move: bool) -> dict:
    """An older board — the same track files under another folder (deck-factory's tracks/, private-agent-projects'
    loop/) — into board/. The track files come over as they are, but a verify: that names a person becomes
    verify: owner. The old README's board settings carry over, plus the owner and timezone this board needs.
    The old folder stays unless --move (then the files are moved with git mv). Ends with the checker's verdict."""
    old = (root / src_dir).resolve() if not Path(src_dir).is_absolute() else Path(src_dir)
    if not old.is_dir():
        raise Fail(f"{src_dir} is not a folder")
    bdir = root / "board"
    if old == bdir.resolve():
        raise Fail("that is already board/")
    if (bdir / "README.md").exists() or any(bdir.glob("*.md")):
        raise Fail("board/ already has files: migrate only into an empty board")
    tracks = sorted(p for p in old.glob("*.md") if p.name != "README.md" and (front(p)[0] or {}).get("milestones") is not None)
    if not tracks:
        raise Fail(f"no track files in {src_dir} (a .md file whose frontmatter has milestones:)")
    tz = timezone or "UTC"
    try:
        ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        raise Fail(f"timezone {tz!r} is not a timezone name (e.g. Europe/London)") from None

    old_board = (front(old / "README.md")[0] or {}) if (old / "README.md").is_file() else {}
    dropped = sorted(k for k in old_board if k not in BOARD_KEYS)
    meta = {k: old_board[k] for k in ("title", "intro", "foot") if old_board.get(k)}
    notes = []
    if "foot" in meta and (old.name in str(meta["foot"]) or "render.py" in str(meta["foot"])):
        notes.append(f"dropped foot (it names the old renderer): {meta.pop('foot')!r}")
    meta.setdefault("title", f"Work tracks: {root.name}")
    meta.setdefault("intro", "Every stream of work, one column per track, each a stack of milestones: done, in progress "
                    "and planned. Times are shown only where a commit, a tag or a log records them.")
    meta["owner"] = owner or old_board.get("owner") or "the owner"
    meta["timezone"] = old_board.get("timezone") if timezone is None and old_board.get("timezone") else tz
    if old_board.get("quiet_hours"):
        meta["quiet_hours"] = old_board["quiet_hours"]
    meta["waiting"] = old_board.get("waiting") or []
    meta["trusted_checks"] = old_board.get("trusted_checks") or []  # shell commands: trust is re-granted by hand
    bdir.mkdir(exist_ok=True)
    head = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True, width=110)
    (bdir / "README.md").write_text(f"---\n{head}---\n{README_BODY}", encoding="utf-8")

    verify_fixed = 0
    names = []
    for p in tracks:
        text = p.read_text(encoding="utf-8")
        text, n = re.subn(r"(?m)^(\s*-?\s*verify:\s*)(?!auto\b|owner\b)['\"]?[^\n'\"]+['\"]?\s*$", r"\1owner", text)
        verify_fixed += n
        dest = bdir / p.name
        if move:
            tracked = subprocess.run(["git", "-C", str(root), "ls-files", "--error-unmatch", str(p)],
                                     capture_output=True).returncode == 0
            if tracked:
                subprocess.run(["git", "-C", str(root), "mv", str(p), str(dest)], check=True, capture_output=True)
            else:
                p.rename(dest)
        dest.write_text(text, encoding="utf-8")
        names.append(p.name)
    if move and (old / "README.md").is_file():
        (old / "README.md").unlink()
    _, loaded, problems = load(root, dt.datetime.now(dt.timezone.utc))
    out = {"migrated": names, "from": str(old.relative_to(root)) if old.is_relative_to(root) else str(old),
           "moved": move, "verify_set_to_owner": verify_fixed, "owner": meta["owner"], "timezone": meta["timezone"],
           "problems": list(problems)}
    if dropped:
        out["dropped_settings"] = dropped
    if notes:
        out["notes"] = notes
    if old_board.get("trusted_checks"):
        out.setdefault("notes", []).append("trusted_checks came over as they were: check you still trust them")
    return out


def cmd_checks(root: Path, now: dt.datetime, timeout: int = 120) -> dict:
    board, tracks, problems = load(root, now)
    if problems:
        raise Fail(f"{len(problems)} problem(s) in board/ — fix them first (board.py check)")
    trusted = set(board.get("trusted_checks") or [])
    results = []
    for t in tracks:
        cmds = [(t["slug"], c) for c in t["checks"]]
        cmds += [(f"{t['slug']}/{m.get('id', '?')}", c) for m in t["milestones"] for c in m.get("checks") or []]
        for where, c in cmds:
            if t["slug"] not in trusted:
                results.append({"where": where, "check": c, "result": "skipped (track not in trusted_checks)"})
                continue
            try:
                proc = subprocess.run(["bash", "-c", c], cwd=root, capture_output=True, text=True, timeout=timeout)
                ok = proc.returncode == 0
                tail = (proc.stdout + proc.stderr).strip().splitlines()[-3:]
                results.append({"where": where, "check": c, "result": "pass" if ok else f"FAIL (exit {proc.returncode})",
                                **({} if ok else {"output": tail})})
            except subprocess.TimeoutExpired:
                results.append({"where": where, "check": c, "result": f"FAIL (timed out after {timeout}s)"})
    failed = [r for r in results if r["result"].startswith("FAIL")]
    return {"ran": sum(1 for r in results if not r["result"].startswith("skipped")), "failed": len(failed),
            "results": results}


def cmd_status(root: Path, now: dt.datetime) -> dict:
    board, tracks, problems = load(root, now)
    if problems:
        raise Fail(f"{len(problems)} problem(s) in board/:\n  " + "\n  ".join(problems))
    running, waiting = collect(board, tracks, now)
    out_ok = True
    for name, text in (("board.html", render_html(board, tracks, now, source_name(root))),
                       ("STATUS.md", render_status(board, tracks, now))):
        f = root / "board" / "out" / name
        out_ok = out_ok and f.is_file() and _same(f.read_text(encoding="utf-8"), text)
    return {"owner": board.get("owner"), "in_progress": running, "waiting": waiting,
            "tracks": [t["slug"] for t in tracks], "rendered": out_ok}


# ----------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="board.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("-C", "--repo", type=Path, default=Path.cwd(), help="a directory in the repo (default: cwd)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init")
    s.add_argument("--title")
    s.add_argument("--owner")
    s.add_argument("--timezone")
    s = sub.add_parser("migrate")
    s.add_argument("dir", help="the older tracks folder, e.g. tracks or loop")
    s.add_argument("--owner")
    s.add_argument("--timezone")
    s.add_argument("--move", action="store_true", help="move the files (git mv) instead of copying them")
    sub.add_parser("check")
    sub.add_parser("render")
    sub.add_parser("status")
    sub.add_parser("checks")
    s = sub.add_parser("track")
    s.add_argument("slug")
    s.add_argument("name")
    s.add_argument("--owner")
    s = sub.add_parser("add")
    s.add_argument("addr")
    s.add_argument("name")
    s.add_argument("--status", choices=["next", "now"], default="next")
    s.add_argument("--feature")
    s.add_argument("--verify", choices=["auto", "owner"])
    s.add_argument("--note")
    s = sub.add_parser("move")
    s.add_argument("addr")
    s.add_argument("to", choices=list(STATUSES))
    s.add_argument("--source", help="the record of when: 'commit a1b2c3d', 'tag v1.2', 'deploy log 12:04'")
    s.add_argument("--at", help="the recorded time (ISO with a zone); default: the commit's time, or now")
    s.add_argument("--feature")
    s = sub.add_parser("item")
    s.add_argument("addr")
    s.add_argument("text")
    s.add_argument("mark", nargs="?", default="t")
    for name in ("wait", "unwait"):
        s = sub.add_parser(name)
        s.add_argument("addr")
        s.add_argument("question")
    s = sub.add_parser("note")
    s.add_argument("addr")
    s.add_argument("text")
    s = sub.add_parser("feature-done")
    s.add_argument("feature")
    s.add_argument("--source", required=True)
    s.add_argument("--at")

    a = ap.parse_args(argv)
    root = ledger_root(a.repo)
    now = dt.datetime.now(dt.timezone.utc)
    try:
        if a.cmd == "init":
            out = cmd_init(root, a.title, a.owner, a.timezone)
        elif a.cmd == "migrate":
            out = cmd_migrate(root, a.dir, a.owner, a.timezone, a.move)
        elif a.cmd == "check":
            board, tracks, problems = load(root, now)
            if problems:
                raise Fail(f"{len(problems)} problem(s) in board/:\n  " + "\n  ".join(problems))
            out = {"ok": True, "tracks": len(tracks), "milestones": sum(len(t["milestones"]) for t in tracks)}
        elif a.cmd == "render":
            out = render(root, now)
        elif a.cmd == "status":
            out = cmd_status(root, now)
        elif a.cmd == "checks":
            out = cmd_checks(root, now)
        elif a.cmd == "track":
            out = cmd_track(root, a.slug, a.name, a.owner)
        elif a.cmd == "add":
            out = cmd_add(root, a.addr, a.name, a.status, a.feature, a.verify, a.note)
        elif a.cmd == "move":
            out = cmd_move(root, a.addr, a.to, a.source, a.at, a.feature, now)
        elif a.cmd == "item":
            out = cmd_item(root, a.addr, a.text, a.mark)
        elif a.cmd in ("wait", "unwait"):
            out = cmd_wait(root, a.addr, a.question, a.cmd == "unwait")
        elif a.cmd == "note":
            out = cmd_note(root, a.addr, a.text)
        elif a.cmd == "feature-done":
            out = cmd_feature_done(root, a.feature, a.source, a.at, now)
        else:
            raise Fail(f"unknown command {a.cmd}")
    except Fail as exc:
        if a.json:
            print(json.dumps({"ok": False, "error": str(exc)}))
        else:
            print(f"✗ {exc}", file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps(out, indent=1, default=str))
    else:
        show(out)
    if a.cmd == "checks" and out.get("failed"):
        return 2
    return 0


def show(out: dict) -> None:
    if "in_progress" in out:
        owner = out.get("owner") or "the owner"
        print("In progress:")
        print("\n".join(f"  {r}" for r in out["in_progress"]) or "  nothing")
        print(f"Waiting on {owner}:")
        print("\n".join(f"  {q}" for q in out["waiting"]) or "  nothing")
        if not out["rendered"]:
            print("board/out/ is out of date — run `board.py render`")
        return
    if "results" in out:
        for r in out["results"]:
            print(f"  {r['result']:<10} {r['where']}: {r['check']}")
            for line in r.get("output", []):
                print(f"             {line}")
        print(f"{out['ran']} ran, {out['failed']} failed")
        return
    for k, v in out.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    sys.exit(main())
