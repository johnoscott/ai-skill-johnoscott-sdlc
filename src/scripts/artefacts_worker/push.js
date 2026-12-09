// Web Push (024): banners for new feed events with the viewer closed, on the Mac and on iPhone/iPad (a Home Screen
// app). The CLI never talks to a push service: after a command it writes the events it recorded to an outbox in the
// bucket (_push/outbox/<stamp>-<rand>.json), and this Worker's minute cron sends them, encrypted (RFC 8291,
// aes128gcm) and signed (VAPID, RFC 8292), to every device the owner turned banners on for.
//
// * Kept in the bucket, never served as files: _push/vapid.json (the key pair, made here on first use),
//   _push/subs.json (the devices), _push/outbox/*.json, _push/state.json (what the last run sent).
// * Routes, the owner only (as /_owner): GET /_push (the public key and the devices), POST /_push (add or update this
//   device: {subscription, label, only}), DELETE /_push?id= (remove one), POST /_push/test ({id}: one push now).
//   Writes need a same-site Origin, JSON and x-sdlc-owner: 1.
// * The payload is Apple's Declarative Web Push JSON for every browser: on iOS 18.4+ the banner shows even if the
//   service worker fails (a push that shows nothing loses the permission); elsewhere the viewer's sw.js reads it.
// * A device the push service calls gone (404 or 410) is removed. One push per device per run: a single event, or a
//   summary ("3 published, 1 moved") when there are more.
import { enc, b64u, unb64u } from "./auth.js";
import { ownerWho } from "./owner.js";

export const VAPID_KEY = "_push/vapid.json", SUBS_KEY = "_push/subs.json", OUTBOX = "_push/outbox/", STATE_KEY = "_push/state.json";
const MAX_DEVICES = 20, MAX_FILES = 10, OUTBOX_MAX_AGE = 86400e3, PUSH_TTL = 86400;
// the hosts browsers' push services live on: a subscription anywhere else is refused (the Worker would post to it)
const PUSH_HOSTS = [/^fcm\.googleapis\.com$/, /(^|\.)push\.apple\.com$/, /^updates\.push\.services\.mozilla\.com$/, /(^|\.)notify\.windows\.com$/];
export const pushHostOk = (endpoint) => {
  try { const u = new URL(endpoint); return u.protocol === "https:" && PUSH_HOSTS.some((re) => re.test(u.hostname)); } catch { return false; }
};
const json = (status, body) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
const cat = (...parts) => { const out = new Uint8Array(parts.reduce((n, p) => n + p.length, 0)); let i = 0; for (const p of parts) { out.set(p, i); i += p.length; } return out; };
// VAPID's subject: the site (an https URL); a local run (http) names a stand-in, which push services accept
const subjectOf = (env, origin) => env.VAPID_SUBJECT || (origin.startsWith("https:") ? origin : "https://localhost");
const u8 = (b) => (b instanceof Uint8Array ? b : new Uint8Array(b));

async function readJSON(env, key) {
  const o = await env.BUCKET.get(key);
  if (!o) return null;
  try { return JSON.parse(await o.text()); } catch { return null; }
}
const put = (env, key, v) => env.BUCKET.put(key, JSON.stringify(v), { httpMetadata: { contentType: "application/json" } });

// ---- keys
const rawPublic = async (pub) => u8(await crypto.subtle.exportKey("raw", pub));  // 65 bytes: 04 || x || y
export async function vapid(env) {
  let v = await readJSON(env, VAPID_KEY);
  if (!v || !v.private || !v.public) {
    const pair = await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign", "verify"]);
    v = { v: 1, created: new Date().toISOString(), private: await crypto.subtle.exportKey("jwk", pair.privateKey),
      public: b64u(await rawPublic(pair.publicKey)) };
    await put(env, VAPID_KEY, v);
  }
  return v;
}
const signKey = (jwk) => crypto.subtle.importKey("jwk", jwk, { name: "ECDSA", namedCurve: "P-256" }, false, ["sign"]);

