"""The bundled artefacts.py script, end to end against the `dir` backend (a folder stands in for the bucket)."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "src" / "scripts" / "artefacts.py"
spec = importlib.util.spec_from_file_location("artefacts", SCRIPT)
art = importlib.util.module_from_spec(spec)
sys.modules["artefacts"] = art  # @dataclass looks its module up while the class is built
spec.loader.exec_module(art)

GIT_ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t"}


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
                          env=GIT_ENV).stdout.strip()


def commit(repo, msg="change"):
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", msg)


@pytest.fixture
def env(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "remote", "add", "origin", "git@github.com:Acme/Widget-App.git")
    bucket = tmp_path / "bucket"
    monkeypatch.setenv("SDLC_ARTEFACTS_CONFIG", str(tmp_path / "user" / "artefacts.yaml"))
    monkeypatch.setenv("SDLC_AGENT", "test")
    monkeypatch.setenv("SDLC_ARTEFACTS_THUMBS", "0")  # no headless Chrome in unit tests
    monkeypatch.setenv("SDLC_ARTEFACTS_RUNTIME", "0")  # nor the page-load check (its own tests turn it on)
    art.setup_target("local", "dir", None, None, str(bucket), None, True)
    r = art.Repo(repo)
    art.init(r, None, None, None)
    return r, bucket


def cli(r, *args):
    return art.main(["-C", str(r.root), *args])


def test_init_names_the_project_from_the_remote_once(env):
    r, _ = env
    cfg = r.config()
    assert (cfg["project"], cfg["group"]) == ("widget-app", "acme")
    with pytest.raises(art.Fail, match="relocate"):
        art.init(r, "other", None, None)


def test_publish_refuses_uncommitted_then_publishes_and_is_idempotent(env):
    r, bucket = env
    art.new(r, "design", None, "md", "Design notes")
    with pytest.raises(art.Fail, match="not committed"):
        art.publish(r, "design")
    commit(r.root, "add design")

    res = art.publish(r, "design")
    assert res["action"] == "published" and res["address"] == "acme/widget-app/design"
    c = res["commit"]
    assert (bucket / "acme/widget-app/design/index.html").read_text().count("Design notes") >= 1
    assert (bucket / "acme/widget-app/design/index.md").exists()  # raw markdown beside the html
    assert (bucket / f"_v/acme/widget-app/design/{c}/index.html").exists()
    assert (bucket / "_viewer/app.js").exists()
    assert b'data-index="_/index.json"' in (bucket / "index.html").read_bytes()  # / lists the groups
    for node in ("", "acme", "acme/widget-app", "acme/widget-app/design"):
        assert (bucket / node / "_" / "index.html").exists(), node
        assert (bucket / node / "_" / "index.json").exists(), node
    root = json.loads((bucket / "_/index.json").read_text())
    assert root["children"]["acme"]["kind"] == "node"
    proj = json.loads((bucket / "acme/widget-app/_/index.json").read_text())
    assert proj["children"]["design"]["current"] == c

    assert art.publish(r, "design")["action"] == "unchanged"
    assert len([e for e in r.log() if e["action"] == "publish"]) == 1


def test_dirty_source_is_refused(env):
    r, _ = env
    art.new(r, "notes", None, "md", None)
    commit(r.root)
    (r.dir / "notes" / "index.md").write_text("# changed\n")
    with pytest.raises(art.Fail, match="uncommitted changes"):
        art.publish(r, "notes")


def test_every_version_is_kept_and_rollback_restores_one(env):
    r, bucket = env
    art.new(r, "doc", None, "md", "Doc")
    commit(r.root, "v1")
    v1 = art.publish(r, "doc")["commit"]
    (r.dir / "doc" / "index.md").write_text("# Doc\n\nsecond\n")
    (r.dir / "doc" / "extra.md").write_text("# extra\n")
    commit(r.root, "v2")
    v2 = art.publish(r, "doc")["commit"]

    meta = art.versions(r, "doc")
    assert [v["commit"] for v in meta["versions"]] == [v1, v2]
    assert meta["versions"][1]["subject"] == "v2"
    assert (bucket / f"_v/acme/widget-app/doc/{v1}/index.html").exists()
    assert (bucket / "acme/widget-app/doc/extra.html").exists()

    res = art.rollback(r, "doc", v1[:7])
    assert res["commit"] == v1
    assert "second" not in (bucket / "acme/widget-app/doc/index.md").read_text()
    assert not (bucket / "acme/widget-app/doc/extra.md").exists()  # files only v2 had are gone from current
    assert (bucket / f"_v/acme/widget-app/doc/{v2}/extra.md").exists()  # …but kept in its version
    assert art.versions(r, "doc")["current"] == v1


def test_unpublish_removes_current_and_keeps_versions(env):
    r, bucket = env
    art.new(r, "gone", None, "md", None)
    commit(r.root)
    c = art.publish(r, "gone")["commit"]
    res = art.unpublish(r, "gone")
    assert res["kept_versions"] == 1
    assert not (bucket / "acme/widget-app/gone/index.html").exists()
    assert (bucket / f"_v/acme/widget-app/gone/{c}/index.html").exists()
    node = json.loads((bucket / "acme/widget-app/_/index.json").read_text())
    assert node["children"]["gone"]["unpublished"] is True
    assert art.status(r)[0]["published"] == "unpublished"
    assert art.publish(r, "gone")["action"] == "republished"  # back, as the version it was (019: no copy)


def test_feature_artefacts_are_prefixed_and_symlinked_from_the_feature_dir(env):
    r, _ = env
    (r.root / "changes" / "123-PLAYER").mkdir(parents=True)
    res = art.new(r, "design", "123", "md", None)
    assert res["id"] == "123-design"
    link = r.root / "changes/123-PLAYER/artefacts/design"
    assert link.is_symlink() and (link / "index.md").exists()
    assert os.readlink(link) == "../../../artefacts/123-design"

    link.unlink()
    assert art.link(r) == {"123-design": str(link)}  # link repairs it
    assert link.is_symlink()


def test_layouts_and_reserved_names():
    assert art.address("{group}/{project}/{id}", {"group": "g", "project": "p", "id": "x"}) == "g/p/x"
    assert art.address("{project}/{feature}/{id}", {"project": "p", "feature": "123", "id": "x"}) == "p/123/x"
    with pytest.raises(art.Fail, match="needs feature"):
        art.address("{project}/{feature}/{id}", {"project": "p", "id": "x"})
    with pytest.raises(art.Fail, match="unknown placeholders"):
        art.address("{nope}/{id}", {"id": "x"})
    with pytest.raises(art.Fail, match="reserved"):
        art.address("_v/{id}", {"id": "x"})


def test_viewer_stub_points_at_the_root_from_any_depth():
    assert b'data-root="../"' in art.stub_html("")
    assert b'src="../../../../_viewer/app.js"' in art.stub_html("g/p/x")
    root_page = art.stub_html("", at_root_page=True)
    assert b'data-root="./"' in root_page and b'data-index="_/index.json"' in root_page


def test_the_viewer_is_an_installable_web_app_without_cache_busting():
    import json
    stub = art.stub_html("g/p/x").decode()
    # the manifest (fetched with the sign-in's cookie), icons and theme colour; no ?v= anywhere
    assert '<link rel="manifest" href="../../../../_viewer/manifest.webmanifest" crossorigin="use-credentials">' in stub
    assert 'rel="apple-touch-icon"' in stub and 'name="theme-color"' in stub and "?v=" not in stub
    m = json.loads((art.VIEWER_SRC / "manifest.webmanifest").read_text())
    assert m["display"] == "standalone" and m["start_url"] == m["scope"] == "../"
    for icon in m["icons"]:  # every icon it names ships with the viewer
        assert (art.VIEWER_SRC / icon["src"]).is_file()
    assert {"192x192", "512x512"} <= {i["sizes"] for i in m["icons"]}
    assert any(i.get("purpose") == "maskable" for i in m["icons"])
    assert art.ctype("_viewer/manifest.webmanifest").startswith("application/manifest+json")
    # the only service worker is Web Push's (024), with no fetch handler: nothing cached, updates show on the next load
    assert [p.name for p in art.VIEWER_SRC.glob("*sw*.js")] == ["sw.js"]
    assert "\"fetch\"" not in (art.VIEWER_SRC / "sw.js").read_text() and "caches." not in (art.VIEWER_SRC / "sw.js").read_text()


def test_pdf_and_single_html_sources(env):
    r, bucket = env
    (r.dir / "spec.pdf").write_bytes(b"%PDF-1.4 fake\n")
    (r.dir / "page.html").write_text("<!doctype html><p>hi</p>\n")
    cfg = r.config()
    cfg["artefacts"]["spec"] = {"title": "Spec", "source": "artefacts/spec.pdf"}
    cfg["artefacts"]["page"] = {"title": "Page", "source": "artefacts/page.html"}
    art.save_yaml(r.config_path, cfg)
    commit(r.root)
    art.publish(r, "spec")
    art.publish(r, "page")
    assert (bucket / "acme/widget-app/spec/spec.pdf").exists()
    assert b"<embed" in (bucket / "acme/widget-app/spec/index.html").read_bytes()
    assert (bucket / "acme/widget-app/page/index.html").read_text() == "<!doctype html><p>hi</p>\n"


def test_status_reports_behind_after_a_new_commit(env):
    r, _ = env
    art.new(r, "s", None, "md", None)
    commit(r.root)
    assert art.status(r)[0]["published"] == "never"
    art.publish(r, "s")
    assert art.status(r)[0]["published"].startswith("current")
    (r.dir / "s" / "index.md").write_text("# new\n")
    commit(r.root)
    assert art.status(r)[0]["published"].startswith("behind")


def test_setup_status_for_a_folder_target_is_complete(env):
    st = art.setup_status(None)
    assert st["target"] == "local" and st["complete"] is True


def test_setup_status_without_any_target_says_what_to_do(tmp_path, monkeypatch):
    monkeypatch.setenv("SDLC_ARTEFACTS_CONFIG", str(tmp_path / "none.yaml"))
    st = art.setup_status(None)
    assert st["complete"] is False and "setup target" in st["next"]


def test_cli_json_errors_and_exit_codes(env, capsys):
    r, _ = env
    assert cli(r, "--json", "publish", "nope") == 1
    assert json.loads(capsys.readouterr().out)["ok"] is False
    assert cli(r, "--json", "status") == 0


def test_workspace_child_uses_the_workspace_ledger(tmp_path, monkeypatch):
    ws = tmp_path / "ws"
    child = ws / "repo" / "app" / "x"
    child.mkdir(parents=True)
    git(ws, "init", "-q")
    git(child, "init", "-q")
    (ws / "workspace.yaml").write_text("repos: []\n")
    assert art.ledger_root(child) == ws.resolve() or art.ledger_root(child) == ws


def test_dir_target_with_a_host_gives_http_urls(tmp_path, monkeypatch):
    monkeypatch.setenv("SDLC_ARTEFACTS_CONFIG", str(tmp_path / "u.yaml"))
    t = art.setup_target("local", "dir", None, "localhost:8799", str(tmp_path / "b"), None, True)
    assert t["base_url"] == "http://localhost:8799"
    assert art.url_for(t, "g/p/x", viewer=True) == "http://localhost:8799/g/p/x/_/"


@pytest.mark.parametrize("status,headers,body,ok", [
    (302, {"Location": "https://team.cloudflareaccess.com/cdn-cgi/access/login/x"}, b"", True),
    (403, {"cf-access-domain": "artefacts.example.com"}, b"", True),
    (403, {"Server": "cloudflare"}, b"error code: 1010\n", False),  # a bot block is NOT Access
    (404, {"Server": "cloudflare"}, b"<title>Not Found</title>", False),
    (200, {}, b"<!doctype html>", False),
])
def test_access_check_only_trusts_access_itself(monkeypatch, status, headers, body, ok):
    monkeypatch.setattr(art, "http_probe", lambda url: (status, headers, body))
    good, detail = art.access_check("https://artefacts.example.com")
    assert good is ok
    if not ok:
        assert "OPEN" in detail


def test_index_check(monkeypatch):
    monkeypatch.setattr(art, "http_probe", lambda url: (200, {}, b"<p>sdlc index ok</p>"))
    assert art.index_check("https://h")[0] is True
    monkeypatch.setattr(art, "http_probe", lambda url: (404, {}, b"Not Found"))
    assert art.index_check("https://h")[0] is False
    monkeypatch.setattr(art, "http_probe", lambda url: (302, {"Location": "https://t.cloudflareaccess.com/"}, b""))
    assert art.index_check("https://h")[0] is None


def test_signed_links_round_trip_and_ttl():
    tok = art.mint("k", "g/p/x", 3600)
    assert tok.count(".") == 1
    assert art.parse_ttl("7d") == 7 * 86400 and art.parse_ttl("12h") == 43200
    with pytest.raises(art.Fail):
        art.parse_ttl("soon")


def test_key_is_kept_outside_the_config(tmp_path, monkeypatch):
    monkeypatch.setenv("SDLC_ARTEFACTS_CONFIG", str(tmp_path / "u.yaml"))
    where = art.store_key("t", "s3cret")
    assert art.load_key("t") == "s3cret" and oct(Path(where).stat().st_mode & 0o777) == "0o600"
    assert not (tmp_path / "u.yaml").exists()


@pytest.mark.skipif(not __import__("shutil").which("node"), reason="node not installed")
def test_worker_serves_only_signed_requests(tmp_path):
    worker = SCRIPT.parent / "artefacts_worker" / "index.js"
    mod = worker  # an ES module (artefacts_worker/package.json), imported in place with its siblings
    out = subprocess.run(["node", str(Path(__file__).parent / "worker_check.mjs"), str(mod), "K",
                          art.mint("K", "", 3600), art.mint("K", "g/p/x", 3600)],
                         capture_output=True, text=True, check=True).stdout
    r = json.loads(out)
    assert r["anon_root"] == 401 and r["anon_probe"] == 200 and r["nokey"] == 401
    assert r["auth_all"] == [302, "/"] and r["all_root"] == 200 and r["all_y"] == 200 and r["bad"] == 401
    # a scoped link (pre-022: unrecorded, unrevocable) is refused; shares replace it (tests/test_artefacts_shares.py)
    assert r["scoped_loc"] is None and r["scoped_x"] == 401 and r["scoped_version"] == 401
    assert r["scoped_viewer"] == 401 and r["scoped_y"] == 401 and r["scoped_root"] == 401
    assert r["redirect"] == 301 and r["missing"] == 404


def fake_thumbs(monkeypatch, dark=True, calls=None):
    """Thumbnails without Chrome: light sizes always, dark ones when `dark` (False: no dark look)."""
    monkeypatch.setattr(art, "thumbs_possible", lambda: True)

    def make(files, kind):
        if calls is not None:
            calls.append(kind)
        light = {s: f"L{s}-{kind}".encode() for s in "sml"}
        return {"light": light, "dark": {s: f"D{s}-{kind}".encode() for s in "sml"} if dark else False}
    monkeypatch.setattr(art, "make_thumbnails", make)


def test_thumbnails_types_and_backfill(env, monkeypatch):
    r, bucket = env
    art.new(r, "doc", None, "md", "Doc")
    commit(r.root, "v1")
    v1 = art.publish(r, "doc")["commit"]  # thumbnails off: published without one
    proj = json.loads((bucket / "acme/widget-app/_/index.json").read_text())
    assert proj["children"]["doc"]["type"] == "md" and proj["children"]["doc"]["source"] == "artefacts/doc/index.md"
    assert proj["children"]["doc"]["thumb"] is None
    assert art.publish(r, "doc")["action"] == "unchanged"  # and none is asked for while they can't be made

    fake_thumbs(monkeypatch)
    meta = json.loads((bucket / "acme/widget-app/doc/_/index.json").read_text())
    meta.pop("source")  # as if published by an older version of the script
    (bucket / "acme/widget-app/doc/_/index.json").write_text(json.dumps(meta))
    res = art.publish(r, "doc")
    assert res["action"] == "unchanged" and res["added"] == "thumbnails, dark thumbnails"
    base = "acme/widget-app/doc/_/thumbs"
    assert (bucket / f"{base}/{v1}.m.webp").read_bytes() == b"Lm-md"
    assert (bucket / f"{base}/{v1}.dark.l.webp").read_bytes() == b"Dl-md"

    (r.dir / "doc" / "index.md").write_text("# Doc\n\nv2\n")
    commit(r.root, "v2")
    v2 = art.publish(r, "doc")["commit"]
    proj = json.loads((bucket / "acme/widget-app/_/index.json").read_text())
    line = proj["children"]["doc"]
    assert line["thumb"] == f"{base}/{v2}.m.webp"
    assert line["thumbs"] == {s: f"{base}/{v2}.{s}.webp" for s in "sml"}
    assert line["thumbs_dark"]["s"] == f"{base}/{v2}.dark.s.webp"
    art.rollback(r, "doc", v1)
    proj = json.loads((bucket / "acme/widget-app/_/index.json").read_text())
    assert proj["children"]["doc"]["thumb"] == f"{base}/{v1}.m.webp"
    assert proj["children"]["doc"]["thumbs_dark"]["m"] == f"{base}/{v1}.dark.m.webp"


def test_no_dark_look_is_recorded_and_not_asked_again(env, monkeypatch):
    r, bucket = env
    calls = []
    fake_thumbs(monkeypatch, dark=False, calls=calls)
    art.new(r, "doc", None, "md", "Doc")
    commit(r.root, "v1")
    v1 = art.publish(r, "doc")["commit"]
    meta = json.loads((bucket / "acme/widget-app/doc/_/index.json").read_text())
    assert meta["thumbs_dark"] is False and meta["versions"][0]["thumbs_dark"] is False
    assert not (bucket / f"acme/widget-app/doc/_/thumbs/{v1}.dark.m.webp").exists()
    assert art.publish(r, "doc")["action"] == "unchanged" and len(calls) == 1  # checked once, not again
    ev = json.loads((bucket / "acme/widget-app/_/feed.json").read_text())["events"][0]
    assert ev["thumbs"]["m"].endswith(f"{v1}.m.webp") and ev["thumbs_dark"] is False


def test_older_thumbnails_are_filled_without_a_new_version(env, monkeypatch):
    r, bucket = env
    art.new(r, "doc", None, "md", "Doc")
    commit(r.root, "v1")
    v1 = art.publish(r, "doc")["commit"]
    (r.dir / "doc" / "index.md").write_text("# Doc\n\nv2\n")
    commit(r.root, "v2")
    v2 = art.publish(r, "doc")["commit"]
    for v, m in ((v1, "old1"), (v2, "old2")):  # as published before 016: one medium PNG each
        meta = json.loads((bucket / "acme/widget-app/doc/_/index.json").read_text())
        for ver in meta["versions"]:
            if ver["commit"] == v:
                ver["thumb"] = f"acme/widget-app/doc/_/thumbs/{v}.png"
        if meta["current"] == v:
            meta["thumb"] = f"acme/widget-app/doc/_/thumbs/{v}.png"
        (bucket / "acme/widget-app/doc/_/index.json").write_text(json.dumps(meta))
    feed_before = json.loads((bucket / "acme/widget-app/_/feed.json").read_text())["events"]
    fake_thumbs(monkeypatch)

    rows = art.publish_many(r, True, dry_run=True)["artefacts"]
    assert [x["action"] for x in rows] == ["would-thumb"]
    rows = art.publish_many(r, True)["artefacts"]
    assert rows[0]["action"] == "unchanged" and "dark thumbnails" in rows[0]["added"]
    meta = json.loads((bucket / "acme/widget-app/doc/_/index.json").read_text())
    assert len(meta["versions"]) == 2 and meta["thumb"].endswith(f"{v2}.m.webp")
    assert "thumbs" not in meta["versions"][0]  # the older version waits for thumb fill --versions
    assert json.loads((bucket / "acme/widget-app/_/feed.json").read_text())["events"] == feed_before  # no event

    assert [x["action"] for x in cli_json(r, "thumb", "fill", "doc", "--versions", "--dry-run")["artefacts"]] == ["would-thumb"]
    res = art.thumb_fill(r, "doc", versions=True)
    assert [(x["commit"], x["action"]) for x in res["artefacts"]] == [(v1, "thumbed")]
    meta = json.loads((bucket / "acme/widget-app/doc/_/index.json").read_text())
    assert meta["versions"][0]["thumbs_dark"]["l"].endswith(f"{v1}.dark.l.webp")
    assert (bucket / f"acme/widget-app/doc/_/thumbs/{v1}.dark.l.webp").read_bytes() == b"Dl-md"
    assert art.thumb_fill(r, None, versions=True)["artefacts"] == [{"id": "doc", "action": "unchanged"}]


def test_thumb_fill_redo_remakes_what_is_there(env, monkeypatch):
    r, bucket = env
    art.new(r, "doc", None, "md", "Doc")
    commit(r.root, "v1")
    fake_thumbs(monkeypatch)
    v1 = art.publish(r, "doc")["commit"]
    (r.dir / "doc" / "index.md").write_text("# Doc\n\nv2\n")
    commit(r.root, "v2")
    v2 = art.publish(r, "doc")["commit"]
    assert art.thumb_fill(r, "doc", versions=True)["artefacts"] == [{"id": "doc", "action": "unchanged"}]
    feed_before = json.loads((bucket / "acme/widget-app/_/feed.json").read_text())["events"]

    calls = []
    fake_thumbs(monkeypatch, dark=False, calls=calls)  # the page has since lost its dark look
    rows = art.thumb_fill(r, "doc", redo=True, dry_run=True)["artefacts"]
    assert [(x["commit"], x["action"]) for x in rows] == [(v2, "would-rethumb")] and calls == []
    rows = cli_json(r, "thumb", "fill", "--all", "--versions", "--redo")["artefacts"]
    assert sorted((x["commit"], x["action"]) for x in rows) == sorted([(v1, "rethumbed"), (v2, "rethumbed")])
    meta = json.loads((bucket / "acme/widget-app/doc/_/index.json").read_text())
    assert meta["thumbs_dark"] is False and all(v["thumbs_dark"] is False for v in meta["versions"])
    assert len(meta["versions"]) == 2
    proj = json.loads((bucket / "acme/widget-app/_/index.json").read_text())
    assert proj["children"]["doc"]["thumbs_dark"] is False  # the folder pages follow
    events = json.loads((bucket / "acme/widget-app/_/feed.json").read_text())["events"]
    assert len(events) == len(feed_before) and all(e["thumbs_dark"] is False for e in events)  # no event; theirs follow


def test_thumb_fill_updates_the_feed_and_covers_the_whole_target(env, monkeypatch):
    r, bucket = env
    art.new(r, "doc", None, "md", "Doc")
    commit(r.root, "v1")
    v1 = art.publish(r, "doc")["commit"]  # thumbnails off: the event has none
    (r.dir / "doc" / "index.md").write_text("# Doc\n\nv2\n")
    commit(r.root, "v2")
    v2 = art.publish(r, "doc")["commit"]
    feed = lambda: {e["commit"]: e for e in json.loads((bucket / "acme/widget-app/_/feed.json").read_text())["events"]}  # noqa: E731
    assert "thumbs" not in feed()[v1] and "thumbs" not in feed()[v2]

    fake_thumbs(monkeypatch)
    res = art.thumb_fill(None, None, versions=True, published=True)  # no repo: the target's own indexes
    assert sorted((x["id"], x["commit"], x["action"]) for x in res["artefacts"]) == sorted(
        [("acme/widget-app/doc", v1, "thumbed"), ("acme/widget-app/doc", v2, "thumbed")])
    assert res["feed_events_updated"] == 2
    ev = feed()
    assert ev[v1]["thumbs_dark"]["m"].endswith(f"{v1}.dark.m.webp") and ev[v2]["thumb"].endswith(f"{v2}.m.webp")
    assert len(ev) == 2  # no event added

    again = art.thumb_fill(None, None, versions=True, published=True)
    assert [x["action"] for x in again["artefacts"]] == ["unchanged"] and again["feed_events_updated"] == 0


def test_thumb_fill_carries_on_past_a_failure(env, monkeypatch):
    r, _bucket = env
    for i in ("a", "b"):
        art.new(r, i, None, "md", i.upper())
    commit(r.root, "two")
    fake_thumbs(monkeypatch)

    def one(b, addr, i, versions, dry_run, redo=False):
        if i == "a":
            raise art.Fail("reading x from R2 failed: boom")
        return [{"id": i, "action": "thumbed"}], None
    monkeypatch.setattr(art, "_fill_addr", one)
    res = art.thumb_fill(r, None)
    assert [(x["id"], x["action"]) for x in res["artefacts"]] == [("a", "failed"), ("b", "thumbed")]
    assert res["failed"] == 1 and res["ok"] is False


def cli_json(r, *args):
    import contextlib
    import io as _io
    buf = _io.StringIO()
    with contextlib.redirect_stdout(buf):
        art.main(["-C", str(r.root), "--json", *args])
    return json.loads(buf.getvalue())


@pytest.mark.skipif(not __import__("shutil").which("node"), reason="node not installed")
def test_worker_keeps_stars_per_signed_in_person(tmp_path):
    worker = SCRIPT.parent / "artefacts_worker" / "index.js"
    mod = worker  # an ES module (artefacts_worker/package.json), imported in place with its siblings
    out = subprocess.run(["node", str(Path(__file__).parent / "worker_prefs_check.mjs"), str(mod), "K",
                          art.mint("K", "", 3600), art.mint("K", "g/p/x", 3600)],
                         capture_output=True, text=True, check=True).stdout
    r = json.loads(out)
    assert r["anon"] == 401 and r["anon_put"] == 401
    assert r["alice_empty"] == {"status": 200, "body": {"v": 1, "stars": {}}}
    assert r["alice_put"]["body"]["stars"] == {"g/p/x": {"on": True, "at": 100}, "g/p/y": {"on": True, "at": 100}}
    # the later change wins per star: an older star is ignored, a later unstar sticks
    assert r["alice_get"]["body"]["stars"] == {"g/p/x": {"on": True, "at": 100}, "g/p/y": {"on": False, "at": 200}}
    assert r["bob_get"]["body"]["stars"] == {}  # each person their own
    assert r["owner_link"]["status"] == 200 and r["scoped_link"] == 401 and r["share"] in (401, 404)
    assert r["cross_origin"] == 403 and r["not_json"] == 400 and r["too_big"] == 413 and r["delete"] == 405
    assert len(r["keys"]) == 1 and r["raw_file"] == 404 and r["post_elsewhere"] == 405
    assert not r["file_has_email"]


@pytest.mark.skipif(not __import__("shutil").which("node"), reason="node not installed")
def test_worker_accepts_cloudflare_access_and_share_links(tmp_path):
    worker = SCRIPT.parent / "artefacts_worker" / "index.js"
    mod = worker  # an ES module (artefacts_worker/package.json), imported in place with its siblings
    out = subprocess.run(["node", str(Path(__file__).parent / "worker_access_check.mjs"), str(mod), "K",
                          art.mint("K", "g/p/x", 3600)], capture_output=True, text=True, check=True).stdout
    r = json.loads(out)
    assert r["anon"] == 401
    assert r["access_root"] == 200 and r["access_y"] == 200 and r["access_cookie"] == 200
    assert r["wrong_aud"] == 401 and r["expired"] == 401 and r["forged"] == 401 and r["wrong_iss"] == 401
    assert r["certs_fetched"] == 1  # cached
    # a v1 share link is refused since 022 (shares are records: tests/test_artefacts_shares.py)
    assert r["share_set"][0] == 401
    assert r["share_x"] == 401 and r["share_viewer"] == 401
    assert r["share_y"] == 401 and r["share_main"] == 401 and r["share_anon"] == 401 and r["share_bad"] == 401


def test_the_owners_link_goes_through_auth(tmp_path, monkeypatch):
    monkeypatch.setattr(art, "load_key", lambda name: "K")
    t = {"backend": "cloudflare-r2", "base_url": "https://a.example.com"}
    assert art.signed_link("x", t, "", "7d", "/")["url"].startswith("https://a.example.com/_auth?t=")


def test_setup_sso_explains_then_validates(tmp_path, monkeypatch):
    monkeypatch.setenv("SDLC_ARTEFACTS_CONFIG", str(tmp_path / "u.yaml"))
    art.save_yaml(tmp_path / "u.yaml", {"default": "x", "targets": {"x": {
        "backend": "cloudflare-r2", "bucket": "b", "host": "a.example.com", "base_url": "https://a.example.com"}}})
    monkeypatch.setattr(art, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, "logged in", ""))
    monkeypatch.setattr(art, "wrangler_ok", lambda: (True, "wrangler logged in"))  # 042: what setup_step calls
    shown = art.setup_sso("x", art.load_yaml(tmp_path / "u.yaml")["targets"]["x"], {}, None, None, False, None)
    assert not shown["ok"] and "Create token" in shown["would_run"] and "a.example.com/_share" in shown["would_run"]
    assert "Bypass" in art.setup_step("sso", "x", False, how=True)["how"]
    with pytest.raises(art.Fail):
        art.setup_sso("x", {"host": "h", "bucket": "b"}, {}, "acme", "not-hex", False, None)
    plan = art.setup_sso("x", {"host": "h", "bucket": "b"}, {}, "acme", "A" * 64, False, None)
    assert "ACCESS_TEAM=acme.cloudflareaccess.com" in plan["would_run"]


def test_provision_access_makes_both_applications_and_is_idempotent(monkeypatch):
    calls, store = [], {"policies": [], "apps": []}

    def api(token, method, path, body=None):
        calls.append((method, path.split("/access/")[-1] if "/access/" in path else path))
        if path.endswith("/access/organizations"):
            return {"auth_domain": "acme.cloudflareaccess.com"}
        kind = "policies" if "/access/policies" in path else "apps"
        if method == "GET":
            return store[kind]
        item = {**body, "id": body.get("name"), **({"aud": "f" * 64} if kind == "apps" else {})}
        if method == "POST":
            store[kind].append(item)
        return item
    monkeypatch.setattr(art, "cf_api", api)
    got = art.provision_access("T", "acct", "a.example.com", "me@example.com")
    assert got == {"team": "acme.cloudflareaccess.com", "aud": "f" * 64}
    assert [a["domain"] for a in store["apps"]] == ["a.example.com", "a.example.com/_share"]
    owner, share = store["policies"]
    assert owner["decision"] == "allow" and owner["include"] == [{"email": {"email": "me@example.com"}}]
    assert share["decision"] == "bypass" and share["include"] == [{"everyone": {}}]
    assert store["apps"][0]["policies"] == [{"id": "artefacts owner", "precedence": 1}]
    calls.clear()
    art.provision_access("T", "acct", "a.example.com", "me@example.com")  # again: updates, makes nothing new
    assert not [c for c in calls if c[0] == "POST"] and len(store["apps"]) == 2


def test_api_token_is_taken_from_the_clipboard_and_kept(tmp_path, monkeypatch):
    monkeypatch.setenv("SDLC_ARTEFACTS_CONFIG", str(tmp_path / "u.yaml"))
    monkeypatch.delenv("SDLC_CF_API_TOKEN", raising=False)
    monkeypatch.setattr(art.sys, "platform", "darwin")
    clips = iter(["old text", "old text", "not a token!", "A" * 40])
    monkeypatch.setattr(art, "_clipboard", lambda: next(clips))
    monkeypatch.setattr(art.time, "sleep", lambda s: None)
    opened, copied = [], []
    monkeypatch.setattr(art.subprocess, "run", lambda args, **k: (opened if args[0] == "open" else copied).append(args))
    monkeypatch.setattr(art, "cf_api", lambda tok, m, p, b=None: {"status": "active" if tok == "A" * 40 else "x"})
    assert art.obtain_api_token("x", "acct") == "A" * 40
    assert "permissionGroupKeys" in opened[0][1] and "/acct/api-tokens" in opened[0][1]
    assert copied and art.load_key("x-cfapi") == "A" * 40  # kept, and the clipboard cleared
    assert art.obtain_api_token("x", "acct") == "A" * 40  # next time: the stored one, no page
    assert len(opened) == 1


def test_worker_command_says_what_it_would_deploy_and_needs_yes(tmp_path, monkeypatch):
    cfg = tmp_path / "artefacts.yaml"
    cfg.write_text("targets:\n  live:\n    backend: cloudflare-r2\n    bucket: arts\n    host: arts.example.com\n"
                   "    sso: {team: t.cloudflareaccess.com, aud: abc}\n  local:\n    backend: dir\n    path: /tmp/x\n"
                   "default: live\n")
    monkeypatch.setenv("SDLC_ARTEFACTS_CONFIG", str(cfg))
    calls = []
    monkeypatch.setattr(art, "deploy_index_worker", lambda *a: calls.append(a))
    out = art.worker()
    assert out["action"] == "would-deploy" and out["route"] == "arts.example.com/*" and out["access"] and not calls
    with pytest.raises(art.Fail, match="only a Cloudflare R2 target"):
        art.worker("local")
    monkeypatch.setattr(art, "wrangler_ok", lambda: (True, "ok"))
    assert art.worker(yes=True)["action"] == "deployed"
    assert calls == [("arts", "arts.example.com", "example.com", {"team": "t.cloudflareaccess.com", "aud": "abc"}, False)]  # no push (024)


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_viewer_and_worker_js_parse():
    """026: every script the site serves or runs parses (node --check)."""
    src = Path(__file__).parent.parent / "src" / "scripts"
    files = [src / "artefacts_viewer" / "app.js", src / "artefacts_viewer" / "sw.js", *sorted((src / "artefacts_worker").glob("*.js"))]
    for f in files:
        r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
        assert r.returncode == 0, f"{f.name}: {r.stderr}"


def test_a_notification_click_never_navigates_an_artefacts_frame():
    """031: on an artefact's own page the artefact is an <iframe> on the same origin, which clients.matchAll also
    returns; the click navigated that frame, so the whole viewer showed inside the page's preview."""
    sw = (art.VIEWER_SRC / "sw.js").read_text()
    click = sw[sw.index('"notificationclick"'):]
    assert 'c.frameType !== "nested"' in click and "tops.find" in click and "wins.find" not in click


