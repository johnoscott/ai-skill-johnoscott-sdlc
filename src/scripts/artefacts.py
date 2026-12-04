#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6", "markdown-it-py>=3"]
# ///
"""artefacts — publish files under source control to storage you own, with every version kept.

An artefact is a file or folder in the repo's ``artefacts/`` directory. It is published from a
commit, to a *target* (a bucket you own), and every version stays in the bucket, browsable through
a static viewer at ``<node>/_/`` on every level of the layout.

    artefacts.py setup status [--json]           what is configured and verified, and the next step
    artefacts.py setup target --name N --backend cloudflare-r2 --bucket B --host H [--layout L]
    artefacts.py setup bucket|domain|access|retention|smoke [--yes]
    artefacts.py init [--project P] [--group G]  this repo: artefacts/ and artefacts.yaml
    artefacts.py new ID [--feature NNN] [--kind md|html|pdf] [--title T]
    artefacts.py status                          every artefact: committed? published? links?
    artefacts.py publish ID [--target T] [--dry-run]
    artefacts.py versions ID                     the versions held in the bucket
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
import hashlib
import json
import mimetypes
import os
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
from dataclasses import dataclass
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
VIEWER_SRC = HERE / "artefacts_viewer"
DEFAULT_LAYOUT = "{group}/{project}/{id}"
PLACEHOLDERS = {"group", "project", "id", "feature", "year"}
ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
KINDS = ("html", "md", "pdf")


class Fail(RuntimeError):
    """A problem to report to the user (exit 1), never a traceback."""


def now() -> str:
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


def ledger_root(start: Path) -> Path:
    """The workspace root when there is one above (it holds the ledger), else the git repo."""
    top = git_root(start)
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

    def append_log(self, entry: dict) -> None:
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\n")


def target_for(repo_cfg: dict | None, name: str | None) -> tuple[str, dict]:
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


class R2Backend:
    """Cloudflare R2 through the wrangler CLI and the user's own wrangler login."""

    def __init__(self, cfg: dict):
        self.bucket = cfg["bucket"]

    def _obj(self, key: str) -> str:
        return f"{self.bucket}/{key}"

    def put(self, key: str, data: bytes, ctype: str) -> None:
        with tempfile.NamedTemporaryFile(delete=False) as fh:
            fh.write(data)
        try:
            run("wrangler", "r2", "object", "put", self._obj(key), "--file", fh.name,
                "--content-type", ctype, "--remote")
        finally:
            os.unlink(fh.name)

    def get(self, key: str) -> bytes | None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "obj"
            proc = run("wrangler", "r2", "object", "get", self._obj(key), "--file", str(out), "--remote",
                       check=False)
            if proc.returncode != 0:
                text = (proc.stderr + proc.stdout).lower()
                if "not found" in text or "does not exist" in text or "no such" in text:
                    return None
                raise Fail(f"reading {key} from R2 failed: {text.strip().splitlines()[-1:]}")
            return out.read_bytes() if out.exists() else None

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


def viewer_version() -> str:
    files = {p.name: p.read_bytes() for p in sorted(VIEWER_SRC.glob("*")) if p.is_file()}
    return tree_hash(files)[:12] if files else "0"


def stub_html(path: str, *, at_root_page: bool = False) -> bytes:
    """A node's viewer page. ``at_root_page``: the page served at the target's root URL (``/``),
    which shows the root node without the ``/_/`` in its address."""
    if at_root_page:
        root, index = "./", "_/index.json"
    else:
        root, index = "../" * (len([p for p in path.split("/") if p]) + 1), "index.json"  # segments + "_"
    v = viewer_version()
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><title>Artefacts</title>'
            f'<link rel="stylesheet" href="{root}_viewer/app.css?v={v}"></head>'
            f'<body><div id="app" data-root="{root}" data-path="{_esc(path)}" data-index="{index}"></div>'
            f'<script src="{root}_viewer/app.js?v={v}"></script></body></html>\n').encode()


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


def ensure_viewer(b) -> None:
    files = {p.name: p.read_bytes() for p in sorted(VIEWER_SRC.glob("*")) if p.is_file()}
    if not files:
        return
    version = tree_hash(files)
    current = read_json(b, "_viewer/version.json")
    if current and current.get("sha256") == version:
        return
    for name, data in files.items():
        b.put(key("_viewer", name), data, ctype(name))
    b.put("_viewer/version.json", json.dumps({"sha256": version, "at": now()}).encode(), "application/json")


