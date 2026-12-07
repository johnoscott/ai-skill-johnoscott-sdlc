// Serves an artefacts bucket on its hostname, privately.
//
// * Folders: R2 serves objects, not folders, so a URL ending in "/" (the root, every viewer, every
//   artefact) is served from its index.html.
// * Sign-in: every request needs a link signed with SIGNING_KEY (a Worker secret; the owner's copy is in
//   their keychain). /_auth?t=<token>&next=/path checks the token and keeps it in a cookie. A token
//   carries a scope (a path prefix; "" = everything) and an expiry. `artefacts.py signin` makes one for
//   the owner, `artefacts.py share <id>` one for a single artefact. Rotating the key revokes them all.
// * Cloudflare Access (optional; ACCESS_TEAM and ACCESS_AUD set): the owner signs in with Cloudflare's own
//   sign-in in front of the whole hostname. Access adds a signed token (Cf-Access-Jwt-Assertion) to every
//   request it lets through; it is checked here too (RS256, against the team's published keys, for this
//   application's AUD, unexpired), so a request that bypassed Access some other way is still refused.
// * Share links (with Access): /_share/<path>?t=<token>. Access is told to let /_share through (a Bypass);
//   here the token is checked, kept in a cookie for /_share only, and only its scope is served, from the
//   same bucket path without the /_share prefix. Viewer pages link relatively, so they work under it.
// * Without SIGNING_KEY or Access nothing is served (fail closed), except the setup checks under _sdlc/.
// * Stars that follow you: GET /_prefs reads, PUT /_prefs merges, the signed-in person's preferences, kept in the
//   bucket under _prefs/<sha256 of who>.json (never served as a file). Only an Access sign-in (by its email) or an
//   owner's link (scope "") may; share links may not. Each star is {on, at}: a write keeps the later change.
//
// Deployed by `artefacts.py setup index|access --yes`; remove with `wrangler delete --name <name>`.
const COOKIE = "sdlc_auth", SHARE_COOKIE = "sdlc_share";
const enc = new TextEncoder();
const b64u = (bytes) => btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const unb64u = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));

async function verify(env, token) {
  // token = b64u("v1|<scope>|<expires unix seconds>") + "." + b64u(HMAC-SHA256(key, that payload))
  try {
    const [p, s] = token.split(".");
    const payload = new TextDecoder().decode(unb64u(p));
    const [ver, scope, exp] = payload.split("|");
    if (ver !== "v1" || !(Number(exp) > Date.now() / 1000)) return null;
    const key = await crypto.subtle.importKey("raw", enc.encode(env.SIGNING_KEY), { name: "HMAC", hash: "SHA-256" }, false, ["verify"]);
    return (await crypto.subtle.verify("HMAC", key, unb64u(s), enc.encode(payload))) ? { scope, exp: Number(exp) } : null;
  } catch {
    return null;
  }
}

function allows(scope, key) {
  if (scope === "") return true;
  return key === scope || key.startsWith(scope + "/") || key.startsWith(`_v/${scope}/`) || key.startsWith("_viewer/");
}

const cookie = (request, name) => {
  const raw = (request.headers.get("cookie") || "").split(/;\s*/).find((c) => c.startsWith(name + "="));
  return raw ? raw.slice(name.length + 1) : "";
};

async function grants(env, request, name = COOKIE) {
  const tokens = cookie(request, name).split("~").filter(Boolean);
  const out = [];
  for (const t of tokens) {
    const g = await verify(env, t);
    if (g) out.push({ ...g, token: t });
  }
  return out;
}