def test_an_artefacts_page_has_preview_and_details_tabs_and_steps_through_its_view():
    """033: the page is a full-height preview with the details in a second tab, the title centred in the top bar,
    and ‹ › that step through the artefacts of the view it was opened from (kept for the tab in sessionStorage)."""
    js = (art.VIEWER_SRC / "app.js").read_text()
    page = js[js.index("function renderArtefact"):js.index("const VIEWER_INFO")]
    assert 'role: "tablist"' in page and '"ptab-preview"' in js and '"#details"' in page
    assert 'class: "pb-doc"' in page and 'class: "pb-right" }, stepper' in page and "tabSlot.append(...[tPreview, tDetails" in page
    assert "readTrail()" in page and "stepPage(t.href)" in page and "calmFrame(frame)" in page
    step = js[js.index("function stepPage"):js.index("function renderArtefact")]
    assert "history.replaceState" in step and "app.replaceChildren(renderArtefact(data))" in step  # in place: no reload, no flash
    assert '"sdlc-artefacts-preview"' in page and "f.dataset.theme ||" in js  # the preview's own theme and width
    assert '"sdlc-artefacts-docw"' in page and 'class: `docgrab ${side}`' in page  # the document width's grabbers
    assert 'grabber("l", frame)' in page and "cycleDocw" in page and "e.altKey" in page and "DOCW_PRESETS" in js

    node = js[js.index("async function renderNode"):js.index("function renderArtefact")]
    assert "saveTrail({" in node and "sessionStorage" in js
    css = (art.VIEWER_SRC / "app.css").read_text()
    assert "body.page.ptab-preview .pageshell { height: 100vh;" in css
    assert ".pagebar:hover .docgrab" in css
    assert 'topBar.classList.toggle("nodocw", !pv.doc)' in page and ".pagebar.nodocw .docgrab { display: none; }" in css  # 034


