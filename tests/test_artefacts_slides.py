"""026: slide shows, kept once per site in _owner/collections.json and reached only through /_owner/collections."""

import json
import pytest
import time

from test_artefacts import art, env  # noqa: F401  (env is a fixture)
from test_artefacts_shares import call, fetch, needs_node, opened, owner_cookie, published, who, worker_target


T0 = int(time.time() * 1000) - 60_000  # a minute ago: tombstones older than 90 days are pruned


def show(title="Q3 review", items=("acme/widget-app/rollout",), updated=1000, **extra):
    return {"kind": "slides", "title": title, "items": [{"a": a} for a in items], "updated": T0 + updated, **extra}


@needs_node
def test_only_the_owner_reaches_collections(env, tmp_path):  # noqa: F811
    worker_target(tmp_path, people=True)
    r, bucket = published(env)
    assert call(bucket, "GET", "collections") == (200, {"v": 1, "collections": {}, "synced": True})
    assert call(bucket, "GET", "collections", cookie="")[0] == 401
    share = art.share(r, "rollout")
    u = share["url"].split("?t=")[1]
    import urllib.parse
    share_ck = "sdlc_share=" + urllib.parse.unquote(u)
    assert call(bucket, "GET", "collections", cookie=share_ck)[0] == 401
    q = {"path": "/_owner/collections", "method": "GET"}
    as_person, as_other_owner = fetch(bucket, [{**q, **who("alice@example.com")}, {**q, **who("eve@example.com", "owner")}],
                                      access=True, owner_emails="me@example.com")
    assert as_person["status"] == 401 and as_other_owner["status"] == 401
    as_owner = fetch(bucket, [{**q, **who("me@example.com", "owner")}], access=True, owner_emails="me@example.com")[0]
    assert as_owner["status"] == 200


