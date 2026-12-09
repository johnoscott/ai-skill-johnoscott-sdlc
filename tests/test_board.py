"""The board skill's script: the checker's rules, the edits (which keep the files' layout), render and checks."""

import datetime as dt
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "src" / "scripts" / "board.py"
spec = importlib.util.spec_from_file_location("board", SCRIPT)
board = importlib.util.module_from_spec(spec)
sys.modules["board"] = board
spec.loader.exec_module(board)

NOW = dt.datetime(2026, 12, 4, 12, 0, tzinfo=dt.timezone.utc)


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.name", "t")
    git(tmp_path, "config", "user.email", "t@example.com")
    (tmp_path / "changes" / "123-player").mkdir(parents=True)
    (tmp_path / "changes" / "123-player" / "x").write_text("x")
    git(tmp_path, "add", "-A")
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-qm", "first"], check=True, capture_output=True,
                   env={**os.environ, "GIT_AUTHOR_DATE": "2026-12-01T09:00:00Z",
                        "GIT_COMMITTER_DATE": "2026-12-01T09:00:00Z"})  # before NOW, whatever the clock says
    board.cmd_init(tmp_path, "Tracks", "Sam", "Europe/London")
    board.cmd_track(tmp_path, "motion", "Motion", "isodiag")
    return tmp_path


def run(repo, *args):
    """The CLI, as the skill runs it, with --json."""
    proc = subprocess.run([sys.executable, str(SCRIPT), "-C", str(repo), "--json", *args], capture_output=True, text=True)
    return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else {}


def problems(repo):
    return board.load(repo, NOW)[2]


def write_track(repo, body):
    (repo / "board" / "motion.md").write_text(f"---\ntrack: Motion\nslug: motion\norder: 1\nowner: x\n{body}---\nnotes\n")


def test_init_and_track_are_clean(repo):
    assert problems(repo) == []
    assert board.cmd_init(repo, None, None, None) == {"exists": "board/README.md"}
    with pytest.raises(board.Fail):
        board.cmd_track(repo, "motion", "Again", None)
    with pytest.raises(board.Fail):
        board.cmd_track(repo, "Bad Slug", "x", None)


def test_ledger_root_is_the_workspace(tmp_path):
    (tmp_path / "workspace.yaml").write_text("repos: []\n")
    (tmp_path / "repo" / "sub").mkdir(parents=True)
    assert board.ledger_root(tmp_path / "repo" / "sub") == tmp_path.resolve()


@pytest.mark.parametrize("body, needle", [
    ("milestones:\n- {id: M1, name: a, status: soon}\n", "status must be"),
    ("milestones:\n- {id: M1, name: a, status: now, start: '2026-12-01T10:00:00'}\n", "with a zone"),
    ("milestones:\n- {id: M1, name: a, status: now, start: '2026-12-01T10:00:00Z'}\n", "no start_source"),
    ("milestones:\n- {id: M1, name: a, status: now, start: '2027-01-01T10:00:00Z', start_source: x}\n", "future"),
    ("milestones:\n- {id: M1, name: a, status: now, end: '2026-12-01T10:00:00Z', end_source: x}\n", "only a done"),
    ("milestones:\n- {id: M1, name: a, status: done, start: '2026-12-01T10:00:00Z', start_source: x}\n", "no end"),
    ("milestones:\n- {id: M1, name: a, status: done, start: '2026-12-02T10:00:00Z', start_source: x, "
     "end: '2026-12-01T10:00:00Z', end_source: y}\n", "ends before"),
    ("milestones:\n- {id: M1, name: a, status: done, items: [[t, open]]}\n", "not done"),
    ("milestones:\n- {id: M1, name: a, status: next, items: [[x, bad]]}\n", "[d|n|t"),
    ("milestones:\n- {id: M1, name: a, status: next}\n- {id: M1, name: b, status: next}\n", "used twice"),
    ("milestones:\n- {id: step1, name: a, status: next}\n", "should look like"),
    ("milestones:\n- {id: M1, name: a, status: next, feature: 999}\n", "no folder under changes"),
    ("milestones:\n- {id: M1, name: a, status: next, verify: john}\n", "verify must be"),
    ("milestones:\n- {id: M1, name: a, status: next, colour: red}\n", "unknown key"),
    ("workers:\n- {name: a, vendor: martian}\nmilestones:\n- {id: M1, name: a, status: next}\n", "vendor must be"),
    ("checks: ls\nmilestones:\n- {id: M1, name: a, status: next}\n", "checks must be"),
])
def test_checker_rules(repo, body, needle):
    write_track(repo, body)
    assert any(needle in p for p in problems(repo)), problems(repo)