def test_what_narrows_the_views_shows_as_pills_in_the_search_box():
    """035: the page (when not the root), the chosen folder, All Starred and All Deleted show as pills in the search
    box, each with a × that clears it; a project's page says "Everything in <it>" and points to stars elsewhere."""
    js = (art.VIEWER_SRC / "app.js").read_text()
    assert "scopePills, search, optBtn" in js and "paintPills();" in js
    pills = js[js.index("function paintPills"):js.index("const search = el(")]
    for clear in ("toRoot", "pickDir([])", "setStarOnly(false)", "setDelOnly(false)"):
        assert clear in pills
    assert "`Everything in ${" in js and "starred elsewhere on the site" in js
    css = (art.VIEWER_SRC / "app.css").read_text()
    assert ".spill { --pc: #d97706;" in css


def test_the_carousel_opens_on_the_newest_in_its_context_and_keeps_its_place():
    """036: a new context (everything, a folder, a search, Starred, Deleted) opens on its newest artefact, not the
    first in folder order; the one shown is kept in the address (?at=), which only the carousel uses."""
    js = (art.VIEWER_SRC / "app.js").read_text()
    car = js[js.index("let carCtx = null"):js.index("document.addEventListener(\"keydown\", (e) => {\n      if (view !== \"carousel\"")]
    assert "newestIn(flat)" in car and 'URLQ.get("at")' in car and 'u.searchParams.set("at", flat[pos].bpath)' in car
    assert "inDir.join" in car and "starOnly" in car  # the context is what the views show
    assert 'v !== "carousel" && location.search.includes("at=")' in js