def put_tree(b, prefix: str, files: dict[str, bytes]) -> None:
    for name, data in sorted(files.items()):
        b.put(key(prefix, name), data, ctype(name))


# ----------------------------------------------------------------- operations


# ----------------------------------------------------------------- thumbnails and types

CHROME_PATHS = ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Chromium.app/Contents/MacOS/Chromium",
                "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")


def find_chrome() -> str | None:
    if os.environ.get("SDLC_CHROME"):
        return os.environ["SDLC_CHROME"]
    for path in CHROME_PATHS:
        if Path(path).exists():
            return path
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome", "microsoft-edge"):
        if shutil.which(name):
            return shutil.which(name)
    return None


def make_thumbnail(files: dict[str, bytes], kind: str) -> bytes | None:
    """A 600x400 PNG of the page (headless Chrome), or of a PDF's first page (macOS Quick Look).
    None when neither is available: the viewer shows a document-type icon instead."""
    if os.environ.get("SDLC_ARTEFACTS_THUMBS") == "0":
        return None
    with tempfile.TemporaryDirectory() as tmp:
        site = Path(tmp) / "site"
        for name, data in files.items():
            (site / name).parent.mkdir(parents=True, exist_ok=True)
            (site / name).write_bytes(data)
        out = Path(tmp) / "thumb.png"
        try:
            pdf = next((n for n in files if n.endswith(".pdf")), None)
            if kind == "pdf" and pdf and shutil.which("qlmanage"):
                subprocess.run(["qlmanage", "-t", "-s", "600", "-o", tmp, str(site / pdf)],
                               capture_output=True, timeout=60)
                made = Path(tmp) / (Path(pdf).name + ".png")
                return made.read_bytes() if made.is_file() else None
            chrome = find_chrome()
            if not chrome:
                return None
            subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                            f"--user-data-dir={tmp}/profile", "--window-size=1200,800",
                            "--force-device-scale-factor=0.5", "--virtual-time-budget=3000",
                            f"--screenshot={out}", (site / "index.html").as_uri()],
                           capture_output=True, timeout=90)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return out.read_bytes() if out.is_file() and out.stat().st_size else None


def main_file(src: Path, kind: str, root: Path) -> str:
    """The file the artefact is written in, as the repo has it (shown with its suffix in the viewer)."""
    if src.is_file():
        return str(src.relative_to(root))
    for name in ("index.md", "index.html") if kind != "pdf" else ():
        if (src / name).is_file():
            return str((src / name).relative_to(root))
    hit = next(iter(sorted(src.glob("*.pdf" if kind == "pdf" else "*.*"))), None)
    return str(hit.relative_to(root)) if hit else str(src.relative_to(root))


def thumb_key(addr: str, commit: str) -> str:
    return key(addr, "_", "thumbs", f"{commit}.png")


def resolve(repo: Repo, aid: str, target: str | None = None):
    cfg = repo.config()
    art = repo.artefact(aid)
    tname, tcfg = target_for(cfg, target)
    src = repo.root / art.get("source", f"artefacts/{aid}")
    first = next((e for e in repo.log() if e.get("id") == aid and e.get("action") == "publish"), None)
    year = (first or {}).get("at", now())[:4]
    values = {"project": cfg.get("project"), "group": cfg.get("group"), "id": aid,
              "feature": art.get("feature"), "year": year}
    addr = address(tcfg.get("layout") or DEFAULT_LAYOUT, values)
    return cfg, art, tname, tcfg, src, addr


