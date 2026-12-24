"""Pages adopted where they live in feature folders: discovery, identity across archive moves and
renumbers, folder artefacts, symlinks, batch publishing and the URL map."""

import io
import json
import os

import pytest

from test_artefacts import art, commit, env, git  # noqa: F401  (env is a fixture)

PAGE = '<!doctype html><title>{title}</title><h1>ignored</h1>{body}'


def write(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


@pytest.fixture
def deck(env):  # noqa: F811 (the fixture)
    """A repo shaped like deck-factory's changes/: current, archived, an index, assets and symlinks."""
    r, bucket = env
    root = r.root
    f794 = "changes/794-i634-GROUP-DEMO-FIXES"
    write(root, f"{f794}/794.02-GROUP-ELEMENT/group-element.html",
          PAGE.format(title="Group element", body='<img src="shots/a.png"><link href="mock.css" rel="stylesheet">'
                      '<a href="../../../repo/app/x.html">app</a><a href="gone.html">gone</a><a href="https://e.com">e</a>'))
    write(root, f"{f794}/794.02-GROUP-ELEMENT/shots/a.png", "PNG")
    write(root, f"{f794}/794.02-GROUP-ELEMENT/mock.css", "body{background:url('bg.png')}")
    write(root, f"{f794}/794.02-GROUP-ELEMENT/bg.png", "BG")
    write(root, f"{f794}/794.01-NOTES.md", "# not a page")
    write(root, "changes/000-ARCHIVED/700-799/750-i531-WORKSPACE-REWORK/pages/index.html",
          PAGE.format(title="Rework pages", body='<a href="1-a.html">1</a>'))
    write(root, "changes/000-ARCHIVED/700-799/750-i531-WORKSPACE-REWORK/pages/1-a.html", PAGE.format(title="One", body=""))
    write(root, "changes/700-SHARING/700.90-SAMPLE.html", "<h1>Sample <b>session</b></h1>")
    write(root, "changes/000-INDEX/ARTEFACTS.html", PAGE.format(title="Index", body=""))
    write(root, "diagrams/flow.svg", "<svg/>")
    (root / f794 / "diagrams").symlink_to("../../diagrams")
    (root / f794 / "screenshots").symlink_to("/nonexistent/evidence")
    write(root, f"{f794}/sym.html",
          PAGE.format(title="Sym", body='<img src="diagrams/flow.svg"><a href="screenshots/s.png">shot</a>'))
    commit(root, "pages")
    return art.Repo(root), bucket


def fresh(r):
    return art.Repo(r.root)


def test_feature_of_reads_tokens_issues_and_skips_index_folders():
    f = art.feature_of("changes/000-ARCHIVED/700-799/750-i531-WORK/pages/index.html")
    assert (f["token"], f["issue"], f["inner"]) == ("750", 531, "pages/index.html")
    assert art.feature_of("changes/599g-i170-DOZER/x.html")["token"] == "599g"
    assert art.feature_of("changes/755-WS-MODEL/x.html")["issue"] is None
    assert art.feature_of("changes/000-INDEX/ARTEFACTS.html") is None
    assert art.feature_of("changes/000-ARCHIVED/000-099/000-INDEX/ARTEFACTS.html") is None
    assert art.feature_of("docs/x.html") is None


def test_page_title_rule():
    assert art.page_title(b"<title> A &amp; B </title><h1>no</h1>", "f") == "A & B"
    assert art.page_title(b"<h1>Big <b>one</b></h1>", "f") == "Big one"
    assert art.page_title(b"<p>none</p>", "f.html") == "f.html"


def test_adopt_registers_pages_where_they_live_and_is_idempotent(deck):
    r, _ = deck
    out = art.adopt(r, [], None, True, False)
    got = {a["id"]: a for a in out["added"]}
    assert set(got) == {"i634-02-group-element-group-element", "i634-sym",
                        "i531-pages", "700-90-sample"}
    assert got["i531-pages"]["unit"] == "folder" and got["i531-pages"]["title"] == "Rework pages"
    assert got["700-90-sample"]["title"] == "Sample session"
    cfg = r.config()["artefacts"]
    assert cfg["i531-pages"].pop("created")  # from git: when its files were first committed
    assert cfg["i531-pages"] == {"title": "Rework pages", "kind": "html", "unit": "folder", "feature": "750",
                                 "path": "pages", "issue": 531,
                                 "source": "changes/000-ARCHIVED/700-799/750-i531-WORKSPACE-REWORK/pages"}
    assert not any((r.root / "changes" / "794-i634-GROUP-DEMO-FIXES" / "artefacts").exists() for _ in [0])
    again = art.adopt(fresh(r), [], None, True, False)
    assert again["added"] == [] and again["known"] == 4


def test_adopt_from_an_index_file(deck):
    r, _ = deck
    # link text is relative to changes/, link target to the index: only the target counts
    write(r.root, "changes/000-INDEX/ARTEFACTS.md",
          "- [794-i634-GROUP-DEMO-FIXES/794.02-GROUP-ELEMENT/group-element.html]"
          "(../794-i634-GROUP-DEMO-FIXES/794.02-GROUP-ELEMENT/group-element.html)\n"
          "- [750-i531-WORKSPACE-REWORK/pages/1-a.html](../000-ARCHIVED/700-799/750-i531-WORKSPACE-REWORK/pages/1-a.html)\n"
          "- nope/missing.html\n")
    out = art.adopt(r, [], "changes/000-INDEX/ARTEFACTS.md", False, False)
    assert {a["id"] for a in out["added"]} == {"i634-02-group-element-group-element", "i531-pages"}
    assert out["not_found"] == ["nope/missing.html"]


def test_file_artefact_takes_its_assets_and_flags_the_rest(deck):
    r, _ = deck
    art.adopt(r, [], None, True, False)
    a = r.config()["artefacts"]["i634-02-group-element-group-element"]
    warn = []
    files, used = art.unit_files(r, "x", a, a["source"], warn)
    assert sorted(files) == ["bg.png", "index.html", "mock.css", "shots/a.png"]  # css url() followed too
    sc = art.check_files(files, "acme/widget-app/x", runtime=False)
    assert sc["errors"] == []
    assert any("../../../repo/app/x.html" in w and "leaves the artefact" in w for w in sc["warnings"])
    assert any("gone.html" in w and "doesn't have" in w for w in sc["warnings"])
    s = r.config()["artefacts"]["i634-sym"]
    warn = []
    files, used = art.unit_files(r, "x", s, s["source"], warn)
    assert files["diagrams/flow.svg"] == b"<svg/>" and "diagrams/flow.svg" in used  # a symlink inside the repo
    assert any("screenshots" in w and "outside this repo" in w for w in warn)


def test_dry_run_lists_sizes_and_writes_nothing(deck):
    r, bucket = deck
    art.adopt(r, [], None, True, False)
    out = art.publish_many(fresh(r), changed_only=False, dry_run=True)
    assert out["to_publish"]["artefacts"] == 4 and out["to_publish"]["files"] >= 8 and out["to_publish"]["bytes"] > 0
    assert all(row["action"] == "would-publish" for row in out["artefacts"])
    assert not bucket.exists() or not any(bucket.rglob("index.json"))


def test_archive_move_keeps_the_address_and_records_the_move(deck):
    r, bucket = deck
    art.adopt(r, [], None, True, False)
    commit(r.root, "adopt")
    first = art.publish_many(fresh(r), changed_only=False)
    assert first["failed"] == 0 and first["counts"] == {"published": 4}
    addr = "acme/widget-app/i634-02-group-element-group-element"
    meta = json.loads((bucket / addr / "_/index.json").read_text())
    assert meta["location"].startswith("changes/794-i634") and len(meta["versions"]) == 1

    git(r.root, "mv", "changes/794-i634-GROUP-DEMO-FIXES", "changes/000-ARCHIVED/700-799/794-i634-GROUP-DEMO-FIXES")
    commit(r.root, "archive 794")
    # an untracked stray copy where the feature used to be must not be picked up
    write(r.root, "changes/794-i634-GROUP-DEMO-FIXES/794.02-GROUP-ELEMENT/group-element.html", "<title>stray</title>")

    out = art.publish_many(fresh(r), changed_only=True)
    rows = {row["id"]: row for row in out["artefacts"]}
    assert rows["i634-02-group-element-group-element"]["action"] == "moved"
    # a relative symlink breaks when its folder moves: the page lost its image, so it isn't published
    assert rows["i634-sym"]["action"] == "failed" and "not self-contained" in rows["i634-sym"]["error"]
    meta = json.loads((bucket / addr / "_/index.json").read_text())
    assert len(meta["versions"]) == 1  # no new version for a move
    assert meta["location"] == "changes/000-ARCHIVED/700-799/794-i634-GROUP-DEMO-FIXES/794.02-GROUP-ELEMENT/group-element.html"
    assert meta["moves"][0]["from"].startswith("changes/794-i634")
    parent = json.loads((bucket / "acme/widget-app/_/index.json").read_text())
    assert parent["children"]["i634-02-group-element-group-element"]["location"] == meta["location"]
    cfg = fresh(r).config()["artefacts"]["i634-02-group-element-group-element"]
    assert cfg["source"] == meta["location"]
    log = [json.loads(x) for x in (r.root / "artefacts/publish-log.jsonl").read_text().splitlines()]
    assert [e["action"] for e in log].count("move") == 1
    # nothing changed since: --changed does nothing, and asks the bucket nothing
    again = art.publish_many(fresh(r), changed_only=True)
    assert again["counts"] == {"unchanged": 3, "failed": 1}


def test_renumber_without_an_issue_is_followed_through_git_renames(deck):
    r, bucket = deck
    art.adopt(r, [], None, True, False)
    commit(r.root, "adopt")
    art.publish(fresh(r), "700-90-sample")
    git(r.root, "mv", "changes/700-SHARING", "changes/900-SHARING")
    git(r.root, "mv", "changes/900-SHARING/700.90-SAMPLE.html", "changes/900-SHARING/900.90-SAMPLE.html")
    commit(r.root, "renumber 700 to 900")
    res = art.publish(fresh(r), "700-90-sample")
    assert res["action"] == "moved" and res["address"] == "acme/widget-app/700-90-sample"
    a = fresh(r).config()["artefacts"]["700-90-sample"]
    assert a["source"] == "changes/900-SHARING/900.90-SAMPLE.html" and a["path"] == "900.90-SAMPLE.html"
    meta = json.loads((bucket / "acme/widget-app/700-90-sample/_/index.json").read_text())
    assert meta["feature"] == "900"


def test_two_committed_copies_fail_loudly(deck):
    r, _ = deck
    art.adopt(r, [], None, True, False)
    a = r.config()["artefacts"]["i531-pages"]
    write(r.root, "changes/750-i531-WORKSPACE-REWORK/pages/index.html", "<title>copy</title>")
    commit(r.root, "a second committed copy")
    a["source"] = "changes/gone"  # forget where it was, so it has to be looked up
    with pytest.raises(art.Fail, match="more than one feature folder"):
        art.locate(fresh(r), "i531-pages", a)


def test_batch_carries_on_past_a_failure_and_exits_non_zero(deck):
    r, _ = deck
    art.adopt(r, [], None, True, False)
    commit(r.root, "adopt")
    write(r.root, "changes/700-SHARING/700.90-SAMPLE.html", "<h1>edited, not committed</h1>")
    out = art.publish_many(fresh(r), changed_only=True, include_new=True)
    assert out["failed"] == 1 and out["ok"] is False and out["counts"]["published"] == 3
    assert art.main(["-C", str(r.root), "--json", "publish", "--changed", "--include-new"]) == 1
    assert art.main(["-C", str(r.root), "--json", "publish", "--changed", "x"]) == 1


def test_urls_by_id_and_by_repo_path(deck):
    r, _ = deck
    art.adopt(r, [], None, True, False)
    commit(r.root, "adopt")
    art.publish(fresh(r), "i531-pages")
    out = art.urls(fresh(r))
    assert out["by_id"]["i531-pages"]["published"] is True
    assert out["by_id"]["700-90-sample"]["published"] is False
    page = "changes/000-ARCHIVED/700-799/750-i531-WORKSPACE-REWORK/pages/1-a.html"
    assert out["by_source"][page]["id"] == "i531-pages" and out["by_source"][page]["url"].endswith("i531-pages/1-a.html")


def test_plain_artefacts_get_a_location_too(env):  # noqa: F811
    r, bucket = env
    art.new(r, "notes", None, "md", "Notes")
    commit(r.root, "notes")
    art.publish(r, "notes")
    summary = json.loads((bucket / "acme/widget-app/_/index.json").read_text())["children"]["notes"]
    assert summary["location"] == "artefacts/notes"
    assert os.path.exists(bucket / "acme/widget-app/notes/index.html")


def test_a_page_linking_into_a_folder_artefact_links_to_it_instead_of_copying(deck):
    r, bucket = deck
    f = "changes/000-ARCHIVED/700-799/750-i531-WORKSPACE-REWORK"
    write(r.root, f"{f}/750.03-GUIDE.html", '<title>Guide</title><a href="pages/1-a.html#top">one</a>'
          '<a href="pages/">all</a><img src="pages/shot.png">')
    write(r.root, f"{f}/pages/shot.png", "PNG" * 1000)
    commit(r.root, "guide")
    art.adopt(fresh(r), [], None, True, False)
    commit(r.root, "adopt")
    res = art.publish(fresh(r), "i531-03-guide")
    assert any("published copies" in w and "pages" in w for w in res["warnings"])
    files = sorted(p.name for p in (bucket / "acme/widget-app/i531-03-guide").iterdir() if p.is_file())
    assert files == ["index.html"]  # nothing of pages/ copied
    page = (bucket / "acme/widget-app/i531-03-guide/index.html").read_text()
    assert 'href="../i531-pages/1-a.html#top"' in page and 'href="../i531-pages/"' in page
    assert 'src="../i531-pages/shot.png"' in page


def test_preview_builds_a_throwaway_copy_and_touches_nothing_real(deck):
    r, bucket = deck
    art.adopt(r, [], None, True, False)
    commit(r.root, "adopt")
    cfg_before = r.config_path.read_text()
    log_before = r.log_path.read_text() if r.log_path.exists() else None
    out = art.preview(fresh(r), None, None, 8123, serve_it=False)
    assert out["failed"] == 0 and {a["action"] for a in out["artefacts"]} == {"previewed"}
    assert out["preview"].startswith("http://localhost:8123/") and out["preview"].endswith("/_/")
    folder = art.Path(out["folder"])
    assert (folder / "_viewer" / "app.js").exists()
    assert any(p.name == "index.json" for p in folder.rglob("index.json"))
    # nothing real changed: the bucket, the registry, the log
    assert not bucket.exists() or not any(bucket.rglob("index.json"))
    assert r.config_path.read_text() == cfg_before
    assert (r.log_path.read_text() if r.log_path.exists() else None) == log_before
    assert art.PREVIEW is None and art.target_for(r.config(), None)[0] != "preview"



def test_a_dev_preview_keeps_its_folder_and_links_the_viewer_to_its_source(deck, tmp_path):
    r, _bucket = deck
    art.adopt(r, [], None, True, False)
    commit(r.root, "adopt")
    into = tmp_path / "dev" / "preview"
    out = art.preview(fresh(r), None, None, 8124, serve_it=False, into=str(into), dev=True)
    assert out["failed"] == 0 and art.Path(out["folder"]) == into.resolve()
    js = into / "_viewer" / "app.js"
    assert js.is_symlink() and js.resolve() == (art.VIEWER_SRC / "app.js").resolve()
    # run again: the preview's own folder is emptied and rebuilt
    (into / "stale.txt").write_text("old")
    art.preview(fresh(r), None, None, 8124, serve_it=False, into=str(into), dev=True)
    assert not (into / "stale.txt").exists() and js.is_symlink()


def test_a_preview_never_empties_a_folder_it_did_not_make(deck, tmp_path):
    r, _bucket = deck
    mine = tmp_path / "mine"
    mine.mkdir()
    (mine / "keep.txt").write_text("precious")
    with pytest.raises(art.Fail):
        art.preview(fresh(r), None, None, 8125, serve_it=False, into=str(mine))
    assert (mine / "keep.txt").read_text() == "precious"

# ----------------------------------------------------------------- self-contained pages

SELF = "acme/widget-app/me"


def test_check_flags_what_leaves_the_artefact():
    page = (b'<!doctype html><link rel="stylesheet" href="/repo/app/app.css">'
            b'<img src="../../repo/app/logo.png"><img src="shots/a.png"><img src="shots/none.png">'
            b'<script src="https://cdn.jsdelivr.net/npm/lucide@0.460.0/dist/umd/lucide.min.js"></script>'
            b'<script src="https://unpkg.com/htmx.org"></script>'
            b'<a href="https://example.com">fine</a><a href="../other/">another artefact</a>'
            b'<img src="../other/pic.png"><script>fetch("/repo/icons/" + n + ".svg")</script>')
    files = {"index.html": page, "shots/a.png": b"PNG"}
    sc = art.check_files(files, SELF, {"acme/widget-app/other": "other"}, runtime=False)
    errs, warns = "\n".join(sc["errors"]), "\n".join(sc["warnings"])
    assert "/repo/app/app.css — outside the artefact" in errs and "../../repo/app/logo.png — outside" in errs
    assert "shots/none.png — missing from the artefact" in errs
    assert "unpkg.com/htmx.org — an outside URL with no exact version" in errs
    assert "lucide@0.460.0" in warns and "pinned" in warns and "lucide" not in errs
    assert "example.com" not in errs + warns and "../other/ —" not in errs + warns
    assert "../other/pic.png — loads from artefact other's published copy" in warns
    assert "/repo/icons/ — a script mentions a path outside" in warns  # static: only a warning
    assert len(sc["errors"]) == 4


chrome = pytest.mark.skipif(not art.browser_works(), reason="no browser that loads a page here (042)")


@chrome
def test_page_load_check_catches_what_scripts_fetch(monkeypatch):
    monkeypatch.delenv("SDLC_ARTEFACTS_RUNTIME", raising=False)
    files = {"index.html": b'<!doctype html><script src="m.js"></script>',
             "m.js": b'const base = ["", "repo", "icons", ""].join("/"); fetch(base + "x.svg");'
                     b'fetch("data/ok.json"); fetch("https://cdn.example.com/lib.js");'}
    files["data/ok.json"] = b"{}"
    sc = art.check_files(files, SELF)
    assert sc["runtime"] is True
    errs = "\n".join(sc["errors"])
    assert "/repo/icons/x.svg — fetched when the page loads, from outside the artefact" in errs
    assert "https://cdn.example.com/lib.js" in errs and "ok.json" not in errs


def test_publish_refuses_a_page_that_is_not_self_contained(env):  # noqa: F811
    r, bucket = env
    write(r.root, "changes/801-i9-X/page.html", '<title>P</title><link rel="stylesheet" href="/repo/app.css">')
    commit(r.root, "page")
    art.adopt(fresh(r), [], None, True, False)
    commit(r.root, "adopt")
    dry = art.publish_many(fresh(r), changed_only=False, dry_run=True)
    assert dry["artefacts"][0]["action"] == "blocked" and "blocked" in dry and dry["to_publish"]["artefacts"] == 0
    with pytest.raises(art.Fail, match="not self-contained"):
        art.publish(fresh(r), "i9-page")
    assert not bucket.exists() or not any(bucket.rglob("index.json"))
    assert art.check(fresh(r), None)["not_ok"] == 1


def _git_at(repo, when, *args):
    import subprocess
    e = {**os.environ, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when, "GIT_AUTHOR_NAME": "t",
         "GIT_AUTHOR_EMAIL": "t@e", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@e"}
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True, env=e).stdout.strip()


@pytest.fixture
def app_pages(env):  # noqa: F811
    """deck-factory's case: pages that load the app's stylesheet and icons from a nested, gitignored repo."""
    r, bucket = env
    root = r.root
    app = root / "repo" / "app" / "dozable"
    web = "Sources/DozableWeb/WebSource"
    write(app, f"{web}/app.css", "body{font:url('fonts/f.woff2')} /* v1 */")
    write(app, f"{web}/fonts/f.woff2", "FONT")
    write(app, f"{web}/vendor/lucide-static/plus.svg", "<svg>plus</svg>")
    write(app, f"{web}/vendor/lucide-static/x.svg", "<svg>x</svg>")
    _git_at(app, "2026-11-01T10:00:00Z", "init", "-q")
    _git_at(app, "2026-11-01T10:00:00Z", "add", "-A")
    _git_at(app, "2026-11-01T10:00:00Z", "commit", "-qm", "app v1")
    old = _git_at(app, "2026-11-01T10:00:00Z", "rev-parse", "HEAD")
    write(root, ".gitignore", "repo/\n")
    f = "changes/638-i267-ACCOUNTS"
    write(root, f"{f}/accounts-mockup.html", f'<title>Accounts</title><link rel="stylesheet" href="/repo/app/dozable/{web}/app.css">'
          '<script src="mock.js"></script>')
    write(root, f"{f}/review-mockup.html", f'<title>Review</title><link rel="stylesheet" href="../../repo/app/dozable/{web}/app.css">')
    write(root, f"{f}/mock.js", f"const ICONS = '/repo/app/dozable/{web}/vendor/lucide-static/';\n"
          "for (const n of ['plus', 'x']) fetch(ICONS + n + '.svg');\n")
    write(root, "changes/617-i200-OLD/accounts-redesign.html",
          '<title>Old</title><link rel="stylesheet" href="../../repo/app/dozer-sandbox/Sources/DozerWeb/WebSource/app.css">')
    _git_at(root, "2026-11-02T10:00:00Z", "add", "-A")
    _git_at(root, "2026-11-02T10:00:00Z", "commit", "-qm", "pages")
    write(app, f"{web}/app.css", "body{color:red} /* v2, later */")
    _git_at(app, "2026-11-20T10:00:00Z", "commit", "-qam", "app v2")
    return r, old


def test_vendor_snapshots_the_app_files_at_the_pages_commit_and_rewrites(app_pages):
    r, old = app_pages
    root = r.root
    f = "changes/638-i267-ACCOUNTS"
    dry = art.vendor(r, f, dry_run=True, runtime=False)
    assert dry["dry_run"] and not (root / f / "_deps").exists()
    out = art.vendor(r, f, runtime=False)
    label = f"dozable@{old[:7]}"
    assert out["snapshots"] == {label: {"repo": "repo/app/dozable", "commit": old}}  # as it was when the pages were made
    deps = root / f / "_deps" / label / "Sources/DozableWeb/WebSource"
    assert "v1" in (deps / "app.css").read_text() and (deps / "fonts/f.woff2").exists()  # the css's own font came too
    assert (deps / "vendor/lucide-static/x.svg").exists() and (deps / "vendor/lucide-static/plus.svg").exists()
    page = (root / f / "accounts-mockup.html").read_text()
    assert f'href="_deps/{label}/Sources/DozableWeb/WebSource/app.css"' in page and "/repo/" not in page
    assert f'href="_deps/{label}/Sources/DozableWeb/WebSource/app.css"' in (root / f / "review-mockup.html").read_text()
    assert f"'./_deps/{label}/Sources/DozableWeb/WebSource/vendor/lucide-static/'" in (root / f / "mock.js").read_text()
    assert json.loads((root / f / "_deps/snapshot.json").read_text())[label]["commit"] == old
    # committed, adopted: self-contained
    commit(root, "vendor")
    art.adopt(fresh(r), [f"{f}/accounts-mockup.html", f"{f}/review-mockup.html"], None, False, False)
    commit(root, "adopt")
    for aid in ("i267-accounts-mockup", "i267-review-mockup"):
        res = art.check(fresh(r), aid, runtime=False)
        assert res["not_ok"] == 0, res
    # a file artefact takes the icon folder its script names, not just what the markup links
    a = fresh(r).config()["artefacts"]["i267-accounts-mockup"]
    files, _ = art.unit_files(fresh(r), "x", a, a["source"], [])
    assert any(n.endswith("lucide-static/x.svg") for n in files) and "mock.js" in files


def test_vendor_follows_a_renamed_path_with_map_and_fails_loudly_without(app_pages):
    r, old = app_pages
    page = "changes/617-i200-OLD/accounts-redesign.html"
    with pytest.raises(art.Fail, match="dozer-sandbox.*not in"):
        art.vendor(r, page, runtime=False)
    out = art.vendor(r, page, maps=["repo/app/dozer-sandbox/Sources/DozerWeb=repo/app/dozable/Sources/DozableWeb"],
                     runtime=False)
    assert list(out["snapshots"]) == [f"dozable@{old[:7]}"]
    assert "_deps/dozable@" in (r.root / page).read_text()


@chrome
def test_vendor_then_check_with_the_page_loaded(app_pages, monkeypatch):
    monkeypatch.delenv("SDLC_ARTEFACTS_RUNTIME", raising=False)
    r, _old = app_pages
    f = "changes/638-i267-ACCOUNTS"
    art.adopt(r, [f"{f}/accounts-mockup.html"], None, False, False)
    commit(r.root, "adopt")
    before = art.check(fresh(r), "i267-accounts-mockup")
    row = before["artefacts"][0]
    assert before["not_ok"] == 1 and row["page_load_checked"]
    assert any("fetched when the page loads" in e and "lucide-static/plus.svg" in e for e in row["errors"])
    out = art.vendor(fresh(r), f"{f}/accounts-mockup.html")
    assert out["page_load_checked"] and "problems" not in out
    commit(r.root, "vendor")
    after = art.check(fresh(r), "i267-accounts-mockup")
    assert after["not_ok"] == 0, after


def test_namespaces_hints_and_script_urls_are_not_loads():
    page = (b'<!doctype html><link rel="preconnect" href="https://fonts.gstatic.com">'
            b'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"></svg>'
            b'<script>const NS = "http://www.w3.org/2000/svg"; document.createElementNS(NS, "svg");'
            b'const docs = "https://example.com/help";</script>')
    sc = art.check_files({"index.html": page}, SELF, runtime=False)
    assert sc == {"errors": [], "warnings": [], "runtime": False}


def test_vendor_copies_in_unpinnable_web_fonts(env, monkeypatch):  # noqa: F811
    r, _ = env
    f = "changes/659-i300-FONTS"
    css_url = "https://fonts.googleapis.com/css2?family=Inter:wght@400;600&display=swap"
    write(r.root, f"{f}/fonts.html", '<title>F</title><link rel="preconnect" href="https://fonts.gstatic.com">'
          f'<link href="{css_url.replace("&", "&amp;")}" rel="stylesheet">')
    commit(r.root, "page")
    got = []

    def fake(url):
        got.append(url)
        if "googleapis" in url:
            return b"@font-face{font-family:Inter;src:url(https://fonts.gstatic.com/s/inter/v13/a.woff2) format('woff2')}", "text/css"
        return b"WOFF2", "font/woff2"
    monkeypatch.setattr(art, "fetch_url", fake)
    dry = art.vendor(r, f"{f}/fonts.html", dry_run=True, runtime=False)
    assert dry["web"] == [css_url] and got == []  # a dry run fetches nothing
    out = art.vendor(r, f"{f}/fonts.html", runtime=False)
    assert got == [css_url, "https://fonts.gstatic.com/s/inter/v13/a.woff2"] and out["files"] == 2
    page = (r.root / f / "fonts.html").read_text()
    css_name = out["web"][css_url]
    assert f'href="_deps/{css_name}"' in page and "https://fonts.googleapis" not in page
    css = (r.root / f / "_deps" / css_name).read_text()
    assert "url(../fonts.gstatic.com/s/inter/v13/a.woff2)" in css
    assert (r.root / f / "_deps/web/fonts.gstatic.com/s/inter/v13/a.woff2").read_bytes() == b"WOFF2"
    rec = json.loads((r.root / f / "_deps/snapshot.json").read_text())["web"][css_url]
    assert rec["file"] == css_name and len(rec["sha256"]) == 64 and rec["fetched"]
    commit(r.root, "vendor")
    art.adopt(fresh(r), [f"{f}/fonts.html"], None, False, False)
    commit(r.root, "adopt")
    assert art.check(fresh(r), None, runtime=False)["not_ok"] == 0


def test_file_artefact_takes_files_its_script_names_by_a_bare_path(env):  # noqa: F811
    r, _ = env
    f = "changes/617-i200-OLD"
    write(r.root, f"{f}/redesign.html", "<title>R</title><script>for (const n of [1, 2]) "
          "document.body.append(Object.assign(new Image(), {src: 'redesign-before/' + n + '.png'}))</script>")
    write(r.root, f"{f}/redesign-before/1.png", "P1")
    write(r.root, f"{f}/redesign-before/2.png", "P2")
    write(r.root, f"{f}/other.png", "not this")
    commit(r.root, "page")
    art.adopt(r, [f"{f}/redesign.html"], None, False, False)
    a = r.config()["artefacts"]["i200-redesign"]
    files, _ = art.unit_files(r, "x", a, a["source"], [])
    assert sorted(files) == ["index.html", "redesign-before/1.png", "redesign-before/2.png"]


@chrome
def test_file_artefact_takes_files_its_page_fetches_when_loaded(env, monkeypatch):  # noqa: F811
    monkeypatch.delenv("SDLC_ARTEFACTS_RUNTIME", raising=False)
    r, _ = env
    f = "changes/617-i200-OLD"
    write(r.root, f"{f}/redesign.html", "<title>R</title><script>const d = ['redesign', 'before'].join('-');"
          "for (const n of [1, 2]) document.body.append(Object.assign(new Image(), {src: d + '/' + n + '.png'}))</script>")
    write(r.root, f"{f}/redesign-before/1.png", "P1")
    write(r.root, f"{f}/redesign-before/2.png", "P2")
    commit(r.root, "page")
    art.adopt(r, [f"{f}/redesign.html"], None, False, False)
    commit(r.root, "adopt")
    res = art.check(fresh(r), "i200-redesign")
    assert res["not_ok"] == 0 and res["artefacts"][0]["page_load_checked"], res


def test_vendor_copies_the_named_folders_not_the_repo_a_script_starts_from(app_pages):
    """633's case: ROOT names the app repo; VENDOR and REG are ROOT plus a folder; only those are copied.
    The page was made at changes/633-*/ and archived later: its ../../ paths still find the app."""
    r, old = app_pages
    root = r.root
    app = root / "repo/app/dozable"
    write(app, "Sources/DozableKit/Recipes/icons/r.svg", "<svg>r</svg>")
    write(app, "Sources/DozableKit/Model.swift", "struct M {}")
    write(app, "Package.swift", "// swift")
    write(app, ".github/workflows/ci.yml", "on: push")
    _git_at(app, "2026-11-01T11:00:00Z", "add", "-A")
    _git_at(app, "2026-11-01T11:00:00Z", "commit", "-qm", "more")
    pin = _git_at(app, "2026-11-01T11:00:00Z", "rev-parse", "HEAD")
    f = "changes/633-i250-NAV"
    write(root, f"{f}/index.html", '<title>Nav</title><script src="mock.js"></script>')
    write(root, f"{f}/mock.js", "const ROOT = '../../repo/app/dozable/';\n"
          "const VENDOR = ROOT + 'Sources/DozableWeb/WebSource/vendor/lucide-static/';\n"
          "const REG = ROOT + 'Sources/DozableKit/Recipes/icons/';\n")
    _git_at(root, "2026-11-01T12:00:00Z", "add", "-A")
    _git_at(root, "2026-11-01T12:00:00Z", "commit", "-qm", "633")
    (root / "changes/000-ARCHIVED/600-699").mkdir(parents=True)
    _git_at(root, "2026-11-03T12:00:00Z", "mv", f, "changes/000-ARCHIVED/600-699/633-i250-NAV")
    _git_at(root, "2026-11-03T12:00:00Z", "commit", "-qm", "archive 633")
    g = "changes/000-ARCHIVED/600-699/633-i250-NAV"
    out = art.vendor(r, g, runtime=False)
    label = f"dozable@{pin[:7]}"
    copied = sorted(p.relative_to(root / g / "_deps" / label).as_posix()
                    for p in (root / g / "_deps" / label).rglob("*") if p.is_file())
    assert copied == ["Sources/DozableKit/Recipes/icons/r.svg",
                      "Sources/DozableWeb/WebSource/vendor/lucide-static/plus.svg",
                      "Sources/DozableWeb/WebSource/vendor/lucide-static/x.svg"], copied
    assert f"const ROOT = './_deps/{label}/';" in (root / g / "mock.js").read_text()
    assert out["files"] == 3


def test_vendor_refuses_a_whole_repo_and_ignores_strings_in_bundles(app_pages):
    r, _old = app_pages
    root = r.root
    f = "changes/640-i260-X"
    write(root, f"{f}/index.html", '<title>X</title><script src="mock.js"></script><script src="vendor/engine.js"></script>')
    write(root, f"{f}/mock.js", "const ROOT = '../../repo/app/dozable/'; fetch(ROOT + name);\n")
    write(root, f"{f}/vendor/engine.js", "const e = {k: '../animate/', m: '/anyOf/', n: '../../label/at/'};\n")
    write(root, f"{f}/other.js", "")
    commit(root, "640")
    with pytest.raises(art.Fail, match="whole repo"):
        art.vendor(r, f, runtime=False)
    write(root, f"{f}/mock.js", "const x = '/nothing/here/';\n")
    commit(root, "640b")
    out = art.vendor(r, f, runtime=False)
    assert out["files"] == 0 and "problems" not in out
    assert "animate" not in json.dumps(out)  # a bundle's strings aren't read at all
    assert any("nothing/here/" in w for w in out["warnings"])  # ours, but exists nowhere: a warning


def test_vendor_takes_several_pages(app_pages):
    r, _old = app_pages
    f = "changes/638-i267-ACCOUNTS"
    out = art.vendor(r, [f"{f}/accounts-mockup.html", "changes/617-i200-OLD/accounts-redesign.html"], runtime=False)
    assert out["failed"] == 1 and out["pages"][0]["files"] > 0 and "dozer-sandbox" in out["pages"][1]["error"]


# ----------------------------------------------------------------- tags

def test_tags_are_kept_shown_filtered_and_change_no_version(deck):
    r, bucket = deck
    art.adopt(r, [], None, True, False, tags=["Deck", "#ux"])
    commit(r.root, "adopt")
    cfg = r.config()["artefacts"]
    assert all(a["tags"] == ["deck", "ux"] for a in cfg.values())
    art.tag(fresh(r), "i531-pages", ["wizard", "ux"])
    assert fresh(r).config()["artefacts"]["i531-pages"]["tags"] == ["deck", "ux", "wizard"]
    with pytest.raises(art.Fail, match="tag 'Bad Tag'"):
        art.tag(fresh(r), "i531-pages", ["Bad Tag"])
    assert art.tag_list(fresh(r))["tags"]["wizard"] == ["i531-pages"]
    assert [row["id"] for row in art.status(fresh(r), ["wizard"])] == ["i531-pages"]
    assert list(art.urls(fresh(r), None, ["wizard"])["by_id"]) == ["i531-pages"]
    commit(r.root, "tags")
    first = art.publish_many(fresh(r), changed_only=True, include_new=True)
    assert first["failed"] == 0
    addr = "acme/widget-app/i531-pages"
    meta = json.loads((bucket / addr / "_/index.json").read_text())
    parent = json.loads((bucket / "acme/widget-app/_/index.json").read_text())
    assert meta["tags"] == ["deck", "ux", "wizard"] and parent["children"]["i531-pages"]["tags"] == meta["tags"]
    # a tag change: --changed notices it, updates the record and the folder page, writes no version
    art.tag(fresh(r), "i531-pages", ["wizard"], remove=True)
    commit(r.root, "untag")
    dry = art.publish_many(fresh(r), changed_only=True, dry_run=True)
    assert {x["id"]: x["action"] for x in dry["artefacts"]}["i531-pages"] == "would-retag"
    out = art.publish_many(fresh(r), changed_only=True)
    assert out["counts"] == {"retagged": 1, "unchanged": 3}
    meta = json.loads((bucket / addr / "_/index.json").read_text())
    assert meta["tags"] == ["deck", "ux"] and len(meta["versions"]) == 1
    parent = json.loads((bucket / "acme/widget-app/_/index.json").read_text())
    assert parent["children"]["i531-pages"]["tags"] == ["deck", "ux"]
    assert art.publish_many(fresh(r), changed_only=True)["counts"] == {"unchanged": 4}
    # --tag picks artefacts for a batch
    only = art.publish_many(fresh(r), changed_only=False, dry_run=True, tag_filter=["nope"])
    assert only["artefacts"] == []


# ----------------------------------------------------------------- npm packages

ENGINE = "@johnoscott/isometric-engine"
PKG_FILES = {"package.json": json.dumps({"name": ENGINE, "version": "0.25.0",
                                         "exports": {".": {"import": "./dist/index.js", "require": "./dist/index.cjs"}}}),
             "dist/index.js": "import { u } from './util.js';\nexport * from './shapes/box.js';\nexport const d = u;\n",
             "dist/util.js": "export const u = 1;\n",
             "dist/shapes/box.js": "export const box = 2;\n",
             "dist/index.cjs": "module.exports = {};\n",
             "src/index.ts": "export {}\n"}


def _harness(r):
    f = "changes/794-i634-GROUP-DEMO-FIXES/794.02-GROUP-ELEMENT"
    write(r.root, f"{f}/group-element.html", "<title>Group</title><script type=\"module\">\n"
          "import { d } from './isometric-diagram.js';\ndocument.title = d;\n</script>")
    commit(r.root, "harness")
    return f


def test_vendor_copies_an_npm_module_from_node_modules(env):  # noqa: F811
    r, _ = env
    f = _harness(r)
    for name, text in PKG_FILES.items():
        write(r.root, f"Scripts/diagram-pkg/node_modules/{ENGINE}/{name}", text)
    spec = f"./isometric-diagram.js={ENGINE}@0.25.0"
    dry = art.vendor(r, f"{f}/group-element.html", npm=[spec], dry_run=True, runtime=False)
    assert "node_modules" in dry["npm"][f"{ENGINE}@0.25.0"]["from"] and not (r.root / f / "_deps").exists()
    out = art.vendor(r, f"{f}/group-element.html", npm=[spec], runtime=False)
    rec = out["npm"][f"{ENGINE}@0.25.0"]
    assert rec["entry"] == "dist/index.js" and rec["files"] == ["dist/index.js", "dist/shapes/box.js", "dist/util.js"]
    page = (r.root / f / "group-element.html").read_text()
    assert f"from './_deps/npm/{ENGINE}@0.25.0/dist/index.js'" in page and "isometric-diagram.js" not in page
    assert json.loads((r.root / f / "_deps/snapshot.json").read_text())["npm"][f"{ENGINE}@0.25.0"]["sha256"]
    commit(r.root, "vendor")
    art.adopt(fresh(r), [f"{f}/group-element.html"], None, False, False)
    commit(r.root, "adopt")
    a = fresh(r).config()["artefacts"]["i634-02-group-element-group-element"]
    files, _ = art.unit_files(fresh(r), "x", a, a["source"], [])
    assert {n for n in files if "/npm/" in n} == {f"_deps/npm/{ENGINE}@0.25.0/dist/{x}" for x in
                                                  ("index.js", "util.js", "shapes/box.js")}  # imports, from their own folder
    assert art.check(fresh(r), None, runtime=False)["not_ok"] == 0


def test_vendor_takes_an_npm_module_from_the_registry_checking_integrity(env, monkeypatch):  # noqa: F811
    import base64
    import hashlib
    import io
    import tarfile
    r, _ = env
    f = _harness(r)
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, text in PKG_FILES.items():
            data = text.encode()
            info = tarfile.TarInfo(f"package/{name}")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    blob = buf.getvalue()
    good = "sha512-" + base64.b64encode(hashlib.sha512(blob).digest()).decode()
    integrity = {"v": good}
    tarball = "https://registry.npmjs.org/@johnoscott/isometric-engine/-/isometric-engine-0.25.0.tgz"

    def fake(url):
        if url == tarball:
            return blob, "application/octet-stream"
        assert url == "https://registry.npmjs.org/@johnoscott%2Fisometric-engine/0.25.0", url
        return json.dumps({"dist": {"tarball": tarball, "integrity": integrity["v"]}}).encode(), "application/json"
    monkeypatch.setattr(art, "fetch_url", fake)
    spec = f"./isometric-diagram.js={ENGINE}@0.25.0/dist/index.js"
    integrity["v"] = "sha512-AAAA"
    with pytest.raises(art.Fail, match="integrity"):
        art.vendor(r, f"{f}/group-element.html", npm=[spec], runtime=False)
    integrity["v"] = good
    out = art.vendor(r, f"{f}/group-element.html", npm=[spec], runtime=False)
    assert "sha512 checked" in out["npm"][f"{ENGINE}@0.25.0"]["from"] and out["files"] == 3


def test_vendor_npm_refuses_loose_versions_and_other_packages(env):  # noqa: F811
    r, _ = env
    f = _harness(r)
    with pytest.raises(art.Fail, match="X.Y.Z"):
        art.vendor(r, f"{f}/group-element.html", npm=[f"./isometric-diagram.js={ENGINE}@^0.25"], runtime=False)
    files = {**PKG_FILES, "dist/util.js": "import three from 'three';\nexport const u = three;\n"}
    for name, text in files.items():
        write(r.root, f"Scripts/diagram-pkg/node_modules/{ENGINE}/{name}", text)
    with pytest.raises(art.Fail, match="imports 'three', another package"):
        art.vendor(r, f"{f}/group-element.html", npm=[f"./isometric-diagram.js={ENGINE}@0.25.0"], runtime=False)
    with pytest.raises(art.Fail, match="names 'nope.js'"):
        art.vendor(r, f"{f}/group-element.html", npm=[f"nope.js={ENGINE}@0.25.0"], runtime=False)


def test_a_named_folder_is_one_artefact_with_its_rounds(env):  # noqa: F811
    """810's visual studies: changes/NNN-*/artefacts/NN-NAME/, rounds in subfolders, no index of its own."""
    r, bucket = env
    f = "changes/810-i666-VISUAL-STUDIES/artefacts"
    write(r.root, f"{f}/01-stations/index.html", "<title>Stations</title>")
    for v in ("v1", "v2", "v10", "v8"):
        write(r.root, f"{f}/06-unify/{v}/index.html", f"<title>Unify {v}</title>")
    write(r.root, f"{f}/06-unify/v8/live.html", "<title>Unify v8 live</title>")
    write(r.root, f"{f}/06-unify/design/index.md", "# Design notes\n\nWhy.\n")
    commit(r.root, "810")
    dry = art.adopt(r, [f"{f}/06-unify", f"{f}/01-stations"], None, False, True)
    assert sorted(a["id"] for a in dry["added"]) == ["i666-01-stations", "i666-06-unify"] and dry["not_found"] == []
    out = art.adopt(r, [f"{f}/06-unify", f"{f}/01-stations"], None, False, False, tags=["study"])
    unify = next(a for a in out["added"] if a["id"] == "i666-06-unify")
    assert unify["unit"] == "folder" and unify["source"] == f"{f}/06-unify"
    # --all-features afterwards doesn't add the rounds as artefacts of their own
    assert art.adopt(fresh(r), [], None, True, False)["added"] == []
    commit(r.root, "adopt")
    a = fresh(r).config()["artefacts"]["i666-06-unify"]
    files, _ = art.unit_files(fresh(r), "i666-06-unify", a, a["source"], [])
    assert "design/index.html" in files and b"Design notes" in files["design/index.html"]
    index = files["index.html"].decode()
    order = [index.index(f'href="{v}/index.html"') for v in ("v1", "v2", "v8", "v10")]
    assert order == sorted(order) and "Unify v8 live" in index and "<h2>design</h2>" in index
    res = art.publish(fresh(r), "i666-06-unify")
    assert res["action"] == "published"
    assert (bucket / "acme/widget-app/i666-06-unify/v10/index.html").exists()


def test_inline_script_code_is_not_read_as_markup():
    page = (b'<!doctype html><script src="app.js"></script><script>'
            b'const src = "model" in drawing ? drawing : motion(drawing); let q=new Image;q.src=C,await q.decode();'
            b'if (a<b && c>d) { x.href = k; }</script><img src="shots/a.png">')
    files = {"index.html": page, "app.js": b"", "shots/a.png": b"P"}
    assert art.check_files(files, SELF, runtime=False) == {"errors": [], "warnings": [], "runtime": False}
    assert art.page_refs(page) == ["app.js", "shots/a.png"]


def test_npm_uses_the_export_named_like_the_reference(env):  # noqa: F811
    r, _ = env
    f = _harness(r)
    files = {**PKG_FILES, "package.json": json.dumps({"name": ENGINE, "version": "0.25.0",
             "exports": {"./isometric-diagram.js": {"import": "./dist/iso.js"}}}),
             "dist/iso.js": "export const d = 1;\n"}
    for name, text in files.items():
        write(r.root, f"Scripts/diagram-pkg/node_modules/{ENGINE}/{name}", text)
    out = art.vendor(r, f"{f}/group-element.html", npm=[f"./isometric-diagram.js={ENGINE}@0.25.0"], runtime=False)
    assert out["npm"][f"{ENGINE}@0.25.0"]["entry"] == "dist/iso.js"


def test_style_tags_inside_script_strings_are_code_too():
    """06-unify v10–v13: a minified script whose strings hold `<style>…url(…)` (and the CSS after it)."""
    js = ('let q=new Image;q.src=C,await q.decode();const s="<style>.a{background:url("+k+")}</style>";'
          'const t=`<style>@import "${E}";.b{mask:url(x)}</style>`;'
          'URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(D)]));')
    page = (f'<!doctype html><style>body{{margin:0}}</style><script>{js}</script>'
            '<link rel="stylesheet" href="ok.css">').encode()
    files = {"index.html": page, "ok.css": b""}
    assert art.check_files(files, SELF, runtime=False) == {"errors": [], "warnings": [], "runtime": False}
    assert art.page_refs(page) == ["ok.css"]


def test_records_carry_when_each_version_was_made(deck):
    """The viewer's timeline places artefacts by `made`, the date of the commit their current version is from."""
    r, bucket = deck
    art.adopt(r, [], None, True, False)
    commit(r.root, "adopt")
    art.publish_many(fresh(r), changed_only=True, include_new=True)
    addr = "acme/widget-app/i531-pages"
    meta = json.loads((bucket / addr / "_/index.json").read_text())
    want = git(r.root, "show", "-s", "--format=%aI", meta["current"])
    assert meta["made"] == want and meta["versions"][0]["made"] == want
    parent = json.loads((bucket / "acme/widget-app/_/index.json").read_text())
    assert parent["children"]["i531-pages"]["made"] == want
    # a record from before `made` existed gets it on the next publish, with no new version
    meta.pop("made")
    (bucket / addr / "_/index.json").write_text(json.dumps(meta))
    res = art.publish(fresh(r), "i531-pages")
    assert res["action"] == "unchanged" and json.loads((bucket / addr / "_/index.json").read_text())["made"] == want


def test_created_is_stored_for_each_artefact(deck):
    """`created` is kept in artefacts.yaml (from git at adopt, or set by hand) and carried into the records."""
    r, bucket = deck
    art.adopt(r, [], None, True, False)
    arts = r.config()["artefacts"]
    first = git(r.root, "log", "--follow", "--diff-filter=A", "--format=%aI", "--", arts["i531-pages"]["source"]).split()[-1]
    assert arts["i531-pages"]["created"] == first
    # set by hand: a date, or a date and time (no zone: UTC); bad input refused
    assert art.created(fresh(r), "i531-pages", "2025-03-01")["created"] == "2025-03-01"
    assert art.created(fresh(r), "i531-pages", "2025-03-01T09:30")["created"] == "2025-03-01T09:30:00Z"
    with pytest.raises(art.Fail):
        art.created(fresh(r), "i531-pages", "last tuesday")
    shown = art.created(fresh(r), "i531-pages")
    assert shown["created"] == "2025-03-01T09:30:00Z" and shown["stored"] and shown["from_git"] == first
    commit(r.root, "adopt")
    art.publish_many(fresh(r), changed_only=True, include_new=True)
    addr = "acme/widget-app/i531-pages"
    meta = json.loads((bucket / addr / "_/index.json").read_text())
    assert meta["created"] == "2025-03-01T09:30:00Z"
    parent = json.loads((bucket / "acme/widget-app/_/index.json").read_text())
    assert parent["children"]["i531-pages"]["created"] == "2025-03-01T09:30:00Z"
    # --auto: from git again; the next publish updates the record, with no new version
    assert art.created(fresh(r), "i531-pages", auto=True)["created"] == first
    res = art.publish(fresh(r), "i531-pages")
    assert res["action"] == "unchanged" and json.loads((bucket / addr / "_/index.json").read_text())["created"] == first
    assert len(json.loads((bucket / addr / "_/index.json").read_text())["versions"]) == 1


def test_publish_works_out_a_missing_created_without_touching_the_registry(deck):
    r, bucket = deck
    art.adopt(r, [], None, True, False)
    cfg = r.config()
    cfg["artefacts"]["i531-pages"].pop("created")
    art.save_yaml(r.config_path, cfg)
    commit(r.root, "adopt")
    art.publish(fresh(r), "i531-pages", dry_run=True)
    assert "created" not in fresh(r).config()["artefacts"]["i531-pages"]  # a dry run writes nothing
    before = r.config_path.read_text()
    art.publish(fresh(r), "i531-pages")
    # 019: publish works the date out from git for the record, and leaves the registry as it was (no dirty tree)
    assert r.config_path.read_text() == before
    assert json.loads((bucket / "acme/widget-app/i531-pages/_/index.json").read_text())["created"]


def test_viewer_updates_the_viewer_pages_only(deck):
    r, bucket = deck
    assert art.viewer(dry_run=True)["action"] == "would-update"
    assert not (bucket / "_viewer").exists()
    res = art.viewer()
    assert res["action"] == "updated" and (bucket / "_viewer/app.js").is_file()
    assert json.loads((bucket / "_viewer/version.json").read_text())["sha256"] == res["sha256"]
    assert art.viewer()["action"] == "unchanged"
    assert sorted(p.name for p in bucket.iterdir()) == ["_viewer"]  # nothing else written


def test_dry_run_reports_a_created_date_change(deck):
    r, bucket = deck
    art.adopt(r, [], None, True, False)
    commit(r.root, "adopt")
    art.publish(fresh(r), "i531-pages")
    assert art.publish(fresh(r), "i531-pages", dry_run=True)["action"] == "unchanged"
    assert {x["action"] for x in art.publish_many(fresh(r), True, dry_run=True)["artefacts"]} <= {"unchanged", "would-publish", art.NEVER_PUBLISHED}
    cfg = r.config()
    cfg["artefacts"]["i531-pages"]["created"] = "2020-01-02T00:00:00Z"
    art.save_yaml(r.config_path, cfg)
    commit(r.root, "redate")
    assert art.publish(fresh(r), "i531-pages", dry_run=True)["action"] == "would-redate"
    rows = {x["id"]: x["action"] for x in art.publish_many(fresh(r), True, dry_run=True)["artefacts"]}
    assert rows["i531-pages"] == "would-redate"
    art.publish_many(fresh(r), True)
    assert art.publish(fresh(r), "i531-pages", dry_run=True)["action"] == "unchanged"


def test_a_description_is_published_with_the_artefact_without_a_new_version(deck):
    import json
    r, bucket = deck
    art.adopt(r, [], None, True, False)
    commit(r.root, "adopt")
    art.publish(fresh(r), "i531-pages")
    res = art.describe(fresh(r), "i531-pages", "  The wizard,\n  second round.  ")
    assert res["description"] == "The wizard, second round."  # whitespace folded to one line
    assert art.describe(fresh(r), "i531-pages") == {"id": "i531-pages", "description": "The wizard, second round."}
    commit(r.root, "describe")
    assert art.publish(fresh(r), "i531-pages", dry_run=True)["action"] == "would-describe"
    rows = {x["id"]: x["action"] for x in art.publish_many(fresh(r), True, dry_run=True)["artefacts"]}
    assert rows["i531-pages"] == "would-describe"
    addr = art.address_of(fresh(r), r.config(), r.config()["artefacts"]["i531-pages"], "i531-pages", art.target_for(r.config(), None)[1])
    before = json.loads((bucket / addr / "_" / "index.json").read_text())
    assert art.publish(fresh(r), "i531-pages")["action"] == "described"
    meta = json.loads((bucket / addr / "_" / "index.json").read_text())
    assert meta["description"] == "The wizard, second round." and meta["versions"] == before["versions"]
    parent = json.loads((bucket / addr.rsplit("/", 1)[0] / "_" / "index.json").read_text())
    assert parent["children"][addr.rsplit("/", 1)[1]]["description"] == "The wizard, second round."
    assert art.publish(fresh(r), "i531-pages", dry_run=True)["action"] == "unchanged"
    art.describe(fresh(r), "i531-pages", clear=True)
    commit(r.root, "undescribe")
    art.publish(fresh(r), "i531-pages")
    assert "description" not in json.loads((bucket / addr / "_" / "index.json").read_text())


def test_vendor_names_fetched_files_by_their_bytes_and_reuses_recorded_copies(env, monkeypatch):  # noqa: F811
    r, _ = env
    f = "changes/660-i301-FONTS"
    css_url = "https://fonts.googleapis.com/css2?family=Inter:wght@400&display=swap"
    page = f'<title>F</title><link href="{css_url.replace("&", "&amp;")}" rel="stylesheet">'
    write(r.root, f"{f}/fonts.html", page)
    commit(r.root, "page")
    got, ver = [], ["v19"]

    def fake(url):
        got.append(url)
        if "googleapis" in url:  # Google's CSS changes over time; the font URL has no extension
            return (f"@font-face{{font-family:Inter;src:url(https://fonts.gstatic.com/l/font?kit={ver[0]}) "
                    "format('woff2')}").encode(), "text/css"
        return b"wOF2\x00\x01rest", "text/html"
    monkeypatch.setattr(art, "fetch_url", fake)
    out = art.vendor(r, f"{f}/fonts.html", runtime=False)
    fonts = [p for p in (r.root / f / "_deps/web/fonts.gstatic.com").rglob("*") if p.is_file()]
    assert [p.suffix for p in fonts] == [".woff2"]  # from the bytes, not the URL or Content-Type
    before = {p: p.read_bytes() for p in (r.root / f / "_deps").rglob("*") if p.is_file()}
    # the page is generated again with the outside URL; Google now serves different CSS
    write(r.root, f"{f}/fonts.html", page)
    ver[0], got[:] = "v20", []
    again = art.vendor(r, f"{f}/fonts.html", runtime=False)
    assert got == [] and again["reused"] == [css_url] and again["web"][css_url] == out["web"][css_url]
    assert {p: p.read_bytes() for p in (r.root / f / "_deps").rglob("*") if p.is_file()} == before
    assert "https://fonts.googleapis" not in (r.root / f / "fonts.html").read_text()
    # --refresh fetches again and says the copy changed
    write(r.root, f"{f}/fonts.html", page)
    fresh_out = art.vendor(r, f"{f}/fonts.html", runtime=False, refresh=True)
    assert css_url in got and any("differs from the copy recorded" in w for w in fresh_out["warnings"])


def test_check_warns_when_a_files_bytes_and_extension_disagree():
    out = art.check_files({"index.html": b"<title>x</title>", "font-1.html": b"wOF2\x00rest",
                           "ok.woff2": b"wOF2\x00", "a.jpeg": b"\xff\xd8\xff\xe0"}, "g/p/x", runtime=False)
    assert out["warnings"] == ["font-1.html: its bytes are a .woff2 file, so it would be served with the "
                               "wrong content type; rename it (re-vendor names fetched files from their bytes)"]


def test_new_from_a_template_copies_the_house_style_in_and_restyle_updates_it(env):  # noqa: F811
    r, _ = env
    assert set(art.templates()) >= {"page", "slides", "mockup-lofi", "mockup-hifi"}
    out = art.new(r, "launch", None, "md", "Launch <plan>", "page")
    assert out["house_made"] == ["artefacts/house.css", "artefacts/house.js"]
    folder = r.root / "artefacts/launch"
    page = (folder / "index.html").read_text()
    assert "<title>Launch &lt;plan&gt;</title>" in page and "{{" not in page and 'href="house.css"' in page
    assert (folder / "house.css").read_bytes() == (r.root / "artefacts/house.css").read_bytes()
    assert r.config()["artefacts"]["launch"]["kind"] == "html"
    slides = art.new(r, "walkthrough", None, "md", None, "slides")
    assert "house_made" not in slides and "slides/01.svg" in slides["files"]
    with pytest.raises(art.Fail, match="no template"):
        art.new(r, "nope", None, "md", None, "nope")
    assert not (r.root / "artefacts/nope").exists()
    (r.root / "artefacts/house.css").write_text(":root{--accent:#e4572e}")
    assert art.restyle(r, "launch")["changed"] == ["artefacts/launch/house.css"]
    assert (folder / "house.css").read_text() == ":root{--accent:#e4572e}"
    assert art.restyle(r, "launch")["changed"] == []
    commit(r.root, "templates")
    assert art.check(fresh(r), None, runtime=False)["not_ok"] == 0


def test_dark_look_is_found_in_the_files():
    assert art.has_dark_look({"index.html": b"<style>@media (prefers-color-scheme: dark){}</style>"})
    assert art.has_dark_look({"index.html": b"<p>x</p>", "house.css": b":root[data-theme=dark]{}"})
    assert not art.has_dark_look({"index.html": b"<p>plain</p>", "a.png": b"data-theme"})


@chrome
def near(px, want, tol=4):  # WebP is lossy: a colour comes back within a step or two
    return all(abs(x - y) <= tol for x, y in zip(px, want))


def test_thumbnails_come_in_three_sizes_and_dark_only_for_a_dark_look(monkeypatch):
    from PIL import Image
    monkeypatch.setenv("SDLC_ARTEFACTS_THUMBS", "1")
    themed = {"index.html": b"<!doctype html><style>body{background:#fff}"
                            b"@media (prefers-color-scheme: dark){body{background:#111}}</style><h1>Hi</h1>"}
    m = art.make_thumbnails(themed, "html")
    sizes = {k: Image.open(io.BytesIO(v)).size for k, v in m["light"].items()}
    assert sizes == {"s": (300, 200), "m": (600, 400), "l": (1200, 800)}
    assert Image.open(io.BytesIO(m["light"]["s"])).format == "WEBP"
    assert near(Image.open(io.BytesIO(m["dark"]["l"])).convert("RGB").getpixel((4, 4)), (17, 17, 17))
    assert near(Image.open(io.BytesIO(m["light"]["l"])).convert("RGB").getpixel((4, 4)), (255, 255, 255))
    plain = {"index.html": b"<!doctype html><h1>Plain</h1><p>no theme</p>"}
    assert art.make_thumbnails(plain, "html")["dark"] is False
    # a page that mentions a theme but draws the same either way keeps no dark copy either
    same = {"index.html": b"<!doctype html><meta name=x content=color-scheme><h1>Same</h1>"}
    assert art.make_thumbnails(same, "html")["dark"] is False
    # a page with only its own theme switch (data-theme, no prefers-color-scheme) is themed as the viewer does it
    toggle = (b'<!doctype html><html lang=en><style>body{background:#fff;margin:0;height:100vh}'
              b'[data-theme=dark] body{background:#111}</style><script>document.documentElement.dataset.theme="light"'
              b'</script><body>x</body></html>')
    mt = art.make_thumbnails({"index.html": toggle}, "html")
    assert near(Image.open(io.BytesIO(mt["dark"]["l"])).convert("RGB").getpixel((600, 400)), (17, 17, 17))
    assert near(Image.open(io.BytesIO(mt["light"]["l"])).convert("RGB").getpixel((600, 400)), (255, 255, 255))
    # a page that names one image for its thumbnail has one look; a second image for dark mode gives it two
    def png(c):
        buf = io.BytesIO()
        Image.new("RGB", (60, 40), c).save(buf, "PNG")
        return buf.getvalue()
    one = b'<!doctype html><meta name="artefact:thumbnail" content="p.png"><style>:root{color-scheme:light dark}</style>'
    assert art.make_thumbnails({"index.html": one, "p.png": png((255, 255, 255))}, "html")["dark"] is False
    two = one + b'<meta name="artefact:thumbnail" content="d.png" media="(prefers-color-scheme: dark)">'
    m2 = art.make_thumbnails({"index.html": two, "p.png": png((255, 255, 255)), "d.png": png((17, 17, 17))}, "html")
    assert near(Image.open(io.BytesIO(m2["dark"]["m"])).convert("RGB").getpixel((300, 200)), (17, 17, 17))


def test_a_page_can_name_an_image_for_its_thumbnail():
    page = b'<!doctype html><meta name="artefact:thumbnail" content="./img/poster.png"><title>x</title>'
    assert art.thumbnail_poster({"index.html": page, "img/poster.png": b"\x89PNG"}) == "img/poster.png"
    assert art.thumbnail_poster({"index.html": page}) is None  # not in the artefact: the page is shot instead
    assert art.thumbnail_poster({"index.html": b"<title>x</title>"}) is None
    assert art.thumbnail_poster({"index.html": page, "img/poster.png": b"\x89PNG"}, dark=True) is None
    both = (b'<!doctype html><meta name="artefact:thumbnail" content="poster.webp">'
            b'<meta name="artefact:thumbnail" content="poster-dark.webp" media="(prefers-color-scheme: dark)">')
    files = {"index.html": both, "poster.webp": b"L", "poster-dark.webp": b"D"}
    assert art.thumbnail_poster(files) == "poster.webp" and art.thumbnail_poster(files, dark=True) == "poster-dark.webp"


def test_a_moved_folders_created_date_is_when_its_pages_were_first_added(env):  # noqa: F811
    r, _ = env
    write(r.root, "changes/249-i249-MOCKUPS/mockups/a.html", "<title>A</title>")
    _git_at(r.root, "2026-10-12T10:00:00+00:00", "add", "-A")
    _git_at(r.root, "2026-10-12T10:00:00+00:00", "commit", "-q", "-m", "page")
    (r.root / "changes/archive").mkdir(parents=True, exist_ok=True)
    _git_at(r.root, "2026-10-21T10:00:00+00:00", "mv", "changes/249-i249-MOCKUPS", "changes/archive/249-i249-MOCKUPS")
    _git_at(r.root, "2026-10-21T10:00:00+00:00", "commit", "-q", "-m", "archive")
    assert art.first_commit_date(r.root, "changes/archive/249-i249-MOCKUPS/mockups").startswith("2026-10-12")


def test_sibling_pages_that_are_their_own_artefacts_link_to_each_other_and_keep_their_fonts(deck):
    r, bucket = deck
    f = "changes/760-i540-SPLIT/pages"
    css = "_deps/web/fonts.googleapis.com/css2-1.css"
    for n, other in (("1-one", "2-two"), ("2-two", "1-one")):
        write(r.root, f"{f}/{n}.html", f'<title>{n}</title><link rel="stylesheet" href="{css}">'
              f'<a href="{other}.html">next</a><script>const fonts = "{css}";</script>')
    write(r.root, f"{f}/{css}", "@font-face{src:url(../fonts.gstatic.com/s/a.woff2) format('woff2')}")
    write(r.root, f"{f}/_deps/web/fonts.gstatic.com/s/a.woff2", "wOF2font")
    commit(r.root, "split pages")
    cfg = r.config()
    for n in ("one", "two"):  # one artefact per page, as a folder split by hand
        name = f"{1 if n == 'one' else 2}-{n}.html"
        cfg["artefacts"][f"i540-{n}"] = {"title": n, "kind": "html", "unit": "file", "feature": "760",
                                         "path": f"pages/{name}", "source": f"{f}/{name}"}
    art.save_yaml(r.config_path, cfg)
    commit(r.root, "split")
    one, two = "i540-one", "i540-two"
    res = art.publish(fresh(r), one)
    out = bucket / "acme/widget-app" / one
    files = sorted(p.relative_to(out).as_posix() for p in out.rglob("*")
                   if p.is_file() and not p.relative_to(out).as_posix().startswith("_/"))
    assert files == [css, "_deps/web/fonts.gstatic.com/s/a.woff2", "index.html"]  # no sibling copy
    assert f'href="../{two}/"' in (out / "index.html").read_text()
    assert not any("doesn't have" in w for w in res.get("warnings", []))


def test_check_needs_no_setup_and_takes_a_page_where_it_is(tmp_path, monkeypatch):
    """A repo with no artefacts.yaml and no target (a workspace that keeps its pages in changes/): `check PATH`
    still says whether a page is self-contained, and writes nothing."""
    monkeypatch.setenv("SDLC_ARTEFACTS_CONFIG", str(tmp_path / "user" / "artefacts.yaml"))  # no target in it
    monkeypatch.setenv("SDLC_ARTEFACTS_RUNTIME", "0")
    root = tmp_path / "ws"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    write(root, "changes/123-x/good.html", "<title>g</title><p>fine</p>")
    write(root, "changes/123-x/bad.html", '<title>b</title><script src="https://cdn.example/x.js"></script>')
    commit(root, "pages")
    before = sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if ".git" not in p.parts)
    r = art.Repo(root)
    good = art.check(r, "changes/123-x/good.html", runtime=False)
    assert good["not_ok"] == 0 and good["artefacts"][0]["result"] == "ok"
    assert good["notes"] == ["no target set up: links to other artefacts aren't resolved"]
    bad = art.check(r, "changes/123-x/bad.html", runtime=False)
    assert bad["not_ok"] == 1 and bad["artefacts"][0]["result"] == "not self-contained"
    with pytest.raises(art.Fail, match="name a page or folder"):
        art.check(r, None, runtime=False)
    with pytest.raises(art.Fail, match="not a path"):
        art.check(r, "changes/nope.html", runtime=False)
    assert sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if ".git" not in p.parts) == before


