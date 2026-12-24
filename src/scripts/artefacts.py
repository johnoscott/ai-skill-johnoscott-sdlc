#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6", "markdown-it-py>=3", "pypdf>=4", "pillow>=10"]
# ///
"""artefacts — publish files under source control to storage you own, with every version kept.

An artefact is a file or folder in the repo's ``artefacts/`` directory. It is published from a
commit, to a *target* (a bucket you own), and every version stays in the bucket, browsable through
a static viewer at ``<node>/_/`` on every level of the layout.

    artefacts.py setup status [--json]           what is configured and verified, and the next step
    artefacts.py setup target --name N --backend cloudflare-r2 --bucket B --host H [--layout L]
    artefacts.py setup login|bucket|domain|index|access|retention|smoke [--yes]   the seven steps, in that order
    artefacts.py setup sso|people|push [--yes]     optional, each after the one before: sign-in, people shares, banners
    artefacts.py init [--project P] [--group G]  this repo: artefacts/ and artefacts.yaml
    artefacts.py new ID [--feature NNN] [--kind md|html|pdf | --template NAME] [--title T]
    artefacts.py templates                       the page templates (page, slides, mockup-lofi, mockup-hifi)
    artefacts.py restyle ID                      take the project's current house style into a template artefact
    artefacts.py status [--tag T]                every artefact: committed? published? links?
    artefacts.py publish ID [--target T] [--dry-run]
    artefacts.py publish --all|--changed [--tag T] [--dry-run]   one at a time; non-zero only on a real failure
    artefacts.py publish --all|ID --dry-run --preview [--port N]   build a temp copy, serve it on localhost
    artefacts.py adopt PATH… | --from-index FILE | --all-features [--tag T] [--dry-run]   pages where they live
    artefacts.py urls [--tag T]                  every artefact's URL, by id and by repo path
    artefacts.py tag ID TAG… [--remove]          tags: shown and searchable in the viewer (#tag)
    artefacts.py tags                            every tag in use
    artefacts.py describe ID [TEXT] [--clear]    commentary: shown with it in the viewer, searchable
    artefacts.py created <id> [DATE] [--auto]    show or set when it was created (--auto: from git)
    artefacts.py viewer [--target T] [--dry-run] update the target's viewer pages only
    artefacts.py check [ID] [--no-load]          self-contained? (what leaves the artefact, loaded in Chrome too)
    artefacts.py vendor PAGE|FOLDER… [--commit SHA] [--map OLD=NEW] [--npm REF=PKG@X.Y.Z[/FILE]]
                 [--allow-large] [--refresh] [--no-load] [--dry-run]   copy what a page loads into _deps/, pinned
    artefacts.py versions ID                     the versions held in the bucket
    artefacts.py thumb fill ID|--all|--published [--versions] [--redo] [--dry-run]
    artefacts.py rollback ID COMMIT
    artefacts.py unpublish ID
    artefacts.py open [ID]                       the viewer for this project (or one artefact)
    artefacts.py link                            recreate the feature symlinks

Config: the user's targets live in ~/.config/sdlc/artefacts.yaml (or $SDLC_ARTEFACTS_CONFIG); the
repo's artefacts and its project name live in <ledger root>/artefacts/artefacts.yaml. No secret is
ever written to either file.
"""

from __future__ import annotations

import argparse
import datetime as dt
import glob
import hashlib
import io
import json
import mimetypes
import os
import posixpath
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import yaml
from html.parser import HTMLParser

HERE = Path(__file__).resolve().parent
VIEWER_SRC = HERE / "artefacts_viewer"
TEMPLATES_SRC = HERE / "artefacts_templates"
HOUSE_FILES = ("house.css", "house.js")
DEFAULT_LAYOUT = "{group}/{project}/{id}"
PLACEHOLDERS = {"group", "project", "id", "feature", "year"}
ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
KINDS = ("html", "md", "pdf")


class Fail(RuntimeError):
    """A problem to report to the user (exit 1), never a traceback."""


_NOW: str | None = None  # a site build replays past publishes at the times the publish log gives (028)


