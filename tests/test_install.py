import json

import pytest

from sdlc import installer, render
from sdlc.vendors import ALL, HOOK_MARKER, VENDORS, remove_hook

PLUGIN = VENDORS["claude-plugin"]


@pytest.fixture
def built(tmp_path):
    out = tmp_path / "dist"

    def _build(key, prefix="", namespace=""):
        return render.build(render.Context(VENDORS[key], prefix, namespace), out)

    return _build


def symbols(report):
    return [line.split()[0] for line in report.lines]


@pytest.mark.parametrize("key", ALL)
@pytest.mark.parametrize("scope", ["project", "user"])
def test_install_is_idempotent_and_uninstall_is_exact(tmp_path, built, key, scope):
    v = VENDORS[key]
    root = tmp_path / "root"
    root.mkdir()
    build_dir = built(key)

    first = installer.install(v, scope, root, build_dir=build_dir, hook=True)
    assert "+" in symbols(first) and first.skipped == 0
    assert (v.skills_dir(scope, root) / "feature" / "SKILL.md").exists()
    assert v.hook_script_path(scope, root).exists()
    cfg = json.loads(v.hook_config_path(scope, root).read_text())
    assert HOOK_MARKER in json.dumps(cfg)

    second = installer.install(v, scope, root, build_dir=build_dir, hook=True)
    assert set(symbols(second)) == {"="}
    assert json.loads(v.hook_config_path(scope, root).read_text()) == cfg  # hook not duplicated

    assert installer.status(v, scope, root)

    installer.uninstall(v, scope, root)
    assert not v.skills_dir(scope, root).exists() or not any(v.skills_dir(scope, root).rglob("*"))
    assert not v.hook_config_path(scope, root).exists()  # held only our hook
    assert installer.status(v, scope, root) is None


def test_local_edits_are_protected_and_force_overwrites(tmp_path, built):
    v = VENDORS["claude"]
    build_dir = built("claude")
    installer.install(v, "project", tmp_path, build_dir=build_dir)
    skill = v.skills_dir("project", tmp_path) / "ship" / "SKILL.md"
    skill.write_text("my edit\n")

    report = installer.install(v, "project", tmp_path, build_dir=build_dir)
    assert report.skipped == 1 and skill.read_text() == "my edit\n"

    report = installer.install(v, "project", tmp_path, build_dir=build_dir, force=True)
    assert "!" in symbols(report) and skill.read_text() != "my edit\n"


def test_reinstall_updates_unedited_files_and_drops_unshipped(tmp_path, built):
    v = VENDORS["codex"]
    build_dir = built("codex")
    installer.install(v, "project", tmp_path, build_dir=build_dir)
    skills = v.skills_dir("project", tmp_path)
    # simulate an older install: one file had other content, one skill no longer ships
    manifest = json.loads((skills / installer.MANIFEST).read_text())
    old = skills / "plan" / "SKILL.md"
    old.write_text("old build\n")
    gone = skills / "retired" / "SKILL.md"
    gone.parent.mkdir()
    gone.write_text("retired\n")
    manifest["files"][str(old.relative_to(tmp_path))] = render.sha256(b"old build\n")
    manifest["files"][str(gone.relative_to(tmp_path))] = render.sha256(b"retired\n")
    (skills / installer.MANIFEST).write_text(json.dumps(manifest))

    report = installer.install(v, "project", tmp_path, build_dir=build_dir)
    assert "^" in symbols(report) and "-" in symbols(report)
    assert old.read_text() != "old build\n"
    assert not gone.parent.exists()


def test_existing_hooks_are_preserved(tmp_path, built):
    v = VENDORS["claude"]
    cfg = v.hook_config_path("project", tmp_path)
    cfg.parent.mkdir(parents=True)
    theirs = {"model": "sonnet", "hooks": {"Stop": [{"matcher": "", "hooks": [{"type": "command", "command": "say done"}]}]}}
    cfg.write_text(json.dumps(theirs))

    installer.install(v, "project", tmp_path, build_dir=built("claude"))
    merged = json.loads(cfg.read_text())
    assert len(merged["hooks"]["Stop"]) == 2 and merged["model"] == "sonnet"

    installer.uninstall(v, "project", tmp_path)
    assert json.loads(cfg.read_text()) == theirs


def test_another_vendors_record_in_the_folder_refuses(tmp_path, built):
    skills = tmp_path / ".agents" / "skills"
    skills.mkdir(parents=True)
    (skills / installer.MANIFEST).write_text(json.dumps({"vendor": "codex", "files": {}}))
    with pytest.raises(installer.InstallError, match="already holds the codex build"):
        installer.install(VENDORS["antigravity"], "project", tmp_path, build_dir=built("antigravity"))


