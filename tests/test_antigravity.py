"""030: Google Antigravity (agy) as a first-class target — the antigravity-plugin, its switch in
~/.gemini/config/config.json, the long-skill split, and the warnings that keep Claude Code, Codex and
agy installs from tripping over each other."""

import json
import shutil
import subprocess

import pytest

from sdlc import doctor, installer, render
from sdlc.vendors import VENDORS

AGY = VENDORS["antigravity-plugin"]


@pytest.fixture
def built(tmp_path):
    out = tmp_path / "dist"

    def _build(key, prefix="", namespace=""):
        return render.build(render.Context(VENDORS[key], prefix, namespace), out)

    return _build


def test_plugin_layout_names_every_skill_sdlc_colon(tmp_path, built):
    d = built("antigravity-plugin")
    meta = json.loads((d / "plugin.json").read_text())
    assert meta["name"] == "sdlc" and (d / meta["logo"]).exists()
    assert not (d / "hooks.json").exists() and not (d / "hooks").exists()  # no machine-wide hook
    rules = (d / "rules" / "AGENTS.md").read_text()
    assert rules.startswith("---\ntrigger: always_on\n---") and "/sdlc:plan" in rules
    assert "enableTerminalSandbox" in rules and "git ls-remote" in rules
    assert not list((d / "rules").glob("own-artefacts*"))  # an agy plugin loads every rules/*.md
    assert {p.name for p in (d / "skills").iterdir()} == {p.name for p in (render.SRC / "skills").iterdir()}
    plan = (d / "skills" / "feature" / "SKILL.md").read_text()
    assert "/sdlc:plan" in plan and "! gh auth" not in plan


def test_no_agy_build_tells_the_user_to_type_a_bang_command(built):
    for key in ("antigravity", "antigravity-plugin", "codex", "cursor"):
        d = built(key)
        for f in d.rglob("*.md"):
            assert "`! " not in f.read_text(), f"{key}: {f}"
    assert "(or `! gh auth refresh -s project` in the prompt)" in (
        built("claude") / "skills" / "feature" / "SKILL.md").read_text()


def test_long_skills_are_split_for_antigravity_and_lose_nothing(built):
    d = built("antigravity-plugin")
    ctx = render.Context(AGY)
    for src in render.load_skills():
        skill = d / "skills" / src.name
        body = (skill / "SKILL.md").read_text().split("\n---\n", 1)[1].lstrip("\n")
        assert len(body.encode()) <= render.AGY_SKILL_LIMIT, src.name
        parts = sorted((skill / "parts").glob("*.md"), key=lambda p: int(p.stem))
        full = render.render(src.body, ctx)
        if not parts:
            assert body == full
            continue
        for p in parts:
            assert len(p.read_bytes()) <= render.AGY_SKILL_LIMIT and f"`parts/{p.stem}.md`" in body
        note_end = body.index("\n\n", body.rindex("`parts/")) + 2
        assert body[note_end:] + "".join(p.read_text() for p in parts) == full  # exactly what Claude reads
    assert (d / "skills" / "artefacts" / "parts").exists()
    assert not (built("claude") / "skills" / "artefacts" / "parts").exists()


def test_split_body_keeps_every_byte_and_respects_the_budget():
    body = "intro\n\n" + "".join(f"## {i}\n\n" + "".join(f"- item {i}.{j} " + "x" * 80 + "\n" for j in range(60))
                                 for i in range(5))
    parts = render.split_body(body, 3000)
    assert "".join(parts) == body and len(parts) > 3
    assert all(len(p.encode()) <= 3000 for p in parts)
    fenced = "## a\n\n```\n" + "line\n\n" * 400 + "```\n"
    assert all(p.count("```") % 2 == 0 for p in render.split_body(fenced, 500))  # never inside a fence


def test_install_enables_it_and_uninstall_takes_back_only_ours(tmp_path, built):
    home = tmp_path / "home"
    cfg = home / ".gemini" / "config" / "config.json"
    cfg.parent.mkdir(parents=True)
    theirs = {"plugins": {"firebase": {"enabled": True}}, "model": "x"}
    cfg.write_text(json.dumps(theirs))
    report = installer.install(AGY, "user", home, build_dir=built("antigravity-plugin"), hook=False)
    pdir = home / ".gemini" / "config" / "plugins" / "sdlc"
    assert (pdir / "plugin.json").exists() and (pdir / "rules" / "AGENTS.md").exists()
    assert (pdir / "skills" / "plan" / "SKILL.md").exists()
    assert json.loads(cfg.read_text())["plugins"] == {"firebase": {"enabled": True}, "sdlc": {"enabled": True}}
    assert any("/sdlc:<skill>" in w for w in report.warnings)
    again = installer.install(AGY, "user", home, build_dir=built("antigravity-plugin"), hook=False)
    assert {line.split()[0] for line in again.lines} == {"="}
    assert installer.plugin_namespaces(AGY, "user", home) == ["sdlc"]

    installer.uninstall(AGY, "user", home, namespace="sdlc")
    assert not pdir.exists()
    assert json.loads(cfg.read_text()) == theirs


def test_install_without_a_config_creates_it(tmp_path, built):
    installer.install(AGY, "user", tmp_path, build_dir=built("antigravity-plugin"), hook=False)
    assert json.loads((tmp_path / ".gemini" / "config" / "config.json").read_text()) == {
        "plugins": {"sdlc": {"enabled": True}}}


def test_the_plugin_refuses_a_hook_and_points_to_the_project_one(tmp_path, built):
    with pytest.raises(installer.InstallError, match="--scope project --project-dir <repo> --hook --no-skills"):
        installer.install(AGY, "user", tmp_path, build_dir=built("antigravity-plugin"), hook=True)
    assert not (tmp_path / ".gemini").exists()


