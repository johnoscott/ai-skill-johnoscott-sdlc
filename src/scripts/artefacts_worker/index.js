// Serves an artefacts bucket on its hostname, privately.
//
// * Folders: R2 serves objects, not folders, so a URL ending in "/" (the root, every viewer, every
//   artefact) is served from its index.html.
// * Sign-in: every request needs a link signed with SIGNING_KEY (a Worker secret; the owner's copy is in
//   their keychain). /_auth?t=<token>&next=/path checks the token and keeps it in a cookie. A token
//   carries a scope ("" = everything; nothing narrower is accepted since 022) and an expiry. `artefacts.py
//   signin` makes one for the owner. Rotating the key revokes every link, share links included.
// * Cloudflare Access (optional; ACCESS_TEAM and ACCESS_AUD set): the owner signs in with Cloudflare's own
//   sign-in in front of the whole hostname. Access adds a signed token (Cf-Access-Jwt-Assertion) to every
//   request it lets through; it is checked here too (RS256, against the team's published keys, for this
//   application's AUD, unexpired), so a request that bypassed Access some other way is still refused.
// * Shares (022, shares.js): /_share/<id>/<path>?t=<token>. Access is told to let /_share through (a Bypass);
//   here the token is checked against the share's record on every request, kept in a cookie for that share
//   only, and only the share's visible set is served, from the bucket path without the prefix. Viewer pages
//   link relatively, so they work under it. The owner's own links (/_auth) must have scope "" (everything).
// * Slide-show shares (027): a share of one of the owner's slide shows (shares.js); _info carries the show (its
//   visible slides in order) so the recipient's viewer opens it read-only, and a live share of a deleted show ends.
// * Proof of access (025): opening a share link and each page or PDF viewed through it are logged per share in
//   _shares/log/<id>.json (shares.js, logAccess), in the background; `artefacts.py shares log <id>` reads it.
// * People shares (025): /_for/<path>, behind their own Access application (ACCESS_SHARE_AUD): each email sees the
//   active people shares naming it. The owner's Access application isn't accepted there, nor that one as the owner.
// * Web Push (024, push.js): /_push (the owner's devices) and a minute's cron sending the outbox the CLI writes;
//   _push/ is never served as files.
// * The owner's Shares panel (025, owner.js): /_owner/*, the owner only, writing the same records as the CLI.
// * Without SIGNING_KEY or Access nothing is served (fail closed), except the setup checks under _sdlc/.
// * Stars that follow you: GET /_prefs reads, PUT /_prefs merges, the signed-in person's preferences, kept in the
//   bucket under _prefs/<sha256 of who>.json (never served as a file). Only an Access sign-in (by its email) or an
//   owner's link (scope "") may; share links may not. Each star is {on, at}: a write keeps the later change.
//
// Deployed by `artefacts.py setup index|access --yes`; remove with `wrangler delete --name <name>`.
import { COOKIE, enc, verify, grants, accessOk, accessClaims, who } from "./auth.js";
import { SHARE_COOKIE, verifyShare, loadRegistry, shareProblem, visibleSet, shareAccess, filtered, shareTokenFrom, owner, countsAsView,
  logAccess, sharesFor, unionSet, unionAccess, unionFiltered, collectionOf } from "./shares.js";
import { ownerRoute } from "./owner.js";
import { pushRoute, runOutbox } from "./push.js";

