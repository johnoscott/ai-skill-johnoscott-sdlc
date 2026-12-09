"""A child repo inside a workspace that keeps its own artefacts ledger (`artefacts: {ledger: here}` in its
sdlc.yaml): it is its own root, "committed" means committed in its own git, and its addresses use its own
project name, apart from the workspace's."""

import json

import pytest

from test_artefacts import art, commit, env, git  # noqa: F401  (env is a fixture)


@pytest.fixture
def ws(env):  # noqa: F811
    """The env repo as a workspace that ignores its child repos, and one child repo with its own remote."""
    r, bucket = env
    root = r.root
    (root / "workspace.yaml").write_text("workspace:\n  name: factory\nrepos:\n  - path: repo/lib/engine\n")
    (root / ".gitignore").write_text("repo/\n")
    commit(root, "workspace")
    child = root / "repo" / "lib" / "engine"
    child.mkdir(parents=True)
    git(child, "init", "-q", "-b", "main")
    git(child, "remote", "add", "origin", "git@github.com:Acme/Engine.git")
    (child / "README.md").write_text("engine\n")
    commit(child, "engine")
    return r, bucket, child


def test_a_child_repo_uses_the_workspace_ledger_unless_it_keeps_its_own(ws):
    r, _bucket, child = ws
    assert art.ledger_root(child).resolve() == r.root.resolve()
    (child / "sdlc.yaml").write_text("artefacts:\n  ledger: here\n")
    assert art.ledger_root(child).resolve() == child.resolve()
    (child / "docs").mkdir()
    assert art.ledger_root(child / "docs").resolve() == child.resolve()  # from anywhere in the child
    (child / "sdlc.yaml").write_text("artefacts:\n  ledger: workspace\n")  # anything else: the workspace's
    assert art.ledger_root(child).resolve() == r.root.resolve()
    (child / "sdlc.yaml").write_text("- not a mapping\n")  # a broken file never moves the ledger
    assert art.ledger_root(child).resolve() == r.root.resolve()


def test_a_child_ledger_publishes_what_the_child_committed_under_its_own_project(ws):
    r, bucket, child = ws
    (child / "sdlc.yaml").write_text("artefacts:\n  ledger: here\n")
    commit(child, "own ledger")
    ws_cfg, ws_log = r.config_path.read_text(), r.log_path.exists()
    c = art.Repo(art.ledger_root(child))
    art.init(c, None, None, None)
    art.new(c, "study", None, "md", "Engine study")
    with pytest.raises(art.Fail, match="not committed"):
        art.publish(c, "study")
    commit(child, "add study")  # committed in the child only: the workspace ignores repo/
    res = art.publish(c, "study")
    assert res["action"] == "published" and res["address"] == "acme/engine/study"
    assert (bucket / "acme/engine/study/index.html").exists()
    # the child's own registry and log; the workspace's untouched
    assert (child / "artefacts" / "artefacts.yaml").is_file()
    assert json.loads((child / "artefacts" / "publish-log.jsonl").read_text().splitlines()[-1])["id"] == "study"
    assert r.config_path.read_text() == ws_cfg and r.log_path.exists() == ws_log
