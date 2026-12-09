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


# ---- the CLI (phase 2)
import yaml  # noqa: E402

from test_artefacts import art, commit, env  # noqa: E402,F401  (env is a fixture)
from test_artefacts_lifecycle import seed  # noqa: E402


def push_on(tmp: Path) -> None:
    p = tmp / "user" / "artefacts.yaml"
    cfg = yaml.safe_load(p.read_text())
    cfg["targets"]["local"]["push"] = True
    p.write_text(yaml.safe_dump(cfg))


def outbox(bucket: Path) -> list[dict]:
    d = bucket / "_push" / "outbox"
    return [json.loads(f.read_text()) for f in sorted(d.glob("*.json"))] if d.is_dir() else []


def three(env_):
    r, bucket = env_
    r = seed(r)
    art.adopt(r, ["docs/rollout.md", "docs/architecture.pdf", "docs/site"], None, False, False)
    commit(r.root, "register")
    return r, bucket


def test_nothing_is_queued_without_push(env):  # noqa: F811
    r, bucket = three(env)
    assert art.main(["-C", str(r.root), "--json", "publish", "--all"]) == 0
    assert outbox(bucket) == []


def test_one_command_queues_one_file_and_says_so(env, tmp_path, capsys):  # noqa: F811
    push_on(tmp_path)
    r, bucket = three(env)
    capsys.readouterr()
    assert art.main(["-C", str(r.root), "--json", "publish", "--all"]) == 0
    out = json.loads(capsys.readouterr().out)
    files = outbox(bucket)
    assert len(files) == 1 and [e["action"] for e in files[0]["events"]] == ["published"] * 3
    assert out["push"].startswith("3 events queued")


@needs_node
def test_publish_all_gives_one_summary_push_end_to_end(env, tmp_path):  # noqa: F811
    push_on(tmp_path)
    r, bucket = three(env)
    art.main(["-C", str(r.root), "--json", "publish", "--all"])
    res = json.loads(subprocess.run([NODE, str(CHECK), str(bucket), "send"], capture_output=True, text=True, check=True).stdout)
    assert res["run"]["sent"] == 1 and len(res["got"]) == 1
    n = res["got"][0]["notification"]
    assert n["title"] == "3 published" and n["navigate"].endswith("/acme/widget-app/_/?view=feed")
    assert outbox(bucket) == []


def test_a_publish_still_succeeds_when_the_push_cant_be_queued(env, tmp_path, capsys, monkeypatch):  # noqa: F811
    push_on(tmp_path)
    r, bucket = three(env)
    real = art.DirBackend.put

    def put(self, key, data, ctype):
        if key.startswith("_push/"):
            raise OSError("disk full")
        return real(self, key, data, ctype)

    monkeypatch.setattr(art.DirBackend, "put", put)
    capsys.readouterr()
    assert art.main(["-C", str(r.root), "--json", "publish", "rollout"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["push"].startswith("not queued for banners") and "disk full" in out["push"]
    assert (bucket / "acme" / "widget-app" / "rollout" / "index.html").is_file()


def _live(tmp_path, monkeypatch, push=False):
    cfg = tmp_path / "artefacts.yaml"
    cfg.write_text("targets:\n  live:\n    backend: cloudflare-r2\n    bucket: arts\n    host: arts.example.com\n"
                   f"    sso: {{team: t.cloudflareaccess.com, aud: abc}}\n    push: {str(push).lower()}\ndefault: live\n")
    monkeypatch.setenv("SDLC_ARTEFACTS_CONFIG", str(cfg))
    configs = []

    def run(*a, **k):
        if a[:2] == ("wrangler", "deploy"):
            configs.append(json.loads(Path(a[3]).read_text()))
        return subprocess.CompletedProcess(a, 0, "", "")

    monkeypatch.setattr(art, "run", run)
    monkeypatch.setattr(art, "wrangler_ok", lambda: (True, "ok"))
    return cfg, configs


def test_setup_push_says_what_first_then_deploys_the_minute_schedule(tmp_path, monkeypatch):
    cfg, configs = _live(tmp_path, monkeypatch)
    out = art.setup_step("push", None, False)
    assert "every minute" in out["would_run"] and out["next"].startswith("confirm") and not configs
    out = art.setup_step("push", None, True)
    assert out["ok"] and configs[-1]["triggers"] == {"crons": ["* * * * *"]} and configs[-1]["vars"]["HOST"] == "arts.example.com"
    assert configs[-1]["vars"]["ACCESS_AUD"] == "abc"
    assert yaml.safe_load(cfg.read_text())["targets"]["live"]["push"] is True
    art.setup_step("push", None, True, off=True)
    assert configs[-1]["triggers"] == {"crons": []} and "HOST" not in configs[-1].get("vars", {})


def test_redeploying_the_worker_keeps_the_push_schedule(tmp_path, monkeypatch):
    _cfg, configs = _live(tmp_path, monkeypatch, push=True)
    art.worker(yes=True)
    assert configs[-1]["triggers"] == {"crons": ["* * * * *"]}


def test_push_status_lists_devices_by_label_never_their_address(env):  # noqa: F811
    _r, bucket = env
    (bucket / "_push").mkdir(parents=True)
    (bucket / "_push" / "subs.json").write_text(json.dumps({"v": 1, "devices": {"ab12": {
        "endpoint": "https://web.push.apple.com/SECRET", "keys": {}, "label": "iPhone", "only": "publishes"}}}))
    out = art.push_status()
    assert out["devices"][0]["label"] == "iPhone" and out["devices"][0]["only"] == "publishes"
    assert "SECRET" not in json.dumps(out) and out["push"] is False and "setup push" in out["next"]
