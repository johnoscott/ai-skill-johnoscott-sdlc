"""What the 019 agent trial showed was missing: registering any committed file, following a git mv, a first publish
that leaves the registry alone, --changed leaving never-published artefacts alone, and deleting (into the viewer's
Deleted area) and restoring an artefact, all without hand edits to artefacts.yaml."""

import json

import pytest

from test_artefacts import art, commit, env, git  # noqa: F401  (env is a fixture)
from test_artefacts_search import tiny_pdf


def seed(r):
    docs = r.root / "docs"
    (docs / "site").mkdir(parents=True)
    (docs / "rollout.md").write_text("# Q3 rollout plan\n\nThe billing ledger moves in week 2.\n")
    (docs / "architecture.pdf").write_bytes(tiny_pdf("the pangolin store"))
    (docs / "site" / "index.html").write_text("<!doctype html><title>Status site</title><h1>Status</h1>")
    (docs / "notes.txt").write_text("not a page")
    commit(r.root, "seed")
    return art.Repo(r.root)


def test_adopt_registers_any_committed_page_markdown_pdf_or_folder(env):  # noqa: F811
    r, _bucket = env
    r = seed(r)
    out = art.adopt(r, ["docs/rollout.md", "docs/architecture.pdf", "docs/site", "docs/notes.txt", "docs/nope.md"],
                    None, False, False, ["plan"])
    got = {a["id"]: (a["kind"], a["title"], a["source"]) for a in out["added"]}
    assert got == {"rollout": ("md", "Q3 rollout plan", "docs/rollout.md"),
                   "architecture": ("pdf", "Architecture", "docs/architecture.pdf"),
                   "site": ("html", "Status site", "docs/site")}
    assert len(out["not_found"]) == 2 and any("notes.txt" in n for n in out["not_found"])
    arts = r.config()["artefacts"]
    assert arts["rollout"]["created"] and arts["rollout"]["tags"] == ["plan"]
    assert art.adopt(r, ["docs/rollout.md"], None, False, False)["added"] == []  # safe to repeat


def test_publishing_a_new_artefact_leaves_the_registry_as_it_was(env):  # noqa: F811
    r, bucket = env
    r = seed(r)
    art.adopt(r, ["docs/architecture.pdf"], None, False, False)
    commit(r.root, "register")
    before = r.config_path.read_text()
    assert art.publish(r, "architecture")["action"] == "published"
    assert r.config_path.read_text() == before  # no created: written behind the user's back
    assert "pangolin" in (bucket / "acme/widget-app/architecture/_/text.txt").read_text()


def test_a_git_mv_is_followed_without_touching_the_registry_by_hand(env):  # noqa: F811
    r, bucket = env
    r = seed(r)
    art.adopt(r, ["docs/architecture.pdf"], None, False, False)
    commit(r.root, "register")
    art.publish(r, "architecture")
    (r.root / "docs" / "design").mkdir()
    git(r.root, "mv", "docs/architecture.pdf", "docs/design/architecture.pdf")
    commit(r.root, "move it")
    r = art.Repo(r.root)  # a fresh look at git, as every command has
    row = next(a for a in art.publish_many(r, changed_only=True, dry_run=True)["artefacts"] if a["id"] == "architecture")
    assert row["action"] == "would-move", row
    res = art.publish(r, "architecture")
    assert res["source"] == "docs/design/architecture.pdf"
    assert r.config()["artefacts"]["architecture"]["source"] == "docs/design/architecture.pdf"  # recorded by publish
    assert (bucket / "acme/widget-app/architecture/architecture.pdf").exists()  # same address


