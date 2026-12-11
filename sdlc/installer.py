"""Install a vendor build into a project or the user's home, and take it out again.

Every install writes a manifest (``<skills-dir>/.sdlc-manifest.json``) recording the hash of each
file it put down. That one file is what makes the operations safe:

* **re-install** updates files that are unchanged since the last install, and leaves a file the
  user has edited alone (``~``) unless ``--force``;
* files a newer build no longer ships are removed — again only if unedited;
* **uninstall** removes exactly what was installed, and our Stop-hook entry from the vendor's
  hooks config, leaving every other hook in that file untouched.

Symbols in the report: ``+`` new · ``=`` identical · ``^`` updated · ``!`` overwritten (--force)
· ``~`` differs, left alone · ``-`` removed.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .render import DIST, OWN_ARTEFACTS_RULES, sha256
from .vendors import Vendor, remove_hook

MANIFEST = ".sdlc-manifest.json"

# Antigravity's own slash commands that a pack skill would collide with (agy 1.5.28: its /plan is
# Planning Mode, and a bare /plan opened it in place of a plain install's plan skill)
AGY_BUILTIN_CLASHES = ("plan",)


@dataclass
class Report:
    lines: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    skipped: int = 0

    def add(self, symbol: str, path: Path, note: str = "") -> None:
        self.lines.append(f"  {symbol} {path}{'  ' + note if note else ''}")


class InstallError(RuntimeError):
    pass


def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8") or "{}")
    except ValueError as exc:
        raise InstallError(f"{path} is not valid JSON ({exc}); fix it, then re-run") from exc
    if not isinstance(data, dict):
        raise InstallError(f"{path} must hold a JSON object")
    return data


def _write(path: Path, data: bytes, dry_run: bool) -> None:
    if dry_run:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    if path.suffix == ".py":
        path.chmod(0o755)


def _prune(path: Path, stop: Path, dry_run: bool) -> None:
    """Remove empty parent directories of ``path`` up to (not including) ``stop``."""
    d = path.parent
    while not dry_run and d != stop and stop in d.parents and d.is_dir() and not any(d.iterdir()):
        d.rmdir()
        d = d.parent


def manifest_path(vendor: Vendor, scope: str, root: Path, namespace: str = "", skills: bool = True) -> Path:
    """Where an install keeps its record: in its skills folder, or for a hook-only install (--no-skills) beside
    the hook script, so no skills folder is made for it (032)."""
    if not skills and not vendor.plugin:
        return vendor.hook_script_path(scope, root).parent / MANIFEST
    return vendor.skills_dir(scope, root, namespace) / MANIFEST


def record_paths(vendor: Vendor, scope: str, root: Path, namespace: str = "") -> list[Path]:
    """Every place an install of this vendor may have its record: the skills folder, beside the hook, and the
    folders earlier versions of the pack used."""
    paths = [manifest_path(vendor, scope, root, namespace), manifest_path(vendor, scope, root, namespace, False)]
    paths += [root / d / MANIFEST for d in vendor.legacy_skills_dirs]
    return list(dict.fromkeys(paths))


def find_record(vendor: Vendor, scope: str, root: Path, namespace: str = "") -> tuple[Path | None, dict]:
    """This vendor's install record in one scope, wherever it is: ``(path, record)``, or ``(None, {})``."""
    for path in record_paths(vendor, scope, root, namespace):
        if path.exists():
            try:
                record = _read_json(path)
            except InstallError:
                continue
            if record.get("vendor") == vendor.key:
                return path, record
    return None, {}


def load_build(vendor: Vendor, build_dir: Path | None = None) -> tuple[Path, dict]:
    build_dir = build_dir or DIST / vendor.key
    meta_path = build_dir / "BUILD.json"
    if not meta_path.exists():
        raise InstallError(f"no build at {build_dir} — run `sdlc build -v {vendor.key}` first")
    return build_dir, json.loads(meta_path.read_text(encoding="utf-8"))


