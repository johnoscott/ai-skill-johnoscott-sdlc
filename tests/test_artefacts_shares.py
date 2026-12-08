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


# ---- 025: proof of access

MAC = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Safari/605.1.15"
PHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1"


@needs_node
def test_opening_a_share_is_logged_once_per_viewer_and_page(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    out = art.share(r, path="docs", hide=["docs/drafts"])
    sid, base = out["share"], f"/_share/{out['share']}/"
    u = urllib.parse.urlsplit(out["url"])
    mac = {"user-agent": MAC, "cf-connecting-ip": "203.0.113.77", "cf-ipcountry": "AU", "cf-ray": "r1"}
    phone = {"user-agent": PHONE, "cf-connecting-ip": "2001:db8:abcd:12::1", "cf-ipcountry": "NZ"}
    first = fetch(bucket, [{"path": f"{u.path}?{u.query}", "headers": mac}])[0]
    ck = first["headers"]["set-cookie"].split(";")[0]
    page = base + "acme/widget-app/rollout/"
    fetch(bucket, [
        {"path": page, "cookie": ck, "headers": mac},                                   # a page: logged
        {"path": page, "cookie": ck, "headers": mac},                                   # again at once: a repeat
        {"path": base + "acme/widget-app/_/index.json", "cookie": ck, "headers": mac},  # data: not logged
        {"path": base + "_viewer/app.js", "cookie": ck, "headers": mac},                # the viewer: not logged
        {"path": base + "acme/widget-app/idea/", "cookie": ck, "headers": mac},         # hidden (404): not logged
        {"path": page, "cookie": ck, "headers": phone},                                 # another viewer: logged
    ])
    log = json.loads((bucket / f"_shares/log/{sid}.json").read_text())
    assert [(e["ev"], e["key"]) for e in log["events"]] == [
        ("open-link", "acme/widget-app/_/"), ("view", "acme/widget-app/rollout/index.html"),
        ("view", "acme/widget-app/rollout/index.html")]
    opened_, mac_view, phone_view = log["events"]
    assert log["count"] == 3 and log["first"] == opened_["at"] and log["last"] == phone_view["at"]
    assert mac_view == {**mac_view, "address": "acme/widget-app/rollout", "who": {"type": "link"}, "ip": "203.0.113.0/24",
                        "country": "AU", "ua": "Safari 18 · macOS", "ray": "r1"}
    assert phone_view["ip"] == "2001:db8:abcd::/48" and phone_view["ua"] == "Safari 18 · iPhone"
    assert "203.0.113.77" not in json.dumps(log) and "Mozilla" not in json.dumps(log)  # never the full IP or agent
    # the log is never served, to the recipient or anyone
    assert fetch(bucket, [{"path": base + f"_shares/log/{sid}.json", "cookie": ck},
                          {"path": f"/_shares/log/{sid}.json"}])[0]["status"] == 404

    shown = art.shares(r, "log", sid)
    assert shown["opened"] == 3 and [e["ev"] for e in shown["events"]] == ["view", "view", "open-link"]  # newest first
    assert all(e.get("local") for e in shown["events"]) and "not tamper-proof" in shown["note"]
    assert art.shares(r, "log", sid, limit=1)["shown"] == 1
    row = art.shares(r)["shares"][0]
    assert row["opened"] == 3 and row["last_opened"] == phone_view["at"]
    assert art.shares(r, "show", sid)["opened"] == 3


@needs_node
def test_the_log_keeps_the_newest_2000_within_180_days(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    out = art.share(r, "rollout")
    sid = out["share"]
    old = [{"at": "2020-01-01T00:00:00Z", "ev": "view", "key": "x", "ip": "", "ua": ""}]
    recent = [{"at": f"2026-12-0{1 + i % 7}T00:00:{i % 60:02d}Z", "ev": "view", "key": f"k{i}", "ip": "", "ua": ""}
              for i in range(2000)]
    (bucket / "_shares/log").mkdir(parents=True)
    (bucket / f"_shares/log/{sid}.json").write_text(json.dumps({"v": 1, "count": 2001, "first": "2020-01-01T00:00:00Z",
                                                                "last": recent[-1]["at"], "events": old + recent}))
    opened(bucket, out["url"])
    log = json.loads((bucket / f"_shares/log/{sid}.json").read_text())
    assert len(log["events"]) == 2000 and log["count"] == 2002          # trimmed, the total kept
    assert log["events"][0]["key"] == "k1" and log["events"][-1]["ev"] == "open-link"
    assert log["first"] == "2020-01-01T00:00:00Z"


@needs_node
def test_a_deleted_share_can_take_its_log_with_it(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    out = art.share(r, "rollout")
    opened(bucket, out["url"])
    sid = out["share"]
    assert (bucket / f"_shares/log/{sid}.json").exists()
    art.shares(r, "revoke", sid)
    art.shares(r, "delete", sid, purge_log=True)
    assert not (bucket / f"_shares/log/{sid}.json").exists()


# ---- 025: the owner's endpoints, for the Shares panel

OWNER_W = {"origin": "https://h.example", "content-type": "application/json", "x-sdlc-owner": "1"}


def owner_cookie() -> str:
    return "sdlc_auth=" + art.mint("K", "", 3600)


def call(bucket, method, path, body=None, cookie=None, headers=None):
    q = {"path": "/_owner/" + path, "method": method, "cookie": cookie if cookie is not None else owner_cookie(),
         "headers": {**(OWNER_W if method != "GET" else {}), **(headers or {})}}
    if body is not None:
        q["body"] = json.dumps(body)
    r = fetch(bucket, [q])[0]
    return r["status"], (json.loads(r["body"]) if r["body"].startswith(("{", "[")) else r["body"])


@needs_node
def test_only_the_owner_reaches_the_owner_endpoints_and_writes_need_the_checks(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    assert call(bucket, "GET", "me") == (200, {"owner": True, "who": "owner"})
    assert call(bucket, "GET", "me", cookie="")[0] == 401
    out = art.share(r, "rollout")
    _, ck = opened(bucket, out["url"])
    assert call(bucket, "GET", "shares", cookie=ck)[0] == 401                      # a recipient is not the owner
    body = {"scope": {"type": "artefact", "address": "acme/widget-app/rollout"}, "ttl": "1d"}
    assert call(bucket, "POST", "shares", body, headers={"origin": "https://evil.example"})[0] == 403
    assert call(bucket, "POST", "shares", body, headers={"content-type": "text/plain"})[0] == 415
    assert call(bucket, "POST", "shares", body, headers={"x-sdlc-owner": ""})[0] == 403
    assert fetch(bucket, [{"path": "/_owner/me"}])[0]["status"] == 401
    assert call(bucket, "POST", "shares", {**body, "ttl": "91d"})[0] == 400       # at most 90 days
    assert call(bucket, "POST", "shares", {"scope": {"type": "path", "node": "_shares"}, "ttl": "1d"})[0] == 400


@needs_node
def test_the_panel_makes_and_manages_the_same_shares_as_the_cli(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    scope = {"type": "path", "node": "acme/widget-app", "location": "docs"}
    st, dry = call(bucket, "POST", "shares", {"scope": scope, "ttl": "7d", "dry": True})
    assert st == 200 and dry["action"] == "would-share" and not (bucket / art.SHARES_KEY).exists()
    assert [i["address"] for i in dry["items"]] == ["acme/widget-app/architecture", "acme/widget-app/idea", "acme/widget-app/rollout"]
    st, made = call(bucket, "POST", "shares", {"scope": scope, "ttl": "7d", "label": "Docs", "hide": ["location:docs/drafts"]})
    assert st == 201 and made["count"] == 2 and made["by"] == "owner"
    sid = made["share"]
    # the CLI sees it as its own, and its link works
    cli = art.shares(r, "show", sid)
    assert cli["visible"] == ["acme/widget-app/architecture", "acme/widget-app/rollout"] and cli["label"] == "Docs"
    where, ck = opened(bucket, made["url"])
    assert where == f"/_share/{sid}/acme/widget-app/_/"
    # hide one more and show the drafts again; items mark what's hidden
    st, _ = call(bucket, "PATCH", f"shares/{sid}", {"hide": ["acme/widget-app/architecture"], "unhide": ["location:docs/drafts"]})
    assert st == 200
    st, items = call(bucket, "GET", f"shares/{sid}/items")
    assert {i["address"].split("/")[-1]: i["hidden"] for i in items["items"]} == {"architecture": True, "idea": False, "rollout": False}
    proj = fetch(bucket, [{"path": f"/_share/{sid}/acme/widget-app/_/index.json", "cookie": ck}])[0]
    assert sorted(json.loads(proj["body"])["children"]) == ["idea", "rollout"]
    # a CLI write after the panel's keeps both (rev moves on)
    art.shares(r, "extend", sid, ttl="14d")
    st, one = call(bucket, "GET", f"shares/{sid}")
    assert one["hide"] == ["acme/widget-app/architecture"] and one["expires"] > made["expires"]
    # the log, a new link, revoke, delete
    fetch(bucket, [{"path": f"/_share/{sid}/acme/widget-app/rollout/", "cookie": ck}])
    st, log = call(bucket, "GET", f"shares/{sid}/log")
    assert log["opened"] == 2 and [e["ev"] for e in log["events"]] == ["view", "open-link"]
    st, re_ = call(bucket, "POST", f"shares/{sid}/relink", {})
    assert re_["gen"] == 2 and fetch(bucket, [{"path": where, "cookie": ck}])[0]["status"] == 401  # the old link ended
    assert opened(bucket, re_["url"])[0] == where
    assert call(bucket, "DELETE", f"shares/{sid}", {})[0] == 409                    # revoke first
    st, rv = call(bucket, "POST", f"shares/{sid}/revoke", {})
    assert rv["status"] == "revoked" and art.shares(r)["shares"][0]["status"] == "revoked"
    assert call(bucket, "GET", f"shares/{sid}/link")[0] == 409
    assert call(bucket, "DELETE", f"shares/{sid}?purge=1", {})[0] == 200
    assert art.shares(r)["count"] == 0 and not (bucket / f"_shares/log/{sid}.json").exists()


@needs_node
def test_a_panel_share_of_one_artefact_and_a_snapshot(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    st, one = call(bucket, "POST", "shares", {"scope": {"type": "artefact", "address": "acme/widget-app/rollout"}, "ttl": "12h"})
    assert st == 201 and [i["address"] for i in one["items"]] == ["acme/widget-app/rollout"]
    assert call(bucket, "PATCH", f"shares/{one['share']}", {"hide": ["acme/widget-app/rollout"]})[0] == 400
    st, snap = call(bucket, "POST", "shares", {"scope": {"type": "path", "node": "acme/widget-app", "location": None},
                                               "ttl": "1d", "snapshot": True})
    assert st == 201 and "snapshot" in snap["what"] and len(snap["scope"]["only"]) == 3
