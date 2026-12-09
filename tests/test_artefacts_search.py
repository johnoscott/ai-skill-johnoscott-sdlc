"""Content search (014): what an artefact says is extracted at publish, kept beside it, filled in for artefacts
published before, and searchable by agents (this repo, or everything published)."""

import json

import pytest

from test_artefacts import art, commit, env, git  # noqa: F401  (env is a fixture)


def tiny_pdf(words: str) -> bytes:
    """A one-page PDF that says `words` (Helvetica), with a correct xref table."""
    stream = f"BT /F1 12 Tf 72 720 Td ({words}) Tj ET".encode()
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


def test_text_of_reads_pages_markdown_and_pdfs():
    page = (b"<!doctype html><title>Plan</title><style>.x{color:red}</style><script>var secret=1</script>"
            b"<h1>Rollout</h1><p>The <b>quokka</b> migration</p><img src=a.png alt='diagram of shards'>")
    t = art.text_of({"index.html": page})
    assert "Rollout" in t and "quokka migration" in t and "diagram of shards" in t and "Plan" in t
    assert "secret" not in t and "color" not in t
    md = art.text_of({"index.md": b"# Notes\n\nSee [the wombat](x.html) and **bold** text.\n",
                      "index.html": b"<p>rendered copy</p>"})
    assert "the wombat" in md and "bold text" in md and "rendered copy" not in md  # the .md counts once
    assert "pangolin" in art.text_of({"spec.pdf": tiny_pdf("pangolin ledger")})
    assert art.text_of({"logo.png": b"PNG"}) == ""


def test_publish_keeps_the_text_beside_it_and_fills_it_in_for_older_ones(env):  # noqa: F811
    r, bucket = env
    art.new(r, "notes", None, "md", "Notes")
    (r.dir / "notes" / "index.md").write_text("# Notes\n\nThe axolotl roadmap.\n")
    commit(r.root, "notes")
    art.publish(r, "notes")
    addr = "acme/widget-app/notes"
    assert "axolotl roadmap" in (bucket / addr / "_" / "text.txt").read_text()
    meta = json.loads((bucket / addr / "_" / "index.json").read_text())
    proj = json.loads((bucket / "acme/widget-app/_/index.json").read_text())
    assert meta["text"] == f"{addr}/_/text.txt" and proj["children"]["notes"]["text"] == meta["text"]
    # as if published before content search: no text, no record of one
    (bucket / addr / "_" / "text.txt").unlink()
    meta.pop("text")
    (bucket / addr / "_" / "index.json").write_text(json.dumps(meta))
    proj["children"]["notes"].pop("text")
    (bucket / "acme/widget-app/_/index.json").write_text(json.dumps(proj))
    many = art.publish_many(art.Repo(r.root), changed_only=False, dry_run=True)
    assert [a["action"] for a in many["artefacts"]] == ["would-index"]
    versions = len(meta["versions"])
    out = art.publish_many(art.Repo(r.root), changed_only=True)
    assert out["artefacts"][0]["action"] == "unchanged" and out["artefacts"][0].get("added") == "text"
    meta = json.loads((bucket / addr / "_" / "index.json").read_text())
    assert len(meta["versions"]) == versions and "axolotl" in (bucket / addr / "_" / "text.txt").read_text()
    assert json.loads((bucket / "acme/widget-app/_/index.json").read_text())["children"]["notes"]["text"]


def test_search_finds_artefacts_by_what_they_say(env):  # noqa: F811
    r, _bucket = env
    art.new(r, "a", None, "md", "Alpha plan")
    (r.dir / "a" / "index.md").write_text("# Alpha plan\n\nWe move the narwhal cluster first, then the narwhal cache.\n")
    art.new(r, "b", None, "md", "Narwhal notes")
    (r.dir / "b" / "index.md").write_text("# Narwhal notes\n\nNothing else here.\n")
    art.new(r, "c", None, "md", "Other")
    (r.dir / "c" / "index.md").write_text("# Other\n\nNo match.\n")
    commit(r.root, "three")
    r = art.Repo(r.root)
    res = art.search(r, "narwhal")
    assert [h["id"] for h in res["results"]] == ["b", "a"]  # a title match ranks first
    assert "narwhal cluster" in res["results"][1]["snippet"]
    assert res["results"][0]["url"].rstrip("/").endswith("acme/widget-app/b")
    assert art.search(r, "narwhal cache")["found"] == 1  # every word must match
    assert art.search(r, "#nope narwhal")["found"] == 0  # a #tag word matches tags only
    with pytest.raises(art.Fail):
        art.search(r, "  ")
    # everything published, from the texts in the bucket
    for aid in ("a", "b", "c"):
        art.publish(r, aid)
    pub = art.search(r, "narwhal", published=True)
    assert [h["address"] for h in pub["results"]] == ["acme/widget-app/b", "acme/widget-app/a"]
    assert "narwhal cluster" in pub["results"][1]["snippet"]


def test_search_terms_parse_like_the_viewer():
    t = art.search_terms('name:Plan -#old "two Words" kind:pdf http://x.io in:docs name:')
    assert t == [{"neg": False, "op": "name", "val": "plan"}, {"neg": True, "op": "tag", "val": "old"},
                 {"neg": False, "op": None, "val": "two words"}, {"neg": False, "op": "kind", "val": "pdf"},
                 {"neg": False, "op": None, "val": "http://x.io"}, {"neg": False, "op": "folder", "val": "docs"}]


def test_search_understands_the_viewers_syntax(env):  # noqa: F811
    r, _bucket = env
    art.new(r, "rollout", None, "md", "Rollout plan")
    (r.dir / "rollout" / "index.md").write_text("# Rollout plan\n\nMove the billing service first, then the ledger.\n")
    art.new(r, "billing", None, "md", "Billing notes")
    (r.dir / "billing" / "index.md").write_text("# Billing notes\n\nThe ledger is old.\n")
    commit(r.root, "two")
    r = art.Repo(r.root)
    cfg = r.config()
    cfg["artefacts"]["rollout"]["tags"] = ["plan"]
    cfg["artefacts"]["rollout"]["created"] = "2026-03-01"
    cfg["artefacts"]["billing"]["created"] = "2026-05-01"
    art.save_yaml(r.config_path, cfg)
    ids = lambda q, **kw: [h.get("id") or h["address"].rsplit("/", 1)[-1] for h in art.search(r, q, **kw)["results"]]  # noqa: E731
    assert ids("name:billing") == ["billing"]  # in the title only: the rollout plan *says* billing
    assert sorted(ids("billing")) == ["billing", "rollout"]
    assert sorted(ids("text:billing")) == ["billing", "rollout"] and ids("text:service") == ["rollout"]
    assert ids("ledger -name:billing") == ["rollout"]
    assert ids('"billing service"') == ["rollout"]
    assert ids("tag:plan") == ["rollout"] and ids("#plan") == ["rollout"] and ids("-#plan ledger") == ["billing"]
    assert ids("kind:markdown ledger") and ids("kind:pdf") == []
    assert ids("after:2026-04-01") == ["billing"] and ids("before:2026-04-01") == ["rollout"]
    assert ids("folder:artefacts name:rollout") == ["rollout"]
    res = art.search(r, "is:starred ledger")
    assert res["warnings"] and res["found"] == 2
    with pytest.raises(art.Fail, match="YYYY-MM-DD"):
        art.search(r, "after:yesterday")
    art.publish(r, "rollout")
    art.publish(r, "billing")
    art.unpublish(r, "billing")
    assert ids("ledger", published=True) == ["rollout"]  # unpublished ones are left out
    assert ids("is:unpublished", published=True) == ["billing"]
