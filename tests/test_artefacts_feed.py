"""020: every action that changes what the site shows adds an event to its project's feed.json, which the viewer's
Feed and notifications read; a project's first event starts the feed from the history its records hold."""

import json

from test_artefacts import art, commit, env, git  # noqa: F401  (env is a fixture)
from test_artefacts_lifecycle import seed

FEED = "acme/widget-app/_/feed.json"


def events(bucket):
    return json.loads((bucket / FEED).read_text())["events"]


def test_each_action_adds_one_event_newest_first(env):  # noqa: F811
    r, bucket = env
    r = seed(r)
    art.adopt(r, ["docs/rollout.md", "docs/architecture.pdf"], None, False, False)
    commit(r.root, "register")
    art.publish(r, "rollout", dry_run=True)
    assert not (bucket / FEED).exists()  # a dry run writes nothing
    art.publish(r, "rollout")
    first = events(bucket)
    assert [e["action"] for e in first] == ["published"]
    e = first[0]
    assert e["address"] == "acme/widget-app/rollout" and e["title"] == "Q3 rollout plan" and e["version"] == 1
    assert git(r.root, "log", "-1", "--format=%H", "--", "docs/rollout.md").startswith(e["commit"]) and e["subject"] == "seed" and e["author"] and e["by"]
    assert e["location"] == "docs/rollout.md" and e["kind"] == "md"

    (r.root / "docs" / "rollout.md").write_text("# Q3 rollout plan\n\nWith risks.\n")
    commit(r.root, "risks")
    art.publish(art.Repo(r.root), "rollout")
    art.tag(art.Repo(r.root), "rollout", ["plan"], [])
    commit(r.root, "tag")
    art.publish(art.Repo(r.root), "rollout")
    (r.root / "docs" / "plans").mkdir()
    git(r.root, "mv", "docs/rollout.md", "docs/plans/rollout.md")
    commit(r.root, "move")
    art.publish(art.Repo(r.root), "rollout")
    old = events(bucket)[-1]["commit"]
    art.rollback(art.Repo(r.root), "rollout", old[:7])
    art.unpublish(art.Repo(r.root), "rollout")
    art.publish(art.Repo(r.root), "architecture")
    art.delete(art.Repo(r.root), "architecture")
    commit(r.root, "delete")
    art.restore(art.Repo(r.root), "architecture")

    evs = events(bucket)
    assert [e["action"] for e in evs] == ["restored", "deleted", "published", "unpublished", "rolled-back", "moved",
                                          "retagged", "published", "published"]
    by = {e["action"]: e for e in evs}
    assert by["retagged"]["added"] == ["plan"] and "removed" not in by["retagged"]
    assert by["moved"]["from"] == "docs/rollout.md" and by["moved"]["to"] == "docs/plans/rollout.md"
    assert by["rolled-back"]["version"] == 1 and by["rolled-back"]["commit"] == old
    assert evs[2]["address"].endswith("/architecture")  # (thumbnails are off in tests)
    assert [e["at"] for e in evs] == sorted((e["at"] for e in evs), reverse=True)


def test_a_project_without_a_feed_starts_from_its_history(env, monkeypatch):  # noqa: F811
    r, bucket = env
    r = seed(r)
    art.adopt(r, ["docs/rollout.md", "docs/architecture.pdf"], None, False, False)
    commit(r.root, "register")
    art.publish(r, "rollout")
    art.publish(r, "architecture")
    (r.root / "docs" / "rollout.md").write_text("# Q3 rollout plan\n\nv2\n")
    commit(r.root, "v2")
    art.publish(art.Repo(r.root), "rollout")
    (bucket / FEED).unlink()  # published before 020: no feed yet
    out = art.feed(art.Repo(r.root), rebuild=True, dry_run=True)
    assert out["action"] == "would-rebuild" and out["events"] == 3 and not (bucket / FEED).exists()
    art.unpublish(art.Repo(r.root), "architecture")  # the first event since: it brings the history with it
    evs = events(bucket)
    assert [e["action"] for e in evs] == ["unpublished", "published", "published", "published"]
    assert [e.get("version") for e in evs if e["address"].endswith("/rollout")] == [2, 1]
    assert art.feed(art.Repo(r.root))["events"] == 4
    assert art.feed(art.Repo(r.root), rebuild=True)["action"] == "rebuilt"
    assert [e["action"] for e in events(bucket)][0] == "unpublished"


def test_the_feed_keeps_the_newest(env, monkeypatch):  # noqa: F811
    r, bucket = env
    r = seed(r)
    monkeypatch.setattr(art, "FEED_MAX", 3)
    art.adopt(r, ["docs/rollout.md"], None, False, False)
    commit(r.root, "register")
    art.publish(r, "rollout")
    for i in range(4):
        art.unpublish(art.Repo(r.root), "rollout")
        art.publish(art.Repo(r.root), "rollout")
    evs = events(bucket)
    assert len(evs) == 3 and evs[0]["action"] == "republished"


def test_a_taken_port_is_an_error_before_anything_is_built(tmp_path):
    import socket

    import pytest
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        port = s.getsockname()[1]
        assert art.port_in_use(port)
        with pytest.raises(art.Fail, match=f"port {port} is already in use"):
            art.http_server(port, tmp_path)
    srv = art.http_server(port, tmp_path)  # free again: it binds
    srv.server_close()
