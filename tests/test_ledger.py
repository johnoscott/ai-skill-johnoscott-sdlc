"""ledger.py: one script for a plain repo and for a workspace of repos — shape, numbers, sync, gate, archive, bump."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "src" / "scripts" / "ledger.py"
spec = importlib.util.spec_from_file_location("ledger", SCRIPT)
ledger = importlib.util.module_from_spec(spec)
sys.modules["ledger"] = ledger
spec.loader.exec_module(ledger)


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def make_repo(path: Path, origin: Path) -> Path:
    """A clone of a fresh bare origin, with one commit on main."""
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(path)], check=True, capture_output=True)
    git(path, "config", "user.name", "t")
    git(path, "config", "user.email", "t@example.com")
    git(path, "checkout", "-q", "-b", "main")
    (path / "README.md").write_text("hi\n")
    git(path, "add", "-A")
    git(path, "commit", "-qm", "first")
    git(path, "push", "-q", "-u", "origin", "main")
    return path


@pytest.fixture
def repo(tmp_path):
    return make_repo(tmp_path / "app", tmp_path / "app.git")


@pytest.fixture
def workspace(tmp_path):
    ws = make_repo(tmp_path / "ws", tmp_path / "ws.git")
    lib = make_repo(ws / "repo" / "lib" / "Kit", tmp_path / "kit.git")
    app = make_repo(ws / "repo" / "app" / "shop", tmp_path / "shop.git")
    (ws / ".gitignore").write_text("repo/\n")
    (ws / "workspace.yaml").write_text(
        "workspace:\n  name: ws\n  default_repo: repo/app/shop\n"
        "repos:\n"
        f"  - name: Kit\n    kind: library\n    path: repo/lib/Kit\n    remote: {tmp_path / 'kit.git'}\n"
        "    note: >-\n      a folded note, which a hand-rolled parser would trip on\n"
        f"  - name: shop\n    kind: app\n    path: repo/app/shop\n    remote: {tmp_path / 'shop.git'}\n"
        "    commands:\n      test: swift test\n")
    git(ws, "add", "-A")
    git(ws, "commit", "-qm", "manifest")
    git(ws, "push", "-q")
    return ws, lib, app


def run(cwd, *args):
    p = subprocess.run(["uv", "run", "--quiet", str(SCRIPT), "-C", str(cwd), *args, "--json"],
                       capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout) if p.stdout.strip() else {}


def start_feature(repo: Path, slug: str, push=True):
    git(repo, "checkout", "-q", "-b", f"feature/{slug}")
    d = repo / "changes" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{slug.split('-')[0]}.00-PROMPT.md").write_text("# prompt\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", f"claim {slug}")
    if push:
        git(repo, "push", "-q", "-u", "origin", f"feature/{slug}")


# ---------------------------------------------------------------- shape


def test_a_plain_repo_needs_no_config(repo):
    lg = ledger.load(repo)
    assert lg.shape == "repo" and lg.root == repo.resolve() and lg.children == []
    assert lg.config["numbers"]["pad"] == 3 and lg.config_file is None


def test_a_workspace_is_found_from_a_child(workspace):
    ws, lib, app = workspace
    lg = ledger.load(app)
    assert lg.shape == "workspace" and lg.root == ws.resolve()
    assert [(r.name, r.kind) for r in lg.repos] == [("ws", "ledger"), ("Kit", "library"), ("shop", "app")]
    assert ledger.cmd_where(lg)["default_repo"] == "repo/app/shop"


def test_sdlc_yaml_overrides_defaults(repo):
    (repo / "sdlc.yaml").write_text("numbers: {reserved_from: 900}\ngithub: {repo: me/thing}\n")
    lg = ledger.load(repo)
    assert lg.config["numbers"] == {"pad": 3, "reserved_from": 900, "reserved_note": None}
    assert lg.config["github"]["repo"] == "me/thing" and lg.config["github"]["issues"] is True


def test_cmd_prefers_a_childs_own_command(workspace):
    ws, _, _ = workspace
    (ws / "sdlc.yaml").write_text("commands: {test: make test}\nhooks: {gate: 'Scripts/ship-gate --changeref {n}'}\n")
    lg = ledger.load(ws)
    assert ledger.resolve_cmd(lg, "test", "shop") == "swift test"
    assert ledger.resolve_cmd(lg, "test", "Kit") == "make test"
    assert ledger.resolve_cmd(lg, "gate", n="12") == "Scripts/ship-gate --changeref 12"
    assert ledger.resolve_cmd(lg, "ship") is None


# ---------------------------------------------------------------- numbers


def test_number_counts_local_archived_and_remote(repo, tmp_path):
    (repo / "changes" / "000-ARCHIVED" / "000-099" / "041-OLD").mkdir(parents=True)
    (repo / "changes" / "007-X").mkdir(parents=True)
    git(repo, "push", "-q", "origin", "main:feature/052-SOMEONE-ELSE")
    rc, out = run(repo, "number")
    assert rc == 0 and out["next"] == "053" and out["unreachable"] == []


def test_number_scans_every_child_remote(workspace):
    ws, lib, _ = workspace
    git(lib, "push", "-q", "origin", "main:feature/310-LIB-WORK")
    assert ledger.cmd_number(ledger.load(ws))["next"] == "311"


def test_reserved_numbers_are_skipped_then_refused(repo):
    (repo / "changes" / "900-HELD").mkdir(parents=True)
    (repo / "changes" / "120-X").mkdir(parents=True)
    (repo / "sdlc.yaml").write_text("numbers: {reserved_from: 900, reserved_note: held for sharing}\n")
    assert ledger.cmd_number(ledger.load(repo), fetch=False)["next"] == "121"
    (repo / "changes" / "899-LAST").mkdir(parents=True)
    with pytest.raises(ledger.Fail, match="held for sharing"):
        ledger.cmd_number(ledger.load(repo), fetch=False)


def test_an_unreachable_remote_is_reported(repo, tmp_path):
    git(repo, "remote", "set-url", "origin", str(tmp_path / "gone.git"))
    out = ledger.cmd_number(ledger.load(repo))
    assert out["unreachable"] and out["next"] == "001"


# ---------------------------------------------------------------- sync / status


def test_sync_fast_forwards_main_and_leaves_a_dirty_tree(workspace, tmp_path):
    ws, lib, app = workspace
    other = tmp_path / "other"
    subprocess.run(["git", "clone", "-q", str(tmp_path / "kit.git"), str(other)], check=True)
    git(other, "config", "user.email", "t@example.com")
    git(other, "config", "user.name", "t")
    (other / "new.txt").write_text("n")
    git(other, "add", "-A")
    git(other, "commit", "-qm", "upstream")
    git(other, "push", "-q")
    (app / "scratch.txt").write_text("x")
    (app / "README.md").write_text("changed\n")
    rc, out = run(ws, "sync", "--no-number")
    res = {r["name"]: r["result"] for r in out["repos"]}
    assert res["Kit"] == "main pulled (1 commits)" and (lib / "new.txt").exists()
    assert res["shop"].startswith("NOT pulled") and res["ws"] == "main current"


def test_sync_on_a_feature_branch_advances_local_main_only(repo, tmp_path):
    start_feature(repo, "001-X")
    other = tmp_path / "o"
    subprocess.run(["git", "clone", "-q", str(tmp_path / "app.git"), str(other)], check=True)
    git(other, "config", "user.email", "t@example.com")
    git(other, "config", "user.name", "t")
    (other / "n").write_text("n")
    git(other, "add", "-A")
    git(other, "commit", "-qm", "u")
    git(other, "push", "-q", "origin", "HEAD:main")
    out = ledger.cmd_sync(ledger.load(repo), False, False)
    assert out["repos"][0]["result"] == "on feature/001-X; local main advanced 1"
    assert git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "feature/001-X"


# ---------------------------------------------------------------- gate


def test_gate_blocks_until_pushed_and_accepted(repo):
    start_feature(repo, "001-THING", push=False)
    (repo / "changes" / "001-THING" / "001.02-PLAN.md").write_text(
        "# plan\n\n## Acceptance items\n\n- [x] it builds\n- [ ] the owner tried it\n\n## Notes\n- [ ] not an item\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "plan")
    out = ledger.cmd_gate(ledger.load(repo), "1", False)
    assert not out["ok"]
    assert any("never pushed" in b for b in out["blocks"])
    assert out["acceptance_open"] == ["001.02-PLAN.md: the owner tried it"]
    git(repo, "push", "-q", "-u", "origin", "feature/001-THING")
    p = repo / "changes" / "001-THING" / "001.02-PLAN.md"
    p.write_text(p.read_text().replace("- [ ] the owner", "- [x] the owner"))
    git(repo, "commit", "-qam", "accepted")
    git(repo, "push", "-q")
    out = ledger.cmd_gate(ledger.load(repo), "001", False)
    assert out["ok"], out["blocks"]


def test_gate_force_ships_past_acceptance_but_not_a_failing_gate(repo):
    start_feature(repo, "002-T")
    (repo / "sdlc.yaml").write_text("gates: ['exit 3']\n")
    (repo / "changes" / "002-T" / "002.02-P.md").write_text("## Acceptance items\n- [ ] x\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "c")
    git(repo, "push", "-q")
    out = ledger.cmd_gate(ledger.load(repo), "2", True)
    assert out["blocks"] == ["gate failed: exit 3 (exit 3)"]
    assert any("force" in n for n in out["notes"])


def test_gate_in_a_workspace_lists_the_children_that_carry_the_branch(workspace):
    ws, lib, app = workspace
    start_feature(ws, "005-CROSS")
    git(app, "checkout", "-q", "-b", "feature/005-CROSS")
    (app / "f.txt").write_text("f")
    git(app, "add", "-A")
    git(app, "commit", "-qm", "work")
    git(app, "push", "-q", "-u", "origin", "feature/005-CROSS")
    git(lib, "checkout", "-q", "-b", "feature/005-CROSS")  # opened, never used
    out = ledger.cmd_gate(ledger.load(ws), "5", False)
    assert out["ok"], out["blocks"]
    assert [t["name"] for t in out["touched"]] == ["ws", "shop"]
    assert any("Kit" in n and "no commits" in n for n in out["notes"])


# ---------------------------------------------------------------- archive / bump


def test_archive_keeps_the_newest_and_any_with_an_open_branch(repo):
    for n in range(1, 8):
        (repo / "changes" / f"{n:03d}-F{n}").mkdir(parents=True)
        (repo / "changes" / f"{n:03d}-F{n}" / "x").write_text("x")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "seven")
    git(repo, "branch", "feature/002-F2")
    out = ledger.cmd_archive(ledger.load(repo), 3, False)
    assert [m["from"] for m in out["moved"]] == ["changes/001-F1", "changes/003-F3", "changes/004-F4"]
    assert (repo / "changes" / "000-ARCHIVED" / "000-099" / "001-F1" / "x").exists()
    assert ledger.cmd_number(ledger.load(repo), fetch=False)["next"] == "008"


def test_bump_goes_past_both_local_and_origin(repo):
    (repo / "VERSION").write_text("1.2.3\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "v")
    git(repo, "push", "-q")
    lg = ledger.load(repo)
    assert ledger.cmd_bump(lg, None, "patch", False)["version"] == "1.2.4"
    again = ledger.cmd_bump(lg, None, "patch", False)
    assert again["changed"] is False and again["version"] == "1.2.4"
    (repo / "VERSION").write_text("1.2.0\n")  # behind origin
    assert ledger.cmd_bump(lg, None, "minor", False)["version"] == "1.3.0"


def test_the_older_board_file_still_counts(repo):
    (repo / ".claude").mkdir()
    (repo / ".claude" / "github-project.json").write_text('{"owner": "me", "number": 3, "title": "B"}')
    assert ledger.load(repo).config["github"]["project"] == {"owner": "me", "number": 3}
    (repo / "sdlc.yaml").write_text("github: {project: {owner: you, number: 9}}\n")
    assert ledger.load(repo).config["github"]["project"] == {"owner": "you", "number": 9}


def test_acceptance_reads_every_plan_but_not_prompt_or_history(tmp_path):
    d = tmp_path / "007-X"
    d.mkdir()
    (d / "007.00-PROMPT.md").write_text("## Acceptance items\n- [ ] not a plan\n")
    (d / "007.01-HISTORY.md").write_text("## Acceptance items\n- [ ] not a plan\n")
    (d / "007.01-OLD-STYLE-PLAN.md").write_text("## Acceptance items\n- [ ] counts\n")
    assert ledger.open_acceptance(d) == ["007.01-OLD-STYLE-PLAN.md: counts"]


def test_where_prints_no_yaml_anchors(repo, capsys):
    (repo / "sdlc.yaml").write_text("commands: {test: make test}\n")
    assert ledger.main(["-C", str(repo), "where"]) == 0
    assert "&id" not in capsys.readouterr().out
