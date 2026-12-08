// Who is asking: the owner's signed links (v1), share tokens (v2) and Cloudflare Access sign-ins.
export const COOKIE = "sdlc_auth";
export const enc = new TextEncoder();
export const b64u = (bytes) => btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
export const unb64u = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));

export async function verify(env, token) {
  // the owner's link: b64u("v1|<scope>|<expires unix seconds>") + "." + b64u(HMAC-SHA256(key, that payload))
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

export const cookie = (request, name) => {
  const raw = (request.headers.get("cookie") || "").split(/;\s*/).find((c) => c.startsWith(name + "="));
  return raw ? raw.slice(name.length + 1) : "";
};

export async function grants(env, request, name = COOKIE) {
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
export async function accessOk(env, request) {
  return !!(await accessClaims(env, request));
}
// the verified Access token's claims for one application (by default the site's, the owner's), or null. The people
// shares' application (/_for, ACCESS_SHARE_AUD) is checked by passing its AUD: a token for one never passes as the other.
export async function accessClaims(env, request, wantAud = env.ACCESS_AUD) {
  if (!env.ACCESS_TEAM || !wantAud) return null;
  const jwt = request.headers.get("cf-access-jwt-assertion") || cookie(request, "CF_Authorization");
  try {
    const [h, p, sig] = jwt.split(".");
    const head = JSON.parse(new TextDecoder().decode(unb64u(h)));
    const claims = JSON.parse(new TextDecoder().decode(unb64u(p)));
    if (head.alg !== "RS256") return null;
    const aud = Array.isArray(claims.aud) ? claims.aud : [claims.aud];
    if (!aud.includes(wantAud) || !(claims.exp > Date.now() / 1000)) return null;
    if (claims.iss && claims.iss !== `https://${env.ACCESS_TEAM}`) return null;
    const jwk = (await accessKeys(env, head.kid)).find((k) => k.kid === head.kid);
    if (!jwk) return null;
    const key = await crypto.subtle.importKey("jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
    return (await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, unb64u(sig), enc.encode(`${h}.${p}`))) ? claims : null;
  } catch {
    return null;
  }
}
export async function who(env, request) {
  const c = await accessClaims(env, request);
  if (c) return c.email ? `access:${String(c.email).toLowerCase()}` : c.sub ? `access-sub:${c.sub}` : null;
  if (env.SIGNING_KEY && (await grants(env, request)).some((g) => g.scope === "")) return "owner";
  return null;
}
