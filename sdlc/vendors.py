"""Vendor targets: every vendor-specific fact lives here and nowhere else.

A vendor answers four questions:

1. How is a skill invoked by the user?           ``invoke_prefix``  (``/feature`` vs ``$feature``)
2. What is the project rules file called?        ``rules_file``     (``CLAUDE.md`` vs ``AGENTS.md``)
3. Where do skills live, per scope?              ``skills_dir``
4. How is a Stop hook wired, per scope?          ``hook_*`` + ``hook_entry()``

Paths were checked against each vendor's docs in 2026-11 — see README.md "Vendor reference" for
the sources. When a vendor moves a directory, this file is the only edit.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

# The marker that identifies OUR hook entry inside a shared hooks config, so install/uninstall
# can find and replace it without touching anyone else's hooks.
HOOK_MARKER = "sdlc/log_history.py"


@dataclass(frozen=True)
class Vendor:
    key: str
    label: str
    invoke_prefix: str
    rules_file: str
    # skill directory, relative to the project root / the home directory
    project_skills_dir: str
    user_skills_dir: str
    # hooks config file + where the hook script is installed, relative to project root / home
    project_hook_config: str
    user_hook_config: str
    project_hook_script: str
    user_hook_script: str
    # frontmatter keys this vendor understands, beyond name + description
    supports_disable_model_invocation: bool = False
    # emit Codex's agents/openai.yaml alongside SKILL.md
    emits_openai_yaml: bool = False
    # other directories this vendor ALSO scans for skills (duplicate-detection warnings)
    also_reads: tuple = ()
    # where earlier versions of the pack installed this vendor's skills: an install found there is moved
    legacy_skills_dirs: tuple = ()
    notes: tuple = field(default_factory=tuple)
    # a PLUGIN target builds one self-contained Claude Code plugin named by the namespace: it
    # installs as a directory <skills-dir>/<namespace>/ (Claude Code loads it as
    # <namespace>@skills-dir) and its skills are invoked as /<namespace>:<skill>. It owns its
    # hooks/hooks.json, so nothing is merged into the user's settings.
    plugin: bool = False
    # the vendor whose {%if%} branches and conventions this target shares (default: its own key)
    family: str = ""
    # --own-artefacts: the user-scope rules file (relative to home; "" when the vendor keeps user
    # rules somewhere other than a file), the settings file that holds a permissions deny list, and
    # the vendor's own publishing tools to deny there
    user_rules_file: str = ""
    settings_file: str = ""
    publish_tools: tuple = ()

    def rules_path(self, scope: str, root: Path) -> Path | None:
        if scope == "project":
            return root / self.rules_file
        return root / self.user_rules_file if self.user_rules_file else None

    @property
    def family_key(self) -> str:
        return self.family or self.key

    def skills_dir(self, scope: str, root: Path, namespace: str = "") -> Path:
        base = root / (self.project_skills_dir if scope == "project" else self.user_skills_dir)
        if self.plugin:
            if not namespace:
                raise ValueError(f"{self.key} needs a namespace (the plugin name)")
            return base / namespace
        return base

    def hook_config_path(self, scope: str, root: Path) -> Path:
        return root / (self.project_hook_config if scope == "project" else self.user_hook_config)

    def hook_script_path(self, scope: str, root: Path) -> Path:
        return root / (self.project_hook_script if scope == "project" else self.user_hook_script)

    def hook_command(self, scope: str) -> str:
        return _HOOK_COMMANDS[self.key](self, scope)

    def add_hook(self, config: dict, scope: str) -> dict:
        """Return ``config`` with our Stop hook present exactly once (idempotent)."""
        config = remove_hook(config)
        _HOOK_ADDERS[self.key](config, self.hook_command(scope))
        return config


def _py(script: str) -> str:
    # -B: never write __pycache__ next to the hook (it would show up as an untracked file).
    return f'python3 -B "{script}"'


def _cmd_claude(v: Vendor, scope: str) -> str:
    if scope == "project":
        return _py(f"$CLAUDE_PROJECT_DIR/{v.project_hook_script}") + " --agent claude"
    return _py(f"$HOME/{v.user_hook_script}") + " --agent claude"


def _cmd_claude_plugin(v: Vendor, scope: str) -> str:
    # The plugin carries its own copy of the hook; Claude Code sets CLAUDE_PLUGIN_ROOT for it.
    return _py("${CLAUDE_PLUGIN_ROOT}/hooks/log_history.py") + " --agent claude"


def _cmd_codex(v: Vendor, scope: str) -> str:
    if scope == "project":
        return _py(f"$(git rev-parse --show-toplevel)/{v.project_hook_script}") + " --agent codex"
    return _py(f"$HOME/{v.user_hook_script}") + " --agent codex"


def _cmd_cursor(v: Vendor, scope: str) -> str:
    # Cursor runs project hooks from the project root and user hooks from ~/.cursor/.
    if scope == "project":
        return _py(v.project_hook_script) + " --agent cursor"
    return _py(f"$HOME/{v.user_hook_script}") + " --agent cursor"


def _cmd_antigravity(v: Vendor, scope: str) -> str:
    # Antigravity documents no project-dir env var; resolve the repo the same way Codex does.
    if scope == "project":
        return _py(f"$(git rev-parse --show-toplevel)/{v.project_hook_script}") + " --agent antigravity"
    return _py(f"$HOME/{v.user_hook_script}") + " --agent antigravity"


def _cmd_antigravity_plugin(v: Vendor, scope: str) -> str:
    # agy runs a plugin's hook commands in the plugin folder (checked, agy 1.5.28). It also sets
    # $PLUGIN_ROOT, but `agy plugin validate` warns that older versions don't, so use the folder.
    return _py("./hooks/log_history.py") + " --agent antigravity"


_HOOK_COMMANDS: dict[str, Callable[[Vendor, str], str]] = {
    "claude": _cmd_claude,
    "claude-plugin": _cmd_claude_plugin,
    "codex": _cmd_codex,
    "cursor": _cmd_cursor,
    "antigravity": _cmd_antigravity,
    "antigravity-plugin": _cmd_antigravity_plugin,
}


# ----------------------------------------------------------------- hooks-config shapes


def _add_claude(config: dict, command: str) -> None:
    # settings.json: {"hooks": {"Stop": [{"matcher": "", "hooks": [{"type": "command", ...}]}]}}
    stop = config.setdefault("hooks", {}).setdefault("Stop", [])
    stop.append({"matcher": "", "hooks": [{"type": "command", "command": command}]})


def _add_codex(config: dict, command: str) -> None:
    # hooks.json: {"hooks": {"Stop": [{"hooks": [{"type": "command", ...}]}]}}
    stop = config.setdefault("hooks", {}).setdefault("Stop", [])
    stop.append({
        "hooks": [{
            "type": "command",
            "command": command,
            "timeout": 30,
            "statusMessage": "Recording feature history",
        }]
    })


def _add_cursor(config: dict, command: str) -> None:
    # hooks.json: {"version": 1, "hooks": {"stop": [{"command": ...}]}}
    config.setdefault("version", 1)
    config.setdefault("hooks", {}).setdefault("stop", []).append({"command": command, "timeout": 30})


def _add_antigravity(config: dict, command: str) -> None:
    # hooks.json: {"<hook-name>": {"enabled": true, "Stop": [{"type": "command", ...}]}}
    config["sdlc-history"] = {
        "enabled": True,
        "Stop": [{"type": "command", "command": command, "timeout": 30}],
    }


_HOOK_ADDERS: dict[str, Callable[[dict, str], None]] = {
    "claude": _add_claude,
    "codex": _add_codex,
    "cursor": _add_cursor,
    "antigravity": _add_antigravity,
}


def _mentions_marker(node) -> bool:
    return HOOK_MARKER in json.dumps(node)


def remove_hook(config: dict) -> dict:
    """Strip every entry that runs our hook, from any of the four shapes. Leaves the rest alone."""
    config = json.loads(json.dumps(config))  # deep copy
    config.pop("sdlc-history", None)  # antigravity named hook
    hooks = config.get("hooks")
    if isinstance(hooks, dict):
        for event in list(hooks):
            entries = hooks[event]
            if not isinstance(entries, list):
                continue
            kept = []
            for entry in entries:
                if isinstance(entry, dict) and isinstance(entry.get("hooks"), list):
                    inner = [h for h in entry["hooks"] if not _mentions_marker(h)]
                    if not inner:
                        continue
                    entry = {**entry, "hooks": inner}
                elif _mentions_marker(entry):
                    continue
                kept.append(entry)
            if kept:
                hooks[event] = kept
            else:
                del hooks[event]
        if not hooks:
            del config["hooks"]
    if list(config) == ["version"]:
        config.clear()  # a cursor config holding nothing but our entry
    return config


# Claude's own artifact publishing (the claude-artifacts MCP server): denied by --own-artefacts.
# Its read-only and guidance tools stay allowed.
CLAUDE_PUBLISH_TOOLS = (
    "mcp__claude-artifacts__publish_version",
    "mcp__claude-artifacts__publish_files",
    "mcp__claude-artifacts__edit_version",
)

# ----------------------------------------------------------------- the targets

VENDORS: dict[str, Vendor] = {
    v.key: v
    for v in (
        Vendor(
            key="claude",
            label="Claude Code",
            invoke_prefix="/",
            rules_file="CLAUDE.md",
            project_skills_dir=".claude/skills",
            user_skills_dir=".claude/skills",
            project_hook_config=".claude/settings.json",
            user_hook_config=".claude/settings.json",
            project_hook_script=".claude/hooks/sdlc/log_history.py",
            user_hook_script=".claude/hooks/sdlc/log_history.py",
            supports_disable_model_invocation=True,
            user_rules_file=".claude/CLAUDE.md",
            settings_file=".claude/settings.json",
            publish_tools=CLAUDE_PUBLISH_TOOLS,
        ),
        Vendor(
            key="claude-plugin",
            label="Claude Code plugin",
            invoke_prefix="/",
            rules_file="CLAUDE.md",
            project_skills_dir=".claude/skills",
            user_skills_dir=".claude/skills",
            # inside the plugin directory, not merged into anyone's settings
            project_hook_config="hooks/hooks.json",
            user_hook_config="hooks/hooks.json",
            project_hook_script="hooks/log_history.py",
            user_hook_script="hooks/log_history.py",
            supports_disable_model_invocation=True,
            plugin=True,
            family="claude",
            user_rules_file=".claude/CLAUDE.md",
            settings_file=".claude/settings.json",
            publish_tools=CLAUDE_PUBLISH_TOOLS,
        ),
        Vendor(
            key="codex",
            label="OpenAI Codex",
            invoke_prefix="$",
            rules_file="AGENTS.md",
            # .codex/skills, which Codex reads and Antigravity doesn't (checked: Codex 0.160.1, agy 1.5.28).
            # Codex also reads .agents/skills, but so does agy, which would show every skill twice beside its
            # plugin; installs made there before 032 are moved
            project_skills_dir=".codex/skills",
            user_skills_dir=".codex/skills",
            legacy_skills_dirs=(".agents/skills",),
            also_reads=(".agents/skills",),
            project_hook_config=".codex/hooks.json",
            user_hook_config=".codex/hooks.json",
            project_hook_script=".codex/hooks/sdlc/log_history.py",
            user_hook_script=".codex/hooks/sdlc/log_history.py",
            emits_openai_yaml=True,
            user_rules_file=".codex/AGENTS.md",
            notes=(
                "Codex only loads project hooks in a trusted workspace; review the new hook "
                "with /hooks after reopening the project.",
            ),
        ),
        Vendor(
            key="cursor",
            label="Cursor",
            invoke_prefix="/",
            rules_file="AGENTS.md",
            project_skills_dir=".cursor/skills",
            user_skills_dir=".cursor/skills",
            project_hook_config=".cursor/hooks.json",
            user_hook_config=".cursor/hooks.json",
            project_hook_script=".cursor/hooks/sdlc/log_history.py",
            user_hook_script=".cursor/hooks/sdlc/log_history.py",
            supports_disable_model_invocation=True,
            also_reads=(".agents/skills", ".claude/skills", ".codex/skills"),
        ),
        Vendor(
            key="antigravity",
            label="Google Antigravity",
            invoke_prefix="/",
            rules_file="AGENTS.md",
            project_skills_dir=".agents/skills",
            user_skills_dir=".gemini/config/skills",
            project_hook_config=".agents/hooks.json",
            user_hook_config=".gemini/config/hooks.json",
            project_hook_script=".agents/hooks/sdlc/log_history.py",
            user_hook_script=".gemini/config/hooks/sdlc/log_history.py",
            user_rules_file=".gemini/GEMINI.md",
            # agy also loads ~/.agents/skills, where a user-scope Codex install lives
            also_reads=(".agents/skills",),
            notes=(
                "Antigravity has no 'manual only' skill flag; skills may be picked up "
                "autonomously from their description.",
            ),
        ),
        Vendor(
            key="antigravity-plugin",
            label="Google Antigravity plugin",
            invoke_prefix="/",
            rules_file="AGENTS.md",
            # agy loads plugins from ~/.gemini/config/plugins/<name>/, switched on in
            # ~/.gemini/config/config.json; there is no project-scope plugin
            project_skills_dir=".gemini/config/plugins",
            user_skills_dir=".gemini/config/plugins",
            # unused: the agy plugin carries no hook (it would fire in every agy session); agy's
            # history hook goes into a project with `-v antigravity --scope project --no-skills`
            project_hook_config="hooks.json",
            user_hook_config="hooks.json",
            project_hook_script="hooks/log_history.py",
            user_hook_script="hooks/log_history.py",
            plugin=True,
            family="antigravity",
            user_rules_file=".gemini/GEMINI.md",
            also_reads=(".agents/skills", ".gemini/config/skills"),
            notes=(
                "Antigravity has no 'manual only' skill flag; skills may be picked up "
                "autonomously from their description.",
            ),
        ),
    )
}


# What `-v all` means: one install per agent. A plugin is an alternative to the plain install of
# its agent, not an addition to it, so it is always named explicitly.
ALL = [k for k, v in VENDORS.items() if not v.plugin]

DEFAULT_NAMESPACE = "sdlc"


def get(key: str) -> Vendor:
    try:
        return VENDORS[key]
    except KeyError:
        raise KeyError(f"unknown vendor {key!r} — choose from: {', '.join(VENDORS)}") from None
