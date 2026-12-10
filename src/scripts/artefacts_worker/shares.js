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
// * A slide show (027): scope {type: "collection", id, live}. Its visible set is the show's slides that are still
//   published, in the show's order; a live one reads the owner's store (_owner/collections.json) and follows edits
//   at once (the store's etag is in the cache key), a snapshot reads the copy in rec.collection. A slide pinned to a
//   version (`v`) opens that one version under _v/ too (vis.pins), without opening the artefact's other versions.
//   A live share of a deleted show shows nothing (vis.gone): every request gets "This share has ended".
// * The registry (_shares/) is never served as a file, to anyone.
import { enc, unb64u, cookie } from "./auth.js";
import { COLL_KEY, loadCollections, getShow } from "./collections.js";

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
  if (rec.expires && Date.parse(rec.expires) <= Date.now()) return "expired";  // null: a people share that never ends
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
  const sc = rec.scope || {};
  const liveShow = sc.type === "collection" && !rec.collection;
  let tag = "";
  if (liveShow) { const h = await env.BUCKET.head(COLL_KEY); tag = h ? h.etag : "none"; }
  const ck = `${rec.id}|${rev}|${rec.gen || 1}|${tag}`;
  const hit = cache.get(ck);
  if (hit && Date.now() - hit.at < CACHE_MS) return hit.vis;
  const arts = new Map();  // address → its child entry in its node's index
  const pins = new Map();  // address → the commits pinned by a slide (027)
  let order = null, items = null, show = null, gone = false;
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
  } else if (sc.type === "collection") {
    const src = rec.collection || (liveShow ? getShow((await loadCollections(env)).doc, sc.id) : null);
    if (!src) gone = true;
    else {
      show = { id: sc.id, title: src.title || "Untitled slide show", opts: src.opts || {} };
      order = []; items = [];
      const idx = new Map();
      for (const it of (Array.isArray(src.items) ? src.items : []).slice(0, MAX_ARTS)) {
        const a = it && it.a;
        if (typeof a !== "string" || arts.has(a)) continue;
        const i = a.lastIndexOf("/");
        if (i < 0) continue;
        const parent = a.slice(0, i);
        if (!idx.has(parent)) { if (idx.size >= MAX_NODES) break; idx.set(parent, await readJSON(env, nodeIndex(parent))); }
        const c = ((idx.get(parent) || {}).children || {})[a.slice(i + 1)];
        if (!ok(c)) continue;
        arts.set(a, c); order.push(a);
        items.push(it.v ? { a, v: it.v } : { a });
        if (it.v) pins.set(a, new Set([it.v]));
      }
    }
  }
  const nodes = new Set();
  for (const a of arts.keys()) {
    const parts = a.split("/");
    for (let i = 0; i < parts.length; i++) nodes.add(parts.slice(0, i).join("/"));
  }
  const vis = { arts, nodes, pins, order, items, show, gone };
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
    return a && ((rec.allow && rec.allow.versions) || pinned(vis, a, rest)) ? { how: "allow", key } : { how: "deny" };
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
// a version a slide pins: _v/<address>/<commit>/…
function pinned(vis, a, rest) {
  const set = vis.pins && vis.pins.get(a);
  return !!set && set.has(rest.slice(a.length + 1).split("/")[0]);
}
// what a recipient's viewer is told about the slide show it may open (027), or null
export function collectionOf(vis) {
  return vis.show ? { ...vis.show, items: vis.items || [] } : null;
}
export function owner(vis, key) {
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
    const pin = (vis.pins && vis.pins.get(acc.addr)) || new Set();
    const out = { ...doc, versions: (doc.versions || []).filter((v) => v.commit === doc.current || pin.has(v.commit)) };
    delete out.moves;
    return out;
  }
  return null;
}

export function shareTokenFrom(request) {
  return cookie(request, SHARE_COOKIE);
}

// ---- Proof of access (025): one log per share, _shares/log/<id>.json, written in the background.
// What counts: opening the link, and each page or PDF viewed (not thumbnails, JSON or the viewer's own files); the
// same viewer (truncated IP and browser) on the same page within 15 minutes counts once. Kept: the newest 2,000
// entries within 180 days, with a running total. Stored: the time, what, who ("the link" for a link share), the IP
// cut to /24 or /48, the country, a short browser and OS, and Cloudflare's request id; never the full IP or user
// agent. A record, not tamper-proof evidence: the owner controls the bucket.
export const logKey = (sid) => `_shares/log/${sid}.json`;
const LOG_MAX = 2000, LOG_DAYS = 180, REPEAT_MS = 15 * 60 * 1000;