def test_cursor_warns_about_duplicate_skills_it_also_reads(tmp_path, built):
    installer.install(VENDORS["claude"], "project", tmp_path, build_dir=built("claude"))
    report = installer.install(VENDORS["cursor"], "project", tmp_path, build_dir=built("cursor"))
    assert any("appear twice" in w for w in report.warnings)


def test_dry_run_writes_nothing(tmp_path, built):
    home = tmp_path / "home"
    home.mkdir()
    installer.install(VENDORS["cursor"], "user", home, build_dir=built("cursor"), dry_run=True)
    assert not any(home.rglob("*"))


def test_hook_off_by_flag_removes_previous_entry(tmp_path, built):
    v = VENDORS["cursor"]
    build_dir = built("cursor")
    installer.install(v, "project", tmp_path, build_dir=build_dir, hook=True)
    installer.install(v, "project", tmp_path, build_dir=build_dir, hook=False)
    assert not v.hook_config_path("project", tmp_path).exists()
    assert not v.hook_script_path("project", tmp_path).exists()


@pytest.mark.parametrize("key", ALL)
def test_remove_hook_inverts_add_hook(key):
    v = VENDORS[key]
    assert remove_hook(v.add_hook({}, "project")) == {}


# ----------------------------------------------------------------- claude-plugin


def test_plugin_installs_as_one_directory_and_uninstalls_exactly(tmp_path, built):
    scope = "user"
    root = tmp_path / "root"
    root.mkdir()
    build_dir = built("claude-plugin", namespace="dv")
    pdir = root / ".claude" / "skills" / "dv"

    first = installer.install(PLUGIN, scope, root, build_dir=build_dir, hook=True)
    assert first.skipped == 0
    manifest = json.loads((pdir / ".claude-plugin" / "plugin.json").read_text())
    assert manifest["name"] == "dv"
    assert (pdir / "skills" / "ship" / "SKILL.md").exists()
    assert "/dv:ship" in (pdir / "skills" / "ship" / "SKILL.md").read_text()
    hooks = json.loads((pdir / "hooks" / "hooks.json").read_text())
    assert "${CLAUDE_PLUGIN_ROOT}/hooks/log_history.py" in json.dumps(hooks)
    assert (pdir / "hooks" / "log_history.py").stat().st_mode & 0o111
    assert not (root / ".claude" / "settings.json").exists()  # nothing merged into settings

    assert set(symbols(installer.install(PLUGIN, scope, root, build_dir=build_dir, hook=True))) == {"="}
    assert installer.plugin_namespaces(PLUGIN, scope, root) == ["dv"]
    assert "/dv:<skill>" in installer.status(PLUGIN, scope, root, "dv")

    installer.uninstall(PLUGIN, scope, root, namespace="dv")
    assert not pdir.exists()
    assert installer.plugin_namespaces(PLUGIN, scope, root) == []


def test_plugin_namespaces_live_side_by_side(tmp_path, built):
    installer.install(PLUGIN, "user", tmp_path, build_dir=built("claude-plugin", namespace="sdlc"))
    installer.install(PLUGIN, "user", tmp_path, build_dir=built("claude-plugin", namespace="dlc"))
    assert installer.plugin_namespaces(PLUGIN, "user", tmp_path) == ["dlc", "sdlc"]

    installer.uninstall(PLUGIN, "user", tmp_path, namespace="dlc")
    assert installer.plugin_namespaces(PLUGIN, "user", tmp_path) == ["sdlc"]
    assert (tmp_path / ".claude" / "skills" / "sdlc" / "skills" / "ship" / "SKILL.md").exists()


def test_plugin_without_hook_ships_no_hooks(tmp_path, built):
    installer.install(PLUGIN, "user", tmp_path, build_dir=built("claude-plugin"), hook=False)
    pdir = tmp_path / ".claude" / "skills" / "sdlc"
    assert (pdir / ".claude-plugin" / "plugin.json").exists() and not (pdir / "hooks").exists()
    assert "hook off" in installer.status(PLUGIN, "user", tmp_path, "sdlc")


def test_plugin_refuses_project_scope(tmp_path, built):
    with pytest.raises(installer.InstallError, match="only from ~/.claude/skills"):
        installer.install(PLUGIN, "project", tmp_path, build_dir=built("claude-plugin"))
    assert not (tmp_path / ".claude").exists()