def publish(repo: Repo, aid: str, target: str | None = None, dry_run: bool = False, by: str = "") -> dict:
    cfg, art, tname, tcfg, src, addr = resolve(repo, aid, target)
    commit = require_committed(repo.root, src)
    kind = art.get("kind") or detect_kind(src)
    title = art.get("title") or aid
    files = build_tree(repo.root, src, kind, title)
    digest = tree_hash(files)
    b = backend(tcfg)
    meta = read_json(b, node_key(addr)) or {"schema": 1, "kind": "artefact", "path": addr, "id": aid,
                                            "versions": [], "files": []}
    result = {"id": aid, "target": tname, "address": addr, "commit": commit, "sha256": digest,
              "url": url_for(tcfg, addr)}
    source = main_file(src, kind, repo.root)
    if meta.get("current") and meta.get("sha256") == digest and not meta.get("unpublished"):
        if dry_run or (meta.get("thumb") and meta.get("source")):
            ensure_viewer(b)
            return {**result, "action": "unchanged"}
        # same content, published before thumbnails and types existed: add them, change nothing else
        cur = meta["current"]
        thumb = make_thumbnail(files, kind)
        if thumb:
            b.put(thumb_key(addr, cur), thumb, "image/png")
            meta["thumb"] = thumb_key(addr, cur)
            for v in meta["versions"]:
                if v["commit"] == cur:
                    v["thumb"] = meta["thumb"]
        meta["source"] = source
        write_node(b, addr, meta)
        update_parents(b, addr, {"kind": "artefact", "title": meta.get("title", title), "updated": meta["updated"],
                                 "current": cur, "unpublished": False, "feature": art.get("feature"),
                                 "type": kind, "source": source, "thumb": meta.get("thumb")})
        ensure_viewer(b)
        return {**result, "action": "unchanged", "added": "thumbnail" if thumb else "type"}
    if dry_run:
        return {**result, "action": "would-publish", "files": sorted(files)}

    known = {v["commit"]: v for v in meta["versions"]}
    if commit not in known:
        put_tree(b, key("_v", addr, commit), files)  # versions are written once (the bucket lock keeps them)
    for stale in set(meta.get("files", [])) - set(files):
        b.delete(key(addr, stale))
    put_tree(b, addr, files)

    subject = run("git", "-C", str(repo.root), "log", "-1", "--format=%s", commit).stdout.strip()
    at = now()
    thumb = known.get(commit, {}).get("thumb")
    if not thumb:
        png = make_thumbnail(files, kind)
        if png:
            thumb = thumb_key(addr, commit)
            b.put(thumb, png, "image/png")
    version = {"commit": commit, "subject": subject, "sha256": digest, "at": at, "by": by or os.environ.get("SDLC_AGENT", "cli"),
               "files": sorted(files), "size": sum(len(v) for v in files.values()), "thumb": thumb}
    if commit not in known:
        meta["versions"].append(version)
    meta.update({"title": title, "artefact_kind": kind, "feature": art.get("feature"), "project": cfg.get("project"),
                 "current": commit, "sha256": digest, "files": sorted(files), "updated": at, "unpublished": False,
                 "source": source, "thumb": thumb})
    write_node(b, addr, meta)
    update_parents(b, addr, {"kind": "artefact", "title": title, "updated": at, "current": commit,
                             "unpublished": False, "feature": art.get("feature"), "type": kind, "source": source,
                             "thumb": thumb})
    ensure_viewer(b)
    entry = {"id": aid, "action": "publish", "target": tname, "address": addr, "commit": commit,
             "content_sha256": digest, "at": at, "by": version["by"], "url": result["url"]}
    repo.append_log(entry)
    return {**result, "action": "published"}


def versions(repo: Repo, aid: str, target: str | None = None) -> dict:
    *_, tcfg, _src, addr = resolve(repo, aid, target)
    meta = read_json(backend(tcfg), node_key(addr))
    if not meta:
        raise Fail(f"{aid} has never been published to this target")
    base = (tcfg.get("base_url") or "").rstrip("/")
    for v in meta["versions"]:
        v["url"] = f"{base}/{key('_v', addr, v['commit'])}/" if base else key("_v", addr, v["commit"])
    return meta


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
    meta.update({"current": v["commit"], "sha256": v["sha256"], "files": v["files"], "updated": at, "unpublished": False,
                 "thumb": v.get("thumb")})
    write_node(b, addr, meta)
    update_parents(b, addr, {"kind": "artefact", "title": meta.get("title", aid), "updated": at,
                             "current": v["commit"], "unpublished": False, "thumb": v.get("thumb"),
                             "type": meta.get("artefact_kind"), "source": meta.get("source")})
    repo.append_log({"id": aid, "action": "rollback", "target": tname, "address": addr, "commit": v["commit"],
                     "content_sha256": v["sha256"], "at": at, "by": os.environ.get("SDLC_AGENT", "cli")})
    return {"id": aid, "action": "rolled-back", "commit": v["commit"], "url": url_for(tcfg, addr)}


