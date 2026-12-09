// Runs the artefacts Worker against a folder bucket, for pytest: node tests/worker_run.mjs <bucket folder> <key>, with a
// JSON list of requests on stdin ({path, method, cookie, headers, body}); prints one result each ({status, headers, body}).
import { folderBucket } from "../tools/r2_folder.mjs";

const [, , root, key] = process.argv;
const worker = (await import(new URL("../src/scripts/artefacts_worker/index.js", import.meta.url))).default;
const env = { SIGNING_KEY: key, BUCKET: folderBucket(root) };
// FAKE_ACCESS=1: a stand-in Cloudflare Access team, with the owner's application and the people shares' (025); a
// request's `access: {app: "owner"|"people", email}` carries a token for it, as Access's header would
let jwtFor = null;
if (process.env.FAKE_ACCESS) {
  const TEAM = "acme.cloudflareaccess.com", AUDS = { owner: "o".repeat(64), people: "p".repeat(64) };
  Object.assign(env, { ACCESS_TEAM: TEAM, ACCESS_AUD: AUDS.owner, ACCESS_SHARE_AUD: AUDS.people });
  if (process.env.OWNER_EMAILS) env.OWNER_EMAILS = process.env.OWNER_EMAILS;
  const pair = await crypto.subtle.generateKey({ name: "RSASSA-PKCS1-v1_5", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" }, true, ["sign", "verify"]);
  const jwk = { ...(await crypto.subtle.exportKey("jwk", pair.publicKey)), kid: "k1", alg: "RS256" };
  globalThis.fetch = async (u) => String(u) === `https://${TEAM}/cdn-cgi/access/certs` ? new Response(JSON.stringify({ keys: [jwk] })) : new Response("", { status: 404 });
  const b64u = (b) => Buffer.from(b).toString("base64url");
  jwtFor = async ({ app, email }) => {
    const h = b64u(JSON.stringify({ alg: "RS256", kid: "k1" }));
    const p = b64u(JSON.stringify({ aud: [AUDS[app]], exp: Math.floor(Date.now() / 1000) + 600, iss: `https://${TEAM}`, email }));
    const sig = await crypto.subtle.sign("RSASSA-PKCS1-v1_5", pair.privateKey, new TextEncoder().encode(`${h}.${p}`));
    return `${h}.${p}.${b64u(sig)}`;
  };
}
let raw = "";
for await (const c of process.stdin) raw += c;
const out = [];
for (const q of JSON.parse(raw)) {
  const headers = { ...(q.headers || {}) };
  if (q.cookie) headers.cookie = q.cookie;
  if (q.access && jwtFor) headers["cf-access-jwt-assertion"] = await jwtFor(q.access);
  const waits = [];
  const r = await worker.fetch(new Request("https://h.example" + q.path, { method: q.method || "GET", headers, body: q.body }), env,
    { waitUntil: (p) => waits.push(p) });
  await Promise.allSettled(waits);
  const h = {};
  r.headers.forEach((v, k) => { h[k] = v; });
  out.push({ status: r.status, headers: h, body: r.body ? await r.text() : "" });
}
console.log(JSON.stringify(out));
