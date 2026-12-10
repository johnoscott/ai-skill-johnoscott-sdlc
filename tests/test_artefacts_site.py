"""028: the public site (`artefacts.py site list|build`): a chosen set, every logged version from its commit at its
logged time, nothing a Worker serves, and the viewer in site mode."""
import json

import pytest

from test_artefacts import art, commit, env  # noqa: F401  (env is a fixture)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def make(r):
    """Three artefacts: `guide` (published twice, logged), `notes` (in a folder), `secret` (left off)."""
    art.new(r, "guide", None, "md", "Guide")
    art.new(r, "secret", None, "md", "Secret")
    commit(r.root, "add guide and secret")
    art.publish(r, "guide")
    write(r.root / "artefacts/guide/index.md", "# Guide\n\nSecond edition.\n")
    commit(r.root, "guide v2")
    art.publish(r, "guide")
    art.new(r, "notes", None, "md", "Notes")
    commit(r.root, "notes")


def site_yaml(r, text):
    write(r.root / "artefacts/site.yaml", text)
    commit(r.root, "site.yaml")


def test_site_list_picks_ids_patterns_and_folders_and_refuses_unknowns(env):  # noqa: F811
    r, _ = env
    make(r)
    site_yaml(r, "title: Docs\ninclude: [guide, artefacts/notes/]\n")
    out = art.site_list(r)
    assert [a["id"] for a in out["artefacts"]] == ["guide", "notes"]
    assert out["artefacts"][0]["versions"] == 2  # both logged publishes
    site_yaml(r, "include: ['*']\nexclude: [secret]\n")
    assert [a["id"] for a in art.site_list(r)["artefacts"]] == ["guide", "notes"]
    site_yaml(r, "include: [nope]\n")
    with pytest.raises(art.Fail, match="isn't in"):
        art.site_list(r)
    site_yaml(r, "include: [guide]\ncolour: red\n")
    with pytest.raises(art.Fail, match="unknown key"):
        art.site_list(r)


def test_site_build_replays_logged_versions_at_their_times(env, tmp_path):  # noqa: F811
    r, _ = env
    make(r)
    site_yaml(r, "title: Docs\nintro: Hello.\ninclude: [guide, artefacts/notes/]\nslideshows:\n"
                 "  - {id: c_tour01, title: Tour, items: [guide, notes]}\n")
    logged = [e for e in r.log() if e["id"] == "guide"]
    out_dir = tmp_path / "site"
    res = art.site_build(r, str(out_dir))
    assert {a["id"]: a["versions"] for a in res["artefacts"]} == {"guide": 2, "notes": 1}
    meta = json.loads((out_dir / "guide/_/index.json").read_text())
    assert [v["commit"] for v in meta["versions"]] == [e["commit"] for e in logged]
    feed = json.loads((out_dir / "_/feed.json").read_text())
    times = sorted(e["at"] for e in feed["events"] if e.get("path", e.get("address", "")).endswith("guide"))
    assert times[:2] == sorted(e["at"] for e in logged)  # at the times the log gives, not the build's
    assert (out_dir / "_v/guide" / logged[0]["commit"] / "index.html").exists()  # the first version is kept
    assert not (out_dir / "secret").exists()
    root = json.loads((out_dir / "_/index.json").read_text())
    assert root["title"] == "Docs" and set(root["children"]) == {"guide", "notes"}
    app = (out_dir / "_viewer/app.js").read_text()
    site = json.loads(app.split("\n", 1)[0].removeprefix("window.SDLC_SITE = ").rstrip(";"))
    assert site["title"] == "Docs" and site["intro"] == "Hello."
    assert site["slideshows"]["c_tour01"]["items"] == [{"a": "guide"}, {"a": "notes"}]
    assert (out_dir / ".nojekyll").exists() and (out_dir / "404.html").exists()
    # nothing a Worker would serve; the repo's own records untouched
    for private in ("_owner", "_shares", "_push", "_prefs"):
        assert not (out_dir / private).exists()
    assert len(r.log()) == len([e for e in r.log()])  # readable
    assert art.run("git", "-C", str(r.root), "status", "--porcelain").stdout.strip() == ""
    assert "worktree" not in art.run("git", "-C", str(r.root), "worktree", "list").stdout.split("\n", 1)[-1]


def test_site_build_refuses_a_folder_it_did_not_make_and_rebuilds_its_own(env, tmp_path):  # noqa: F811
    r, _ = env
    make(r)
    site_yaml(r, "include: [guide]\nhistory: current\n")
    other = tmp_path / "other"
    write(other / "keep.txt", "mine")
    with pytest.raises(art.Fail, match="isn't a site build"):
        art.site_build(r, str(other))
    out_dir = tmp_path / "site"
    assert art.site_build(r, str(out_dir))["artefacts"] == [{"id": "guide", "versions": 1}]  # history: current
    assert art.site_build(r, str(out_dir))["count"] == 1  # its own folder: emptied and made again


def test_site_slideshows_name_only_what_is_on_the_site(env):  # noqa: F811
    r, _ = env
    make(r)
    site_yaml(r, "include: [guide]\nslideshows:\n  - {id: c_tour01, items: [secret]}\n")
    with pytest.raises(art.Fail, match="isn't on the site"):
        art.site_list(r)
    site_yaml(r, "include: [guide]\nslideshows:\n  - {id: bad, items: [guide]}\n")
    with pytest.raises(art.Fail, match="slide show id"):
        art.site_list(r)


def test_title_sets_the_name_and_the_next_publish_shows_it(env):  # noqa: F811
    r, bucket = env
    make(r)
    assert art.retitle(r, "guide")["title"] == "Guide"
    art.retitle(r, "guide", "  The   Guide ")
    commit(r.root, "retitle")
    art.publish(r, "guide")
    meta = json.loads((bucket / "acme/widget-app/guide/_/index.json").read_text())
    assert meta["title"] == "The Guide"
    with pytest.raises(art.Fail, match="empty"):
        art.retitle(r, "guide", "  ")


def test_featured_is_handed_to_the_viewer_and_must_be_on_the_site(env, tmp_path):  # noqa: F811
    r, _ = env
    make(r)
    site_yaml(r, "include: [guide, notes]\nfeatured: notes\nhistory: current\n")
    out_dir = tmp_path / "site"
    art.site_build(r, str(out_dir))
    first = (out_dir / "_viewer/app.js").read_text().split("\n", 1)[0]
    assert json.loads(first.removeprefix("window.SDLC_SITE = ").rstrip(";"))["featured"] == "notes"
    site_yaml(r, "include: [guide]\nfeatured: notes\n")
    with pytest.raises(art.Fail, match="featured"):
        art.site_build(r, str(tmp_path / "site2"))
