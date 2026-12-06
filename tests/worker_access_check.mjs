// Runs the artefacts Worker with Cloudflare Access on, against a fake bucket and a fake team key set:
// node tests/worker_access_check.mjs <worker.js> <key> <token-scoped>
const [, , path, key, scoped] = process.argv;
const worker = (await import(path)).default;
const objects = { "index.html": "root", "g/p/x/index.html": "x", "g/p/y/index.html": "y", "_viewer/app.js": "js" };
const BUCKET = {
  async get(k) { return k in objects ? { body: objects[k], httpEtag: '"e"', writeHttpMetadata(h) { h.set("content-type", "text/html"); } } : null; },
  async head(k) { return k in objects ? {} : null; },
};
const TEAM = "acme.cloudflareaccess.com", AUD = "a".repeat(64);
const env = { SIGNING_KEY: key, BUCKET, ACCESS_TEAM: TEAM, ACCESS_AUD: AUD };
// the team's key pair; the Worker fetches the public half from /cdn-cgi/access/certs
const pair = await crypto.subtle.generateKey({ name: "RSASSA-PKCS1-v1_5", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" }, true, ["sign", "verify"]);
const other = await crypto.subtle.generateKey({ name: "RSASSA-PKCS1-v1_5", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" }, true, ["sign", "verify"]);
const jwk = { ...(await crypto.subtle.exportKey("jwk", pair.publicKey)), kid: "k1", alg: "RS256" };
let fetched = 0;
globalThis.fetch = async (u) => { fetched++; return String(u) === `https://${TEAM}/cdn-cgi/access/certs` ? new Response(JSON.stringify({ keys: [jwk] })) : new Response("", { status: 404 }); };
const b64u = (b) => Buffer.from(b).toString("base64url");
const jwt = async (claims, signer = pair.privateKey, kid = "k1") => {
  const h = b64u(JSON.stringify({ alg: "RS256", kid })), p = b64u(JSON.stringify(claims));
  const sig = await crypto.subtle.sign("RSASSA-PKCS1-v1_5", signer, new TextEncoder().encode(`${h}.${p}`));
  return `${h}.${p}.${b64u(sig)}`;
};
const now = Math.floor(Date.now() / 1000);
const good = await jwt({ aud: [AUD], exp: now + 600, iss: `https://${TEAM}`, email: "owner@example.com" });
const go = async (p, headers = {}) => worker.fetch(new Request("https://h.example" + p, { headers }), env);
const out = {};
out.anon = (await go("/")).status;
out.access_root = (await go("/", { "cf-access-jwt-assertion": good })).status;
out.access_y = (await go("/g/p/y/", { "cf-access-jwt-assertion": good })).status;
out.access_cookie = (await go("/g/p/x/", { cookie: `CF_Authorization=${good}` })).status;
out.wrong_aud = (await go("/", { "cf-access-jwt-assertion": await jwt({ aud: ["b".repeat(64)], exp: now + 600, iss: `https://${TEAM}` }) })).status;
out.expired = (await go("/", { "cf-access-jwt-assertion": await jwt({ aud: [AUD], exp: now - 5, iss: `https://${TEAM}` }) })).status;
out.forged = (await go("/", { "cf-access-jwt-assertion": await jwt({ aud: [AUD], exp: now + 600, iss: `https://${TEAM}` }, other.privateKey) })).status;
out.wrong_iss = (await go("/", { "cf-access-jwt-assertion": await jwt({ aud: [AUD], exp: now + 600, iss: "https://evil.cloudflareaccess.com" }) })).status;
out.certs_fetched = fetched;
// share links: /_share/<scope>/?t= sets a cookie for /_share only and serves just that scope
const s = await go("/_share/g/p/x/?t=" + scoped);
out.share_set = [s.status, s.headers.get("location"), /Path=\/_share/.test(s.headers.get("set-cookie") || "")];
const sc = (s.headers.get("set-cookie") || "").split(";")[0];
out.share_x = (await go("/_share/g/p/x/", { cookie: sc })).status;
out.share_x_body = await (await go("/_share/g/p/x/", { cookie: sc })).text();
out.share_viewer = (await go("/_share/_viewer/app.js", { cookie: sc })).status;
out.share_y = (await go("/_share/g/p/y/", { cookie: sc })).status;
out.share_main = (await go("/g/p/x/", { cookie: sc })).status;  // the share cookie is no use outside /_share
out.share_anon = (await go("/_share/g/p/x/")).status;
out.share_bad = (await go("/_share/g/p/x/?t=" + scoped.slice(0, -2) + "xx")).status;
console.log(JSON.stringify(out));