// Preferences (stars): who is asking, and their file
const json = (status, body) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
async function prefsKey(id) {
  const h = new Uint8Array(await crypto.subtle.digest("SHA-256", enc.encode(id)));
  return `_prefs/${[...h].map((b) => b.toString(16).padStart(2, "0")).join("")}.json`;
}
const MAX_STARS = 5000, MAX_BODY = 256 * 1024;
function cleanStars(s) {
  const out = {};
  if (!s || typeof s !== "object" || Array.isArray(s)) return out;
  for (const [p, v] of Object.entries(s)) {
    if (p.length > 512 || !v || typeof v !== "object" || typeof v.at !== "number" || !Number.isFinite(v.at)) continue;
    out[p] = { on: v.on === true, at: v.at };
  }
  return out;
}
function mergeStars(have, add) {
  const out = { ...have };
  for (const [p, v] of Object.entries(add)) if (!out[p] || v.at > out[p].at) out[p] = v;
  return out;
}
async function prefs(env, request, url) {
  const id = await who(env, request);
  if (!id) return json(401, { error: "sign in to keep stars" });
  const k = await prefsKey(id);
  let have = {};
  const cur = await env.BUCKET.get(k);
  if (cur) { try { have = cleanStars(JSON.parse(await cur.text()).stars); } catch { /* a damaged file starts again */ } }
  if (request.method === "GET" || request.method === "HEAD") return json(200, { v: 1, stars: have });
  if (request.method !== "PUT") return new Response("method not allowed\n", { status: 405, headers: { allow: "GET, HEAD, PUT" } });
  const origin = request.headers.get("origin");
  if (origin && origin !== url.origin) return json(403, { error: "same site only" });
  const body = await request.text();
  if (body.length > MAX_BODY) return json(413, { error: "too large" });
  let sent;
  try { sent = JSON.parse(body); } catch { return json(400, { error: "not JSON" }); }
  const stars = mergeStars(have, cleanStars(sent && sent.stars));
  if (Object.keys(stars).length > MAX_STARS) return json(413, { error: "too many stars" });
  await env.BUCKET.put(k, JSON.stringify({ v: 1, stars, updated: new Date().toISOString() }), { httpMetadata: { contentType: "application/json" } });
  return json(200, { v: 1, stars });
}

