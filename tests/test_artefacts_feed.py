"""020: every action that changes what the site shows adds an event to its project's feed.json, which the viewer's
Feed and notifications read; a project's first event starts the feed from the history its records hold."""

import datetime as dt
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


def test_a_rebuild_that_would_drop_events_needs_a_yes_and_can_be_undone(env):  # noqa: F811
    """021, from the third agent trial: a rebuild ran unasked and lost what the records don't keep."""
    r, bucket = env
    r = seed(r)
    art.adopt(r, ["docs/rollout.md"], None, False, False)
    commit(r.root, "register")
    art.publish(r, "rollout")
    art.tag(art.Repo(r.root), "rollout", ["plan"], [])
    commit(r.root, "tag")
    art.publish(art.Repo(r.root), "rollout")  # a retag event: no record keeps it
    before = (bucket / FEED).read_bytes()

    out = art.feed(art.Repo(r.root), rebuild=True, dry_run=True)
    assert out["action"] == "would-rebuild" and out["drops"] == 1 and out["dropped"] == {"retagged": 1}
    assert out["keeps"] == 1 and [e["action"] for e in out["would_drop"]] == ["retagged"]
    try:
        art.feed(art.Repo(r.root), rebuild=True)
        raise AssertionError("a lossy rebuild went ahead without a yes")
    except art.Fail as e:
        assert "--dry-run" in str(e) and "1 retagged" in str(e)
    assert (bucket / FEED).read_bytes() == before  # refused: nothing written

    done = art.feed(art.Repo(r.root), rebuild=True, yes=True)
    assert done["action"] == "rebuilt" and done["drops"] == 1 and done["kept_previous"].endswith("feed.prev.json")
    assert [e["action"] for e in events(bucket)] == ["published"]
    assert art.feed(art.Repo(r.root), undo=True, dry_run=True)["action"] == "would-undo"
    assert art.feed(art.Repo(r.root), undo=True)["action"] == "undone"
    assert (bucket / FEED).read_bytes() == before  # back as it was
    assert art.feed(art.Repo(r.root), undo=True)["events"] == 1  # the undo is a swap: it can be undone too


def test_undo_without_a_rebuild_is_an_error(env):  # noqa: F811
    r, _ = env
    r = seed(r)
    try:
        art.feed(r, undo=True)
        raise AssertionError("undo with nothing to put back")
    except art.Fail as e:
        assert "only a rebuild keeps one" in str(e)


def test_page_checks_prefer_the_headless_shell(tmp_path, monkeypatch):
    shell = tmp_path / ".cache" / "puppeteer" / "chrome-headless-shell" / "mac_arm-160.0.1.2" / "chrome-headless-shell-mac-arm64" / "chrome-headless-shell"
    old = tmp_path / ".cache" / "puppeteer" / "chrome-headless-shell" / "mac_arm-99.0.1.2" / "chrome-headless-shell-mac-arm64" / "chrome-headless-shell"
    for p in (shell, old):
        p.parent.mkdir(parents=True)
        p.write_text("#!/bin/sh\n")
        p.chmod(0o755)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", str(tmp_path / "nothing"))
    monkeypatch.delenv("SDLC_CHROME", raising=False)
    assert art.find_chrome() == str(shell)  # the newest shell, ahead of any Chrome app
    monkeypatch.setenv("SDLC_CHROME", "/opt/my/chrome")
    assert art.find_chrome() == "/opt/my/chrome"  # a pinned one still wins


def test_a_rebuild_reports_the_repeat_as_lost_not_the_first_publish(env):  # noqa: F811
    """The re-check (021): a version published, unpublished and published again; the records make its first publish,
    so the dry run must name the later one, and every event shown carries its local time."""
    r, bucket = env
    r = seed(r)
    art.adopt(r, ["docs/rollout.md"], None, False, False)
    commit(r.root, "register")
    art.publish(r, "rollout")
    first = events(bucket)[0]["at"]
    feed = json.loads((bucket / FEED).read_text())
    again = {**feed["events"][0], "at": "2099-01-01T00:00:00Z"}  # the same version, recorded again later
    feed["events"].insert(0, again)
    (bucket / FEED).write_text(json.dumps(feed))
    out = art.feed(art.Repo(r.root), rebuild=True, dry_run=True)
    assert out["drops"] == 1 and out["would_drop"][0]["at"] == "2099-01-01T00:00:00Z"
    # the rebuild takes the time from the artefact's record, written a moment before the feed's event: the two can sit
    # either side of a second (this was the suite's occasional failure)
    gap = abs(dt.datetime.fromisoformat(out["newest"][0]["at"].replace("Z", "+00:00"))
              - dt.datetime.fromisoformat(first.replace("Z", "+00:00"))).total_seconds()
    assert gap <= 2 and out["newest"][0]["local"]