def test_the_artefact_pages_bar_never_shows_null_and_keeps_room_for_its_buttons():
    """037: an unpublished artefact has no preview buttons, and DOM append writes a null as "null"; the right-hand
    buttons (‹ n / N ›, slide show, Share) ran into the document column when wider than the 300px kept for them."""
    js = (art.VIEWER_SRC / "app.js").read_text()
    assert "expandIcon())].filter(Boolean));" in js
    assert 'topBar.style.setProperty("--side"' in js
    css = (art.VIEWER_SRC / "app.css").read_text()
    assert "calc(100% - 2 * var(--side, 300px))" in css and ".pagebar .steppos { white-space: nowrap;" in css


def test_hovering_the_page_count_shows_a_strip_of_the_views_artefacts():
    """038: the trail keeps each artefact's thumbnail fields; hovering (or focusing) ‹ n / N › shows them as a strip
    of tiny thumbnails under the bar, the current one marked, and a click jumps there in place."""
    js = (art.VIEWER_SRC / "app.js").read_text()
    assert "type: r.c.type, t: thumbFields(r.c) }" in js
    page = js[js.index("function renderArtefact"):js.index("const VIEWER_INFO")]
    assert 'class: "pstrip"' in page and "stepPage(t.href)" in page and 'count.addEventListener("pointerenter"' in page
    css = (art.VIEWER_SRC / "app.css").read_text()
    assert ".pstrip { position: fixed; top: 35px;" in css