def test_plugin_refuses_a_directory_it_did_not_install(tmp_path, built):
    taken = tmp_path / ".claude" / "skills" / "ship"
    taken.mkdir(parents=True)
    (taken / "SKILL.md").write_text("someone else's skill\n")
    with pytest.raises(installer.InstallError, match="not installed by sdlc"):
        installer.install(PLUGIN, "user", tmp_path, build_dir=built("claude-plugin", namespace="ship"))
    assert (taken / "SKILL.md").read_text() == "someone else's skill\n"


def test_plugin_beside_plain_claude_install_warns_both_ways(tmp_path, built):
    installer.install(VENDORS["claude"], "user", tmp_path, build_dir=built("claude"))
    report = installer.install(PLUGIN, "user", tmp_path, build_dir=built("claude-plugin"))
    assert any("plain Claude install" in w for w in report.warnings)
    report = installer.install(VENDORS["claude"], "user", tmp_path, build_dir=built("claude"))
    assert any("'sdlc' plugin is also installed" in w for w in report.warnings)


# ----------------------------------------------------------------- --own-artefacts

def test_own_artefacts_adds_rule_and_deny_and_uninstall_takes_back_only_ours(tmp_path, built):
    v = VENDORS["claude"]
    (tmp_path / "CLAUDE.md").write_text("# My project\n\nMy own rules.\n")
    settings = tmp_path / ".claude" / "settings.json"
    settings.parent.mkdir()
    settings.write_text(json.dumps({"permissions": {"deny": ["Bash(rm:*)", v.publish_tools[0]]}}))
    build_dir = built("claude")

    installer.install(v, "project", tmp_path, build_dir=build_dir, hook=False, own_artefacts=True)
    rules = (tmp_path / "CLAUDE.md").read_text()
    assert rules.startswith("# My project") and rules.count(installer.OWN_START) == 1
    assert "/artefacts" in rules and "/artifact-capabilities" in rules and "/artifact-diagramming" in rules
    deny = json.loads(settings.read_text())["permissions"]["deny"]
    assert set(v.publish_tools) <= set(deny) and "Bash(rm:*)" in deny
    assert not any(p.match("rules/*") for p in (tmp_path / ".claude").rglob("*"))  # never installed as a file

    again = installer.install(v, "project", tmp_path, build_dir=build_dir, hook=False)  # None: keep it
    assert set(symbols(again)) == {"="}
    assert (tmp_path / "CLAUDE.md").read_text() == rules

    installer.uninstall(v, "project", tmp_path)
    assert (tmp_path / "CLAUDE.md").read_text() == "# My project\n\nMy own rules.\n"
    # the user's own deny entries stay, including the one that was already there before us
    assert json.loads(settings.read_text())["permissions"]["deny"] == ["Bash(rm:*)", v.publish_tools[0]]


def test_no_own_artefacts_removes_it_and_a_created_rules_file(tmp_path, built):
    v = VENDORS["claude"]
    build_dir = built("claude")
    installer.install(v, "project", tmp_path, build_dir=build_dir, hook=False, own_artefacts=True)
    assert (tmp_path / "CLAUDE.md").exists()
    installer.install(v, "project", tmp_path, build_dir=build_dir, hook=False, own_artefacts=False)
    assert not (tmp_path / "CLAUDE.md").exists()
    assert not (tmp_path / ".claude" / "settings.json").exists()


def test_own_artefacts_plugin_writes_user_rules_and_settings(tmp_path, built):
    installer.install(PLUGIN, "user", tmp_path, build_dir=built("claude-plugin", namespace="sdlc"),
                      hook=False, own_artefacts=True)
    rules = (tmp_path / ".claude" / "CLAUDE.md").read_text()
    assert "/sdlc:artefacts" in rules
    assert json.loads((tmp_path / ".claude" / "settings.json").read_text())["permissions"]["deny"]


@pytest.mark.parametrize("key,scope,rules_file", [("codex", "project", "AGENTS.md"),
                                                   ("codex", "user", ".codex/AGENTS.md"),
                                                   ("antigravity", "user", ".gemini/GEMINI.md")])
def test_own_artefacts_other_vendors_get_the_rule_without_a_deny(tmp_path, built, key, scope, rules_file):
    v = VENDORS[key]
    installer.install(v, scope, tmp_path, build_dir=built(key), hook=False, own_artefacts=True)
    text = (tmp_path / rules_file).read_text()
    assert "artefacts" in text and "mcp__claude-artifacts" not in text and "/artifact-capabilities" not in text


def test_own_artefacts_cursor_user_scope_warns(tmp_path, built):
    report = installer.install(VENDORS["cursor"], "user", tmp_path, build_dir=built("cursor"), hook=False,
                               own_artefacts=True)
    assert any("outside a file" in w for w in report.warnings)
