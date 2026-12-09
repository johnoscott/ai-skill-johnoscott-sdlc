// Checks for the Worker's Web Push (024), for pytest: node tests/push_run.mjs <bucket folder>. Prints one JSON object.
import { folderBucket } from "../tools/r2_folder.mjs";
import { encrypt, payloadFor, runOutbox, vapid, vapidAuth, pushHostOk, OUTBOX, SUBS_KEY } from "../src/scripts/artefacts_worker/push.js";

const enc = new TextEncoder(), dec = new TextDecoder();
const b64u = (b) => Buffer.from(b).toString("base64url"), unb = (s) => new Uint8Array(Buffer.from(s, "base64url"));
const out = {};
const SEND = process.argv[3] === "send";  // the CLI's outbox → the minute's run → a device, end to end

// RFC 8291 appendix A: the worked example, byte for byte
const A = { plain: "When I grow up, I want to be a watermelon", asPriv: "yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw",
  asPub: "BP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A8",
  uaPub: "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4", auth: "BTBZMqHH6r4Tts7J_aSIgg",
  salt: "DGv6ra1nlYgDCS1FRnbzlw",
  want: "DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN" };
const got = await encrypt({ keys: { p256dh: A.uaPub, auth: A.auth } }, enc.encode(A.plain), { salt: unb(A.salt), eph: { d: A.asPriv, publicRaw: unb(A.asPub) } });
out.rfc8291 = b64u(got) === A.want;

// a browser's side: decrypt what the Worker sends
async function hkdf(salt, ikm, info, n) {
  const k = await crypto.subtle.importKey("raw", ikm, "HKDF", false, ["deriveBits"]);
  return new Uint8Array(await crypto.subtle.deriveBits({ name: "HKDF", hash: "SHA-256", salt, info }, k, n * 8));
}
const cat = (...p) => { const o = new Uint8Array(p.reduce((n, x) => n + x.length, 0)); let i = 0; for (const x of p) { o.set(x, i); i += x.length; } return o; };
async function browser() {
  const pair = await crypto.subtle.generateKey({ name: "ECDH", namedCurve: "P-256" }, true, ["deriveBits"]);
  const pub = new Uint8Array(await crypto.subtle.exportKey("raw", pair.publicKey)), auth = crypto.getRandomValues(new Uint8Array(16));
  return { pair, sub: { p256dh: b64u(pub), auth: b64u(auth) }, pub, auth,
    async open(body) {
      const salt = body.slice(0, 16), idlen = body[20], eph = body.slice(21, 21 + idlen), sealed = body.slice(21 + idlen);
      const k = await crypto.subtle.importKey("raw", eph, { name: "ECDH", namedCurve: "P-256" }, false, []);
      const ecdh = new Uint8Array(await crypto.subtle.deriveBits({ name: "ECDH", public: k }, pair.privateKey, 256));
      const ikm = await hkdf(auth, ecdh, cat(enc.encode("WebPush: info\0"), pub, eph), 32);
      const cek = await hkdf(salt, ikm, enc.encode("Content-Encoding: aes128gcm\0"), 16), nonce = await hkdf(salt, ikm, enc.encode("Content-Encoding: nonce\0"), 12);
      const key = await crypto.subtle.importKey("raw", cek, "AES-GCM", false, ["decrypt"]);
      const plain = new Uint8Array(await crypto.subtle.decrypt({ name: "AES-GCM", iv: nonce }, key, sealed));
      return JSON.parse(dec.decode(plain.slice(0, plain.lastIndexOf(2))));
    } };
}

const env = { BUCKET: folderBucket(process.argv[2]), HOST: "h.example" };
if (SEND) {
  const dev = await browser(), got = [];
  await env.BUCKET.put(SUBS_KEY, JSON.stringify({ v: 1, devices: { d1: { endpoint: "https://web.push.apple.com/one", keys: dev.sub, label: "Mac" } } }));
  const run = await runOutbox(env, "https://h.example", async (url, init) => { got.push(await dev.open(new Uint8Array(init.body))); return new Response("", { status: 201 }); });
  console.log(JSON.stringify({ run, got }));
  process.exit(0);
}
const v = await vapid(env), v2 = await vapid(env);
out.vapid_kept = v.public === v2.public && unb(v.public).length === 65;