def now() -> str:
    if _NOW:
        return _NOW
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run(*args: str, cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    if cwd is None and args and args[0] == "wrangler":
        # wrangler leaves a .wrangler/ cache wherever it runs: keep it out of the user's repos
        cwd = user_config_path().parent
        cwd.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(list(args), cwd=cwd, capture_output=True, text=True)
    if check and proc.returncode != 0:
        tail = (proc.stderr or proc.stdout).strip().splitlines()[-3:]
        raise Fail(f"`{' '.join(args[:4])} …` failed: {' / '.join(tail)}")
    return proc


# ----------------------------------------------------------------- config


def user_config_path() -> Path:
    if os.environ.get("SDLC_ARTEFACTS_CONFIG"):
        return Path(os.environ["SDLC_ARTEFACTS_CONFIG"])
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "sdlc" / "artefacts.yaml"


def load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise Fail(f"{path} must hold a mapping")
    return data


def save_yaml(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")


def git_root(start: Path) -> Path:
    out = run("git", "-C", str(start), "rev-parse", "--show-toplevel", check=False)
    if out.returncode != 0:
        raise Fail(f"{start} is not inside a git repo — artefacts are published from commits")
    return Path(out.stdout.strip())


def own_ledger(top: Path) -> bool:
    """A repo inside a workspace that keeps its own artefacts ledger: its sdlc.yaml says
    `artefacts: {ledger: here}`. Its registry and publish log then live in its own artefacts/, and "committed"
    means committed in its own git. Its feature ledger (changes/) is still the workspace's."""
    try:
        cfg = load_yaml(top / "sdlc.yaml")
    except (Fail, OSError, yaml.YAMLError):
        return False
    a = cfg.get("artefacts")
    return isinstance(a, dict) and a.get("ledger") == "here"


def ledger_root(start: Path) -> Path:
    """The workspace root when there is one above (it holds the ledger), else the git repo; a repo that keeps its
    own artefacts ledger (`own_ledger`) is its own root, workspace or not."""
    top = git_root(start)
    if own_ledger(top):
        return top
    for d in [top, *top.parents]:
        if (d / "workspace.yaml").is_file():
            return d
    return top


@dataclass
class Repo:
    root: Path

    @property
    def dir(self) -> Path:
        return self.root / "artefacts"

    @property
    def config_path(self) -> Path:
        return self.dir / "artefacts.yaml"

    @property
    def log_path(self) -> Path:
        return self.dir / "publish-log.jsonl"

    def config(self) -> dict:
        cfg = load_yaml(self.config_path)
        if not cfg:
            raise Fail(f"no {self.config_path} — run `artefacts.py init` (or the skill's setup) first")
        cfg.setdefault("artefacts", {})
        return cfg

    def artefact(self, aid: str) -> dict:
        cfg = self.config()
        if aid not in cfg["artefacts"]:
            raise Fail(f"no artefact {aid!r} in {self.config_path} (known: {', '.join(cfg['artefacts']) or 'none'})")
        return cfg["artefacts"][aid]

    def log(self) -> list[dict]:
        if not self.log_path.exists():
            return []
        return [json.loads(line) for line in self.log_path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def tracked(self) -> dict[str, str]:
        """Every committed path: "file", or "link" for a symlink (cached for this run)."""
        if getattr(self, "_tracked", None) is None:
            out = run("git", "-C", str(self.root), "ls-files", "-s", "-z").stdout
            self._tracked = {}
            for rec in out.split("\0"):
                if "\t" in rec:
                    head, path = rec.split("\t", 1)
                    self._tracked[path] = "link" if head.startswith("120000") else "file"
            self._dirs = {"/".join(p.split("/")[:i]) for p in self._tracked for i in range(1, p.count("/") + 1)}
        return self._tracked

    def tracked_dirs(self) -> set[str]:
        self.tracked()
        return self._dirs

    def committed(self, rel: str) -> bool:
        return rel in self.tracked() or rel in self.tracked_dirs()

    readonly = False  # a preview: never touch the registry or the publish log

    def append_log(self, entry: dict) -> None:
        if self.readonly:
            return
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\n")


PREVIEW: dict | None = None  # set by preview(): every command publishes to this throwaway target instead


def target_for(repo_cfg: dict | None, name: str | None) -> tuple[str, dict]:
    if PREVIEW is not None:
        return "preview", PREVIEW
    ucfg = load_yaml(user_config_path())
    targets = ucfg.get("targets") or {}
    name = name or (repo_cfg or {}).get("target") or ucfg.get("default")
    if not name or name not in targets:
        raise Fail(f"no target {name!r} in {user_config_path()} — run the skill's setup "
                   f"(`artefacts.py setup status`) first")
    return name, targets[name]


# ----------------------------------------------------------------- backends


class DirBackend:
    """A plain folder: for tests, and for previewing a publish locally."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.root = Path(os.path.expanduser(cfg["path"]))

    def put(self, key: str, data: bytes, ctype: str) -> None:
        dest = self.root / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)

    def get(self, key: str) -> bytes | None:
        p = self.root / key
        return p.read_bytes() if p.is_file() else None

    def delete(self, key: str) -> None:
        p = self.root / key
        if p.is_file():
            p.unlink()

    def list(self, prefix: str) -> list[str]:
        base = self.root / prefix
        return sorted(str(f.relative_to(self.root)) for f in base.rglob("*") if f.is_file()) if base.is_dir() else []


class R2Backend:
    """Cloudflare R2 through the wrangler CLI and the user's own wrangler login."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.bucket = cfg["bucket"]

    def _obj(self, key: str) -> str:
        return f"{self.bucket}/{key}"

    def put(self, key: str, data: bytes, ctype: str) -> None:
        with tempfile.NamedTemporaryFile(delete=False) as fh:
            fh.write(data)
        try:
            for attempt in range(3):  # a 502 from Cloudflare's API now and then: try twice more
                try:
                    run("wrangler", "r2", "object", "put", self._obj(key), "--file", fh.name,
                        "--content-type", ctype, "--remote")
                    break
                except Fail:
                    if attempt == 2:
                        raise
                    time.sleep(1 + attempt * 2)
        finally:
            os.unlink(fh.name)

    def get(self, key: str) -> bytes | None:
        """The object's bytes, or None when there is none. A failed read is tried twice more (wrangler's reads
        fail now and then and work at once when repeated)."""
        for attempt in range(3):
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
                out = Path(tmp) / "obj"
                proc = run("wrangler", "r2", "object", "get", self._obj(key), "--file", str(out), "--remote",
                           check=False)
                if proc.returncode == 0:
                    return out.read_bytes() if out.exists() else None
                text = (proc.stderr + proc.stdout).lower()
                if "not found" in text or "does not exist" in text or "no such" in text:
                    return None
            if attempt < 2:
                time.sleep(1 + attempt * 2)
        lines = [ln.strip() for ln in text.splitlines() if ln.strip() and "newer version of wrangler" not in ln
                 and "update available" not in ln and not set(ln.strip()) <= set("─-")]
        raise Fail(f"reading {key} from R2 failed: {' / '.join(lines[-3:]) or 'no message'}")

    def delete(self, key: str) -> None:
        run("wrangler", "r2", "object", "delete", self._obj(key), "--remote", check=False)


BACKENDS = {"dir": DirBackend, "cloudflare-r2": R2Backend}


def backend(tcfg: dict):
    kind = tcfg.get("backend")
    if kind not in BACKENDS:
        raise Fail(f"unknown backend {kind!r} (known: {', '.join(BACKENDS)})")
    return BACKENDS[kind](tcfg)


def ctype(path: str) -> str:
    if path.endswith(".md"):
        return "text/markdown; charset=utf-8"
    if path.endswith(".webmanifest"):
        return "application/manifest+json; charset=utf-8"
    guess = mimetypes.guess_type(path)[0] or "application/octet-stream"
    return guess + ("; charset=utf-8" if guess.startswith("text/") or guess.endswith(("json", "javascript")) else "")


# ----------------------------------------------------------------- building a version


def detect_kind(src: Path) -> str:
    if src.is_dir():
        names = {p.name for p in src.iterdir()}
        return "html" if "index.html" in names else "md"
    return {".html": "html", ".htm": "html", ".md": "md", ".pdf": "pdf"}.get(src.suffix.lower(), "html")


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
:root {{ color-scheme: light dark; --fg:#1d1d1b; --bg:#fbfaf7; --muted:#6b6860; --code:#f1efe9; --line:#d9d4c8; }}
@media (prefers-color-scheme: dark) {{ :root {{ --fg:#ecebe6; --bg:#161614; --muted:#9c998f; --code:#26251f; --line:#3d3a34; }} }}
body {{ margin:0; background:var(--bg); color:var(--fg); font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; }}
main {{ max-width:820px; margin:0 auto; padding:48px 24px 96px; }}
code {{ background:var(--code); padding:1px 5px; border-radius:4px; font-size:.9em; }}
pre {{ background:var(--code); padding:14px; border-radius:8px; overflow-x:auto; }} pre code {{ padding:0; }}
table {{ border-collapse:collapse; }} td,th {{ border-bottom:1px solid var(--line); padding:6px 10px; text-align:left; }}
a {{ color:inherit; }} img {{ max-width:100%; }}
</style></head><body><main>
{body}
</main></body></html>
"""


def render_md(text: str, title: str) -> bytes:
    from markdown_it import MarkdownIt

    body = MarkdownIt("commonmark", {"html": True}).enable("table").enable("strikethrough").render(text)
    return PAGE.format(title=_esc(title), body=body).encode("utf-8")


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def tracked_files(root: Path, src: Path) -> list[Path]:
    rel = src.relative_to(root)
    out = run("git", "-C", str(root), "ls-files", "-z", "--", str(rel)).stdout
    return [root / p for p in out.split("\0") if p]


def require_committed(root: Path, src: Path) -> str:
    """The commit a clean, tracked source was last changed in; refuses anything else."""
    if not src.exists():
        raise Fail(f"{src} does not exist")
    rel = str(src.relative_to(root))
    if not tracked_files(root, src):
        raise Fail(f"{rel} is not committed — artefacts are published from commits (git add + commit first)")
    dirty = run("git", "-C", str(root), "status", "--porcelain", "--untracked-files=all", "--", rel).stdout
    if dirty.strip():
        raise Fail(f"{rel} has uncommitted changes — commit them, then publish:\n{dirty.rstrip()}")
    return run("git", "-C", str(root), "log", "-1", "--format=%H", "--", rel).stdout.strip()[:12]


def build_tree(root: Path, src: Path, kind: str, title: str) -> dict[str, bytes]:
    """The files of one version, keyed by their path inside the artefact."""
    files: dict[str, bytes] = {}
    if src.is_dir():
        for f in tracked_files(root, src):
            files[f.relative_to(src).as_posix()] = f.read_bytes()
    else:
        files[src.name] = src.read_bytes()
    if kind == "md":
        for name in [n for n in list(files) if n.endswith(".md")]:
            html_name = "index.html" if (not src.is_dir() or name == "index.md") else name[:-3] + ".html"
            if html_name not in files:
                files[html_name] = render_md(files[name].decode("utf-8"), title)
    elif kind == "pdf" and not src.is_dir():
        files["index.html"] = PAGE.format(title=_esc(title), body=(
            f'<h1>{_esc(title)}</h1><p><a href="{src.name}">Download {src.name}</a></p>'
            f'<embed src="{src.name}" type="application/pdf" style="width:100%;height:80vh">')).encode()
    elif kind == "html" and not src.is_dir() and src.name != "index.html":
        files["index.html"] = files.pop(src.name)
    if "index.html" not in files:
        raise Fail(f"{src}: nothing to serve as index.html (kind {kind})")
    return files


def tree_hash(files: dict[str, bytes]) -> str:
    return sha256(json.dumps(sorted((k, sha256(v)) for k, v in files.items())).encode())


# ----------------------------------------------------------------- layout and nodes


def address(layout: str, values: dict) -> str:
    names = set(re.findall(r"\{(\w+)\}", layout))
    unknown = names - PLACEHOLDERS
    if unknown:
        raise Fail(f"layout {layout!r} uses unknown placeholders {sorted(unknown)} (known: {sorted(PLACEHOLDERS)})")
    missing = [n for n in names if not values.get(n)]
    if missing:
        raise Fail(f"layout {layout!r} needs {', '.join(missing)} — set it in artefacts.yaml")
    addr = layout.format(**{k: str(v) for k, v in values.items() if v is not None})
    parts = [p for p in addr.split("/") if p]
    if any(p in ("_", "_v", "_viewer", "_sdlc", "..", ".") for p in parts):
        raise Fail(f"address {addr!r} uses a reserved name (_, _v, _viewer, _sdlc)")
    return "/".join(parts)


def key(*parts: str) -> str:
    return "/".join(p.strip("/") for p in parts if p and p.strip("/"))


def node_key(path: str) -> str:
    return key(path, "_", "index.json")


def app_head(root: str) -> str:
    """The tags that make the viewer an installable web app (the viewer adds them too, to pages written
    before they existed). No service worker and no version in the addresses: the worker serves _viewer/
    as no-cache, so every load revalidates, and a viewer update shows on the next reload."""
    v = f"{root}_viewer/"
    return (f'<link rel="manifest" href="{v}manifest.webmanifest" crossorigin="use-credentials">'
            f'<link rel="icon" href="{v}icon.svg" type="image/svg+xml">'
            f'<link rel="apple-touch-icon" href="{v}apple-touch-icon.png">'
            '<meta name="theme-color" content="#fbfaf7" media="(prefers-color-scheme: light)">'
            '<meta name="theme-color" content="#161614" media="(prefers-color-scheme: dark)">'
            '<meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-capable" content="yes">'
            '<meta name="apple-mobile-web-app-title" content="Artefacts">')


def stub_html(path: str, *, at_root_page: bool = False) -> bytes:
    """A node's viewer page. ``at_root_page``: the page served at the target's root URL (``/``),
    which shows the root node without the ``/_/`` in its address."""
    if at_root_page:
        root, index = "./", "_/index.json"
    else:
        root, index = "../" * (len([p for p in path.split("/") if p]) + 1), "index.json"  # segments + "_"
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><title>Artefacts</title>'
            f'{app_head(root)}<link rel="stylesheet" href="{root}_viewer/app.css"></head>'
            f'<body><div id="app" data-root="{root}" data-path="{_esc(path)}" data-index="{index}"></div>'
            f'<script src="{root}_viewer/app.js"></script></body></html>\n').encode()


def read_json(b, k: str) -> dict | None:
    data = b.get(k)
    return json.loads(data) if data else None


def write_node(b, path: str, node: dict) -> None:
    b.put(node_key(path), (json.dumps(node, indent=1, sort_keys=True) + "\n").encode(), "application/json; charset=utf-8")
    b.put(key(path, "_", "index.html"), stub_html(path), "text/html; charset=utf-8")
    if not path:  # the target's root URL lists the top level (the groups) too
        b.put("index.html", stub_html("", at_root_page=True), "text/html; charset=utf-8")


def update_parents(b, addr: str, summary: dict) -> None:
    parts = addr.split("/")
    for i in range(len(parts)):
        path = "/".join(parts[:i])
        node = read_json(b, node_key(path)) or {"schema": 1, "kind": "node", "path": path,
                                                 "title": parts[i - 1] if i else "Artefacts", "children": {}}
        child = summary if i == len(parts) - 1 else {"kind": "node", "title": parts[i], "updated": summary["updated"]}
        node["children"][parts[i]] = {**node["children"].get(parts[i], {}), **child}
        node["updated"] = summary["updated"]
        write_node(b, path, node)


# ----------------------------------------------------------------- the feed (020)
# Every action that changes what the site shows adds one event to `feed.json` beside the index of the node that
# holds the artefact (its project, in the default layout): newest first, the newest FEED_MAX kept. The viewer's
# Feed view and its notifications read these files. Each repo writes only its own projects' files.
FEED_MAX = 500
PUBLISH_EVENTS = ("published", "republished", "rolled-back")


def feed_key(addr: str) -> str:
    return key(addr.rsplit("/", 1)[0] if "/" in addr else "", "_", "feed.json")


_AUTHORS: dict[str, str] = {}


def author_of(repo: "Repo | None", commit: str | None = None) -> str:
    """Who made it: the commit's git author, else this repo's `git config user.name`."""
    if repo is None:
        return ""
    k = commit or ""
    if k not in _AUTHORS:
        out = run("git", "-C", str(repo.root), "log", "-1", "--format=%an", commit, check=False).stdout.strip() if commit else ""
        _AUTHORS[k] = out or run("git", "-C", str(repo.root), "config", "user.name", check=False).stdout.strip()
    return _AUTHORS[k]


def _event(meta: dict, addr: str, action: str, at: str, commit: str | None, by: str, author: str, **extra) -> dict:
    vs = meta.get("versions") or []
    n = next((i + 1 for i, v in enumerate(vs) if commit and v["commit"] == commit), None)
    v = vs[n - 1] if n else {}
    ev = {"at": at, "action": action, "address": addr, "id": addr.rsplit("/", 1)[-1], "title": meta.get("title"),
          "kind": meta.get("artefact_kind"), "location": meta.get("location") or meta.get("source"), "commit": commit,
          "version": n, "subject": v.get("subject"), "author": author, "by": by, "tags": meta.get("tags") or [],
          **(thumb_fields(v) if v.get("thumb") else thumb_fields(meta)), **extra}
    return {k: v for k, v in ev.items() if v not in (None, "", [], {})} | {"action": action, "at": at}


def feed_history(b, parent: str, repo: "Repo | None" = None) -> list[dict]:
    """A feed made from what the records below `parent` already hold: each version as published, each move,
    a deletion or unpublishing. For a node with no feed yet, so the Feed starts with the history."""
    node = read_json(b, node_key(parent)) or {}
    out = []
    for name, ch in (node.get("children") or {}).items():
        if ch.get("kind") != "artefact":
            continue
        addr = key(parent, name) if parent else name
        meta = read_json(b, node_key(addr))
        if not meta:
            continue
        for v in meta.get("versions") or []:
            out.append(_event(meta, addr, "published", v["at"], v["commit"], v.get("by") or "cli", author_of(repo, v["commit"])))
        for m in meta.get("moves") or []:
            out.append(_event(meta, addr, "moved", m["at"], m.get("commit"), "cli", author_of(repo, m.get("commit")),
                              to=m.get("to"), **{"from": m.get("from")}))
        last = (meta.get("versions") or [{}])[-1].get("commit")
        if meta.get("deleted"):
            out.append(_event(meta, addr, "deleted", meta["deleted"], last, "cli", author_of(repo)))
        elif meta.get("unpublished") and meta.get("updated"):
            out.append(_event(meta, addr, "unpublished", meta["updated"], last, "cli", author_of(repo)))
    # the same second (a batch, or a test): the later version first, and a move or removal after its publish
    rank = {"moved": 1, "unpublished": 2, "deleted": 2}
    out.sort(key=lambda e: (e["at"], rank.get(e["action"], 0), e.get("version") or 0), reverse=True)
    return out[:FEED_MAX]


def feed_add(b, addr: str, ev: dict, repo: "Repo | None" = None) -> None:
    k = feed_key(addr)
    feed = read_json(b, k)
    if not feed:  # the first event: start from the history the records hold (without this event, if it's there)
        parent = addr.rsplit("/", 1)[0] if "/" in addr else ""
        same = lambda e: (e["address"], e["action"], e.get("commit")) == (ev["address"], ev["action"], ev.get("commit"))  # noqa: E731
        feed = {"v": 1, "events": [e for e in feed_history(b, parent, repo) if not same(e)]}
    feed["events"] = sorted([ev, *feed["events"]], key=lambda e: e["at"], reverse=True)[:FEED_MAX]
    feed["updated"] = ev["at"]
    b.put(k, (json.dumps(feed, indent=1, sort_keys=True) + "\n").encode(), "application/json; charset=utf-8")


def record_event(repo: "Repo", b, addr: str, action: str, commit: str | None = None, at: str | None = None,
                 by: str = "", **extra) -> dict:
    meta = read_json(b, node_key(addr)) or {}
    ev = _event(meta, addr, action, at or now(), commit or meta.get("current"), by or os.environ.get("SDLC_AGENT", "cli"),
                author_of(repo, commit if action in PUBLISH_EVENTS else None), **extra)
    feed_add(b, addr, ev, repo)
    push_queue(b, ev)
    return ev


# ----------------------------------------------------------------- Web Push (024)
# The CLI never talks to a push service. Events a command records on a target with `push: true` are queued here, and
# after the command one file per target goes to the bucket's outbox (_push/outbox/); the Worker's minute cron sends
# them to the owner's devices. A failed write never fails the command: it's a note in the output.
PUSH_OUTBOX, PUSH_MAX = "_push/outbox/", 200
_PUSH: dict[str, tuple] = {}


def push_queue(b, ev: dict) -> None:
    cfg = getattr(b, "cfg", None) or {}
    if cfg.get("push"):
        _PUSH.setdefault(str(cfg.get("bucket") or cfg.get("path")), (b, []))[1].append(ev)


def push_flush() -> str | None:
    """Write what this command queued, one outbox file per target. Returns a note for the output, or None."""
    notes = []
    while _PUSH:
        _, (b, evs) = _PUSH.popitem()
        key = f"{PUSH_OUTBOX}{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%f')}-{secrets.token_hex(3)}.json"
        try:
            b.put(key, json.dumps({"v": 1, "at": now(), "events": evs[:PUSH_MAX]}).encode(), "application/json")
            notes.append(f"{len(evs)} event{'s' if len(evs) != 1 else ''} queued for banners (sent within a minute)")
        except Exception as exc:  # noqa: BLE001  (a push is never worth failing a publish)
            notes.append(f"not queued for banners: {str(exc).strip().splitlines()[-1:] or exc}")
    return "; ".join(notes) or None


def viewer_files() -> dict[str, bytes]:
    """The viewer's pages, as uploaded: its folder's files, without the build stamp (dotfiles)."""
    return {p.name: p.read_bytes() for p in sorted(VIEWER_SRC.glob("*")) if p.is_file() and not p.name.startswith(".")}


def viewer_stamp() -> str:
    """When this copy of the viewer was last changed (ISO time), so a publish never puts an older viewer over a
    newer one. An installed pack carries it in `.built.json` (written by the build); a source checkout asks git,
    and a viewer with uncommitted changes counts as changed now. Empty when neither knows."""
    built = VIEWER_SRC / ".built.json"
    if built.is_file():
        try:
            return json.loads(built.read_text()).get("at") or ""
        except ValueError:
            return ""
    dirty = run("git", "status", "--porcelain", "--", ".", cwd=VIEWER_SRC, check=False)
    if dirty.returncode != 0:
        return ""
    if dirty.stdout.strip():
        return now()
    last = run("git", "log", "-1", "--format=%cI", "--", ".", cwd=VIEWER_SRC, check=False)
    return iso_utc(last.stdout.strip()) if last.returncode == 0 and last.stdout.strip() else ""


def viewer_commit() -> str:
    """The commit the viewer's sources came from (short; "+" for uncommitted changes), shown in its status bar."""
    built = VIEWER_SRC / ".built.json"
    if built.is_file():
        try:
            return json.loads(built.read_text()).get("commit") or ""
        except ValueError:
            return ""
    last = run("git", "log", "-1", "--format=%h", "--", ".", cwd=VIEWER_SRC, check=False)
    if last.returncode != 0 or not last.stdout.strip():
        return ""
    dirty = run("git", "status", "--porcelain", "--", ".", cwd=VIEWER_SRC, check=False)
    return last.stdout.strip() + ("+" if dirty.stdout.strip() else "")


def viewer_version(stamp: str) -> str:
    """The viewer's version, from when it was built (UTC): 2026.12.10-0830. Later builds sort later."""
    try:
        return dt.datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").strftime("%Y.%m.%d-%H%M")
    except ValueError:
        return ""


def iso_utc(t: str) -> str:
    """An ISO time in UTC with a Z, so two stamps compare as strings."""
    try:
        return dt.datetime.fromisoformat(t.replace("Z", "+00:00")).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return ""


def viewer_newer_live(current: dict | None, stamp: str) -> bool:
    """True when the target already has a viewer built later than this one: leave it alone."""
    live = (current or {}).get("built") or ""
    return bool(live) and (not stamp or live > stamp)


def ensure_viewer(b, force: bool = False) -> str:
    """Bring the target's viewer up to this pack's, unless the target's is newer. Says what it did."""
    files = viewer_files()
    if not files:
        return "none"
    version, stamp = tree_hash(files), viewer_stamp()
    current = read_json(b, "_viewer/version.json")
    if current and current.get("sha256") == version:
        return "unchanged"
    if not force and viewer_newer_live(current, stamp):
        return "kept-newer"
    for name, data in files.items():
        b.put(key("_viewer", name), data, ctype(name))
    b.put("_viewer/version.json", json.dumps({"sha256": version, "built": stamp, "at": now(), "version": viewer_version(stamp),
                                              "commit": viewer_commit()}).encode(), "application/json")
    return "updated"


def viewer(target: str | None = None, dry_run: bool = False, force: bool = False) -> dict:
    """Bring a target's viewer (the shared `_viewer/` pages every index uses) up to this pack's version,
    without publishing anything else. Publishing does this too; this is for a viewer-only change. A target
    whose viewer was built later than this one is left alone (an older install must not undo a newer viewer)
    unless `force`."""
    tname, tcfg = target_for(None, target)
    files = viewer_files()
    version, stamp = tree_hash(files), viewer_stamp()
    b = backend(tcfg)
    cur = read_json(b, "_viewer/version.json") or {}
    current = cur.get("sha256")
    out = {"target": tname, "files": sorted(files), "sha256": version, "built": stamp, "was": current,
           "was_built": cur.get("built"),
           "url": (tcfg.get("base_url") or "").rstrip("/") + "/" if tcfg.get("base_url") else None}
    if current == version:
        return {**out, "action": "unchanged"}
    if not force and viewer_newer_live(cur, stamp):
        return {**out, "action": "kept-newer",
                "note": "the target's viewer was built later than this one; --force replaces it anyway"}
    if dry_run:
        return {**out, "action": "would-update"}
    action = ensure_viewer(b, force)
    after = (read_json(b, "_viewer/version.json") or {}).get("sha256")  # read it back: an upload can be lost
    if after != version:
        raise Fail(f"the viewer upload didn't stick: the target reports {after}, not {version}")
    return {**out, "action": action}


def put_tree(b, prefix: str, files: dict[str, bytes]) -> None:
    for name, data in sorted(files.items()):
        b.put(key(prefix, name), data, ctype(name))


def put_version(b, prefix: str, files: dict[str, bytes]) -> None:
    """A version's files, written once. One already there with the same bytes is left as it is: a publish stopped
    after writing it can run again, where the bucket's lock would refuse the rewrite (042)."""
    for name, data in sorted(files.items()):
        k = key(prefix, name)
        try:
            b.put(k, data, ctype(name))
        except Fail:
            if b.get(k) != data:
                raise


# ----------------------------------------------------------------- pages in feature folders (adopted where they live)
#
# An adopted artefact is a page (or a folder of pages) that already lives in a feature folder,
# changes/<NNN>-*/ or changes/000-ARCHIVED/<chunk>/<NNN>-*/. It is never copied. Its identity is the
# feature's GitHub issue (the -iM- in the folder name) or else the feature's leading token, plus the
# path inside the feature; `source:` is only where it was last seen. When the feature is archived or
# renumbered, the page is found again (by that identity, else by following git's renames), its address
# (so its URL and versions) stays the same, and the move is recorded.

ARCHIVE = "000-ARCHIVED"
ISSUE = re.compile(r"-i(\d+)(?=-|$)")
HTML = (".html", ".htm")


def feature_of(rel: str) -> dict | None:
    """The feature folder a repo path is in: its folder, token (794, 599g), issue and the path inside it."""
    parts = rel.split("/")
    if len(parts) < 2 or parts[0] != "changes":
        return None
    i = 1
    if parts[1] == ARCHIVE:
        if len(parts) < 4:
            return None
        i = 3
    name = parts[i]
    token = name.split("-", 1)[0]
    if not token[:1].isdigit() or token.startswith("000"):
        return None  # 000-INDEX, 000-ARCHIVED and the like are not features
    m = ISSUE.search(name)
    return {"dir": "/".join(parts[:i + 1]), "name": name, "token": token,
            "issue": int(m.group(1)) if m else None, "inner": "/".join(parts[i + 1:])}


def feature_dirs(repo: "Repo") -> list[str]:
    """Every feature folder git knows, current and archived (untracked strays don't count)."""
    seen = []
    for d in sorted(repo.tracked_dirs()):
        f = feature_of(d)
        if f and f["dir"] == d:
            seen.append(d)
    return seen


def page_title(data: bytes, fallback: str) -> str:
    """<title>, else the first <h1>, else the file name: the same rule as a repo's own artefacts index."""
    import html as _html

    text = data.decode("utf-8", "replace")
    for pat in (r"<title[^>]*>(.*?)</title>", r"<h1[^>]*>(.*?)</h1>"):
        m = re.search(pat, text, re.I | re.S)
        if m:
            t = " ".join(_html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).split())
            if t:
                return t
    return fallback


REF = re.compile(r"""(?:src|href|poster|data)\s*=\s*["']([^"'#?]+)[^"']*["']|url\(\s*["']?([^"')#?]+)""", re.I)


def page_refs(data: bytes) -> list[str]:
    """The relative files a page or stylesheet points at (no schemes, no absolute paths, no anchors)."""
    out = []
    for m in REF.finditer(SCRIPT_BODY.sub(r"\1\2", data.decode("utf-8", "replace"))):
        ref = (m.group(1) or m.group(2) or "").strip()
        if not ref or ref.startswith(("/", "data:", "mailto:", "javascript:", "tel:")) or re.match(r"^[a-z][a-z0-9+.-]*:", ref, re.I):
            continue
        out.append(urllib.parse.unquote(ref))
    return list(dict.fromkeys(out))


def committed_path(repo: "Repo", rel: str, warn: list[str]) -> str | None:
    """`rel` as a committed file in this repo, following a committed symlink only when its target is
    committed in this repo too. None (with a warning) otherwise."""
    tracked = repo.tracked()
    if tracked.get(rel) == "file":
        return rel
    parts = rel.split("/")
    for i in range(len(parts), 0, -1):
        head = "/".join(parts[:i])
        if tracked.get(head) == "link":
            target = (repo.root / head).resolve()
            try:
                trel = target.relative_to(repo.root.resolve()).as_posix()
            except ValueError:
                warn.append(f"skipped {head}: a symlink to {target}, outside this repo")
                return None
            if trel not in tracked and trel not in repo.tracked_dirs():
                warn.append(f"skipped {head}: a symlink to {trel}, which is not committed")
                return None
            return committed_path(repo, "/".join([trel, *parts[i:]]), warn)
    return None


def rewrite_refs(data: bytes, mapping: dict[str, str]) -> bytes:
    """`data` with each mapped relative reference replaced (query and anchor kept)."""
    def sub(m: re.Match) -> str:
        g = 1 if m.group(1) is not None else 2
        raw = m.group(g)
        new = mapping.get(urllib.parse.unquote(raw.strip()))
        if new is None:
            return m.group(0)
        s, e = m.start(g) - m.start(0), m.end(g) - m.start(0)
        return m.group(0)[:s] + new + m.group(0)[e:]
    return REF.sub(sub, data.decode("utf-8", "replace")).encode("utf-8")


def unit_files(repo: "Repo", aid: str, art: dict, location: str, warn: list[str],
               others: dict[str, str] | None = None, addr: str | None = None) -> tuple[dict[str, bytes], list[str]]:
    """An adopted artefact's files (name inside the artefact → bytes) and the repo paths they came from.
    `others` maps the locations of the other folder artefacts to their addresses: a page that links into
    one gets a link to that artefact's published copy instead of its own copy of the files."""
    others = {k: v for k, v in (others or {}).items() if k != location}
    tracked = repo.tracked()
    files: dict[str, bytes] = {}
    used: list[str] = []
    if art.get("unit") == "folder":
        for rel in sorted(p for p in tracked if p.startswith(location + "/")):
            name = rel[len(location) + 1:]
            if tracked[rel] == "link":
                real = committed_path(repo, rel, warn)
                if real is None:
                    continue
                if real in repo.tracked_dirs():
                    for sub in sorted(p for p in tracked if p.startswith(real + "/") and tracked[p] == "file"):
                        files[f"{name}/{sub[len(real) + 1:]}"] = (repo.root / sub).read_bytes()
                        used.append(sub)
                    continue
                rel = real
            files[name] = (repo.root / rel).read_bytes()
            used.append(rel)
        for n in [n for n in files if n.lower().endswith(".md")]:  # notes, rendered beside themselves
            page = n[:-3] + ".html"
            if page not in files:
                text = files[n].decode("utf-8", "replace")
                m = re.search(r"^#\s+(.+)$", text, re.M)
                files[page] = render_md(text, m.group(1).strip() if m else posixpath.basename(n))
        if "index.html" not in files:
            files["index.html"] = folder_index(art.get("title") or aid, files)
    else:
        page_dir = location.rsplit("/", 1)[0]
        data = (repo.root / location).read_bytes()
        files["index.html"] = data
        used.append(location)
        linked = set()
        queue = [(location, "index.html")]
        while queue:
            at_rel, name_here = queue.pop()
            body = files[name_here]
            base = at_rel.rsplit("/", 1)[0]
            mapping = {}
            # paths a script names (fetched when the page runs): a file, or every file in a folder
            named = [ref for kind, ref in refs_in(name_here, body) if kind == "script"]
            if name_here.lower().endswith((".js", ".mjs", *HTML)):
                text = body.decode("utf-8", "replace")
                scripts = text if name_here.lower().endswith((".js", ".mjs")) else "\n".join(SCRIPT.findall(text))
                named += [lit for _q, lit in LOOSE.findall(scripts)]
            is_js = name_here.lower().endswith((".js", ".mjs"))
            for ref in named:
                if _external(ref) or ref.startswith("/"):
                    continue
                target = posixpath.normpath(posixpath.join(page_dir, _bare(ref)))
                if is_js:  # an import resolves from the module's own folder
                    own = posixpath.normpath(posixpath.join(base, _bare(ref)))
                    if own in tracked or any(q.startswith(own + "/") for q in tracked):
                        target = own
                if not target.startswith(page_dir + "/"):
                    continue
                for rel in [target] if target in tracked else sorted(
                        q for q in tracked if q.startswith(target + "/") and tracked[q] == "file"):
                    name = rel[len(page_dir) + 1:]
                    if name not in files:
                        real = committed_path(repo, rel, warn)
                        if real is not None:
                            files[name] = (repo.root / real).read_bytes()
                            used.append(real)
                            if name.lower().endswith(".css") or (name.lower().endswith((".js", ".mjs"))
                                                                  and not _bundle(name)):
                                queue.append((rel, name))  # its own imports come too (a stylesheet's
                                # url()s always: they are paths even in a vendored copy under _deps/)
                            elif name.lower().endswith((".js", ".mjs")) and "/npm/" in rel:
                                queue.append((rel, name))  # a copied-in npm module: follow its imports
            for ref in page_refs(body):
                target = os.path.normpath(f"{base}/{ref}")
                owner = next((loc for loc in others if target == loc or target.startswith(loc + "/")), None)
                if owner and addr:
                    inner = target[len(owner) + 1:] if target != owner else ""
                    here = f"{addr}/{name_here}".rsplit("/", 1)[0]
                    mapping[ref] = os.path.relpath(f"{others[owner]}/{inner}".rstrip("/"), here) + ("" if inner else "/")
                    linked.add(owner)
                    continue
                if not (target + "/").startswith(page_dir + "/"):
                    continue  # outside its folder: `check` reports it
                name = target[len(page_dir) + 1:]
                if name in files or target == location:
                    continue
                real = committed_path(repo, target, warn)
                if real is None:
                    continue  # not committed: `check` reports it as missing
                files[name] = (repo.root / real).read_bytes()
                used.append(real)
                if name.endswith((".css", ".html", ".htm", ".js", ".mjs")):
                    queue.append((target, name))
            if mapping:
                files[name_here] = rewrite_refs(body, mapping)
        if linked:
            warn.append("links into other artefacts point at their published copies: " + ", ".join(sorted(linked)))
    return files, used


def fetched_too(repo: "Repo", files: dict[str, bytes], used: list[str], location: str, warn: list[str],
                addr: str) -> None:
    """A file artefact also takes the committed files beside it that its page fetches when it loads
    (paths a script builds, which no markup names). Needs Chrome; without it, nothing is added."""
    page_dir = location.rsplit("/", 1)[0]
    for _round in range(3):
        seen = loaded_requests(files, addr)
        added = False
        for urls in (seen or {}).values():
            for u in urls:
                if _external(u):
                    continue
                path = posixpath.normpath(_bare(u))
                if not path.startswith(f"/{addr}/"):
                    continue
                name = path[len(addr) + 2:]
                if name in files:
                    continue
                real = committed_path(repo, f"{page_dir}/{name}", warn)
                if real is not None:
                    files[name] = (repo.root / real).read_bytes()
                    used.append(real)
                    added = True
        if not added:
            return


def natural(s: str) -> list:
    """A sort key that puts v2 before v10."""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def folder_index(title: str, files: dict[str, bytes]) -> bytes:
    """The entry for a folder artefact with no index.html of its own: every page in it, grouped by
    subfolder (each round of a study), in natural order, each with its title."""
    pages = sorted((n for n in files if n.lower().endswith(HTML)), key=natural)
    groups: dict[str, list[str]] = {}
    for n in pages:
        groups.setdefault(posixpath.dirname(n), []).append(n)
    parts = [f"<h1>{_esc(title)}</h1>"]
    for folder in sorted(groups, key=natural):
        items = "".join(
            f'<li><a href="{urllib.parse.quote(n)}">{_esc(page_title(files[n], posixpath.basename(n)))}</a>'
            f' <small style="color:#888">{_esc(n)}</small></li>' for n in groups[folder])
        parts.append((f"<h2>{_esc(folder)}</h2>" if folder else "") + f"<ul>{items}</ul>")
    return PAGE.format(title=_esc(title), body="".join(parts)).encode()


def follow_renames(repo: "Repo", old: str) -> str | None:
    """Where git's history says `old` (a file or a folder) went, following every rename in order."""
    log = run("git", "-C", str(repo.root), "log", "-M", "--diff-filter=R", "--name-status", "--format=",
              "--reverse", "--", "changes" if old.startswith("changes/") else ".", check=False).stdout
    cur, moved = old, False
    for line in log.splitlines():
        parts = line.split("\t")
        if len(parts) != 3 or not parts[0].startswith("R"):
            continue
        a, b = parts[1], parts[2]
        if a == cur:
            cur, moved = b, True
        elif a.startswith(cur + "/") and b.endswith(a[len(cur):]):
            cur, moved = b[:len(b) - len(a) + len(cur)], True
    return cur if moved else None


def locate(repo: "Repo", aid: str, art: dict) -> str:
    """Where an artefact's files are now, as a repo path."""
    if "path" not in art:
        src = art.get("source", f"artefacts/{aid}")
        if not repo.committed(src):  # moved with git mv (and committed): follow it, so no one edits source: by hand
            moved = follow_renames(repo, src)
            if moved and repo.committed(moved):
                return moved
        return src
    src = art.get("source")
    if src and repo.committed(src):
        return src
    hits = []
    for d in feature_dirs(repo):
        f = feature_of(d + "/x")
        same = (f["issue"] == art["issue"]) if art.get("issue") else (f["token"] == str(art.get("feature")))
        if same and repo.committed(f"{d}/{art['path']}"):
            hits.append(f"{d}/{art['path']}")
    if len(hits) > 1:
        raise Fail(f"{aid}: {art['path']} is in more than one feature folder ({', '.join(hits)}) — "
                   f"say which with `source:` in artefacts.yaml")
    if hits:
        return hits[0]
    moved = follow_renames(repo, src) if src else None
    if moved and repo.committed(moved):
        return moved
    raise Fail(f"{aid}: can't find {art['path']} (last seen at {src}) in any feature folder, or in git's renames")


def relocated(art: dict, location: str) -> bool:
    """Record a new location in the entry (identity kept). True when something changed."""
    if art.get("source") == location:
        return False
    art["source"] = location
    f = feature_of(location)
    if f and "path" in art:
        art["path"] = f["inner"]
    return True


def discover(repo: "Repo") -> list[dict]:
    """Every committed page in every feature folder, grouped into artefacts: a folder of pages (one
    holding index.html, or more than one page) is one artefact; any other page is one, with the
    files it links to beside it."""
    tracked = repo.tracked()
    units: dict[str, dict] = {}
    for rel in sorted(p for p, kind in tracked.items() if kind == "file" and p.endswith(HTML)):
        f = feature_of(rel)
        if not f or not f["inner"] or "_deps" in rel.split("/"):
            continue
        inner = f["inner"].split("/")
        unit, kind = rel, "file"
        for depth in range(1, len(inner)):  # the outermost folder below the feature that holds a set of pages
            folder = f"{f['dir']}/{'/'.join(inner[:depth])}"
            pages = [p for p in tracked if p.startswith(folder + "/") and "/" not in p[len(folder) + 1:]
                     and p.endswith(HTML) and tracked[p] == "file"]
            if f"{folder}/index.html" in tracked or len(pages) > 1:
                unit, kind = folder, "folder"
                break
        if unit not in units:
            ff = feature_of(unit)
            units[unit] = {"location": unit, "unit": kind, "feature": ff["token"], "issue": ff["issue"],
                           "path": ff["inner"]}
    return list(units.values())


def adopt(repo: Repo, paths: list[str], from_index: str | None, all_features: bool, dry_run: bool,
          tags: list[str] | None = None) -> dict:
    """Register pages where they live (no copy, no starter). Safe to repeat: known pages are left
    alone, moved ones get their new location."""
    cfg = repo.config()
    arts = cfg["artefacts"]
    found = {u["location"]: u for u in discover(repo)}
    by_page: dict[str, str] = {}
    for loc, u in found.items():
        if u["unit"] == "folder":
            for p in repo.tracked():
                if p.startswith(loc + "/") and p.endswith(HTML):
                    by_page[p] = loc
        else:
            by_page[loc] = loc
    wanted: list[str] = []
    unknown: list[str] = []
    plain: list[str] = []
    asked = list(paths)
    if from_index:
        text = (repo.root / from_index).read_text(encoding="utf-8")
        base = os.path.dirname(from_index)
        for target in re.findall(r"\]\(\s*<?([^)\s>]+\.html?)", text) + re.findall(r"href=[\"']([^\"'#?]+\.html?)", text):
            asked.append(os.path.normpath(os.path.join(base, urllib.parse.unquote(target))))
        text = re.sub(r"\[[^\]]*\]\([^)]*\)|<a\b[^>]*>.*?</a>", " ", text, flags=re.S)  # links counted once, by target
        asked += re.findall(r"[\w.\-/]+\.html?", text)
    for p in asked:
        p = p.strip().lstrip("./").rstrip("/")
        hit = next((c for c in (p, f"changes/{p}") if c in found), None) or \
            next((c for c in (p, f"changes/{p}") if c in by_page), None)
        if hit:
            wanted.append(by_page.get(hit, hit) if hit not in found else hit)
            continue
        folder = next((c for c in (p, f"changes/{p}") if c in repo.tracked_dirs()), None)
        f = feature_of(folder) if folder else None
        if folder and f and f["inner"] and any(
                q.startswith(folder + "/") and q.lower().endswith((*HTML, ".md")) for q in repo.tracked()):
            # a folder named outright is one artefact, its pages in subfolders (the rounds of a study) included
            found[folder] = {"location": folder, "unit": "folder", "feature": f["token"], "issue": f["issue"],
                             "path": f["inner"]}
            wanted.append(folder)
        elif p and (repo.committed(p) or p in repo.tracked_dirs()):
            plain.append(p)  # anywhere else in the repo: a page, a Markdown file, a PDF, or a folder of them
        else:
            unknown.append(p)
    if all_features:
        wanted += list(found)
    known: dict[str, str] = {}
    moved = []
    for aid, art in arts.items():
        if "path" not in art:
            continue
        try:
            loc = locate(repo, aid, art)
        except Fail:
            continue
        if relocated(art, loc):
            moved.append(aid)
        known[loc] = aid
    added = []
    folders = {loc for loc, aid in known.items() if arts[aid].get("unit") == "folder"} | \
              {loc for loc in wanted if found[loc]["unit"] == "folder"}
    for loc in dict.fromkeys(wanted):
        if loc in known or any(loc.startswith(fd + "/") for fd in folders):
            continue  # registered already, or inside a folder artefact
        u = found[loc]
        anchor = f"i{u['issue']}" if u["issue"] else u["feature"].lower()
        stem = re.sub(r"\.html?$", "", u["path"])
        if stem.lower().startswith("artefacts/"):
            stem = stem[len("artefacts/"):]  # changes/NNN-*/artefacts/<name>/: the convention, not part of the name
        if stem.lower().startswith(u["feature"].lower() + "."):
            stem = stem[len(u["feature"]) + 1:]  # 782.03-WIZARD-MOCKUP → 03-WIZARD-MOCKUP
        aid = slug(f"{anchor}-{stem}")[:90].strip("-")
        base, n = aid, 2
        while aid in arts:
            aid, n = f"{base}-{n}", n + 1
        main = loc if u["unit"] == "file" else (f"{loc}/index.html" if (repo.root / loc / "index.html").exists() else None)
        title = page_title((repo.root / main).read_bytes(), Path(loc).name) if main else Path(loc).name
        entry = {"title": title, "kind": "html", "unit": u["unit"], "feature": u["feature"], "path": u["path"],
                 "source": loc}
        if u["issue"]:
            entry["issue"] = u["issue"]
        if tags:
            entry["tags"] = norm_tags(tags)
        when = first_commit_date(repo.root, loc)
        if when:
            entry["created"] = when
        arts[aid] = entry
        known[loc] = aid
        added.append({"id": aid, "source": loc, "unit": u["unit"], "title": title})
    sources = {a.get("source") for a in arts.values()}
    for loc in dict.fromkeys(plain):
        if loc in known or loc in sources or any(loc.startswith(fd + "/") for fd in folders):
            continue
        entry = plain_entry(repo, loc)
        if not entry:
            unknown.append(f"{loc} (not a page, Markdown or PDF, or a folder of them)")
            continue
        base = slug(Path(loc).stem if Path(loc).stem.lower() != "index" else Path(loc).parent.name)[:90].strip("-")
        aid, n = base, 2
        while aid in arts:
            aid, n = f"{base}-{n}", n + 1
        if tags:
            entry["tags"] = norm_tags(tags)
        arts[aid] = entry
        sources.add(loc)
        added.append({"id": aid, "source": loc, "kind": entry["kind"], "title": entry["title"]})
    if not dry_run and (added or moved):
        save_yaml(repo.config_path, cfg)
    return {"added": added, "moved": moved, "known": len(known) - len(added), "not_found": unknown,
            **({"dry_run": True} if dry_run else {})}


def plain_entry(repo: "Repo", loc: str) -> dict | None:
    """The registry entry for a committed file or folder outside the feature folders, registered where it is:
    {title, source, kind, created}; None when it isn't a page, Markdown or PDF (or a folder holding them)."""
    kinds = {".html": "html", ".htm": "html", ".md": "md", ".pdf": "pdf"}
    if loc in repo.tracked_dirs():
        inside = sorted(q for q in repo.tracked() if q.startswith(loc + "/"))
        main = next((q for q in (f"{loc}/index.html", f"{loc}/index.md") if q in inside), None) or \
            next((q for q in inside if Path(q).suffix.lower() in kinds), None)
    else:
        main = loc
    kind = kinds.get(Path(main).suffix.lower()) if main else None
    if not kind:
        return None
    data = (repo.root / main).read_bytes()
    name = Path(loc).stem if Path(loc).stem.lower() != "index" else Path(loc).parent.name
    if kind == "md":
        m = re.search(r"^#\s+(.+)$", data.decode("utf-8", "replace"), re.M)
        title = m.group(1).strip() if m else name
    elif kind == "html":
        title = page_title(data, name)
    else:
        title = re.sub(r"[-_]+", " ", name).strip().capitalize() or name
    entry = {"title": title, "source": loc, "kind": kind}
    when = first_commit_date(repo.root, loc)
    if when:
        entry["created"] = when
    return entry


# ----------------------------------------------------------------- tags
#
# Tags are words on an artefact (`tags: [wizard, ux]` in artefacts.yaml): the viewer shows them and
# searches by them (#wizard), and the commands take --tag to pick artefacts. A tag change publishes no
# new version: the next publish only updates the artefact's record and its folder pages.

TAGWORD = re.compile(r"^[a-z0-9][a-z0-9._-]{0,39}$")


def norm_tags(words) -> list[str]:
    out = []
    for w in words or []:
        t = str(w).strip().lower().lstrip("#")
        if not TAGWORD.match(t):
            raise Fail(f"tag {w!r}: use lowercase letters, digits, '.', '_' or '-' (up to 40), like 'wizard' or 'v2'")
        if t not in out:
            out.append(t)
    return sorted(out)


def tags_of(art: dict) -> list[str]:
    return sorted(art.get("tags") or [])


def has_tags(art: dict, wanted: list[str] | None) -> bool:
    """Every wanted tag is on the artefact (no wanted tags: every artefact)."""
    return not wanted or set(norm_tags(wanted)) <= set(tags_of(art))


def describe_of(art: dict) -> str:
    """An artefact's description: commentary on it, kept in artefacts.yaml and shown with it in the viewer."""
    return " ".join(str(art.get("description") or "").split())


def set_description(meta: dict, desc: str) -> None:
    if desc:
        meta["description"] = desc
    else:
        meta.pop("description", None)


def describe(repo: Repo, aid: str, text: str | None = None, clear: bool = False) -> dict:
    """Show, set or clear (--clear) an artefact's description."""
    cfg = repo.config()
    if aid not in cfg["artefacts"]:
        repo.artefact(aid)  # the "no artefact" error
    art = cfg["artefacts"][aid]
    if text is None and not clear:
        return {"id": aid, "description": describe_of(art)}
    desc = "" if clear else " ".join(text.split())
    if desc:
        art["description"] = desc
    else:
        art.pop("description", None)
    save_yaml(repo.config_path, cfg)
    return {"id": aid, "description": desc, "next": "commit artefacts.yaml, then publish --changed to show it"}


def retitle(repo: Repo, aid: str, text: str | None = None) -> dict:
    """Show or set an artefact's title (its name in the viewer). The next publish shows it: a new version where the
    title is in the page the publisher makes (Markdown, a PDF's page), else only the record changes."""
    cfg = repo.config()
    if aid not in cfg["artefacts"]:
        repo.artefact(aid)  # the "no artefact" error
    art = cfg["artefacts"][aid]
    if text is None:
        return {"id": aid, "title": art.get("title") or aid}
    title = " ".join(text.split())
    if not title:
        raise Fail("a title can't be empty")
    art["title"] = title
    save_yaml(repo.config_path, cfg)
    return {"id": aid, "title": title, "next": "commit artefacts.yaml, then publish it to show the new title"}


def tag(repo: Repo, aid: str, add: list[str], remove: bool = False) -> dict:
    """Add tags to an artefact, or remove them (--remove)."""
    cfg = repo.config()
    if aid not in cfg["artefacts"]:
        repo.artefact(aid)  # the "no artefact" error
    art = cfg["artefacts"][aid]
    words = norm_tags(add)
    now_tags = sorted(set(tags_of(art)) - set(words)) if remove else norm_tags(tags_of(art) + words)
    if now_tags:
        art["tags"] = now_tags
    else:
        art.pop("tags", None)
    save_yaml(repo.config_path, cfg)
    return {"id": aid, "tags": now_tags, "next": "commit artefacts.yaml, then publish --changed to show it"}


def tag_list(repo: Repo) -> dict:
    """Every tag in use, with its artefacts."""
    out: dict[str, list[str]] = {}
    for aid, art in repo.config()["artefacts"].items():
        for t in tags_of(art):
            out.setdefault(t, []).append(aid)
    return {"tags": dict(sorted(out.items()))}


# ----------------------------------------------------------------- operations


# ----------------------------------------------------------------- self-contained pages
#
# An artefact is self-contained. Anything of ours it depends on (stylesheets, scripts, icons, our own
# libraries) is a snapshot copied into it, not a reference. It may load a pinned third-party URL (a CDN
# address with an exact version), with a warning. Anything else it loads from outside itself is an
# error: `check` finds them (in the markup, and by loading the page in headless Chrome, which catches
# what scripts fetch), `publish` refuses them, and `vendor` copies our files in from their repo at a
# pinned commit and rewrites the references.

TAG = re.compile(r"""<([a-zA-Z][\w-]*)((?:[^>"']|"[^"]*"|'[^']*')*)>""")
ATTR = re.compile(r"""([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
CSSREF = re.compile(r"""url\(\s*["']?([^"')]+?)["']?\s*\)|@import\s+["']([^"']+)["']""", re.I)
JSLIT = re.compile(r"""(["'`])((?:https?:)?//[^"'`\s]+|\.{0,2}/[^"'`\s]+)\1""")
SCRIPT = re.compile(r"<script\b(?![^>]*\bsrc\s*=)[^>]*>(.*?)</script>", re.I | re.S)
SCRIPT_BODY = re.compile(r"(<script\b[^>]*>).*?(</script>)", re.I | re.S)
STYLE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.I | re.S)
NAV_RELS = {"canonical", "alternate", "next", "prev", "author", "help", "license", "bookmark",
            "preconnect", "dns-prefetch"}  # hints and links, not loads
NAMESPACE = re.compile(r"^(?:https?:)?//www\.w3\.org/", re.I)  # xmlns and createElementNS strings, never fetched
LOOSE = re.compile(r"""(["'`])([\w@.-]+(?:/[\w@.-]*)+)\1""")  # 'shots/' or 'a/b.png' in a script
PINNED = re.compile(r"@v?\d+\.\d+\.\d+|/v?\d+\.\d+\.\d+(?:[/-]|$)|[?&]v(?:ersion)?=\d+\.\d+\.\d+")
SKIP = re.compile(r"^(?:#|data:|blob:|mailto:|tel:|javascript:|about:)|\$\{|\{\{", re.I)


def refs_in(name: str, data: bytes) -> list[tuple[str, str]]:
    """(kind, ref) for each reference in a page, stylesheet or script. kind: "dep" (loaded with the
    page), "nav" (a link the reader may follow) or "script" (a path a script mentions; it may fetch it)."""
    text = data.decode("utf-8", "replace")
    low = name.lower()
    out: list[tuple[str, str]] = []
    if low.endswith((*HTML, ".svg")):
        markup = SCRIPT_BODY.sub(r"\1\2", text)  # script text is code, not markup: removed before any markup scan
        for m in TAG.finditer(markup):
            tag = m.group(1).lower()
            attrs = {k.lower(): (a if a else b) for k, a, b in ATTR.findall(m.group(2))}
            rels = set(attrs.get("rel", "").lower().split())
            nav = tag in ("a", "area", "form") or (tag == "link" and bool(rels & NAV_RELS))
            for k in ("src", "href", "poster", "data", "action", "xlink:href"):
                if attrs.get(k):
                    out.append(("nav" if nav else "dep", attrs[k].strip()))
            for part in (attrs.get("srcset") or "").split(","):
                if part.strip():
                    out.append(("dep", part.strip().split()[0]))
            if attrs.get("style"):
                out += [("dep", a or b) for a, b in CSSREF.findall(attrs["style"])]
        for body in STYLE.findall(markup):
            out += [("dep", a or b) for a, b in CSSREF.findall(body)]
        for body in SCRIPT.findall(text):
            out += [("script", lit) for _q, lit in JSLIT.findall(body)]
    elif low.endswith(".css"):
        out += [("dep", a or b) for a, b in CSSREF.findall(text)]
    elif low.endswith((".js", ".mjs")):
        out += [("script", lit) for _q, lit in JSLIT.findall(text)]
    seen, refs = set(), []
    for kind, ref in out:
        ref = ref.strip()
        if ref and not SKIP.search(ref) and (kind, ref) not in seen:
            seen.add((kind, ref))
            refs.append((kind, ref))
    return refs


def _bare(ref: str) -> str:
    return urllib.parse.unquote(re.split(r"[?#]", ref, maxsplit=1)[0])


def _external(ref: str) -> bool:
    return ref.startswith("//") or bool(re.match(r"^[a-z][a-z0-9+.-]*:", ref, re.I))


def _has(files: dict[str, bytes], inner: str) -> bool:
    inner = inner.strip("/")
    return (inner in files or f"{inner}/index.html" in files or (not inner and "index.html" in files)
            or any(n.startswith(inner + "/") for n in files))


def classify(kind: str, ref: str, where: str, addr: str, files: dict[str, bytes],
             others: dict[str, str], runtime: bool = False) -> tuple[str, str] | None:
    """("error" | "warning", why) for one reference, or None when it is fine. `where` is the folder
    (inside the artefact) the reference is resolved from; `others` maps other artefacts' addresses to ids."""
    if _external(ref):
        if kind == "nav" or not ref.lower().startswith(("http:", "https:", "//")) or NAMESPACE.search(ref):
            return None
        if kind == "script" and not runtime:
            return None  # a URL in a script counts only if the page, loaded, really asks for it
        if PINNED.search(ref):
            return "warning", "third-party, pinned (it loads from outside the artefact)"
        return "error", "an outside URL with no exact version: pin it (name@1.2.3) or copy it in"
    bare = _bare(ref)
    full = posixpath.normpath(bare if bare.startswith("/") else posixpath.join("/", addr, where, bare))
    me = "/" + addr
    if full == me or full.startswith(me + "/"):
        inner = full[len(me):].strip("/")
        if _has(files, inner):
            return None
        if kind == "nav":
            return "warning", "links to a file the artefact doesn't have"
        if kind == "script" and not runtime:
            return None if bare.endswith("/") else ("warning", "a script mentions a file the artefact doesn't have")
        return "error", "missing from the artefact" + (" (fetched when the page loads)" if runtime else "")
    other = next((oid for oaddr, oid in others.items() if full == "/" + oaddr or full.startswith(f"/{oaddr}/")), None)
    if other:
        return None if kind == "nav" else ("warning", f"loads from artefact {other}'s published copy")
    if kind == "nav":
        return "warning", "a link that leaves the artefact (broken once published)"
    if kind == "script" and not runtime:
        return "warning", "a script mentions a path outside the artefact (the page load check decides)"
    return "error", ("fetched when the page loads, from " if runtime else "") + \
        "outside the artefact: make it self-contained first (artefacts.py vendor)"


def _quiet_server(folder: Path):
    import http.server
    import threading

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(folder), **k)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def page_requests(folder: Path, pages: list[str]) -> dict[str, list[str]] | None:
    """Load each page (a path under `folder`) in headless Chrome, served from `folder` on localhost, and
    return what each page asked for: its own requests only, from the net log, as absolute URLs (local
    ones as /paths). Outside hosts don't resolve, so nothing leaves the machine. None without Chrome."""
    chrome = find_chrome()
    if not chrome or os.environ.get("SDLC_ARTEFACTS_RUNTIME") == "0":
        return None
    srv = _quiet_server(folder)
    origin = f"http://127.0.0.1:{srv.server_address[1]}"
    out: dict[str, list[str]] = {}
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            for i, page in enumerate(pages):
                log = Path(tmp) / f"net{i}.json"
                url = f"{origin}/{urllib.parse.quote(page)}"
                try:
                    run_browser([chrome, *CHROME_ARGS(), "--headless=new", "--disable-gpu", "--no-first-run",
                                    "--disable-background-networking", "--disable-component-update",
                                    "--disable-sync", "--no-default-browser-check",
                                    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                                    f"--user-data-dir={tmp}/profile", f"--log-net-log={log}",
                                    "--virtual-time-budget=4000", "--dump-dom", url], 90)
                except (OSError, subprocess.TimeoutExpired):
                    continue
                try:
                    events = json.loads(log.read_text(encoding="utf-8", errors="replace")).get("events", [])
                except (OSError, ValueError):
                    continue
                got = []
                for e in events:
                    prm = e.get("params") or {}
                    u = prm.get("url")
                    if u and prm.get("initiator") == origin and u != url:
                        u = u[len(origin):] if u.startswith(origin) else u
                        if u not in got and u != "/favicon.ico":
                            got.append(u)
                out[page] = got
    finally:
        srv.shutdown()
    return out


_LOADS: dict[tuple[str, str], dict | None] = {}


def loaded_requests(files: dict[str, bytes], addr: str, site: Path | None = None,
                    pages: list[str] | None = None) -> dict[str, list[str]] | None:
    """page_requests for an artefact's files served at its address (remembered for this run)."""
    k = (addr, tree_hash(files))
    if k not in _LOADS:
        pages = pages or sorted(n for n in files if n.lower().endswith(HTML))
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            if site is None:
                site = Path(tmp)
                for name, data in files.items():
                    dest = site / addr / name
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(data)
            _LOADS[k] = page_requests(site, [f"{addr}/{p}" for p in pages[:12]])
    return _LOADS[k]


def check_files(files: dict[str, bytes], addr: str, others: dict[str, str] | None = None,
                runtime: bool = True) -> dict:
    """Is this artefact self-contained? {"errors": [...], "warnings": [...], "runtime": bool}:
    every reference in its pages, stylesheets and scripts, then (with Chrome) every request its pages
    make when loaded."""
    others = {k: v for k, v in (others or {}).items() if k != addr}
    errors, warnings = [], []

    def note(level_why, name, ref):
        if level_why:
            level, why = level_why
            line = f"{name}: {ref} — {why}"
            target = errors if level == "error" else warnings
            if line not in target:
                target.append(line)

    pages = sorted(n for n in files if n.lower().endswith(HTML))
    for name, data in sorted(files.items()):
        bytes_say = ext_disagrees(name, data)
        if bytes_say:
            warnings.append(f"{name}: its bytes are a {bytes_say} file, so it would be served with the wrong "
                            f"content type; rename it (re-vendor names fetched files from their bytes)")
        if not name.lower().endswith((*HTML, ".css", ".svg", ".js", ".mjs")):
            continue
        here = posixpath.dirname(name)
        for kind, ref in refs_in(name, data):
            # a script's paths resolve against the page that runs it: take the first page in its folder
            where = here
            if kind == "script" and name.lower().endswith((".js", ".mjs")):
                # an import resolves from the module's own folder; a fetch from the page that runs it
                if classify(kind, ref, here, addr, files, others) is None:
                    continue
                where = posixpath.dirname(next((p for p in pages if posixpath.dirname(p) == here), pages[0] if pages else name))
            note(classify(kind, ref, where, addr, files, others), name, ref)
    loaded = False
    if runtime and pages:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            site = Path(tmp)
            for name, data in files.items():
                dest = site / addr / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
            seen = loaded_requests(files, addr, site, pages)
        if seen is not None:
            loaded = True
            for page, urls in seen.items():
                name = page[len(addr) + 1:]
                for u in urls:
                    shown = u if _external(u) else posixpath.relpath(_bare(u), posixpath.dirname("/" + page))
                    note(classify("dep", u, "", addr, files, others, runtime=True), name, shown)
    return {"errors": errors, "warnings": warnings, "runtime": loaded}


def all_addresses(repo: Repo, cfg: dict, tcfg: dict | None) -> dict[str, str]:
    """Every artefact's address → its id (links into another artefact are allowed)."""
    out = {}
    for oid, o in (cfg.get("artefacts") or {}).items():
        try:
            out[address_of(repo, cfg, o, oid, tcfg)] = oid
        except Fail:
            continue
    return out


def check(repo: Repo, aid: str | None, target: str | None = None, runtime: bool = True,
          tag_filter: list[str] | None = None) -> dict:
    """`check ID`, `check PATH` or `check` (every artefact): self-contained or not, without publishing anything.
    Read-only, and it needs no setup: with no artefacts.yaml only a PATH can be checked, and with no target
    links to other artefacts aren't resolved (they're reported like any other link out of the page)."""
    notes = []
    try:
        cfg = repo.config()
    except Fail:
        cfg = None
    try:
        _t, tcfg = target_for(cfg, target)
    except Fail:
        if target:
            raise
        tcfg = None
        notes.append("no target set up: links to other artefacts aren't resolved")
    arts = (cfg or {}).get("artefacts") or {}
    adhoc = {}
    if aid and aid not in arts:  # a page or folder that isn't registered: check it where it is
        rel = aid.rstrip("/")
        if not (repo.root / rel).exists():
            raise Fail(f"{aid!r} is neither an artefact in {repo.config_path} nor a path in this repo"
                       if cfg else f"{aid!r} is not a path in this repo (and there's no {repo.config_path} yet)")
        p = repo.root / rel
        adhoc[rel] = ({"path": p.name, "source": rel, "unit": "file"} if p.is_file() and p.suffix in (".html", ".htm")
                      else {"source": rel})
    elif not aid and cfg is None:
        raise Fail(f"no {repo.config_path} yet: name a page or folder to check (`check changes/123-x/page.html`), "
                   f"or register pages with `adopt` first")
    known = all_addresses(repo, cfg, tcfg) if cfg and tcfg else {}
    rows, bad = [], 0
    ids = [aid] if aid else [k for k, v in arts.items() if has_tags(v, tag_filter)]
    for oid in ids:
        o = adhoc.get(oid.rstrip("/")) or repo.artefact(oid)
        try:
            src = repo.root / locate(repo, oid, o)
            files, _c, _k, _m, warn = version_files(repo, oid, o, src, cfg, tcfg)
            addr = (address_of(repo, cfg, o, oid, tcfg) if cfg and tcfg and oid in arts
                    else "check/" + re.sub(r"[^a-z0-9]+", "-", oid.lower()).strip("-"))
            res = check_files(files, addr, known, runtime)
        except Fail as exc:
            bad += 1
            rows.append({"id": oid, "result": "failed", "error": str(exc).splitlines()[0]})
            continue
        bad += bool(res["errors"])
        rows.append({"id": oid, "result": "not self-contained" if res["errors"] else "ok",
                     **({"errors": res["errors"]} if res["errors"] else {}),
                     **({"warnings": warn + res["warnings"]} if warn or res["warnings"] else {}),
                     "page_load_checked": res["runtime"]})
    return {"artefacts": rows, "not_ok": bad, **({"notes": notes} if notes else {}),
            **({"ok": False, "failed": bad} if bad else {})}


# ----------------------------------------------------------------- vendor: make a page self-contained


def _repo_of(root: Path, rel: str) -> Path:
    """The git repo a workspace path belongs to: the nearest folder above it (that exists) holding .git."""
    p = root / rel
    while True:
        if (p / ".git").exists():
            return p
        if p == root or p.parent == p:
            return root
        p = p.parent


WEB_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
WEB_EXT = {"text/css": ".css", "font/woff2": ".woff2", "font/woff": ".woff", "font/ttf": ".ttf",
           "image/svg+xml": ".svg", "image/png": ".png", "text/javascript": ".js", "application/javascript": ".js"}


def _absurl(ref: str) -> str:
    import html as _html
    ref = _html.unescape(ref.strip())
    return "https:" + ref if ref.startswith("//") else ref


def _vendorable(ref: str) -> bool:
    """An outside URL a page loads that can't be pinned to a version (Google Fonts): copy it in."""
    return ref.lower().startswith(("http:", "https:", "//")) and not NAMESPACE.search(ref) and not PINNED.search(ref)


def _same_url(a: str, b: str) -> bool:
    ua, ub = urllib.parse.urlsplit(_absurl(a)), urllib.parse.urlsplit(_absurl(b))
    return (ua.netloc, ua.path) == (ub.netloc, ub.path)


def fetch_url(url: str) -> tuple[bytes, str]:
    """An outside file and its content type (a browser's user agent, so font services send woff2)."""
    req = urllib.request.Request(url, headers={"User-Agent": WEB_UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read(), resp.headers.get_content_type()


MAGIC = ((b"wOF2", ".woff2"), (b"wOFF", ".woff"), (b"OTTO", ".otf"), (b"\x00\x01\x00\x00", ".ttf"),
         (b"true", ".ttf"), (b"\x89PNG\r\n\x1a\n", ".png"), (b"\xff\xd8\xff", ".jpg"), (b"GIF8", ".gif"),
         (b"%PDF-", ".pdf"))
SAME_EXT = {".jpeg": ".jpg", ".htm": ".html", ".mjs": ".js"}


def sniff_ext(data: bytes) -> str | None:
    """The extension a file's bytes say it is (fonts, images, PDF), or None when they don't say."""
    for magic, ext in MAGIC:
        if data.startswith(magic):
            return ext
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def ext_disagrees(name: str, data: bytes) -> str | None:
    """The extension the bytes say, when the file's own name says something else."""
    got = sniff_ext(data)
    have = posixpath.splitext(name)[1].lower()
    if got and SAME_EXT.get(have, have) != got and not (got in (".ttf", ".otf") and have in (".ttf", ".otf")):
        return got
    return None


def web_name(url: str, kind: str, data: bytes = b"") -> str:
    """Where a fetched URL is kept under _deps/: web/<host>/<path>, a hash of its query in the name.
    The extension comes from the bytes (a font is .woff2 whatever its URL or Content-Type says), then
    the URL, then the Content-Type."""
    u = urllib.parse.urlsplit(url)
    path = "/".join(p for p in posixpath.normpath("/" + u.path).split("/") if p and p != "..") or "index"
    stem, ext = posixpath.splitext(path)
    ext = sniff_ext(data) or ext or WEB_EXT.get(kind) or mimetypes.guess_extension(kind) or ""
    if u.query:
        stem += "-" + sha256(u.query.encode())[:8]
    return f"web/{u.netloc.replace(':', '_')}/{stem}{ext}"


def vendor(repo: Repo, path, commit: str | None = None, maps: list[str] | None = None,
           dry_run: bool = False, runtime: bool = True, allow_large: bool = False, npm: list[str] | None = None,
           refresh: bool = False) -> dict:
    """`vendor_one` for a page or folder, or for each of a list of them (a failure doesn't stop the rest)."""
    if isinstance(path, str):
        return vendor_one(repo, path, commit, maps, dry_run, runtime, allow_large, npm, refresh)
    rows, failed = [], 0
    for one in path:
        try:
            rows.append(vendor_one(repo, one, commit, maps, dry_run, runtime, allow_large, npm, refresh))
        except Fail as exc:
            failed += 1
            rows.append({"page": one, "error": str(exc)})
    return {"pages": rows, **({"ok": False, "failed": failed} if failed else {})}


SOURCE_EXT = {".swift", ".py", ".go", ".rs", ".java", ".kt", ".m", ".mm", ".h", ".c", ".cc", ".cpp", ".cs",
              ".rb", ".php", ".ts", ".tsx", ".jsx", ".vue", ".svelte", ".sh", ".xcconfig", ".plist", ".pbxproj"}
REPO_MARKERS = {"Package.swift", "package.json", "Cargo.toml", "go.mod", "pyproject.toml", ".gitignore"}
VENDOR_CAP = 5 * 1024 * 1024


NPM_SPEC = re.compile(r"^(?P<ref>[^=]+)=(?P<pkg>(?:@[\w.-]+/)?[\w.-]+)@(?P<ver>\d+\.\d+\.\d+(?:-[\w.]+)?)(?:/(?P<file>.+))?$")
IMPORT = re.compile(r"""(?:\bimport\s*(?:[\w*{}\s,$]+?\s*from\s*)?|\bexport\s*[\w*{}\s,$]*?\s*from\s*|\bimport\s*\(\s*)["']([^"']+)["']""")
REGISTRY = "https://registry.npmjs.org"


def _npm_local(root: Path, pkg: str, ver: str) -> tuple[Path, str] | None:
    """A node_modules copy of the package at exactly this version, in the workspace (four levels down)."""
    for depth in range(4):
        for d in sorted(root.glob("/".join(["*"] * depth + ["node_modules", pkg]))):
            try:
                if json.loads((d / "package.json").read_text()).get("version") == ver:
                    return d, f"{d.relative_to(root).as_posix()} (node_modules)"
            except (OSError, ValueError):
                continue
    return None


def _npm_export(pj: dict, ref: str) -> str | None:
    """The package's own export for the subpath the page names (`./isometric-diagram.js`), if it has one."""
    exports = pj.get("exports")
    if not isinstance(exports, dict):
        return None
    want = "./" + posixpath.basename(_bare(ref))
    target = exports.get(want)
    while isinstance(target, dict):
        target = next((target[k] for k in ("browser", "import", "module", "default") if k in target), None)
    return posixpath.normpath(target[2:] if isinstance(target, str) and target.startswith("./") else target) \
        if isinstance(target, str) else None


def _npm_entry(pj: dict) -> str:
    """The file a browser imports: exports["."] (browser, import, module, default), else module, else main."""
    def pick(e):
        if isinstance(e, str):
            return e
        if isinstance(e, dict):
            for k in (".", "browser", "import", "module", "default"):
                if k in e:
                    got = pick(e[k])
                    if got:
                        return got
        return None
    entry = pick(pj.get("exports")) or pj.get("module") or pj.get("main") or "index.js"
    return posixpath.normpath(entry.lstrip("./") if entry.startswith("./") else entry)


def npm_files(root: Path, pkg: str, ver: str, file: str | None, ref: str = "") -> tuple[dict[str, bytes], str, str]:
    """(files by path in the package, where they came from, the entry): the module and every module it
    imports by a relative path. A node_modules copy at exactly this version, else the registry (its
    tarball's integrity checked)."""
    import base64
    import io
    import tarfile

    local = _npm_local(root, pkg, ver)
    if local:
        d, source = local

        def read(name: str) -> bytes | None:
            p = (d / name).resolve()
            return p.read_bytes() if p.is_file() and p.is_relative_to(d.resolve()) else None
        pj = json.loads((d / "package.json").read_text())
    else:
        try:
            meta = json.loads(fetch_url(f"{REGISTRY}/{urllib.parse.quote(pkg, safe='@')}/{ver}")[0])
            tarball, integrity = meta["dist"]["tarball"], meta["dist"].get("integrity", "")
            blob = fetch_url(tarball)[0]
        except (urllib.error.URLError, OSError, ValueError, KeyError) as exc:
            raise Fail(f"{pkg}@{ver}: not in a node_modules here, and the registry didn't give it ({exc})") from None
        algo, _dash, want = integrity.partition("-")
        if algo not in ("sha512", "sha384", "sha256") or base64.b64encode(hashlib.new(algo, blob).digest()).decode() != want:
            raise Fail(f"{pkg}@{ver}: the tarball doesn't match the registry's integrity hash; not used")
        members = {}
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
            for m in tar.getmembers():
                if m.isfile():
                    name = posixpath.normpath(m.name.split("/", 1)[-1])
                    if not name.startswith(".."):
                        members[name] = tar.extractfile(m).read()
        source = f"{tarball} ({algo} checked)"
        read = members.get
        pj = json.loads(members.get("package.json", b"{}"))
    entry = posixpath.normpath(file) if file else (_npm_export(pj, ref) or _npm_entry(pj))
    got: dict[str, bytes] = {}
    queue = [entry]
    while queue:
        name = queue.pop()
        if name in got:
            continue
        data = read(name)
        if data is None:
            raise Fail(f"{pkg}@{ver}: no {name} in the package" + (" (its entry)" if name == entry else ""))
        got[name] = data
        if name.endswith((".js", ".mjs")):
            for spec in IMPORT.findall(data.decode("utf-8", "replace")):
                if spec.startswith(("./", "../")):
                    sub = posixpath.normpath(posixpath.join(posixpath.dirname(name), spec))
                    if not sub.startswith(".."):
                        queue.append(sub)
                elif not _external(spec):
                    raise Fail(f"{pkg}@{ver}: {name} imports {spec!r}, another package: "
                               f"copy that in too (another --npm), or use a bundled file")
    return got, source, entry


def _first_path(root: Path, rel: str) -> str:
    """Where a committed file was first added (before archive moves and renumbers)."""
    out = run("git", "-C", str(root), "log", "--follow", "--diff-filter=A", "--format=", "--name-only", "--", rel,
              check=False).stdout.split()
    return out[-1] if out else rel


def _tree(owner: Path, sha: str, folder: str) -> dict[str, int]:
    """Every file under `folder` ("" for the whole repo) at `sha`, with its size."""
    args = ["git", "-C", str(owner), "ls-tree", "-r", "-l", sha] + (["--", folder.rstrip("/") + "/"] if folder else [])
    out = {}
    for line in run(*args, check=False).stdout.splitlines():
        head, _tab, name = line.partition("\t")
        parts = head.split()
        if len(parts) == 4 and parts[1] == "blob":
            out[name] = int(parts[3]) if parts[3].isdigit() else 0
    return out


def _bundle(rel: str) -> bool:
    """A third-party bundle already inside the artefact: its strings are not our paths."""
    parts = rel.lower().split("/")
    return any(p in ("vendor", "_deps", "node_modules", "lib", "libs") for p in parts[:-1]) or ".min." in parts[-1]


def vendor_one(repo: Repo, path: str, commit: str | None = None, maps: list[str] | None = None,
               dry_run: bool = False, runtime: bool = True, allow_large: bool = False,
               npm: list[str] | None = None, refresh: bool = False) -> dict:
    """Copy what a page (or a folder of pages) loads from outside itself, from the repo it lives in at
    a pinned commit, into `_deps/<repo>@<sha>/` beside it, and point the references there. Writes the
    working tree only: review, commit, then publish."""
    root = repo.root.resolve()
    p = Path(path)
    p = (p if p.is_absolute() else (Path.cwd() / p if (Path.cwd() / p).exists() else root / p)).resolve()
    try:
        rel = p.relative_to(root).as_posix()
    except ValueError:
        raise Fail(f"{path} is not inside {root}") from None
    if not p.exists():
        raise Fail(f"no such page or folder: {rel}")
    unit = rel if p.is_dir() else posixpath.dirname(rel)
    deps_dir = posixpath.join(unit, "_deps")
    if p.is_dir():
        pages = sorted(q.relative_to(root).as_posix() for q in p.rglob("*")
                       if q.suffix.lower() in HTML and "_deps" not in q.relative_to(p).parts)
    else:
        pages = [rel]
    if not pages:
        raise Fail(f"no pages in {rel}")
    mapping = []
    for m in maps or []:
        if "=" not in m:
            raise Fail(f"--map takes OLD=NEW (workspace paths), not {m!r}")
        old, new = m.split("=", 1)
        mapping.append((old.strip("/"), new.strip("/")))
    # a page moved into the archive (or renumbered) wrote its ../ paths from where it was made
    sub = posixpath.relpath(pages[0], unit)
    first = _first_path(root, pages[0])
    orig_unit = first[: -len(sub)].rstrip("/") if first.endswith(sub) and first != pages[0] else unit

    def from_orig(t: str) -> str:
        if orig_unit == unit or (root / t).exists():
            return t
        t2 = posixpath.normpath(posixpath.join(orig_unit, posixpath.relpath(t, unit)))
        return t if t2.startswith("..") else t2

    # 1. what the pages, and the stylesheets and scripts of their own, load from outside the unit
    needs: dict[str, dict] = {}  # workspace path → {"prefix": bool, "uses": [(file, ref, base)]}
    web: dict[str, list] = {}  # an outside URL with no version to pin (Google Fonts) → its uses
    problems, warnings = [], []
    queue, done = [(pg, posixpath.dirname(pg)) for pg in pages], set()
    while queue:
        f, doc = queue.pop()
        if f in done:
            continue
        done.add(f)
        data = (root / f).read_bytes()
        bundle = f not in pages and _bundle(posixpath.relpath(f, unit))
        for kind, ref in refs_in(f, data):
            if bundle and kind == "script":
                continue
            if kind == "dep" and _vendorable(ref):
                web.setdefault(_absurl(ref), []).append((f, ref, posixpath.dirname(f)))
                continue
            if kind == "nav" or _external(ref):
                continue
            bare = _bare(ref)
            base = doc if kind == "script" else posixpath.dirname(f)
            target = posixpath.normpath(bare.lstrip("/") if bare.startswith("/") else posixpath.join(base, bare))
            if target.startswith(".."):
                problems.append(f"{f}: {ref} — outside the workspace")
                continue
            if target == unit or target.startswith(unit + "/"):
                if target.lower().endswith((".css", ".js", ".mjs", *HTML)) and (root / target).is_file():
                    queue.append((target, doc))
                continue
            if kind == "script" and not bare.endswith("/") and "." not in posixpath.basename(bare):
                continue  # a script path that is neither a file nor a folder prefix: leave it to `check`
            if not bare.startswith("/"):
                target = from_orig(target)
            n = needs.setdefault(target, {"prefix": bare.endswith("/"), "uses": [], "kinds": set()})
            n["uses"].append((f, ref, base))
            n["kinds"].add(kind)

    # 2. what the pages fetch when they load (served from the working tree), to catch computed paths
    loaded = None
    fetched: set[str] = set()
    if runtime:
        loaded = page_requests(root, pages)
        for page, urls in (loaded or {}).items():
            for u in urls:
                if _external(u):
                    if _vendorable(u) and not any(_same_url(u, w) for w in web):
                        problems.append(f"{page}: fetches {u} when it loads, but no markup names it: "
                                        "pin it (name@1.2.3) or copy it in by hand")
                    continue
                t = posixpath.normpath(_bare(u).lstrip("/"))
                if t == unit or t.startswith(unit + "/"):
                    continue
                t = from_orig(t)
                fetched.add(t)
                if t in needs:
                    continue
                if any(n["prefix"] and t.startswith(k + "/") for k, n in needs.items()):
                    continue
                problems.append(f"{page}: fetches /{t} when it loads, but no path in its code names it "
                                "(built at runtime): copy it in and change that code by hand")

    # 3. where each comes from: its repo, at the pinned commit
    when = run("git", "-C", str(root), "log", "-1", "--format=%cI", "--", *pages, check=False).stdout.strip()
    pins: dict[Path, str] = {}
    skipped: list[str] = []  # paths only a script mentions, that exist nowhere: not ours to copy
    copies: dict[str, tuple[Path, str, str]] = {}  # dest → (repo, sha, path in repo)
    dest_of: dict[str, str] = {}
    for target, n in sorted(needs.items()):
        src = target
        for old, new in mapping:
            if src == old or src.startswith(old + "/"):
                src = new + src[len(old):]
                break
        owner = _repo_of(root, src)
        inner = (root / src).relative_to(owner).as_posix()
        if owner not in pins:
            if commit:
                sha = run("git", "-C", str(owner), "rev-parse", "--verify", f"{commit}^{{commit}}", check=False).stdout.strip()
            else:
                args = ["git", "-C", str(owner), "log", "-1", "--format=%H"] + ([f"--before={when}"] if when else []) + ["HEAD"]
                sha = run(*args, check=False).stdout.strip()
            if not sha:
                raise Fail(f"no commit to snapshot in {owner.relative_to(root) or '.'}"
                           + (f" (none on or before {when}; pass --commit)" if when and not commit else f" ({commit}?)"))
            pins[owner] = sha
        sha = pins[owner]
        label = f"{(owner.name if owner != root else root.name)}@{sha[:7]}"
        script_only = n["kinds"] == {"script"}
        base_inner = "" if inner.rstrip("/") in ("", ".") else inner.rstrip("/")
        if n["prefix"]:
            tree = _tree(owner, sha, base_inner)
            here = [t for t in fetched if t.startswith(target.rstrip("/") + "/")]
            if not tree:
                if script_only and not here:
                    skipped.append(target + "/")
                    continue
                problems.append(f"{target}/ — no files there in {label} (wrong commit? pass --commit, or --map an old path)")
                continue
            got = {posixpath.join(base_inner, t[len(target.rstrip('/')) + 1:]) for t in here}
            # the folders below it that its scripts name (VENDOR = ROOT + 'Sources/…/icons/'), not the root
            subs = set()
            for f, _ref, _b in n["uses"]:
                for _q, lit in LOOSE.findall((root / f).read_text(encoding="utf-8", errors="replace")):
                    cand = posixpath.normpath(posixpath.join(base_inner, lit.strip("/")))
                    if cand in tree or any(x.startswith(cand + "/") for x in tree):
                        subs.add(cand)
            chosen = {x for x in tree if x in got or any(x == sd or x.startswith(sd + "/") for sd in subs)}
            whole = not chosen
            if whole:
                chosen = set(tree)
                top = {posixpath.basename(x) for x in tree if posixpath.dirname(x) == base_inner}
                if not base_inner or top & REPO_MARKERS or any(x.startswith(".github/") for x in tree):
                    problems.append(f"{target}/ — that's a whole repo ({label}), and the page names nothing below "
                                    "it: name the folder it needs (a path in its code), or copy by hand")
                    continue
            chosen = {x for x in chosen if x in got or posixpath.splitext(x)[1].lower() not in SOURCE_EXT}
            size = sum(tree[x] for x in chosen)
            if size > VENDOR_CAP and not allow_large:
                problems.append(f"{target}/ — {len(chosen)} files, {size / 1e6:.1f} MB from {label}: too big to copy "
                                "without --allow-large (or name a smaller folder)")
                continue
            for x in sorted(chosen):
                copies[f"{deps_dir}/{label}/{x}"] = (owner, sha, x)
        else:
            ok = run("git", "-C", str(owner), "cat-file", "-e", f"{sha}:{inner}", check=False).returncode == 0
            if not ok:
                if script_only:
                    skipped.append(target)
                    continue
                problems.append(f"{target} — not in {label} (wrong commit? pass --commit, or --map an old path)")
                continue
            copies[f"{deps_dir}/{label}/{inner}"] = (owner, sha, inner)
        dest_of[target] = f"{deps_dir}/{label}/{inner.rstrip('/')}"

    # 4. a copied stylesheet's own relative references come along (same repo, same commit)
    blobs: dict[str, bytes] = {}
    pending = list(copies)
    while pending:
        dest = pending.pop()
        owner, sha, inner = copies[dest]
        if dest in blobs:
            continue
        blob = subprocess.run(["git", "-C", str(owner), "show", f"{sha}:{inner}"], capture_output=True).stdout
        blobs[dest] = blob
        if inner.lower().endswith(".css"):
            for _kind, ref in refs_in(inner, blob):
                if _external(ref):
                    continue
                bare = _bare(ref)
                if bare.startswith("/"):
                    warnings.append(f"{inner} (in {owner.name}): {ref} — root-absolute inside a copied stylesheet; check it")
                    continue
                sub = posixpath.normpath(posixpath.join(posixpath.dirname(inner), bare))
                d = posixpath.normpath(posixpath.join(posixpath.dirname(dest), bare))
                if d not in copies and not sub.startswith(".."):
                    if run("git", "-C", str(owner), "cat-file", "-e", f"{sha}:{sub}", check=False).returncode == 0:
                        copies[d] = (owner, sha, sub)
                        pending.append(d)
                    else:
                        warnings.append(f"{inner} (in {owner.name}): {ref} — not in that commit")

    # 5. outside URLs with no version (Google Fonts): fetched once, with what their CSS names
    web_files: dict[str, bytes] = {}
    web_dest: dict[str, str] = {}
    web_record: dict[str, dict] = {}
    snap = root / deps_dir / "snapshot.json"
    known = (json.loads(snap.read_text()).get("web") or {}) if snap.is_file() else {}

    def reuse(url: str) -> str | None:
        """A URL fetched before whose copy is still here (and named for what it is): keep it, so a
        re-vendor gives the same files. Its CSS's own URLs are already rewritten to their copies."""
        rec = known.get(url) or {}
        have = root / deps_dir / rec.get("file", "\0")
        if refresh or not rec.get("file") or not have.is_file():
            return None
        data = have.read_bytes()
        if ext_disagrees(rec["file"], data):
            return None  # an earlier vendor named it wrongly (a font saved as .html): fetch it again
        if rec["file"].endswith(".css"):
            for _k, ref in refs_in("x.css", data):
                if not ref.startswith("data:") and not (have.parent / _bare(ref)).is_file():
                    return None
        return f"{deps_dir}/{rec['file']}"

    def grab(url: str) -> str:
        if url in web_dest:
            return web_dest[url]
        kept = reuse(url)
        if kept:
            web_dest[url] = kept
            return kept
        data, kind = fetch_url(url)
        dest = f"{deps_dir}/{web_name(url, kind, data)}"
        web_dest[url] = dest
        if dest.endswith(".css"):
            text = data.decode("utf-8", "replace")
            for _k, ref in refs_in("x.css", data):
                if ref.startswith("data:"):
                    continue
                child = grab(urllib.parse.urljoin(url, _absurl(ref)))
                text = re.sub(r"(?<=[\"'(])" + re.escape(ref) + r"(?=[\"')])",
                              lambda _m, n=posixpath.relpath(child, posixpath.dirname(dest)): n, text)
            data = text.encode("utf-8")
        web_files[dest] = data
        web_record[url] = {"file": dest[len(deps_dir) + 1:], "sha256": sha256(data), "fetched": now()}
        old = known.get(url)
        if old and old.get("sha256") and old["sha256"] != web_record[url]["sha256"]:
            warnings.append(f"{url} — fetched again and it differs from the copy recorded on "
                            f"{str(old.get('fetched', '?'))[:10]} ({old.get('file')}); the new copy is used")
        return dest

    if web and not dry_run and not problems:
        for url in sorted(web):
            try:
                grab(url)
            except (urllib.error.URLError, OSError, ValueError) as exc:
                problems.append(f"{url} — couldn't fetch it ({exc})")

    # 6. npm packages at an exact version (--npm REF=PKG@X.Y.Z[/file]): the module and its own imports
    npm_record: dict[str, dict] = {}
    npm_edits: list[tuple[str, str, str]] = []  # (file, ref, dest of the entry)
    npm_plan = []
    for spec in npm or []:
        m = NPM_SPEC.match(spec.strip())
        if not m:
            raise Fail(f"--npm takes REF=PACKAGE@X.Y.Z[/file in the package], e.g. "
                       f"./isometric-diagram.js=@scope/engine@0.25.0, not {spec!r}")
        ref, pkg, ver, file = m.group("ref"), m.group("pkg"), m.group("ver"), m.group("file")
        pat = re.compile(r"""(["'`])""" + re.escape(ref) + r"\1")
        uses = [f for f in sorted(done) if pat.search((root / f).read_text(encoding="utf-8", errors="replace"))]
        if not uses:
            problems.append(f"--npm {ref}: no page or script here names {ref!r}")
            continue
        npm_plan.append((ref, pkg, ver, file, uses))
    for ref, pkg, ver, file, uses in npm_plan:
        if dry_run:
            local = _npm_local(root, pkg, ver)
            npm_record[f"{pkg}@{ver}"] = {"for": ref, "from": local[1] if local else "the npm registry (fetched on the real run)"}
            continue
        try:
            got, source, entry = npm_files(root, pkg, ver, file, ref)
        except Fail as exc:
            problems.append(str(exc))
            continue
        base_dest = f"{deps_dir}/npm/{pkg}@{ver}"
        for name, data in got.items():
            web_files[f"{base_dest}/{name}"] = data
        npm_record[f"{pkg}@{ver}"] = {"from": source, "entry": entry, "files": sorted(got), "for": ref,
                                      "sha256": tree_hash(got), "made": now()}
        for f in uses:
            npm_edits.append((f, ref, f"{base_dest}/{entry}"))

    # 7. the rewrites: each reference → its copy, relative to where it is resolved from
    edits: dict[str, list[tuple[str, str]]] = {}
    for f, ref, dest in npm_edits:
        new = posixpath.relpath(dest, posixpath.dirname(f))
        edits.setdefault(f, []).append((ref, new if new.startswith(".") else "./" + new))
    for url, uses in web.items():
        if url in web_dest:
            for f, ref, base in uses:
                edits.setdefault(f, []).append((ref, posixpath.relpath(web_dest[url], base)))
    for target, n in needs.items():
        if target not in dest_of:
            continue
        for f, ref, base in n["uses"]:
            new = posixpath.relpath(dest_of[target], base) + ("/" if n["prefix"] else "")
            if f.lower().endswith((".js", ".mjs")) or ref.startswith("./") or n["prefix"]:
                new = new if new.startswith(".") else "./" + new  # a script's paths stay recognisable as paths
            m = re.search(r"[?#].*$", ref)
            tail = m.group(0) if m else ""
            edits.setdefault(f, []).append((ref, new + tail))
    if skipped:
        warnings.append(f"left alone, a script mentions them but they exist nowhere: {', '.join(sorted(skipped)[:12])}"
                        + (f" and {len(skipped) - 12} more" if len(skipped) > 12 else ""))
    size = sum(len(b) for b in blobs.values()) + sum(len(b) for b in web_files.values())
    out = {"page": rel, "into": deps_dir, "files": len(blobs) + len(web_files), "bytes": size,
           **({"web": sorted(web) if dry_run else {u: d[len(deps_dir) + 1:] for u, d in web_dest.items()}} if web else {}),
           **({"reused": sorted(u for u in web_dest if u not in web_record)}
              if any(u not in web_record for u in web_dest) else {}),
           **({"npm": npm_record} if npm_record else {}),
           "snapshots": {f"{(o.name if o != root else root.name)}@{s[:7]}": {"repo": o.relative_to(root).as_posix() or ".", "commit": s}
                         for o, s in pins.items()},
           "rewrites": {f: [f"{a} → {b}" for a, b in e] for f, e in edits.items()},
           "page_load_checked": loaded is not None,
           **({"warnings": warnings} if warnings else {}), **({"problems": problems} if problems else {})}
    if dry_run:
        return {**out, "dry_run": True}
    if problems:
        raise Fail("can't make it self-contained yet:\n  " + "\n  ".join(problems))
    for dest, blob in {**blobs, **web_files}.items():
        (root / dest).parent.mkdir(parents=True, exist_ok=True)
        (root / dest).write_bytes(blob)
    for f, pairs in edits.items():
        text = (root / f).read_text(encoding="utf-8")
        for old, new in sorted(set(pairs), key=lambda x: -len(x[0])):
            text = re.sub(r"(?<=[\"'`(=])" + re.escape(old) + r"(?=[\"'`)\s>])", lambda _m, n=new: n, text)
        (root / f).write_text(text, encoding="utf-8")
    if not blobs and not web_files:
        return {**out, "next": "nothing to copy"}
    record = root / deps_dir / "snapshot.json"
    prior = json.loads(record.read_text()) if record.is_file() else {}
    for label, info in out["snapshots"].items():
        prior[label] = {**info, "made": now(), "for": pages}
    if web_record:
        prior["web"] = {**prior.get("web", {}), **web_record}
    if npm_record:
        prior["npm"] = {**prior.get("npm", {}), **npm_record}
    record.write_text(json.dumps(prior, indent=1, sort_keys=True) + "\n")
    return {**out, "next": "look at the page, commit it with _deps/, then publish (--dry-run --preview first)"}


# ----------------------------------------------------------------- thumbnails and types

CHROME_PATHS = ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Chromium.app/Contents/MacOS/Chromium",
                "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")


# Chrome's own headless build: no windows at all, so it never touches the window server the way the full app can,
# even headless. Preferred wherever one is found; the newest wins.
HEADLESS_SHELL_GLOBS = ("~/.cache/*/chrome-headless-shell/*/chrome-headless-shell-*/chrome-headless-shell",
                        "~/.cache/puppeteer/chrome-headless-shell/*/chrome-headless-shell-*/chrome-headless-shell",
                        "~/Library/Caches/ms-playwright/chromium_headless_shell-*/chrome-*/chrome-headless-shell",
                        "~/.cache/ms-playwright/chromium_headless_shell-*/chrome-*/chrome-headless-shell")


def _version_key(path: str) -> list:
    return [int(n) for n in re.findall(r"\d+", path)]


def find_headless_shell() -> str | None:
    if shutil.which("chrome-headless-shell"):
        return shutil.which("chrome-headless-shell")
    found = [p for g in HEADLESS_SHELL_GLOBS for p in glob.glob(os.path.expanduser(g)) if os.access(p, os.X_OK)]
    return max(found, key=_version_key) if found else None


def CHROME_ARGS() -> list[str]:  # noqa: N802 — extra flags from SDLC_CHROME_ARGS (CI: --no-sandbox)
    return os.environ.get("SDLC_CHROME_ARGS", "").split()


def run_browser(cmd: list[str], timeout: float) -> subprocess.CompletedProcess:
    """Run a headless browser in its own process group, and on a timeout kill the whole group: killing only the
    launcher (as subprocess.run does) leaves its child processes running and writing to the profile (042)."""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_group(proc)
        raise
    except BaseException:  # Ctrl-C, a stop: take the browser with us
        _kill_group(proc)
        raise
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)


def _kill_group(proc: subprocess.Popen) -> None:
    import signal
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, AttributeError):
        proc.kill()
    try:
        proc.communicate(timeout=10)
    except (subprocess.TimeoutExpired, ValueError):
        pass


_BROWSER_OK: dict[str, bool] = {}


def browser_works(timeout: float = 30) -> bool:
    """Whether the browser found loads a trivial page and exits in time (a box where it hangs has none that works)."""
    chrome = find_chrome()
    if not chrome:
        return False
    if chrome not in _BROWSER_OK:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            try:
                r = run_browser([chrome, *CHROME_ARGS(), "--headless=new", "--disable-gpu", "--no-first-run",
                                 f"--user-data-dir={tmp}/profile", "--dump-dom", "data:text/html,<p>sdlc-ok</p>"], timeout)
                _BROWSER_OK[chrome] = b"sdlc-ok" in r.stdout
            except (OSError, subprocess.TimeoutExpired):
                _BROWSER_OK[chrome] = False
    return _BROWSER_OK[chrome]


def find_chrome() -> str | None:
    """The browser for page checks and thumbnails: SDLC_CHROME, else a chrome-headless-shell, else a Chrome app."""
    if os.environ.get("SDLC_CHROME"):
        return os.environ["SDLC_CHROME"]
    if shell := find_headless_shell():
        return shell
    for path in CHROME_PATHS:
        if Path(path).exists():
            return path
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome", "microsoft-edge"):
        if shutil.which(name):
            return shutil.which(name)
    return None


POSTER = re.compile(r"""<meta\s+[^>]*name=["']artefact:thumbnail["'][^>]*>""", re.I)


def thumbnail_poster(files: dict[str, bytes], dark: bool = False) -> str | None:
    """The image a page names for its thumbnail (<meta name="artefact:thumbnail" content="poster.png">),
    when the artefact has it. With `dark`, the one for dark mode, named as a <picture> source is:
    <meta name="artefact:thumbnail" content="poster-dark.png" media="(prefers-color-scheme: dark)">."""
    for m in POSTER.finditer(files.get("index.html", b"")[:65536].decode("utf-8", "replace")):
        media = re.search(r"""media=["']([^"']*)["']""", m.group(0))
        if dark != bool(media and "dark" in media.group(1).lower()):
            continue
        c = re.search(r"""content=["']([^"']+)["']""", m.group(0))
        ref = urllib.parse.unquote(_bare(c.group(1).strip())).removeprefix("./") if c else None
        if ref and ref in files:
            return ref
    return None


THUMB_W = {"s": 300, "m": 600, "l": 1200}  # widths of the three sizes (3:2, from one 1200x800 shot)
DARK_HINT = re.compile(rb"prefers-color-scheme|color-scheme|data-theme", re.I)
DARK_FILES = (".html", ".htm", ".css", ".js", ".mjs", ".svg")


def has_dark_look(files: dict[str, bytes]) -> bool:
    """Whether a page can look different in dark mode: one of its files mentions the colour scheme or a theme.
    Without that, Chrome draws it the same either way, so no dark thumbnail is taken."""
    return any(DARK_HINT.search(data[:512 * 1024]) for name, data in files.items() if name.lower().endswith(DARK_FILES))


def shoot(files: dict[str, bytes], kind: str, dark: bool = False) -> bytes | None:
    """The thumbnail protocol: the page is loaded as index.html?thumbnail with reduced motion, so it can
    show the state to remember it by (house.js sets data-thumbnail and window.ARTEFACT_THUMBNAIL); a
    page naming an image in <meta name="artefact:thumbnail" content="…"> is shown by that image.
    A 1200x800 PNG (headless Chrome, in light or dark mode), or a PDF's first page 1200 wide (macOS Quick
    Look). None when neither is available: the viewer shows a document-type icon instead."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        site = Path(tmp) / "site"
        for name, data in files.items():
            (site / name).parent.mkdir(parents=True, exist_ok=True)
            (site / name).write_bytes(data)
        out = Path(tmp) / "thumb.png"
        try:
            pdf = next((n for n in files if n.endswith(".pdf")), None)
            if kind == "pdf" and pdf and shutil.which("qlmanage"):
                subprocess.run(["qlmanage", "-t", "-s", "1200", "-o", tmp, str(site / pdf)],
                               capture_output=True, timeout=60)
                made = Path(tmp) / (Path(pdf).name + ".png")
                return made.read_bytes() if made.is_file() else None
            chrome = find_chrome()
            if not chrome:
                return None
            page = (site / "index.html").as_uri() + "?thumbnail"
            if "index.html" in files:  # themed as the viewer themes a preview: data-theme and color-scheme
                (site / "index.html").write_bytes(themed_page(files["index.html"], dark))
            poster = thumbnail_poster(files, dark)
            if poster:  # the page names an image of itself: show that, cropped to the thumbnail's shape
                (site / "_poster.html").write_text(
                    '<!doctype html><style>html,body{margin:0;height:100%}img{width:100%;height:100%;'
                    f'object-fit:cover;object-position:top}}</style><img src="{poster}">', encoding="utf-8")
                page = (site / "_poster.html").as_uri()
            # Blink's preferred colour scheme: 0 dark, 1 light, whatever the publishing machine's appearance.
            # Virtual time first (3 s of the page's time, as fast as it runs); a page that never lets virtual time
            # settle (an endless animation or simulation) hangs that, so then 3 s of real time.
            for wait, limit in (("--virtual-time-budget=3000", 45), ("--timeout=3000", 45)):
                try:
                    run_browser([chrome, *CHROME_ARGS(), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                                    f"--user-data-dir={tmp}/profile", "--window-size=1200,800",
                                    "--force-device-scale-factor=1", wait, "--force-prefers-reduced-motion",
                                    f"--blink-settings=preferredColorScheme={0 if dark else 1}",
                                    f"--screenshot={out}", page], limit)
                    break
                except subprocess.TimeoutExpired:
                    continue
        except OSError:
            return None
        return out.read_bytes() if out.is_file() and out.stat().st_size else None


def themed_page(html: bytes, dark: bool) -> bytes:
    """The page as the viewer shows it in light or dark mode: the viewer sets data-theme on a preview's <html>
    once it has loaded, so a page with its own theme switch (and no prefers-color-scheme) follows the viewer
    too. The thumbnail does the same: on the tag, and again on load, after the page's own scripts have set their
    default. (Not color-scheme: that would darken the canvas of a page drawn for light only.)"""
    t = "dark" if dark else "light"
    js = (f'<script>addEventListener("load",function(){{'
          f'document.documentElement.setAttribute("data-theme","{t}")}})</script>').encode()
    m = re.search(rb"<html\b[^>]*>", html, re.I)
    if not m:
        return js + html
    tag = re.sub(rb"""\sdata-theme\s*=\s*(["'])[^"']*\1""", b"", m.group(0))
    tag = tag[:-1] + f' data-theme="{t}">'.encode()
    return html[:m.start()] + tag + js + html[m.end():]


def _image(png: bytes):
    from PIL import Image  # noqa: PLC0415 — only publishing needs it
    im = Image.open(io.BytesIO(png))
    im.load()
    return im.convert("RGB")


def sizes_of(png: bytes) -> dict[str, bytes] | None:
    """The three sizes of one shot, as WebP: small for first paint, medium (the old single size), large for
    big views. A shot narrower than a size is kept at its own width, never enlarged."""
    try:
        im = _image(png)
    except Exception:  # noqa: BLE001 — Pillow missing, or not an image: no thumbnail rather than a failed publish
        return None
    from PIL import Image  # noqa: PLC0415
    out = {}
    for size, w in THUMB_W.items():
        w = min(w, im.width)
        small = im.resize((w, max(1, round(im.height * w / im.width))), Image.LANCZOS)
        buf = io.BytesIO()
        small.save(buf, "WEBP", quality=82, method=4)
        out[size] = buf.getvalue()
    return out


def same_picture(a: bytes, b: bytes) -> bool:
    if a == b:
        return True
    try:
        from PIL import ImageChops  # noqa: PLC0415
        x, y = _image(a), _image(b)
        return x.size == y.size and ImageChops.difference(x, y).getbbox() is None
    except Exception:  # noqa: BLE001
        return False


def make_thumbnails(files: dict[str, bytes], kind: str) -> dict | None:
    """{"light": {s, m, l}, "dark": {s, m, l} | False | None}. Dark is False when the page has no dark look (or
    looks the same), None when it couldn't be checked. None when there is no thumbnail at all."""
    if not thumbs_on():
        return None
    light = shoot(files, kind)
    sized = sizes_of(light) if light else None
    if not sized:
        return None
    if kind == "pdf" or not has_dark_look(files) or (thumbnail_poster(files) and not thumbnail_poster(files, dark=True)):
        # a PDF, a page with no colour scheme, or one fixed image named for both modes: one look
        return {"light": sized, "dark": False}
    dark = shoot(files, kind, dark=True)
    if not dark:
        return {"light": sized, "dark": None}
    return {"light": sized, "dark": False if same_picture(light, dark) else sizes_of(dark)}


def thumbs_on() -> bool:
    return os.environ.get("SDLC_ARTEFACTS_THUMBS") != "0"


def thumbs_possible() -> bool:
    """Whether this machine can make thumbnails now: so a missing one is worth asking for."""
    return thumbs_on() and bool(find_chrome())


THUMB_FIELDS = ("thumb", "thumbs", "thumbs_dark", "thumbs_at")


def thumb_fields(v: dict | None) -> dict:
    """A version's (or record's) thumbnails: `thumb` the medium light one (what older viewers read), `thumbs`
    the light sizes, `thumbs_dark` the dark sizes, or False when there is no dark look (absent: never checked)."""
    return {k: v[k] for k in THUMB_FIELDS if v and k in v}


def needs_thumbs(v: dict | None) -> bool:
    """Made before sizes and dark copies (016): the sizes, or the dark check, are missing."""
    return not v or "thumbs" not in v or "thumbs_dark" not in v


def thumb_key(addr: str, commit: str, size: str = "m", dark: bool = False) -> str:
    return key(addr, "_", "thumbs", f"{commit}{'.dark' if dark else ''}.{size}.webp")


def fill_thumbs(b, addr: str, commit: str, files: dict[str, bytes], kind: str, have: dict | None,
                redo: bool = False) -> tuple[dict, list[str]]:
    """A version's thumbnails, making what is missing (with `redo`, all of them again): its fields, and what was
    made."""
    fields = thumb_fields(have)
    if not redo and not needs_thumbs(have):
        return fields, []
    try:
        made = make_thumbnails(files, kind)
    except Exception as e:  # noqa: BLE001 — a thumbnail never stops a publish (042): the next publish fills it in
        print(f"thumbnail skipped for {addr}: {e}", file=sys.stderr)
        made = None
    if not made:
        return fields, []
    fields["thumbs"] = {}
    fields.pop("thumbs_dark", None)  # what this run finds decides it (a page can lose its dark look)
    for size, data in made["light"].items():
        b.put(thumb_key(addr, commit, size), data, "image/webp")
        fields["thumbs"][size] = thumb_key(addr, commit, size)
    fields["thumb"] = fields["thumbs"]["m"]
    fields["thumbs_at"] = now()  # when they were made (a fill or a redo later than the version's publish)
    added = ["thumbnails"]
    if made["dark"]:
        fields["thumbs_dark"] = {}
        for size, data in made["dark"].items():
            b.put(thumb_key(addr, commit, size, dark=True), data, "image/webp")
            fields["thumbs_dark"][size] = thumb_key(addr, commit, size, dark=True)
        added.append("dark thumbnails")
    elif made["dark"] is False:
        fields["thumbs_dark"] = False
    return fields, added


def set_thumbs(meta: dict, commit: str, fields: dict) -> None:
    """Put a version's thumbnails on it, and on the record when it is the current version."""
    for v in meta.get("versions") or []:
        if v["commit"] == commit:
            v.update(fields)
    if meta.get("current") == commit:
        meta.update(fields)


def main_file(src: Path, kind: str, root: Path) -> str:
    """The file the artefact is written in, as the repo has it (shown with its suffix in the viewer)."""
    if src.is_file():
        return str(src.relative_to(root))
    for name in ("index.md", "index.html") if kind != "pdf" else ():
        if (src / name).is_file():
            return str((src / name).relative_to(root))
    hit = next(iter(sorted(src.glob("*.pdf" if kind == "pdf" else "*.*"))), None)
    return str(hit.relative_to(root)) if hit else str(src.relative_to(root))


# ----------------------------------------------------------------- what an artefact says (014: content search)

TEXT_MAX = 512 * 1024  # characters of text kept per artefact


def text_key(addr: str) -> str:
    return key(addr, "_", "text.txt")


class _Text(HTMLParser):
    """An HTML page's visible text, and its images' alt text: not scripts, styles or templates."""
    SKIP = {"script", "style", "noscript", "template", "head"}
    BLOCK = {"p", "div", "li", "tr", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6", "br", "section", "article",
             "header", "footer", "pre", "blockquote", "figcaption", "dt", "dd", "title"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip, self.title = [], 0, []
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self._in_title = True
        elif tag in self.SKIP:
            self.skip += 1
        elif tag == "img":
            alt = dict(attrs).get("alt")
            if alt and not self.skip:
                self.out.append(f" {alt} ")
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag in self.SKIP and self.skip:
            self.skip -= 1
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title.append(data)
        elif not self.skip:
            self.out.append(data)


def html_text(data: bytes) -> str:
    p = _Text()
    try:
        p.feed(data.decode("utf-8", "replace"))
        p.close()
    except Exception:  # noqa: BLE001 — a page we can't parse simply has no text
        return ""
    return "".join(p.title).strip() + "\n" + "".join(p.out)


def md_text(data: bytes) -> str:
    t = data.decode("utf-8", "replace")
    t = re.sub(r"```.*?\n", "\n", t)                      # fences (the code inside is kept)
    t = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", t)        # images: their alt text
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)         # links: their words
    t = re.sub(r"^\s{0,3}(#{1,6}|>|[-*+]|\d+\.)\s+", "", t, flags=re.M)
    return re.sub(r"[*_`~]{1,3}", "", t)


def pdf_text(data: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:  # not installed here: a PDF is found by its details only
        return ""
    try:
        import io
        return "\n".join((page.extract_text() or "") for page in PdfReader(io.BytesIO(data)).pages)
    except Exception:  # noqa: BLE001 — a damaged or encrypted PDF has no text for us
        return ""


def text_of(files: dict[str, bytes]) -> str:
    """What an artefact says, for search: its pages' visible text, its Markdown as written, its PDFs' text. A
    page rendered from Markdown beside it (x.md and x.html) counts once."""
    parts = []
    names = sorted(files)
    mds = {n.rsplit(".", 1)[0] for n in names if n.lower().endswith(".md")}
    for n in names:
        low = n.lower()
        if low.endswith(".md"):
            parts.append(md_text(files[n]))
        elif low.endswith((".html", ".htm")) and n.rsplit(".", 1)[0] not in mds:
            parts.append(html_text(files[n]))
        elif low.endswith(".pdf"):
            parts.append(pdf_text(files[n]))
    text = re.sub(r"[ \t\r\f\v]+", " ", "\n".join(parts))
    text = re.sub(r"\s*\n\s*", "\n", text).strip()
    return text[:TEXT_MAX]


def put_text(b, addr: str, files: dict[str, bytes]) -> str | None:
    """Write an artefact's text beside it; its key, or None (and nothing kept) when it says nothing."""
    text = text_of(files)
    if not text:
        b.delete(text_key(addr))
        return None
    b.put(text_key(addr), text.encode("utf-8"), "text/plain; charset=utf-8")
    return text_key(addr)


def address_of(repo: Repo, cfg: dict, art: dict, aid: str, tcfg: dict) -> str:
    """An artefact's address on a target: from fixed things only, never from where its files are now."""
    first = next((e for e in repo.log() if e.get("id") == aid and e.get("action") == "publish"), None)
    year = (first or {}).get("at", now())[:4]
    values = {"project": cfg.get("project"), "group": cfg.get("group"), "id": aid,
              "feature": art.get("feature"), "year": year}
    return address(tcfg.get("layout") or DEFAULT_LAYOUT, values)


def resolve(repo: Repo, aid: str, target: str | None = None):
    cfg = repo.config()
    if aid not in cfg["artefacts"]:
        raise Fail(f"no artefact {aid!r} in {repo.config_path} (known: {', '.join(cfg['artefacts']) or 'none'})")
    art = cfg["artefacts"][aid]
    tname, tcfg = target_for(cfg, target)
    src = repo.root / locate(repo, aid, art)
    return cfg, art, tname, tcfg, src, address_of(repo, cfg, art, aid, tcfg)


def commit_date(root: Path, commit: str) -> str | None:
    """When a commit was made (its author date, kept through rebases), as ISO 8601."""
    out = run("git", "-C", str(root), "show", "-s", "--format=%aI", commit, check=False).stdout.strip()
    return out or None


def commit_of(root: Path, rels: list[str]) -> str:
    """The commit the newest of these committed, clean paths was last changed in; refuses anything else."""
    dirty = run("git", "-C", str(root), "status", "--porcelain", "--untracked-files=all", "--", *rels).stdout
    if dirty.strip():
        raise Fail(f"uncommitted changes — commit them, then publish:\n{dirty.rstrip()}")
    return run("git", "-C", str(root), "log", "-1", "--format=%H", "--", *rels).stdout.strip()[:12]


def folder_addresses(repo: Repo, cfg: dict, tcfg: dict | None) -> dict[str, str]:
    """Each adopted artefact's location → its address, for pages that link into one: a folder artefact,
    or a page that is its own (`unit: file`) artefact, so a link to a sibling page goes to its copy."""
    if not tcfg:
        return {}
    out = {}
    for oid, o in cfg["artefacts"].items():
        if "path" in o:
            try:
                out[locate(repo, oid, o)] = address_of(repo, cfg, o, oid, tcfg)
            except Fail:
                continue
    return out


def version_files(repo: Repo, aid: str, art: dict, src: Path, cfg: dict | None = None,
                  tcfg: dict | None = None) -> tuple[dict[str, bytes], str, str, str, list[str]]:
    """(files, commit, kind, main file, warnings) for the artefact's current source."""
    warn: list[str] = []
    location = src.relative_to(repo.root).as_posix()
    if "path" in art:
        others = folder_addresses(repo, cfg, tcfg) if cfg and art.get("unit") != "folder" else {}
        addr = address_of(repo, cfg, art, aid, tcfg) if others else None
        files, used = unit_files(repo, aid, art, location, warn, others, addr)
        if art.get("unit") != "folder":
            fetched_too(repo, files, used, location, warn,
                        addr or (address_of(repo, cfg, art, aid, tcfg) if cfg and tcfg else f"check/{aid}"))
        commit = commit_of(repo.root, sorted(set(used)))
        main = location if art.get("unit") != "folder" else (
            f"{location}/index.html" if f"{location}/index.html" in repo.tracked() else location)
        return files, commit, "html", main, warn
    commit = require_committed(repo.root, src)
    kind = art.get("kind") or detect_kind(src)
    files = build_tree(repo.root, src, kind, art.get("title") or aid)
    return files, commit, kind, main_file(src, kind, repo.root), warn


def publish(repo: Repo, aid: str, target: str | None = None, dry_run: bool = False, by: str = "") -> dict:
    """Publish one artefact (see _publish), and add what happened to its project's feed."""
    res = _publish(repo, aid, target, dry_run, by)
    was_tags = res.pop("_was_tags", None)
    if not dry_run and res.get("action") in ("published", "republished", "moved", "retagged", "described"):
        _tn, tcfg = target_for(repo.config(), res.get("target"))
        extra = {}
        if res["action"] == "moved":
            extra = {"from": res.get("from"), "to": res.get("source")}
        if res["action"] == "retagged" and was_tags is not None:
            meta = read_json(backend(tcfg), node_key(res["address"])) or {}
            now_tags = meta.get("tags") or []
            extra = {"added": [t for t in now_tags if t not in was_tags], "removed": [t for t in was_tags if t not in now_tags]}
        record_event(repo, backend(tcfg), res["address"], res["action"], res.get("commit"), by=by, **extra)
    return res


def _publish(repo: Repo, aid: str, target: str | None = None, dry_run: bool = False, by: str = "") -> dict:
    cfg, art, tname, tcfg, src, addr = resolve(repo, aid, target)
    location = src.relative_to(repo.root).as_posix()
    files, commit, kind, source, warn = version_files(repo, aid, art, src, cfg, tcfg)
    title = art.get("title") or aid
    digest = tree_hash(files)
    b = backend(tcfg)
    meta = read_json(b, node_key(addr)) or {"schema": 1, "kind": "artefact", "path": addr, "id": aid,
                                            "versions": [], "files": []}
    result = {"id": aid, "target": tname, "address": addr, "commit": commit, "sha256": digest,
              "url": url_for(tcfg, addr), "source": location, **({"warnings": warn} if warn else {})}
    was = meta.get("location")
    moved = bool(meta.get("current") and was and was != location)
    feat = (feature_of(location) or {}).get("token") or art.get("feature")
    tags = tags_of(art)
    was_tags = list(meta.get("tags") or [])
    retag = sorted(was_tags) != tags
    desc = describe_of(art)  # its commentary, shown with it in the viewer
    redesc = (meta.get("description") or "") != desc
    made = commit_date(repo.root, commit)  # when the current version was made
    born = created_of(repo, art, location)  # when the artefact was created: the timeline's date
    # `created:` is written when an artefact is registered (new, adopt); publish only reads it (or works it out from
    # git), so a first publish leaves the registry as it was
    summary = lambda at, cur, th: {  # noqa: E731 — the parent folders' line for this artefact
        "kind": "artefact", "title": title, "updated": at, "current": cur, "unpublished": False, "feature": feat,
        "type": kind, "source": source, "location": location, "unit": art.get("unit"), "thumb": th.get("thumb"),
        **{k: th[k] for k in ("thumbs", "thumbs_dark") if k in th}, "tags": tags,
        "made": made, "created": born, "text": meta.get("text"), "deleted": None, **({"description": desc} if desc else {})}
    if not dry_run and relocated(art, location) and not repo.readonly:
        save_yaml(repo.config_path, cfg)
    if meta.get("current") and meta.get("sha256") == digest and not meta.get("unpublished"):
        notext = "text" not in meta  # published before content search (014): fill it in, no new version
        retitle = bool(meta.get("title")) and meta.get("title") != title
        if dry_run:
            redate = meta.get("made") != made or meta.get("created") != born
            return {**result, "action": "would-move" if moved else ("would-retag" if retag else (
                "would-describe" if redesc else ("would-retitle" if retitle else ("would-redate" if redate else (
                    "would-index" if notext else "unchanged")))))}
        if notext:
            meta["text"] = put_text(b, addr, files)
        if retitle:
            meta["title"] = title
        if moved or retag or redesc or retitle or notext or not meta.get("location") or meta.get("made") != made or meta.get("created") != born:
            # the same content, somewhere new: no new version; the record and the folder pages follow it
            at = now()
            if moved:
                meta.setdefault("moves", []).append({"from": was, "to": location, "at": at, "commit": commit})
            meta.update({"location": location, "source": source, "feature": feat, "tags": tags, "made": made,
                         "created": born})
            set_description(meta, desc)
            cur_v = next((v for v in meta["versions"] if v["commit"] == meta["current"]), meta)
            th, _added = fill_thumbs(b, addr, meta["current"], files, kind, cur_v)
            set_thumbs(meta, meta["current"], th)
            write_node(b, addr, meta)
            update_parents(b, addr, summary(meta["updated"], meta["current"], thumb_fields(meta)))
            ensure_viewer(b)
            if moved or retag:
                repo.append_log({"id": aid, "action": "move" if moved else "retag", "target": tname, "address": addr,
                                 **({"from": was} if moved else {}), "source": location, "commit": commit,
                                 "content_sha256": digest, "at": at, "tags": tags,
                                 "by": by or os.environ.get("SDLC_AGENT", "cli")})
                return {**result, "action": "moved" if moved else "retagged", **({"from": was} if moved else {}),
                        **({"_was_tags": was_tags} if not moved else {})}
            if redesc:
                return {**result, "action": "described"}
            return {**result, "action": "unchanged", "added": "text" if notext else "record"}
        cur = meta["current"]
        cur_v = next((v for v in meta["versions"] if v["commit"] == cur), meta)
        if not repo.readonly and not listed(b, addr, cur) and not logged(repo, addr, cur):
            # recorded on the bucket, but its folder doesn't list it and this repo never logged it: a publish stopped
            # after its record (before 042 the record came first). Finish it: the folder pages, the log and (in
            # publish) the feed. A publish finished from another clone is listed, so it is left alone
            update_parents(b, addr, summary(meta["updated"], cur, thumb_fields(meta)))
            ensure_viewer(b)
            repo.append_log({"id": aid, "action": "publish", "target": tname, "address": addr, "commit": cur,
                             "content_sha256": digest, "at": meta.get("updated") or now(),
                             "by": by or os.environ.get("SDLC_AGENT", "cli"), "url": result["url"], "source": location,
                             "tags": tags, "repaired": True})
            return {**result, "commit": cur, "action": "published", "repaired": True}
        if meta.get("source") and not (needs_thumbs(cur_v) and thumbs_possible()):
            ensure_viewer(b)
            return {**result, "action": "unchanged"}
        # same content, published before thumbnails (or their sizes and dark copies, 016) and types existed: add
        # them, change nothing else
        th, added = fill_thumbs(b, addr, cur, files, kind, cur_v)
        set_thumbs(meta, cur, th)
        meta["source"] = source
        write_node(b, addr, meta)
        update_parents(b, addr, summary(meta["updated"], cur, thumb_fields(meta)))
        ensure_viewer(b)
        return {**result, "action": "unchanged", "added": ", ".join(added) or "type"}
    sc = check_files(files, addr, all_addresses(repo, cfg, tcfg))
    if sc["warnings"]:
        result["warnings"] = result.get("warnings", []) + sc["warnings"]
    # back online (after unpublish, or delete and restore) with content an earlier version already has: that
    # version becomes current again, as a rollback would, rather than a copy of it under a new commit
    reuse = next((v for v in reversed(meta.get("versions") or []) if v.get("sha256") == digest), None) \
        if not meta.get("current") else None
    if dry_run and reuse and not sc["errors"]:
        return {**result, "action": "would-republish", "same_as": reuse["commit"], **({"from": was} if was and was != location else {})}
    if dry_run:
        return {**result, "action": "blocked" if sc["errors"] else "would-publish", "files": sorted(files),
                "size": sum(len(v) for v in files.values()), **({"errors": sc["errors"]} if sc["errors"] else {}),
                **({"from": was} if moved else {})}
    if sc["errors"]:
        raise Fail(f"{aid} is not self-contained, so it isn't published:\n  " + "\n  ".join(sc["errors"])
                   + "\nmake it self-contained first (artefacts.py vendor <page>), commit, and publish again")

    known = {v["commit"]: v for v in meta["versions"]}
    if reuse:
        commit = reuse["commit"]  # the version that already holds this content
        made = reuse.get("made") or made
    if commit not in known:
        put_version(b, key("_v", addr, commit), files)  # versions are written once (the bucket lock keeps them)
    for stale in set(meta.get("files", [])) - set(files):
        b.delete(key(addr, stale))
    put_tree(b, addr, files)

    subject = run("git", "-C", str(repo.root), "log", "-1", "--format=%s", commit).stdout.strip()
    at = now()
    th, _added = fill_thumbs(b, addr, commit, files, kind, known.get(commit))
    version = {"commit": commit, "subject": subject, "sha256": digest, "at": at, "made": made, "by": by or os.environ.get("SDLC_AGENT", "cli"),
               "files": sorted(files), "size": sum(len(v) for v in files.values()), "thumb": th.get("thumb"), **th}
    if commit not in known:
        meta["versions"].append(version)
    else:
        known[commit].update(th)
    if moved:
        meta.setdefault("moves", []).append({"from": was, "to": location, "at": at, "commit": commit})
    meta["text"] = put_text(b, addr, files)
    meta.update({"title": title, "artefact_kind": kind, "feature": feat, "project": cfg.get("project"),
                 "current": commit, "sha256": digest, "files": sorted(files), "updated": at, "unpublished": False,
                 "source": source, "location": location, "unit": art.get("unit"), "thumb": th.get("thumb"), "tags": tags,
                 "made": made, "created": born, "deleted": None})
    for k in ("thumbs", "thumbs_dark", "thumbs_at"):  # the current version's, not an earlier one's
        if k in th:
            meta[k] = th[k]
        else:
            meta.pop(k, None)
    set_description(meta, desc)
    # the record last of the bucket's writes: until it is there, a rerun publishes again in full (042)
    update_parents(b, addr, summary(at, commit, thumb_fields(meta)))
    ensure_viewer(b)
    write_node(b, addr, meta)
    entry = {"id": aid, "action": "publish", "target": tname, "address": addr, "commit": commit,
             "content_sha256": digest, "at": at, "by": version["by"], "url": result["url"], "source": location,
             "tags": tags, **({"republished": True} if reuse else {})}
    repo.append_log(entry)
    if reuse:
        return {**result, "commit": commit, "action": "republished", "same_as": commit,
                **({"from": was} if was and was != location else {})}
    return {**result, "action": "published", **({"from": was} if moved else {})}


def listed(b, addr: str, commit: str) -> bool:
    """Whether the artefact's folder page lists it at that commit."""
    parent, _, name = addr.rpartition("/")
    return ((read_json(b, node_key(parent)) or {}).get("children", {}).get(name) or {}).get("current") == commit


def logged(repo: Repo, addr: str, commit: str) -> bool:
    """Whether this repo's publish log has any entry for that address at that commit."""
    if not repo.log_path.exists():
        return False
    for line in repo.log_path.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("address") == addr and e.get("commit") == commit:
            return True
    return False


def _snippet(text: str, words: list[str], width: int = 180) -> str:
    """A line of the text around the first word found in it, for showing where it matched."""
    low = text.lower()
    hits = [i for i in (low.find(w) for w in words) if i >= 0]
    if not hits:
        return ""
    i = min(hits)
    a, z = max(0, i - width // 3), min(len(text), i + width)
    return ("…" if a else "") + " ".join(text[a:z].split()) + ("…" if z < len(text) else "")


# The search syntax, the viewer's (Gmail's): a word is searched for anywhere (details and what it says); "field:value"
# one field; "two words" a phrase; -word leaves out what matches; #name is tag:name. An unknown "x:" is just a word.
SEARCH_OPS = {"name": "name", "title": "name", "tag": "tag", "folder": "folder", "in": "folder", "kind": "kind",
              "type": "kind", "text": "text", "content": "text", "desc": "desc", "description": "desc", "file": "file",
              "feature": "feature", "commit": "commit", "is": "is", "after": "after", "before": "before"}
KIND_LABELS = {"md": "markdown", "html": "html page", "pdf": "pdf"}


def search_terms(query: str) -> list[dict]:
    out = []
    for m in re.finditer(r'(-)?(?:([a-z]+):)?(?:"([^"]*)"?|(\S+))', query, re.I):
        op = m.group(2).lower() if m.group(2) else None
        val = (m.group(3) if m.group(3) is not None else m.group(4) or "").lower()
        if op and op not in SEARCH_OPS:
            val, op = f"{op}:{val}", None
        elif op:
            op = SEARCH_OPS[op]
        if not op and re.fullmatch(r"[a-z]+:", val) and val[:-1] in SEARCH_OPS:
            continue  # "name:" with nothing after it
        if not op and len(val) > 1 and val.startswith("#"):
            op, val = "tag", val[1:]
        if val:
            out.append({"neg": bool(m.group(1)), "op": op, "val": val})
    return out


def _term_hits(t: dict, r: dict) -> bool:
    op, v = t["op"], t["val"]
    low = lambda *xs: " ".join(str(x) for x in xs if x).lower()  # noqa: E731
    if op == "tag":
        return v in [x.lower() for x in r["tags"]]
    if op == "text":
        return v in r["low_text"]
    if op == "name":
        return v in low(r["title"], r["name"])
    if op == "folder":
        return v in low(r["folder"], r["location"])
    if op == "kind":
        return v in low(KIND_LABELS.get(r["kind"] or "", ""), r["kind"])
    if op == "desc":
        return v in low(r["description"])
    if op == "file":
        return v in low(r["location"])
    if op == "feature":
        f = str(r["feature"] or "")
        if v.isdigit() and re.match(r"\d+", f):
            return int(re.match(r"\d+", f).group()) == int(v)
        return bool(f) and v in f.lower()
    if op == "commit":
        return low(r["commit"]).startswith(v)
    if op == "is":
        return {"unpublished": bool(r["unpublished"]), "published": not r["unpublished"],
                "deleted": bool(r.get("deleted"))}.get(v, False)
    if op in ("after", "before"):
        day, want = (r["created"] or "")[:10], v.replace("/", "-")
        return bool(day) and (day >= want if op == "after" else day < want)
    return v in r["low_details"] or v in r["low_text"]


def _rank(terms: list[dict], r: dict) -> int | None:
    """None unless every term holds (a -term must not); else a score: title matches first, then the details, then
    how often the words occur in the text."""
    score = 0
    for t in terms:
        hit = _term_hits(t, r)
        if hit == t["neg"]:
            return None
        if not t["neg"] and t["op"] in (None, "name", "text"):
            v = t["val"]
            score += (100 if v in r["title"].lower() else 0) + (10 if v in r["low_details"] else 0) + min(r["low_text"].count(v), 50)
        elif not t["neg"]:
            score += 10
    return score


def _record(name, title, location, kind, description, tags, feature, commit, unpublished, created, text) -> dict:
    folder = location.rsplit("/", 1)[0] if location and "/" in location else ""
    details = " ".join(str(x) for x in [title, name, location, folder, feature and f"feature {feature}", commit, kind,
                                         description, *tags] if x)
    return {"name": name, "title": title, "location": location, "folder": folder, "kind": kind, "description": description,
            "tags": tags, "feature": feature, "commit": commit, "unpublished": unpublished, "created": created,
            "text": text, "low_text": text.lower(), "low_details": details.lower()}


def search(repo: Repo, query: str, published: bool = False, target: str | None = None, limit: int = 20) -> dict:
    """Find artefacts by what they say and their details, for an agent, with the viewer's syntax (name:, tag:,
    folder:, kind:, text:, desc:, file:, feature:, commit:, is:, after:, before:, "phrases", -exclude). By default
    this repo's registered artefacts as committed (the text a publish indexes), with no network; `published`:
    everything published to the target, every project, from the texts kept in the bucket."""
    terms = search_terms(query)
    if not terms:
        raise Fail('search for what? give some words, or fields such as name:plan, tag:x, kind:pdf, after:2026-01-31')
    warnings = []
    if any(t["op"] == "is" and t["val"] == "starred" for t in terms):
        warnings.append("is:starred is ignored here: stars belong to the person signed in to the viewer")
        terms = [t for t in terms if not (t["op"] == "is" and t["val"] == "starred")]
    bad = [t["val"] for t in terms if t["op"] in ("after", "before") and not re.fullmatch(r"\d{4}[-/]\d{2}[-/]\d{2}", t["val"])]
    if bad:
        raise Fail(f"after: and before: take a date, YYYY-MM-DD (got {', '.join(bad)})")
    want_unpub = any(t["op"] == "is" and t["val"] in ("unpublished", "deleted") and not t["neg"] for t in terms)
    words = [t["val"] for t in terms if not t["neg"] and t["op"] in (None, "text")]
    cfg = repo.config() if not published else None
    try:
        tname, tcfg = target_for(cfg, target)
    except Fail:
        if published:
            raise
        tname, tcfg = None, None
    hits = []
    if not published:
        for aid, art in cfg["artefacts"].items():
            try:
                src = repo.root / locate(repo, aid, art)
                files, commit, kind, _m, _w = version_files(repo, aid, art, src, cfg, tcfg)
            except Fail:
                continue  # not committed (or gone): nothing a publish would index
            location = src.relative_to(repo.root).as_posix()
            feat = (feature_of(location) or {}).get("token") or art.get("feature")
            created = art.get("created") or (created_of(repo, art, location) if any(t["op"] in ("after", "before") for t in terms) else None)
            text = text_of(files)
            r = _record(aid, art.get("title") or aid, location, kind, describe_of(art), tags_of(art), feat, commit,
                        bool(art.get("unpublished")), created, text)
            score = _rank(terms, r)
            if score is not None:
                addr = address_of(repo, cfg, art, aid, tcfg) if tcfg else None
                hits.append({"id": aid, "title": r["title"], "address": addr, "score": score, "source": location,
                             "url": url_for(tcfg, addr) if addr else None, "snippet": _snippet(text, words)})
    else:
        b = backend(tcfg)
        found: list[tuple[str, dict]] = []
        todo = [""]
        while todo:  # walk the folder indexes down from the root
            path = todo.pop()
            node = read_json(b, node_key(path)) or {}
            for name, ch in (node.get("children") or {}).items():
                sub = key(path, name)
                if ch.get("kind") == "node":
                    todo.append(sub)
                elif want_unpub or not ch.get("unpublished"):
                    found.append((sub, ch))
        from concurrent.futures import ThreadPoolExecutor

        def one(item):
            addr, ch = item
            raw = b.get(ch["text"]) if ch.get("text") and not ch.get("unpublished") else None
            return addr, ch, (raw or b"").decode("utf-8", "replace")
        with ThreadPoolExecutor(8) as pool:
            for addr, ch, text in pool.map(one, found):
                name = addr.rsplit("/", 1)[-1]
                r = _record(name, ch.get("title") or name, ch.get("location") or ch.get("source") or "", ch.get("type"),
                            ch.get("description") or "", ch.get("tags") or [], ch.get("feature"), ch.get("current"),
                            bool(ch.get("unpublished")), ch.get("created") or ch.get("made") or ch.get("updated"), text)
                r["low_details"] = (r["low_details"] + " " + addr.lower())
                r["deleted"] = ch.get("deleted")
                score = _rank(terms, r)
                if score is not None:
                    hits.append({"address": addr, "title": r["title"], "score": score, "url": url_for(tcfg, addr),
                                 **({"unpublished": True} if r["unpublished"] else {}),
                                 **({"deleted": ch["deleted"]} if ch.get("deleted") else {}), "snippet": _snippet(text, words)})
    hits.sort(key=lambda h: (-h["score"], h["title"].lower()))
    return {"query": query, "where": f"published to {tname}" if published else "this repo, as committed",
            "found": len(hits), "results": hits[:limit], **({"warnings": warnings} if warnings else {})}


NEVER_PUBLISHED = "skipped (never published: `publish <id>`, or --changed --include-new)"


def publish_many(repo: Repo, changed_only: bool, target: str | None = None, dry_run: bool = False,
                 tag_filter: list[str] | None = None, include_new: bool = False) -> dict:
    """Publish every artefact (or only those whose content or place changed since their last publish),
    one at a time. A failure is reported and the rest carry on; unpublished artefacts are left alone. With
    `changed_only`, artefacts never published are left alone too (registered for a preview, say), unless
    `include_new`: publishing something for the first time is asked for by name, or with --all."""
    cfg = repo.config()
    _tname, tcfg = target_for(cfg, target)
    last: dict[str, dict] = {}
    for e in repo.log():
        if e.get("action") in ("publish", "move", "retag", "rollback", "unpublish", "restore"):
            last[e["id"]] = e
    rows, failed = [], 0
    known: dict[str, str] | None = None
    for aid, art in cfg["artefacts"].items():
        if not has_tags(art, tag_filter):
            continue
        e = last.get(aid)
        if e and e.get("action") in ("unpublish", "restore"):  # restored: back in the registry, still off the site
            rows.append({"id": aid, "action": "skipped (unpublished)"})
            continue
        if changed_only and not e and not include_new:
            rows.append({"id": aid, "action": NEVER_PUBLISHED})
            continue
        try:
            src = repo.root / locate(repo, aid, art)
            files, _commit, _kind, _main, warn = version_files(repo, aid, art, src, cfg, tcfg)
            location = src.relative_to(repo.root).as_posix()
            digest = tree_hash(files)
            size = sum(len(v) for v in files.values())
            same = bool(e) and e.get("content_sha256") == digest
            here = bool(e) and e.get("source", location) == location
            if same and here and sorted(e.get("tags") or []) != tags_of(art) and ("tags" in e or tags_of(art)):
                here = False  # only its tags changed: the record is updated, no new version
            if (changed_only or dry_run) and same and here:
                # the content is the same: only the record's dates (when made, when created) may be out of step
                b = backend(tcfg)
                meta = read_json(b, node_key(address_of(repo, cfg, art, aid, tcfg))) or {}
                redesc = (meta.get("description") or "") != describe_of(art)
                redesc = redesc or bool(meta.get("title")) and meta.get("title") != (art.get("title") or aid)  # a new title
                notext = bool(meta) and "text" not in meta  # published before content search: index it
                redate = meta.get("made") != commit_date(repo.root, _commit) or meta.get("created") != created_of(repo, art, location)
                cur_v = next((v for v in meta.get("versions") or [] if v["commit"] == meta.get("current")), meta)
                nothumb = bool(meta) and needs_thumbs(cur_v) and thumbs_possible()  # before 016's sizes and dark copies
                if not (redesc or notext or redate or nothumb):
                    rows.append({"id": aid, "action": "unchanged", "source": location})
                    continue
                if dry_run:
                    rows.append({"id": aid, "action": "would-describe" if redesc else ("would-redate" if redate else (
                                     "would-index" if notext else "would-thumb")),
                                 "source": location, "files": 0, "size": 0})
                    continue
            if dry_run:
                errs = []
                if not same:
                    if known is None:
                        known = all_addresses(repo, cfg, tcfg)
                    sc = check_files(files, address_of(repo, cfg, art, aid, tcfg), known)
                    errs, warn = sc["errors"], warn + sc["warnings"]
                moved_too = (e or {}).get("source", location) != location
                rows.append({"id": aid, "action": "blocked" if errs else (
                                 ("would-move" if moved_too else "would-retag") if same else "would-publish"),
                             "source": location, "files": len(files), "size": size,
                             **({"errors": errs} if errs else {}), **({"warnings": warn} if warn else {})})
                continue
            r = publish(repo, aid, target, by=os.environ.get("SDLC_AGENT", ""))
            rows.append({k: r[k] for k in ("id", "action", "added", "source", "url", "warnings", "from") if k in r})
        except Fail as exc:
            failed += 1
            rows.append({"id": aid, "action": "failed", "error": str(exc).splitlines()[0]})
    todo = [r for r in rows if r["action"] in ("would-publish", "would-move", "would-retag", "would-describe", "would-redate", "would-index", "would-thumb", "would-republish")]
    out = {"artefacts": rows, "failed": failed,
           "counts": {a: sum(1 for r in rows if r["action"] == a) for a in dict.fromkeys(r["action"] for r in rows)}}
    if dry_run and any(r["action"] == "blocked" for r in rows):
        out["blocked"] = "not self-contained: run vendor on those pages (or fix them), commit, and dry-run again"
    if dry_run:
        out["to_publish"] = {"artefacts": len(todo), "files": sum(r.get("files", 0) for r in todo),
                             "bytes": sum(r.get("size", 0) for r in todo)}
    if failed:
        out["ok"] = False
    return out


def link_viewer(folder: Path) -> list[str]:
    """Point a local copy's `_viewer/` files at the viewer's source, so an edit shows on the next reload with
    nothing republished (a dev preview). Returns the files linked."""
    d = folder / "_viewer"
    d.mkdir(parents=True, exist_ok=True)
    done = []
    for name in viewer_files():
        dest = d / name
        if dest.exists() or dest.is_symlink():
            dest.unlink()
        dest.symlink_to((VIEWER_SRC / name).resolve())
        done.append(name)
    return done


def preview(repo: Repo, aid: str | None, target: str | None, port: int | None, serve_it: bool = True,
            into: str | None = None, dev: bool = False) -> dict:
    """Publish into a fresh temporary folder and serve it on localhost, so the owner sees the pages and
    the nested index before anything goes to the real target. The registry, the log and the target are
    not touched; links between artefacts use the real target's layout, so they resolve as they will.
    `into` keeps the copy in that folder (emptied first, kept afterwards); `dev` also links its viewer to the
    viewer's source, so viewer changes show on a reload (`make dev`)."""
    global PREVIEW
    cfg = repo.config()
    try:
        _tname, real = target_for(cfg, target)
    except Fail:
        real = {}
    port = port or free_port()
    srv = None
    if serve_it:  # take the port first: a taken one fails here, before anything is built
        srv = http_server(port, Path(tempfile.gettempdir()))
    if into:
        folder = Path(into).expanduser().resolve()
        if folder.exists() and any(folder.iterdir()):
            if not (folder / ".artefacts-preview").is_file():  # only ever empty a folder a preview made
                raise Fail(f"{folder} isn't empty and isn't a preview's folder: give a new or empty one")
            shutil.rmtree(folder)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / ".artefacts-preview").write_text("a local preview copy (publish --preview --into); emptied on each run\n")
    else:
        sweep_previews()
        folder = Path(tempfile.mkdtemp(prefix=PREVIEW_PREFIX))
        (folder / PREVIEW_PID).write_text(f"{os.getpid()}\n")  # 040: a later run removes it if this one was killed
    throwaway = serve_it and not into  # deleted however this run ends (a dry run without serving hands it back)
    if throwaway:
        stop_on_signals()  # 040: a stop while still building ends here too, through the finally below
    try:
        return _preview_in(repo, aid, cfg, real, port, srv, serve_it, into, dev, folder)
    finally:
        if throwaway:
            shutil.rmtree(folder, ignore_errors=True)


def _preview_in(repo: Repo, aid, cfg, real, port, srv, serve_it, into, dev, folder):
    global PREVIEW
    PREVIEW = {"backend": "dir", "path": str(folder), "layout": real.get("layout") or DEFAULT_LAYOUT,
               "base_url": f"http://localhost:{port}"}
    repo.readonly = True
    try:
        if aid:
            r = publish(repo, aid)
            rows, failed = [{k: r[k] for k in ("id", "action", "source", "warnings") if k in r}], 0
        else:
            out = publish_many(repo, changed_only=False)
            rows, failed = out["artefacts"], out["failed"]
        top = address((PREVIEW["layout"]).split("{id}")[0].rstrip("/") or "",
                      {"project": cfg.get("project"), "group": cfg.get("group")})
        url = url_for(PREVIEW, top, viewer=True)
    except BaseException:
        if srv:
            srv.server_close()
        raise
    finally:
        PREVIEW, repo.readonly = None, False
    for row in rows:  # in a preview nothing is published: say what the real publish would do
        if row.get("action") == "published":
            row["action"] = "previewed"
        row.pop("url", None)
    if dev:
        link_viewer(folder)
    result = {"preview": url, "artefacts": rows, "failed": failed, **({"ok": False} if failed else {})}
    if not serve_it:
        return {**result, "folder": str(folder)}
    print(f"preview at {url}  (nothing published; Ctrl-C or kill to stop; "
          + (f"the copy stays in {folder}" if into else "the copy is deleted then") + ")"
          + ("; the viewer is linked to its source: edit, then reload" if dev else ""), file=sys.stderr, flush=True)
    import functools
    srv.RequestHandlerClass = functools.partial(srv.RequestHandlerClass.func, directory=str(folder))
    serve_until_stopped(srv)  # the caller deletes a throwaway copy
    return result


# 040: a preview's throwaway copy is deleted when it stops, by a signal too; one killed outright (SIGKILL) can't,
# so each new preview removes the copies whose process has gone (or, older than a day, that name none).
PREVIEW_PREFIX, PREVIEW_PID = "artefacts-preview-", ".artefacts-preview-pid"


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def sweep_previews(tmp: Path | None = None, day: float = 86400) -> list[str]:
    """Remove the temp folders of previews no longer running; returns their names."""
    gone = []
    for d in Path(tmp or tempfile.gettempdir()).glob(PREVIEW_PREFIX + "*"):
        if not d.is_dir() or d.is_symlink():
            continue
        try:
            pid = int((d / PREVIEW_PID).read_text().strip())
            dead = not _alive(pid)
        except (OSError, ValueError):  # made before 040, or half made: only once it is a day old
            try:
                dead = time.time() - d.stat().st_mtime > day
            except OSError:
                continue
        if dead:
            shutil.rmtree(d, ignore_errors=True)
            gone.append(d.name)
    return gone


def stop_on_signals() -> None:
    """SIGTERM and SIGHUP end the run as Ctrl-C does (KeyboardInterrupt), so `finally` blocks run."""
    import signal

    def stop(*_a):
        raise KeyboardInterrupt
    for sig in (signal.SIGTERM, signal.SIGHUP):
        try:
            signal.signal(sig, stop)
        except (ValueError, OSError):  # not the main thread
            pass


# ----------------------------------------------------------------- the public site (028)
# `site build` makes a static, read-only copy of a chosen set of artefacts for a public host (GitHub Pages): the
# preview's folder target with the layout {id}, every version the publish log records (each published from a git
# worktree at its commit, at its logged time), and the viewer in site mode (window.SDLC_SITE: no sign-in, stars
# sync, shares, owner panel or push; view-only slide shows from artefacts/site.yaml).

SITE_KEYS = {"title", "intro", "featured", "include", "exclude", "history", "slideshows"}
SITE_MARK = ".artefacts-site"
COLL_ID_RE = re.compile(r"^c_[A-Za-z0-9_-]{6,24}$")  # as the Worker's collections.js


def site_config(repo: Repo) -> dict:
    path = repo.dir / "site.yaml"
    scfg = load_yaml(path)
    if not scfg:
        raise Fail(f"no {path}: write one (title, include, …; see the skill) to choose what goes on the site")
    bad = set(scfg) - SITE_KEYS
    if bad:
        raise Fail(f"{path}: unknown key(s) {', '.join(sorted(bad))} (known: {', '.join(sorted(SITE_KEYS))})")
    if not scfg.get("include"):
        raise Fail(f"{path}: `include` lists nothing: name the ids, id patterns (template-*) or folders (artefacts/demo/)")
    if scfg.get("history", "log") not in ("log", "current"):
        raise Fail(f"{path}: history is `log` (every published version) or `current`")
    return scfg


def site_pick(repo: Repo, scfg: dict) -> list[str]:
    """The ids on the site, in the registry's order: `include` then `exclude`, each an id, an id pattern or a folder."""
    import fnmatch
    arts = repo.config()["artefacts"]
    locs = {aid: locate(repo, aid, art) for aid, art in arts.items()}

    def match(entry: str) -> set[str]:
        entry = str(entry)
        if entry.endswith("/"):
            return {a for a, loc in locs.items() if (loc + "/").startswith(entry)}
        if any(c in entry for c in "*?["):
            return {a for a in arts if fnmatch.fnmatchcase(a, entry)}
        if entry not in arts:
            raise Fail(f"site.yaml names {entry!r}, which isn't in {repo.config_path}")
        return {entry}

    keep = set().union(*(match(e) for e in scfg.get("include") or []))
    keep -= set().union(set(), *(match(e) for e in scfg.get("exclude") or []))
    return [a for a in arts if a in keep]


def site_history(repo: Repo, aid: str) -> list[tuple[str, str, int]]:
    """(commit, at, n) for each version the publish log records for this artefact, oldest first, one per commit;
    n is its line in the log, which orders publishes made in the same second."""
    out, seen = [], set()
    for n, e in enumerate(repo.log()):
        if e.get("id") == aid and e.get("action") == "publish" and e.get("commit") and e["commit"] not in seen:
            seen.add(e["commit"])
            out.append((e["commit"], e.get("at") or now(), n))
    return out


def site_slideshows(repo: Repo, scfg: dict, ids: list[str]) -> dict:
    shows = {}
    for i, s in enumerate(scfg.get("slideshows") or []):
        sid = str(s.get("id") or f"c_site{i + 1}")
        if not COLL_ID_RE.match(sid):
            raise Fail(f"site.yaml: slide show id {sid!r} must look like c_ and 6–24 letters, digits, - or _")
        items = []
        for ref in s.get("items") or []:
            aid, _, ver = str(ref).partition("@")
            if aid not in ids:
                raise Fail(f"site.yaml: slide show {sid} names {aid!r}, which isn't on the site")
            items.append({"a": aid, **({"v": ver} if ver else {})})
        shows[sid] = {"kind": "slides", "title": str(s.get("title") or sid), "items": items,
                      "opts": s.get("opts") or {}, "created": "", "updated": 0}
    return shows


def site_list(repo: Repo) -> dict:
    scfg = site_config(repo)
    ids = site_pick(repo, scfg)
    arts = repo.config()["artefacts"]
    hist = scfg.get("history", "log") == "log"
    rows = [{"id": a, "title": arts[a].get("title") or a, "location": locate(repo, a, arts[a]),
             "versions": max(1, len(site_history(repo, a))) if hist else 1} for a in ids]
    return {"title": scfg.get("title"), "count": len(rows), "artefacts": rows,
            "slideshows": [s["title"] for s in site_slideshows(repo, scfg, ids).values()]}


def site_build(repo: Repo, into: str | None = None) -> dict:
    """Build the site into `into` (default _site/): emptied first if a site build made it, refused otherwise."""
    global PREVIEW, _NOW
    scfg = site_config(repo)
    ids = site_pick(repo, scfg)
    if not ids:
        raise Fail("site.yaml chooses no artefacts")
    shows = site_slideshows(repo, scfg, ids)
    if scfg.get("featured") and scfg["featured"] not in ids:
        raise Fail(f"site.yaml: featured {scfg['featured']!r} isn't on the site")
    folder = Path(into or repo.root / "_site").expanduser().resolve()
    if folder.exists() and any(folder.iterdir()):
        if not (folder / SITE_MARK).is_file():
            raise Fail(f"{folder} isn't empty and isn't a site build's folder: give a new or empty one")
        shutil.rmtree(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / SITE_MARK).write_text("a site build (artefacts.py site build); emptied on each run\n")
    PREVIEW = {"backend": "dir", "path": str(folder), "layout": "{id}", "base_url": ""}
    warnings: list[str] = []
    versions = Counter()
    trees: dict[str, Path] = {}
    tmp = Path(tempfile.mkdtemp(prefix="artefacts-site-"))
    repo.readonly = True
    try:
        if scfg.get("history", "log") == "log":
            # every logged version, oldest first across the site, each from a worktree at its commit
            steps = sorted(((at, n, c, a) for a in ids for c, at, n in site_history(repo, a)))
            for at, _n, c, aid in steps:
                if run("git", "-C", str(repo.root), "cat-file", "-e", f"{c}^{{commit}}", check=False).returncode:
                    warnings.append(f"{aid}: commit {c} isn't in this clone (a shallow clone? fetch-depth: 0): skipped")
                    continue
                if c not in trees:
                    wt = tmp / c
                    run("git", "-C", str(repo.root), "worktree", "add", "--detach", "--quiet", str(wt), c)
                    trees[c] = wt
                old = Repo(trees[c])
                old.readonly = True
                try:
                    if aid not in (old.config().get("artefacts") or {}):
                        # registered in a later commit than its content (adopt, then commit): use today's entry
                        cfg_old = old.config()
                        cfg_old["artefacts"][aid] = repo.config()["artefacts"][aid]
                        save_yaml(old.config_path, cfg_old)
                    _NOW = at
                    r = publish(old, aid)
                    if r.get("action") in ("published", "republished"):
                        versions[aid] += 1
                except Fail as e:
                    warnings.append(f"{aid} at {c}: {str(e).splitlines()[0]}: skipped")
                finally:
                    _NOW = None
        rows = []
        arts = repo.config()["artefacts"]
        for aid in ids:  # then the tree as it is now, dated when it was committed (not when the site was built)
            loc = locate(repo, aid, arts[aid])
            made = run("git", "-C", str(repo.root), "log", "-1", "--format=%ct", "--", loc, check=False).stdout.strip()
            _NOW = (dt.datetime.fromtimestamp(int(made), dt.timezone.utc).isoformat().replace("+00:00", "Z")
                    if made else None)
            try:
                r = publish(repo, aid)
            except Fail as e:
                warnings.append(f"{aid}: {str(e).splitlines()[0]}")
                continue
            if r.get("action") in ("published", "republished"):
                versions[aid] += 1
            rows.append({"id": aid, "versions": versions[aid], **({"warnings": r["warnings"]} if r.get("warnings") else {})})
        _NOW = None
    finally:
        PREVIEW, _NOW, repo.readonly = None, None, False
        for wt in trees.values():
            run("git", "-C", str(repo.root), "worktree", "remove", "--force", str(wt), check=False)
        run("git", "-C", str(repo.root), "worktree", "prune", check=False)
        shutil.rmtree(tmp, ignore_errors=True)
    for private in ("_owner", "_shares", "_push", "_prefs"):  # nothing a Worker would serve goes on a public host
        p = folder / private
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()
    root = folder / "_" / "index.json"  # the root is the site: its name, not "Artefacts"
    if scfg.get("title") and root.is_file():
        top = json.loads(root.read_text(encoding="utf-8"))
        top["title"] = scfg["title"]
        root.write_text(json.dumps(top, ensure_ascii=False, indent=1), encoding="utf-8")
    site = {"title": scfg.get("title") or "", "intro": scfg.get("intro") or "", "featured": scfg.get("featured") or "",
            "slideshows": shows}
    app = folder / "_viewer" / "app.js"
    app.write_text("window.SDLC_SITE = " + json.dumps(site, ensure_ascii=False) + ";\n"
                   + (VIEWER_SRC / "app.js").read_text(encoding="utf-8"), encoding="utf-8")
    (folder / ".nojekyll").write_text("")
    (folder / "404.html").write_text(
        '<!doctype html><meta charset="utf-8"><title>Not found</title><meta name="viewport" content="width=device-width">'
        '<body style="font:16px system-ui;margin:3em">Nothing here. <a id="h" href="./">The site</a>'
        '<script>var p=location.pathname.split("/").filter(Boolean);if(location.hostname.endsWith("github.io")&&p.length)'
        'document.getElementById("h").href="/"+p[0]+"/";</script>')
    return {"folder": str(folder), "count": len(rows), "versions": sum(r["versions"] for r in rows), "artefacts": rows,
            "slideshows": [s["title"] for s in shows.values()], **({"warnings": warnings} if warnings else {})}


def site_preview(repo: Repo, port: int | None) -> dict:
    """Build into .dev/site/<project>/ and serve .dev/site/, so the site sits under /<project>/ as on GitHub Pages."""
    import functools
    port = port or 8792
    srv = http_server(port, Path(tempfile.gettempdir()))
    proj = repo.config().get("project") or "site"
    base = repo.root / ".dev" / "site"
    try:
        out = site_build(repo, str(base / proj))
    except BaseException:
        srv.server_close()
        raise
    url = f"http://localhost:{port}/{proj}/"
    print(f"site preview at {url}  (as GitHub Pages will serve it; Ctrl-C or kill to stop)", file=sys.stderr, flush=True)
    srv.RequestHandlerClass = functools.partial(srv.RequestHandlerClass.func, directory=str(base))
    serve_until_stopped(srv)
    return {**out, "preview": url}


def port_in_use(port: int) -> bool:
    """Whether something already answers on localhost:port, on IPv4 or IPv6 (a browser's "localhost" may be
    either, so a server on ::1 alone still takes the port from us)."""
    import socket
    for fam, host in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        try:
            with socket.socket(fam) as c:
                c.settimeout(0.3)
                if c.connect_ex((host, port)) == 0:
                    return True
        except OSError:
            continue
    return False


def http_server(port: int, folder: Path):
    """A quiet static server for `folder` on localhost:port, bound now, so a taken port fails before any work."""
    import functools
    import http.server

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *_a):
            pass

    if port_in_use(port):
        raise Fail(f"port {port} is already in use (another server answers on localhost:{port}): "
                   f"pick another with --port, or stop that one")
    class Server(http.server.ThreadingHTTPServer):
        request_queue_size = 128  # a viewer asks for dozens of thumbnails at once; the default 5 drops some
        daemon_threads = True

    try:
        return Server(("127.0.0.1", port), functools.partial(Quiet, directory=str(folder)))
    except OSError as e:
        raise Fail(f"port {port} can't be used ({e.strerror}): pick another with --port") from e


def serve_until_stopped(srv) -> None:
    """Serve until Ctrl-C or a kill (SIGTERM, SIGHUP); the server is in this process, so it stops with it."""
    stop_on_signals()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


def free_port() -> int:
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def urls(repo: Repo, target: str | None = None, tag_filter: list[str] | None = None) -> dict:
    """Every artefact's URL and viewer, by id and by repo path (each page of a folder artefact too)."""
    cfg = repo.config()
    _tname, tcfg = target_for(cfg, target)
    published = {e["id"] for e in repo.log() if e.get("action") in ("publish", "move", "retag", "rollback")}
    by_id, by_source = {}, {}
    for aid, art in cfg["artefacts"].items():
        if not has_tags(art, tag_filter):
            continue
        addr = address_of(repo, cfg, art, aid, tcfg)
        loc = art.get("source", f"artefacts/{aid}")
        url = url_for(tcfg, addr)
        by_id[aid] = {"url": url, "viewer": url_for(tcfg, addr, viewer=True), "address": addr, "source": loc,
                      "published": aid in published, **({"tags": tags_of(art)} if art.get("tags") else {})}
        by_source[loc] = {"id": aid, "url": url}
        if art.get("unit") == "folder":
            for p in repo.tracked():
                if p.startswith(loc + "/") and p.endswith(HTML):
                    by_source[p] = {"id": aid, "url": url.rstrip("/") + "/" + urllib.parse.quote(p[len(loc) + 1:])}
    return {"by_id": by_id, "by_source": by_source}


def versions(repo: Repo, aid: str, target: str | None = None) -> dict:
    *_, tcfg, _src, addr = resolve(repo, aid, target)
    meta = read_json(backend(tcfg), node_key(addr))
    if not meta:
        raise Fail(f"{aid} has never been published to this target")
    base = (tcfg.get("base_url") or "").rstrip("/")
    for v in meta["versions"]:
        v["url"] = f"{base}/{key('_v', addr, v['commit'])}/" if base else key("_v", addr, v["commit"])
    return meta


def thumb_fill(repo: Repo | None, aid: str | None, versions: bool = False, target: str | None = None,
               dry_run: bool = False, redo: bool = False, published: bool = False) -> dict:
    """Make the thumbnails published artefacts are missing (016's sizes and dark copies): the current version's,
    and with `versions` every older one's too, from the files kept under _v/. With `redo`, make them all again,
    those already made included (after a change to the sizes, the quality or a page's thumbnail state). With
    `published`, every artefact on the target, every project, found by walking its folder indexes (no repo
    needed). No new version, no feed event; the feed's events for those versions get the new thumbnails too."""
    if not dry_run and not thumbs_possible():
        raise Fail("no thumbnails can be made here: no headless Chrome (or SDLC_ARTEFACTS_THUMBS=0)")
    if published:
        _tname, tcfg = target_for(None, target)
        b = backend(tcfg)
        work = [(a, a, b) for a in published_addresses(b)]
    else:
        cfg = repo.config()
        ids = [aid] if aid else list(cfg.get("artefacts") or {})
        if aid and aid not in (cfg.get("artefacts") or {}):
            raise Fail(f"no artefact {aid!r}")
        work = []
        for i in ids:
            _cfg, _art, _tname, tcfg, _src, addr = resolve(repo, i, target)
            work.append((i, addr, backend(tcfg)))
    rows: list[dict] = []
    touched: dict[str, tuple] = {}  # feed key -> (backend, {addr: meta})
    for n, (rid, addr, b) in enumerate(work, 1):
        try:
            got, meta = _fill_addr(b, addr, rid, versions, dry_run, redo)
            rows.extend(got)
            if meta and not dry_run:
                touched.setdefault(feed_key(addr), (b, {}))[1][addr] = meta
        except Fail as e:  # one artefact's failure is its row; the rest carry on
            rows.append({"id": rid, "action": "failed", "error": str(e)})
        if published:
            print(f"[{n}/{len(work)}] {addr}: {rows[-1]['action'] if rows else '-'}", file=sys.stderr, flush=True)
    events = 0
    for k, (b, metas) in touched.items():
        try:
            events += sync_feed_thumbs(b, k, metas)
        except Fail as e:
            rows.append({"id": k, "action": "failed", "error": f"feed: {e}"})
    failed = sum(r["action"] == "failed" for r in rows)
    return {"artefacts": rows, "dry_run": dry_run, "failed": failed, "feed_events_updated": events,
            **({"ok": False} if failed else {})}


def published_addresses(b) -> list[str]:
    """Every artefact address on a target, from its folder indexes, root down."""
    out, todo = [], [""]
    while todo:
        path = todo.pop()
        node = read_json(b, node_key(path)) or {}
        for name, ch in (node.get("children") or {}).items():
            sub = key(path, name) if path else name
            if ch.get("kind") == "node":
                todo.append(sub)
            elif ch.get("kind") == "artefact":
                out.append(sub)
    return sorted(out)


def sync_feed_thumbs(b, k: str, metas: dict[str, dict]) -> int:
    """Give a feed's events the thumbnails their versions have now (an event keeps a copy from when it was made).
    Returns how many events changed; writes the feed only if any did."""
    feed = read_json(b, k)
    if not feed or not feed.get("events"):
        return 0
    changed = 0
    for ev in feed["events"]:
        meta = metas.get(ev.get("address"))
        if not meta:
            continue
        v = next((x for x in meta.get("versions") or [] if ev.get("commit") and x["commit"] == ev["commit"]), None)
        src = v if v and v.get("thumbs") else (meta if ev.get("action") not in PUBLISH_EVENTS and meta.get("thumbs") else None)
        if not src:
            continue
        want = thumb_fields(src)
        new = {**{f: x for f, x in ev.items() if f not in THUMB_FIELDS}, **{f: x for f, x in want.items() if x not in (None, {})}}
        if new != ev:
            ev.clear()
            ev.update(new)
            changed += 1
    if changed:
        b.put(k, (json.dumps(feed, indent=1, sort_keys=True) + "\n").encode(), "application/json; charset=utf-8")
    return changed


def _fill_addr(b, addr: str, rid: str, versions: bool, dry_run: bool, redo: bool = False) -> tuple[list[dict], dict | None]:
    """One artefact's thumbnails, by its address on the target: its rows, and its record (None if not published)."""
    rows: list[dict] = []
    meta = read_json(b, node_key(addr))
    if not meta or not meta.get("current"):
        return [{"id": rid, "action": "skipped (not published)"}], None
    todo = [v for v in meta["versions"] if (versions or v["commit"] == meta["current"]) and (redo or needs_thumbs(v))]
    if not todo:
        return [{"id": rid, "action": "unchanged"}], meta
    if dry_run:
        return [{"id": rid, "commit": v["commit"], "action": "would-rethumb" if redo else "would-thumb"} for v in todo], meta
    from concurrent.futures import ThreadPoolExecutor
    for v in todo:
        names = list(v["files"])
        with ThreadPoolExecutor(8) as pool:  # each read is a wrangler run: in parallel
            files = dict(zip(names, pool.map(lambda n: b.get(key("_v", addr, v["commit"], n)), names)))
        if any(d is None for d in files.values()):
            rows.append({"id": rid, "commit": v["commit"], "action": "failed", "error": "files missing under _v/"})
            continue
        th, added = fill_thumbs(b, addr, v["commit"], files, meta.get("artefact_kind") or "html", v, redo)
        set_thumbs(meta, v["commit"], th)
        if redo and added and "thumbs_dark" not in th:  # dark couldn't be checked this time: back to unchecked
            v.pop("thumbs_dark", None)
            if meta.get("current") == v["commit"]:
                meta.pop("thumbs_dark", None)
        rows.append({"id": rid, "commit": v["commit"], "action": ("rethumbed" if redo else "thumbed") if added else "unchanged",
                     **({"added": ", ".join(added)} if added else {})})
    write_node(b, addr, meta)
    node = read_json(b, node_key(addr.rsplit("/", 1)[0] if "/" in addr else "")) or {}
    line = (node.get("children") or {}).get(addr.rsplit("/", 1)[-1])
    if line:  # the folder pages' line, so every view shows the current version's new thumbnails
        update_parents(b, addr, {**line, "updated": line.get("updated") or meta.get("updated"),
                                 **thumb_fields(meta)})
    return rows, meta


def rollback(repo: Repo, aid: str, commit: str, target: str | None = None) -> dict:
    _cfg, _art, tname, tcfg, _src, addr = resolve(repo, aid, target)
    b = backend(tcfg)
    meta = read_json(b, node_key(addr))
    if not meta:
        raise Fail(f"{aid} has never been published to this target")
    match = [v for v in meta["versions"] if v["commit"].startswith(commit)]
    if len(match) != 1:
        raise Fail(f"{commit!r} matches {len(match)} versions of {aid}; known: "
                   + ", ".join(v["commit"] for v in meta["versions"]))
    v = match[0]
    files = {}
    for name in v["files"]:
        data = b.get(key("_v", addr, v["commit"], name))
        if data is None:
            raise Fail(f"version {v['commit']} is missing {name} in the bucket")
        files[name] = data
    for stale in set(meta.get("files", [])) - set(files):
        b.delete(key(addr, stale))
    put_tree(b, addr, files)
    at = now()
    meta["text"] = put_text(b, addr, files)
    meta.update({"current": v["commit"], "sha256": v["sha256"], "files": v["files"], "updated": at, "unpublished": False,
                 "thumb": v.get("thumb")})
    for k in ("thumbs", "thumbs_dark", "thumbs_at"):
        if k in v:
            meta[k] = v[k]
        else:
            meta.pop(k, None)
    write_node(b, addr, meta)
    update_parents(b, addr, {"kind": "artefact", "title": meta.get("title", aid), "updated": at,
                             "current": v["commit"], "unpublished": False, "thumb": v.get("thumb"),
                             "thumbs": v.get("thumbs"), "thumbs_dark": v.get("thumbs_dark"),
                             "type": meta.get("artefact_kind"), "source": meta.get("source"),
                             "location": meta.get("location"), "unit": meta.get("unit"), "feature": meta.get("feature"),
                             "tags": meta.get("tags") or [], "made": v.get("made"), "created": meta.get("created"),
                             "text": meta.get("text")})
    repo.append_log({"id": aid, "action": "rollback", "target": tname, "address": addr, "commit": v["commit"],
                     "content_sha256": v["sha256"], "at": at, "tags": meta.get("tags") or [], "by": os.environ.get("SDLC_AGENT", "cli")})
    record_event(repo, b, addr, "rolled-back", v["commit"], at)
    return {"id": aid, "action": "rolled-back", "commit": v["commit"], "url": url_for(tcfg, addr)}


def unpublish(repo: Repo, aid: str, target: str | None = None) -> dict:
    _cfg, _art, tname, tcfg, _src, addr = resolve(repo, aid, target)
    b = backend(tcfg)
    meta = read_json(b, node_key(addr))
    if not meta or meta.get("unpublished"):
        raise Fail(f"{aid} is not published on this target")
    for name in meta.get("files", []):
        b.delete(key(addr, name))
    b.delete(text_key(addr))  # what it says goes too: an unpublished artefact isn't found by its content
    at = now()
    meta.update({"current": None, "files": [], "updated": at, "unpublished": True, "text": None})
    write_node(b, addr, meta)
    update_parents(b, addr, {"kind": "artefact", "title": meta.get("title", aid), "updated": at,
                             "current": None, "unpublished": True, "text": None})
    repo.append_log({"id": aid, "action": "unpublish", "target": tname, "address": addr, "at": at,
                     "by": os.environ.get("SDLC_AGENT", "cli")})
    record_event(repo, b, addr, "unpublished", meta["versions"][-1]["commit"] if meta.get("versions") else None, at)
    return {"id": aid, "action": "unpublished", "kept_versions": len(meta["versions"])}


def delete(repo: Repo, aid: str, target: str | None = None, dry_run: bool = False) -> dict:
    """Delete an artefact: take it off the site (as unpublish), mark its record deleted so the viewer shows it in
    its Deleted area (its versions kept, and its registry entry, for `restore`), and take it out of the registry.
    Its files in git are left as they are."""
    cfg, art, tname, tcfg, _src, addr = resolve(repo, aid, target)
    b = backend(tcfg)
    meta = read_json(b, node_key(addr))
    plan = {"id": aid, "address": addr, "registry": "entry removed", "site": "unpublished" if meta and not
            meta.get("unpublished") else ("already unpublished" if meta else "never published"),
            "files_in_git": f"left as they are ({art.get('source', f'artefacts/{aid}')}); `git rm` them if wanted"}
    if dry_run:
        return {**plan, "action": "would-delete"}
    at = now()
    if meta:
        for name in meta.get("files", []):
            b.delete(key(addr, name))
        b.delete(text_key(addr))
        meta.update({"current": None, "files": [], "updated": at, "unpublished": True, "text": None,
                     "deleted": at, "entry": art})
        write_node(b, addr, meta)
        update_parents(b, addr, {"kind": "artefact", "title": meta.get("title", aid), "updated": at, "current": None,
                                 "unpublished": True, "text": None, "deleted": at})
    if meta:
        record_event(repo, b, addr, "deleted", meta["versions"][-1]["commit"] if meta.get("versions") else None, at)
    del cfg["artefacts"][aid]
    save_yaml(repo.config_path, cfg)
    repo.append_log({"id": aid, "action": "delete", "target": tname, "address": addr, "at": at,
                     "by": os.environ.get("SDLC_AGENT", "cli")})
    return {**plan, "action": "deleted", "kept_versions": len((meta or {}).get("versions", [])),
            "next": "commit artefacts.yaml and the publish log; `restore <id>` brings it back"}


def restore(repo: Repo, ref: str, target: str | None = None) -> dict:
    """Bring back a deleted artefact: its registry entry, as it was, and its record off the Deleted list. It comes
    back unpublished: `publish <id>` puts it online again. `ref` is its id (as the log knows it) or its address."""
    cfg = repo.config()
    tname, tcfg = target_for(cfg, target)
    addr = ref if "/" in ref else next((e["address"] for e in reversed(repo.log())
                                         if e.get("id") == ref and e.get("action") == "delete"), None)
    if not addr:
        raise Fail(f"no deleted artefact {ref!r} in this repo's log — give its address (group/project/…/id)")
    b = backend(tcfg)
    meta = read_json(b, node_key(addr))
    if not meta or not meta.get("deleted"):
        raise Fail(f"{addr} is not deleted on {tname}")
    entry = meta.get("entry") or {"title": meta.get("title"), "source": meta.get("location"), "kind": meta.get("artefact_kind")}
    aid = addr.rsplit("/", 1)[-1] if "/" in ref else ref
    if aid in cfg["artefacts"]:
        raise Fail(f"{aid} is registered again already; give the deleted one another id by hand, or leave it")
    if not repo.committed(entry.get("source") or ""):
        moved = follow_renames(repo, entry.get("source") or "")
        if not moved or not repo.committed(moved):
            raise Fail(f"{aid}: its files ({entry.get('source')}) are no longer in git — restore them first "
                       f"(git checkout <commit> -- {entry.get('source')}), commit, then restore")
        entry["source"] = moved
    cfg["artefacts"][aid] = entry
    save_yaml(repo.config_path, cfg)
    at = now()
    meta.pop("entry", None)
    meta.update({"deleted": None, "updated": at})
    write_node(b, addr, meta)
    update_parents(b, addr, {"kind": "artefact", "title": meta.get("title", aid), "updated": at, "deleted": None})
    repo.append_log({"id": aid, "action": "restore", "target": tname, "address": addr, "at": at,
                     "by": os.environ.get("SDLC_AGENT", "cli")})
    record_event(repo, b, addr, "restored", meta["versions"][-1]["commit"] if meta.get("versions") else None, at)
    return {"id": aid, "action": "restored", "address": addr, "state": "unpublished",
            "next": "commit artefacts.yaml and the publish log; `publish <id>` puts it online again"}


def _feed_ident(e: dict) -> tuple:
    return (e.get("action"), e.get("address"), (e.get("commit") or "")[:12])


def feed_loss(have: list[dict], made: list[dict]) -> dict:
    """What replacing `have` with `made` would lose: the events the records can't make again (tag and description
    changes, rollbacks, earlier removals and republishes), counted by action."""
    left = Counter(_feed_ident(e) for e in made)
    lost: list[dict] = []
    for e in reversed(have):  # oldest first: the records make a version's first publish, so a later repeat is the loss
        if left[_feed_ident(e)]:
            left[_feed_ident(e)] -= 1
        else:
            lost.append(e)
    lost.reverse()
    return {"drops": len(lost), "dropped": dict(Counter(e.get("action") for e in lost)), "lost": lost}


def _local(e: dict) -> dict:
    """An event as shown: with its time also in this machine's zone (the feed stores UTC), so nobody misreads it."""
    try:
        t = dt.datetime.fromisoformat(e["at"].replace("Z", "+00:00")).astimezone()
        return {**e, "local": t.strftime("%Y-%m-%d %H:%M:%S %Z")}
    except (KeyError, ValueError):
        return e


def feed(repo: Repo, target: str | None = None, rebuild: bool = False, dry_run: bool = False, limit: int = 20,
         yes: bool = False, undo: bool = False) -> dict:
    """This project's feed: its newest events. With `rebuild`, made again from what its records hold, for a feed
    that's missing or wrong. A rebuild keeps the feed it replaces (feed.prev.json) and `undo` puts that back; one
    that would drop events the records don't keep refuses without `yes`, so dry-run it and ask first."""
    cfg = repo.config()
    tname, tcfg = target_for(cfg, target)
    parent = "/".join(p for p in (cfg.get("group"), cfg.get("project")) if p)
    b = backend(tcfg)
    k = key(parent, "_", "feed.json")
    prev = key(parent, "_", "feed.prev.json")
    mime = "application/json; charset=utf-8"
    have = read_json(b, k) or {"events": []}
    if undo:
        old = b.get(prev)
        if old is None:
            raise Fail("there's no earlier feed to put back: only a rebuild keeps one")
        if not dry_run:
            cur = b.get(k)
            b.put(k, old, mime)
            if cur is not None:
                b.put(prev, cur, mime)  # a swap, so the undo can itself be undone
        back = json.loads(old)["events"]
        return {"target": tname, "feed": k, "action": "would-undo" if dry_run else "undone", "events": len(back),
                "newest": [_local(e) for e in back[:limit]]}
    if rebuild:
        events = feed_history(b, parent, repo)
        loss = feed_loss(have["events"], events)
        out = {"target": tname, "feed": k, "events": len(events), "keeps": len(have["events"]) - loss["drops"],
               "drops": loss["drops"], "dropped": loss["dropped"], "newest": [_local(e) for e in events[:limit]]}
        if dry_run:
            return {**out, "action": "would-rebuild", "would_drop": [_local(e) for e in loss["lost"][:limit]]}
        if loss["drops"] and not yes:
            what = ", ".join(f"{n} {a}" for a, n in sorted(loss["dropped"].items()))
            raise Fail(f"a rebuild would drop {loss['drops']} event(s) the records can't make again ({what}). "
                       f"Run `feed --rebuild --dry-run` to see them; rebuild only on the user's yes, with --yes "
                       f"(the current feed is kept, and `feed --undo` puts it back)")
        old = b.get(k)
        if old is not None:
            b.put(prev, old, mime)
        b.put(k, (json.dumps({"v": 1, "events": events, "updated": now()}, indent=1, sort_keys=True) + "\n").encode(), mime)
        return {**out, "action": "rebuilt", "kept_previous": prev if old is not None else None}
    return {"target": tname, "feed": k, "events": len(have["events"]), "newest": [_local(e) for e in have["events"][:limit]]}


def url_for(tcfg: dict, addr: str, viewer: bool = False) -> str:
    base = (tcfg.get("base_url") or "").rstrip("/")
    suffix = key(addr, "_") + "/" if viewer else (addr + "/" if addr else "")
    if base:
        return f"{base}/{suffix}"
    if tcfg.get("backend") == "dir":
        return str(Path(os.path.expanduser(tcfg["path"])) / suffix)
    return suffix


# ----------------------------------------------------------------- repo housekeeping


def git_owner_and_name(root: Path) -> tuple[str | None, str]:
    remote = run("git", "-C", str(root), "remote", "get-url", "origin", check=False).stdout.strip()
    m = re.search(r"[:/]([^/:]+)/([^/]+?)(?:\.git)?$", remote)
    if m:
        return m.group(1).lower(), m.group(2).lower()
    return None, root.name.lower()


def slug(s: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9-]", "-", s.lower())).strip("-") or "project"


def init(repo: Repo, project: str | None, group: str | None, target: str | None) -> dict:
    owner, name = git_owner_and_name(repo.root)
    cfg = load_yaml(repo.config_path)
    if cfg.get("project") and project and project != cfg["project"]:
        raise Fail(f"this repo's project is already {cfg['project']!r} — changing it moves every published "
                   f"address; that's a relocate, not an init")
    cfg.setdefault("project", slug(project or name))
    cfg.setdefault("group", slug(group or owner or "default"))
    if target:
        cfg["target"] = target
    cfg.setdefault("artefacts", {})
    repo.dir.mkdir(exist_ok=True)
    save_yaml(repo.config_path, cfg)
    repo.log_path.touch()
    return {"project": cfg["project"], "group": cfg["group"], "config": str(repo.config_path)}


# ----------------------------------------------------------------- loose files (044)
# A file or folder that isn't in a git repo (a download, a scratch folder, ~/Developer itself) can still be
# published, without giving up "published from a commit": `publish-file` copies it into a scratch repo the pack keeps
# beside the user config (~/.config/sdlc/loose/), commits it there and publishes it the usual way, as the project
# `loose` of the owner's group. The same path again is a new version of the same artefact (origins.yaml remembers
# which path each id came from). The scratch repo has no remote: it is this machine's record of what was published.
LOOSE_PROJECT = "loose"
LOOSE_SKIP = {".git", "node_modules", ".DS_Store", "__pycache__", ".venv"}


def loose_root() -> Path:
    return user_config_path().parent / "loose"


def _loose_git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    """git in the scratch repo, with an identity when the machine has none (it has no remote; only the log reads it)."""
    ident = [] if run("git", "config", "user.email", check=False).stdout.strip() else \
        ["-c", "user.name=sdlc artefacts", "-c", "user.email=sdlc-artefacts@localhost"]
    return run("git", *ident, "-C", str(root), *args, check=check)


def loose_repo(group: str | None, target: str | None) -> Repo:
    root = loose_root()
    root.mkdir(parents=True, exist_ok=True)
    if not (root / ".git").exists():
        _loose_git(root, "init", "-q", "-b", "main")
        (root / "README.md").write_text("Loose files published with `artefacts.py publish-file`: each a copy, committed "
                                        "here so it is published from a commit. Managed by the script; no remote.\n",
                                        encoding="utf-8")
    repo = Repo(root)
    if not repo.config_path.exists():
        if not group:  # the group of the repo we're standing in, else the target's name
            try:
                group = load_yaml(Repo(ledger_root(Path.cwd())).config_path).get("group")
            except (Fail, OSError):
                group = None
            group = group or target or load_yaml(user_config_path()).get("default") or "default"
        init(repo, LOOSE_PROJECT, group, target)
    return repo


def _loose_kind(src: Path) -> tuple[str, str]:
    """(kind, the name it gets in its folder) for a file; a folder's kind from what it holds."""
    if src.is_dir():
        names = [p.name.lower() for p in src.rglob("*") if p.is_file()]
        if any(n.endswith((".html", ".htm")) for n in names):
            return "html", ""
        if "index.md" in names or any(n.endswith(".md") for n in names):
            return "md", ""
        raise Fail(f"{src} holds no page (.html) or Markdown (.md) to publish")
    ext = src.suffix.lower()
    if ext in (".html", ".htm"):
        return "html", "index.html"
    if ext in (".md", ".markdown"):
        return "md", "index.md"
    if ext == ".pdf":
        return "pdf", src.name
    raise Fail(f"{src.name}: publish-file takes a page (.html), Markdown (.md), a PDF, or a folder of them")


def publish_file(path: str, aid: str | None = None, title: str | None = None, tags: list[str] | None = None,
                 description: str | None = None, target: str | None = None, group: str | None = None,
                 dry_run: bool = False, by: str = "") -> dict:
    src = Path(path).expanduser().resolve()
    if not src.exists():
        raise Fail(f"{path} doesn't exist")
    kind, name = _loose_kind(src)
    repo = loose_repo(group, target)
    root = repo.root
    cfg = repo.config()
    arts = cfg["artefacts"]
    origins_path = root / "origins.yaml"
    origins = load_yaml(origins_path)
    if aid:
        if not ID.match(aid):
            raise Fail(f"id {aid!r} must be kebab-case (a-z, 0-9, hyphens)")
    else:  # the id it had (the same path), else one from its name that isn't taken
        aid = next((k for k, v in origins.items() if v == str(src) and k in arts), None)
        if not aid:
            base = slug(src.stem if src.is_file() else src.name)
            aid, n = base, 2
            while aid in arts or (root / "artefacts" / aid).exists():
                aid, n = f"{base}-{n}", n + 1
    dest = root / "artefacts" / aid
    if dest.exists():
        shutil.rmtree(dest)
    if src.is_dir():
        shutil.copytree(src, dest, ignore=lambda _d, names: [n for n in names if n in LOOSE_SKIP], symlinks=False)
    else:
        dest.mkdir(parents=True)
        shutil.copy2(src, dest / name)
    entry = arts.get(aid) or {"created": now()}
    if not title and not entry.get("title"):
        page = dest / (name or "index.html")
        if kind == "html" and page.is_file():
            title = page_title(page.read_bytes(), "")
        elif kind == "md" and (dest / (name or "index.md")).is_file():
            m = re.search(r"^#\s+(.+)$", (dest / (name or "index.md")).read_text(encoding="utf-8", errors="replace"), re.M)
            title = m.group(1).strip() if m else ""
    entry.update({"title": title or entry.get("title") or src.stem.replace("-", " ").replace("_", " ").capitalize(),
                  "source": f"artefacts/{aid}" + (f"/{name}" if kind == "pdf" else ""), "kind": kind})
    if tags:
        entry["tags"] = sorted({*(entry.get("tags") or []), *(t.lower() for t in tags)})
    if description is not None:
        entry["description"] = " ".join(description.split())
    arts[aid] = entry
    origins[aid] = str(src)
    save_yaml(repo.config_path, cfg)
    save_yaml(origins_path, origins)
    _loose_git(root, "add", "-A")
    if _loose_git(root, "diff", "--cached", "--quiet", check=False).returncode != 0:
        _loose_git(root, "commit", "-q", "-m", f"publish-file {aid}: {src}")
    res = publish(Repo(root), aid, target, dry_run, by)
    if not dry_run:
        _loose_git(root, "add", "-A")
        if _loose_git(root, "diff", "--cached", "--quiet", check=False).returncode != 0:
            _loose_git(root, "commit", "-q", "-m", f"publish log: {aid}")
    return {**res, "loose": True, "origin": str(src), "loose_repo": str(root)}


def check_loose(path: str, target: str | None, runtime: bool) -> dict:
    """`check PATH` outside a git repo: the page or folder is copied into a throwaway repo, committed and checked
    there (check reads committed files). Nothing is kept."""
    src = Path(path).expanduser().resolve()
    if not src.exists():
        raise Fail(f"{path} doesn't exist")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        _loose_git(root, "init", "-q", "-b", "main")
        rel = src.name
        if src.is_dir():
            shutil.copytree(src, root / rel, ignore=lambda _d, names: [n for n in names if n in LOOSE_SKIP])
        else:
            shutil.copy2(src, root / rel)
        _loose_git(root, "add", "-A")
        _loose_git(root, "commit", "-q", "-m", "check")
        out = check(Repo(root), rel, target, runtime)
    return {**out, "checked_from": str(src)}


STARTERS = {
    "md": ("index.md", "# {title}\n\nWrite here. Commit, then `/sdlc:artefacts publish {id}`.\n"),
    "html": ("index.html", "<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
                           "<title>{title}</title></head>\n<body><h1>{title}</h1></body></html>\n"),
}


# ----------------------------------------------------------------- created
#
# Each artefact keeps when it was created (`created:` in artefacts.yaml): the author date of the commit that
# first added its files (following renames and archive moves), set when it is registered and filled in on its
# next publish if missing. It can be set by hand (`created <id> <date>`) for work older than its repo. The
# records carry it beside `made` (when the current version was made), and the viewer's timeline places by it.


def parse_when(text: str) -> str:
    """A date or date-time (ISO 8601) as stored: a date stays a date; a time without a zone is taken as UTC."""
    t = str(text).strip()
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", t):
            return dt.date.fromisoformat(t).isoformat()
        d = dt.datetime.fromisoformat(t.replace("Z", "+00:00"))
    except ValueError:
        raise Fail(f"{text!r} isn't a date: use 2026-11-03 or 2026-11-03T14:00:00+00:00") from None
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def first_commit_date(root: Path, rel: str) -> str | None:
    """When a committed path first appeared: the earliest commit that added it (a file, followed through renames)
    or anything in it (a folder)."""
    if (root / rel).is_dir():
        # each file followed through renames, so a folder moved since (an archived feature) keeps the date
        # its pages were first added, not the move's; its pages when it has any, else every file
        files = run("git", "-C", str(root), "ls-files", "-z", "--", rel, check=False).stdout.split("\0")
        files = [f for f in files if f]
        pages = [f for f in files if f.lower().endswith((*HTML, ".md", ".pdf"))]
        dates = [d for f in (pages or files)[:200] if (d := first_commit_date(root, f))]
        if dates:
            return min(dates, key=lambda d: dt.datetime.fromisoformat(d.replace("Z", "+00:00")))
        out = run("git", "-C", str(root), "log", "--format=%aI", "--", rel, check=False).stdout.split()
    else:
        out = run("git", "-C", str(root), "log", "--follow", "--diff-filter=A", "--format=%aI", "--", rel,
                  check=False).stdout.split()
    return out[-1] if out else None


def created_of(repo: Repo, art: dict, location: str) -> str | None:
    """The artefact's creation date: as stored, else from git."""
    if art.get("created"):
        return parse_when(art["created"])
    return first_commit_date(repo.root, location)


def created(repo: Repo, aid: str, when: str | None = None, auto: bool = False) -> dict:
    """Show, set (a date) or recompute from git (--auto) when an artefact was created."""
    cfg = repo.config()
    if aid not in cfg["artefacts"]:
        repo.artefact(aid)  # the "no artefact" error
    art = cfg["artefacts"][aid]
    if not when and not auto:
        loc = locate(repo, aid, art)
        return {"id": aid, "created": created_of(repo, art, loc), "stored": bool(art.get("created")),
                "from_git": first_commit_date(repo.root, loc)}
    if auto:
        art.pop("created", None)
        value = first_commit_date(repo.root, locate(repo, aid, art))
        if not value:
            raise Fail(f"{aid} has no commits yet: commit it, or give a date")
    else:
        value = parse_when(when)
    art["created"] = value
    save_yaml(repo.config_path, cfg)
    return {"id": aid, "created": value, "next": "commit artefacts.yaml, then publish --changed to show it"}


def feature_dir(root: Path, feature: str) -> Path | None:
    hits = sorted((root / "changes").glob(f"{feature}-*")) if (root / "changes").is_dir() else []
    return hits[0] if hits else None


def templates() -> list[str]:
    """The page templates `new --template` offers: each a folder in artefacts_templates/."""
    return sorted(p.name for p in TEMPLATES_SRC.iterdir() if p.is_dir()) if TEMPLATES_SRC.is_dir() else []


def house(repo: Repo) -> tuple[dict[str, Path], list[str]]:
    """The project's house style (artefacts/house.css and house.js), written from the pack's default the
    first time a template needs it, so the project owns its look from then on."""
    made = []
    for name in HOUSE_FILES:
        mine = repo.dir / name
        if not mine.is_file():
            shutil.copyfile(TEMPLATES_SRC / name, mine)
            made.append(str(mine.relative_to(repo.root)))
    return {name: repo.dir / name for name in HOUSE_FILES}, made


def from_template(repo: Repo, name: str, folder: Path, values: dict[str, str]) -> list[str]:
    """Copy a template into a new artefact's folder, with the house style copied in beside it (a
    snapshot, so the page keeps its look); {{title}}, {{project}}, {{date}} and {{id}} filled in."""
    import html
    src = TEMPLATES_SRC / name
    if not src.is_dir():
        raise Fail(f"no template {name!r}: there are {', '.join(templates())}")
    files, made = house(repo)
    for f in sorted(src.rglob("*")):
        if f.is_file():
            dest = folder / f.relative_to(src)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if f.suffix in (".html", ".md", ".css", ".js", ".svg"):
                text = f.read_text(encoding="utf-8")
                for k, v in values.items():
                    text = text.replace("{{" + k + "}}", html.escape(v) if f.suffix in (".html", ".svg") else v)
                dest.write_text(text, encoding="utf-8")
            else:
                shutil.copyfile(f, dest)
    for name_, path in files.items():
        shutil.copyfile(path, folder / name_)
    return made


def restyle(repo: Repo, aid: str) -> dict:
    """Take the project's current house style into an artefact made from a template."""
    cfg = repo.config()
    art = cfg["artefacts"].get(aid)
    if not art:
        raise Fail(f"no artefact {aid!r}")
    folder = repo.root / art.get("source", f"artefacts/{aid}")
    if not folder.is_dir() or not any((folder / n).is_file() for n in HOUSE_FILES):
        raise Fail(f"{aid} has no house.css or house.js: it wasn't made from a template")
    files, made = house(repo)
    changed = []
    for name, path in files.items():
        dest = folder / name
        if dest.is_file() and dest.read_bytes() != path.read_bytes():
            shutil.copyfile(path, dest)
            changed.append(str(dest.relative_to(repo.root)))
    return {"id": aid, "changed": changed, **({"house_made": made} if made else {}),
            "next": "look at it, commit, then publish" if changed else "already in the current house style"}


def new(repo: Repo, aid: str, feature: str | None, kind: str, title: str | None,
        template: str | None = None) -> dict:
    cfg = repo.config()
    if feature:
        feature = str(feature).zfill(3)
        if not aid.startswith(f"{feature}-"):
            aid = f"{feature}-{aid}"
    if not ID.match(aid):
        raise Fail(f"id {aid!r} must be kebab-case (a-z, 0-9, hyphens)")
    if aid in cfg["artefacts"]:
        raise Fail(f"{aid} already exists")
    folder = repo.dir / aid
    if folder.exists():
        raise Fail(f"{folder} already exists")
    folder.mkdir(parents=True)
    entry = {"title": title or aid.replace("-", " ").capitalize(), "source": f"artefacts/{aid}", "kind": kind,
             "created": now()}
    made = []
    if template:
        entry["kind"] = "html"
        entry["template"] = template
        try:
            made = from_template(repo, template, folder, {"title": entry["title"], "id": aid,
                                                          "project": str(cfg.get("project") or ""),
                                                          "date": dt.date.today().isoformat()})
        except Fail:
            shutil.rmtree(folder)
            raise
    elif kind in STARTERS:
        name, text = STARTERS[kind]
        (folder / name).write_text(text.format(title=entry["title"], id=aid), encoding="utf-8")
    if feature:
        entry["feature"] = feature
    cfg["artefacts"][aid] = entry
    save_yaml(repo.config_path, cfg)
    linked = link(repo).get(aid)
    return {"id": aid, "folder": str(folder), "link": linked,
            **({"template": template, "files": sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*")
                                                      if p.is_file())} if template else {}),
            **({"house_made": made, "house_note": "the project's house style: edit its tokens to the project's look"}
               if made else {})}


def link(repo: Repo) -> dict:
    """Each feature's view of its artefacts: changes/NNN-*/artefacts/<name> -> ../../../artefacts/<id>."""
    made = {}
    for aid, art in repo.config()["artefacts"].items():
        feature = art.get("feature")
        if "path" in art:
            continue  # adopted: it already lives in its feature folder
        fdir = feature_dir(repo.root, str(feature)) if feature else None
        if not fdir:
            continue
        name = aid[len(f"{feature}-"):] if aid.startswith(f"{feature}-") else aid
        dest = fdir / "artefacts" / name
        source = repo.root / art.get("source", f"artefacts/{aid}")
        rel = os.path.relpath(source, dest.parent)
        dest.parent.mkdir(exist_ok=True)
        if dest.is_symlink() and os.readlink(dest) == rel:
            made[aid] = str(dest)
            continue
        if dest.is_symlink():
            dest.unlink()
        if dest.exists():
            continue  # a real file or folder there is someone's; leave it
        dest.symlink_to(rel)
        made[aid] = str(dest)
    return made


def status(repo: Repo, tag_filter: list[str] | None = None) -> list[dict]:
    cfg = repo.config()
    try:
        tcfg = target_for(cfg, None)[1]
    except Fail:
        tcfg = None
    last: dict[str, dict] = {}
    for e in repo.log():
        last[e["id"]] = e
    rows = []
    for aid, art in cfg["artefacts"].items():
        if not has_tags(art, tag_filter):
            continue
        row = {"id": aid, "title": art.get("title", aid), "feature": art.get("feature"),
               **({"tags": tags_of(art)} if art.get("tags") else {})}
        try:
            src = repo.root / locate(repo, aid, art)
            files, commit, *_ = version_files(repo, aid, art, src, cfg, tcfg)
            digest = tree_hash(files)
            row["state"] = "committed"
            if src.relative_to(repo.root).as_posix() != art.get("source", f"artefacts/{aid}"):
                row["moved_to"] = src.relative_to(repo.root).as_posix()
        except Fail as exc:
            row["state"], commit, digest = "uncommitted", None, None
            row["problem"] = str(exc).splitlines()[0]
        e = last.get(aid)
        if not e or e.get("action") in ("unpublish", "restore"):
            row["published"] = "never" if not e else "unpublished"
        elif digest and e.get("content_sha256") == digest:
            row["published"] = f"current ({e['commit']})"
        else:
            row["published"] = f"behind (published {e.get('commit')}, source {commit or 'uncommitted'})"
        rows.append(row)
    return rows


# ----------------------------------------------------------------- setup (onboarding)


def _target_cfg(name: str | None) -> tuple[str, dict, dict]:
    ucfg = load_yaml(user_config_path())
    name = name or ucfg.get("default")
    targets = ucfg.get("targets") or {}
    if not name or name not in targets:
        raise Fail("no target yet — start with `artefacts.py setup target --name … --backend cloudflare-r2 "
                   "--bucket … --host …`")
    return name, targets[name], ucfg


def _mark(ucfg: dict, name: str, step: str, ok: bool) -> None:
    ver = ucfg["targets"][name].setdefault("verified", {})
    if ok:
        ver[step] = now()
    else:
        ver.pop(step, None)
    save_yaml(user_config_path(), ucfg)


def setup_target(name: str, backend_kind: str, bucket: str | None, host: str | None, path: str | None,
                 layout: str | None, make_default: bool) -> dict:
    ucfg = load_yaml(user_config_path())
    targets = ucfg.setdefault("targets", {})
    t = targets.setdefault(name, {})
    t["backend"] = backend_kind
    if backend_kind == "cloudflare-r2":
        if not (bucket and host):
            raise Fail("cloudflare-r2 needs --bucket and --host")
        t.update({"bucket": bucket, "host": host, "base_url": f"https://{host}"})
    elif backend_kind == "dir":
        if not path:
            raise Fail("dir needs --path")
        t["path"] = path
        if host:  # where the folder is served for viewing, e.g. localhost:8799 (see the serve command)
            t["base_url"] = host if host.startswith("http") else f"http://{host}"
    t.setdefault("layout", layout or DEFAULT_LAYOUT)
    if layout:
        t["layout"] = layout
    t.setdefault("keep_versions", 0)
    t.setdefault("lock", "indefinite" if backend_kind == "cloudflare-r2" else "none")
    if make_default or not ucfg.get("default"):
        ucfg["default"] = name
    save_yaml(user_config_path(), ucfg)
    return {"target": name, "config": str(user_config_path()), **t}


def wrangler_ok() -> tuple[bool, str]:
    if not shutil.which("wrangler"):
        return False, "wrangler is not on PATH (brew install cloudflare-wrangler, or npm i -g wrangler)"
    proc = run("wrangler", "whoami", check=False)
    text = proc.stdout + proc.stderr
    if proc.returncode != 0 or "not logged in" in text.lower() or "not authenticated" in text.lower():
        return False, "wrangler is not logged in — run `wrangler login` in a terminal (`! wrangler login` in Claude Code)"
    return True, "wrangler logged in"


def r2_buckets() -> list[str]:
    out = run("wrangler", "r2", "bucket", "list").stdout
    return re.findall(r"^name:\s+(\S+)", out, re.M)


def r2_domains(bucket: str) -> list[str]:
    out = run("wrangler", "r2", "bucket", "domain", "list", bucket, check=False).stdout
    return re.findall(r"^domain:\s+(\S+)", out, re.M)


def r2_locks(bucket: str) -> str:
    return run("wrangler", "r2", "bucket", "lock", "list", bucket, check=False).stdout


def wrangler_token() -> str | None:
    for p in (Path.home() / "Library/Preferences/.wrangler/config/default.toml",
              Path.home() / ".config/.wrangler/config/default.toml"):
        if p.is_file():
            m = re.search(r'^oauth_token\s*=\s*"([^"]+)"', p.read_text(encoding="utf-8"), re.M)
            if m:
                return m.group(1)
    return os.environ.get("CLOUDFLARE_API_TOKEN")


def zone_id(host: str) -> str:
    """The Cloudflare zone holding `host`, asked of the Cloudflare API with the user's own wrangler login."""
    run("wrangler", "whoami", check=False)  # refreshes an expired OAuth token
    token = wrangler_token()
    if not token:
        raise Fail("no Cloudflare token found — run `wrangler login`, or pass --zone-id")
    labels = host.split(".")
    for i in range(len(labels) - 1):
        name = ".".join(labels[i:])
        req = urllib.request.Request(f"https://api.cloudflare.com/client/v4/zones?name={name}",
                                     headers={"Authorization": f"Bearer {token}"})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                result = json.load(resp).get("result") or []
        except urllib.error.URLError as exc:
            raise Fail(f"Cloudflare API: {exc} — pass --zone-id instead") from None
        if result:
            return result[0]["id"]
    raise Fail(f"no Cloudflare zone found for {host} on this account — pass --zone-id")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


# A browser-like agent: Cloudflare's Browser Integrity Check answers Python's default agent with a 403
# (error 1010), which must never be mistaken for Access.
UA = "Mozilla/5.0 (Macintosh) sdlc-artefacts-check/1"


def http_probe(url: str) -> tuple[int, dict, bytes]:
    """GET without following redirects: (status, headers, first bytes of the body)."""
    opener = urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(url, method="GET", headers={"User-Agent": UA, "Cache-Control": "no-cache"})
    try:
        with opener.open(req, timeout=20) as resp:
            return resp.status, dict(resp.headers), resp.read(4096)
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read(4096)


def behind_access(status: int, headers: dict, body: bytes) -> bool:
    """Only Cloudflare Access's own answers count: a redirect to its sign-in, or its own refusal."""
    h = {k.lower(): v for k, v in headers.items()}
    if status == 401 and h.get("x-sdlc-auth") == "required":
        return True  # the artefacts Worker's sign-in
    if status in (301, 302, 303, 307, 308) and "cloudflareaccess.com" in h.get("location", ""):
        return True
    return status in (401, 403) and (any(k.startswith("cf-access") for k in h)
                                     or b"cloudflareaccess.com" in body or b"Cloudflare Access" in body)


def access_check(base_url: str) -> tuple[bool, str]:
    try:
        status, headers, body = http_probe(base_url.rstrip("/") + "/_/")
    except urllib.error.URLError as exc:
        return False, f"{base_url} did not answer ({exc.reason}) — is the domain attached and its DNS live?"
    if behind_access(status, headers, body):
        return True, f"{base_url} refuses requests without a signed link"
    if b"error code: 1010" in body:
        return False, (f"{base_url} refused the check as a bot (Cloudflare error 1010) — that is not Access; "
                       f"assume it is OPEN")
    return False, f"{base_url} answered {status} without asking for a sign-in: it is OPEN to anyone"


# ----------------------------------------------------------------- sign-in (signed links)
#
# The Worker serves nothing without a link signed with the target's key. The key lives in two places
# only: the Worker's secret SIGNING_KEY, and the owner's keychain (macOS) or a 0600 key file elsewhere.
# It is never written to artefacts.yaml, the user config, or the conversation.


def _key_file(name: str) -> Path:
    return user_config_path().parent / "keys" / f"artefacts-{name}.key"


def load_key(name: str) -> str | None:
    if sys.platform == "darwin" and not os.environ.get("SDLC_ARTEFACTS_CONFIG"):
        proc = run("security", "find-generic-password", "-s", "sdlc-artefacts", "-a", name, "-w", check=False)
        return (proc.stdout.strip() or None) if proc.returncode == 0 else None
    f = _key_file(name)
    return f.read_text().strip() if f.is_file() else None


def store_key(name: str, value: str) -> str:
    if sys.platform == "darwin" and not os.environ.get("SDLC_ARTEFACTS_CONFIG"):
        # through stdin (security -i), so the key never appears in a process listing
        proc = subprocess.run(["security", "-i"], input=f'add-generic-password -U -s sdlc-artefacts -a "{name}" '
                              f'-l "sdlc artefacts signing key ({name})" -w "{value}"\n', text=True,
                              capture_output=True)
        if proc.returncode == 0 and load_key(name) == value:
            return "your login keychain (sdlc-artefacts)"
    f = _key_file(name)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.touch(mode=0o600)
    f.chmod(0o600)
    f.write_text(value + "\n")
    return str(f)


def _b64u(data: bytes) -> str:
    import base64
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def mint(key: str, scope: str, ttl_seconds: int) -> str:
    import hmac
    payload = f"v1|{scope}|{int(dt.datetime.now(dt.timezone.utc).timestamp()) + ttl_seconds}".encode()
    return _b64u(payload) + "." + _b64u(hmac.new(key.encode(), payload, hashlib.sha256).digest())


def parse_ttl(text: str) -> int:
    m = re.fullmatch(r"(\d+)([hdw])", text.strip())
    if not m:
        raise Fail(f"--ttl {text!r}: use e.g. 12h, 7d, 4w")
    return int(m.group(1)) * {"h": 3600, "d": 86400, "w": 604800}[m.group(2)]


def signed_link(tname: str, tcfg: dict, scope: str, ttl: str, nxt: str | None = None) -> dict:
    if tcfg.get("backend") != "cloudflare-r2":
        raise Fail("signed links are for a cloudflare-r2 target; a dir target needs none")
    key = load_key(tname)
    if not key:
        raise Fail(f"no signing key for {tname} on this machine — run `setup access` (it makes one)")
    seconds = parse_ttl(ttl)
    expires = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=seconds)).strftime("%Y-%m-%d %H:%M UTC")
    base = tcfg["base_url"].rstrip("/")
    # the owner's own sign-in link (scope ""): links for anyone else are shares (022), recorded and revocable
    q = urllib.parse.urlencode({"t": mint(key, scope, seconds), **({"next": nxt} if nxt else {})})
    return {"url": f"{base}/_auth?{q}", "scope": scope or "(everything)", "expires": expires}


def signin(target: str | None, ttl: str, show: bool) -> dict:
    name, t, _ = _target_cfg(target)
    if t.get("sso"):  # Cloudflare Access: the site itself asks you to sign in; there's no link to make
        if sys.platform == "darwin" and not show:
            subprocess.run(["open", t["base_url"]], check=False)
            return {"opened": t["base_url"], "sign_in": "Cloudflare Access (an emailed one-time code)"}
        return {"url": t["base_url"], "sign_in": "Cloudflare Access: open it and sign in"}
    link = signed_link(name, t, "", ttl, "/")
    if sys.platform == "darwin" and not show:
        subprocess.run(["open", link["url"]], check=False)
        return {"opened": "a sign-in link in your browser", "expires": link["expires"]}
    return link


# ----------------------------------------------------------------- shares (022)
# A share is a record in the target's _shares/shares.json, which the Worker reads on every shared request
# (artefacts_worker/shares.js): one artefact, or a folder (a node, optionally narrowed to a repo location), less
# what's hidden; who it's for; whether it shows earlier versions; when it ends. Links are /_share/<id>/<root>/?t=…
# with a v2 token (the share's id and generation, signed with the target's key). A revoke, a hide or a new link
# takes effect on the recipient's next request. `visible_set` here mirrors the Worker's, for dry runs and listings.

SHARES_KEY = "_shares/shares.json"
SHARE_TTL_MAX = 90 * 86400


def _share_target(repo: Repo, target: str | None):
    cfg = repo.config()
    tname, tcfg = target_for(cfg, target)
    if tcfg.get("backend") != "cloudflare-r2" and tcfg.get("serve") != "worker":
        raise Fail(f"{tname} is a {tcfg.get('backend')} target, which nothing makes private: shares need the Worker "
                   f"(a cloudflare-r2 target; for a local test, a dir target with `serve: worker`, run by "
                   f"`make dev-share`)")
    if not tcfg.get("base_url"):
        raise Fail(f"{tname} has no base_url to make links with")
    k = load_key(tname)
    if not k:
        raise Fail(f"no signing key for {tname} on this machine — run `setup access` (it makes one)")
    return cfg, tname, tcfg, backend(tcfg), k


def read_registry(b) -> dict:
    reg = read_json(b, SHARES_KEY)
    return reg if isinstance(reg, dict) and isinstance(reg.get("shares"), dict) else {"v": 1, "rev": 0, "shares": {}}


def write_registry(b, reg: dict, expect_rev: int) -> dict:
    """Write the registry if nobody changed it since it was read (the panel may write it too), and read it back."""
    if read_registry(b).get("rev", 0) != expect_rev:
        raise Fail("the shares changed meanwhile (the panel?): run the command again")
    reg = {**reg, "v": 1, "rev": expect_rev + 1, "updated": now()}
    b.put(SHARES_KEY, (json.dumps(reg, indent=1, sort_keys=True) + "\n").encode(), "application/json; charset=utf-8")
    if read_registry(b).get("rev") != reg["rev"]:
        raise Fail("the shares registry didn't read back as written: run `shares` to see where it stands")
    return reg


def mint_v2(key_: str, sid: str, gen: int, exp: int) -> str:
    import hmac
    payload = f"v2|{sid}|{gen}|{exp}".encode()
    return _b64u(payload) + "." + _b64u(hmac.new(key_.encode(), payload, hashlib.sha256).digest())


def share_root(rec: dict) -> str:
    sc = rec["scope"]
    if sc["type"] == "artefact":
        return sc["address"] + "/"
    if sc["type"] == "collection":
        return "_/"
    return key(sc.get("node") or "", "_") + "/"


# ---- Slide shows (026, 027): kept by the viewer in the owner's store on the target, read here (never written)

COLLECTIONS_KEY = "_owner/collections.json"


def read_collections(b) -> dict:
    """The owner's slide shows on the target: id → record (tombstones included). Fail when the store is damaged."""
    raw = b.get(COLLECTIONS_KEY)
    if raw is None:
        return {}
    try:
        doc = json.loads(raw)
    except ValueError:
        doc = None
    if not isinstance(doc, dict) or not isinstance(doc.get("collections"), dict):
        raise Fail(f"{COLLECTIONS_KEY} on the target is damaged: fix it by hand")
    return doc["collections"]


def _live_show(colls: dict, cid: str) -> dict | None:
    r = colls.get(cid)
    return r if isinstance(r, dict) and not r.get("deleted") and r.get("kind") == "slides" else None


def _find_show(colls: dict, ref: str) -> tuple[str, dict]:
    """A slide show by its id (c_…) or its exact title."""
    if _live_show(colls, ref):
        return ref, colls[ref]
    hits = [(i, r) for i, r in colls.items() if _live_show(colls, i) and r.get("title") == ref]
    if len(hits) == 1:
        return hits[0]
    known = ", ".join(f"{i} “{r.get('title')}”" for i, r in colls.items() if _live_show(colls, i)) or "none"
    if hits:
        raise Fail(f"{len(hits)} slide shows are called {ref!r}: use the id ({', '.join(i for i, _ in hits)})")
    raise Fail(f"no slide show {ref!r} on the target (known: {known}); a show made in the viewer is saved to the site "
               "once the viewer is signed in as the owner")


def _show_source(rec: dict, colls: dict | None) -> dict | None:
    """What a slide-show share shows: its snapshot copy, or the live show (None when it was deleted)."""
    return rec.get("collection") or _live_show(colls or {}, rec["scope"].get("id", ""))


def people_ready(tcfg: dict) -> bool:
    """People shares need their own Access application (/_for), made by `setup people`; a local Worker target
    (`serve: worker`, as `make dev-share` makes) may turn them on with `people: true` and a stand-in sign-in."""
    return bool(((tcfg.get("sso") or {}).get("share_aud")) or (tcfg.get("serve") == "worker" and tcfg.get("people")))


EMAIL_RE = re.compile(r"^[^\s@<>\"]+@[^\s@<>\"]+\.[^\s@<>\"]+$")


def _emails(items: list[str] | None) -> list[str]:
    out = []
    for e in items or []:
        for one in re.split(r"[,\s]+", e.strip()):
            if not one:
                continue
            if not EMAIL_RE.match(one):
                raise Fail(f"{one!r} isn't an email address")
            if one.lower() not in out:
                out.append(one.lower())
    return out


def _end(ttl: str, people: bool) -> str | None:
    if str(ttl).strip() == "never":
        if people:
            return None
        raise Fail("a link share lasts at most 90 days (90d); a people share (--to) may last until you revoke it")
    try:
        return _expires(ttl)
    except Fail:
        if people:
            raise Fail(f"--ttl {ttl}: at most 90 days, or never (a people share may last until you revoke it)") from None
        raise


def share_link(tcfg: dict, rec: dict, key_: str) -> str:
    # a slide show's link opens the Slides view on it (027)
    view = {"view": "slides", "show": rec["scope"]["id"]} if rec["scope"]["type"] == "collection" else {}
    if rec.get("kind") == "people":  # no token: Access asks who they are, and the record says what they may see
        q = urllib.parse.urlencode(view)
        return f"{tcfg['base_url'].rstrip('/')}/_for/{share_root(rec)}" + (f"?{q}" if q else "")
    # the token runs for the longest a share may; the record says when the share itself ends (and can move it)
    exp = int(time.time()) + SHARE_TTL_MAX
    q = urllib.parse.urlencode({**view, "t": mint_v2(key_, rec["id"], int(rec.get("gen", 1)), exp)})
    return f"{tcfg['base_url'].rstrip('/')}/_share/{rec['id']}/{share_root(rec)}?{q}"


def _in_folder(loc: str | None, folder: str | None) -> bool:
    return not folder or loc == folder or (loc or "").startswith(folder.rstrip("/") + "/")


def _hidden(rec: dict, addr: str, loc: str | None) -> bool:
    return any(_in_folder(loc, h[9:]) if h.startswith("location:") else h == addr for h in rec.get("hide") or [])


def visible_set(b, rec: dict, ignore_hide: bool = False, colls: dict | None = None) -> dict[str, dict]:
    """The artefacts a share shows: address → its entry in its node's index (mirrors the Worker's visibleSet); for a
    slide show, its published slides in the show's order."""
    sc, out = rec.get("scope") or {}, {}

    def ok(c):
        return c and c.get("kind") != "node" and not c.get("deleted") and not c.get("unpublished")
    if sc.get("type") == "artefact":
        parent, _, name = sc["address"].rpartition("/")
        c = ((read_json(b, node_key(parent)) or {}).get("children") or {}).get(name)
        if ok(c):
            out[sc["address"]] = c
    elif sc.get("type") == "path":
        queue, seen = [sc.get("node") or ""], 0
        while queue and seen < 400:
            n = queue.pop(0)
            seen += 1
            for name, c in ((read_json(b, node_key(n)) or {}).get("children") or {}).items():
                a = key(n, name)
                if c.get("kind") == "node":
                    queue.append(a)
                elif ok(c) and _in_folder(c.get("location"), sc.get("location")) \
                        and (ignore_hide or not _hidden(rec, a, c.get("location"))) \
                        and (not isinstance(sc.get("only"), list) or a in sc["only"]):
                    out[a] = c
    elif sc.get("type") == "collection":
        if colls is None and not rec.get("collection"):
            colls = read_collections(b)
        src, idx = _show_source(rec, colls), {}
        for it in (src or {}).get("items") or []:
            a = it.get("a") if isinstance(it, dict) else None
            if not isinstance(a, str) or "/" not in a or a in out:
                continue
            parent, _, name = a.rpartition("/")
            if parent not in idx:
                idx[parent] = (read_json(b, node_key(parent)) or {}).get("children") or {}
            if ok(idx[parent].get(name)):
                out[a] = idx[parent][name]
    return out


def _pins(rec: dict, colls: dict | None) -> dict[str, str]:
    """A slide-show share's pinned slides: address → commit."""
    if (rec.get("scope") or {}).get("type") != "collection":
        return {}
    return {it["a"]: it["v"] for it in (_show_source(rec, colls) or {}).get("items") or []
            if isinstance(it, dict) and it.get("a") and it.get("v")}


def _status(rec: dict) -> str:
    if rec.get("revoked"):
        return "revoked"
    if rec.get("expires") and rec["expires"] <= now():
        return "expired"
    return "active"


def _expires(ttl: str) -> str:
    seconds = parse_ttl(ttl)
    if seconds > SHARE_TTL_MAX:
        raise Fail(f"--ttl {ttl}: a share lasts at most 90 days (90d); extend it later with `shares extend`")
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=seconds)).replace(microsecond=0) \
        .isoformat().replace("+00:00", "Z")


def _shown(rec: dict, vis: dict | None = None, colls: dict | None = None) -> dict:
    sc, gone = rec["scope"], False
    if sc["type"] == "collection":
        src = _show_source(rec, colls)
        gone = src is None
        what = f"slides “{(src or {}).get('title') or rec.get('label') or sc.get('id')}”" + \
            (" · snapshot" if rec.get("collection") else " · show deleted" if gone else "")
    else:
        what = sc["address"] if sc["type"] == "artefact" else \
            (sc.get("node") or "(everything)") + (f" · folder {sc['location']}" if sc.get("location") else "") + \
            (" · snapshot" if isinstance(sc.get("only"), list) else "")
    out = {"share": rec["id"], "label": rec.get("label", ""), "kind": rec.get("kind", "link"), "what": what,
           **({"gone": True} if gone else {}),
           "people": rec.get("people") or [],
           "hidden": len(rec.get("hide") or []), "versions": bool((rec.get("allow") or {}).get("versions")),
           "expires": rec.get("expires"), "status": _status(rec), "created": rec.get("created")}
    if vis is not None:
        out["visible"] = list(vis) if sc["type"] == "collection" else sorted(vis)
        pins = _pins(rec, colls)
        if pins:
            out["pinned"] = {a: v for a, v in pins.items() if a in vis}
    return out


def _hide_ref(repo: Repo, cfg: dict, tcfg: dict, ref: str) -> str:
    """What to hide: an artefact id of this repo, an address, or a folder (location: prefix, or a bare path)."""
    if ref.startswith("location:"):
        return ref
    if ref in cfg["artefacts"]:
        return resolve(repo, ref)[5]
    if ref.count("/") >= 2 and "." not in ref.rsplit("/", 1)[-1]:
        return ref  # an address (group/project/id)
    return "location:" + ref.strip("/")


def share(repo: Repo, aid: str | None = None, ttl: str | None = None, target: str | None = None, path: str | None = None,
          everything: bool = False, versions: bool = False, label: str | None = None, hide: list[str] | None = None,
          snapshot: bool = False, dry_run: bool = False, to: list[str] | None = None, slides: str | None = None) -> dict:
    """Share one artefact (`aid`), a folder (`path`: a repo folder of this project, or a group/project address), or
    `everything`: a recorded link that can be revoked, with what it shows listed. With `to` (emails), a people share
    instead: only those people, each signing in with a code emailed to them; it may last `never` (until revoked)."""
    cfg, tname, tcfg, b, k = _share_target(repo, target)
    people = _emails(to)
    if to and not people:
        raise Fail("--to: at least one email address")
    if people and not people_ready(tcfg):
        raise Fail(f"people shares aren't set up on {tname} yet: `setup people` makes their sign-in (a Cloudflare "
                   "Access application for /_for), then try again")
    ttl = ttl or ("30d" if people else "7d")
    if sum(bool(x) for x in (aid, path, everything, slides)) != 1:
        raise Fail("share one thing: an artefact id, --path <folder>, --slides <slide show>, or --everything")
    colls = None
    if slides:  # a slide show (027): live, or with --snapshot the slides it shows now
        colls = read_collections(b)
        cid, show = _find_show(colls, slides)
        scope = {"type": "collection", "id": cid, "live": not snapshot}
        label = label or show.get("title") or cid
    elif aid:
        _c, art, _t, _tc, _src, addr = resolve(repo, aid, target)
        scope = {"type": "artefact", "address": addr}
        label = label or art.get("title") or aid
    else:
        parent = "/".join(p for p in (cfg.get("group"), cfg.get("project")) if p)
        p = "" if everything else path.strip().strip("/")
        if everything or read_json(b, node_key(p)) is not None:
            scope = {"type": "path", "node": p, "location": None, "live": not snapshot}
        else:
            scope = {"type": "path", "node": parent, "location": p, "live": not snapshot}
        label = label or (p or "everything")
    rec = {"id": "s_" + secrets.token_urlsafe(6).replace("-", "x").replace("_", "y"), "label": label,
           "kind": "people" if people else "link", "scope": scope, "hide": [], "allow": {"versions": bool(versions)},
           "people": people, "gen": 1, "created": now(), "by": "cli", "expires": _end(ttl, bool(people)), "revoked": None}
    if slides and hide:
        raise Fail("--hide is for a folder share: take the slide out of the show instead")
    rec["hide"] = [_hide_ref(repo, cfg, tcfg, h) for h in hide or []]
    vis = visible_set(b, rec, colls=colls)
    if snapshot and slides:  # the slides it shows now, in order, with their pins; never the unpublished ones
        rec["collection"] = {"title": show.get("title"), "opts": show.get("opts") or {},
                             "items": [it for it in show.get("items") or [] if isinstance(it, dict) and it.get("a") in vis]}
    elif snapshot:
        rec["scope"]["only"] = sorted(vis)
    if not vis:
        raise Fail("nothing to share: none of its slides is published" if slides else
                   "nothing to share: no published artefact matches (unpublished and deleted ones are never shared)")
    out = {"target": tname, **_shown(rec, vis, colls), "count": len(vis)}
    if dry_run:
        return {**out, "action": "would-share", "next": "show the list; share it on the user's yes (without --dry-run)"}
    reg = read_registry(b)
    reg["shares"][rec["id"]] = rec
    write_registry(b, reg, reg.get("rev", 0))
    if people:
        return {**out, "action": "shared", "url": share_link(tcfg, rec, k),
                "note": f"send them this address: {', '.join(people)} sign in with a code emailed to them and see only "
                        f"what's listed ({'until you revoke it' if not rec['expires'] else 'until it expires'}); anyone "
                        f"else who signs in sees nothing. `shares revoke {rec['id']}` ends it at once"}
    return {**out, "action": "shared", "url": share_link(tcfg, rec, k),
            "note": "anyone with this link can open what's listed until it expires; `shares revoke "
                    f"{rec['id']}` ends it at once"}


def read_share_log(b, sid: str) -> dict:
    """A share's access log (025), written by the Worker: {count, first, last, events (oldest first)}."""
    log = read_json(b, f"_shares/log/{sid}.json")
    return log if isinstance(log, dict) and isinstance(log.get("events"), list) else \
        {"v": 1, "count": 0, "first": None, "last": None, "events": []}


def _opened(log: dict) -> dict:
    last = log.get("last")
    out = {"opened": int(log.get("count") or 0), "last_opened": last}
    if last:
        out["last_opened_local"] = _local({"at": last}).get("local")
    return out


def shares(repo: Repo, action: str = "list", sid: str | None = None, refs: list[str] | None = None,
           ttl: str | None = None, target: str | None = None, purge_log: bool = False, limit: int = 50) -> dict:
    """List and manage shares: list, show, hide, unhide, extend, link (a new copy of the link), relink (a new link
    that ends the old ones), revoke, delete (a revoked one), log (who opened what, newest first)."""
    cfg, tname, tcfg, b, k = _share_target(repo, target)
    reg = read_registry(b)
    colls = read_collections(b) if any((r.get("scope") or {}).get("type") == "collection" and not r.get("collection")
                                       for r in reg["shares"].values()) else {}
    if action == "list":
        rows = [{**_shown(r, None, colls), **_opened(read_share_log(b, r["id"]))}
                for r in sorted(reg["shares"].values(), key=lambda r: r.get("created") or "", reverse=True)]
        return {"target": tname, "shares": rows, "count": len(rows)}
    if not sid or sid not in reg["shares"]:
        raise Fail(f"no share {sid!r} (known: {', '.join(reg['shares']) or 'none'})")
    rec, rev = reg["shares"][sid], reg.get("rev", 0)
    if action == "show":
        return {"target": tname, **_shown(rec, visible_set(b, rec, colls=colls), colls), **_opened(read_share_log(b, sid)),
                "hide": rec.get("hide") or [], "scope": rec["scope"]}
    if action == "log":
        log = read_share_log(b, sid)
        events = [_local(e) for e in reversed(log["events"])][:max(1, limit)]
        return {"target": tname, "share": sid, "label": rec.get("label", ""), **_opened(log), "first_opened": log.get("first"),
                "kept": len(log["events"]), "shown": len(events), "events": events,
                "note": "a record kept by the site, not tamper-proof evidence; repeats by the same viewer within 15 "
                        "minutes count once, and thumbnails and data files aren't counted"}
    if action == "link":
        if _status(rec) != "active":
            raise Fail(f"share {sid} is {_status(rec)}")
        return {"target": tname, "share": sid, "url": share_link(tcfg, rec, k), "expires": rec.get("expires")}
    if action in ("hide", "unhide"):
        if rec["scope"]["type"] != "path":
            raise Fail("hide and unhide are for a folder share; revoke a single-artefact share instead")
        if not refs:
            raise Fail(f"{action} what? artefact ids, addresses or folders")
        items = [_hide_ref(repo, cfg, tcfg, r) for r in refs]
        have = list(rec.get("hide") or [])
        rec["hide"] = have + [i for i in items if i not in have] if action == "hide" else [h for h in have if h not in items]
    elif action == "extend":
        rec["expires"] = _end(ttl or "7d", rec.get("kind") == "people")
    elif action in ("invite", "uninvite"):
        if rec.get("kind") != "people":
            raise Fail(f"{action} is for a people share (made with --to); this one is a link")
        emails = _emails(refs)
        if not emails:
            raise Fail(f"{action} whom? email addresses")
        have = list(rec.get("people") or [])
        rec["people"] = have + [e for e in emails if e not in have] if action == "invite" else [e for e in have if e not in emails]
        if not rec["people"]:
            raise Fail("a people share needs someone: revoke it instead")
    elif action == "relink":
        if rec.get("kind") == "people":
            raise Fail("a people share has no secret link to replace: uninvite someone instead")
        rec["gen"] = int(rec.get("gen", 1)) + 1
    elif action == "revoke":
        if rec.get("revoked"):
            return {"target": tname, "share": sid, "action": "already-revoked", "revoked": rec["revoked"]}
        rec["revoked"] = {"at": now(), "by": "cli"}
    elif action == "delete":
        if not rec.get("revoked"):
            raise Fail(f"revoke share {sid} first (`shares revoke {sid}`); delete only forgets a revoked one")
        del reg["shares"][sid]
        write_registry(b, reg, rev)
        if purge_log:
            b.delete(f"_shares/log/{sid}.json")
        return {"target": tname, "share": sid, "action": "deleted"}
    else:
        raise Fail(f"unknown shares action {action!r}")
    reg["shares"][sid] = rec
    write_registry(b, reg, rev)
    out = {"target": tname, **_shown(rec, visible_set(b, rec, colls=colls), colls),
           "action": action + ("d" if action.endswith("e") else "ed")}
    if action == "invite":
        out["url"] = share_link(tcfg, rec, k)
        out["note"] = "send them this address; they sign in with a code emailed to them"
    if action == "relink":
        out["url"] = share_link(tcfg, rec, k)
        out["note"] = "the earlier links to this share no longer work"
    return out


def _ms_iso(x) -> str | None:
    try:
        return dt.datetime.fromtimestamp(int(x) / 1000, dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def slide_shows(repo: Repo, action: str = "list", ref: str | None = None, target: str | None = None) -> dict:
    """The owner's slide shows on the target (read-only): `list`, or `show` one (by id or exact title) with each
    slide's title and state and the shares that use it. The viewer makes and edits them; nothing here writes."""
    tname, tcfg = target_for(repo.config(), target)
    b = backend(tcfg)
    colls = read_collections(b)
    if action == "list":
        rows = sorted(({"id": i, "title": r.get("title", ""), "slides": len(r.get("items") or []),
                        "pinned": sum(1 for it in r.get("items") or [] if isinstance(it, dict) and it.get("v")),
                        "updated": _ms_iso(r.get("updated")), "created": r.get("created")}
                       for i, r in colls.items() if _live_show(colls, i)), key=lambda x: x["updated"] or "", reverse=True)
        out = {"target": tname, "slide_shows": rows, "count": len(rows)}
        if not rows:
            out["note"] = ("no slide shows on the target yet: the viewer keeps them in the browser until it is signed in "
                           "as the owner on the site, then saves them there")
        return out
    if action != "show":
        raise Fail(f"unknown slides action {action!r}: list or show")
    if not ref:
        raise Fail("slides show <id or exact title>")
    cid, show = _find_show(colls, ref)
    idx, slides = {}, []
    for n, it in enumerate(show.get("items") or [], 1):
        a = it.get("a", "")
        parent, _, name = a.rpartition("/")
        if parent not in idx:
            idx[parent] = (read_json(b, node_key(parent)) or {}).get("children") or {}
        c = idx[parent].get(name)
        state = "missing" if not c else "deleted" if c.get("deleted") else "unpublished" if c.get("unpublished") else "published"
        slides.append({"n": n, "address": a, "title": (c or {}).get("title") or name, "state": state,
                       "version": it.get("v") or (c or {}).get("current"), "pinned": bool(it.get("v"))})
    reg = read_registry(b)
    used = [{"share": r["id"], "kind": r.get("kind", "link"), "status": _status(r), "live": not r.get("collection"),
             "label": r.get("label", "")}
            for r in reg["shares"].values() if (r.get("scope") or {}).get("type") == "collection" and r["scope"].get("id") == cid]
    return {"target": tname, "id": cid, "title": show.get("title", ""), "opts": show.get("opts") or {},
            "created": show.get("created"), "updated": _ms_iso(show.get("updated")), "slides": slides, "shares": used}


WORKER_SRC = HERE / "artefacts_worker" / "index.js"


def worker_name(bucket: str) -> str:
    return "sdlc-artefacts-" + re.sub(r"[^a-z0-9-]", "-", bucket.lower())


def worker_vars(sso: dict) -> dict:
    """The Worker's settings from a target's `sso`: the owner's Access application, and (025) the people shares'."""
    v = {"ACCESS_TEAM": sso["team"], "ACCESS_AUD": sso["aud"]}
    if sso.get("share_aud"):
        v["ACCESS_SHARE_AUD"] = sso["share_aud"]
    if sso.get("owner_emails"):
        v["OWNER_EMAILS"] = ",".join(sso["owner_emails"])
    return v


def deploy_index_worker(bucket: str, host: str, zone_name: str, sso: dict | None = None, push: bool = False) -> str:
    """Deploy the Worker that serves the bucket on its hostname (folder URLs → index.html). With `sso`
    (Cloudflare Access's team domain and the application's AUD), it also accepts Access's sign-in. With `push`
    (024) it runs every minute to send the banners the CLI queued; without, any schedule is removed."""
    vars_ = {**(worker_vars(sso) if sso else {}), **({"HOST": host} if push else {})}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        for f in WORKER_SRC.parent.iterdir():  # index.js and the modules it imports, and package.json
            if f.is_file() and (f.suffix == ".js" or f.name == "package.json"):
                shutil.copy(f, Path(tmp) / f.name)
        (Path(tmp) / "wrangler.json").write_text(json.dumps({
            "name": worker_name(bucket), "main": "index.js", "compatibility_date": "2026-11-01",
            "workers_dev": False, "preview_urls": False,
            "routes": [{"pattern": f"{host}/*", "zone_name": zone_name}],
            "r2_buckets": [{"binding": "BUCKET", "bucket_name": bucket}],
            **({"vars": vars_} if vars_ else {}),
            "triggers": {"crons": ["* * * * *"] if push else []},
        }, indent=1))
        run("wrangler", "deploy", "--config", str(Path(tmp) / "wrangler.json"), cwd=Path(tmp))
    return worker_name(bucket)


def worker(target: str | None = None, yes: bool = False, zone: str | None = None) -> dict:
    """Redeploy the Worker that serves a target with this pack's code (after a Worker change, such as 015's
    /_prefs), keeping the target's settings: its route, its bucket and its Cloudflare Access team and AUD. The
    signing key is a Worker secret, which a deploy keeps. Without `yes` it says what it would do."""
    name, t, _ucfg = _target_cfg(target)
    if t["backend"] != "cloudflare-r2":
        raise Fail(f"{name} is a {t['backend']} target: only a Cloudflare R2 target has a Worker")
    bucket, host = t["bucket"], t["host"]
    zone_name = zone or ".".join(host.split(".")[-2:])
    sso = t.get("sso") if isinstance(t.get("sso"), dict) and t["sso"].get("team") and t["sso"].get("aud") else None
    out = {"target": name, "worker": worker_name(bucket), "route": f"{host}/*", "bucket": bucket,
           "access": bool(sso), "would_run": f"wrangler deploy Worker {worker_name(bucket)} on route {host}/* "
           f"(bucket {bucket}{', Cloudflare Access ' + sso['team'] if sso else ''}; the signing key is kept)"}
    if not yes:
        return {**out, "action": "would-deploy", "next": "confirm, then re-run with --yes"}
    ok, detail = wrangler_ok()
    if not ok:
        raise Fail(f"wrangler isn't signed in: {detail}")
    deploy_index_worker(bucket, host, zone_name, sso, bool(t.get("push")))
    return {**out, "action": "deployed"}


INDEX_PROBE = "_sdlc/index-check/index.html"
INDEX_MARK = b"sdlc index ok"


def index_check(base_url: str) -> tuple[bool | None, str]:
    """True: folder URLs serve index.html. None: can't tell from outside (behind Access)."""
    url = base_url.rstrip("/") + "/" + INDEX_PROBE.rsplit("/", 1)[0] + "/"
    status, headers, body = http_probe(url)
    if behind_access(status, headers, body):
        return None, (f"behind Access, so it can't be checked from here: open {url} in your browser — it "
                      f"should say \"{INDEX_MARK.decode()}\"")
    if status == 200 and INDEX_MARK in body:
        return True, f"{url} serves its index.html"
    return False, f"{url} answered {status}: folder URLs don't serve index.html yet"


def setup_step(step: str, target: str | None, yes: bool, zone: str | None = None,
               confirmed: bool = False, team: str | None = None, aud: str | None = None, email: str | None = None,
               account: str | None = None, how: bool = False, off: bool = False) -> dict:
    if step == "status":
        return setup_status(target)
    name, t, ucfg = _target_cfg(target)
    if t["backend"] == "dir":
        _mark(ucfg, name, step, True)
        return {"step": step, "ok": True, "detail": "a folder target needs no setup"}
    bucket, host = t["bucket"], t["host"]
    ok, detail = wrangler_ok()
    if not ok:
        _mark(ucfg, name, "login", False)
        return {"step": step, "ok": False, "detail": detail, "next": "wrangler login"}
    _mark(ucfg, name, "login", True)

    if step == "login":
        return {"step": step, "ok": True, "detail": detail}
    if step == "bucket":
        if bucket in r2_buckets():
            _mark(ucfg, name, step, True)
            return {"step": step, "ok": True, "detail": f"bucket {bucket} exists"}
        cmd = ["wrangler", "r2", "bucket", "create", bucket]
        if not yes:
            return {"step": step, "ok": False, "detail": f"bucket {bucket} does not exist",
                    "would_run": " ".join(cmd), "next": "confirm, then re-run with --yes"}
        run(*cmd)
        _mark(ucfg, name, step, bucket in r2_buckets())
        return {"step": step, "ok": True, "detail": f"created bucket {bucket}"}
    if step == "domain":
        if host in r2_domains(bucket):
            _mark(ucfg, name, step, True)
            return {"step": step, "ok": True, "detail": f"{host} is attached to {bucket}"}
        zid = zone or zone_id(host)
        cmd = ["wrangler", "r2", "bucket", "domain", "add", bucket, "--domain", host, "--zone-id", zid,
               "--min-tls", "1.2", "--force"]
        if not yes:
            return {"step": step, "ok": False, "detail": f"{host} is not attached to {bucket}",
                    "would_run": " ".join(cmd), "next": "confirm, then re-run with --yes"}
        run(*cmd)
        ok = host in r2_domains(bucket)
        _mark(ucfg, name, step, ok)
        return {"step": step, "ok": ok, "detail": f"attached {host} to {bucket}" if ok else "domain add did not stick"}
    if step == "index":
        if confirmed:  # the user saw the probe page in their browser (the check can't pass Access)
            _mark(ucfg, name, step, True)
            return {"step": step, "ok": True, "detail": "confirmed in the browser by the user"}
        ok, detail = index_check(t["base_url"])
        if ok is None:
            return {"step": step, "ok": False, "detail": detail, "next": "when the page shows it, run setup index --confirmed"}
        if ok:
            _mark(ucfg, name, step, True)
            return {"step": step, "ok": True, "detail": detail}
        zone_name = zone or ".".join(host.split(".")[-2:])
        if not yes:
            return {"step": step, "ok": False, "detail": detail + " (R2 serves objects, not folders)",
                    "would_run": f"write {INDEX_PROBE} to {bucket}; wrangler deploy Worker {worker_name(bucket)} "
                                 f"on route {host}/* (reads {bucket}, serves a/b/ from a/b/index.html; "
                                 f"remove with `wrangler delete --name {worker_name(bucket)}`)",
                    "next": "confirm, then re-run with --yes"}
        b = backend(t)
        if b.get(INDEX_PROBE) is None:
            b.put(INDEX_PROBE, b"<!doctype html><p>" + INDEX_MARK + b"</p>\n", "text/html; charset=utf-8")
        deploy_index_worker(bucket, host, zone_name, t.get("sso"), bool(t.get("push")))
        for _ in range(10):  # a new route takes a few seconds to reach the edge
            ok, detail = index_check(t["base_url"])
            if ok is not False:
                break
            time.sleep(3)
        _mark(ucfg, name, step, bool(ok))
        res = {"step": step, "ok": bool(ok), "detail": f"deployed Worker {worker_name(bucket)}; {detail}"}
        if ok is None:
            res["next"] = "when the page shows it, run setup index --confirmed"
        return res
    if step == "access":
        ok, detail = access_check(t["base_url"])
        dev = run("wrangler", "r2", "bucket", "dev-url", "get", bucket, check=False)
        dev_open = "enabled" in (dev.stdout + dev.stderr).lower() and "disabled" not in (dev.stdout + dev.stderr).lower()
        if ok and load_key(name) and not dev_open:
            _mark(ucfg, name, step, True)
            return {"step": step, "ok": True, "detail": detail}
        if not yes:
            todo = ([] if load_key(name) else ["make a signing key (kept in your keychain, never in a file we commit)"]) + [
                f"wrangler secret put SIGNING_KEY --name {worker_name(bucket)} (the key, through stdin)",
                f"wrangler deploy Worker {worker_name(bucket)} (refuses anything without a signed link)"] + (
                [f"wrangler r2 bucket dev-url disable {bucket} (its public r2.dev URL is on)"] if dev_open else [])
            return {"step": step, "ok": False, "detail": detail, "would_run": "; ".join(todo),
                    "next": "confirm, then re-run with --yes"}
        key = load_key(name)
        where = None
        if not key:
            key = secrets.token_urlsafe(32)
            where = store_key(name, key)
        deploy_index_worker(bucket, host, zone or ".".join(host.split(".")[-2:]), t.get("sso"), bool(t.get("push")))
        proc = subprocess.run(["wrangler", "secret", "put", "SIGNING_KEY", "--name", worker_name(bucket)],
                              input=key, text=True, capture_output=True, cwd=user_config_path().parent)
        if proc.returncode != 0:
            raise Fail(f"wrangler secret put failed: {(proc.stderr or proc.stdout).strip().splitlines()[-1:]}")
        if dev_open:
            run("wrangler", "r2", "bucket", "dev-url", "disable", bucket, "--force")
        for _ in range(10):
            ok, detail = access_check(t["base_url"])
            if ok:
                break
            time.sleep(3)
        _mark(ucfg, name, step, ok)
        return {"step": step, "ok": ok, "detail": detail + (f"; signing key kept in {where}" if where else ""),
                "next": "sign in with `signin` (opens a link in your browser)" if ok else None}
    if step == "people":
        return setup_people(name, t, ucfg, yes, zone, email, account)
    if step == "push":
        return setup_push(name, t, ucfg, yes, zone, off)
    if step == "sso":
        if how:
            return {"step": "sso", "how": SSO_STEPS.format(host=t["host"])}
        return setup_sso(name, t, ucfg, team, aud, yes, zone, email, account)
    if step == "retention":
        locks = r2_locks(bucket)
        if "_v/" in locks and "ndefinite" in locks:
            _mark(ucfg, name, step, True)
            return {"step": step, "ok": True, "detail": "versions under _v/ are locked indefinitely"}
        cmd = ["wrangler", "r2", "bucket", "lock", "add", bucket, "sdlc-versions", "_v/", "--retention-indefinite", "--force"]
        if not yes:
            return {"step": step, "ok": False, "detail": "no indefinite lock on _v/ yet",
                    "would_run": " ".join(cmd),
                    "next": "confirm, then re-run with --yes. Once on, no version under _v/ can be deleted or "
                            "overwritten until the rule is removed in the dashboard"}
        run(*cmd)
        _mark(ucfg, name, step, True)
        return {"step": step, "ok": True, "detail": "locked _v/ indefinitely"}
    if step == "smoke":
        if not yes:
            return {"step": step, "ok": False, "detail": "will write, read back and delete _sdlc/check-<random>/index.html",
                    "next": "confirm, then re-run with --yes"}
        b = backend(t)
        k = f"_sdlc/check-{secrets.token_hex(4)}/index.html"
        body = f"<!doctype html><p>sdlc check {now()}</p>\n".encode()
        b.put(k, body, "text/html; charset=utf-8")
        back = b.get(k)
        b.delete(k)
        acc_ok, acc_detail = access_check(t["base_url"])
        ok = back == body and acc_ok
        _mark(ucfg, name, step, ok)
        return {"step": step, "ok": ok, "detail": ("write/read/delete ok" if back == body else "read-back differed")
                + f"; {acc_detail}"}
    raise Fail(f"unknown setup step {step!r}")


SETUP_ORDER = ("login", "bucket", "domain", "index", "access", "retention", "smoke")

# Cloudflare Access (optional, after `access`): the owner signs in with Cloudflare's own sign-in (an emailed
# one-time code) on any device, instead of a signed link. The Access application is made by the owner in the
# Cloudflare dashboard (it holds their email, so we never send it); this step wires the Worker to it and checks.
SSO_STEPS = """In the Cloudflare dashboard (dash.cloudflare.com), Zero Trust:
  1. Zero Trust → Overview: Account details → Team name. Your team domain is <team name>.cloudflareaccess.com.
     (The email one-time PIN login is on by default; choose the Free plan if asked.)
  2. Zero Trust → Access controls → Applications → Add an application → Self-hosted:
       name: artefacts; session duration: 1 month
       public hostname: {host}  (path empty: the whole site)
       policy "owner": Action Allow, Include → Emails → your email address
     Save, then open the application and copy its Application Audience (AUD) tag.
  3. Add a second Self-hosted application:
       name: artefacts share links; public hostname: {host}, path: _share
       policy "share links": Action Bypass, Include → Everyone
     (share links are still checked by the Worker: a signed, expiring token for one artefact)
Then: artefacts.py setup sso --team <team>.cloudflareaccess.com --aud <AUD tag> --yes"""


# Done for the owner (the default): they only authorise. Wrangler's own login can't manage Access, so we open
# Cloudflare's token page with exactly two permissions ticked (Access apps and policies: edit; Access
# organizations: read), scoped to this account. The owner clicks Create token, then Copy. We take the token from
# the clipboard (checked with Cloudflare, kept in the keychain, the clipboard cleared, never printed), then
# create both Access applications, wire the Worker and check.
CF_API = "https://api.cloudflare.com/client/v4"
SSO_PERMS = [{"key": "access", "type": "edit"}, {"key": "access_acct", "type": "read"}]


def cf_whoami(account: str | None = None) -> tuple[str, str]:
    """(account id, the signed-in user's email) from wrangler's login."""
    proc = run("wrangler", "whoami", "--json", check=False)
    try:
        d = json.loads(proc.stdout)
    except ValueError:
        raise Fail("wrangler isn't signed in: run `setup login` first") from None
    accts = d.get("accounts") or []
    if account:
        accts = [a for a in accts if account in (a.get("id"), a.get("name"))]
    if len(accts) != 1:
        raise Fail("pick the Cloudflare account with --account <id or name>: "
                   + ", ".join(a.get("name", "?") for a in d.get("accounts") or []))
    return accts[0]["id"], d.get("email") or ""


def cf_api(token: str, method: str, path: str, body: dict | None = None):
    req = urllib.request.Request(CF_API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            d = json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        try:
            d = json.loads(exc.read())
        except ValueError:
            raise Fail(f"Cloudflare API {method} {path}: HTTP {exc.code}") from None
    if not d.get("success"):
        errs = "; ".join(f"{e.get('code')}: {e.get('message')}" for e in d.get("errors") or []) or "failed"
        raise Fail(f"Cloudflare API {method} {path}: {errs}")
    return d.get("result")


def token_page(account_id: str) -> str:
    q = urllib.parse.urlencode({"permissionGroupKeys": json.dumps(SSO_PERMS, separators=(",", ":")),
                                "name": "sdlc artefacts sign-in"})
    return f"https://dash.cloudflare.com/?to=/{account_id}/api-tokens&{q}"


def _clipboard() -> str:
    return run("pbpaste", check=False).stdout.strip() if sys.platform == "darwin" else ""


def obtain_api_token(name: str, account_id: str, wait: int = 300) -> str:
    """The stored token if it still works; else open the token page and take the new token from the clipboard."""
    kname = f"{name}-cfapi"
    tok = load_key(kname)
    ok = lambda x: (cf_api(x, "GET", f"/accounts/{account_id}/tokens/verify") or {}).get("status") == "active"  # noqa: E731
    if tok:
        try:
            if ok(tok):
                return tok
        except Fail:
            pass
    env_tok = os.environ.get("SDLC_CF_API_TOKEN", "").strip()
    if env_tok:
        if not ok(env_tok):
            raise Fail("SDLC_CF_API_TOKEN isn't an active token for this account")
        store_key(kname, env_tok)
        return env_tok
    if sys.platform != "darwin":
        raise Fail(f"open {token_page(account_id)}, create the token, then re-run with SDLC_CF_API_TOKEN set to it")
    before = _clipboard()
    subprocess.run(["open", token_page(account_id)], check=False)
    print("Opened Cloudflare's token page with two permissions ticked (Access apps and policies: edit;\n"
          "Access organizations: read). Click Create token, then Copy. Waiting for it on the clipboard…",
          file=sys.stderr, flush=True)
    deadline = time.time() + wait
    seen = {before}
    while time.time() < deadline:
        time.sleep(1.5)
        c = _clipboard()
        if c in seen or not re.fullmatch(r"[A-Za-z0-9_\-]{30,120}", c):
            continue
        seen.add(c)
        try:
            if ok(c):
                store_key(kname, c)
                subprocess.run(["pbcopy"], input="", text=True, check=False)  # don't leave it on the clipboard
                return c
        except Fail:
            continue
    raise Fail("no token arrived on the clipboard within 5 minutes: run `setup sso --yes` again when ready")


def provision_access(token: str, account_id: str, host: str, email: str) -> dict:
    """Both Access applications (the site for the owner; /_share let through), made or brought up to date."""
    org = cf_api(token, "GET", f"/accounts/{account_id}/access/organizations")
    team = (org or {}).get("auth_domain")
    if not team:
        raise Fail("Zero Trust isn't set up on this account yet: open dash.cloudflare.com → Zero Trust once and "
                   "choose the Free plan, then run this again")
    pols = {p.get("name"): p for p in cf_api(token, "GET", f"/accounts/{account_id}/access/policies") or []}

    def policy(pname: str, body: dict) -> str:
        if pname in pols:
            return cf_api(token, "PUT", f"/accounts/{account_id}/access/policies/{pols[pname]['id']}", {"name": pname, **body})["id"]
        return cf_api(token, "POST", f"/accounts/{account_id}/access/policies", {"name": pname, **body})["id"]

    owner = policy("artefacts owner", {"decision": "allow", "include": [{"email": {"email": email}}]})
    bypass = policy("artefacts share links", {"decision": "bypass", "include": [{"everyone": {}}]})
    apps = {a.get("domain"): a for a in cf_api(token, "GET", f"/accounts/{account_id}/access/apps") or []}

    def app(domain: str, aname: str, pid: str) -> dict:
        body = {"name": aname, "domain": domain, "type": "self_hosted", "session_duration": "730h",
                "app_launcher_visible": False, "policies": [{"id": pid, "precedence": 1}]}
        if domain in apps:
            return cf_api(token, "PUT", f"/accounts/{account_id}/access/apps/{apps[domain]['id']}", body)
        return cf_api(token, "POST", f"/accounts/{account_id}/access/apps", body)

    site = app(host, "artefacts", owner)
    app(f"{host}/_share", "artefacts share links", bypass)
    return {"team": team, "aud": site["aud"]}


def setup_sso(name: str, t: dict, ucfg: dict, team: str | None, aud: str | None, yes: bool, zone: str | None,
              email: str | None = None, account: str | None = None) -> dict:
    host, bucket = t["host"], t["bucket"]
    if not (team and aud) and not yes:
        return {"step": "sso", "ok": bool(t.get("sso")), "detail": (f"wired to {t['sso']['team']}" if t.get("sso") else "not set up"),
                "would_run": (f"open Cloudflare's token page (two Access permissions pre-ticked); you click Create token "
                              f"and Copy; read the token from the clipboard, keep it in the keychain, clear the clipboard; "
                              f"create Access applications for {host} (allow: your Cloudflare email{' ' + email if email else ''}; "
                              f"one-month sign-in) and {host}/_share (bypass, for share links); redeploy Worker "
                              f"{worker_name(bucket)} to accept Access's sign-in; check"),
                "next": "confirm, then re-run with --yes",
                "by_hand": "or make the applications yourself (`setup sso --how`) and pass --team and --aud"}
    if not (team and aud):
        account_id, who = cf_whoami(account)
        token = obtain_api_token(name, account_id)
        made = provision_access(token, account_id, host, email or who)
        team, aud = made["team"], made["aud"]
    if not (team and aud):
        current = t.get("sso")
        return {"step": "sso", "ok": bool(current), "detail": (f"wired to {current['team']}" if current else "not set up"),
                "how": SSO_STEPS.format(host=host), "next": "do the dashboard steps, then re-run with --team, --aud and --yes"}
    team = team.strip().lower().removeprefix("https://").rstrip("/")
    if "." not in team:
        team += ".cloudflareaccess.com"
    if not re.fullmatch(r"[a-z0-9-]+\.cloudflareaccess\.com", team):
        raise Fail(f"--team {team!r}: use your team domain, like myteam.cloudflareaccess.com")
    aud = aud.strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", aud):
        raise Fail("--aud: the application's Audience (AUD) tag, 64 hex characters, from its Overview page")
    if not yes:
        return {"step": "sso", "ok": False, "would_run": f"wrangler deploy Worker {worker_name(bucket)} with "
                f"ACCESS_TEAM={team} and ACCESS_AUD set (it then accepts Access's sign-in; share links move to /_share/)",
                "next": "confirm, then re-run with --yes"}
    sso = {**(t.get("sso") or {}), "team": team, "aud": aud}  # keeps people shares' settings (025)
    deploy_index_worker(bucket, host, zone or ".".join(host.split(".")[-2:]), sso, bool(t.get("push")))
    t["sso"] = sso
    save_yaml(user_config_path(), ucfg)
    ok, detail = sso_check(t["base_url"], team)
    _mark(ucfg, name, "sso", ok)
    return {"step": "sso", "ok": ok, "detail": detail,
            "next": "open the site and sign in (`signin` opens it)" if ok else "check the dashboard steps (`setup sso`)"}


def provision_people(token: str, account_id: str, host: str) -> str:
    """The people shares' Access application (025): /_for on the host, admitting anyone who proves an email with a
    one-time code; the Worker decides what each may see. Made or brought up to date; returns its AUD."""
    idps = cf_api(token, "GET", f"/accounts/{account_id}/access/identity_providers") or []
    if not any(i.get("type") == "onetimepin" for i in idps):
        cf_api(token, "POST", f"/accounts/{account_id}/access/identity_providers",
               {"name": "One-time PIN", "type": "onetimepin", "config": {}})
    pols = {p.get("name"): p for p in cf_api(token, "GET", f"/accounts/{account_id}/access/policies") or []}
    pname, pbody = "artefacts people shares", {"decision": "allow", "include": [{"everyone": {}}]}
    pid = (cf_api(token, "PUT", f"/accounts/{account_id}/access/policies/{pols[pname]['id']}", {"name": pname, **pbody})
           if pname in pols else cf_api(token, "POST", f"/accounts/{account_id}/access/policies", {"name": pname, **pbody}))["id"]
    apps = {a.get("domain"): a for a in cf_api(token, "GET", f"/accounts/{account_id}/access/apps") or []}
    domain = f"{host}/_for"
    body = {"name": "artefacts people shares", "domain": domain, "type": "self_hosted", "session_duration": "168h",
            "app_launcher_visible": False, "allowed_idps": [i["id"] for i in cf_api(token, "GET",
            f"/accounts/{account_id}/access/identity_providers") or [] if i.get("type") == "onetimepin"],
            "auto_redirect_to_identity": True, "policies": [{"id": pid, "precedence": 1}]}
    made = (cf_api(token, "PUT", f"/accounts/{account_id}/access/apps/{apps[domain]['id']}", body) if domain in apps
            else cf_api(token, "POST", f"/accounts/{account_id}/access/apps", body))
    return made["aud"]


def setup_people(name: str, t: dict, ucfg: dict, yes: bool, zone: str | None, email: str | None = None,
                 account: str | None = None) -> dict:
    """People shares (025): their own Access application on /_for (a code emailed to whoever signs in), the owner's
    email recorded, and the Worker redeployed to know both. Outward-facing: says what it would do without `yes`."""
    if t.get("backend") != "cloudflare-r2":
        raise Fail(f"{name} is a {t.get('backend')} target: people shares need Cloudflare Access (a local Worker "
                   "target turns them on with `people: true` instead)")
    sso = t.get("sso") or {}
    if not (sso.get("team") and sso.get("aud")):
        raise Fail("set up the owner's sign-in first: `setup sso`")
    host, bucket = t["host"], t["bucket"]
    if not yes:
        return {"step": "people", "ok": bool(sso.get("share_aud")),
                "detail": "set up" if sso.get("share_aud") else "not set up",
                "would_run": (f"with the Access API token in the keychain (from `setup sso`): make sure Zero Trust's "
                              f"One-time PIN sign-in is on; create or update the Access policy \"artefacts people shares\" "
                              f"(allow anyone who proves an email) and the application {host}/_for (one-week sign-in, "
                              f"One-time PIN only); record your email as the owner; redeploy Worker {worker_name(bucket)} "
                              f"with ACCESS_SHARE_AUD and OWNER_EMAILS; check that {host}/_for/ asks for a sign-in"),
                "note": "each person who signs in to a people share uses one of Zero Trust's free seats (50)",
                "next": "confirm, then re-run with --yes"}
    account_id, who_ = cf_whoami(account)
    token = obtain_api_token(name, account_id)
    share_aud = provision_people(token, account_id, host)
    owner = (email or who_ or "").strip().lower()
    t["sso"] = {**sso, "share_aud": share_aud, **({"owner_emails": [owner]} if owner else {})}
    deploy_index_worker(bucket, host, zone or ".".join(host.split(".")[-2:]), t["sso"], bool(t.get("push")))
    save_yaml(user_config_path(), ucfg)
    ok, detail = people_check(t["base_url"], sso["team"])
    return {"step": "people", "ok": ok, "detail": detail,
            "next": "share with someone: `share <id> --to their@email`" if ok else "check the /_for application in Zero Trust"}


def setup_push(name: str, t: dict, ucfg: dict, yes: bool, zone: str | None, off: bool = False) -> dict:
    """Web Push (024): the Worker redeployed with a one-minute schedule that sends the banners the CLI queues; the
    target marked `push: true` so commands queue them. `off` takes both away. Outward-facing: says what first."""
    if t.get("backend") != "cloudflare-r2":
        raise Fail(f"{name} is a {t.get('backend')} target: a local Worker target turns banners on with `push: true`")
    sso = t.get("sso") or {}
    if not (sso.get("team") and sso.get("aud")):
        raise Fail("set up the owner's sign-in first: `setup sso` (only the owner may add a device)")
    host, bucket = t["host"], t["bucket"]
    if not yes:
        return {"step": "push", "ok": bool(t.get("push")) != off, "detail": "on" if t.get("push") else "off",
                "would_run": (f"redeploy Worker {worker_name(bucket)} " + (
                    "without its schedule; stop queueing banners" if off else
                    f"with a schedule every minute (it sends the banners queued in {bucket}/_push/outbox/ to your "
                    f"devices; it makes its own push key there on first use) and HOST={host}; then queue a banner "
                    f"after each publish, move or delete")),
                "note": None if off else "turn banners on in each device's Settings; on iPhone or iPad, in the Home Screen app",
                "next": "confirm, then re-run with --yes"}
    t["push"] = not off
    deploy_index_worker(bucket, host, zone or ".".join(host.split(".")[-2:]), sso, not off)
    save_yaml(user_config_path(), ucfg)
    return {"step": "push", "ok": True, "detail": "off: no schedule, nothing queued" if off else
            "on: the Worker sends queued banners every minute",
            "next": None if off else "open the site, Settings, turn on Notification banners on each device"}


def push_status(target: str | None = None) -> dict:
    """The devices banners go to (labels, never their push addresses), what's waiting, and the last send."""
    name, t, _ucfg = _target_cfg(target)
    b = backend(t)
    subs = read_json(b, "_push/subs.json") or {}
    state = read_json(b, "_push/state.json") or {}
    waiting = len(b.list(PUSH_OUTBOX)) if hasattr(b, "list") else None
    devs = [{"id": i, "label": d.get("label"), "only": d.get("only", "all"), "added": d.get("created"),
             "last_status": d.get("last_status"), "last_at": d.get("last_at")} for i, d in (subs.get("devices") or {}).items()]
    return {"target": name, "push": bool(t.get("push")), "devices": devs, "waiting": waiting,
            "last_sent": state.get("last_sent"),
            "next": None if t.get("push") else "turn banners on: `setup push` (it says what it will do first)"}


def people_check(base_url: str, team: str) -> tuple[bool, str]:
    """/_for asks for Access's sign-in (a redirect to the team), so only a proven email reaches the Worker there."""
    base = base_url.rstrip("/")
    for _ in range(10):
        status, headers, _body = http_probe(base + "/_for/")
        loc = {k.lower(): v for k, v in headers.items()}.get("location", "")
        if status in (301, 302, 303, 307, 308) and team in loc:
            return True, f"{base}/_for/ asks for a sign-in (a code emailed to the person)"
        time.sleep(3)
    return False, f"{base}/_for/ answered {status} without sending you to {team}: is the /_for application saved?"


def sso_check(base_url: str, team: str) -> tuple[bool, str]:
    """Access in front of the site (a redirect to the team's sign-in), and /_share let through to the Worker."""
    base = base_url.rstrip("/")
    msgs, ok = [], True
    for _ in range(10):
        status, headers, _body = http_probe(base + "/_/")
        loc = {k.lower(): v for k, v in headers.items()}.get("location", "")
        if status in (301, 302, 303, 307, 308) and team in loc:
            break
        time.sleep(3)
    else:
        ok = False
        msgs.append(f"{base}/ answered {status} without sending you to {team}: is the Access application saved?")
    status, headers, _body = http_probe(base + "/_share/")
    if status == 401 and {k.lower(): v for k, v in headers.items()}.get("x-sdlc-auth") == "required":
        msgs.append("share links reach the Worker")
    else:
        ok = False
        msgs.append(f"{base}/_share/ answered {status}: add the Bypass application for path _share")
    if ok:
        msgs.insert(0, f"{base} asks for Cloudflare Access sign-in")
    return ok, "; ".join(msgs)


def serve(target: str | None, port: int | None) -> dict:
    """Serve a dir target on localhost (blocks until interrupted). The viewer needs http, not file://."""
    ucfg = load_yaml(user_config_path())
    name = target or ucfg.get("default")
    t = (ucfg.get("targets") or {}).get(name or "")
    if not t or t.get("backend") != "dir":
        raise Fail("serve is for a dir target (a local folder); R2 targets are served by Cloudflare")
    m = re.match(r"https?://[^:/]+:(\d+)", t.get("base_url") or "")
    port = port or (int(m.group(1)) if m else 8799)
    root = Path(os.path.expanduser(t["path"]))
    root.mkdir(parents=True, exist_ok=True)
    srv = http_server(port, root)
    print(f"serving {root} at http://localhost:{port}/_/  (Ctrl-C to stop)", file=sys.stderr, flush=True)
    serve_until_stopped(srv)
    return {"served": str(root), "port": port}


# ----------------------------------------------------------------- setup agent (041)
# Another agent or machine publishes with a Cloudflare API token limited to R2 (Workers R2 Storage: Edit, this
# account only), not the owner's wrangler login. Run by the owner, `setup agent` opens nothing and prints what to
# hand over: the token page with that one permission ticked, the two environment variables, and the target's
# settings (no secret in them). Run by the agent, `setup agent --check` proves it can publish: wrangler, the
# credentials it is using, a read of the bucket, and with --yes a write, read back and delete outside _v/.
AGENT_PERMS = [{"key": "workers_r2", "type": "edit"}]
AGENT_KEEP = ("backend", "bucket", "host", "base_url", "layout", "keep_versions", "lock", "sso", "push")


def agent_token_page(account_id: str) -> str:
    q = urllib.parse.urlencode({"permissionGroupKeys": json.dumps(AGENT_PERMS, separators=(",", ":")),
                                "name": "sdlc artefacts publishing (agent)"})
    return f"https://dash.cloudflare.com/?to=/{account_id}/api-tokens&{q}"


def agent_config(name: str, t: dict) -> dict:
    """The user config an agent needs for this target: its settings, none of the owner's checks, no secret."""
    return {"targets": {name: {k: t[k] for k in AGENT_KEEP if k in t}}, "default": name}


def setup_agent(target: str | None, account: str | None, check: bool, yes: bool, export: str | None) -> dict:
    if check:
        return agent_check(target, yes)
    name, t, _ucfg = _target_cfg(target)
    if t["backend"] == "dir":
        return {"step": "agent", "ok": True, "detail": "a folder target needs no token: an agent on this machine "
                "publishes to it as it is"}
    ok, detail = wrangler_ok()
    if not ok:
        return {"step": "agent", "ok": False, "detail": detail, "next": "wrangler login"}
    account_id, _who = cf_whoami(account)
    cfg = agent_config(name, t)
    out = {"step": "agent", "ok": True, "target": name,
           "token_page": agent_token_page(account_id),
           "permission": "Account · Workers R2 Storage · Edit, on this account only (nothing else)",
           "env": {"CLOUDFLARE_API_TOKEN": "<the token: paste it into the agent's environment, never a file in a repo>",
                   "CLOUDFLARE_ACCOUNT_ID": account_id},
           "config_path": "~/.config/sdlc/artefacts.yaml (or $SDLC_ARTEFACTS_CONFIG)",
           "config": yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True),
           "then": "on the agent's machine: artefacts.py --json setup agent --check (add --yes to also write, read "
                   "back and delete a test object outside _v/)",
           "thumbnails": "the agent makes them as it publishes if it has a browser: a chrome-headless-shell ("
                         + HEADLESS_HOW + "). Without one it publishes without them; fill them in later from a "
                         "machine with one: artefacts.py thumb fill --published",
           "can": "publish, republish, move, tag, unpublish, delete and restore artefacts; update the viewer",
           "cannot": "deploy the Worker, change Cloudflare Access, DNS or anything outside R2; make sign-in links or "
                     "shares (those need the signing key, kept on the owner's machine); delete a kept version "
                     "(_v/ is locked)",
           "note": "everything it publishes is kept for good (the lock on _v/). Delete the token on the same page "
                   "to end its access"}
    if export:
        dest = Path(export).expanduser()
        if dest.exists():
            raise Fail(f"{dest} exists: give a new path (never overwrite a config)")
        save_yaml(dest, cfg)
        out["exported"] = str(dest)
    return out


HEADLESS_HOW = ("npx @puppeteer/browsers install chrome-headless-shell@stable (or npx playwright install "
                "chromium-headless-shell); SDLC_CHROME names one elsewhere")


def thumbs_check(checks: list[dict], make: bool) -> None:
    """Advisory: can this machine make thumbnails? Publishing works without; the viewer shows a kind's icon until
    someone with a browser runs `thumb fill --published`. With `make`, a test thumbnail is taken."""
    def add(ok: bool, detail: str) -> None:
        checks.append({"check": "thumbnails", "ok": ok, "advisory": True, "detail": detail})
    if not thumbs_on():
        return add(False, "turned off (SDLC_ARTEFACTS_THUMBS=0): publishes go up without thumbnails")
    chrome = find_chrome()
    if not chrome:
        return add(False, f"no browser here, so publishes go up without thumbnails: install a headless shell, {HEADLESS_HOW}")
    shell = "headless-shell" in Path(chrome).name or chrome == os.environ.get("SDLC_CHROME")
    what = f"{chrome}" + ("" if shell else " (a full browser: a chrome-headless-shell is preferred, " + HEADLESS_HOW + ")")
    if not make:
        return add(True, what + "; add --yes to take a test thumbnail")
    try:
        made = make_thumbnails({"index.html": b"<!doctype html><title>t</title><h1>sdlc thumbnail check</h1>"}, "html")
    except Exception as e:  # noqa: BLE001 — reported, never raised: the check goes on
        made, err = None, str(e)
    else:
        err = ""
    add(bool(made), what + (": took a test thumbnail" if made else f": it couldn't take a test thumbnail{' (' + err + ')' if err else ''}"))


def agent_check(target: str | None, yes: bool) -> dict:
    """On the agent's machine: can it publish to the target?"""
    checks: list[dict] = []

    def add(what: str, ok: bool, detail: str) -> bool:
        checks.append({"check": what, "ok": ok, "detail": detail})
        return ok

    def done(next_: str | None = None) -> dict:
        ok = all(c["ok"] for c in checks if not c.get("advisory"))
        return {"step": "agent", "check": True, "ok": ok, "checks": checks,
                **({"next": next_} if next_ and not ok else {})}
    try:
        name, t, _ucfg = _target_cfg(target)
    except Fail:
        add("target", False, f"no target in {user_config_path()}")
        return done("save the config the owner's `setup agent` gave you there (or pass --target)")
    add("target", True, f"{name}: {t.get('bucket')} on {t.get('host')}")
    if t["backend"] == "dir":
        add("credentials", True, "a folder target needs none")
        return done()
    if not shutil.which("wrangler"):
        add("wrangler", False, "not on PATH")
        return done("install it: brew install cloudflare-wrangler, or npm i -g wrangler")
    add("wrangler", True, shutil.which("wrangler"))
    env_tok, env_acct = os.environ.get("CLOUDFLARE_API_TOKEN"), os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    if env_tok:  # asked of Cloudflare directly: an R2-only token may not satisfy `wrangler whoami`
        if not env_acct:
            add("credentials", False, "CLOUDFLARE_API_TOKEN is set but CLOUDFLARE_ACCOUNT_ID isn't (R2 needs both)")
            return done("set CLOUDFLARE_ACCOUNT_ID to the id the owner's `setup agent` gave")
        status = None
        for path in (f"/accounts/{env_acct}/tokens/verify", "/user/tokens/verify"):  # an account's token, or a user's
            try:
                status = (cf_api(env_tok, "GET", path) or {}).get("status")
                break
            except Fail:
                continue
        if not add("credentials", status == "active", f"an API token (CLOUDFLARE_API_TOKEN), account {env_acct}: "
                   + ("active" if status == "active" else f"Cloudflare refused it ({status or 'wrong, expired or deleted'})")):
            return done("ask the owner for a new token (`setup agent` on their machine)")
    else:
        proc = run("wrangler", "whoami", "--json", check=False)
        try:
            who = json.loads(proc.stdout)
        except ValueError:
            who = {}
        if not add("credentials", bool(who.get("loggedIn")),
                   f"wrangler's own login ({who.get('authType') or 'OAuth'}; {who.get('email') or 'no email'}): full "
                   "account access. An agent should use an R2-only token instead (the owner's `setup agent`)"
                   if who.get("loggedIn") else "none: no CLOUDFLARE_API_TOKEN, and wrangler isn't logged in"):
            return done("set CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID as the owner's `setup agent` says")
    b = backend(t)
    try:
        v = b.get("_viewer/version.json")
        add("read", True, "read the bucket: the viewer's version.json" if v else "read the bucket (no viewer on it yet)")
    except Fail as e:
        add("read", False, f"can't read {t['bucket']}: {e}")
        return done("the token needs Workers R2 Storage: Edit on this account")
    thumbs_check(checks, yes)
    if not yes:
        add("write", True, "not tried: add --yes to write, read back and delete _sdlc/check-<random>/index.html")
        return done()
    k = f"_sdlc/check-{secrets.token_hex(4)}/index.html"
    body = f"<!doctype html><p>sdlc agent check {now()}</p>\n".encode()
    try:
        b.put(k, body, "text/html; charset=utf-8")
        back = b.get(k)
        b.delete(k)
        add("write", back == body, f"wrote, read back and deleted {k}" if back == body else f"{k} read back differently")
    except Fail as e:
        add("write", False, f"can't write {t['bucket']}: {e}")
        return done("the token needs Workers R2 Storage: Edit (not Read) on this account")
    return done()


def setup_status(target: str | None) -> dict:
    ucfg = load_yaml(user_config_path())
    targets = ucfg.get("targets") or {}
    name = target or ucfg.get("default")
    if not name or name not in targets:
        return {"config": str(user_config_path()), "target": None, "complete": False,
                "next": "setup target --name artefacts --backend cloudflare-r2 --bucket <bucket> --host <host>"}
    t = targets[name]
    verified = t.get("verified") or {}
    steps = SETUP_ORDER if t["backend"] == "cloudflare-r2" else ()
    todo = [s for s in steps if s not in verified]
    return {"config": str(user_config_path()), "target": name, "backend": t["backend"],
            "layout": t.get("layout"), "verified": verified, "complete": not todo,
            "people": bool((t.get("sso") or {}).get("share_aud")), "push": bool(t.get("push")),
            "next": f"setup {todo[0]}" if todo else None}


# ----------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="artefacts.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("-C", "--repo", type=Path, default=Path.cwd(), help="a directory in the repo (default: cwd)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("setup")
    s.add_argument("step", choices=["status", "target", *SETUP_ORDER, "sso", "people", "push", "agent"])
    s.add_argument("--check", action="store_true", help="agent: on the agent's machine, prove it can publish")
    s.add_argument("--export", metavar="FILE", help="agent: also write the agent's config to FILE (a new file)")
    s.add_argument("--off", action="store_true", help="push: turn banners off (the Worker's schedule removed)")
    s.add_argument("--target")
    s.add_argument("--yes", action="store_true", help="carry out the outward-facing action the step proposed")
    s.add_argument("--confirmed", action="store_true", help="index: the user saw the probe page in a browser")
    s.add_argument("--name")
    s.add_argument("--backend", choices=list(BACKENDS))
    s.add_argument("--bucket")
    s.add_argument("--host")
    s.add_argument("--path")
    s.add_argument("--layout")
    s.add_argument("--zone-id")
    s.add_argument("--default", action="store_true")
    s.add_argument("--team", help="sso: your Cloudflare Access team domain (<team>.cloudflareaccess.com)")
    s.add_argument("--aud", help="sso: the Access application's Audience (AUD) tag")
    s.add_argument("--email", help="sso: who may sign in (default: your Cloudflare login's email)")
    s.add_argument("--account", help="sso: the Cloudflare account (id or name), if you have several")
    s.add_argument("--how", action="store_true", help="sso: the dashboard steps, to do it by hand")

    s = sub.add_parser("push", help="Web Push banners (024): the devices they go to")
    s.add_argument("what", choices=["status"])
    s.add_argument("--target")

    s = sub.add_parser("init")
    s.add_argument("--project")
    s.add_argument("--group")
    s.add_argument("--target")

    s = sub.add_parser("new")
    s.add_argument("id")
    s.add_argument("--feature")
    s.add_argument("--kind", choices=KINDS, default="md")
    s.add_argument("--title")
    s.add_argument("--template", help="start from a page template: " + ", ".join(templates()))
    s = sub.add_parser("templates", help="the page templates new --template offers")
    s = sub.add_parser("restyle", help="take the project's current house style into a template artefact")
    s.add_argument("id")

    s = sub.add_parser("status")
    s.add_argument("--tag", action="append", help="only artefacts with this tag (repeat: all of them)")
    sub.add_parser("link")
    s = sub.add_parser("tag", help="add tags to an artefact (or --remove them)")
    s.add_argument("id")
    s.add_argument("tags", nargs="+")
    s.add_argument("--remove", action="store_true")
    sub.add_parser("tags", help="every tag in use, with its artefacts")
    s = sub.add_parser("title", help="show or set an artefact's title (its name in the viewer; shown at the next publish)")
    s.add_argument("id")
    s.add_argument("text", nargs="?")
    s = sub.add_parser("describe", help="show, set or clear an artefact's description (shown with it in the viewer)")
    s.add_argument("id")
    s.add_argument("text", nargs="?")
    s.add_argument("--clear", action="store_true")
    s = sub.add_parser("created", help="show or set when an artefact was created (the timeline places it there)")
    s.add_argument("id")
    s.add_argument("date", nargs="?", help="2026-11-03 or 2026-11-03T14:00:00+00:00; omit to show")
    s.add_argument("--auto", action="store_true", help="from git again: the commit that first added its files")
    s = sub.add_parser("signin", help="open a sign-in link for the private target in your browser")
    s.add_argument("--target")
    s.add_argument("--ttl", default="30d")
    s.add_argument("--print", dest="show", action="store_true", help="print the link instead of opening it")
    s = sub.add_parser("share", help="share one artefact, a folder, or everything: a recorded link that can be revoked",
                       description="Share an artefact (its id), a folder (--path: a repo folder of this project, or a "
                       "group/project address) or --everything, as a link anyone holding it can open until it expires. "
                       "Dry-run a folder share first and show the user what it lists. `shares` manages them.")
    s.add_argument("id", nargs="?", help="the artefact to share")
    s.add_argument("--path", help="a folder to share instead: what's published under it now, and later (unless --snapshot)")
    s.add_argument("--everything", action="store_true", help="everything on the target")
    s.add_argument("--hide", action="append", default=[], help="leave out an artefact or a folder (repeatable)")
    s.add_argument("--snapshot", action="store_true", help="only what's there now; later publishes stay out")
    s.add_argument("--versions", action="store_true", help="also show earlier versions (default: the current one)")
    s.add_argument("--label", help="a name for it in `shares` and the panel")
    s.add_argument("--ttl", help="how long it lasts: 12h, 7d, 4w (at most 90d); a people share (--to) defaults to 30d and "
                   "may say never")
    s.add_argument("--to", action="append", help="only these people (emails; repeat, or comma-separated): each signs in "
                   "with a code emailed to them")
    s.add_argument("--slides", metavar="SHOW", help="a slide show instead (its id, c_…, or exact title): its published "
                   "slides in order, following later edits unless --snapshot")
    s.add_argument("--dry-run", action="store_true", help="list what it would show; share nothing")
    s.add_argument("--target")
    s = sub.add_parser("slides", help="the owner's slide shows on the target, made in the viewer: list, show (read-only)")
    s.add_argument("action", nargs="?", default="list", choices=["list", "show"])
    s.add_argument("ref", nargs="?", help="for show: the slide show's id (c_…) or exact title")
    s.add_argument("--target")
    s.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="machine-readable output")
    s = sub.add_parser("shares", help="list and manage shares: show, hide, unhide, extend, link, relink, revoke, delete, log")
    s.add_argument("action", nargs="?", default="list",
                   choices=["list", "show", "hide", "unhide", "extend", "link", "relink", "revoke", "delete", "log",
                            "invite", "uninvite"])
    s.add_argument("sid", nargs="?", help="the share's id (s_…)")
    s.add_argument("refs", nargs="*", help="for hide/unhide: artefact ids, addresses or folders; for invite/uninvite: emails")
    s.add_argument("--ttl", help="for extend: how long from now (at most 90d; a people share may say never)")
    s.add_argument("--purge-log", action="store_true", help="for delete: also remove its access log")
    s.add_argument("--limit", type=int, default=50, help="for log: how many entries, newest first (default 50)")
    s.add_argument("--target")
    s = sub.add_parser("serve", help="serve a dir target over http so its viewer works (local trials)")
    s.add_argument("--target")
    s.add_argument("--port", type=int)
    s = sub.add_parser("delete", help="take an artefact off the site and out of the registry; it shows in the "
                       "viewer's Deleted area, versions kept, until `restore` (files in git are left alone)")
    s.add_argument("id")
    s.add_argument("--target")
    s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("feed", help="this project's feed: its newest events (what the viewer's Feed shows)",
                       description="Show this project's newest events. --rebuild makes the feed again from the records, "
                       "which don't keep tag and description changes, rollbacks, or earlier removals and republishes: "
                       "always run it with --dry-run first and ask the user. The replaced feed is kept; --undo puts it back.")
    s.add_argument("--target", help="the target to read (default: the repo's)")
    s.add_argument("--rebuild", action="store_true", help="make the feed again from the records (lossy: dry-run it first)")
    s.add_argument("--dry-run", action="store_true", help="say what a rebuild or undo would do: what it keeps and drops")
    s.add_argument("--yes", action="store_true", help="let a rebuild drop events the records can't make again (the user's yes)")
    s.add_argument("--undo", action="store_true", help="put back the feed the last rebuild replaced")
    s.add_argument("-n", "--limit", type=int, default=20, help="how many events to show (default 20)")
    s = sub.add_parser("thumb", help="thumbnails: fill in what published versions are missing")
    s.add_argument("action", choices=["fill"], help="fill: make missing sizes and dark copies (no new version)")
    s.add_argument("id", nargs="?", help="one artefact (default: all with --all)")
    s.add_argument("--all", action="store_true", help="every artefact in this repo")
    s.add_argument("--versions", action="store_true", help="older versions too, from the files kept in the bucket")
    s.add_argument("--redo", action="store_true", help="make every thumbnail again, those already made included")
    s.add_argument("--published", action="store_true",
                   help="every artefact on the target, every project (from the bucket; no repo needed)")
    s.add_argument("--dry-run", action="store_true", help="list what would be made")
    s.add_argument("--target", help="the target to fill (default: the repo's)")
    s = sub.add_parser("site", help="the public site (GitHub Pages): list what's on it, build it, preview it",
                       description="A static, read-only site of the artefacts artefacts/site.yaml chooses, with every "
                       "version the publish log records: `list` says what goes on it, `build` makes it in --into (default "
                       "_site/), `preview` builds and serves it under /<project>/ as GitHub Pages will.")
    s.add_argument("action", choices=["list", "build", "preview"])
    s.add_argument("--into", help="build: the folder (default _site/; emptied first if a site build made it)")
    s.add_argument("--port", type=int, help="preview: the port (default 8792)")
    s = sub.add_parser("restore", help="bring a deleted artefact back into the registry (unpublished)")
    s.add_argument("ref", help="its id, or its address")
    s.add_argument("--target")
    for name in ("publish", "versions", "unpublish", "open"):
        s = sub.add_parser(name)
        s.add_argument("id", nargs="?" if name in ("open", "publish") else None)
        s.add_argument("--target")
        if name == "publish":
            s.add_argument("--dry-run", action="store_true")
            s.add_argument("--all", action="store_true", help="every artefact, one at a time")
            s.add_argument("--changed", action="store_true", help="only those changed or moved since their last publish")
            s.add_argument("--tag", action="append", help="with --all/--changed: only artefacts with this tag")
            s.add_argument("--include-new", action="store_true",
                           help="with --changed: also those never published (left out otherwise)")
            s.add_argument("--preview", action="store_true",
                           help="with --dry-run: build into a temp folder and serve it on localhost (nothing published)")
            s.add_argument("--port", type=int, help="the preview's port (default: a free one)")
            s.add_argument("--into", help="with --preview: keep the copy in this folder (emptied first)")
            s.add_argument("--dev", action="store_true",
                           help="with --preview: link the copy's viewer to its source, so viewer edits show on a reload")
    s = sub.add_parser("adopt", help="register pages where they live in feature folders (no copy); safe to repeat")
    s.add_argument("paths", nargs="*", help="pages or folders (repo paths, or paths under changes/)")
    s.add_argument("--from-index", help="a file listing page paths, e.g. changes/000-INDEX/ARTEFACTS.md")
    s.add_argument("--all-features", action="store_true", help="every page in every feature folder")
    s.add_argument("--tag", action="append", help="tag what it adds")
    s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("publish-file", help="publish a file or folder that isn't in a git repo (044)")
    s.add_argument("path", help="a page (.html), Markdown (.md), a PDF, or a folder of them")
    s.add_argument("--id", help="its id (default: from its name; the same path keeps its id)")
    s.add_argument("--title")
    s.add_argument("--tag", action="append", default=[])
    s.add_argument("--description")
    s.add_argument("--group", help="the group it's published under (first use only; default: this repo's, else the target's name)")
    s.add_argument("--target")
    s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("check", help="is each artefact self-contained? (markup, then the page loaded in Chrome)")
    s.add_argument("id", nargs="?", help="an artefact, or a page or folder in the repo (registered or not)")
    s.add_argument("--target")
    s.add_argument("--no-load", action="store_true", help="skip loading the pages in headless Chrome")
    s.add_argument("--tag", action="append", help="only artefacts with this tag")
    s = sub.add_parser("vendor", help="copy what a page loads from outside itself into _deps/ beside it, pinned")
    s.add_argument("path", nargs="+", help="pages, or folders of pages")
    s.add_argument("--allow-large", action="store_true", help=f"copy a folder over {VENDOR_CAP // 2**20} MB")
    s.add_argument("--npm", action="append", default=[], metavar="REF=PKG@X.Y.Z[/FILE]",
                   help="copy an npm package's module in for the reference REF (node_modules, else the registry)")
    s.add_argument("--commit", help="the commit to snapshot (default: the source repo's last commit on or "
                                    "before the page's own)")
    s.add_argument("--map", action="append", default=[], metavar="OLD=NEW",
                   help="read a path the page names from another place (a moved or renamed repo or folder)")
    s.add_argument("--no-load", action="store_true", help="skip loading the pages to find what they fetch")
    s.add_argument("--refresh", action="store_true",
                   help="fetch outside URLs again even when snapshot.json already has their copies")
    s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("viewer", help="update a target's viewer pages only (after a viewer-only change)")
    s.add_argument("--target")
    s.add_argument("--dry-run", action="store_true")
    s.add_argument("--force", action="store_true", help="replace the target's viewer even if it was built later")
    s = sub.add_parser("search", help="find artefacts by what they say (and their details): this repo, or --published")
    s.add_argument("query", help='the words, every one must match; as in the viewer, name:, tag: (#x), folder:, kind:, '
                   'text:, desc:, file:, feature:, commit:, is:unpublished, after:/before: YYYY-MM-DD, "a phrase", -leave-out')
    s.add_argument("--published", action="store_true", help="search everything published to the target, every project")
    s.add_argument("--target")
    s.add_argument("--limit", type=int, default=20)
    s = sub.add_parser("worker", help="redeploy the Worker that serves a target with this pack's code (after a Worker change)")
    s.add_argument("--target")
    s.add_argument("--zone", help="the Cloudflare zone (default: the host's last two labels)")
    s.add_argument("--yes", action="store_true", help="deploy (without it: say what it would do)")
    s = sub.add_parser("urls", help="every artefact's URL, by id and by repo path")
    s.add_argument("--target")
    s.add_argument("--tag", action="append", help="only artefacts with this tag")
    s = sub.add_parser("rollback")
    s.add_argument("id")
    s.add_argument("commit")
    s.add_argument("--target")

    a = ap.parse_args(argv)
    try:
        out = dispatch(a)
    except KeyboardInterrupt:  # Ctrl-C, or SIGTERM / SIGHUP during a preview (040): stopped, cleaned up
        print("stopped", file=sys.stderr)
        return 130
    except Fail as exc:
        push_flush()  # what was recorded before the failure still gets its banner
        if a.json:
            print(json.dumps({"ok": False, "error": str(exc)}))
        else:
            print(f"✗ {exc}", file=sys.stderr)
        return 1
    note = push_flush()
    if note and isinstance(out, dict):
        out["push"] = note
    if a.json:
        print(json.dumps(out, indent=1, default=str))
    else:
        show(out)
    if isinstance(out, dict) and out.get("ok") is False:
        return 1 if "failed" in out else 2  # a batch with failures; or a setup step that needs the user
    return 0


def dispatch(a):
    if a.cmd == "setup":
        if a.step == "target":
            if not (a.name and a.backend):
                raise Fail("setup target needs --name and --backend")
            return setup_target(a.name, a.backend, a.bucket, a.host, a.path, a.layout, a.default)
        if a.step == "agent":
            return setup_agent(a.target, a.account, a.check, a.yes, a.export)
        return setup_step(a.step, a.target, a.yes, a.zone_id, a.confirmed, a.team, a.aud, a.email, a.account, a.how, a.off)
    if a.cmd == "signin":
        return signin(a.target, a.ttl, a.show)
    if a.cmd == "viewer":
        return viewer(a.target, a.dry_run, a.force)
    if a.cmd == "worker":
        return worker(a.target, a.yes, a.zone)
    if a.cmd == "push":
        return push_status(a.target)
    if a.cmd == "search" and a.published:
        return search(Repo(a.repo), a.query, True, a.target, a.limit)
    if a.cmd == "thumb" and a.published:
        return thumb_fill(None, None, a.versions, a.target, a.dry_run, a.redo, published=True)
    if a.cmd == "publish-file":
        return publish_file(a.path, a.id, a.title, a.tag, a.description, a.target, a.group, a.dry_run)
    if a.cmd == "check" and a.id and run("git", "-C", str(a.repo), "rev-parse", "--show-toplevel", check=False).returncode:
        return check_loose(str(a.repo / a.id), a.target, not a.no_load)  # outside a repo: a loose page (044)
    repo = Repo(ledger_root(a.repo))
    if a.cmd == "share":
        return share(repo, a.id, a.ttl, a.target, a.path, a.everything, a.versions, a.label, a.hide, a.snapshot, a.dry_run,
                     a.to, a.slides)
    if a.cmd == "site":
        if a.action == "list":
            return site_list(repo)
        if a.action == "build":
            return site_build(repo, a.into)
        return site_preview(repo, a.port)
    if a.cmd == "slides":
        return slide_shows(repo, a.action, a.ref, a.target)
    if a.cmd == "shares":
        return shares(repo, a.action, a.sid, a.refs, a.ttl, a.target, a.purge_log, a.limit)
    if a.cmd == "init":
        return init(repo, a.project, a.group, a.target)
    if a.cmd == "new":
        return new(repo, a.id, a.feature, a.kind, a.title, a.template)
    if a.cmd == "templates":
        return {"templates": templates(), "house": [str((repo.dir / n).relative_to(repo.root)) for n in HOUSE_FILES],
                "next": "new <id> --template <name>"}
    if a.cmd == "restyle":
        return restyle(repo, a.id)
    if a.cmd == "status":
        return status(repo, a.tag)
    if a.cmd == "tag":
        return tag(repo, a.id, a.tags, a.remove)
    if a.cmd == "tags":
        return tag_list(repo)
    if a.cmd == "title":
        return retitle(repo, a.id, a.text)
    if a.cmd == "describe":
        return describe(repo, a.id, a.text, a.clear)
    if a.cmd == "created":
        return created(repo, a.id, a.date, a.auto)
    if a.cmd == "search":
        return search(repo, a.query, False, a.target, a.limit)
    if a.cmd == "link":
        return link(repo)
    if a.cmd == "publish":
        if a.preview:
            if not a.dry_run:
                raise Fail("--preview goes with --dry-run: publish --all --dry-run --preview")
            if a.changed:
                raise Fail("--preview shows every artefact: use --all or an id, not --changed")
            return preview(repo, a.id, a.target, a.port, into=a.into, dev=a.dev)
        if a.all or a.changed:
            if a.id:
                raise Fail("give an id, or --all / --changed, not both")
            return publish_many(repo, a.changed, a.target, a.dry_run, a.tag, a.include_new)
        if not a.id:
            raise Fail("publish which? give an id, or --all / --changed")
        return publish(repo, a.id, a.target, a.dry_run)
    if a.cmd == "adopt":
        if not (a.paths or a.from_index or a.all_features):
            raise Fail("adopt what? give paths, --from-index FILE or --all-features")
        return adopt(repo, a.paths, a.from_index, a.all_features, a.dry_run, a.tag)
    if a.cmd == "urls":
        return urls(repo, a.target, a.tag)
    if a.cmd == "check":
        return check(repo, a.id, a.target, not a.no_load, a.tag)
    if a.cmd == "vendor":
        return vendor(repo, a.path[0] if len(a.path) == 1 else a.path, a.commit, a.map, a.dry_run, not a.no_load,
                      a.allow_large, a.npm, a.refresh)
    if a.cmd == "versions":
        return versions(repo, a.id, a.target)
    if a.cmd == "rollback":
        return rollback(repo, a.id, a.commit, a.target)
    if a.cmd == "thumb":
        if not a.id and not a.all:
            raise Fail("name an artefact, or --all (this repo's), or --published (every project on the target)")
        return thumb_fill(repo, a.id, a.versions, a.target, a.dry_run, a.redo)
    if a.cmd == "unpublish":
        return unpublish(repo, a.id, a.target)
    if a.cmd == "delete":
        return delete(repo, a.id, a.target, a.dry_run)
    if a.cmd == "restore":
        return restore(repo, a.ref, a.target)
    if a.cmd == "feed":
        return feed(repo, a.target, a.rebuild, a.dry_run, a.limit, a.yes, a.undo)
    if a.cmd == "serve":
        return serve(a.target, a.port)
    if a.cmd == "open":
        cfg = repo.config()
        _, tcfg = target_for(cfg, a.target)
        if a.id:
            *_, addr = resolve(repo, a.id, a.target)
        else:
            addr = address((tcfg.get("layout") or DEFAULT_LAYOUT).split("{id}")[0].rstrip("/") or "",
                           {"project": cfg.get("project"), "group": cfg.get("group")})
        target_url = url_for(tcfg, addr, viewer=True)
        if sys.platform == "darwin" and target_url.startswith("http"):
            subprocess.run(["open", target_url], check=False)
        return {"url": target_url}
    raise Fail(f"unknown command {a.cmd}")


def show(out) -> None:
    if isinstance(out, list):
        for row in out:
            print("  ".join(f"{k}={v}" for k, v in row.items() if v is not None))
        if not out:
            print("no artefacts yet — `artefacts.py new <id>`")
        return
    if isinstance(out, dict):
        for k, v in out.items():
            if isinstance(v, (list, dict)) and k not in ("files",):
                print(f"{k}:")
                for item in (v if isinstance(v, list) else v.items()):
                    print(f"  {item}")
            else:
                print(f"{k}: {v}")


if __name__ == "__main__":
    sys.exit(main())