// VAPID (RFC 8292): an ES256 JWT for the push service's origin
export async function vapidAuth(v, endpoint, subject) {
  const aud = new URL(endpoint).origin;
  const head = b64u(enc.encode(JSON.stringify({ typ: "JWT", alg: "ES256" })));
  const body = b64u(enc.encode(JSON.stringify({ aud, exp: Math.floor(Date.now() / 1000) + 12 * 3600, sub: subject })));
  const sig = await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, await signKey(v.private), enc.encode(`${head}.${body}`));
  return `vapid t=${head}.${body}.${b64u(sig)}, k=${v.public}`;
}

// ---- RFC 8291 message encryption (aes128gcm, one record). `fixed` ({salt, eph: {privateJwk, publicRaw}}) is for the
// RFC's test vector only.
async function hkdf(salt, ikm, info, bytes) {
  const k = await crypto.subtle.importKey("raw", ikm, "HKDF", false, ["deriveBits"]);
  return u8(await crypto.subtle.deriveBits({ name: "HKDF", hash: "SHA-256", salt, info }, k, bytes * 8));
}
function p256Jwk(raw, d) {
  const x = b64u(raw.slice(1, 33)), y = b64u(raw.slice(33, 65));
  return { kty: "EC", crv: "P-256", x, y, ...(d ? { d } : {}), ext: true };
}
export async function encrypt(sub, plaintext, fixed = null) {
  const uaPublic = unb64u(sub.keys.p256dh), auth = unb64u(sub.keys.auth);
  let ephPriv, ephPublic;
  if (fixed) {
    ephPublic = fixed.eph.publicRaw;
    ephPriv = await crypto.subtle.importKey("jwk", p256Jwk(ephPublic, fixed.eph.d), { name: "ECDH", namedCurve: "P-256" }, false, ["deriveBits"]);
  } else {
    const pair = await crypto.subtle.generateKey({ name: "ECDH", namedCurve: "P-256" }, true, ["deriveBits"]);
    ephPriv = pair.privateKey; ephPublic = await rawPublic(pair.publicKey);
  }
  const uaKey = await crypto.subtle.importKey("raw", uaPublic, { name: "ECDH", namedCurve: "P-256" }, false, []);
  const ecdh = u8(await crypto.subtle.deriveBits({ name: "ECDH", public: uaKey }, ephPriv, 256));
  const ikm = await hkdf(auth, ecdh, cat(enc.encode("WebPush: info\0"), uaPublic, ephPublic), 32);
  const salt = fixed ? fixed.salt : crypto.getRandomValues(new Uint8Array(16));
  const cek = await hkdf(salt, ikm, enc.encode("Content-Encoding: aes128gcm\0"), 16);
  const nonce = await hkdf(salt, ikm, enc.encode("Content-Encoding: nonce\0"), 12);
  const key = await crypto.subtle.importKey("raw", cek, "AES-GCM", false, ["encrypt"]);
  const sealed = u8(await crypto.subtle.encrypt({ name: "AES-GCM", iv: nonce }, key, cat(u8(plaintext), new Uint8Array([2]))));
  const head = new Uint8Array(21);
  head.set(salt, 0);
  new DataView(head.buffer).setUint32(16, 4096);
  head[20] = ephPublic.length;
  return cat(head, ephPublic, sealed);
}

export async function sendPush(env, v, dev, payload, subject, fetchFn = fetch) {
  const body = await encrypt(dev, enc.encode(JSON.stringify(payload)));
  const r = await fetchFn(dev.endpoint, { method: "POST", body, headers: { authorization: await vapidAuth(v, dev.endpoint, subject),
    "content-encoding": "aes128gcm", "content-type": "application/octet-stream", ttl: String(PUSH_TTL), urgency: "normal",
    ...(payload.notification && payload.notification.tag ? { topic: topicOf(payload.notification.tag) } : {}) } });
  return r.status;
}
// Topic: at most 32 URL-safe characters; a newer push with the same one replaces an undelivered older one
const topicOf = (tag) => b64u(enc.encode(tag)).slice(0, 32);

// ---- what a push says
const LABELS = { published: "Published", republished: "Back online", "rolled-back": "Rolled back", restored: "Restored", moved: "Moved",
  retagged: "Tags changed", described: "Described", unpublished: "Unpublished", deleted: "Deleted" };