// Cloudflare Access: the team's signing keys (cached per isolate for an hour, refetched for an unknown key id)
let certs = { at: 0, keys: [] };
async function accessKeys(env, kid) {
  if (Date.now() - certs.at > 3600e3 || !certs.keys.some((k) => k.kid === kid)) {
    const r = await fetch(`https://${env.ACCESS_TEAM}/cdn-cgi/access/certs`);
    if (r.ok) certs = { at: Date.now(), keys: (await r.json()).keys || [] };
  }
  return certs.keys;
}
async function accessOk(env, request) {
  return !!(await accessClaims(env, request));
}
// the verified Access token's claims, or null
async function accessClaims(env, request) {
  if (!env.ACCESS_TEAM || !env.ACCESS_AUD) return null;
  const jwt = request.headers.get("cf-access-jwt-assertion") || cookie(request, "CF_Authorization");
  try {
    const [h, p, sig] = jwt.split(".");
    const head = JSON.parse(new TextDecoder().decode(unb64u(h)));
    const claims = JSON.parse(new TextDecoder().decode(unb64u(p)));
    if (head.alg !== "RS256") return null;
    const aud = Array.isArray(claims.aud) ? claims.aud : [claims.aud];
    if (!aud.includes(env.ACCESS_AUD) || !(claims.exp > Date.now() / 1000)) return null;
    if (claims.iss && claims.iss !== `https://${env.ACCESS_TEAM}`) return null;
    const jwk = (await accessKeys(env, head.kid)).find((k) => k.kid === head.kid);
    if (!jwk) return null;
    const key = await crypto.subtle.importKey("jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
    return (await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, unb64u(sig), enc.encode(`${h}.${p}`))) ? claims : null;
  } catch {
    return null;
  }
}
// Preferences (stars): who is asking, and their file
const json = (status, body) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
async function who(env, request) {
  const c = await accessClaims(env, request);
  if (c) return c.email ? `access:${String(c.email).toLowerCase()}` : c.sub ? `access-sub:${c.sub}` : null;
  if (env.SIGNING_KEY && (await grants(env, request)).some((g) => g.scope === "")) return "owner";
  return null;
}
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

async function serve(env, request, url, key) {
  if (key === "_prefs" || key.startsWith("_prefs/")) {  // people's preferences are only ever read through /_prefs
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
  // private to the signed-in browser; versions under _v/ never change, everything else may
  headers.set("cache-control", key.startsWith("_v/") ? "private, max-age=31536000, immutable" : "private, no-cache");
  return new Response(request.method === "HEAD" ? null : obj.body, { headers });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    let key = decodeURIComponent(url.pathname).replace(/^\/+/, "");
    if (key === "_prefs") return prefs(env, request, url);
    if (request.method !== "GET" && request.method !== "HEAD") {
      return new Response("method not allowed\n", { status: 405, headers: { allow: "GET, HEAD" } });
    }

    if (key === "_auth") {
      if (!env.SIGNING_KEY) return text(503, "not set up\n");
      const t = url.searchParams.get("t") || "";
      const g = await verify(env, t);
      if (!g) return text(401, PRIVATE.replace("These artefacts are private.", "This link has expired or isn't valid."), { "x-sdlc-auth": "required" });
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

    // a share link: only its scope, from the bucket path without /_share (Access lets /_share through)
    if (key === "_share" || key.startsWith("_share/")) {
      if (!env.SIGNING_KEY) return text(401, PRIVATE, { "x-sdlc-auth": "required" });
      const inner = key.slice("_share/".length);
      const t = url.searchParams.get("t");
      if (t) {
        const g = await verify(env, t);
        if (!g) return text(401, PRIVATE.replace("These artefacts are private.", "This link has expired or isn't valid."), { "x-sdlc-auth": "required" });
        const kept = (await grants(env, request, SHARE_COOKIE)).filter((x) => x.scope !== g.scope).map((x) => x.token);
        const clean = new URL(url); clean.searchParams.delete("t");
        return new Response(null, { status: 302, headers: { location: clean.pathname + clean.search, "cache-control": "no-store",
          "set-cookie": `${SHARE_COOKIE}=${[...kept, t].join("~")}; Path=/_share; Max-Age=${Math.max(0, Math.floor(g.exp - Date.now() / 1000))}; HttpOnly; Secure; SameSite=Lax` } });
      }
      const ok = (await grants(env, request, SHARE_COOKIE)).some((g) => allows(g.scope, inner));
      if (!ok) return text(401, PRIVATE, { "x-sdlc-auth": "required" });
      return serve(env, request, url, inner);
    }

    if (!key.startsWith("_sdlc/")) {
      if (!env.SIGNING_KEY && !env.ACCESS_AUD) return text(401, PRIVATE, { "x-sdlc-auth": "required" });
      const ok = (await accessOk(env, request)) || (env.SIGNING_KEY && (await grants(env, request)).some((g) => allows(g.scope, key)));
      if (!ok) return text(401, PRIVATE, { "x-sdlc-auth": "required" });
    }
    return serve(env, request, url, key);
  },
};