def test_changed_leaves_never_published_artefacts_alone_unless_asked(env):  # noqa: F811
    r, _bucket = env
    r = seed(r)
    art.adopt(r, ["docs/rollout.md", "docs/architecture.pdf"], None, False, False)
    commit(r.root, "register")
    art.publish(r, "rollout")
    (r.root / "docs" / "rollout.md").write_text("# Q3 rollout plan\n\nNow with risks.\n")
    commit(r.root, "edit")
    rows = {a["id"]: a["action"] for a in art.publish_many(r, changed_only=True, dry_run=True)["artefacts"]}
    assert rows["rollout"] == "would-publish" and rows["architecture"].startswith("skipped (never published")
    rows = {a["id"]: a["action"] for a in art.publish_many(r, changed_only=True, dry_run=True, include_new=True)["artefacts"]}
    assert rows["architecture"] == "would-publish"
    rows = {a["id"]: a["action"] for a in art.publish_many(r, changed_only=False, dry_run=True)["artefacts"]}
    assert rows["architecture"] == "would-publish"  # --all is everything


def test_unpublish_takes_what_it_says_off_too(env):  # noqa: F811
    r, bucket = env
    r = seed(r)
    art.adopt(r, ["docs/rollout.md"], None, False, False)
    commit(r.root, "register")
    art.publish(r, "rollout")
    art.unpublish(r, "rollout")
    assert not (bucket / "acme/widget-app/rollout/_/text.txt").exists()
    proj = json.loads((bucket / "acme/widget-app/_/index.json").read_text())
    assert proj["children"]["rollout"]["text"] is None


def test_delete_moves_an_artefact_to_the_deleted_area_and_restore_brings_it_back(env):  # noqa: F811
    r, bucket = env
    r = seed(r)
    art.adopt(r, ["docs/rollout.md"], None, False, False)
    commit(r.root, "register")
    art.publish(r, "rollout")
    addr = "acme/widget-app/rollout"
    plan = art.delete(r, "rollout", dry_run=True)
    assert plan["action"] == "would-delete" and "rollout" in r.config()["artefacts"]
    res = art.delete(r, "rollout")
    assert res["action"] == "deleted" and res["kept_versions"] == 1
    assert "rollout" not in r.config()["artefacts"]  # out of the registry, by the script
    assert (r.root / "docs" / "rollout.md").exists()  # the file in git is left alone
    assert not (bucket / addr / "index.html").exists() and not (bucket / addr / "_" / "text.txt").exists()
    meta = json.loads((bucket / addr / "_" / "index.json").read_text())
    assert meta["deleted"] and meta["unpublished"] and meta["entry"]["source"] == "docs/rollout.md" and meta["versions"]
    line = json.loads((bucket / "acme/widget-app/_/index.json").read_text())["children"]["rollout"]
    assert line["deleted"] and line["unpublished"]
    assert r.log()[-1]["action"] == "delete"
    found = art.search(r, "is:deleted", published=True)["results"]
    assert [h["address"] for h in found] == [addr] and found[0]["deleted"]
    commit(r.root, "delete")
    # restore: the entry comes back as it was, off the Deleted list, still unpublished
    out = art.restore(r, "rollout")
    assert out["action"] == "restored" and r.config()["artefacts"]["rollout"]["source"] == "docs/rollout.md"
    meta = json.loads((bucket / addr / "_" / "index.json").read_text())
    assert not meta.get("deleted") and "entry" not in meta and meta["unpublished"]
    assert not json.loads((bucket / "acme/widget-app/_/index.json").read_text())["children"]["rollout"]["deleted"]
    commit(r.root, "restore")
    rows = {a["id"]: a["action"] for a in art.publish_many(r, changed_only=True, dry_run=True)["artefacts"]}
    assert rows["rollout"] == "skipped (unpublished)"  # back in the registry, not back online until asked
    assert art.publish(r, "rollout", dry_run=True)["action"] == "would-republish"
    back = art.publish(r, "rollout")
    assert back["action"] == "republished" and back["same_as"] == meta["versions"][0]["commit"]
    meta = json.loads((bucket / addr / "_" / "index.json").read_text())
    assert len(meta["versions"]) == 1 and meta["current"] == meta["versions"][0]["commit"]  # no copy of a version
    assert (bucket / addr / "index.html").exists() and not meta["unpublished"]
    assert art.publish(art.Repo(r.root), "rollout", dry_run=True)["action"] == "unchanged"
    with pytest.raises(art.Fail, match="not deleted"):
        art.restore(r, addr)