def unpublish(repo: Repo, aid: str, target: str | None = None) -> dict:
    _cfg, _art, tname, tcfg, _src, addr = resolve(repo, aid, target)
    b = backend(tcfg)
    meta = read_json(b, node_key(addr))
    if not meta or meta.get("unpublished"):
        raise Fail(f"{aid} is not published on this target")
    for name in meta.get("files", []):
        b.delete(key(addr, name))
    at = now()
    meta.update({"current": None, "files": [], "updated": at, "unpublished": True})
    write_node(b, addr, meta)
    update_parents(b, addr, {"kind": "artefact", "title": meta.get("title", aid), "updated": at,
                             "current": None, "unpublished": True})
    repo.append_log({"id": aid, "action": "unpublish", "target": tname, "address": addr, "at": at,
                     "by": os.environ.get("SDLC_AGENT", "cli")})
    return {"id": aid, "action": "unpublished", "kept_versions": len(meta["versions"])}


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


STARTERS = {
    "md": ("index.md", "# {title}\n\nWrite here. Commit, then `/sdlc:artefacts publish {id}`.\n"),
    "html": ("index.html", "<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
                           "<title>{title}</title></head>\n<body><h1>{title}</h1></body></html>\n"),
}


def feature_dir(root: Path, feature: str) -> Path | None:
    hits = sorted((root / "changes").glob(f"{feature}-*")) if (root / "changes").is_dir() else []
    return hits[0] if hits else None


def new(repo: Repo, aid: str, feature: str | None, kind: str, title: str | None) -> dict:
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
    entry = {"title": title or aid.replace("-", " ").capitalize(), "source": f"artefacts/{aid}", "kind": kind}
    if kind in STARTERS:
        name, text = STARTERS[kind]
        (folder / name).write_text(text.format(title=entry["title"], id=aid), encoding="utf-8")
    if feature:
        entry["feature"] = feature
    cfg["artefacts"][aid] = entry
    save_yaml(repo.config_path, cfg)
    linked = link(repo).get(aid)
    return {"id": aid, "folder": str(folder), "link": linked}


def link(repo: Repo) -> dict:
    """Each feature's view of its artefacts: changes/NNN-*/artefacts/<name> -> ../../../artefacts/<id>."""
    made = {}
    for aid, art in repo.config()["artefacts"].items():
        feature = art.get("feature")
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


def status(repo: Repo) -> list[dict]:
    cfg = repo.config()
    last: dict[str, dict] = {}
    for e in repo.log():
        last[e["id"]] = e
    rows = []
    for aid, art in cfg["artefacts"].items():
        src = repo.root / art.get("source", f"artefacts/{aid}")
        row = {"id": aid, "title": art.get("title", aid), "feature": art.get("feature")}
        try:
            commit = require_committed(repo.root, src)
            files = build_tree(repo.root, src, art.get("kind") or detect_kind(src), art.get("title") or aid)
            digest = tree_hash(files)
            row["state"] = "committed"
        except Fail as exc:
            row["state"], commit, digest = "uncommitted", None, None
            row["problem"] = str(exc).splitlines()[0]
        e = last.get(aid)
        if not e or e.get("action") == "unpublish":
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
    q = urllib.parse.urlencode({"t": mint(key, scope, seconds), **({"next": nxt} if nxt else {})})
    expires = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=seconds)).strftime("%Y-%m-%d %H:%M UTC")
    return {"url": f"{tcfg['base_url'].rstrip('/')}/_auth?{q}", "scope": scope or "(everything)", "expires": expires}


def signin(target: str | None, ttl: str, show: bool) -> dict:
    name, t, _ = _target_cfg(target)
    link = signed_link(name, t, "", ttl, "/")
    if sys.platform == "darwin" and not show:
        subprocess.run(["open", link["url"]], check=False)
        return {"opened": "a sign-in link in your browser", "expires": link["expires"]}
    return link


def share(repo: "Repo", aid: str, ttl: str, target: str | None) -> dict:
    _cfg, _art, tname, tcfg, _src, addr = resolve(repo, aid, target)
    return signed_link(tname, tcfg, addr, ttl)


WORKER_SRC = HERE / "artefacts_worker" / "index.js"


def worker_name(bucket: str) -> str:
    return "sdlc-artefacts-" + re.sub(r"[^a-z0-9-]", "-", bucket.lower())