def test_a_publish_stopped_halfway_can_run_again_and_finishes_what_it_left(env, monkeypatch):
    """042 (found publishing from Linux): a thumbnail failure no longer stops a publish; a rerun after a stop
    rewrites no locked version object it already wrote (same bytes are left alone) and finishes the folder pages,
    the log and the feed."""
    r, bucket = env
    art.new(r, "design", None, "md", "Design notes")
    commit(r.root, "add design")
    monkeypatch.setattr(art, "needs_thumbs", lambda have: True)
    monkeypatch.setattr(art, "make_thumbnails", lambda files, kind: (_ for _ in ()).throw(OSError(39, "Directory not empty")))
    res = art.publish(r, "design")  # the thumbnail fails: the publish goes on without it
    assert res["action"] == "published"
    c = res["commit"]
    # a publish stopped after its record (before 042 the record came first): the folder page and log never written
    proj_key = bucket / "acme/widget-app/_/index.json"
    proj = json.loads(proj_key.read_text())
    del proj["children"]["design"]
    proj_key.write_text(json.dumps(proj))
    r.log_path.write_text("")
    res = art.publish(fresh_repo(r), "design")
    assert res["action"] == "published" and res.get("repaired") and res["commit"] == c
    assert json.loads(proj_key.read_text())["children"]["design"]["current"] == c
    assert [e["action"] for e in fresh_repo(r).log()] == ["publish"]
    feed = json.loads((bucket / "acme/widget-app/_/feed.json").read_text())
    assert sum(1 for e in feed["events"] if e.get("action") == "published") == 2  # the first run's, and the repair's
    assert art.publish(fresh_repo(r), "design")["action"] == "unchanged"  # finished: nothing more to do