@needs_node
def test_collection_writes_need_origin_json_and_header(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    _, bucket = published(env)
    body = {"collections": {"c_abcdef12": show()}}
    assert call(bucket, "PUT", "collections", body, headers={"origin": "https://evil.example"})[0] == 403
    assert call(bucket, "PUT", "collections", body, headers={"content-type": "text/plain"})[0] == 415
    assert call(bucket, "PUT", "collections", body, headers={"x-sdlc-owner": "0"})[0] == 403
    st, out = call(bucket, "PUT", "collections", body)
    assert st == 200 and out["collections"]["c_abcdef12"]["title"] == "Q3 review"
    assert call(bucket, "POST", "collections", body)[0] == 405


@needs_node
def test_collections_merge_later_wins_and_tombstones_stick(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    _, bucket = published(env)
    call(bucket, "PUT", "collections", {"collections": {"c_aaaaaa11": show("Mac", updated=2000), "c_bbbbbb22": show("Keep")}})
    st, out = call(bucket, "PUT", "collections", {"collections": {"c_aaaaaa11": show("Older iPad edit", updated=1500)}})
    assert out["collections"]["c_aaaaaa11"]["title"] == "Mac" and out["collections"]["c_bbbbbb22"]["title"] == "Keep"
    call(bucket, "PUT", "collections", {"collections": {"c_aaaaaa11": {"deleted": T0 + 3000}}})
    st, out = call(bucket, "PUT", "collections", {"collections": {"c_aaaaaa11": show("Stale revival", updated=2500)}})
    assert out["collections"]["c_aaaaaa11"] == {"id": "c_aaaaaa11", "deleted": T0 + 3000}
    st, out = call(bucket, "PUT", "collections", {"collections": {"c_aaaaaa11": show("Made again later", updated=4000)}})
    assert out["collections"]["c_aaaaaa11"]["title"] == "Made again later"
    assert call(bucket, "GET", "collections")[1]["collections"]["c_bbbbbb22"]["title"] == "Keep"


@needs_node
def test_collections_are_cleaned_and_limited(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    _, bucket = published(env)
    rec = show(items=("acme/widget-app/rollout", "acme/../etc", "acme/_shares/x", "solo"), opts={"aspect": "4:3", "x": 1})
    rec["items"].append({"a": "acme/widget-app/architecture", "v": "abc1234"})
    st, out = call(bucket, "PUT", "collections", {"collections": {"c_cleaned1": rec}})
    c = out["collections"]["c_cleaned1"]
    assert st == 200 and c["items"] == [{"a": "acme/widget-app/rollout"}, {"a": "acme/widget-app/architecture", "v": "abc1234"}]
    assert c["opts"] == {"aspect": "4:3"}
    assert call(bucket, "PUT", "collections", {"collections": {"bad id": show()}})[0] == 400
    assert call(bucket, "PUT", "collections", {"collections": {"c_kindless": show(kind="group")}})[0] == 400
    many = show(items=[f"acme/widget-app/a{i}" for i in range(501)])
    assert call(bucket, "PUT", "collections", {"collections": {"c_toomany1": many}})[0] == 413


@needs_node
def test_the_store_is_never_served_as_a_file(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    call(bucket, "PUT", "collections", {"collections": {"c_abcdef12": show()}})
    assert (bucket / "_owner" / "collections.json").exists()
    sid = art.share(r, "rollout")["share"]
    ck = owner_cookie()
    raw, via_share, folder = fetch(bucket, [
        {"path": "/_owner/collections.json", "cookie": ck},
        {"path": f"/_share/{sid}/_owner/collections.json", "cookie": ck},
        {"path": "/_owner/", "cookie": ck},
    ])
    assert raw["status"] == 404 and via_share["status"] in (401, 404) and folder["status"] == 404
    assert "Q3 review" not in raw["body"] + via_share["body"] + folder["body"]
    assert json.loads((bucket / "_owner" / "collections.json").read_text())["collections"]["c_abcdef12"]["title"] == "Q3 review"


# ---- 027: sharing a slide show

P = "acme/widget-app/"
CID = "c_q3review1"


def put_show(bucket, items, title="Q3 review", updated=1000, cid=CID, **extra):
    st, out = call(bucket, "PUT", "collections", {"collections": {cid: {"kind": "slides", "title": title, "updated": T0 + updated,
                                                                        "items": items, **extra}}})
    assert st == 200, out
    return out


def share_show(bucket, cid=CID, **body):
    st, out = call(bucket, "POST", "shares", {"scope": {"type": "collection", "id": cid}, "ttl": "7d", **body})
    assert st == 201, out
    return out


def versions_of(bucket, name="rollout"):
    m = json.loads((bucket / f"{P}{name}/_/index.json").read_text())
    return m["current"], [v["commit"] for v in m["versions"] if v["commit"] != m["current"]][0]


@needs_node
def test_a_slide_show_share_shows_its_slides_in_order_and_follows_edits(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    put_show(bucket, [{"a": P + "rollout"}, {"a": P + "architecture"}])
    put_show(bucket, [{"a": P + "idea"}], title="Secret plans", cid="c_secret111")
    out = share_show(bucket)
    assert out["what"] == "slides “Q3 review”" and out["label"] == "Q3 review"
    assert [i["address"] for i in out["items"]] == [P + "rollout", P + "architecture"]   # the show's order, not by name
    where, ck = opened(bucket, out["url"])
    base = f"/_share/{out['share']}/"
    assert where == base + f"_/?view=slides&show={CID}"
    swap = {"path": "/_owner/collections", "method": "PUT", "cookie": owner_cookie(), "headers": {"origin": "https://h.example",
            "content-type": "application/json", "x-sdlc-owner": "1"},
            "body": json.dumps({"collections": {CID: {"kind": "slides", "title": "Q3 review, again", "updated": T0 + 5000,
                                                      "items": [{"a": P + "idea"}, {"a": P + "rollout"}]}}})}
    info, proj, idea, other, viewer, swapped, info2, idea2, arch2 = fetch(bucket, [
        {"path": base + "_info", "cookie": ck},
        {"path": base + P + "_/index.json", "cookie": ck},
        {"path": base + P + "idea/", "cookie": ck},
        {"path": base + "_owner/collections", "cookie": ck},
        {"path": where, "cookie": ck},
        swap,                                                   # the owner edits the show: the next request has it
        {"path": base + "_info", "cookie": ck},
        {"path": base + P + "idea/", "cookie": ck},
        {"path": base + P + "architecture/", "cookie": ck},
    ])
    c = json.loads(info["body"])["collection"]
    assert c == {"id": CID, "title": "Q3 review", "opts": {}, "items": [{"a": P + "rollout"}, {"a": P + "architecture"}]}
    assert sorted(json.loads(proj["body"])["children"]) == ["architecture", "rollout"]
    assert idea["status"] == 404 and other["status"] in (401, 404) and viewer["status"] == 200
    for body in (info["body"], proj["body"]):
        assert "Secret plans" not in body and "narwhal" not in body
    assert swapped["status"] == 200
    c2 = json.loads(info2["body"])["collection"]
    assert c2["title"] == "Q3 review, again" and [i["a"] for i in c2["items"]] == [P + "idea", P + "rollout"]
    assert idea2["status"] == 200 and arch2["status"] == 404


@needs_node
def test_a_snapshot_keeps_the_show_as_it_was(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    art.unpublish(r, "idea")
    put_show(bucket, [{"a": P + "rollout"}, {"a": P + "idea"}, {"a": P + "architecture"}])
    out = share_show(bucket, snapshot=True)
    assert out["what"] == "slides “Q3 review” · snapshot" and out["scope"]["live"] is False
    rec = json.loads((bucket / art.SHARES_KEY).read_text())["shares"][out["share"]]
    assert rec["collection"]["items"] == [{"a": P + "rollout"}, {"a": P + "architecture"}]   # only what was published
    assert "collection" not in json.loads(fetch(bucket, [{"path": "/_owner/shares", "cookie": owner_cookie()}])[0]["body"])["shares"][0]["scope"]
    _, ck = opened(bucket, out["url"])
    base = f"/_share/{out['share']}/"
    put_show(bucket, [{"a": P + "idea"}], updated=5000)
    call(bucket, "PUT", "collections", {"collections": {CID: {"deleted": T0 + 9000}}})
    art.publish(r, "idea")
    info, idea = fetch(bucket, [{"path": base + "_info", "cookie": ck}, {"path": base + P + "idea/", "cookie": ck}])
    assert [i["a"] for i in json.loads(info["body"])["collection"]["items"]] == [P + "rollout", P + "architecture"]
    assert idea["status"] == 404


@needs_node
def test_unpublished_slides_drop_out(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    put_show(bucket, [{"a": P + "idea"}, {"a": P + "rollout"}, {"a": P + "gone-for-good"}])
    out = share_show(bucket)
    assert [i["address"] for i in out["items"]] == [P + "idea", P + "rollout"]
    _, ck = opened(bucket, out["url"])
    base = f"/_share/{out['share']}/"
    art.unpublish(r, "idea")
    info, proj, feed, page = fetch(bucket, [{"path": base + "_info", "cookie": ck}, {"path": base + P + "_/index.json", "cookie": ck},
                                            {"path": base + P + "_/feed.json", "cookie": ck}, {"path": base + P + "idea/", "cookie": ck}])
    assert [i["a"] for i in json.loads(info["body"])["collection"]["items"]] == [P + "rollout"]
    assert list(json.loads(proj["body"])["children"]) == ["rollout"] and page["status"] == 404
    assert all(e["address"] == P + "rollout" for e in json.loads(feed["body"])["events"])


@needs_node
def test_a_pinned_slide_opens_that_version_only(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    cur, v1 = versions_of(bucket)
    put_show(bucket, [{"a": P + "rollout", "v": v1}])
    pinned = share_show(bucket)
    assert pinned["items"][0]["v"] == v1
    put_show(bucket, [{"a": P + "rollout"}], cid="c_plainshow")
    plain = share_show(bucket, cid="c_plainshow")
    _, ck = opened(bucket, pinned["url"])
    _, ck2 = opened(bucket, plain["url"])
    b1, b2 = f"/_share/{pinned['share']}/", f"/_share/{plain['share']}/"
    old, meta, cur_v, info, other_old = fetch(bucket, [
        {"path": f"{b1}_v/{P}rollout/{v1}/", "cookie": ck},
        {"path": f"{b1}{P}rollout/_/index.json", "cookie": ck},
        {"path": f"{b1}_v/{P}rollout/{cur}/", "cookie": ck},
        {"path": f"{b1}_info", "cookie": ck},
        {"path": f"{b2}_v/{P}rollout/{v1}/", "cookie": ck2},
    ])
    assert old["status"] == 200 and "billing ledger" in old["body"]
    assert sorted(v["commit"] for v in json.loads(meta["body"])["versions"]) == sorted([cur, v1])
    assert cur_v["status"] == 404                       # the current version is the artefact's own page, not a pin
    assert json.loads(info["body"])["collection"]["items"] == [{"a": P + "rollout", "v": v1}]
    assert other_old["status"] == 404                   # a share without the pin: no earlier version
    put_show(bucket, [{"a": P + "rollout", "v": cur}], updated=5000)   # move the pin
    again = fetch(bucket, [{"path": f"{b1}_v/{P}rollout/{v1}/", "cookie": ck}, {"path": f"{b1}_v/{P}rollout/{cur}/", "cookie": ck}])
    assert [x["status"] for x in again] == [404, 200]
    log = call(bucket, "GET", f"shares/{pinned['share']}/log")[1]
    assert any(e["ev"] == "view" and e["address"] == P + "rollout" for e in log["events"])


@needs_node
def test_deleting_the_show_ends_its_live_shares(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    put_show(bucket, [{"a": P + "rollout"}])
    live, snap = share_show(bucket), share_show(bucket, snapshot=True)
    w1, c1 = opened(bucket, live["url"])
    w2, c2 = opened(bucket, snap["url"])
    call(bucket, "PUT", "collections", {"collections": {CID: {"deleted": T0 + 2000}}})
    a, info, b = fetch(bucket, [{"path": w1, "cookie": c1}, {"path": f"/_share/{live['share']}/_info", "cookie": c1},
                                {"path": w2, "cookie": c2}])
    assert a["status"] == 401 and "This share has ended" in a["body"] and info["status"] == 401
    assert b["status"] == 200
    rows = {x["share"]: x for x in call(bucket, "GET", "shares")[1]["shares"]}
    assert rows[live["share"]]["gone"] is True and rows[live["share"]]["what"].endswith("· show deleted")
    assert "gone" not in rows[snap["share"]]
    put_show(bucket, [{"a": P + "rollout"}], updated=3000)          # undo: the show is back, and so is the share
    assert fetch(bucket, [{"path": w1, "cookie": c1}])[0]["status"] == 200


@needs_node
def test_a_slide_show_share_needs_a_saved_show_with_a_published_slide(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    body = lambda cid: {"scope": {"type": "collection", "id": cid}, "ttl": "1d"}  # noqa: E731
    assert call(bucket, "POST", "shares", body("c_nosuchone"))[0] == 400
    assert call(bucket, "POST", "shares", body("../etc"))[0] == 400
    call(bucket, "PUT", "collections", {"collections": {"c_deleted1": {"deleted": T0}}})
    assert call(bucket, "POST", "shares", body("c_deleted1"))[0] == 400
    put_show(bucket, [{"a": P + "never-published"}], cid="c_emptyish")
    st, out = call(bucket, "POST", "shares", body("c_emptyish"))
    assert st == 400 and "none of its slides" in out["error"]
    put_show(bucket, [{"a": P + "rollout"}])
    sid = share_show(bucket)["share"]
    assert call(bucket, "PATCH", f"shares/{sid}", {"hide": [P + "rollout"]})[0] == 400


@needs_node
def test_a_people_share_of_a_slide_show(env, tmp_path):  # noqa: F811
    worker_target(tmp_path, people=True)
    r, bucket = published(env)
    cur, v1 = versions_of(bucket)
    put_show(bucket, [{"a": P + "architecture"}, {"a": P + "rollout", "v": v1}])
    hdr = {"origin": "https://h.example", "content-type": "application/json", "x-sdlc-owner": "1"}
    made, = fetch(bucket, [{"path": "/_owner/shares", "method": "POST", "headers": hdr, **who("me@example.com", "owner"),
                            "body": json.dumps({"scope": {"type": "collection", "id": CID}, "kind": "people",
                                                "people": ["alice@example.com"], "ttl": "7d"})}], access=True)
    assert made["status"] == 201, made
    out = json.loads(made["body"])
    assert out["url"] == f"https://h.example/_for/_/?view=slides&show={CID}"
    info, bob, old, idea = fetch(bucket, [
        {"path": "/_for/_info", **who("alice@example.com")},
        {"path": "/_for/_info", **who("bob@example.com")},
        {"path": f"/_for/_v/{P}rollout/{v1}/", **who("alice@example.com")},
        {"path": f"/_for/{P}idea/", **who("alice@example.com")},
    ], access=True)
    c = json.loads(info["body"])["shares"][0]["collection"]
    assert c["title"] == "Q3 review" and c["items"] == [{"a": P + "architecture"}, {"a": P + "rollout", "v": v1}]
    assert bob["status"] == 403 and old["status"] == 200 and idea["status"] == 404


@needs_node
def test_the_cli_lists_and_shows_slide_shows(env, tmp_path, capsys):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    assert art.slide_shows(r)["count"] == 0 and "browser" in art.slide_shows(r)["note"]
    cur, v1 = versions_of(bucket)
    art.unpublish(r, "idea")
    put_show(bucket, [{"a": P + "rollout", "v": v1}, {"a": P + "idea"}, {"a": P + "nowhere"}], updated=1000)
    put_show(bucket, [{"a": P + "architecture"}], title="Later one", cid="c_later1234", updated=2000)
    lst = art.slide_shows(r)
    assert [x["id"] for x in lst["slide_shows"]] == ["c_later1234", CID]
    assert lst["slide_shows"][1]["slides"] == 3 and lst["slide_shows"][1]["pinned"] == 1
    one = art.slide_shows(r, "show", "Q3 review")
    assert [(x["n"], x["state"], x["pinned"]) for x in one["slides"]] == [(1, "published", True), (2, "unpublished", False),
                                                                          (3, "missing", False)]
    assert one["slides"][0]["version"] == v1 and one["slides"][0]["title"] == "Q3 rollout plan" and one["shares"] == []
    with pytest.raises(art.Fail, match="no slide show"):
        art.slide_shows(r, "show", "c_nosuchone")
    for argv in (["--json", "-C", str(r.root), "slides", "show", CID], ["-C", str(r.root), "slides", "show", CID, "--json"]):
        assert art.main(argv) == 0
        assert json.loads(capsys.readouterr().out)["id"] == CID


@needs_node
def test_the_cli_shares_a_slide_show_and_both_ends_agree(env, tmp_path):  # noqa: F811
    worker_target(tmp_path)
    r, bucket = published(env)
    cur, v1 = versions_of(bucket)
    art.unpublish(r, "idea")
    put_show(bucket, [{"a": P + "architecture"}, {"a": P + "idea"}, {"a": P + "rollout", "v": v1}])
    dry = art.share(r, slides=CID, dry_run=True)
    assert dry["action"] == "would-share" and not (bucket / art.SHARES_KEY).exists()
    assert dry["visible"] == [P + "architecture", P + "rollout"] and dry["pinned"] == {P + "rollout": v1}
    out = art.share(r, slides="Q3 review")
    assert out["what"] == "slides “Q3 review”" and f"/_/?view=slides&show={CID}&t=" in out["url"]
    where, ck = opened(bucket, out["url"])
    info = json.loads(fetch(bucket, [{"path": f"/_share/{out['share']}/_info", "cookie": ck}])[0]["body"])
    assert [i["a"] for i in info["collection"]["items"]] == art.shares(r, "show", out["share"])["visible"]
    st, panel = call(bucket, "POST", "shares", {"scope": {"type": "collection", "id": CID}, "ttl": "1d", "snapshot": True})
    rows = {x["share"]: x["what"] for x in art.shares(r)["shares"]}
    assert rows == {out["share"]: "slides “Q3 review”", panel["share"]: "slides “Q3 review” · snapshot"}
    assert f"show={CID}" in art.shares(r, "link", panel["share"])["url"]
    assert [x["share"] for x in art.slide_shows(r, "show", CID)["shares"]] and \
        {x["live"] for x in art.slide_shows(r, "show", CID)["shares"]} == {True, False}
    snap = art.share(r, slides=CID, snapshot=True)
    rec = json.loads((bucket / art.SHARES_KEY).read_text())["shares"][snap["share"]]
    assert rec["collection"]["items"] == [{"a": P + "architecture"}, {"a": P + "rollout", "v": v1}]
    call(bucket, "PUT", "collections", {"collections": {CID: {"deleted": T0 + 9000}}})
    rows = {x["share"]: x for x in art.shares(r)["shares"]}
    assert rows[out["share"]]["gone"] is True and rows[out["share"]]["what"].endswith("· show deleted")
    assert "gone" not in rows[snap["share"]]
    with pytest.raises(art.Fail, match="share one thing"):
        art.share(r, "rollout", slides=CID)
