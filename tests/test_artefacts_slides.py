"""026: slide shows, kept once per site in _owner/collections.json and reached only through /_owner/collections."""

import json
import time

from test_artefacts import art, env  # noqa: F401  (env is a fixture)
from test_artefacts_shares import call, fetch, needs_node, owner_cookie, published, who, worker_target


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