def fresh_repo(r):
    return art.Repo(r.root)


def test_a_versions_files_already_written_are_left_as_they_are():
    """042: the bucket's lock refuses a rewrite of a version object (409, 10069); one with the same bytes is fine."""
    class Locked:
        def __init__(self):
            self.objs = {"_v/a/c1/index.html": b"same"}

        def put(self, k, data, ctype):
            if k in self.objs:
                raise art.Fail("object is locked by the bucket policy (10069)")
            self.objs[k] = data

        def get(self, k):
            return self.objs.get(k)
    b = Locked()
    art.put_version(b, "_v/a/c1", {"index.html": b"same", "x.png": b"new"})
    assert b.objs["_v/a/c1/x.png"] == b"new"
    with pytest.raises(art.Fail, match="locked"):
        art.put_version(b, "_v/a/c1", {"index.html": b"different"})


def test_a_browser_that_hangs_is_killed_with_its_children(tmp_path):
    """042: on a timeout the whole process group goes, not only the launcher, so nothing keeps writing to the
    temporary profile."""
    import os
    import time
    pidfile = tmp_path / "child.pid"
    with pytest.raises(subprocess.TimeoutExpired):
        art.run_browser(["sh", "-c", f"sleep 60 & echo $! > {pidfile}; wait"], 1)
    child = int(pidfile.read_text())
    time.sleep(0.3)
    with pytest.raises(ProcessLookupError):
        os.kill(child, 0)