def deploy_index_worker(bucket: str, host: str, zone_name: str) -> str:
    """Deploy the Worker that serves the bucket on its hostname (folder URLs → index.html)."""
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copy(WORKER_SRC, Path(tmp) / "index.js")
        (Path(tmp) / "wrangler.json").write_text(json.dumps({
            "name": worker_name(bucket), "main": "index.js", "compatibility_date": "2026-11-01",
            "workers_dev": False, "preview_urls": False,
            "routes": [{"pattern": f"{host}/*", "zone_name": zone_name}],
            "r2_buckets": [{"binding": "BUCKET", "bucket_name": bucket}],
        }, indent=1))
        run("wrangler", "deploy", "--config", str(Path(tmp) / "wrangler.json"), cwd=Path(tmp))
    return worker_name(bucket)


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
               confirmed: bool = False) -> dict:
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
        deploy_index_worker(bucket, host, zone_name)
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
        deploy_index_worker(bucket, host, zone or ".".join(host.split(".")[-2:]))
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
    print(f"serving {root} at http://localhost:{port}/_/  (Ctrl-C to stop)", file=sys.stderr)
    try:
        subprocess.run([sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1", "-d", str(root)],
                       check=False)
    except KeyboardInterrupt:
        pass
    return {"served": str(root), "port": port}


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
            "next": f"setup {todo[0]}" if todo else None}


# ----------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="artefacts.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("-C", "--repo", type=Path, default=Path.cwd(), help="a directory in the repo (default: cwd)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("setup")
    s.add_argument("step", choices=["status", "target", *SETUP_ORDER])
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

    s = sub.add_parser("init")
    s.add_argument("--project")
    s.add_argument("--group")
    s.add_argument("--target")

    s = sub.add_parser("new")
    s.add_argument("id")
    s.add_argument("--feature")
    s.add_argument("--kind", choices=KINDS, default="md")
    s.add_argument("--title")

    sub.add_parser("status")
    sub.add_parser("link")
    s = sub.add_parser("signin", help="open a sign-in link for the private target in your browser")
    s.add_argument("--target")
    s.add_argument("--ttl", default="30d")
    s.add_argument("--print", dest="show", action="store_true", help="print the link instead of opening it")
    s = sub.add_parser("share", help="a time-limited link to one artefact, for someone else")
    s.add_argument("id")
    s.add_argument("--ttl", default="7d")
    s.add_argument("--target")
    s = sub.add_parser("serve", help="serve a dir target over http so its viewer works (local trials)")
    s.add_argument("--target")
    s.add_argument("--port", type=int)
    for name in ("publish", "versions", "unpublish", "open"):
        s = sub.add_parser(name)
        s.add_argument("id", nargs="?" if name == "open" else None)
        s.add_argument("--target")
        if name == "publish":
            s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("rollback")
    s.add_argument("id")
    s.add_argument("commit")
    s.add_argument("--target")

    a = ap.parse_args(argv)
    try:
        out = dispatch(a)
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
    if isinstance(out, dict) and out.get("ok") is False:
        return 2  # a setup step that needs the user (a confirmation, or a dashboard step)
    return 0


def dispatch(a):
    if a.cmd == "setup":
        if a.step == "target":
            if not (a.name and a.backend):
                raise Fail("setup target needs --name and --backend")
            return setup_target(a.name, a.backend, a.bucket, a.host, a.path, a.layout, a.default)
        return setup_step(a.step, a.target, a.yes, a.zone_id, a.confirmed)
    if a.cmd == "signin":
        return signin(a.target, a.ttl, a.show)
    repo = Repo(ledger_root(a.repo))
    if a.cmd == "share":
        return share(repo, a.id, a.ttl, a.target)
    if a.cmd == "init":
        return init(repo, a.project, a.group, a.target)
    if a.cmd == "new":
        return new(repo, a.id, a.feature, a.kind, a.title)
    if a.cmd == "status":
        return status(repo)
    if a.cmd == "link":
        return link(repo)
    if a.cmd == "publish":
        return publish(repo, a.id, a.target, a.dry_run)
    if a.cmd == "versions":
        return versions(repo, a.id, a.target)
    if a.cmd == "rollback":
        return rollback(repo, a.id, a.commit, a.target)
    if a.cmd == "unpublish":
        return unpublish(repo, a.id, a.target)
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
