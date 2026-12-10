"""`sdlc doctor` — check every install that affects one repo, and whether the repo can run the skills.

Read-only. It looks at four things and turns each problem into a recommendation:

1. **Installs**: every vendor build in the repo or in the home directory, compared against a fresh
   render of ``src/``, so an install that is behind the source, edited or missing files is caught.
2. **Conflicts**: the plain Claude install beside the plugin, several Claude Stop hooks (Claude Code
   runs hooks in parallel, so the hook's de-dupe can race), and skill names a vendor already uses.
3. **Repo**: whether it is a git repo, whether it is a workspace root, a workspace child or neither,
   and which skills can actually run given the scripts and files that are present.
4. **Board**: when the repo has ``board/``, that it passes the board script's checks, that ``board/out/`` is
   current, and that no in-progress milestone has gone stale.
5. **Tools**: ``git``, ``gh`` (authenticated), and a ``python3`` new enough for the hook.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import yaml

from . import installer, render
from .vendors import HOOK_MARKER, VENDORS, Vendor

OK, INFO, WARN, ERROR = "ok", "info", "warn", "error"

# Skill names Claude Code itself already uses, so a plain (un-namespaced, un-prefixed) Claude install
# collides with them. Observed in Claude Code 2.1.332 (2026-11); a plugin namespace avoids them all.
CLAUDE_BUILTIN_CLASHES = ("ship", "run")

# sdlc.yaml's top-level keys (docs/proposals/generic.md); anything else is probably a typo.
CONFIG_KEYS = {"github", "numbers", "commands", "version", "gates", "hooks", "archive", "owner", "artefacts"}
LEDGER_FILES = ("changes", "CHANGELOG.md", "BACKLOG.md", "ROADMAP.md")
CONCEPTS = render.REPO_ROOT / "CONCEPTS.md"


@dataclass
class Finding:
    section: str
    level: str
    message: str
    fix: str = ""


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)
    readiness: dict[str, list[str]] = field(default_factory=dict)  # skill → what is missing

    def add(self, section: str, level: str, message: str, fix: str = "") -> None:
        self.findings.append(Finding(section, level, message, fix))

    @property
    def errors(self) -> int:
        return sum(f.level == ERROR for f in self.findings)

    @property
    def warnings(self) -> int:
        return sum(f.level == WARN for f in self.findings)

    def recommendations(self) -> list[str]:
        seen: dict[str, None] = {}
        for level in (ERROR, WARN, INFO):
            for f in self.findings:
                if f.level == level and f.fix:
                    seen.setdefault(f.fix)
        return list(seen)


# ----------------------------------------------------------------- installs


@dataclass
class Install:
    vendor: Vendor
    scope: str
    root: Path
    namespace: str
    manifest: dict

    @property
    def hook(self) -> bool:
        return bool(self.manifest.get("hook_config") or self.manifest.get("hook"))

    @property
    def where(self) -> Path:
        return self.vendor.skills_dir(self.scope, self.root, self.namespace)

    def install_cmd(self, extra: str = "") -> str:
        parts = [f"uv run sdlc install -v {self.vendor.key} --scope {self.scope}"]
        if self.scope == "project":
            parts.append(f"--project-dir {self.root}")
        if self.namespace:
            parts.append(f"--namespace {self.namespace}")
        if self.manifest.get("prefix"):
            parts.append(f"--prefix {self.manifest['prefix']}")
        parts.append("--hook" if self.hook else "--no-hook")
        if self.manifest.get("skills") is False:
            parts.append("--no-skills")
        if extra:
            parts.append(extra)
        return " ".join(parts)


def find_installs(project: Path, home: Path) -> list[Install]:
    found = []
    for v in VENDORS.values():
        for scope, root in (("project", project), ("user", home)):
            if v.plugin:
                if scope == "project":
                    continue
                namespaces = installer.plugin_namespaces(v, scope, root)
            else:
                namespaces = [""]
            for ns in namespaces:
                mpath = installer.manifest_path(v, scope, root, ns)
                if not mpath.exists():
                    continue
                try:
                    manifest = installer._read_json(mpath)
                except installer.InstallError:
                    manifest = {"vendor": "?"}
                if manifest.get("vendor") == v.key:
                    found.append(Install(v, scope, root, ns, manifest))
    return found


def _label(i: Install) -> str:
    name = f"{i.vendor.label} ({i.scope}"
    return name + (f", /{i.namespace}:…)" if i.namespace else ")")


def check_install(report: Report, i: Install) -> None:
    sec = "Installs"
    m = i.manifest
    files = m.get("files") or {}
    try:
        built = render.build_files(render.Context(i.vendor, m.get("prefix") or "", i.namespace))
    except render.TemplateError as exc:
        report.add(sec, ERROR, f"{_label(i)}: the current source does not render ({exc})",
                   "Fix src/ (uv run sdlc build -v all shows the error)")
        return
    expected = {d: render.sha256(b) for d, b in
                installer.plan(i.vendor, i.scope, i.root, built, namespace=i.namespace, hook=i.hook,
                                 skills=i.manifest.get("skills", True) is not False).items()}
    recorded = {i.root / rel: h for rel, h in files.items()}

    edited = [p for p, h in recorded.items() if p.exists() and render.sha256(p.read_bytes()) != h]
    missing = [p for p in recorded if not p.exists()]
    behind = sorted(p for p in expected if recorded.get(p) != expected[p])
    retired = sorted(p for p in recorded if p not in expected)
    skills = sum(1 for p in recorded if p.name == "SKILL.md")

    summary = (f"{_label(i)} — v{m.get('version')} · "
               + ("the Stop hook only" if m.get("skills") is False else f"{skills} skills")
               + f" · hook {'on' if i.hook else 'off'}")
    if not (edited or missing or behind or retired):
        report.add(sec, OK, summary + " · matches src/")
    else:
        report.add(sec, INFO, summary)
    if behind or retired:
        report.add(sec, WARN, f"{_label(i)}: {len(behind)} file(s) behind src/"
                   + (f", {len(retired)} no longer shipped" if retired else ""), i.install_cmd())
    if edited:
        names = ", ".join(str(p.relative_to(i.root)) for p in edited[:3]) + (" …" if len(edited) > 3 else "")
        report.add(sec, WARN, f"{_label(i)}: {len(edited)} file(s) edited since install ({names}); "
                   "re-installs leave them alone", i.install_cmd("--force") + "   # discards the edits")
    if missing:
        report.add(sec, ERROR, f"{_label(i)}: {len(missing)} installed file(s) are missing",
                   i.install_cmd())

    if i.hook and not i.vendor.plugin:
        cfg = i.root / m["hook_config"] if m.get("hook_config") else None
        try:
            ok = cfg is not None and HOOK_MARKER in json.dumps(installer._read_json(cfg))
        except installer.InstallError:
            ok = False
        if not ok:
            report.add(sec, ERROR, f"{_label(i)}: the Stop hook entry is gone from {cfg}", i.install_cmd())

    if i.vendor.key == "antigravity-plugin":
        try:
            cfg = installer._read_json(i.root / installer.AGY_CONFIG)
        except installer.InstallError:
            cfg = {}
        if not ((cfg.get("plugins") or {}).get(i.namespace) or {}).get("enabled"):
            report.add(sec, WARN, f"{_label(i)}: switched off in ~/{installer.AGY_CONFIG}, so agy doesn't "
                       "load it", f"agy plugin enable {i.namespace}   (or: {i.install_cmd()})")

    if i.vendor.key == "claude" and not m.get("prefix"):
        clashes = [n for n in CLAUDE_BUILTIN_CLASHES if (i.where / n / "SKILL.md").exists()]
        if clashes:
            report.add(sec, WARN, f"{_label(i)}: Claude Code has its own "
                       + ", ".join(f"/{n}" for n in clashes) + " — these skills collide with it",
                       "Switch to the plugin: uv run sdlc install -v claude-plugin --scope user "
                       f"&& uv run sdlc uninstall -v claude --scope {i.scope}")


def check_conflicts(report: Report, installs: list[Install], project: Path, home: Path) -> None:
    sec = "Conflicts"
    claude = [i for i in installs if i.vendor.family_key == "claude"]
    plain = [i for i in claude if not i.vendor.plugin]
    plugins = [i for i in claude if i.vendor.plugin]
    if plain and plugins:
        report.add(sec, WARN, "The plain Claude install and the plugin are both active — every skill "
                   f"appears as /x and as /{plugins[0].namespace}:x",
                   " && ".join(f"uv run sdlc uninstall -v claude --scope {i.scope}" for i in plain))
    hooked = [i for i in claude if i.hook]
    if len(hooked) > 1:
        report.add(sec, WARN, f"{len(hooked)} Claude Stop hooks apply to this repo ("
                   + ", ".join(_label(i) for i in hooked) + "). Claude Code runs them in parallel, so a "
                   "turn can be logged twice", "Keep one: re-install the others with --no-hook")
    agy = [i for i in installs if i.vendor.family_key == "antigravity"]
    codex_here = [i for i in installs if i.vendor.key == "codex" and i.scope == "project"]
    if agy and codex_here:
        # both read a project's .agents/skills: agy would load Codex's copy, written for $skill
        report.add(sec, WARN, f"{codex_here[0].where} holds the Codex install, and agy loads that folder "
                   "too: its skills say $skill, which agy doesn't understand",
                   "Use the agy plugin (uv run sdlc install -v antigravity-plugin --scope user) and keep "
                   "Codex's copy, or uninstall one of them")
    for i in installs:
        for w in installer._duplicate_warnings(i.vendor, i.scope, i.root):
            report.add(sec, WARN, w, "Keep one install per directory the vendor reads")
    if not any(f.section == sec for f in report.findings):
        report.add(sec, OK, "No duplicate skills or hooks")


# ----------------------------------------------------------------- the repo


def _git(repo: Path, *args: str, run=subprocess.run) -> str | None:
    try:
        out = run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False)
    except OSError:
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def workspace_above(repo: Path) -> Path | None:
    """Same rule as ledger.py and the hook: the nearest parent holding ``workspace.yaml``."""
    for parent in repo.resolve().parents:
        if (parent / "workspace.yaml").is_file():
            return parent
    return None


def check_repo(report: Report, project: Path, installs: list[Install], run=subprocess.run) -> None:
    sec = "Repo"
    project = project.resolve()
    top = _git(project, "rev-parse", "--show-toplevel", run=run)
    if top is None:
        report.add(sec, ERROR, f"{project} is not a git repo — the skills branch, commit and tag",
                   f"git -C {project} init")
        return
    if Path(top).resolve() != project:
        report.add(sec, INFO, f"Checking {project}, inside the git repo {top}")
    branch = _git(project, "branch", "--show-current", run=run) or "(detached)"
    on_feature = bool(re.match(r"^feature/\d+[a-z]*-", branch))
    report.add(sec, OK, f"git repo, on {branch}" + (" (a feature branch: the hook logs here)" if on_feature else ""))

    ledger = project
    ws = workspace_above(project)
    if (project / "workspace.yaml").is_file():
        report.add(sec, OK, "A workspace root (workspace.yaml) — sessions run from here")
        _check_manifest(report, project)
    elif ws:
        ledger = ws
        report.add(sec, INFO, f"A child of the workspace {ws} — the ledger and the scripts live there")
        _check_listed(report, ws, project)
        if not any(i.scope == "user" or i.root == ws for i in installs):
            report.add(sec, WARN, "No install at the workspace root, where sessions are meant to run",
                       f"uv run sdlc install -v claude --scope project --project-dir {ws}")
    else:
        report.add(sec, OK, "A plain repo — the ledger (changes/, BACKLOG.md …) lives here")

    _check_config(report, ledger)
    absent = [n for n in LEDGER_FILES if not (ledger / n).exists()]
    if absent:
        report.add(sec, INFO, f"Not at {ledger} yet: {', '.join(absent)}")

    families = {i.vendor.family_key for i in installs}
    for fam, rules in (("claude", "CLAUDE.md"), ("codex", "AGENTS.md"), ("cursor", "AGENTS.md"),
                       ("antigravity", "AGENTS.md")):
        if fam in families and not (ledger / rules).exists():
            report.add(sec, WARN, f"No {rules} at {ledger} — the {VENDORS[fam].label} skills read it for the "
                       "process rules", f"Add {ledger / rules}")


def _load_config(ledger: Path) -> dict:
    path = ledger / "sdlc.yaml"
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError("expected a mapping at the top")
    return data


def _check_config(report: Report, ledger: Path) -> None:
    """sdlc.yaml is optional; when present it must parse, and every hook it names must exist."""
    sec = "Repo"
    try:
        cfg = _load_config(ledger)
    except (OSError, ValueError, yaml.YAMLError) as e:
        report.add(sec, ERROR, f"sdlc.yaml does not parse: {e}", f"Fix {ledger / 'sdlc.yaml'}")
        return
    if not cfg:
        report.add(sec, INFO, "No sdlc.yaml — every setting is its default (fine for a plain repo)")
    else:
        report.add(sec, OK, "sdlc.yaml parses")
        unknown = sorted(set(cfg) - CONFIG_KEYS)
        if unknown:
            report.add(sec, WARN, f"sdlc.yaml: unknown key(s) {', '.join(unknown)}",
                       f"Expected only: {', '.join(sorted(CONFIG_KEYS))}")
    hooks = cfg.get("hooks") if isinstance(cfg.get("hooks"), dict) else {}
    for name, command in hooks.items():
        if not command:
            continue
        first = str(command).split()[0]
        if "/" in first and not (ledger / first).exists():
            report.readiness[name] = [first]
            report.add(sec, WARN, f"hook {name}: {first} not found at {ledger}",
                       f"Add {first}, or remove hooks.{name} from sdlc.yaml to use the built-in step")
    github = cfg.get("github") if isinstance(cfg.get("github"), dict) else {}
    if not github.get("project") and not (ledger / ".claude" / "github-project.json").exists():
        report.add(sec, INFO, "No project board (github.project in sdlc.yaml) — feature, ship and backlog skip "
                   "the board moves; issues still work")


def _repos(ws: Path) -> list[dict]:
    try:
        data = yaml.safe_load((ws / "workspace.yaml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return []
    repos = data.get("repos") if isinstance(data, dict) else None
    return [r for r in repos if isinstance(r, dict)] if isinstance(repos, list) else []


def _check_manifest(report: Report, ws: Path) -> None:
    for r in _repos(ws):
        path = r.get("path")
        if path and not (ws / path / ".git").exists():
            report.add("Repo", WARN, f"workspace.yaml lists {r.get('name') or path}, but {path} is not cloned",
                       f"make -C {ws} clone")


def _check_listed(report: Report, ws: Path, project: Path) -> None:
    paths = {(ws / r["path"]).resolve() for r in _repos(ws) if r.get("path")}
    if project not in paths:
        report.add("Repo", WARN, f"This repo is not listed in {ws / 'workspace.yaml'}",
                   f"Add a repos: entry for {project.relative_to(ws)}")


# ----------------------------------------------------------------- board

STALE_DAYS = 7


def _board_module():
    import importlib.util
    import sys

    path = render.SRC / "scripts" / "board.py"
    spec = importlib.util.spec_from_file_location("sdlc_board_script", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def check_board(report: Report, project: Path, run=subprocess.run, now=None) -> None:
    import datetime as dt

    sec = "Board"
    project = project.resolve()
    ledger = project if (project / "workspace.yaml").is_file() else (workspace_above(project) or project)
    if not (ledger / "board" / "README.md").is_file():
        return
    board = _board_module()
    now = now or dt.datetime.now(dt.timezone.utc)
    data, tracks, problems = board.load(ledger, now)
    if problems:
        for prob in problems:
            report.add(sec, ERROR, prob)
        return
    report.add(sec, OK, f"board/ passes its checks: {len(tracks)} tracks, "
               f"{sum(len(t['milestones']) for t in tracks)} milestones")
    fresh = {"board.html": board.render_html(data, tracks, now, board.source_name(ledger)),
             "STATUS.md": board.render_status(data, tracks, now)}
    for name, text in fresh.items():
        f = ledger / "board" / "out" / name
        if not f.is_file() or not board._same(f.read_text(encoding="utf-8"), text):
            report.add(sec, WARN, f"board/out/{name} is out of date", "Run the board skill's `board.py render`")
    for t in tracks:
        if not any(m["status"] == "now" for m in t["milestones"]):
            continue
        last = _git(ledger, "log", "-1", "--format=%cI", "--", f"board/{t['file']}", run=run)
        when = board.parse_time(last) if last else None
        if when and (now - when).days > STALE_DAYS:
            report.add(sec, WARN, f"{t['slug']} has a milestone in progress, but board/{t['file']} hasn't changed in "
                       f"{(now - when).days} days", "Move it, or note why it's still running")


# ----------------------------------------------------------------- tools


def check_tools(report: Report, installs: list[Install], which=shutil.which, run=subprocess.run) -> None:
    sec = "Tools"
    for tool, why in (("git", "every skill"), ("gh", "feature and ship file issues and open PRs")):
        if not which(tool):
            report.add(sec, ERROR, f"{tool} is not on PATH ({why})", f"Install {tool}")
            continue
        report.add(sec, OK, f"{tool} found")
    if which("gh"):
        auth = run(["gh", "auth", "status"], capture_output=True, text=True, check=False)
        if auth.returncode != 0:
            report.add(sec, WARN, "gh is not authenticated", "gh auth login")
    if any(i.hook for i in installs):
        py = which("python3")
        if not py:
            report.add(sec, ERROR, "python3 is not on PATH — the Stop hook cannot run", "Install python3")
        else:
            out = run([py, "-c", "import sys; print('%d.%d' % sys.version_info[:2])"],
                      capture_output=True, text=True, check=False).stdout.strip()
            try:
                ok = tuple(int(x) for x in out.split(".")) >= (3, 9)
            except ValueError:
                ok = False
            if ok:
                report.add(sec, OK, f"python3 {out} runs the hook")
            else:
                report.add(sec, ERROR, f"python3 {out or '?'} is older than 3.9 — the hook needs 3.9+",
                           "Put Python 3.9+ first on PATH")


# ----------------------------------------------------------------- the whole check


def diagnose(project: Path, home: Path, *, which: Callable | None = None, run: Callable | None = None) -> Report:
    which = which or shutil.which
    run = run or subprocess.run
    report = Report()
    project, home = project.resolve(), home.resolve()
    installs = find_installs(project, home)
    if not installs:
        report.add("Installs", ERROR, "Nothing from the pack is installed for this repo, at either scope",
                   "uv run sdlc install -v claude-plugin --scope user   (or -v claude --scope project)")
    for i in installs:
        check_install(report, i)
    if installs and not any(i.hook for i in installs):
        pick = next((i for i in installs if i.vendor.family_key == "claude"), installs[0])
        pick = Install(pick.vendor, pick.scope, pick.root, pick.namespace, {**pick.manifest, "hook": True})
        report.add("Installs", WARN, "No install has the Stop hook, so feature history is not logged",
                   pick.install_cmd())
    if installs:
        check_conflicts(report, installs, project, home)
    check_repo(report, project, installs, run=run)
    check_board(report, project, run=run)
    check_tools(report, installs, which=which, run=run)
    return report