def test_a_loose_file_outside_any_repo_is_published_from_the_scratch_repo(env, tmp_path):
    """044: publish-file copies a file or folder that isn't in a repo into the pack's scratch repo, commits it and
    publishes it as <group>/loose/<id>; the same path again is a new version of the same artefact."""
    _r, bucket = env
    away = tmp_path / "Downloads"
    away.mkdir()
    page = away / "Usage Report.md"
    page.write_text("# Usage report\n\nOne.\n")
    res = art.publish_file(str(page), group="acme")
    assert res["action"] == "published" and res["address"] == "acme/loose/usage-report" and res["loose"]
    assert (bucket / "acme/loose/usage-report/index.html").read_text().count("One.") >= 1
    loose = art.loose_root()
    assert (loose / ".git").exists() and art.load_yaml(loose / "origins.yaml")["usage-report"] == str(page.resolve())
    assert subprocess.run(["git", "-C", str(loose), "status", "--porcelain"], capture_output=True, text=True).stdout == ""
    assert art.Repo(loose).config()["artefacts"]["usage-report"]["title"] == "Usage report"
    # the same path again: a new version of the same artefact; unchanged content: unchanged
    assert art.publish_file(str(page))["action"] == "unchanged"
    page.write_text("# Usage report\n\nTwo.\n")
    again = art.publish_file(str(page))
    assert again["action"] == "published" and again["address"] == "acme/loose/usage-report"
    meta = json.loads((bucket / "acme/loose/usage-report/_/index.json").read_text())
    assert len(meta["versions"]) == 2
    # another file of the same name elsewhere: its own id
    other = tmp_path / "elsewhere"
    other.mkdir()
    (other / "Usage Report.md").write_text("# Another\n")
    assert art.publish_file(str(other / "Usage Report.md"))["address"] == "acme/loose/usage-report-2"


