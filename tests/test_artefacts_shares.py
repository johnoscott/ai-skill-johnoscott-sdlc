"""022: shares are records the Worker checks on every request. The CLI publishes and shares into a folder bucket, and
the real Worker (tests/worker_run.mjs, on tools/r2_folder.mjs) serves it, so both ends are tested together."""

import json
import shutil
import subprocess
import urllib.parse
from pathlib import Path

import pytest
import yaml

from test_artefacts import art, commit, env, git  # noqa: F401  (env is a fixture)
from test_artefacts_lifecycle import seed

NODE = shutil.which("node")
needs_node = pytest.mark.skipif(not NODE, reason="node not installed")
RUN = Path(__file__).parent / "worker_run.mjs"


def worker_target(tmp: Path):
    """Make the test's dir target one the local Worker serves, with a signing key."""
    cfg_path = tmp / "user" / "artefacts.yaml"
    cfg = yaml.safe_load(cfg_path.read_text())
    cfg["targets"]["local"].update({"serve": "worker", "base_url": "https://h.example"})
    cfg_path.write_text(yaml.safe_dump(cfg))
    art.store_key("local", "K")


def published(env_):
    """A project with three published artefacts in two folders, and one unpublished."""
    r, bucket = env_
    r = seed(r)
    (r.root / "docs" / "drafts").mkdir()
    (r.root / "docs" / "drafts" / "idea.md").write_text("# A secret idea\n\nThe narwhal plan.\n")
    commit(r.root, "drafts")
    art.adopt(r, ["docs/rollout.md", "docs/architecture.pdf", "docs/site", "docs/drafts/idea.md"], None, False, False)
    commit(r.root, "register")
    for a in ("rollout", "architecture", "idea"):
        art.publish(art.Repo(r.root), a)
    (r.root / "docs" / "rollout.md").write_text("# Q3 rollout plan\n\nv2, with risks.\n")
    commit(r.root, "v2")
    art.publish(art.Repo(r.root), "rollout")
    return art.Repo(r.root), bucket


def fetch(bucket: Path, reqs: list[dict]) -> list[dict]:
    out = subprocess.run([NODE, str(RUN), str(bucket), "K"], input=json.dumps(reqs), capture_output=True, text=True,
                         check=True).stdout
    return json.loads(out)


def opened(bucket: Path, url: str) -> tuple[str, str]:
    """Open a share link as a browser does: the token goes into a cookie; returns (the share's base path, cookie)."""
    u = urllib.parse.urlsplit(url)
    r = fetch(bucket, [{"path": f"{u.path}?{u.query}"}])[0]
    assert r["status"] == 302 and "t=" not in r["headers"]["location"], r
    return r["headers"]["location"], r["headers"]["set-cookie"].split(";")[0]


