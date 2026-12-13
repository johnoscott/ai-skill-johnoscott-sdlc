"""Render the vendor-neutral sources in ``src/`` into one vendor's build in ``dist/<vendor>/``.

Template language (deliberately tiny; ``{% %}`` because the skill bodies already use ``{{X}}``
as literal placeholders for other tools):

    {%cmd feature%}        how the user invokes a skill      /feature  ·  $feature  ·  /sdlc-feature
                                                             ·  /sdlc:feature (claude-plugin)
    {%skill fleet%}        a prose reference to a skill      the `/fleet` skill
    {%loop loop-next%}     the recurring-cadence invocation  /loop /loop-next (Claude)  ·  $loop-next
    {%rules%}              the project rules file            CLAUDE.md  ·  AGENTS.md
    {%vendor%}             the vendor's display name         Claude Code
    {%term gh auth login%} a command only the user can run   `gh auth login` in their own terminal
                                                             (Claude: … (or `! gh auth login` in the prompt))
    {%if claude,cursor%} … {%elif codex%} … {%else%} … {%endif%}     per-vendor text; nests
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import yaml

from .vendors import DEFAULT_NAMESPACE, Vendor

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC = REPO_ROOT / "src"
DIST = REPO_ROOT / "dist"

TAG = re.compile(r"\{%\s*(.*?)\s*%\}", re.S)
SKILL_NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
# frontmatter keys that exist only in the source and are never emitted as-is
SOURCE_ONLY_KEYS = {"display_name", "short_description", "default_prompt", "manual", "bundle", "scripts"}


# outside rules/: an Antigravity plugin loads every rules/*.md as a rule
OWN_ARTEFACTS_RULES = "extras/own-artefacts.md"

# Antigravity loads only the first 24,000 bytes of a skill's body (`agy plugin validate`, agy 1.5.28):
# a longer body is cut into parts, the first in SKILL.md and the rest in parts/<n>.md beside it.
AGY_SKILL_LIMIT = 24_000
AGY_PART_BUDGET = 20_000


class TemplateError(ValueError):
    pass


@dataclass(frozen=True)
class Context:
    vendor: Vendor
    prefix: str = ""  # prepended to every skill name, e.g. "sdlc-" → /sdlc-feature
    namespace: str = ""  # plugin targets only: the plugin name, e.g. "sdlc" → /sdlc:feature

    def __post_init__(self) -> None:
        if not self.vendor.plugin:
            object.__setattr__(self, "namespace", "")
            return
        ns = self.namespace or DEFAULT_NAMESPACE
        if not SKILL_NAME.match(ns):
            raise TemplateError(f"namespace {ns!r} must be kebab-case (a-z, 0-9, hyphens)")
        object.__setattr__(self, "namespace", ns)

    def cmd(self, name: str) -> str:
        ns = f"{self.namespace}:" if self.namespace else ""
        return f"{self.vendor.invoke_prefix}{ns}{self.prefix}{name}"


# ----------------------------------------------------------------- template engine


def render(text: str, ctx: Context, where: str = "<text>") -> str:
    out, pos, stack = [], 0, []
    # stack entries: [emitting_parent, branch_taken, emitting_now]
    emitting = True

    def emit(s: str) -> None:
        if emitting:
            out.append(s)

    for m in TAG.finditer(text):
        emit(text[pos:m.start()])
        pos = m.end()
        words = m.group(1).split(None, 1)
        op, arg = words[0], (words[1] if len(words) > 1 else "")
        if op == "if":
            taken = _matches(arg, ctx, where)
            stack.append([emitting, taken])
            emitting = emitting and taken
        elif op == "elif":
            if not stack:
                raise TemplateError(f"{where}: elif without if")
            parent, taken = stack[-1]
            hit = not taken and _matches(arg, ctx, where)
            stack[-1][1] = taken or hit
            emitting = parent and hit
        elif op == "else":
            if not stack:
                raise TemplateError(f"{where}: else without if")
            parent, taken = stack[-1]
            stack[-1][1] = True
            emitting = parent and not taken
        elif op == "endif":
            if not stack:
                raise TemplateError(f"{where}: endif without if")
            emitting = stack.pop()[0]
        elif op == "cmd":
            emit(ctx.cmd(_arg(op, arg, where)))
        elif op == "skill":
            emit(f"the `{ctx.cmd(_arg(op, arg, where))}` skill")
        elif op == "loop":
            name = _arg(op, arg, where)
            emit(f"/loop {ctx.cmd(name)}" if ctx.vendor.family_key == "claude" else ctx.cmd(name))
        elif op == "rules":
            emit(ctx.vendor.rules_file)
        elif op == "vendor":
            emit(ctx.vendor.label)
        elif op == "term":
            # a command only the user can run, in their own terminal (Claude Code can also take it
            # in the prompt with a leading `!`)
            if not arg.strip():
                raise TemplateError(f"{where}: {{%term%}} needs a command")
            emit(f"`{arg}` in their own terminal"
                 + (f" (or `! {arg}` in the prompt)" if ctx.vendor.family_key == "claude" else ""))
        else:
            raise TemplateError(f"{where}: unknown tag {{% {m.group(1)} %}}")
    if stack:
        raise TemplateError(f"{where}: unclosed if")
    emit(text[pos:])
    return "".join(out)


def _arg(op: str, arg: str, where: str) -> str:
    if not SKILL_NAME.match(arg):
        raise TemplateError(f"{where}: {{%{op}%}} needs a skill name, got {arg!r}")
    return arg


def _matches(arg: str, ctx: Context, where: str) -> bool:
    from .vendors import VENDORS

    keys = [k.strip() for k in arg.split(",") if k.strip()]
    unknown = [k for k in keys if k not in VENDORS]
    if not keys or unknown:
        raise TemplateError(f"{where}: bad if-condition {arg!r} (vendors: {', '.join(VENDORS)})")
    return ctx.vendor.key in keys or ctx.vendor.family_key in keys


# ----------------------------------------------------------------- skill sources


@dataclass
class SkillSource:
    name: str
    meta: dict
    body: str
    path: Path


def split_frontmatter(text: str, where: str) -> tuple[dict, str]:
    if not text.startswith("---\n"):
        raise TemplateError(f"{where}: missing frontmatter")
    end = text.index("\n---\n", 4)
    meta = yaml.safe_load(text[4:end]) or {}
    return meta, text[end + 5:].lstrip("\n")


def load_skills(src: Path = SRC) -> list[SkillSource]:
    skills = []
    for path in sorted((src / "skills").glob("*/SKILL.md")):
        meta, body = split_frontmatter(path.read_text(encoding="utf-8"), str(path))
        name = meta.get("name") or path.parent.name
        if name != path.parent.name or not SKILL_NAME.match(name):
            raise TemplateError(f"{path}: name {name!r} must match its folder and be kebab-case")
        if not meta.get("description"):
            raise TemplateError(f"{path}: description is required")
        skills.append(SkillSource(name, meta, body, path))
    if not skills:
        raise TemplateError(f"no skills found under {src / 'skills'}")
    return skills


def _frontmatter(data: dict) -> str:
    dumped = yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=10_000)
    return f"---\n{dumped}---\n\n"


def skill_scripts(skill: SkillSource, name: str, src: Path = SRC) -> dict[str, bytes]:
    """The executable helpers a skill carries (frontmatter ``scripts:``): files or folders under
    ``src/scripts/``, copied byte for byte into ``skills/<name>/scripts/``. They are never
    templated: a script behaves the same for every vendor."""
    files: dict[str, bytes] = {}
    for entry in skill.meta.get("scripts", []) or []:
        path = src / "scripts" / entry
        if path.is_file():
            files[f"skills/{name}/scripts/{entry}"] = path.read_bytes()
        elif path.is_dir():
            for f in sorted(p for p in path.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
                files[f"skills/{name}/scripts/{f.relative_to(src / 'scripts').as_posix()}"] = f.read_bytes()
            # when the folder's sources last changed, so a copy can tell whether it is older than another
            # (the artefacts viewer: a publish never replaces a newer live viewer with an older one)
            files[f"skills/{name}/scripts/{entry}/.built.json"] = (json.dumps({"at": source_time(path), "commit": folder_commit(path)}) + "\n").encode()
        else:
            raise TemplateError(f"{skill.path}: script not found: {path}")
    return files


def folder_commit(path: Path) -> str:
    """The last commit that changed a source folder (short), with "+" when it has uncommitted changes; "" outside git."""
    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], cwd=path, capture_output=True, text=True)
    last = git("log", "-1", "--format=%h", "--", ".")
    if last.returncode != 0 or not last.stdout.strip():
        return ""
    dirty = git("status", "--porcelain", "--", ".")
    return last.stdout.strip() + ("+" if dirty.returncode == 0 and dirty.stdout.strip() else "")


def source_time(path: Path) -> str:
    """When a source folder last changed: its last commit's time (UTC); with uncommitted changes, the latest of that
    and when its changed files were last written (so two builds of the same edits stamp the same time, 039); now
    when it isn't in git."""
    import datetime as dt

    def utc(t: dt.datetime) -> str:
        return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], cwd=path, capture_output=True, text=True)

    dirty, last = git("status", "--porcelain", "-z", "--", "."), git("log", "-1", "--format=%cI", "--", ".")
    top = git("rev-parse", "--show-toplevel")
    if dirty.returncode != 0 or top.returncode != 0:
        return utc(dt.datetime.now(dt.timezone.utc))
    times = [dt.datetime.fromisoformat(last.stdout.strip())] if last.returncode == 0 and last.stdout.strip() else []
    root, entries = Path(top.stdout.strip()), [e for e in dirty.stdout.split("\0") if e]
    for e in entries:
        if len(e) < 4 or e[2] != " ":
            continue  # a rename's second (old) path: its new path came first
        f = root / e[3:]
        stamp = f if f.exists() else f.parent  # a deleted file: when its folder last changed
        while not stamp.exists() and stamp != root:
            stamp = stamp.parent
        times.append(dt.datetime.fromtimestamp(stamp.stat().st_mtime, dt.timezone.utc))
    return utc(max(times)) if times else utc(dt.datetime.now(dt.timezone.utc))