def test_an_older_viewer_never_replaces_a_newer_one(deck, monkeypatch):
    """Every publish uploads its pack's viewer: an older install publishing must not undo a newer viewer."""
    r, bucket = deck
    monkeypatch.setattr(art, "viewer_stamp", lambda: "2026-12-07T10:00:00Z")
    assert art.viewer()["action"] == "updated"
    newer = json.loads((bucket / "_viewer/version.json").read_text())
    assert newer["built"] == "2026-12-07T10:00:00Z"
    (bucket / "_viewer/app.js").write_text("// a newer viewer")  # the target's copy differs from this one
    (bucket / "_viewer/version.json").write_text(json.dumps({**newer, "sha256": "other"}))
    monkeypatch.setattr(art, "viewer_stamp", lambda: "2026-12-06T10:00:00Z")  # this copy is older
    res = art.viewer()
    assert res["action"] == "kept-newer" and (bucket / "_viewer/app.js").read_text() == "// a newer viewer"
    b = art.backend({"backend": "dir", "path": str(bucket)})
    assert art.ensure_viewer(b) == "kept-newer"  # a publish leaves it too
    assert art.viewer(force=True)["action"] == "updated"
    assert (bucket / "_viewer/app.js").read_text() != "// a newer viewer"


def test_an_unstamped_live_viewer_is_replaced(deck, monkeypatch):
    r, bucket = deck
    (bucket / "_viewer").mkdir(parents=True)
    (bucket / "_viewer/version.json").write_text(json.dumps({"sha256": "old", "at": "2026-12-01T00:00:00Z"}))
    monkeypatch.setattr(art, "viewer_stamp", lambda: "")
    assert art.viewer()["action"] == "updated"