def test_board_settings_are_checked(repo):
    readme = repo / "board" / "README.md"
    readme.write_text(readme.read_text().replace("timezone: Europe/London", "timezone: Mars/Olympus")
                      .replace("trusted_checks: []", "trusted_checks: [nope]"))
    found = "\n".join(problems(repo))
    assert "not a timezone" in found and "'nope', which is not a track" in found


def test_move_takes_times_from_records(repo):
    sha = git(repo, "rev-parse", "--short", "HEAD")
    commit_time = git(repo, "show", "-s", "--format=%cI", "HEAD")
    board.cmd_add(repo, "motion/M2", "Transport", "next", "123", None, None)
    board.cmd_item(repo, "motion/M2", "Play", "t")
    out = board.cmd_move(repo, "motion/M2", "now", f"commit {sha}", None, None, NOW)
    assert out["time"] == board.iso(board.parse_time(commit_time))
    with pytest.raises(board.Fail, match="unfinished items"):
        board.cmd_move(repo, "motion/M2", "done", f"merge {sha}", None, None, NOW)
    board.cmd_item(repo, "motion/M2", "Play", "d")
    with pytest.raises(board.Fail, match="needs an end"):
        board.cmd_move(repo, "motion/M2", "done", None, None, None, NOW)
    with pytest.raises(board.Fail, match="needs --source"):
        board.cmd_move(repo, "motion/M2", "done", None, "2026-12-04T10:00:00Z", None, NOW)
    board.cmd_move(repo, "motion/M2", "done", "deploy log", "2026-12-04T10:00:00Z", None, NOW)
    assert problems(repo) == []
    text = (repo / "board" / "motion.md").read_text()
    assert "end: '2026-12-04T10:00:00Z'" in text and "end_source: deploy log" in text and "feature: 123" in text
    # back to next drops the end, keeps the start
    board.cmd_move(repo, "motion/M2", "next", None, None, None, NOW)
    text = (repo / "board" / "motion.md").read_text()
    assert "end:" not in text and "start:" in text


def test_edits_keep_comments_and_body(repo):
    path = repo / "board" / "motion.md"
    path.write_text(path.read_text().replace("milestones:", "# who builds what\nmilestones:")
                    .replace("What this track is for", "Keep this prose"))
    board.cmd_wait(repo, "motion/M1", "Which colour?", False)
    board.cmd_note(repo, "motion/M1", "a note")
    text = path.read_text()
    assert "# who builds what" in text and "Keep this prose" in text and "- Which colour?" in text
    assert board.cmd_wait(repo, "motion/M1", "1", True)["answered"] == "Which colour?"
    assert "waiting" not in path.read_text()


def test_add_refuses_done_and_duplicates(repo):
    with pytest.raises(board.Fail, match="already exists"):
        board.cmd_add(repo, "motion/M1", "x", "next", None, None, None)
    with pytest.raises(board.Fail, match="then `move"):
        board.cmd_add(repo, "motion/M9", "x", "done", None, None, None)
    with pytest.raises(board.Fail, match="no such milestone"):
        board.cmd_item(repo, "motion/M7", "x", "t")


def test_feature_done_finishes_linked_milestones(repo):
    sha = git(repo, "rev-parse", "--short", "HEAD")
    board.cmd_add(repo, "motion/M2", "A", "now", "123", None, None)
    board.cmd_add(repo, "motion/M3", "B", "next", "123", None, None)
    board.cmd_item(repo, "motion/M3", "open", "t")
    out = board.cmd_feature_done(repo, "123", f"merge {sha}", None, NOW)
    assert out["done"] == ["motion/M2"] and "unfinished" in out["skipped"][0]


def test_an_archived_feature_still_counts(repo):
    (repo / "changes" / "000-ARCHIVED" / "000-099" / "007-OLD").mkdir(parents=True)
    assert board.feature_exists(repo, 7) and not board.feature_exists(repo, 8)


