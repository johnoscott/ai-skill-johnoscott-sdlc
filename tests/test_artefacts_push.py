"""024: Web Push. The Worker's push code (tests/push_run.mjs: RFC 8291's test vector, a browser decrypting what it
sends, the VAPID signature, the minute's run over a mocked push service) and its owner-only routes, through the real
Worker (tests/worker_run.mjs)."""

import base64
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from test_artefacts_shares import fetch

NODE = shutil.which("node")
needs_node = pytest.mark.skipif(not NODE, reason="node not installed")
CHECK = Path(__file__).parent / "push_run.mjs"


@pytest.fixture(scope="module")
def check(tmp_path_factory):
    if not NODE:
        pytest.skip("node not installed")
    out = subprocess.run([NODE, str(CHECK), str(tmp_path_factory.mktemp("bucket"))], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_the_encryption_matches_rfc_8291s_worked_example(check):
    assert check["rfc8291"] is True


def test_the_vapid_key_is_made_once_and_its_signature_verifies_for_the_push_services_origin(check):
    assert check["vapid_kept"] and check["vapid_ok"]
    assert check["vapid_claims"]["aud"] == "https://web.push.apple.com" and check["vapid_claims"]["sub"] == "https://h.example"


def test_only_browsers_push_services_are_accepted(check):
    assert check["hosts"] == [True, True, True, False, False, False]


def test_one_event_names_it_and_opens_it_in_the_feed(check):
    n = check["one"]["notification"]
    assert check["one"]["web_push"] == 8030 and n["title"] == "Published: Rollout"
    assert n["body"] == "v2 · fix the dates · by Jo"
    assert n["navigate"].startswith("https://h.example/acme/app/_/?view=feed&ev=acme%2Fapp%2Frollout%7Cpublished")


def test_several_events_make_one_summary(check):
    n = check["many"]["notification"]
    assert n["title"] == "2 published, 1 moved, 1 deleted" and n["body"] == "A, B, C and 1 more"
    assert n["navigate"] == "https://h.example/acme/app/_/?view=feed"


def test_the_minutes_run_sends_each_device_what_it_asked_for_decryptably_and_drops_gone_ones(check):
    # a repeat in two outbox files is sent once; a day-old file is dropped; "only publishes" skips a move
    assert check["run"]["files"] == 3 and check["run"]["events"] == 1
    assert check["run"]["results"] == {"d1": 201, "d3": 410}
    one = check["posts"][0]
    assert one["title"] == "Moved: C" and one["enc"] == "aes128gcm" and one["auth"] and one["ttl"] == "86400"
    assert check["devices_after"] == ["d1", "d2"]                  # 410 removed it
    assert check["outbox_after"] == 0 and check["again"] == {"sent": 0, "files": 0}


# ---- the owner's routes, through the real Worker
OWNER = {"app": "owner", "email": "jo@example.com"}
W = {"origin": "https://h.example", "content-type": "application/json", "x-sdlc-owner": "1"}


def _sub(endpoint="https://web.push.apple.com/abc"):
    p256 = base64.urlsafe_b64encode(b"\x04" + b"\x01" * 64).rstrip(b"=").decode()
    auth = base64.urlsafe_b64encode(b"\x02" * 16).rstrip(b"=").decode()
    return {"endpoint": endpoint, "keys": {"p256dh": p256, "auth": auth}}


@needs_node
def test_only_the_owner_lists_adds_and_removes_devices(tmp_path):
    b = tmp_path / "b"
    b.mkdir()
    add = {"path": "/_push", "method": "POST", "headers": W, "access": OWNER, "body": json.dumps({"subscription": _sub(), "label": "iPhone"})}
    r = fetch(b, [
        {"path": "/_push"},                                                                      # 0 nobody
        {"path": "/_push", "access": {"app": "people", "email": "jo@example.com"}},              # 1 a people-share sign-in
        add,                                                                                     # 2
        {**add, "body": json.dumps({"subscription": _sub(), "only": "publishes"})},             # 3 the same device again
        {"path": "/_push", "access": OWNER},                                                     # 4
        {**add, "body": json.dumps({"subscription": _sub("https://evil.example/x")})},          # 5 not a push service
        {**add, "headers": {**W, "origin": "https://other.example"}},                           # 6 another site
        {**add, "headers": {k: v for k, v in W.items() if k != "x-sdlc-owner"}},                # 7
    ], access=True)
    assert [x["status"] for x in r] == [401, 401, 200, 200, 200, 400, 403, 403]
    listed = json.loads(r[4]["body"])
    assert len(listed["devices"]) == 1 and listed["devices"][0]["label"] == "iPhone" and listed["devices"][0]["only"] == "publishes"
    assert "endpoint" not in json.dumps(listed) and len(base64.urlsafe_b64decode(listed["key"] + "==")) == 65
    dev = listed["devices"][0]["id"]
    r = fetch(b, [{"path": f"/_push?id={dev}", "method": "DELETE", "headers": W, "access": OWNER},
                  {"path": "/_push", "access": OWNER}], access=True)
    assert r[0]["status"] == 200 and json.loads(r[1]["body"])["devices"] == []


@needs_node
def test_push_keys_and_devices_are_never_served_as_files(tmp_path):
    b = tmp_path / "b"
    (b / "_push").mkdir(parents=True)
    (b / "_push" / "vapid.json").write_text('{"private": "secret"}')
    (b / "_push" / "subs.json").write_text('{"devices": {}}')
    r = fetch(b, [{"path": "/_push/vapid.json", "access": OWNER}, {"path": "/_push/subs.json", "access": OWNER},
                  {"path": "/_push/vapid.json"}, {"path": "/_share/s_x/_push/vapid.json"}], access=True)
    assert all(x["status"] != 200 and "secret" not in x["body"] for x in r), r


@needs_node
def test_the_service_worker_may_control_the_whole_site(tmp_path):
    b = tmp_path / "b"
    (b / "_viewer").mkdir(parents=True)
    (b / "_viewer" / "sw.js").write_text("self.addEventListener('push', () => {});")
    r = fetch(b, [{"path": "/_viewer/sw.js", "access": OWNER}], access=True)[0]
    assert r["status"] == 200 and r["headers"].get("service-worker-allowed") == "/"
