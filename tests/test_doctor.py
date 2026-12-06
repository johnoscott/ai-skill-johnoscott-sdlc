import json
import subprocess
from pathlib import Path

import pytest

from sdlc import doctor, installer, render
from sdlc.vendors import VENDORS

CLAUDE, PLUGIN = VENDORS["claude"], VENDORS["claude-plugin"]
REAL_RUN = subprocess.run


def ok_run(args, **kw):
    """Fake subprocess.run for the external tools: gh authenticated, python3 is 3.11; git is real."""
    if args[0] == "git":
        return REAL_RUN(args, **kw)
    out = "3.11" if "-c" in args else ""
    return subprocess.CompletedProcess(args, 0, stdout=out, stderr="")


def which_all(tool):
    return f"/usr/bin/{tool}"


@pytest.fixture
def env(tmp_path):
    project, home = tmp_path / "proj", tmp_path / "home"
    project.mkdir()
    home.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(project)], check=True)
    out = tmp_path / "dist"

    def install(v, scope, namespace="", prefix="", hook=None):
        build = render.build(render.Context(v, prefix, namespace), out / f"{v.key}-{namespace or prefix}")
        root = project if scope == "project" else home
        installer.install(v, scope, root, build_dir=build,
                          hook=(scope == "project") if hook is None else hook)

    def diagnose(**kw):
        return doctor.diagnose(project, home, which=kw.get("which", which_all), run=kw.get("run", ok_run))

    return project, home, install, diagnose


def levels(report, section=None):
    return [(f.level, f.message) for f in report.findings if section is None or f.section == section]


def has(report, level, text):
    return any(f.level == level and text in f.message for f in report.findings)


def test_nothing_installed_is_an_error_with_a_fix(env):
    _, _, _, diagnose = env
    report = diagnose()
    assert has(report, doctor.ERROR, "Nothing from the pack is installed")
    assert any("sdlc install" in r for r in report.recommendations())


def test_fresh_install_matches_src(env):
    _, _, install, diagnose = env
    install(CLAUDE, "project")
    report = diagnose()
    assert has(report, doctor.OK, "matches src/")
    assert report.errors == 0


def test_an_install_behind_src_recommends_reinstall(env):
    project, _, install, diagnose = env
    install(CLAUDE, "project")
    mpath = installer.manifest_path(CLAUDE, "project", project)
    m = json.loads(mpath.read_text())
    rel = next(r for r in m["files"] if r.endswith("plan/SKILL.md"))
    (project / rel).write_text("old build\n")
    m["files"][rel] = render.sha256(b"old build\n")  # as if an older build installed it
    mpath.write_text(json.dumps(m))

    report = diagnose()
    assert has(report, doctor.WARN, "behind src/")
    assert any(r.startswith("uv run sdlc install -v claude --scope project") for r in report.recommendations())


def test_edited_and_missing_files(env):
    project, _, install, diagnose = env
    install(CLAUDE, "project")
    skills = CLAUDE.skills_dir("project", project)
    (skills / "ship" / "SKILL.md").write_text("mine\n")
    (skills / "plan" / "SKILL.md").unlink()
    report = diagnose()
    assert has(report, doctor.WARN, "edited since install")
    assert has(report, doctor.ERROR, "missing")


def test_hook_entry_removed_from_settings_is_an_error(env):
    project, _, install, diagnose = env
    install(CLAUDE, "project", hook=True)
    (project / ".claude" / "settings.json").write_text("{}")
    assert has(diagnose(), doctor.ERROR, "Stop hook entry is gone")


def test_plain_claude_collides_with_builtins_and_plugin_does_not(env):
    _, _, install, diagnose = env
    install(CLAUDE, "user", hook=False)
    report = diagnose()
    assert has(report, doctor.WARN, "/ship")
    assert any("claude-plugin" in r for r in report.recommendations())


def test_plain_and_plugin_together_and_two_hooks(env):
    _, _, install, diagnose = env
    install(CLAUDE, "project", hook=True)
    install(PLUGIN, "user", namespace="sdlc", hook=True)
    report = diagnose()
    assert has(report, doctor.WARN, "both active")
    assert has(report, doctor.WARN, "2 Claude Stop hooks")