def test_render_writes_only_on_change(repo):
    board.cmd_wait(repo, "motion/M1", "Ship it?", False)
    out = board.render(repo, NOW)
    assert sorted(out["written"]) == ["board/out/STATUS.md", "board/out/board.html"]
    page = (repo / "board" / "out" / "board.html").read_text()
    assert page.startswith("<!doctype html>") and "Ship it?" in page and "@TITLE@" not in page
    assert "John" not in page and "Sydney" not in page and "googleapis" not in page
    status = (repo / "board" / "out" / "STATUS.md").read_text()
    assert "## Waiting on Sam" in status and "`motion/M1` Ship it?" in status and "GMT" in status
    assert board.render(repo, NOW + dt.timedelta(minutes=30))["written"] == []
    board.cmd_note(repo, "motion/M1", "changed")
    assert board.render(repo, NOW)["written"]


def test_render_refuses_a_broken_board(repo):
    write_track(repo, "milestones:\n- {id: M1, name: a, status: soon}\n")
    with pytest.raises(board.Fail, match="status must be"):
        board.render(repo, NOW)


def test_checks_run_only_for_trusted_tracks(repo):
    write_track(repo, "checks: ['true', 'exit 3']\nmilestones:\n- {id: M1, name: a, status: next, checks: ['touch ran']}\n")
    out = board.cmd_checks(repo, NOW)
    assert out["ran"] == 0 and all(r["result"].startswith("skipped") for r in out["results"])
    assert not (repo / "ran").exists()
    readme = repo / "board" / "README.md"
    readme.write_text(readme.read_text().replace("trusted_checks: []", "trusted_checks: [motion]"))
    out = board.cmd_checks(repo, NOW)
    assert out["ran"] == 3 and out["failed"] == 1 and (repo / "ran").exists()


def test_cli(repo):
    code, out = run(repo, "add", "motion/M2", "Transport", "--status", "now")
    assert code == 0 and out == {"added": "motion/M2"}
    code, out = run(repo, "status")
    assert code == 0 and out["in_progress"] == ["`motion/M2` Transport"] and out["rendered"] is False
    code, out = run(repo, "move", "motion/M9", "done")
    assert code == 1 and "no such milestone" in out["error"]
    code, out = run(repo, "render")
    assert code == 0
    code, out = run(repo, "status")
    assert out["rendered"] is True


def test_doctor_board_section(repo):
    from sdlc import doctor

    def board_findings():
        r = doctor.Report()
        doctor.check_board(r, repo, now=NOW)
        return [(f.level, f.message) for f in r.findings]

    found = board_findings()
    assert found[0][0] == "ok" and any("out of date" in m for _, m in found)
    board.render(repo, NOW)
    assert [lvl for lvl, _ in board_findings()] == ["ok"]
    # an in-progress milestone whose track file hasn't changed in weeks
    board.cmd_add(repo, "motion/M2", "Old", "now", None, None, None)
    board.render(repo, NOW)
    git(repo, "add", "-A")
    subprocess.run(["git", "-C", str(repo), "commit", "-qm", "board"], check=True,
                   env={**__import__("os").environ, "GIT_COMMITTER_DATE": "2026-11-01T00:00:00Z"})
    assert any("hasn't changed in 33 days" in m for _, m in board_findings())
    write_track(repo, "milestones:\n- {id: M1, name: a, status: soon}\n")
    assert board_findings()[0][0] == "error"


def test_migrate_brings_an_older_tracks_folder_into_the_board(tmp_path):
    git(tmp_path, "init", "-q")
    old = tmp_path / "tracks"
    old.mkdir()
    (old / "README.md").write_text("---\ntitle: Old tracks\nfoot: Generated from tracks/*.md by render.py\n"
                                   "waiting: ['Which colour?']\nlegacy_key: 1\n---\n# old\n")
    (old / "motion.md").write_text("---\ntrack: Motion\nslug: motion\norder: 1\nowner: x\nmilestones:\n"
                                   "- id: M1\n  name: First\n  status: next\n  verify: john\n---\nnotes\n")
    out = board.cmd_migrate(tmp_path, "tracks", "Sam", "Europe/London", move=False)
    assert out["migrated"] == ["motion.md"] and out["problems"] == []
    assert out["verify_set_to_owner"] == 1 and out["dropped_settings"] == ["legacy_key"]
    assert any("foot" in n for n in out["notes"])
    meta, _ = board.front(tmp_path / "board" / "README.md")
    assert meta["title"] == "Old tracks" and meta["owner"] == "Sam" and meta["waiting"] == ["Which colour?"]
    assert "foot" not in meta
    assert "verify: owner" in (tmp_path / "board" / "motion.md").read_text()
    assert (old / "motion.md").exists()  # copied, not moved
    with pytest.raises(board.Fail, match="already has files"):
        board.cmd_migrate(tmp_path, "tracks", None, None, move=False)