def plan(vendor: Vendor, scope: str, root: Path, files: dict[str, bytes], *, namespace: str = "",
         hook: bool = True, skills: bool = True) -> dict[Path, bytes]:
    """Where each built file lands: ``{destination: bytes}`` (build-relative paths in ``files``)."""
    skills_dir = vendor.skills_dir(scope, root, namespace)
    planned: dict[Path, bytes] = {}
    for rel, data in files.items():
        if rel == OWN_ARTEFACTS_RULES:
            continue  # merged into the rules file by --own-artefacts, never installed as a file
        if vendor.plugin:
            # the whole build IS the plugin directory (with an agy plugin's own rules/); its hook
            # ships inside it
            if hook or not (rel.startswith("hooks/") or rel == "hooks.json"):
                planned[skills_dir / rel] = data
        elif rel.startswith("skills/"):
            if skills:
                planned[skills_dir / rel[len("skills/"):]] = data
        elif rel == "hooks/log_history.py" and hook:
            planned[vendor.hook_script_path(scope, root)] = data
    return planned


def install(
    vendor: Vendor,
    scope: str,
    root: Path,
    *,
    build_dir: Path | None = None,
    hook: bool = True,
    own_artefacts: bool | None = None,
    force: bool = False,
    dry_run: bool = False,
    skills: bool = True,
) -> Report:
    """``own_artefacts``: True adds the rules section and the deny list, False removes them, None keeps
    what the previous install did."""
    build_dir, build = load_build(vendor, build_dir)
    if vendor.plugin and scope == "project":
        if vendor.family_key == "antigravity":
            raise InstallError(
                "Antigravity loads plugins only from ~/.gemini/config/plugins/<name>/ (there is no "
                "project-scope plugin). Use --scope user: every project you open in agy gets it.")
        raise InstallError(
            "Claude Code loads skills-dir plugins only from ~/.claude/skills/<name>/ (checked with "
            "Claude Code 2.1.332: a project-scope copy is not loaded). Use --scope user, or for one "
            "session `claude --plugin-dir dist/claude-plugin`.")
    if vendor.key == "antigravity-plugin" and hook:
        raise InstallError(
            "The agy plugin carries no hook: a plugin's hook would run in every agy session on this "
            "machine. Add the history hook to one project instead: sdlc install -v antigravity "
            "--scope project --project-dir <repo> --hook --no-skills")
    if not skills and (vendor.plugin or not hook):
        raise InstallError("--no-skills installs only the Stop hook: it needs --hook, and a plain target "
                           "(a plugin's hook ships inside the plugin)")
    if build["vendor"] != vendor.key:
        raise InstallError(f"{build_dir} is a {build['vendor']} build, not {vendor.key}")
    root = root.resolve()
    report = Report()
    namespace = build.get("namespace") or ""
    skills_dir = vendor.skills_dir(scope, root, namespace)
    mpath = manifest_path(vendor, scope, root, namespace, skills)
    old = _read_json(mpath)
    moved_from = None
    if not old or old.get("vendor") != vendor.key:
        # this vendor's record somewhere else: a hook-only record from before 032, a Codex install in
        # .agents/skills, or a hook-only install becoming a full one (and back). The install moves here.
        found, record = find_record(vendor, scope, root, namespace)
        if found and found != mpath:
            moved_from, old = found, record
            report.warnings.append(f"Moved this install's record from {found} to {mpath}; files it no longer "
                                   "ships there are removed unless edited locally.")

    if vendor.plugin and not old and skills_dir.exists() and any(skills_dir.iterdir()):
        msg = (f"{skills_dir} already exists and was not installed by sdlc — the namespace "
               f"{namespace!r} would take over that directory.")
        if not force:
            raise InstallError(msg + " Pick another --namespace, or pass --force.")
        report.warnings.append(msg + " Installing into it anyway (--force).")

    if old and old.get("vendor") != vendor.key:
        msg = (f"{mpath.parent} already holds the {old.get('vendor')} build of these skills — "
               f"{vendor.label} reads the same directory, and the two builds differ (e.g. "
               f"invocation syntax).")
        if not force:
            raise InstallError(msg + " Uninstall it first, or pass --force to replace it.")
        report.warnings.append(msg + " Replaced (--force).")
        old = {}

    # destination → source bytes
    planned = plan(vendor, scope, root, {rel: (build_dir / rel).read_bytes() for rel in build["files"]},
                   namespace=namespace, hook=hook, skills=skills)

    old_files = {root / rel: h for rel, h in (old.get("files") or {}).items()}
    installed: dict[str, str] = {}

    for dest, data in sorted(planned.items()):
        new_hash = sha256(data)
        if dest.exists():
            current = sha256(dest.read_bytes())
            if current == new_hash:
                report.add("=", dest)
            elif old_files.get(dest) == current:
                _write(dest, data, dry_run)
                report.add("^", dest)
            elif force:
                _write(dest, data, dry_run)
                report.add("!", dest, "(overwritten, --force)")
            else:
                report.add("~", dest, "DIFFERS — left alone (edited locally? --force overwrites)")
                report.skipped += 1
                if dest in old_files:
                    installed[str(dest.relative_to(root))] = old_files[dest]
                continue
        else:
            _write(dest, data, dry_run)
            report.add("+", dest)
        installed[str(dest.relative_to(root))] = new_hash

    # files the previous install put down that this build no longer ships
    for dest, old_hash in sorted(old_files.items()):
        if dest in planned or not dest.exists():
            continue
        if sha256(dest.read_bytes()) == old_hash or force:
            if not dry_run:
                dest.unlink()
            _prune(dest, root, dry_run)
            report.add("-", dest, "(no longer shipped)")
        else:
            report.add("~", dest, "no longer shipped but edited locally — left in place")
            installed[str(dest.relative_to(root))] = old_hash

    hook_config = None
    cfg_path = vendor.hook_config_path(scope, root)
    enabled_in = None
    if vendor.plugin and vendor.family_key == "antigravity":
        enabled_in = _agy_enable(root, namespace, True, report, dry_run)
    if vendor.plugin:
        pass  # the plugin's hooks file is a plugin file, installed (or not) with the rest above
    elif hook:
        config = _read_json(cfg_path)
        updated = vendor.add_hook(config, scope)
        if updated == config:
            report.add("=", cfg_path, "(Stop hook)")
        else:
            existed = cfg_path.exists()
            _write(cfg_path, (json.dumps(updated, indent=2) + "\n").encode(), dry_run)
            report.add("^" if existed else "+", cfg_path, "(Stop hook merged)")
        hook_config = str(cfg_path.relative_to(root))
    elif old.get("hook_config"):
        _unhook(cfg_path, report, dry_run)

    if own_artefacts is None:
        own_artefacts = bool(old.get("own_artefacts"))
    own = None
    if own_artefacts:
        rules = (build_dir / OWN_ARTEFACTS_RULES).read_text(encoding="utf-8")
        own = add_own_artefacts(vendor, scope, root, rules, report, dry_run, old.get("own_artefacts"))
    elif old.get("own_artefacts"):
        remove_own_artefacts(old["own_artefacts"], root, report, dry_run)

    manifest = {
        "vendor": vendor.key,
        "scope": scope,
        "own_artefacts": own,
        "version": build["version"],
        "source": build["source"],
        "prefix": build["prefix"],
        "namespace": namespace,
        "hook": hook,
        "hook_config": hook_config,
        "enabled_in": enabled_in,
        "skills": skills,
        "files": installed,
    }
    _write(mpath, (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode(), dry_run)
    if moved_from is not None:
        if not dry_run:
            moved_from.unlink()
        _prune(moved_from, root, dry_run)
        report.add("-", moved_from, "(the old record, moved)")

    report.warnings.extend(_duplicate_warnings(vendor, scope, root))
    if skills:
        report.warnings.extend(vendor.notes)
    if vendor.plugin:
        if hook and scope == "user" and vendor.family_key == "claude":
            report.warnings.append(
                "The plugin's Stop hook is on at user scope, so it runs in every repo you open "
                "(it does nothing off feature/NNN-* branches). --no-hook leaves it out.")
    if vendor.plugin and vendor.family_key == "antigravity":
        report.warnings.append(
            f"Enabled in ~/{AGY_CONFIG}; a new agy session loads it, and its skills are "
            f"/{namespace}:<skill>. Check it with: agy plugin validate --strict {skills_dir}. "
            f"Disable with: agy plugin disable {namespace}. For the feature history in a project: "
            f"sdlc install -v antigravity --scope project --project-dir <repo> --hook --no-skills")
    elif vendor.plugin:
        report.warnings.append(
            f"Loads as {namespace}@skills-dir — run /reload-plugins (or restart Claude Code); the "
            f"skills are /{namespace}:<skill>. Disable with: claude plugin disable {namespace}@skills-dir")
    return report


# ----------------------------------------------------------------- Antigravity's plugin switch

AGY_CONFIG = ".gemini/config/config.json"


def _agy_enable(root: Path, namespace: str, on: bool, report: Report, dry_run: bool) -> str | None:
    """Switch an Antigravity plugin on (``"plugins": {"<name>": {"enabled": true}}``) or take our entry
    out, leaving every other plugin and setting alone. Returns the config's path (relative to root)."""
    path = root / AGY_CONFIG
    config = _read_json(path)
    plugins = config.get("plugins")
    if plugins is not None and not isinstance(plugins, dict):
        raise InstallError(f"{path}: \"plugins\" must be an object")
    plugins = dict(plugins or {})
    if on:
        if plugins.get(namespace) == {"enabled": True}:
            report.add("=", path, f"(plugin {namespace!r} enabled)")
            return AGY_CONFIG
        plugins[namespace] = {**(plugins.get(namespace) or {}), "enabled": True}
    elif namespace in plugins:
        del plugins[namespace]
    else:
        return None
    existed = path.exists()
    _write(path, (json.dumps({**config, "plugins": plugins}, indent=2) + "\n").encode(), dry_run)
    report.add(("^" if existed else "+") if on else "-", path,
               f"(plugin {namespace!r} {'enabled' if on else 'entry removed'})")
    return AGY_CONFIG


# ----------------------------------------------------------------- --own-artefacts

OWN_START = "<!-- sdlc:own-artefacts — written by `sdlc install --own-artefacts`; edits inside are replaced -->"
OWN_END = "<!-- /sdlc:own-artefacts -->"
_OWN_BLOCK = re.compile(r"\n*" + re.escape(OWN_START) + r".*?" + re.escape(OWN_END) + r"\n?", re.S)


def add_own_artefacts(vendor: Vendor, scope: str, root: Path, rules: str, report: Report,
                      dry_run: bool, previous: dict | None = None) -> dict:
    """Make the artefacts skill the way to publish: a managed section in the rules file, and (where
    the vendor has one) a deny on its own publishing tools. Returns what was done, for uninstall."""
    record: dict = {"rules_file": None, "settings": None, "deny": []}
    rules_path = vendor.rules_path(scope, root)
    if rules_path is None:
        report.warnings.append(
            f"{vendor.label} keeps user rules outside a file, so the artefacts rule was not written; "
            f"install at project scope, or add it by hand (see {OWN_ARTEFACTS_RULES} in the build).")
    else:
        block = f"{OWN_START}\n{rules.strip()}\n{OWN_END}\n"
        text = rules_path.read_text(encoding="utf-8") if rules_path.exists() else ""
        new = _OWN_BLOCK.sub("", text).rstrip("\n")
        new = (new + "\n\n" if new else "") + block
        if new == text:
            report.add("=", rules_path, "(artefacts rule)")
        else:
            _write(rules_path, new.encode("utf-8"), dry_run)
            report.add("^" if text else "+", rules_path, "(artefacts rule)")
        record["rules_file"] = str(rules_path.relative_to(root))

    if vendor.settings_file and vendor.publish_tools:
        spath = root / vendor.settings_file
        config = _read_json(spath)
        deny = config.setdefault("permissions", {}).setdefault("deny", [])
        missing = [t for t in vendor.publish_tools if t not in deny]
        if missing:
            deny.extend(missing)
            existed = spath.exists()
            _write(spath, (json.dumps(config, indent=2) + "\n").encode(), dry_run)
            report.add("^" if existed else "+", spath, f"(denied {len(missing)} vendor publishing tool(s))")
        else:
            report.add("=", spath, "(vendor publishing tools denied)")
        record["settings"] = vendor.settings_file
        # only entries we added are ours to take away again (a deny the user had already stays)
        ours = set(missing) | set((previous or {}).get("deny") or [])
        record["deny"] = [t for t in vendor.publish_tools if t in ours]
    return record


def remove_own_artefacts(record: dict, root: Path, report: Report, dry_run: bool) -> None:
    if record.get("rules_file"):
        path = root / record["rules_file"]
        if path.exists():
            text = path.read_text(encoding="utf-8")
            new = _OWN_BLOCK.sub("\n", text).strip("\n")
            if new != text.strip("\n"):
                if new:
                    _write(path, (new + "\n").encode("utf-8"), dry_run)
                    report.add("-", path, "(artefacts rule removed)")
                else:
                    if not dry_run:
                        path.unlink()
                    report.add("-", path, "(held only the artefacts rule — removed)")
    if record.get("settings"):
        path = root / record["settings"]
        config = _read_json(path)
        deny = (config.get("permissions") or {}).get("deny")
        if deny:
            kept = [t for t in deny if t not in set(record.get("deny") or [])]
            if kept != deny:
                if kept:
                    config["permissions"]["deny"] = kept
                else:
                    del config["permissions"]["deny"]
                    if not config["permissions"]:
                        del config["permissions"]
                if config:
                    _write(path, (json.dumps(config, indent=2) + "\n").encode(), dry_run)
                    report.add("-", path, "(vendor publishing tools no longer denied)")
                else:
                    if not dry_run:
                        path.unlink()
                    report.add("-", path, "(held only our deny list — removed)")


def _unhook(cfg_path: Path, report: Report, dry_run: bool) -> None:
    if not cfg_path.exists():
        return
    config = _read_json(cfg_path)
    cleaned = remove_hook(config)
    if cleaned == config:
        return
    if cleaned:
        _write(cfg_path, (json.dumps(cleaned, indent=2) + "\n").encode(), dry_run)
        report.add("-", cfg_path, "(Stop hook entry removed)")
    else:
        if not dry_run:
            cfg_path.unlink()
        report.add("-", cfg_path, "(held only our Stop hook — removed)")


def uninstall(vendor: Vendor, scope: str, root: Path, *, namespace: str = "", force: bool = False,
              dry_run: bool = False) -> Report:
    root = root.resolve()
    report = Report()
    mpath, manifest = find_record(vendor, scope, root, namespace)
    if not manifest:
        what = f"{vendor.key} namespace {namespace!r}" if vendor.plugin else vendor.key
        raise InstallError(f"nothing installed for {what} ({scope}) — no {manifest_path(vendor, scope, root, namespace)}")
    if manifest.get("vendor") != vendor.key:
        raise InstallError(f"{mpath} belongs to the {manifest.get('vendor')} install, not {vendor.key}")

    for rel, old_hash in sorted(manifest.get("files", {}).items()):
        dest = root / rel
        if not dest.exists():
            continue
        if sha256(dest.read_bytes()) == old_hash or force:
            if not dry_run:
                dest.unlink()
            _prune(dest, root, dry_run)
            report.add("-", dest)
        else:
            report.add("~", dest, "edited locally — left in place (--force removes)")
            report.skipped += 1

    if manifest.get("hook_config"):
        _unhook(root / manifest["hook_config"], report, dry_run)
    if manifest.get("enabled_in"):
        _agy_enable(root, manifest.get("namespace") or namespace, False, report, dry_run)
    if manifest.get("own_artefacts"):
        remove_own_artefacts(manifest["own_artefacts"], root, report, dry_run)
    if not dry_run:
        mpath.unlink()
        _prune(mpath, root, dry_run)
    report.add("-", mpath)
    return report


def plugin_namespaces(vendor: Vendor, scope: str, root: Path) -> list[str]:
    """Every namespace this plugin target is installed under, in one scope."""
    base = vendor.skills_dir(scope, root.resolve(), "x").parent
    return sorted(
        m.parent.name for m in base.glob(f"*/{MANIFEST}")
        if _read_json(m).get("vendor") == vendor.key
    )


def status(vendor: Vendor, scope: str, root: Path, namespace: str = "") -> str | None:
    _, m = find_record(vendor, scope, root.resolve(), namespace)
    if not m:
        return None
    files = m.get("files", {})
    edited = sum(
        1 for rel, h in files.items()
        if (root / rel).exists() and sha256((root / rel).read_bytes()) != h
    )
    missing = sum(1 for rel in files if not (root / rel).exists())
    skills = sum(1 for rel in files if rel.endswith("/SKILL.md"))
    bits = [f"v{m.get('version')} ({m.get('source')})",
            "the Stop hook only" if m.get("skills") is False else f"{skills} skills"]
    if m.get("namespace"):
        bits.append(f"/{m['namespace']}:<skill>")
    if m.get("prefix"):
        bits.append(f"prefix {m['prefix']!r}")
    bits.append("hook on" if (m.get("hook_config") or m.get("hook")) else "hook off")
    if edited:
        bits.append(f"{edited} edited locally")
    if missing:
        bits.append(f"{missing} missing")
    return " · ".join(bits)


def _duplicate_warnings(vendor: Vendor, scope: str, root: Path) -> list[str]:
    warnings = []
    own = None if vendor.plugin else vendor.skills_dir(scope, root)
    for rel in vendor.also_reads:
        other = root / rel
        if other != own and (other / MANIFEST).exists():
            other_vendor = _read_json(other / MANIFEST).get("vendor")
            warnings.append(
                f"{vendor.label} also loads skills from {other} (the {other_vendor} install) — "
                f"expect each skill to appear twice. Keep one install per directory {vendor.label} reads."
            )
    if vendor.family_key == "claude":
        # the plain install and the plugin side by side: every skill twice, and two Stop hooks
        from .vendors import VENDORS

        plain = VENDORS["claude"]
        plugin = VENDORS["claude-plugin"]
        if vendor.plugin and status(plain, scope, root):
            warnings.append(
                f"The plain Claude install is also in {plain.skills_dir(scope, root)} — each skill now "
                f"exists as /x and as a plugin skill, and both Stop hooks fire. "
                f"`sdlc uninstall -v claude --scope {scope}` removes the plain one.")
        if not vendor.plugin:
            for ns in plugin_namespaces(plugin, scope, root):
                warnings.append(
                    f"The {ns!r} plugin is also installed here — each skill exists as /x and as /{ns}:x.")
    if vendor.family_key == "antigravity":
        from .vendors import VENDORS

        plain, plugin = VENDORS["antigravity"], VENDORS["antigravity-plugin"]
        if vendor.plugin and status(plain, "user", root):
            warnings.append(
                f"The plain Antigravity install is also in {plain.skills_dir('user', root)} — each skill "
                f"exists as /x and as a plugin skill, and both Stop hooks fire. "
                f"`sdlc uninstall -v antigravity --scope user` removes the plain one.")
        if not vendor.plugin:
            clashes = [n for n in AGY_BUILTIN_CLASHES if (vendor.skills_dir(scope, root) / n / "SKILL.md").exists()]
            if clashes:
                warnings.append(
                    "Antigravity has its own " + ", ".join(f"/{n}" for n in clashes) + " (Planning Mode), "
                    "which wins over these skills. Use the plugin instead: `sdlc install -v "
                    "antigravity-plugin --scope user`, whose skills are /sdlc:<skill>.")
            if scope == "user":
                for ns in plugin_namespaces(plugin, "user", root):
                    warnings.append(
                        f"The {ns!r} Antigravity plugin is also installed — each skill exists as /x and as /{ns}:x.")
    if vendor.key == "claude":
        legacy = root / ".claude" / "commands"
        if legacy.is_dir():
            clashes = sorted(p.stem for p in legacy.glob("*.md") if (own / p.stem / "SKILL.md").exists())
            if clashes:
                warnings.append(
                    f"{legacy} still has the pre-skill commands {', '.join(clashes)} — they shadow or "
                    f"duplicate the new skills. Remove them once the skills work."
                )
    return warnings