@needs_node
def test_a_single_artefact_share_shows_that_artefact_only(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    out = art.share(r, "rollout")
    assert out["action"] == "shared" and out["visible"] == ["acme/widget-app/rollout"]
    where, ck = opened(bucket, out["url"])
    base = "/_share/" + out["share"] + "/"
    assert where == base + "acme/widget-app/rollout/"
    res = fetch(bucket, [
        {"path": where, "cookie": ck},                                              # its page
        {"path": base + "acme/widget-app/rollout/_/index.json", "cookie": ck},      # its metadata, cut down
        {"path": base + "acme/widget-app/_/index.json", "cookie": ck},              # the project's index, cut down
        {"path": base + "acme/widget-app/_/feed.json", "cookie": ck},
        {"path": base + "acme/widget-app/architecture/", "cookie": ck},             # another artefact
        {"path": base + "acme/widget-app/architecture/_/text.txt", "cookie": ck},
        {"path": base + "_viewer/app.js", "cookie": ck},
        {"path": base + "_shares/shares.json", "cookie": ck},
        {"path": base + "acme/widget-app/_/feed.prev.json", "cookie": ck},
        {"path": where},                                                            # no cookie
        {"path": base + "_info", "cookie": ck},
    ])
    page, meta, proj, feed, other, other_text, viewer, registry, prev, anon, info = res
    assert page["status"] == 200 and "v2, with risks" in page["body"]
    assert page["headers"]["cache-control"] == "private, no-store"
    m = json.loads(meta["body"])
    assert [v["commit"] for v in m["versions"]] == [m["current"]]  # the current version only
    kids = json.loads(proj["body"])["children"]
    assert list(kids) == ["rollout"]
    for word in ("architecture", "idea", "secret", "narwhal"):  # nothing else leaks, not even a title
        assert word not in proj["body"] and word not in feed["body"]
    assert [e["address"] for e in json.loads(feed["body"])["events"]] == ["acme/widget-app/rollout"]
    assert other["status"] == 404 and other_text["status"] == 404
    assert viewer["status"] == 200 and registry["status"] == 404 and prev["status"] == 404
    assert anon["status"] == 401
    assert json.loads(info["body"])["allow"] == {"versions": False}


@needs_node
def test_a_folder_share_hides_and_unhides_and_follows_later_publishes(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    dry = art.share(r, path="docs", dry_run=True)
    assert dry["action"] == "would-share" and not (bucket / art.SHARES_KEY).exists()
    assert dry["visible"] == ["acme/widget-app/architecture", "acme/widget-app/idea", "acme/widget-app/rollout"]
    out = art.share(r, path="docs", hide=["docs/drafts"], versions=True)
    assert out["visible"] == ["acme/widget-app/architecture", "acme/widget-app/rollout"]
    sid = out["share"]
    where, ck = opened(bucket, out["url"])
    base = f"/_share/{sid}/"
    first = json.loads((bucket / "acme/widget-app/rollout/_/index.json").read_text())["versions"][0]["commit"]
    assert where == base + "acme/widget-app/_/"
    proj, idea, idea_text, version = fetch(bucket, [
        {"path": base + "acme/widget-app/_/index.json", "cookie": ck},
        {"path": base + "acme/widget-app/idea/", "cookie": ck},
        {"path": base + "acme/widget-app/idea/_/text.txt", "cookie": ck},
        {"path": base + "_v/acme/widget-app/rollout/" + first + "/", "cookie": ck},
    ])
    assert sorted(json.loads(proj["body"])["children"]) == ["architecture", "rollout"]
    assert "narwhal" not in proj["body"] and "idea" not in proj["body"]
    assert idea["status"] == 404 and idea_text["status"] == 404
    assert version["status"] == 200  # versions on: an earlier version of a visible artefact

    art.shares(r, "unhide", sid, ["docs/drafts"])
    proj, idea = fetch(bucket, [{"path": base + "acme/widget-app/_/index.json", "cookie": ck},
                                {"path": base + "acme/widget-app/idea/", "cookie": ck}])
    assert "idea" in json.loads(proj["body"])["children"] and idea["status"] == 200
    art.shares(r, "hide", sid, ["idea"])  # by id this time
    assert fetch(bucket, [{"path": base + "acme/widget-app/idea/", "cookie": ck}])[0]["status"] == 404

    # live: a later publish into the folder shows; a snapshot share doesn't take it
    snap = art.share(r, path="docs", snapshot=True)
    (r.root / "docs" / "later.md").write_text("# Later\n")
    commit(r.root, "later")
    art.adopt(art.Repo(r.root), ["docs/later.md"], None, False, False)
    commit(r.root, "register later")
    art.publish(art.Repo(r.root), "later")
    assert "acme/widget-app/later" in art.shares(r, "show", sid)["visible"]
    assert "acme/widget-app/later" not in art.shares(r, "show", snap["share"])["visible"]


@needs_node
def test_revoke_and_relink_take_effect_on_the_next_request(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    a = art.share(r, "rollout")
    b = art.share(r, "architecture")
    wa, ca = opened(bucket, a["url"])
    wb, cb = opened(bucket, b["url"])
    assert art.shares(r, "revoke", a["share"])["status"] == "revoked"
    gone, other = fetch(bucket, [{"path": wa, "cookie": ca}, {"path": wb, "cookie": cb}])
    assert gone["status"] == 401 and "This share has ended" in gone["body"] and other["status"] == 200
    assert fetch(bucket, [{"path": urllib.parse.urlsplit(a["url"]).path + "?" + urllib.parse.urlsplit(a["url"]).query}])[0]["status"] == 401

    new = art.shares(r, "relink", b["share"])
    old_ck, (wn, cn) = cb, opened(bucket, new["url"])
    old, fresh = fetch(bucket, [{"path": wb, "cookie": old_ck}, {"path": wn, "cookie": cn}])
    assert old["status"] == 401 and fresh["status"] == 200

    with pytest.raises(art.Fail, match="revoke share"):
        art.shares(r, "delete", b["share"])
    assert art.shares(r, "delete", a["share"])["action"] == "deleted"
    assert [s["share"] for s in art.shares(r)["shares"]] == [b["share"]]


@needs_node
def test_expiry_versions_and_the_old_scoped_links(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    out = art.share(r, "rollout", ttl="1h")
    where, ck = opened(bucket, out["url"])
    reg = json.loads((bucket / art.SHARES_KEY).read_text())
    reg["shares"][out["share"]]["expires"] = "2000-01-01T00:00:00Z"
    (bucket / art.SHARES_KEY).write_text(json.dumps(reg))
    assert fetch(bucket, [{"path": where, "cookie": ck}])[0]["status"] == 401
    art.shares(r, "extend", out["share"], ttl="2d")
    assert fetch(bucket, [{"path": where, "cookie": ck}])[0]["status"] == 200

    v = art.share(r, "rollout")  # without --versions: no earlier versions
    commits = [x["commit"] for x in json.loads((bucket / "acme/widget-app/rollout/_/index.json").read_text())["versions"]]
    w2, c2 = opened(bucket, v["url"])
    base = f"/_share/{v['share']}/"
    assert fetch(bucket, [{"path": f"{base}_v/acme/widget-app/rollout/{commits[0]}/", "cookie": c2}])[0]["status"] == 404

    scoped = art.mint("K", "acme/widget-app/rollout", 3600)  # a pre-022 link: unrecorded, so refused
    owner = art.mint("K", "", 3600)
    s, o = fetch(bucket, [{"path": f"/_auth?t={scoped}"}, {"path": f"/_auth?t={owner}"}])
    assert s["status"] == 401 and o["status"] == 302
    with pytest.raises(art.Fail, match="at most 90 days"):
        art.share(r, "rollout", ttl="13w")


def test_shares_need_a_worker_served_target(env):  # noqa: F811
    r, _ = env
    with pytest.raises(art.Fail, match="nothing makes private"):
        art.share(r, "rollout")