// the VAPID header verifies with the public key, for the push service's origin
const hdr = await vapidAuth(v, "https://web.push.apple.com/abc", "https://h.example");
const [, jwt, k] = hdr.match(/^vapid t=([^,]+), k=(.+)$/);
const [h, p, s] = jwt.split(".");
const pubKey = await crypto.subtle.importKey("raw", unb(k), { name: "ECDSA", namedCurve: "P-256" }, false, ["verify"]);
out.vapid_ok = await crypto.subtle.verify({ name: "ECDSA", hash: "SHA-256" }, pubKey, unb(s), enc.encode(`${h}.${p}`));
out.vapid_claims = JSON.parse(dec.decode(unb(p)));

out.hosts = ["https://fcm.googleapis.com/fcm/send/x", "https://web.push.apple.com/x", "https://updates.push.services.mozilla.com/wpush/v2/x",
  "https://evil.example/x", "http://web.push.apple.com/x", "https://push.apple.com.evil.example/x"].map(pushHostOk);

// payloads
const ev = (action, title, address, extra = {}) => ({ at: "2026-12-09T01:00:00Z", action, address, id: address.split("/").pop(), title, commit: "abc", ...extra });
out.one = payloadFor([ev("published", "Rollout", "acme/app/rollout", { version: 2, subject: "fix the dates", author: "Jo" })], "https://h.example");
out.many = payloadFor([ev("published", "A", "acme/app/a"), ev("published", "B", "acme/app/x/b"), ev("moved", "C", "acme/app/c"), ev("deleted", "D", "acme/app/d")], "https://h.example");

// the minute's run: three devices (all, publishes only, gone), two outbox files with a repeat, one stale
const devs = [await browser(), await browser(), await browser()];
await env.BUCKET.put(SUBS_KEY, JSON.stringify({ v: 1, devices: {
  d1: { endpoint: "https://web.push.apple.com/one", keys: devs[0].sub, label: "iPhone", only: "all" },
  d2: { endpoint: "https://fcm.googleapis.com/fcm/send/two", keys: devs[1].sub, label: "Mac", only: "publishes" },
  d3: { endpoint: "https://web.push.apple.com/gone", keys: devs[2].sub, label: "old" } } }));
const now = new Date().toISOString();
await env.BUCKET.put(`${OUTBOX}0001-a.json`, JSON.stringify({ v: 1, at: now, events: [ev("moved", "C", "acme/app/c")] }));
await env.BUCKET.put(`${OUTBOX}0002-b.json`, JSON.stringify({ v: 1, at: now, events: [ev("moved", "C", "acme/app/c")] }));
await env.BUCKET.put(`${OUTBOX}0000-old.json`, JSON.stringify({ v: 1, at: "2020-01-01T00:00:00Z", events: [ev("published", "Old", "acme/app/old")] }));
const posts = [];
const fakeFetch = async (url, init) => {
  posts.push({ url, headers: init.headers });
  if (url.endsWith("/gone")) return new Response("", { status: 410 });
  const i = url.endsWith("/one") ? 0 : 1;
  posts[posts.length - 1].payload = await devs[i].open(new Uint8Array(init.body));
  return new Response("", { status: 201 });
};
out.run = await runOutbox(env, "https://h.example", fakeFetch);
out.posts = posts.map((x) => ({ url: x.url, enc: x.headers["content-encoding"], ttl: x.headers.ttl, auth: x.headers.authorization.startsWith("vapid t="), title: x.payload && x.payload.notification.title }));
out.devices_after = Object.keys(JSON.parse(await (await env.BUCKET.get(SUBS_KEY)).text()).devices).sort();
out.outbox_after = (await env.BUCKET.list({ prefix: OUTBOX })).objects.length;
out.again = await runOutbox(env, "https://h.example", fakeFetch);
console.log(JSON.stringify(out));
