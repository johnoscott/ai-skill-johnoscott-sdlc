"""032: where an install keeps its record. A hook-only install keeps it beside the hook (no skills folder); Codex
installs into .codex/skills, which agy never reads; installs made before are moved by a re-install."""

import json
import subprocess

import pytest

from sdlc import doctor, installer, render
from sdlc.vendors import VENDORS

CODEX, AGY, AGY_PLUGIN = VENDORS["codex"], VENDORS["antigravity"], VENDORS["antigravity-plugin"]


@pytest.fixture
def built(tmp_path):
    out = tmp_path / "dist"
    return lambda key: render.build(render.Context(VENDORS[key]), out)


def repo(path):
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    return path


def old_layout(vendor, scope, root, build_dir, rel_from, rel_to):
    """An install as an earlier pack made it: install now, then move its files and record back."""
    installer.install(vendor, scope, root, build_dir=build_dir)
    new, old = root / rel_to, root / rel_from
    record = json.loads((new / installer.MANIFEST).read_text())
    record["files"] = {k.replace(rel_to, rel_from, 1): v for k, v in record["files"].items()}
    old.parent.mkdir(parents=True, exist_ok=True)
    new.rename(old)
    (old / installer.MANIFEST).write_text(json.dumps(record))


@pytest.mark.parametrize("scope", ["project", "user"])
def test_codex_installs_into_dot_codex_skills(tmp_path, built, scope):
    installer.install(CODEX, scope, tmp_path, build_dir=built("codex"))
    assert (tmp_path / ".codex" / "skills" / "ship" / "SKILL.md").exists()
    assert (tmp_path / ".codex" / "skills" / "ship" / "agents" / "openai.yaml").exists()
    assert not (tmp_path / ".agents").exists()  # nothing agy reads
    assert "skills" in installer.status(CODEX, scope, tmp_path)


def test_an_old_codex_install_in_agents_skills_is_moved_keeping_edits(tmp_path, built):
    b = built("codex")
    old_layout(CODEX, "project", tmp_path, b, ".agents/skills", ".codex/skills")
    edited = tmp_path / ".agents" / "skills" / "plan" / "SKILL.md"
    edited.write_text(edited.read_text() + "\nmy note\n")
    assert "skills" in installer.status(CODEX, "project", tmp_path)  # found where it was

    report = installer.install(CODEX, "project", tmp_path, build_dir=b)
    assert any("Moved this install's record" in w for w in report.warnings)
    assert (tmp_path / ".codex" / "skills" / installer.MANIFEST).exists()
    assert (tmp_path / ".codex" / "skills" / "feature" / "SKILL.md").exists()
    left = [p.relative_to(tmp_path).as_posix() for p in (tmp_path / ".agents").rglob("*") if p.is_file()]
    assert left == [".agents/skills/plan/SKILL.md"] and "my note" in edited.read_text()  # only the edit stays
    installer.uninstall(CODEX, "project", tmp_path, force=True)
    assert not (tmp_path / ".agents").exists() and not (tmp_path / ".codex" / "skills").exists()


def test_a_hook_only_install_makes_no_skills_folder(tmp_path, built):
    installer.install(AGY, "project", tmp_path, build_dir=built("antigravity"), hook=True, skills=False)
    assert (tmp_path / ".agents" / "hooks" / "sdlc" / installer.MANIFEST).exists()
    assert not (tmp_path / ".agents" / "skills").exists()
    assert "the Stop hook only" in installer.status(AGY, "project", tmp_path)
    installer.uninstall(AGY, "project", tmp_path)
    assert not (tmp_path / ".agents").exists()


def test_an_old_hook_only_record_is_moved_and_the_empty_folder_goes(tmp_path, built):
    """deck-factory's install from 0422e97: .agents/hooks.json + the record alone in .agents/skills."""
    b = built("antigravity")
    installer.install(AGY, "project", tmp_path, build_dir=b, hook=True, skills=False)
    rec = tmp_path / ".agents" / "hooks" / "sdlc" / installer.MANIFEST
    (tmp_path / ".agents" / "skills").mkdir()
    rec.rename(tmp_path / ".agents" / "skills" / installer.MANIFEST)

    report = installer.install(AGY, "project", tmp_path, build_dir=b, hook=True, skills=False)
    assert rec.exists() and not (tmp_path / ".agents" / "skills").exists()
    assert json.loads((tmp_path / ".agents" / "hooks.json").read_text())["sdlc-history"]
    assert {line.split()[0] for line in report.lines} <= {"=", "-"}


def test_codex_beside_agys_hook_only_install(tmp_path, built):
    """The refusal clone G hit: a hook-only agy record no longer blocks Codex, and agy sees no Codex skills."""
    project = repo(tmp_path / "ws")
    installer.install(AGY, "project", project, build_dir=built("antigravity"), hook=True, skills=False)
    installer.install(CODEX, "project", project, build_dir=built("codex"))
    assert not (project / ".agents" / "skills").exists()
    assert (project / ".codex" / "skills" / "plan" / "SKILL.md").exists()


def test_agy_plugin_beside_codex_has_no_conflicts(tmp_path, built):
    home, project = tmp_path / "home", repo(tmp_path / "ws")
    installer.install(AGY_PLUGIN, "user", home, build_dir=built("antigravity-plugin"), hook=False)
    installer.install(CODEX, "user", home, build_dir=built("codex"))
    installer.install(AGY, "project", project, build_dir=built("antigravity"), hook=True, skills=False)
    report = doctor.diagnose(project, home)
    bad = [f.message for f in report.findings if f.section == "Conflicts" and f.level != "ok"]
    assert bad == []
    assert not (home / ".agents").exists()


def test_doctor_points_an_old_codex_install_at_the_move(tmp_path, built):
    home, project = tmp_path / "home", repo(tmp_path / "ws")
    installer.install(AGY_PLUGIN, "user", home, build_dir=built("antigravity-plugin"), hook=False)
    old_layout(CODEX, "project", project, built("codex"), ".agents/skills", ".codex/skills")
    found = [f for f in doctor.diagnose(project, home).findings if "holds the Codex install" in f.message]
    assert found and "moves it to .codex/skills" in found[0].fix