const PUBLISHES = new Set(["published", "republished", "rolled-back"]);
export const evKey = (e) => `${e.address}|${e.action}|${e.at}|${e.commit || ""}`;
const nodeOf = (addr) => String(addr || "").split("/").slice(0, -1).join("/");
const cut = (s, n) => (String(s || "").length > n ? String(s).slice(0, n - 1) + "…" : String(s || ""));
function feedUrl(origin, node, ev) {
  const q = new URLSearchParams({ view: "feed", ...(ev ? { ev } : {}) });
  return `${origin}/${node ? node + "/" : ""}_/?${q}`;
}
export function payloadFor(events, origin) {
  if (events.length === 1) {
    const e = events[0];
    return { web_push: 8030, mutable: true,
      notification: { title: cut(`${LABELS[e.action] || e.action}: ${e.title || e.id || e.address}`, 120),
        body: cut([e.version ? `v${e.version}` : "", e.subject || e.location || "", e.author ? `by ${e.author}` : ""].filter(Boolean).join(" · "), 200),
        navigate: feedUrl(origin, nodeOf(e.address), evKey(e)), tag: cut(evKey(e), 200) },
      sdlc: { ev: evKey(e), thumb: (e.thumbs && e.thumbs.s) || e.thumb || "" } };  // the small size: a banner icon
  }
  const counts = {};
  for (const e of events) counts[LABELS[e.action] || e.action] = (counts[LABELS[e.action] || e.action] || 0) + 1;
  const title = Object.entries(counts).map(([k, n]) => `${n} ${k.toLowerCase()}`).join(", ");
  const names = events.slice(0, 3).map((e) => e.title || e.id || e.address);
  // the deepest node every event shares, so the Feed opens where they all are
  const parts = events.map((e) => nodeOf(e.address).split("/"));
  const common = parts[0].filter((p, i) => parts.every((x) => x[i] === p)).join("/");
  return { web_push: 8030, mutable: true,
    notification: { title: cut(title, 120), body: cut(names.join(", ") + (events.length > 3 ? ` and ${events.length - 3} more` : ""), 200),
      navigate: feedUrl(origin, common, null), tag: "batch" },
    sdlc: { count: events.length } };
}

// ---- the minute's run: the outbox to every device
export async function runOutbox(env, origin, fetchFn = fetch) {
  const listed = await env.BUCKET.list({ prefix: OUTBOX });
  const files = (listed.objects || []).map((o) => o.key).sort().slice(0, MAX_FILES);
  if (!files.length) return { sent: 0, files: 0 };
  const events = [], seen = new Set(), now = Date.now();
  for (const k of files) {
    const doc = await readJSON(env, k);
    await env.BUCKET.delete(k);  // taken: a failed send isn't retried, so a bad file can't jam the outbox
    if (!doc || !Array.isArray(doc.events) || now - Date.parse(doc.at || 0) > OUTBOX_MAX_AGE) continue;
    for (const e of doc.events) { const k2 = evKey(e); if (!seen.has(k2)) { seen.add(k2); events.push(e); } }
  }
  const subs = (await readJSON(env, SUBS_KEY)) || { v: 1, devices: {} };
  const devices = Object.entries(subs.devices || {}).slice(0, MAX_DEVICES);
  if (!events.length || !devices.length) return { sent: 0, files: files.length, events: events.length };
  const v = await vapid(env), subject = subjectOf(env, origin), results = {};
  let changed = false, sent = 0;
  for (const [id, dev] of devices) {
    const mine = dev.only === "publishes" ? events.filter((e) => PUBLISHES.has(e.action)) : events;
    if (!mine.length) continue;
    let status = 0;
    try { status = await sendPush(env, v, dev, payloadFor(mine, origin), subject, fetchFn); } catch { status = -1; }
    results[id] = status;
    if (status === 404 || status === 410) { delete subs.devices[id]; changed = true; continue; }
    dev.last_status = status; dev.last_at = new Date().toISOString(); changed = true;
    if (status >= 200 && status < 300) sent++;
  }
  if (changed) await put(env, SUBS_KEY, subs);
  await put(env, STATE_KEY, { v: 1, last_sent: new Date().toISOString(), events: events.length, results });
  return { sent, files: files.length, events: events.length, results };
}