export function countsAsView(key) {
  if (key === "" || key.endsWith("/")) key += "index.html";
  if (key.startsWith("_viewer/") || /(^|\/)_\/thumbs\//.test(key)) return false;
  return /\.(html?|pdf)$/i.test(key);
}

export function truncIP(ip) {
  ip = String(ip || "").trim();
  if (!ip) return "";
  if (ip.includes(".") && !ip.includes(":")) {
    const p = ip.split(".");
    return p.length === 4 ? `${p[0]}.${p[1]}.${p[2]}.0/24` : "";
  }
  const [head, tail = ""] = ip.split("::");
  const h = head ? head.split(":") : [], t = tail ? tail.split(":") : [];
  const full = ip.includes("::") ? [...h, ...Array(Math.max(0, 8 - h.length - t.length)).fill("0"), ...t] : h;
  return full.length >= 3 ? `${full.slice(0, 3).map((x) => (parseInt(x, 16) || 0).toString(16)).join(":")}::/48` : "";
}

export function shortUA(ua) {
  ua = String(ua || "");
  const m = (re) => (ua.match(re) || [])[1];
  const browser = m(/Edg\/(\d+)/) ? `Edge ${m(/Edg\/(\d+)/)}` : m(/Firefox\/(\d+)/) ? `Firefox ${m(/Firefox\/(\d+)/)}`
    : m(/CriOS\/(\d+)/) ? `Chrome ${m(/CriOS\/(\d+)/)}` : m(/Chrome\/(\d+)/) ? `Chrome ${m(/Chrome\/(\d+)/)}`
    : m(/Version\/(\d+)[.\d]* .*Safari/) ? `Safari ${m(/Version\/(\d+)[.\d]* .*Safari/)}` : /bot|crawl|spider|preview/i.test(ua) ? "a bot" : "a browser";
  const os = /iPhone/.test(ua) ? "iPhone" : /iPad/.test(ua) ? "iPad" : /Android/.test(ua) ? "Android"
    : /Mac OS X|Macintosh/.test(ua) ? "macOS" : /Windows/.test(ua) ? "Windows" : /Linux/.test(ua) ? "Linux" : "";
  return os ? `${browser} · ${os}` : browser;
}

export async function logAccess(env, request, rec, ev, key, address, email = null) {
  const cf = request.cf || {};
  const entry = { at: new Date().toISOString(), ev, key: key || "", address: address || null,
    who: email ? { type: "email", email } : { type: "link" },
    ip: truncIP(request.headers.get("cf-connecting-ip")), country: cf.country || request.headers.get("cf-ipcountry") || "",
    ua: shortUA(request.headers.get("user-agent")), ray: request.headers.get("cf-ray") || "" };
  const k = logKey(rec.id), now = Date.now();
  for (let i = 0; i < 4; i++) {
    const cur = await env.BUCKET.get(k);
    let log = { v: 1, count: 0, first: null, last: null, events: [] };
    if (cur) { try { const j = JSON.parse(await cur.text()); if (j && Array.isArray(j.events)) log = j; } catch { /* start again */ } }
    const repeat = log.events.some((e) => e.key === entry.key && e.ev === entry.ev && e.ip === entry.ip && e.ua === entry.ua
      && (e.who && e.who.email) === (entry.who.email)
      && now - Date.parse(e.at) < REPEAT_MS);
    if (repeat) return "repeat";
    const since = now - LOG_DAYS * 86400000;
    log.events = [...log.events.filter((e) => Date.parse(e.at) >= since), entry].slice(-LOG_MAX);
    log.count = (log.count || 0) + 1;
    log.first = log.first || entry.at;
    log.last = entry.at;
    const body = JSON.stringify(log);
    const put = cur ? await env.BUCKET.put(k, body, { onlyIf: { etagMatches: cur.etag }, httpMetadata: { contentType: "application/json" } })
      : await env.BUCKET.put(k, body, { httpMetadata: { contentType: "application/json" } });
    if (put) return "logged";
    await new Promise((r) => setTimeout(r, 40 * (i + 1) + Math.random() * 40));
  }
  return "lost";
}

// ---- People shares (025): /_for/<path>, behind their own Access application (ACCESS_SHARE_AUD), where a recipient
// signs in with a code emailed to them. What one sees is every active people share naming their email, together.
export const peopleOf = (rec) => (rec.people || []).map((e) => String(e).toLowerCase());
export function sharesFor(reg, email) {
  return Object.values(reg.shares || {}).filter((r) => r.kind === "people" && !shareProblem(r, null) && peopleOf(r).includes(email));
}
// the union of their visible sets; earlier versions only of artefacts a share allowing them shows
export async function unionSet(env, recs, rev) {
  const arts = new Map(), nodes = new Set(), versionsFor = new Set(), byArt = new Map(), pins = new Map();
  for (const r of recs) {
    const v = await visibleSet(env, r, rev);
    for (const [a, c] of v.arts) {
      arts.set(a, c);
      if (r.allow && r.allow.versions) versionsFor.add(a);
      if (!byArt.has(a)) byArt.set(a, []);
      byArt.get(a).push(r);
    }
    for (const n of v.nodes) nodes.add(n);
    for (const [a, cs] of v.pins || []) { if (!pins.has(a)) pins.set(a, new Set()); for (const c of cs) pins.get(a).add(c); }
  }
  return { arts, nodes, versionsFor, byArt, pins };
}
export function unionAccess(vis, key) {
  if (key.startsWith("_v/")) {
    const a = owner(vis, key.slice(3));
    return a && (vis.versionsFor.has(a) || pinned(vis, a, key.slice(3))) ? { how: "allow", key } : { how: "deny" };
  }
  return shareAccess(vis, { allow: { versions: false } }, key);
}
export async function unionFiltered(env, vis, acc) {
  if (acc.how === "meta") return filtered(env, vis, { allow: { versions: vis.versionsFor.has(acc.addr) } }, acc);
  if (acc.how === "feed") {
    const doc = await filtered(env, vis, { allow: { versions: true } }, acc);
    if (!doc) return null;
    const seen = new Set();
    doc.events = doc.events.filter((e) => {
      if (vis.versionsFor.has(e.address)) return true;
      if (seen.has(e.address)) return false;
      seen.add(e.address);
      return true;
    });
    return doc;
  }
  return filtered(env, vis, { allow: { versions: false } }, acc);
}