def test_a_loose_folder_of_pages_and_a_loose_check(env, tmp_path):
    _r, bucket = env
    site = tmp_path / "mock"
    (site / "img").mkdir(parents=True)
    (site / "index.html").write_text('<!doctype html><title>Mock</title><img src="img/a.png">')
    (site / "img" / "a.png").write_bytes(b"PNG")
    (site / ".DS_Store").write_bytes(b"x")
    res = art.publish_file(str(site), group="acme", tags=["Mockup"], description="a  mock")
    assert res["address"] == "acme/loose/mock" and (bucket / "acme/loose/mock/img/a.png").exists()
    assert not (bucket / "acme/loose/mock/.DS_Store").exists()
    entry = art.Repo(art.loose_root()).config()["artefacts"]["mock"]
    assert entry["kind"] == "html" and entry["tags"] == ["mockup"] and entry["description"] == "a mock"
    (site / "broken.html").write_text('<link rel="stylesheet" href="/app/app.css">')
    out = art.check_loose(str(site), None, False)
    assert out["not_ok"] == 1 and any("/app/app.css" in e for e in out["artefacts"][0]["errors"])
    with pytest.raises(art.Fail, match="publish-file takes"):
        bad = tmp_path / "notes.txt"
        bad.write_text("x")
        art.publish_file(str(bad))