def test_the_build_stamps_a_script_folder():
    from sdlc import render
    skill = next(s for s in render.load_skills() if s.name == "artefacts")
    files = render.skill_scripts(skill, "artefacts")
    stamp = json.loads(files["skills/artefacts/scripts/artefacts_viewer/.built.json"])
    assert stamp["at"].endswith("Z") and len(stamp["at"]) == 20


def test_previews_left_by_dead_runs_are_swept_and_live_ones_kept(tmp_path):
    """040: a preview killed outright (SIGKILL) can't delete its copy; the next preview removes copies whose process
    has gone, and pre-040 copies (no process recorded) once they are a day old."""
    import os
    import time

    def made(name, pid=None, age=0):
        d = tmp_path / (art.PREVIEW_PREFIX + name)
        d.mkdir()
        if pid is not None:
            (d / art.PREVIEW_PID).write_text(f"{pid}\n")
        if age:
            os.utime(d, (time.time() - age, time.time() - age))
        return d
    dead, live = made("dead", pid=999_999), made("live", pid=os.getpid())
    old, new = made("old", age=2 * 86400), made("new")
    other = tmp_path / "something-else"
    other.mkdir()
    gone = art.sweep_previews(tmp_path)
    assert sorted(gone) == sorted([dead.name, old.name])
    assert live.exists() and new.exists() and other.exists() and not dead.exists() and not old.exists()