def test_no_hook_anywhere_recommends_an_exact_command(env):
    _, _, install, diagnose = env
    install(PLUGIN, "user", namespace="dv", hook=False)
    report = diagnose()
    assert has(report, doctor.WARN, "No install has the Stop hook")
    assert "uv run sdlc install -v claude-plugin --scope user --namespace dv --hook" in report.recommendations()


def test_not_a_git_repo(tmp_path):
    (tmp_path / "p").mkdir()
    report = doctor.diagnose(tmp_path / "p", tmp_path, which=which_all, run=ok_run)
    assert has(report, doctor.ERROR, "not a git repo")


def test_plain_repo_needs_no_setup(env):
    _, _, install, diagnose = env
    install(CLAUDE, "project")
    report = diagnose()
    assert has(report, doctor.OK, "A plain repo")
    assert has(report, doctor.INFO, "No sdlc.yaml")
    assert report.readiness == {}


def test_sdlc_yaml_is_checked(env, tmp_path):
    project, _, install, diagnose = env
    install(CLAUDE, "project")
    (project / "sdlc.yaml").write_text("hooks: {ship: Scripts/ship, number: null}\nnumbrs: {pad: 3}\n")
    report = diagnose()
    assert has(report, doctor.WARN, "unknown key(s) numbrs")
    assert has(report, doctor.WARN, "hook ship: Scripts/ship not found")
    assert report.readiness == {"ship": ["Scripts/ship"]}
    (project / "Scripts").mkdir()
    (project / "Scripts" / "ship").write_text("")
    assert diagnose().readiness == {}
    (project / "sdlc.yaml").write_text("hooks: [\n")
    assert has(diagnose(), doctor.ERROR, "sdlc.yaml does not parse")


def test_workspace_child_is_recognised_and_must_be_listed(tmp_path):
    ws = tmp_path / "ws"
    child = ws / "apps" / "myapp"
    child.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(child)], check=True)
    (ws / "workspace.yaml").write_text("repos: []\n")

    report = doctor.diagnose(child, tmp_path / "home", which=which_all, run=ok_run)
    assert has(report, doctor.INFO, "A child of the workspace")
    assert has(report, doctor.WARN, "not listed")

    (ws / "workspace.yaml").write_text("repos:\n  - name: myapp\n    path: apps/myapp\n")
    assert not has(doctor.diagnose(child, tmp_path / "home", which=which_all, run=ok_run),
                   doctor.WARN, "not listed")


def test_tools_missing_gh_unauthenticated_and_old_python(env):
    _, _, install, diagnose = env
    install(CLAUDE, "project", hook=True)

    def run(args, **kw):
        if args[0] == "git":
            return REAL_RUN(args, **kw)
        if args[:2] == ["gh", "auth"]:
            return subprocess.CompletedProcess(args, 1, "", "")
        return subprocess.CompletedProcess(args, 0, stdout="3.8", stderr="")

    report = diagnose(run=run)
    assert has(report, doctor.WARN, "gh is not authenticated")
    assert has(report, doctor.ERROR, "older than 3.9")

    report = diagnose(which=lambda t: None if t == "gh" else f"/usr/bin/{t}")
    assert has(report, doctor.ERROR, "gh is not on PATH")


def test_cli_exit_status(env, monkeypatch):
    from click.testing import CliRunner

    from sdlc.cli import cli

    project, home, install, _ = env
    monkeypatch.setattr(doctor.shutil, "which", which_all)
    monkeypatch.setattr(doctor.subprocess, "run", ok_run)
    runner = CliRunner()
    args = ["doctor", "--project-dir", str(project), "--home", str(home)]
    assert runner.invoke(cli, args).exit_code == 1  # nothing installed
    install(CLAUDE, "project")
    result = runner.invoke(cli, args)
    assert result.exit_code == 0, result.output
    assert "Recommendations" in result.output and "skills:" in result.output


def test_doctor_never_writes(env):
    project, home, install, diagnose = env
    install(CLAUDE, "project")
    before = sorted((p, p.stat().st_mtime_ns) for p in Path(project).rglob("*") if ".git" not in p.parts)
    diagnose()
    after = sorted((p, p.stat().st_mtime_ns) for p in Path(project).rglob("*") if ".git" not in p.parts)
    assert before == after