def is_executable(rel: str) -> bool:
    """Which built files get the executable bit: the hook, and Python helpers in a skill's scripts/."""
    return rel == "hooks/log_history.py" or ("/scripts/" in rel and rel.endswith(".py"))


def render_skill(skill: SkillSource, ctx: Context) -> dict[str, str]:
    """Return ``{relative_path: content}`` for one skill, under ``skills/<name>/``."""
    where = str(skill.path)
    name = ctx.prefix + skill.name
    manual = bool(skill.meta.get("manual", True))
    fm = {"name": name, "description": render(skill.meta["description"], ctx, where).strip()}
    if manual and ctx.vendor.supports_disable_model_invocation:
        fm["disable-model-invocation"] = True
    for key, value in skill.meta.items():
        if key not in fm and key not in SOURCE_ONLY_KEYS and key != "name":
            fm[key] = value  # pass vendor-agnostic extras straight through
    body = render(skill.body, ctx, where)
    files = {}
    if ctx.vendor.family_key == "antigravity" and len(body.encode("utf-8")) > AGY_SKILL_LIMIT:
        parts = split_body(body, AGY_PART_BUDGET)
        for n, part in enumerate(parts[1:], start=2):
            files[f"skills/{name}/parts/{n}.md"] = part
        body = parts_note(parts, ctx) + parts[0]
    files = {f"skills/{name}/SKILL.md": _frontmatter(fm) + body, **files}

    for ref in skill.meta.get("bundle", []) or []:
        ref_path = SRC / "shared" / ref
        if not ref_path.is_file():
            raise TemplateError(f"{where}: bundled file not found: {ref_path}")
        content = ref_path.read_text(encoding="utf-8")
        if ref_path.suffix == ".md":
            content = render(content, ctx, str(ref_path))
        files[f"skills/{name}/references/{ref}"] = content

    if ctx.vendor.emits_openai_yaml:
        interface = {
            "display_name": skill.meta.get("display_name") or skill.name.replace("-", " ").title(),
            "short_description": render(skill.meta.get("short_description") or fm["description"], ctx, where),
            "default_prompt": render(
                skill.meta.get("default_prompt") or f"Use {{%cmd {skill.name}%}}.", ctx, where
            ),
        }
        doc = {"interface": interface}
        if manual:
            doc["policy"] = {"allow_implicit_invocation": False}
        files[f"skills/{name}/agents/openai.yaml"] = yaml.safe_dump(
            doc, sort_keys=False, allow_unicode=True, width=10_000
        )

    for rel, content in files.items():
        leftover = TAG.search(content)
        if leftover:
            raise TemplateError(f"{rel}: unrendered tag {leftover.group(0)}")
    return files