def test_a_preview_stopped_while_building_deletes_its_copy(deck, monkeypatch, tmp_path):
    """040: a SIGTERM (raised as KeyboardInterrupt) before the preview serves used to leave the copy behind."""
    r, _bucket = deck
    monkeypatch.setattr(art.tempfile, "tempdir", str(tmp_path))
    made = []

    def stopped(*a, **_k):
        made.append(a[-1])
        raise KeyboardInterrupt
    monkeypatch.setattr(art, "_preview_in", stopped)
    monkeypatch.setattr(art, "stop_on_signals", lambda: None)  # leave pytest's own signal handlers alone
    with pytest.raises(KeyboardInterrupt):
        art.preview(fresh(r), None, None, art.free_port(), serve_it=True)
    assert made and not made[0].exists()
    assert not list(tmp_path.glob(art.PREVIEW_PREFIX + "*"))


def test_setup_agent_hands_over_an_r2_only_token_page_and_settings_without_secrets(monkeypatch, tmp_path):
    """041: the owner's `setup agent` gives the token page with only R2 edit ticked, the account id and the target's
    settings (none of the owner's checks); `--export` never overwrites."""
    cfg = tmp_path / "cfg.yaml"
    art.save_yaml(cfg, {"default": "t", "targets": {"t": {
        "backend": "cloudflare-r2", "bucket": "b", "host": "h.example", "base_url": "https://h.example",
        "layout": "{group}/{project}/{id}", "sso": {"team": "x.cloudflareaccess.com"}, "push": True,
        "verified": {"login": "2026-01-01T00:00:00Z"}}}})
    monkeypatch.setenv("SDLC_ARTEFACTS_CONFIG", str(cfg))
    monkeypatch.setattr(art, "wrangler_ok", lambda: (True, "ok"))
    monkeypatch.setattr(art, "cf_whoami", lambda account=None: ("acct123", "o@example"))
    out = art.setup_agent(None, None, False, False, str(tmp_path / "agent.yaml"))
    assert out["ok"] and out["env"]["CLOUDFLARE_ACCOUNT_ID"] == "acct123"
    assert "acct123/api-tokens" in out["token_page"] and "workers_r2" in art.urllib.parse.unquote(out["token_page"])
    assert "access" not in art.urllib.parse.unquote(out["token_page"]).split("permissionGroupKeys=")[1].split("&")[0]
    given = art.load_yaml(tmp_path / "agent.yaml")
    assert given["default"] == "t" and "verified" not in given["targets"]["t"]
    assert given["targets"]["t"]["sso"] and given["targets"]["t"]["push"] is True
    with pytest.raises(art.Fail):
        art.setup_agent(None, None, False, False, str(tmp_path / "agent.yaml"))


