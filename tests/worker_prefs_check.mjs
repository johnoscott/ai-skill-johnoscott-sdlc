// The artefacts Worker's /_prefs (stars that follow you), against a fake bucket and a fake Access team:
// node tests/worker_prefs_check.mjs <worker.js> <key> <owner-token> <scoped-token>
const [, , path, key, ownerTok, scopedTok] = process.argv;
const worker = (await import(path)).default;
const objects = { "index.html": "root" };
const BUCKET = {
  async get(k) { return k in objects ? { body: objects[k], text: async () => objects[k], httpEtag: '"e"', writeHttpMetadata(h) { h.set("content-type", "text/html"); } } : null; },
  async head(k) { return k in objects ? {} : null; },
  async put(k, v) { objects[k] = v; },
};
const TEAM = "acme.cloudflareaccess.com", AUD = "a".repeat(64);
const env = { SIGNING_KEY: key, BUCKET, ACCESS_TEAM: TEAM, ACCESS_AUD: AUD };
const pair = await crypto.subtle.generateKey({ name: "RSASSA-PKCS1-v1_5", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" }, true, ["sign", "verify"]);
const jwk = { ...(await crypto.subtle.exportKey("jwk", pair.publicKey)), kid: "k1", alg: "RS256" };
globalThis.fetch = async (u) => String(u) === `https://${TEAM}/cdn-cgi/access/certs` ? new Response(JSON.stringify({ keys: [jwk] })) : new Response("", { status: 404 });
const b64u = (b) => Buffer.from(b).toString("base64url");
const jwt = async (claims) => {
  const h = b64u(JSON.stringify({ alg: "RS256", kid: "k1" })), p = b64u(JSON.stringify(claims));
  const sig = await crypto.subtle.sign("RSASSA-PKCS1-v1_5", pair.privateKey, new TextEncoder().encode(`${h}.${p}`));
  return `${h}.${p}.${b64u(sig)}`;
};
const now = Math.floor(Date.now() / 1000);
const alice = { "cf-access-jwt-assertion": await jwt({ aud: [AUD], exp: now + 600, iss: `https://${TEAM}`, email: "Alice@Example.com" }) };
const bob = { "cf-access-jwt-assertion": await jwt({ aud: [AUD], exp: now + 600, iss: `https://${TEAM}`, email: "bob@example.com" }) };
const go = (p, { method = "GET", headers = {}, body } = {}) => worker.fetch(new Request("https://h.example" + p, { method, headers, body }), env);
const put = (headers, stars, extra = {}) => go("/_prefs", { method: "PUT", headers: { "content-type": "application/json", ...headers, ...extra }, body: JSON.stringify({ stars }) });
const read = async (r) => ({ status: r.status, body: r.headers.get("content-type") === "application/json" ? await r.json() : await r.text() });
const out = {};
out.anon = (await go("/_prefs")).status;
out.anon_put = (await put({}, { "g/p/x": { on: true, at: 1 } })).status;
out.alice_empty = await read(await go("/_prefs", { headers: alice }));
out.alice_put = await read(await put(alice, { "g/p/x": { on: true, at: 100 }, "g/p/y": { on: true, at: 100 }, bad: { on: true }, "g/p/z": "nope" }));
// another device: an older star for x is ignored; a later unstar of y wins
out.alice_put2 = await read(await put(alice, { "g/p/x": { on: false, at: 50 }, "g/p/y": { on: false, at: 200 } }));
out.alice_get = await read(await go("/_prefs", { headers: alice }));
out.bob_get = await read(await go("/_prefs", { headers: bob }));
out.owner_link = await read(await go("/_prefs", { headers: { cookie: `sdlc_auth=${ownerTok}` } }));
out.scoped_link = (await go("/_prefs", { headers: { cookie: `sdlc_auth=${scopedTok}` } })).status;
out.share = (await go("/_share/_prefs", { headers: { cookie: `sdlc_share=${scopedTok}` } })).status;
out.cross_origin = (await put(alice, { "g/p/q": { on: true, at: 300 } }, { origin: "https://evil.example" })).status;
out.not_json = (await go("/_prefs", { method: "PUT", headers: alice, body: "{" })).status;
out.too_big = (await go("/_prefs", { method: "PUT", headers: alice, body: "x".repeat(300 * 1024) })).status;
out.delete = (await go("/_prefs", { method: "DELETE", headers: alice })).status;
out.keys = Object.keys(objects).filter((k) => k.startsWith("_prefs/"));
out.raw_file = (await go("/" + out.keys[0], { headers: alice })).status;  // never served as a file
out.post_elsewhere = (await go("/index.html", { method: "PUT", headers: alice, body: "x" })).status;
out.file_has_email = Object.entries(objects).some(([k, v]) => k.startsWith("_prefs/") && /alice/i.test(k + v));
console.log(JSON.stringify(out));