// ---- the owner's routes
async function deviceId(endpoint) {
  const h = u8(await crypto.subtle.digest("SHA-256", enc.encode(endpoint)));
  return [...h.slice(0, 8)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
const shown = (id, d) => ({ id, label: d.label || "", only: d.only || "all", created: d.created || null, seen: d.seen || null,
  last_status: d.last_status || null, last_at: d.last_at || null });

export async function pushRoute(env, request, url, rest) {
  const who = await ownerWho(env, request);
  if (!who) return json(401, { error: "the owner only" });
  const m = request.method;
  if (m !== "GET" && m !== "HEAD") {
    if (request.headers.get("origin") !== url.origin) return json(403, { error: "same site only" });
    if (!(request.headers.get("content-type") || "").includes("application/json")) return json(415, { error: "JSON only" });
    if (request.headers.get("x-sdlc-owner") !== "1") return json(403, { error: "missing x-sdlc-owner" });
  }
  const subs = (await readJSON(env, SUBS_KEY)) || { v: 1, devices: {} };
  subs.devices = subs.devices || {};
  if (rest === "" && m === "GET") {
    const v = await vapid(env), state = (await readJSON(env, STATE_KEY)) || {};
    return json(200, { on: !!env.HOST, key: v.public, devices: Object.entries(subs.devices).map(([id, d]) => shown(id, d)), last_sent: state.last_sent || null });
  }
  let body = {};
  if (m === "POST" || m === "DELETE") {
    const raw = await request.text();
    if (raw.length > 16 * 1024) return json(413, { error: "too large" });
    if (raw) { try { body = JSON.parse(raw) || {}; } catch { return json(400, { error: "not JSON" }); } }
  }
  if (rest === "" && m === "POST") {
    const s = body.subscription || {};
    if (!pushHostOk(s.endpoint) || !s.keys || typeof s.keys.p256dh !== "string" || typeof s.keys.auth !== "string") {
      return json(400, { error: "a push subscription from a browser's push service" });
    }
    try { if (unb64u(s.keys.p256dh).length !== 65 || unb64u(s.keys.auth).length !== 16) throw new Error(); } catch { return json(400, { error: "bad keys" }); }
    const id = await deviceId(s.endpoint), have = subs.devices[id];
    if (!have && Object.keys(subs.devices).length >= MAX_DEVICES) return json(409, { error: `at most ${MAX_DEVICES} devices: remove one first` });
    subs.devices[id] = { endpoint: s.endpoint, keys: { p256dh: s.keys.p256dh, auth: s.keys.auth }, label: String(body.label || (have && have.label) || "a device").slice(0, 80),
      only: body.only === "publishes" ? "publishes" : body.only === "all" ? "all" : (have && have.only) || "all",
      created: (have && have.created) || new Date().toISOString(), seen: new Date().toISOString(),
      last_status: have ? have.last_status : null, last_at: have ? have.last_at : null };
    await put(env, SUBS_KEY, subs);
    return json(200, { id, device: shown(id, subs.devices[id]) });
  }
  if (rest === "" && m === "DELETE") {
    const id = url.searchParams.get("id") || body.id;
    if (!id || !subs.devices[id]) return json(404, { error: "no such device" });
    delete subs.devices[id];
    await put(env, SUBS_KEY, subs);
    return json(200, { id, removed: true });
  }
  if (rest === "test" && m === "POST") {
    const dev = subs.devices[body.id];
    if (!dev) return json(404, { error: "no such device" });
    const payload = { web_push: 8030, mutable: true, notification: { title: "Test banner", body: "Banners from the artefacts site reach this device.",
      navigate: feedUrl(url.origin, "", null), tag: "test" }, sdlc: { test: true } };
    const status = await sendPush(env, await vapid(env), dev, payload, subjectOf(env, url.origin));
    if (status === 404 || status === 410) { delete subs.devices[body.id]; await put(env, SUBS_KEY, subs); }
    return json(status >= 200 && status < 300 ? 200 : 502, { id: body.id, status });
  }
  return json(405, { error: "not here" });
}