def test_setup_agent_check_needs_the_account_id_with_a_token_and_says_what_to_do(monkeypatch, tmp_path):
    cfg = tmp_path / "cfg.yaml"
    art.save_yaml(cfg, {"default": "t", "targets": {"t": {"backend": "cloudflare-r2", "bucket": "b", "host": "h"}}})
    monkeypatch.setenv("SDLC_ARTEFACTS_CONFIG", str(cfg))
    monkeypatch.setattr(art.shutil, "which", lambda _n: "/bin/wrangler")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "x" * 40)
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    out = art.agent_check(None, False)
    assert not out["ok"] and out["checks"][-1]["check"] == "credentials" and "CLOUDFLARE_ACCOUNT_ID" in out["next"]
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acct123")
    monkeypatch.setattr(art, "cf_api", lambda tok, m, path, body=None: {"status": "active"})

    class B:
        def get(self, k):
            return b'{"built":"x"}'
    monkeypatch.setattr(art, "backend", lambda t: B())
    monkeypatch.setattr(art, "find_chrome", lambda: None)
    out = art.agent_check(None, False)  # no browser: still ok (thumbnails are advisory), with what to install
    assert out["ok"] and [c["check"] for c in out["checks"]] == ["target", "wrangler", "credentials", "read", "thumbnails", "write"]
    th = out["checks"][4]
    assert th["advisory"] and not th["ok"] and "chrome-headless-shell" in th["detail"]
    monkeypatch.setattr(art, "find_chrome", lambda: "/x/chrome-headless-shell")
    monkeypatch.setattr(art, "make_thumbnails", lambda files, kind: {"light": {"m": b"x"}, "dark": False})
    th = [c for c in art.agent_check(None, False)["checks"] if c["check"] == "thumbnails"][0]
    assert th["ok"] and "--yes" in th["detail"]
    monkeypatch.setenv("SDLC_ARTEFACTS_CONFIG", str(tmp_path / "none.yaml"))
    out = art.agent_check(None, False)
    assert not out["ok"] and out["checks"][0]["check"] == "target"
