// Serves an artefacts bucket on its hostname, privately.
//
// * Folders: R2 serves objects, not folders, so a URL ending in "/" (the root, every viewer, every
//   artefact) is served from its index.html.
// * Sign-in: every request needs a link signed with SIGNING_KEY (a Worker secret; the owner's copy is in
//   their keychain). /_auth?t=<token>&next=/path checks the token and keeps it in a cookie. A token
//   carries a scope (a path prefix; "" = everything) and an expiry. `artefacts.py signin` makes one for
//   the owner, `artefacts.py share <id>` one for a single artefact. Rotating the key revokes them all.
// * Without SIGNING_KEY nothing is served (fail closed), except the setup checks under _sdlc/.
//
// Deployed by `artefacts.py setup index|access --yes`; remove with `wrangler delete --name <name>`.
const COOKIE = "sdlc_auth";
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

async function grants(env, request) {
  const raw = (request.headers.get("cookie") || "").split(/;\s*/).find((c) => c.startsWith(COOKIE + "="));
  const tokens = raw ? raw.slice(COOKIE.length + 1).split("~").filter(Boolean) : [];
  const out = [];
  for (const t of tokens) {
    const g = await verify(env, t);
    if (g) out.push({ ...g, token: t });
  }
  return out;
}

const text = (status, body, extra = {}) =>
  new Response(body, { status, headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store", ...extra } });

const PRIVATE = `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Private</title><body style="font:16px/1.5 system-ui;margin:15vh auto;max-width:32rem;padding:0 1rem;color:#333">
<h1>Private</h1><p>These artefacts are private. Ask their owner for a link, or sign in with
<code>/sdlc:artefacts signin</code>.</p></body>`;

export default {
  async fetch(request, env) {
    if (request.method !== "GET" && request.method !== "HEAD") {
      return new Response("method not allowed\n", { status: 405, headers: { allow: "GET, HEAD" } });
    }
    const url = new URL(request.url);
    let key = decodeURIComponent(url.pathname).replace(/^\/+/, "");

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

    if (!key.startsWith("_sdlc/")) {
      if (!env.SIGNING_KEY) return text(401, PRIVATE, { "x-sdlc-auth": "required" });
      const ok = (await grants(env, request)).some((g) => allows(g.scope, key));
      if (!ok) return text(401, PRIVATE, { "x-sdlc-auth": "required" });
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
  },
};