def test_history_hook_for_one_project_only(tmp_path, built):
    """The owner (2026-12-11): no machine-wide hook. agy fires a project's .agents/hooks.json, so
    `-v antigravity --scope project --hook --no-skills` adds the hook there and no skills."""
    plain = VENDORS["antigravity"]
    report = installer.install(plain, "project", tmp_path, build_dir=built("antigravity"), hook=True, skills=False)
    cfg = json.loads((tmp_path / ".agents" / "hooks.json").read_text())
    assert "--agent antigravity" in cfg["sdlc-history"]["Stop"][0]["command"]
    assert (tmp_path / ".agents" / "hooks" / "sdlc" / "log_history.py").exists()
    assert not list((tmp_path / ".agents" / "skills").glob("*/SKILL.md"))
    assert not report.warnings  # no "manual only" note, no /plan clash: there are no skills
    assert "Stop hook only" in " ".join(
        f.message for f in doctor.diagnose(tmp_path, tmp_path / "nohome").findings)
    installer.uninstall(plain, "project", tmp_path)
    assert not (tmp_path / ".agents" / "hooks.json").exists()
    with pytest.raises(installer.InstallError, match="needs --hook"):
        installer.install(plain, "project", tmp_path, build_dir=built("antigravity"), hook=False, skills=False)


def test_dry_run_writes_nothing(tmp_path, built):
    installer.install(AGY, "user", tmp_path, build_dir=built("antigravity-plugin"), hook=False, dry_run=True)
    assert not (tmp_path / ".gemini").exists()


def test_project_scope_is_refused_with_agys_reason(tmp_path, built):
    with pytest.raises(installer.InstallError, match="~/.gemini/config/plugins"):
        installer.install(AGY, "project", tmp_path, build_dir=built("antigravity-plugin"), hook=False)


def test_plain_install_warns_that_agys_plan_wins(tmp_path, built):
    report = installer.install(VENDORS["antigravity"], "project", tmp_path, build_dir=built("antigravity"))
    assert any("/plan (Planning Mode)" in w and "antigravity-plugin" in w for w in report.warnings)
    plug = installer.install(AGY, "user", tmp_path, build_dir=built("antigravity-plugin"), hook=False)
    assert not any("Planning Mode" in w for w in plug.warnings)


def test_plain_and_plugin_together_warn(tmp_path, built):
    installer.install(VENDORS["antigravity"], "user", tmp_path, build_dir=built("antigravity"))
    report = installer.install(AGY, "user", tmp_path, build_dir=built("antigravity-plugin"), hook=False)
    assert any("plain Antigravity install is also" in w for w in report.warnings)


def test_codex_and_antigravity_no_longer_share_a_folder(tmp_path, built):
    """032: Codex installs into .codex/skills, which agy never reads."""
    installer.install(VENDORS["antigravity"], "project", tmp_path, build_dir=built("antigravity"))
    installer.install(VENDORS["codex"], "project", tmp_path, build_dir=built("codex"))
    assert (tmp_path / ".codex" / "skills" / "plan" / "SKILL.md").exists()
    assert "$plan" in (tmp_path / ".codex" / "skills" / "feature" / "SKILL.md").read_text()
    assert "/plan" in (tmp_path / ".agents" / "skills" / "feature" / "SKILL.md").read_text()


def test_claude_and_agy_plugins_side_by_side(tmp_path, built):
    """The recommended setup for one project used from both agents: both plugins at user scope, nothing
    in the project, identical /sdlc:<skill> commands, no conflict reported."""
    home, project = tmp_path / "home", tmp_path / "project"
    project.mkdir()
    subprocess.run(["git", "init", "-q", str(project)], check=True)
    installer.install(VENDORS["claude-plugin"], "user", home, build_dir=built("claude-plugin"))
    installer.install(AGY, "user", home, build_dir=built("antigravity-plugin"), hook=False)
    assert not any(project.glob(".claude")) and not any(project.glob(".agents"))
    claude_feature = (home / ".claude/skills/sdlc/skills/feature/SKILL.md").read_text()
    agy_feature = (home / ".gemini/config/plugins/sdlc/skills/feature/SKILL.md").read_text()
    assert "/sdlc:plan" in claude_feature and "/sdlc:plan" in agy_feature
    report = doctor.diagnose(project, home)
    conflicts = [f for f in report.findings if f.section == "Conflicts" and f.level != "ok"]
    assert conflicts == [], conflicts


def test_doctor_flags_a_switched_off_plugin(tmp_path, built):
    home, project = tmp_path / "home", tmp_path / "project"
    project.mkdir()
    subprocess.run(["git", "init", "-q", str(project)], check=True)
    installer.install(AGY, "user", home, build_dir=built("antigravity-plugin"), hook=False)
    installer.install(VENDORS["codex"], "project", project, build_dir=built("codex"))
    cfg = home / ".gemini" / "config" / "config.json"
    cfg.write_text(json.dumps({"plugins": {"sdlc": {"enabled": False}}}))
    msgs = [f.message for f in doctor.diagnose(project, home).findings]
    assert any("switched off" in m for m in msgs)
    assert not any("holds the Codex install" in m for m in msgs)  # 032: Codex is in .codex/skills now


@pytest.mark.skipif(not shutil.which("agy"), reason="agy is not installed")
def test_agy_validates_the_plugin_strictly(built):
    out = subprocess.run(["agy", "plugin", "validate", str(built("antigravity-plugin")), "--strict", "--json"],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    report = json.loads(out.stdout)
    assert report["components"]["skills"] == len(list((render.SRC / "skills").glob("*/SKILL.md")))
    assert report["components"]["rules"] == 1 and report["components"]["hooks"] == 0
