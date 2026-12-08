// Shares (022): records in _shares/shares.json, which the owner writes (artefacts.py share / shares, later the
// panel) and this Worker reads on every shared request, so a revoke or a hide takes effect on the next request.
//
// * A share link is /_share/<share id>/<path>/?t=<token>. The token is v2: b64u("v2|<id>|<gen>|<expires>") + "." +
//   HMAC-SHA256(SIGNING_KEY). The signature proves the owner made it; the record says whether it still holds (not
//   revoked, not expired, the same generation: a new link raises gen and ends the old ones).
// * What a share shows is its visible set: one artefact, or the published artefacts under a node (a group or project)
//   whose repo location is in a folder, less those hidden. Everything a recipient fetches goes through one gate,
//   `shareAccess`: pages and files of visible artefacts, the viewer's own files, and the indexes, feed and metadata
//   cut down to the visible set. Anything else is refused, `_` keys it doesn't know included.
// * The registry (_shares/) is never served as a file, to anyone.
import { enc, unb64u, cookie } from "./auth.js";

export const SHARES_KEY = "_shares/shares.json", SHARE_COOKIE = "sdlc_share";
const MAX_NODES = 400, MAX_ARTS = 5000, CACHE_MS = 15000;

export async function verifyShare(env, token) {
  try {
    const [p, s] = String(token || "").split(".");
    const payload = new TextDecoder().decode(unb64u(p));
    const [ver, sid, gen, exp] = payload.split("|");
    if (ver !== "v2" || !sid || !(Number(exp) > Date.now() / 1000)) return null;
    const key = await crypto.subtle.importKey("raw", enc.encode(env.SIGNING_KEY), { name: "HMAC", hash: "SHA-256" }, false, ["verify"]);
    return (await crypto.subtle.verify("HMAC", key, unb64u(s), enc.encode(payload))) ? { sid, gen: Number(gen), exp: Number(exp) } : null;
  } catch {
    return null;
  }
}

async function readJSON(env, key) {
  const obj = await env.BUCKET.get(key);
  if (!obj) return null;
  try { return JSON.parse(await obj.text()); } catch { return null; }
}

export async function loadRegistry(env) {
  const reg = await readJSON(env, SHARES_KEY);
  return reg && reg.shares && typeof reg.shares === "object" ? reg : { v: 1, rev: 0, shares: {} };
}

// why a share no longer holds, or null when it does
export function shareProblem(rec, tok) {
  if (!rec) return "unknown";
  if (rec.revoked) return "revoked";
  if (rec.expires && Date.parse(rec.expires) <= Date.now()) return "expired";
  if (tok && Number(rec.gen || 1) !== tok.gen) return "replaced";
  return null;
}

const join = (n, name) => (n ? `${n}/${name}` : name);
const nodeIndex = (n) => (n ? `${n}/_/index.json` : "_/index.json");
const inFolder = (loc, folder) => !folder || loc === folder || String(loc || "").startsWith(folder + "/");
function hidden(rec, addr, loc) {
  return (rec.hide || []).some((h) => (h.startsWith("location:") ? inFolder(loc, h.slice(9)) : h === addr));
}

// The artefacts a share shows, and every node above them (so the indexes on the way can be cut down to them)
const cache = new Map();
export async function visibleSet(env, rec, rev) {
  const ck = `${rec.id}|${rev}|${rec.gen || 1}`;
  const hit = cache.get(ck);
  if (hit && Date.now() - hit.at < CACHE_MS) return hit.vis;
  const arts = new Map();  // address → its child entry in its node's index
  const sc = rec.scope || {};
  const ok = (c) => c && c.kind !== "node" && !c.deleted && !c.unpublished;
  if (sc.type === "artefact" && sc.address) {
    const i = sc.address.lastIndexOf("/");
    const parent = i < 0 ? "" : sc.address.slice(0, i), name = sc.address.slice(i + 1);
    const c = ((await readJSON(env, nodeIndex(parent))) || {}).children?.[name];
    if (ok(c)) arts.set(sc.address, c);
  } else if (sc.type === "path") {
    const queue = [sc.node || ""];
    let seen = 0;
    while (queue.length && seen++ < MAX_NODES && arts.size < MAX_ARTS) {
      const n = queue.shift();
      const idx = await readJSON(env, nodeIndex(n));
      for (const [name, c] of Object.entries((idx && idx.children) || {})) {
        const a = join(n, name);
        if (c.kind === "node") { queue.push(a); continue; }
        if (!ok(c) || !inFolder(c.location, sc.location) || hidden(rec, a, c.location)) continue;
        if (Array.isArray(sc.only) && !sc.only.includes(a)) continue;
        arts.set(a, c);
      }
    }
  }
  const nodes = new Set();
  for (const a of arts.keys()) {
    const parts = a.split("/");
    for (let i = 0; i < parts.length; i++) nodes.add(parts.slice(0, i).join("/"));
  }
  const vis = { arts, nodes };
  cache.set(ck, { at: Date.now(), vis });
  if (cache.size > 200) cache.delete(cache.keys().next().value);
  return vis;
}

// What a recipient may have for a bucket key: { how: "deny" } or "allow", or a filter ("node", "feed", "meta")
export function shareAccess(vis, rec, key) {
  if (key === "" || key.endsWith("/")) key += "index.html";
  if (key.startsWith("_viewer/")) return { how: "allow", key };
  if (key.startsWith("_v/")) {
    const rest = key.slice(3);
    const a = owner(vis, rest);
    return a && rec.allow && rec.allow.versions ? { how: "allow", key } : { how: "deny" };
  }
  const a = owner(vis, key);
  if (a) return key === `${a}/_/index.json` ? { how: "meta", key, addr: a } : { how: "allow", key };
  for (const n of vis.nodes) {
    const base = n ? `${n}/_/` : "_/";
    if (key === base + "index.json") return { how: "node", key, node: n };
    if (key === base + "feed.json") return { how: "feed", key, node: n };
    if (key === base + "index.html" || key === (n ? `${n}/index.html` : "index.html")) return { how: "allow", key };
  }
  return { how: "deny" };
}
function owner(vis, key) {
  let best = null;
  for (const a of vis.arts.keys()) if ((key === a || key.startsWith(a + "/")) && (!best || a.length > best.length)) best = a;
  return best;
}

// The cut-down JSON a recipient gets in place of an index, a feed or an artefact's metadata
export async function filtered(env, vis, rec, acc) {
  const doc = await readJSON(env, acc.key);
  if (!doc) return null;
  const versions = !!(rec.allow && rec.allow.versions);
  if (acc.how === "node") {
    const kids = {};
    for (const [name, c] of Object.entries(doc.children || {})) {
      const a = join(acc.node, name);
      if (c.kind === "node" ? vis.nodes.has(a) : vis.arts.has(a)) kids[name] = c;
    }
    return { ...doc, children: kids };
  }
  if (acc.how === "feed") {
    const seen = new Set();
    const events = (doc.events || []).filter((e) => {
      if (!vis.arts.has(e.address)) return false;
      if (versions) return true;
      if (seen.has(e.address)) return false;  // current only: the newest event each
      seen.add(e.address);
      return true;
    });
    return { ...doc, events };
  }
  if (acc.how === "meta") {
    if (versions) return doc;
    const out = { ...doc, versions: (doc.versions || []).filter((v) => v.commit === doc.current) };
    delete out.moves;
    return out;
  }
  return null;
}

export function shareTokenFrom(request) {
  return cookie(request, SHARE_COOKIE);
}