const text = (status, body, extra = {}) =>
  new Response(body, { status, headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store", ...extra } });

const PRIVATE = `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Private</title><body style="font:16px/1.5 system-ui;margin:15vh auto;max-width:32rem;padding:0 1rem;color:#333">
<h1>Private</h1><p>These artefacts are private. Ask their owner for a link, or sign in with
<code>/sdlc:artefacts signin</code>.</p></body>`;

const NOT_FOUND = () => new Response("not found\n", { status: 404, headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store" } });

async function serve(env, request, url, key, shared = false) {
  // people's preferences are only ever read through /_prefs, and the shares registry and logs never as files
  if (key === "_prefs" || key.startsWith("_prefs/") || key === "_shares" || key.startsWith("_shares/") || key.startsWith("_owner") || key === "_for" || key.startsWith("_for/") || key === "_push" || key.startsWith("_push/")) {
    return new Response("not found\n", { status: 404, headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store" } });
  }
  if (key === "" || key.endsWith("/")) key += "index.html";
  const obj = await env.BUCKET.get(key);
  if (!obj) {
    // a folder asked for without its trailing slash: send it to the slash form
    if (!key.endsWith("index.html") && (await env.BUCKET.head(key + "/index.html"))) {
      return Response.redirect(`${url.origin}${url.pathname}/${url.search}`, 301);
    }
    return new Response("not found\n", { status: 404, headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store" } });
  }
  const headers = new Headers();
  obj.writeHttpMetadata(headers);
  headers.set("etag", obj.httpEtag);
  if (obj.uploaded) headers.set("last-modified", obj.uploaded.toUTCString());  // when it was written (the Inspector shows it)
  // private to the signed-in browser; versions under _v/ never change, everything else may
  headers.set("cache-control", shared ? "private, no-store" : key.startsWith("_v/") ? "private, max-age=31536000, immutable" : "private, no-cache");
  if (shared) headers.set("referrer-policy", "same-origin");
  if (key === "_viewer/sw.js" && !shared) headers.set("service-worker-allowed", "/");  // 024: its scope is the whole site
  return new Response(request.method === "HEAD" ? null : obj.body, { headers });
}

const ENDED = (why) => PRIVATE.replace("<h1>Private</h1>", "<h1>This share has ended</h1>").replace(
  "These artefacts are private. Ask their owner for a link, or sign in with\n<code>/sdlc:artefacts signin</code>.",
  why === "invalid" ? "This link isn't valid. Ask whoever sent it for a new one." : "Ask whoever sent it for a new link.");

async function shared(env, request, url, rest, ctx) {
  const later = (p) => { if (ctx && ctx.waitUntil) ctx.waitUntil(p.catch(() => null)); };
  const fail = (why) => text(401, ENDED(why), { "x-sdlc-auth": "required", "referrer-policy": "no-referrer" });
  if (!env.SIGNING_KEY) return fail("invalid");
  const slash = rest.indexOf("/");
  const sid = slash < 0 ? rest : rest.slice(0, slash), inner = slash < 0 ? "" : rest.slice(slash + 1);
  if (!/^s_[A-Za-z0-9_-]{4,40}$/.test(sid)) return fail("invalid");
  const t = url.searchParams.get("t");
  const tok = await verifyShare(env, t || shareTokenFrom(request, sid));
  if (!tok || tok.sid !== sid) return fail("invalid");
  const reg = await loadRegistry(env);
  const rec = reg.shares[sid];
  const problem = shareProblem(rec, tok);
  if (problem) return fail(problem);
  if (t) {  // keep it in a cookie for this share only, and take it out of the address bar
    const clean = new URL(url); clean.searchParams.delete("t");
    later(logAccess(env, request, rec, "open-link", inner, null));
    return new Response(null, { status: 302, headers: { location: clean.pathname + clean.search, "cache-control": "no-store",
      "referrer-policy": "no-referrer",
      "set-cookie": `${SHARE_COOKIE}=${t}; Path=/_share/${sid}/; Max-Age=${Math.max(0, Math.floor(tok.exp - Date.now() / 1000))}; HttpOnly; Secure; SameSite=Lax` } });
  }
  const vis = await visibleSet(env, rec, reg.rev);
  if (vis.gone) return fail("ended");  // a live share of a slide show that was deleted (027)
  if (inner === "_info") {
    return json(200, { id: rec.id, label: rec.label || "", kind: rec.kind || "link", scope: rec.scope, allow: rec.allow || {}, expires: rec.expires || null,
      collection: collectionOf(vis) });
  }
  if (request.method !== "GET" && request.method !== "HEAD") return new Response("method not allowed\n", { status: 405, headers: { allow: "GET, HEAD" } });
  const acc = shareAccess(vis, rec, inner);
  if (acc.how === "deny") return NOT_FOUND();
  if (acc.how === "allow") {
    const res = await serve(env, request, url, acc.key, true);
    const a = owner(vis, acc.key.startsWith("_v/") ? acc.key.slice(3) : acc.key);
    // an artefact's page in the viewer frames the artefact itself: only that counts, once
    if (res.status === 200 && request.method === "GET" && countsAsView(acc.key) && !(a && acc.key === `${a}/_/index.html`)) {
      later(logAccess(env, request, rec, "view", acc.key, a));
    }
    return res;
  }
  const doc = await filtered(env, vis, rec, acc);
  if (!doc) return NOT_FOUND();
  return new Response(request.method === "HEAD" ? null : JSON.stringify(doc), { headers: { "content-type": "application/json",
    "cache-control": "private, no-store", "referrer-policy": "same-origin" } });
}

const NOT_SHARED = (email) => PRIVATE.replace("<h1>Private</h1>", "<h1>Not shared with you</h1>").replace(
  "These artefacts are private. Ask their owner for a link, or sign in with\n<code>/sdlc:artefacts signin</code>.",
  `Nothing here is shared with ${email.replace(/[<>&"]/g, "")}. If you expected something, ask whoever told you about it, or sign in with the address they used.`);

// People shares (025): /_for/<path>. Cloudflare Access (its own application for /_for, ACCESS_SHARE_AUD) proves the
// email; this serves every active people share naming it, together, and logs by email. The owner's application is
// never accepted here, and this one never counts as the owner (owner checks use ACCESS_AUD only).
async function forPeople(env, request, url, inner, ctx) {
  if (!env.ACCESS_SHARE_AUD) return NOT_FOUND();
  const claims = await accessClaims(env, request, env.ACCESS_SHARE_AUD);
  const email = claims && String(claims.email || "").toLowerCase();
  if (!email) return text(401, PRIVATE.replace("These artefacts are private.", "Sign in with the email address this was shared with."), { "x-sdlc-auth": "required" });
  const reg = await loadRegistry(env);
  const recs = sharesFor(reg, email);
  if (!recs.length) return text(403, NOT_SHARED(email), { "referrer-policy": "no-referrer" });
  if (inner === "_info") {
    const shares = [];
    for (const r of recs) {
      const v = r.scope && r.scope.type === "collection" ? await visibleSet(env, r, reg.rev || 0) : null;
      shares.push({ id: r.id, label: r.label || "", scope: r.scope, expires: r.expires || null, allow: r.allow || {}, collection: v ? collectionOf(v) : null });
    }
    return json(200, { kind: "people", who: email, shares });
  }
  if (request.method !== "GET" && request.method !== "HEAD") return new Response("method not allowed\n", { status: 405, headers: { allow: "GET, HEAD" } });
  const vis = await unionSet(env, recs, reg.rev || 0);
  const acc = unionAccess(vis, inner);
  if (acc.how === "deny") return NOT_FOUND();
  const later = (p) => { if (ctx && ctx.waitUntil) ctx.waitUntil(p.catch(() => null)); };
  if (acc.how === "allow") {
    const res = await serve(env, request, url, acc.key, true);
    const a = owner(vis, acc.key.startsWith("_v/") ? acc.key.slice(3) : acc.key);
    if (res.status === 200 && request.method === "GET" && countsAsView(acc.key) && !(a && acc.key === `${a}/_/index.html`)) {
      for (const r of a ? vis.byArt.get(a) || [] : recs) later(logAccess(env, request, r, "view", acc.key, a, email));
    }
    return res;
  }
  const doc = await unionFiltered(env, vis, acc);
  if (!doc) return NOT_FOUND();
  return new Response(request.method === "HEAD" ? null : JSON.stringify(doc), { headers: { "content-type": "application/json",
    "cache-control": "private, no-store", "referrer-policy": "same-origin" } });
}

export default {
  // 024: the minute's cron sends the outbox the CLI wrote (push.js); deployed with the schedule only when push is on
  async scheduled(event, env, ctx) {
    if (env.HOST) ctx.waitUntil(runOutbox(env, env.ORIGIN || `https://${env.HOST}`).catch(() => null));
  },
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    let key = decodeURIComponent(url.pathname).replace(/^\/+/, "");
    if (key === "_prefs") return prefs(env, request, url);
    if (key === "_owner" || key.startsWith("_owner/")) return ownerRoute(env, request, url, key.slice("_owner".length), ctx);
    if (key === "_push" || key.startsWith("_push/")) return pushRoute(env, request, url, key.slice("_push/".length));
    if (request.method !== "GET" && request.method !== "HEAD") {
      return new Response("method not allowed\n", { status: 405, headers: { allow: "GET, HEAD" } });
    }

    if (key === "_auth") {
      if (!env.SIGNING_KEY) return text(503, "not set up\n");
      const t = url.searchParams.get("t") || "";
      const g = await verify(env, t);
      // only the owner's link (scope ""): scoped links were unrecorded and couldn't be revoked; shares replace them (022)
      if (!g || g.scope !== "") return text(401, PRIVATE.replace("These artefacts are private.", "This link has expired or isn't valid."), { "x-sdlc-auth": "required" });
      let next = url.searchParams.get("next") || "/" + (g.scope ? g.scope + "/" : "");
      if (!next.startsWith("/") || next.startsWith("//")) next = "/";
      const kept = (await grants(env, request)).filter((x) => x.scope !== g.scope).map((x) => x.token);
      const maxAge = Math.max(0, Math.floor(g.exp - Date.now() / 1000));
      return new Response(null, {
        status: 302,
        headers: {
          location: next,
          "cache-control": "no-store",
          "set-cookie": `${COOKIE}=${[...kept, t].join("~")}; Path=/; Max-Age=${maxAge}; HttpOnly; Secure; SameSite=Lax`,
        },
      });
    }

    // a people share: /_for/<path>, by the recipient's Access sign-in (025)
    if (key === "_for" || key.startsWith("_for/")) return forPeople(env, request, url, key.slice("_for/".length), ctx);
    // a share: /_share/<id>/<path>, checked against its record on every request (022)
    if (key === "_share" || key.startsWith("_share/")) return shared(env, request, url, key.slice("_share/".length), ctx);

    if (!key.startsWith("_sdlc/")) {
      if (!env.SIGNING_KEY && !env.ACCESS_AUD) return text(401, PRIVATE, { "x-sdlc-auth": "required" });
      const ok = (await accessOk(env, request)) || (env.SIGNING_KEY && (await grants(env, request)).some((g) => g.scope === ""));
      if (!ok) return text(401, PRIVATE, { "x-sdlc-auth": "required" });
    }
    return serve(env, request, url, key);
  },
};