def split_body(body: str, budget: int) -> list[str]:
    """Cut a skill body into parts of at most ``budget`` bytes: at ``## `` headings where it can, then
    ``### ``, then blank lines or top-level list items; never inside a fenced code block."""
    size = lambda t: len(t.encode("utf-8"))  # noqa: E731
    item = re.compile(r"^(- |\* |\d+\. |\*\*)")
    levels = [lambda ln: ln.startswith("## "), lambda ln: ln.startswith("### "),
              lambda ln: not ln.strip() or bool(item.match(ln))]

    def blocks(text: str, cut) -> list[str]:
        out, cur, fenced = [], [], False
        for line in text.splitlines(keepends=True):
            if cur and not fenced and cut(line):
                out.append("".join(cur))
                cur = []
            cur.append(line)
            if line.lstrip().startswith("```"):
                fenced = not fenced
        return out + (["".join(cur)] if cur else [])

    def pieces(text: str, level: int) -> list[str]:
        if size(text) <= budget or level == len(levels):
            return [text]
        return [p for b in blocks(text, levels[level]) for p in pieces(b, level + 1)]

    parts, cur = [], ""
    for piece in pieces(body, 0):
        if cur and size(cur) + size(piece) > budget:
            parts.append(cur)
            cur = ""
        cur += piece
    return parts + ([cur] if cur else [])


