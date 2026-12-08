// Runs the real artefacts Worker on localhost against a folder bucket, so share links can be tried in a browser
// with nothing published: node tools/worker_dev.mjs <bucket folder> <port> (SIGNING_KEY from the environment).
// `make dev-share` sets it up. Access is off here: you're the owner through a signin link (it prints one).
import { createServer } from "node:http";
import { folderBucket } from "./r2_folder.mjs";

const [, , root, port = "8796"] = process.argv;
const worker = (await import(new URL("../src/scripts/artefacts_worker/index.js", import.meta.url))).default;
const env = { SIGNING_KEY: process.env.SIGNING_KEY, BUCKET: folderBucket(root) };
if (!env.SIGNING_KEY) { console.error("SIGNING_KEY isn't set"); process.exit(2); }
// Web Push (024) locally: the Worker's minute cron, run here every minute (`make share` queues to the preview's outbox)
Object.assign(env, { HOST: `localhost:${port}`, ORIGIN: `http://localhost:${port}` });
setInterval(() => { const waits = []; worker.scheduled({ cron: "* * * * *" }, env, { waitUntil: (p) => waits.push(p) });
  Promise.allSettled(waits); }, 60000);

// People shares (025) locally: a stand-in for Cloudflare Access on /_for, in this tool only (never in the Worker).
// /_for without a sign-in shows a local page asking for an email (no code is sent); with one, each /_for request
// carries a signed token for the people shares' application, as Access's header would, and the real Worker checks it.
const TEAM = "dev-access.localhost", PEOPLE_AUD = "dev-people-shares";
Object.assign(env, { ACCESS_TEAM: TEAM, ACCESS_SHARE_AUD: PEOPLE_AUD });
const pair = await crypto.subtle.generateKey({ name: "RSASSA-PKCS1-v1_5", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" }, true, ["sign", "verify"]);
const jwk = { ...(await crypto.subtle.exportKey("jwk", pair.publicKey)), kid: "dev", alg: "RS256" };
const realFetch = globalThis.fetch;
globalThis.fetch = async (u, ...rest) => String(u) === `https://${TEAM}/cdn-cgi/access/certs` ? new Response(JSON.stringify({ keys: [jwk] })) : realFetch(u, ...rest);
const b64u = (b) => Buffer.from(b).toString("base64url");
async function peopleToken(email) {
  const h = b64u(JSON.stringify({ alg: "RS256", kid: "dev" }));
  const p = b64u(JSON.stringify({ aud: [PEOPLE_AUD], exp: Math.floor(Date.now() / 1000) + 3600, iss: `https://${TEAM}`, email }));
  const sig = await crypto.subtle.sign("RSASSA-PKCS1-v1_5", pair.privateKey, new TextEncoder().encode(`${h}.${p}`));
  return `${h}.${p}.${b64u(sig)}`;
}
const esc = (x) => String(x).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const devCookie = (req) => decodeURIComponent(((req.headers.cookie || "").split(/;\s*/).find((c) => c.startsWith("dev_for=")) || "").slice(8));
const signInPage = (next) => `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sign in (local stand-in)</title><body style="font:16px/1.5 system-ui;margin:12vh auto;max-width:28rem;padding:0 1rem">
<p style="background:#fff3cd;padding:8px 12px;border-radius:6px;font-size:14px">Local stand-in for Cloudflare Access
(<code>make dev-share</code>): no code is sent; on the live site the person gets one by email.</p>
<h1>Sign in</h1><form action="/_dev/for" method="get"><input type="hidden" name="next" value="${esc(next)}">
<p><label>Your email<br><input name="email" type="email" required style="font:inherit;width:100%;padding:6px"></label></p>
<p><button style="font:inherit;padding:6px 14px">Continue</button></p></form></body>`;
createServer(async (req, res) => {
  const chunks = [];
  for await (const c of req) chunks.push(c);
  const body = chunks.length ? Buffer.concat(chunks) : undefined;
  const waits = [];
  const u = new URL(req.url, `http://localhost:${port}`);
  if (u.pathname === "/_dev/for") {  // the stand-in's sign-in: keep the email in a cookie, go on
    const email = (u.searchParams.get("email") || "").trim().toLowerCase(), next = u.searchParams.get("next") || "/_for/";
    res.writeHead(302, { location: next.startsWith("/") ? next : "/_for/", "set-cookie": email ? `dev_for=${encodeURIComponent(email)}; Path=/; HttpOnly; SameSite=Lax`
      : "dev_for=; Path=/; Max-Age=0" });
    res.end(); return;
  }
  const headers = { ...req.headers };
  if (u.pathname === "/_for" || u.pathname.startsWith("/_for/")) {
    const email = devCookie(req);
    if (!email) { res.writeHead(200, { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" }); res.end(signInPage(u.pathname + u.search)); return; }
    headers["cf-access-jwt-assertion"] = await peopleToken(email);
  }
  const request = new Request(`http://localhost:${port}${req.url}`, { method: req.method, headers,
    body: req.method === "GET" || req.method === "HEAD" ? undefined : body });
  try {
    const r = await worker.fetch(request, env, { waitUntil: (p) => waits.push(p), passThroughOnException() {} });
    const headers = {};
    r.headers.forEach((v, k) => { headers[k] = k === "set-cookie" ? v.replace(/;\s*Secure/i, "") : v; });  // http on localhost
    res.writeHead(r.status, headers);
    res.end(r.body ? Buffer.from(await r.arrayBuffer()) : undefined);
  } catch (e) {
    res.writeHead(500, { "content-type": "text/plain" }); res.end(String(e && e.stack || e));
  }
  await Promise.allSettled(waits);
}).listen(Number(port), "127.0.0.1", () => console.log(`worker at http://localhost:${port}/ (bucket ${root})`));
