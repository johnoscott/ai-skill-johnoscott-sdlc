#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""The ledger: where a project keeps its features (changes/NNN-*), and the repos they touch.

Two shapes, detected, never configured:
  repo        one git repo; the ledger (changes/, BACKLOG.md, CHANGELOG.md …) is at its top folder
  workspace   a repo whose workspace.yaml lists child repos; the ledger is at the workspace root and one
              feature is one branch name, feature/NNN-*, in the workspace and in each child it touches

Settings come from sdlc.yaml at the ledger root; every one has a default, so a plain repo needs none.

  ledger.py where                       shape, ledger root, GitHub repo, children, settings
  ledger.py number [--dry-run] [--no-fetch]
                                        the next feature number (scans changes/ and every remote's feature/*)
  ledger.py sync [--fetch-only] [--no-number]
                                        fetch + tags everywhere; fast-forward the default branch where safe
  ledger.py status                      branch, ahead/behind, uncommitted files — every repo
  ledger.py gate N [--force]            may feature N ship? (exit 1 on a block)
  ledger.py archive [--keep 20] [--dry-run]
                                        move old, finished changes/NNN-* into changes/000-ARCHIVED/<range>/
  ledger.py bump [REPO] [--part patch|minor|major] [--dry-run]
                                        write the next version, past both the local one and origin's
  ledger.py cmd NAME [--repo R] [--n N] print the configured command (a hook or a commands: entry), or nothing

Add --json for machine-readable output. Exit codes: 0 ok, 1 blocked/problem, 2 usage.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

LEADING = re.compile(r"^(\d+)")
FEATURE_DIR = re.compile(r"^(\d+)[a-z]*-")
HOOKS = ("number", "sync", "status", "gate", "ship", "version_claim")
DEFAULTS = {
    "github": {"repo": None, "issues": True, "project": None},
    "numbers": {"pad": 3, "reserved_from": None, "reserved_note": None},
    "commands": {},
    "version": None,
    "gates": [],
    "hooks": {},
    "archive": {"keep": 20},
    "owner": None,
}


class Fail(Exception):
    pass


# ---------------------------------------------------------------- git


def git(cwd: Path, *args: str, timeout: int = 60) -> tuple[int, str]:
    try:
        p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""
    return p.returncode, p.stdout.strip()


def git_ok(cwd: Path, *args: str) -> str:
    rc, out = git(cwd, *args)
    return out if rc == 0 else ""


def toplevel(start: Path) -> Path | None:
    out = git_ok(start, "rev-parse", "--show-toplevel")
    return Path(out) if out else None


def github_slug(url: str) -> str | None:
    m = re.search(r"github\.com[:/]+([^/\s]+)/([^/\s]+?)(?:\.git)?/?$", url or "")
    return f"{m.group(1)}/{m.group(2)}" if m else None


def default_branch(repo: Path, configured: str | None = None) -> str:
    if configured:
        return configured
    ref = git_ok(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if ref.startswith("origin/"):
        return ref[len("origin/"):]
    for name in ("main", "master"):
        if git(repo, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{name}")[0] == 0:
            return name
    return "main"


# ---------------------------------------------------------------- the ledger


@dataclass
class Repo:
    name: str
    path: Path  # absolute
    rel: str  # relative to the ledger root ("." for the ledger itself)
    kind: str = "ledger"  # ledger | app | library | fork | other
    remote: str | None = None
    branch: str | None = None  # configured default branch
    commands: dict = field(default_factory=dict)

    @property
    def present(self) -> bool:
        return (self.path / ".git").exists()


@dataclass
class Ledger:
    root: Path
    shape: str  # repo | workspace
    config: dict
    default_repo: str | None  # workspace.yaml's workspace.default_repo: the child a command acts on by default
    repos: list[Repo]  # the ledger repo first, then the children in manifest order
    config_file: Path | None

    @property
    def ledger(self) -> Repo:
        return self.repos[0]

    @property
    def children(self) -> list[Repo]:
        return self.repos[1:]

    def repo(self, ref: str | None) -> Repo:
        if not ref or ref in (".", "ledger", "workspace"):
            return self.ledger
        for r in self.repos:
            if ref in (r.name, r.rel, r.rel.rstrip("/")):
                return r
        raise Fail(f"no repo named {ref!r}; known: {', '.join(r.name for r in self.repos)}")


def merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = merge(out[k], v) if isinstance(out.get(k), dict) and isinstance(v, dict) else v
    return out


def read_yaml(path: Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        raise Fail(f"{path.name}: not valid YAML ({e})") from e
    if not isinstance(data, dict):
        raise Fail(f"{path.name}: expected a mapping at the top")
    return data


def find_root(start: Path) -> tuple[Path, str]:
    """The nearest folder at or above `start` holding workspace.yaml (a workspace), else the git top folder."""
    start = start.resolve()
    for d in (start, *start.parents):
        if (d / "workspace.yaml").is_file():
            return d, "workspace"
    top = toplevel(start)
    if top is None:
        raise Fail(f"{start} is not inside a git repo")
    return top, "repo"


def load(start: Path) -> Ledger:
    root, shape = find_root(start)
    cfg_file = root / "sdlc.yaml"
    config = merge(DEFAULTS, read_yaml(cfg_file) if cfg_file.is_file() else {})
    origin = git_ok(root, "remote", "get-url", "origin") or None
    manifest = read_yaml(root / "workspace.yaml") if shape == "workspace" else {}
    ws = manifest.get("workspace") or {}
    ledger = Repo(name=ws.get("name") or root.name, path=root, rel=".", kind="ledger",
                  remote=origin or ws.get("remote"), branch=ws.get("default_branch"),
                  commands=config.get("commands") or {})
    repos = [ledger]
    for entry in manifest.get("repos") or []:
        if not isinstance(entry, dict) or not entry.get("path"):
            continue
        p = (root / entry["path"]).resolve()
        repos.append(Repo(name=entry.get("name") or p.name, path=p, rel=entry["path"].rstrip("/"),
                          kind=entry.get("kind") or "other", remote=entry.get("remote"),
                          branch=entry.get("default_branch"), commands=entry.get("commands") or {}))
    legacy = root / ".claude" / "github-project.json"  # the board's older home; sdlc.yaml wins
    if not config["github"].get("project") and legacy.is_file():
        try:
            data = json.loads(legacy.read_text(encoding="utf-8"))
            config["github"]["project"] = {"owner": data["owner"], "number": data["number"]}
        except (ValueError, KeyError, TypeError):
            pass
    if not config["github"].get("repo"):
        config["github"]["repo"] = github_slug(origin or ws.get("remote") or "")
    return Ledger(root=root, shape=shape, config=config, default_repo=ws.get("default_repo"), repos=repos,
                  config_file=cfg_file if cfg_file.is_file() else None)


# ---------------------------------------------------------------- where / cmd


def cmd_where(lg: Ledger) -> dict:
    return {
        "shape": lg.shape,
        "root": str(lg.root),
        "config_file": str(lg.config_file) if lg.config_file else None,
        "github": lg.config["github"],
        "numbers": lg.config["numbers"],
        "version": lg.config["version"],
        "hooks": {k: v for k, v in (lg.config.get("hooks") or {}).items() if v},
        "commands": lg.config.get("commands") or {},
        "gates": lg.config.get("gates") or [],
        "owner": lg.config.get("owner"),
        "default_repo": lg.default_repo,
        "repos": [{"name": r.name, "path": r.rel, "kind": r.kind, "present": r.present,
                   "remote": r.remote, "default_branch": r.branch or (default_branch(r.path) if r.present else None),
                   "commands": r.commands} for r in lg.repos],
    }


def resolve_cmd(lg: Ledger, name: str, repo: str | None = None, n: str | None = None) -> str | None:
    """A hook (sdlc.yaml hooks:) or a command (a child's own commands:, else sdlc.yaml commands:)."""
    if name in HOOKS:
        found = (lg.config.get("hooks") or {}).get(name)
    else:
        r = lg.repo(repo)
        found = r.commands.get(name) or (lg.config.get("commands") or {}).get(name)
    if not found:
        return None
    r = lg.repo(repo) if repo else None
    return str(found).replace("{n}", n or "{n}").replace("{repo}", r.rel if r else "{repo}")


# ---------------------------------------------------------------- numbers


def local_numbers(root: Path) -> set[int]:
    """Every changes/NNN-* folder, archived ones included (os.listdir, never a shell ls: a colour alias
    once emptied this list and handed out a number that was taken)."""
    out: set[int] = set()
    changes = root / "changes"
    if not changes.is_dir():
        return out
    for d in changes.iterdir():
        if not d.is_dir():
            continue
        if d.name.startswith("000-ARCHIVED"):
            for sub in d.rglob("*"):
                m = FEATURE_DIR.match(sub.name)
                if sub.is_dir() and m:
                    out.add(int(m.group(1)))
            continue
        m = FEATURE_DIR.match(d.name)
        if m and int(m.group(1)) > 0:
            out.add(int(m.group(1)))
    return out


def remote_numbers(cwd: Path, remote: str) -> tuple[set[int], bool]:
    """feature/* numbers on a remote, and whether it answered. Unreachable is never read as empty:
    that is how two clones end up with the same number."""
    rc, out = git(cwd, "ls-remote", "--heads", remote, "refs/heads/feature/*")
    if rc != 0:
        return set(), False
    nums = set()
    for line in out.splitlines():
        if "refs/heads/feature/" in line:
            m = LEADING.match(line.split("refs/heads/feature/", 1)[1])
            if m:
                nums.add(int(m.group(1)))
    return nums, True


def cmd_number(lg: Ledger, fetch: bool = True) -> dict:
    nums = local_numbers(lg.root)
    sources = [{"source": "changes/", "ok": True, "max": max(nums) if nums else None}]
    unreachable = []
    for r in lg.repos:
        if not r.remote:
            continue
        label = f"{r.name} ({r.remote})"
        if not fetch:
            sources.append({"source": label, "ok": False, "skipped": "--no-fetch"})
            continue
        got, ok = remote_numbers(lg.root, r.remote)
        sources.append({"source": label, "ok": ok, "max": max(got) if got else None})
        if ok:
            nums |= got
        else:
            unreachable.append(label)
    cfg = lg.config["numbers"]
    floor = cfg.get("reserved_from")
    considered = {x for x in nums if floor is None or x < floor}
    highest = max(considered) if considered else 0
    if floor is not None and highest + 1 >= floor:
        raise Fail(f"the numbers below the reserved {floor} have run out (highest {highest}): ask the owner "
                   f"which number comes next, then change numbers.reserved_from in sdlc.yaml"
                   + (f" ({cfg['reserved_note']})" if cfg.get("reserved_note") else ""))
    return {"next": f"{highest + 1:0{int(cfg.get('pad') or 3)}d}", "highest": highest or None,
            "highest_anywhere": max(nums) if nums else None, "reserved_from": floor,
            "reserved_note": cfg.get("reserved_note"), "sources": sources, "unreachable": unreachable}


# ---------------------------------------------------------------- status / sync


def repo_state(r: Repo) -> dict:
    if not r.present:
        return {"name": r.name, "path": r.rel, "present": False}
    branch = git_ok(r.path, "rev-parse", "--abbrev-ref", "HEAD")
    dirty = [x for x in git_ok(r.path, "status", "--porcelain").splitlines() if x.strip()]
    ahead = behind = None
    counts = git_ok(r.path, "rev-list", "--left-right", "--count", "@{u}...HEAD")
    if counts:
        behind, ahead = (int(x) for x in counts.split())
    return {"name": r.name, "path": r.rel, "present": True, "branch": branch, "dirty": len(dirty),
            "upstream": bool(counts), "ahead": ahead, "behind": behind,
            "default_branch": default_branch(r.path, r.branch)}


def cmd_status(lg: Ledger) -> dict:
    return {"shape": lg.shape, "root": str(lg.root), "repos": [repo_state(r) for r in lg.repos]}


def sync_one(r: Repo, fetch_only: bool) -> dict:
    if not r.present:
        return {"name": r.name, "path": r.rel, "result": "not cloned"}
    rc, _ = git(r.path, "fetch", "--tags", "--prune", "origin", timeout=180)
    if rc != 0:
        return {"name": r.name, "path": r.rel, "result": "NOT pulled: fetch failed (offline, or no origin)"}
    st = repo_state(r)
    main = st["default_branch"]
    if fetch_only:
        return {"name": r.name, "path": r.rel, "result": "fetched"}
    before = git_ok(r.path, "rev-parse", main)
    if st["branch"] == main:
        if st["dirty"]:
            return {"name": r.name, "path": r.rel, "result": f"NOT pulled: {st['dirty']} uncommitted file(s)"}
        if st["ahead"]:
            return {"name": r.name, "path": r.rel, "result": f"NOT pulled: {main} has {st['ahead']} unpushed commit(s)"}
        rc, _ = git(r.path, "merge", "--ff-only", f"origin/{main}")
        if rc != 0:
            return {"name": r.name, "path": r.rel, "result": f"NOT pulled: {main} has diverged from origin"}
        moved = git_ok(r.path, "rev-list", "--count", f"{before}..HEAD") if before else "0"
        return {"name": r.name, "path": r.rel,
                "result": f"{main} pulled ({moved} commits)" if moved not in ("", "0") else f"{main} current"}
    # On another branch: move the local default-branch ref forward only if that's a fast-forward.
    rc, _ = git(r.path, "fetch", "origin", f"{main}:{main}")
    after = git_ok(r.path, "rev-parse", main)
    if rc != 0:
        return {"name": r.name, "path": r.rel, "result": f"on {st['branch']}; local {main} NOT advanced (it has diverged)"}
    moved = git_ok(r.path, "rev-list", "--count", f"{before}..{after}") if before and after else "0"
    return {"name": r.name, "path": r.rel,
            "result": f"on {st['branch']}; local {main} advanced {moved}" if moved not in ("", "0")
            else f"on {st['branch']}; local {main} current"}


def cmd_sync(lg: Ledger, fetch_only: bool, number: bool) -> dict:
    out = {"repos": [sync_one(r, fetch_only) for r in lg.repos]}
    if number:
        try:
            out["number"] = cmd_number(lg)
        except Fail as e:
            out["number"] = {"error": str(e)}
    return out


# ---------------------------------------------------------------- gate


def feature_token(n: str) -> tuple[int, str] | None:
    """'466' → (466, ''), '257a' → (257, 'a'), '0466-FOO' → (466, '')."""
    m = re.match(r"^0*(\d+)([a-z]*)", n.strip())
    return (int(m.group(1)), m.group(2)) if m else None


def feature_dir(root: Path, n: str) -> Path | None:
    want, changes = feature_token(n), root / "changes"
    if want is None or not changes.is_dir():
        return None
    for d in sorted(changes.iterdir()):
        if d.is_dir() and FEATURE_DIR.match(d.name) and feature_token(d.name.split("-", 1)[0]) == want:
            return d
    return None


def open_acceptance(fdir: Path) -> list[str]:
    """Unticked items under '## Acceptance items' in the feature's plan files (NNN.MM-*.md, not the prompt or
    the history)."""
    items = []
    for f in sorted(fdir.glob("*.md")):
        if not re.match(r"^\d+[a-z]*\.\d+-", f.name) or re.search(r"-(PROMPT|HISTORY)\.md$", f.name, re.I):
            continue
        inside = False
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.startswith("## "):
                inside = line.strip().lower().startswith("## acceptance")
                continue
            if inside and re.match(r"^\s*[-*] \[ \]", line):
                items.append(f"{f.name}: {line.strip()[6:].strip()}")
    return items


def feature_branch(r: Repo, n: str) -> str | None:
    tok = feature_token(n)
    if tok is None:
        return None
    pat = re.compile(rf"^feature/0*{tok[0]}{tok[1]}-")
    current = git_ok(r.path, "rev-parse", "--abbrev-ref", "HEAD")
    if pat.match(current or ""):
        return current
    for b in git_ok(r.path, "for-each-ref", "--format=%(refname:short)", "refs/heads/feature/").splitlines():
        if pat.match(b):
            return b
    return None


def cmd_gate(lg: Ledger, n: str, force: bool) -> dict:
    blocks, notes, touched = [], [], []
    ledger_branch = feature_branch(lg.ledger, n)
    current = git_ok(lg.root, "rev-parse", "--abbrev-ref", "HEAD")
    if not ledger_branch:
        blocks.append(f"no feature/{n}-* branch in the {'workspace' if lg.shape == 'workspace' else 'repo'}")
    elif current != ledger_branch:
        blocks.append(f"the ledger repo is on {current}, not {ledger_branch}")
    fdir = feature_dir(lg.root, n)
    if fdir is None:
        blocks.append(f"no changes/{n}-*/ folder")
    for r in lg.repos:
        if not r.present:
            continue
        b = feature_branch(r, n)
        if not b:
            continue
        main = default_branch(r.path, r.branch)
        ahead = git_ok(r.path, "rev-list", "--count", f"origin/{main}..{b}") or "0"
        if r is not lg.ledger and ahead == "0":
            notes.append(f"{r.name}: {b} has no commits ahead of origin/{main}; skipped")
            continue
        touched.append({"name": r.name, "path": r.rel, "kind": r.kind, "branch": b, "ahead": int(ahead)})
        st = repo_state(r)
        if st.get("branch") == b and st.get("dirty"):
            blocks.append(f"{r.name}: {st['dirty']} uncommitted file(s)")
        unpushed = git_ok(r.path, "rev-list", "--count", f"origin/{b}..{b}")
        if unpushed and unpushed != "0":
            blocks.append(f"{r.name}: {unpushed} commit(s) on {b} not pushed")
        elif git(r.path, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{b}")[0] != 0:
            blocks.append(f"{r.name}: {b} was never pushed")
    acceptance = open_acceptance(fdir) if fdir else []
    if acceptance and not force:
        blocks.append(f"{len(acceptance)} acceptance item(s) not ticked")
    elif acceptance:
        notes.append(f"{len(acceptance)} acceptance item(s) not ticked; shipping anyway (force)")
    gates = []
    for g in lg.config.get("gates") or []:
        p = subprocess.run(g, shell=True, cwd=lg.root, capture_output=True, text=True)
        gates.append({"command": g, "exit": p.returncode, "tail": (p.stdout + p.stderr).strip()[-400:]})
        if p.returncode != 0:
            blocks.append(f"gate failed: {g} (exit {p.returncode})")
    return {"feature": n, "dir": str(fdir.relative_to(lg.root)) if fdir else None, "ok": not blocks,
            "blocks": blocks, "notes": notes, "touched": touched, "acceptance_open": acceptance, "gates": gates}


# ---------------------------------------------------------------- archive


def cmd_archive(lg: Ledger, keep: int | None, dry_run: bool) -> dict:
    keep = int(keep if keep is not None else (lg.config.get("archive") or {}).get("keep", 20))
    changes = lg.root / "changes"
    if not changes.is_dir():
        return {"moved": [], "note": "no changes/ folder"}
    live = []
    for d in changes.iterdir():
        m = FEATURE_DIR.match(d.name)
        if d.is_dir() and m and int(m.group(1)) > 0:
            live.append((int(m.group(1)), d))
    live.sort()
    branches = set(git_ok(lg.root, "for-each-ref", "--format=%(refname:short)", "refs/heads/feature/",
                          "refs/remotes/origin/feature/").splitlines())
    open_nums = {int(LEADING.match(b.split("feature/", 1)[1]).group(1))
                 for b in branches if LEADING.match(b.split("feature/", 1)[1])}
    candidates = [(num, d) for num, d in live[:-keep] if num not in open_nums] if len(live) > keep else []
    moved = []
    for num, d in candidates:
        lo = num // 100 * 100
        dest = changes / "000-ARCHIVED" / f"{lo:03d}-{lo + 99:03d}" / d.name
        moved.append({"from": str(d.relative_to(lg.root)), "to": str(dest.relative_to(lg.root))})
        if not dry_run:
            dest.parent.mkdir(parents=True, exist_ok=True)
            rc, _ = git(lg.root, "mv", str(d), str(dest))
            if rc != 0:
                d.rename(dest)
    return {"keep": keep, "moved": moved, "dry_run": dry_run}


# ---------------------------------------------------------------- bump


def parse_version(s: str) -> tuple[int, ...] | None:
    m = re.match(r"^v?(\d+)\.(\d+)\.(\d+)", (s or "").strip())
    return tuple(int(x) for x in m.groups()) if m else None


def cmd_bump(lg: Ledger, repo: str | None, part: str, dry_run: bool) -> dict:
    v = lg.config.get("version") or {}
    r = lg.repo(repo)
    vfile = r.path / (v.get("file") or "VERSION")
    if not vfile.is_file():
        raise Fail(f"{r.name}: no {vfile.name} (set version.file in sdlc.yaml, or this repo isn't versioned)")
    local = parse_version(vfile.read_text(encoding="utf-8"))
    main = default_branch(r.path, r.branch)
    remote_txt = git_ok(r.path, "show", f"origin/{main}:{vfile.relative_to(r.path).as_posix()}")
    remote = parse_version(remote_txt)
    base = max(x for x in (local, remote) if x is not None) if (local or remote) else (0, 0, 0)
    if local and remote and local > remote:
        return {"repo": r.name, "file": str(vfile.relative_to(lg.root)), "version": ".".join(map(str, local)),
                "changed": False, "note": f"already ahead of origin/{main} ({'.'.join(map(str, remote))})"}
    nxt = {"major": (base[0] + 1, 0, 0), "minor": (base[0], base[1] + 1, 0)}.get(part, (base[0], base[1], base[2] + 1))
    text = ".".join(map(str, nxt))
    if not dry_run:
        vfile.write_text(text + "\n", encoding="utf-8")
    return {"repo": r.name, "file": str(vfile.relative_to(lg.root)), "from": ".".join(map(str, base)),
            "version": text, "changed": not dry_run}


# ---------------------------------------------------------------- CLI


def show(data, as_json: bool, text: str | None = None) -> None:
    if as_json:
        print(json.dumps(data, indent=2, default=str))
    elif text is not None:
        print(text)
    else:
        print(yaml.dump(data, Dumper=_Plain, sort_keys=False, allow_unicode=True).rstrip())


class _Plain(yaml.SafeDumper):
    """YAML for people: a setting shared by two places is written out twice, never as an &anchor."""

    def ignore_aliases(self, data):
        return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ledger.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("-C", dest="cwd", default=".", help="start from this folder")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("where")
    s = sub.add_parser("number")
    s.add_argument("--dry-run", action="store_true")
    s.add_argument("--no-fetch", action="store_true")
    s = sub.add_parser("sync")
    s.add_argument("--fetch-only", action="store_true")
    s.add_argument("--no-number", action="store_true")
    sub.add_parser("status")
    s = sub.add_parser("gate")
    s.add_argument("n")
    s.add_argument("--force", action="store_true")
    s = sub.add_parser("archive")
    s.add_argument("--keep", type=int)
    s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("bump")
    s.add_argument("repo", nargs="?")
    s.add_argument("--part", choices=("patch", "minor", "major"), default="patch")
    s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("cmd")
    s.add_argument("name")
    s.add_argument("--repo")
    s.add_argument("--n")
    argv = list(sys.argv[1:] if argv is None else argv)
    as_json = "--json" in argv  # accepted anywhere, not only before the command
    a = ap.parse_args([x for x in argv if x != "--json"])
    a.json = as_json
    try:
        lg = load(Path(a.cwd))
        if a.cmd == "where":
            show(cmd_where(lg), a.json)
        elif a.cmd == "number":
            r = cmd_number(lg, fetch=not a.no_fetch)
            if a.json or a.dry_run:
                show(r, a.json)
                if r["unreachable"] and not a.json:
                    print(f"WARNING: unreachable, so {r['next']} is unverified and may clash: "
                          + ", ".join(r["unreachable"]))
            else:
                print(r["next"])
        elif a.cmd == "sync":
            r = cmd_sync(lg, a.fetch_only, not a.no_number)
            show(r, a.json, None if a.json else "\n".join(
                f"{x['path']:<32} {x['result']}" for x in r["repos"])
                + (f"\nnext feature number: {r['number'].get('next', r['number'].get('error'))}" if "number" in r else ""))
        elif a.cmd == "status":
            show(cmd_status(lg), a.json)
        elif a.cmd == "gate":
            r = cmd_gate(lg, a.n, a.force)
            show(r, a.json)
            return 0 if r["ok"] else 1
        elif a.cmd == "archive":
            show(cmd_archive(lg, a.keep, a.dry_run), a.json)
        elif a.cmd == "bump":
            show(cmd_bump(lg, a.repo, a.part, a.dry_run), a.json)
        elif a.cmd == "cmd":
            c = resolve_cmd(lg, a.name, a.repo, a.n)
            if a.json:
                show({"name": a.name, "command": c}, True)
            elif c:
                print(c)
        return 0
    except Fail as e:
        if a.json:
            print(json.dumps({"error": str(e)}))
        else:
            print(f"ledger.py: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