def parts_note(parts: list[str], ctx: Context) -> str:
    lines, last = [], ""
    for n, part in enumerate(parts, start=1):
        found = [ln[3:].strip() for ln in part.splitlines() if ln.startswith("## ")]
        starts_new = part.startswith("## ")
        shown = ([] if starts_new or not last else [f"{last} (continued)"]) + found
        last = found[-1] if found else last
        if n > 1:
            lines.append(f"> - `parts/{n}.md`: {'; '.join(shown) or 'continued'}")
    lines = "\n".join(lines)
    return (f"> **This skill is in {len(parts)} parts**: Antigravity loads only the first "
            f"{AGY_SKILL_LIMIT:,} bytes of a skill, so the rest is in this skill's folder. Before doing "
            f"anything a later part covers, read that part whole with your file tool.\n>\n{lines}\n\n")


# ----------------------------------------------------------------- build


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def version() -> str:
    text = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    return re.search(r'^version\s*=\s*"([^"]+)"', text, re.M).group(1)


def source_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "describe", "--always", "--dirty"],
            capture_output=True, text=True, check=False,
        )
        return out.stdout.strip() or "unknown"
    except OSError:
        return "unknown"


def build_files(ctx: Context, src: Path = SRC) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    for skill in load_skills(src):
        for rel, content in render_skill(skill, ctx).items():
            files[rel] = content.encode("utf-8")
        files.update(skill_scripts(skill, ctx.prefix + skill.name, src))
    if ctx.vendor.key != "antigravity-plugin":  # see plugin_files
        files["hooks/log_history.py"] = (src / "hooks" / "log_history.py").read_bytes()
    own = src / "shared" / "own-artefacts.md"
    if own.is_file():  # the rules section `install --own-artefacts` writes into the rules file
        files[OWN_ARTEFACTS_RULES] = render(own.read_text(encoding="utf-8"), ctx, str(own)).encode("utf-8")
    if ctx.vendor.plugin:
        files.update(plugin_files(ctx, src))
    return files


AGY_RULES = "shared/antigravity-rules.md"
AGY_LOGO = "shared/logo.svg"


def plugin_files(ctx: Context, src: Path = SRC) -> dict[str, bytes]:
    """The plugin manifest and the plugin's own hooks config (a plugin target only)."""
    dump = lambda d: (json.dumps(d, indent=2, ensure_ascii=False) + "\n").encode("utf-8")  # noqa: E731
    description = (f"The johnoscott SDLC skill pack — feature → plan → (loop) → ship. "
                   f"Invoke as {ctx.cmd('feature')}, {ctx.cmd('plan')}, {ctx.cmd('ship')}, …")
    if ctx.vendor.family_key == "antigravity":
        # agy's plugin layout (checked with `agy plugin validate --strict`, agy 1.5.28): plugin.json,
        # skills/, rules/*.md (always-on rules). No hooks.json: a plugin's hook would fire in every agy
        # session on the machine, so agy's history hook is installed per project instead
        # (`sdlc install -v antigravity --scope project --hook --no-skills`)
        rules = (src / AGY_RULES).read_text(encoding="utf-8")
        return {
            "plugin.json": dump({"name": ctx.namespace, "version": version(), "description": description,
                                 "logo": "assets/logo.svg"}),
            "assets/logo.svg": (src / AGY_LOGO).read_bytes(),
            "rules/AGENTS.md": ("---\ntrigger: always_on\n---\n\n"
                                + render(rules, ctx, str(src / AGY_RULES))).encode("utf-8"),
        }
    manifest = {
        "$schema": "https://anthropic.com/claude-code/plugin.schema.json",
        "name": ctx.namespace,
        "version": version(),
        "description": description,
    }
    hooks = {
        "description": "SDLC: log each turn into changes/NNN-*/NNN.01-HISTORY.md on feature/NNN-* branches",
        "hooks": {"Stop": [{"hooks": [{"type": "command", "command": ctx.vendor.hook_command("user"),
                                       "timeout": 30}]}]},
    }
    return {".claude-plugin/plugin.json": dump(manifest), "hooks/hooks.json": dump(hooks)}


def build(ctx: Context, out_root: Path = DIST) -> Path:
    """Write ``dist/<vendor>/`` from scratch and return it."""
    files = build_files(ctx)
    out = out_root / ctx.vendor.key
    if out.exists():
        shutil.rmtree(out)
    for rel, data in files.items():
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    for rel in files:
        if is_executable(rel):
            (out / rel).chmod(0o755)
    manifest = {
        "vendor": ctx.vendor.key,
        "prefix": ctx.prefix,
        "namespace": ctx.namespace,
        "version": version(),
        "source": source_commit(),
        "files": {rel: sha256(data) for rel, data in sorted(files.items())},
    }
    (out / "BUILD.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return out
