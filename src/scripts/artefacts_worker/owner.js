// The owner's endpoints (025): /_owner/*, for the viewer's Shares panel. They read and write the same records as
// `artefacts.py share` / `shares` (_shares/shares.json, conditionally on its etag, raising rev as the CLI does, so a
// write from either one never silently undoes the other: a stale write gets 409 and the panel reloads).
//
// * Who: the owner only. A Cloudflare Access sign-in for this site's application (and, when OWNER_EMAILS is set, an
//   email in it), or the owner's own signed link (scope ""). Share links never reach here (/_share is its own route).
// * Writes (anything but GET) also need: an Origin equal to the site's, a JSON body, and the header x-sdlc-owner: 1.
//   No CORS headers are ever sent. Behind Access as the rest of the site is (not bypassed like /_share).
// * Routes:
//     GET    me                        → {owner: true, who}
//     GET    shares                    → every share, newest first, with its status and how often it was opened
//     POST   shares                    → make one: {scope (artefact, path, or collection: {type, id}, 027), kind (link|people), people, label, ttl, versions, snapshot, hide,
//                                         dry}; dry lists only. People shares need ACCESS_SHARE_AUD (`setup people`).
//     GET    shares/<id>               → one, with what it shows
//     PATCH  shares/<id>               → {label, hide: [...], unhide: [...], ttl (from now; "never" for people), versions,
//                                         invite: [emails], uninvite: [emails]}
//     GET    shares/<id>/items         → everything in its scope, each marked hidden or not (for hide and show)
//     GET    shares/<id>/link          → the link again (active shares)
//     POST   shares/<id>/relink        → a new link; the earlier ones stop
//     POST   shares/<id>/revoke        → ends it on the recipient's next request
//     DELETE shares/<id>[?purge=1]     → forget a revoked one (and its access log)
//     GET    shares/<id>/log[?limit=]  → its access log, newest first
//     GET    collections               → the owner's slide shows (026, collections.js); a share of one (027) is
//                                         {type: collection, id}: live follows the show, a snapshot copies its slides
//     PUT    collections               → merge records in: {collections: {id: record}}
import { enc, b64u, accessClaims, grants } from "./auth.js";
import { SHARES_KEY, visibleSet, logKey, collectionOf } from "./shares.js";
import { collectionsRoute, loadCollections, getShow, COLL_ID } from "./collections.js";

const TTL_MAX = 90 * 86400;
const json = (status, body) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json",
  "cache-control": "no-store", "x-content-type-options": "nosniff" } });
const iso = (ms = Date.now()) => new Date(ms).toISOString().replace(/\.\d{3}Z$/, "Z");

export async function ownerWho(env, request) {
  const c = await accessClaims(env, request);
  if (c) {
    const email = String(c.email || "").toLowerCase();
    const allowed = String(env.OWNER_EMAILS || "").toLowerCase().split(/[\s,]+/).filter(Boolean);
    if (allowed.length && !allowed.includes(email)) return null;
    return email || "owner";
  }
  if (env.SIGNING_KEY && (await grants(env, request)).some((g) => g.scope === "")) return "owner";
  return null;
}

async function readReg(env) {
  const o = await env.BUCKET.get(SHARES_KEY);
  let reg = null;
  if (o) { try { reg = JSON.parse(await o.text()); } catch { /* damaged: refuse writes below */ } }
  const ok = reg && reg.shares && typeof reg.shares === "object";
  return { reg: ok ? reg : { v: 1, rev: 0, shares: {} }, etag: o ? o.etag : null, damaged: !!o && !ok };
}
async function writeReg(env, reg, etag) {
  const next = { ...reg, v: 1, rev: (reg.rev || 0) + 1, updated: iso() };
  const body = JSON.stringify(next, null, 1) + "\n", meta = { httpMetadata: { contentType: "application/json; charset=utf-8" } };
  const put = etag ? await env.BUCKET.put(SHARES_KEY, body, { ...meta, onlyIf: { etagMatches: etag } }) : await env.BUCKET.put(SHARES_KEY, body, meta);
  return put ? next : null;
}

async function mintV2(env, sid, gen, exp) {
  const payload = `v2|${sid}|${gen}|${exp}`;
  const key = await crypto.subtle.importKey("raw", enc.encode(env.SIGNING_KEY), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return b64u(enc.encode(payload)) + "." + b64u(await crypto.subtle.sign("HMAC", key, enc.encode(payload)));
}
const shareRoot = (rec) => (rec.scope.type === "artefact" ? rec.scope.address + "/" : rec.scope.type === "collection" ? "_/"
  : (rec.scope.node ? rec.scope.node + "/_/" : "_/"));
// a slide show's link opens the Slides view on it (027)
const viewOf = (rec) => (rec.scope.type === "collection" ? { view: "slides", show: rec.scope.id } : {});
async function linkOf(env, origin, rec) {
  const q = new URLSearchParams(viewOf(rec));
  if (rec.kind === "people") return `${origin}/_for/${shareRoot(rec)}${String(q) ? "?" + q : ""}`;  // no token: Access asks who they are
  q.set("t", await mintV2(env, rec.id, Number(rec.gen || 1), Math.floor(Date.now() / 1000) + TTL_MAX));
  return `${origin}/_share/${rec.id}/${shareRoot(rec)}?${q}`;
}

const statusOf = (rec) => (rec.revoked ? "revoked" : rec.expires && Date.parse(rec.expires) <= Date.now() ? "expired" : "active");
// the owner's slide shows, read once per request (027); null when no share needs them
async function showsFor(env, recs) {
  return recs.some((r) => r.scope && r.scope.type === "collection" && !r.collection) ? (await loadCollections(env)).doc : null;
}
// a slide-show share's show: its snapshot copy, or the live show (null when deleted)
const showOf = (rec, colls) => rec.collection || getShow(colls, rec.scope.id);
function whatOf(rec, colls) {
  const sc = rec.scope || {};
  if (sc.type === "artefact") return sc.address;
  if (sc.type === "collection") {
    const show = showOf(rec, colls);
    return `slides “${(show && show.title) || rec.label || sc.id}”` + (rec.collection ? " · snapshot" : show ? "" : " · show deleted");
  }
  return (sc.node || "(everything)") + (sc.location ? ` · folder ${sc.location}` : "") + (Array.isArray(sc.only) ? " · snapshot" : "");
}
async function readLog(env, sid) {
  const o = await env.BUCKET.get(logKey(sid));
  if (!o) return { count: 0, first: null, last: null, events: [] };
  try { const j = JSON.parse(await o.text()); return j && Array.isArray(j.events) ? j : { count: 0, events: [] }; } catch { return { count: 0, events: [] }; }
}
async function shown(env, rec, withLog = true, colls) {
  const log = withLog ? await readLog(env, rec.id) : null;
  if (colls === undefined) colls = await showsFor(env, [rec]);
  const gone = rec.scope.type === "collection" && !showOf(rec, colls);
  return { share: rec.id, label: rec.label || "", kind: rec.kind || "link", what: whatOf(rec, colls), scope: rec.scope, hide: rec.hide || [],
    ...(gone ? { gone: true } : {}),
    people: rec.people || [], hidden: (rec.hide || []).length, versions: !!(rec.allow && rec.allow.versions), expires: rec.expires || null, status: statusOf(rec),
    created: rec.created || null, by: rec.by || "", gen: Number(rec.gen || 1),
    ...(log ? { opened: Number(log.count || 0), last_opened: log.last || null } : {}) };
}
// what a share shows: by address, or a slide show's slides in its order, with their pins (027)
function itemsOf(vis) {
  const pin = new Map((vis.items || []).filter((it) => it.v).map((it) => [it.a, it.v]));
  const rows = [...vis.arts].map(([address, c]) => ({ address, title: c.title || address.split("/").pop(), location: c.location || "",
    type: c.type || "", updated: c.updated || "", thumb: c.thumb || "",
    ...(c.thumbs ? { thumbs: c.thumbs } : {}), ...(c.thumbs_dark ? { thumbs_dark: c.thumbs_dark } : {}),
    ...(pin.has(address) ? { v: pin.get(address) } : {}) }));
  return vis.order ? rows : rows.sort((a, b) => a.address.localeCompare(b.address));
}

const EMAIL = /^[^\s@<>"]+@[^\s@<>"]+\.[^\s@<>"]+$/;
const cleanPeople = (p) => [...new Set((Array.isArray(p) ? p : []).map((e) => String(e).trim().toLowerCase()).filter((e) => EMAIL.test(e) && e.length < 200))];
// when a share ends: a ttl from now, or never (people shares only); an error message instead when it can't
function endOf(ttl, people) {
  if (people && String(ttl).trim() === "never") return { expires: null };
  const secs = ttlSeconds(ttl);
  if (!secs) return { error: people ? "ttl: like 12h, 7d, 4w, or never" : "ttl: like 12h, 7d, 4w" };
  if (secs > TTL_MAX) return { error: people ? "at most 90 days, or never" : "a link lasts at most 90 days (90d)" };
  return { expires: iso(Date.now() + secs * 1000) };
}
function ttlSeconds(ttl) {
  const m = /^(\d+)\s*([hdw])$/.exec(String(ttl || "7d").trim());
  if (!m) return null;
  return Number(m[1]) * { h: 3600, d: 86400, w: 604800 }[m[2]];
}
const cleanPath = (p) => typeof p === "string" && !p.split("/").some((x) => x === ".." || x.startsWith("_")) && p.length < 400;
const cleanHide = (h) => (Array.isArray(h) ? h : []).filter((x) => typeof x === "string" && x.length < 400 && !x.includes(".."));
function newId() {
  const b = crypto.getRandomValues(new Uint8Array(6));
  return "s_" + b64u(b).replace(/-/g, "x").replace(/_/g, "y");
}

export async function ownerRoute(env, request, url, rest, ctx) {
  const by = await ownerWho(env, request);
  if (!by) return json(401, { error: "the owner only" });
  const m = request.method;
  if (m !== "GET" && m !== "HEAD") {
    if (request.headers.get("origin") !== url.origin) return json(403, { error: "same site only" });
    if (!(request.headers.get("content-type") || "").includes("application/json")) return json(415, { error: "JSON only" });
    if (request.headers.get("x-sdlc-owner") !== "1") return json(403, { error: "missing x-sdlc-owner" });
  }
  let body = {};
  const parts = rest.split("/").filter(Boolean);
  if (m === "POST" || m === "PATCH" || m === "DELETE" || m === "PUT") {
    const raw = await request.text();
    if (raw.length > (parts[0] === "collections" ? 256 : 64) * 1024) return json(413, { error: "too large" });
    if (raw) { try { body = JSON.parse(raw) || {}; } catch { return json(400, { error: "not JSON" }); } }
  }
  if (parts[0] === "me" && parts.length === 1 && m === "GET") return json(200, { owner: true, who: by, people: !!env.ACCESS_SHARE_AUD });
  if (parts[0] === "collections" && parts.length === 1) return collectionsRoute(env, m, body);
  if (parts[0] !== "shares") return json(404, { error: "no such endpoint" });

  const { reg, etag, damaged } = await readReg(env);
  const save = async (r) => {
    if (damaged) return json(500, { error: "the shares registry is damaged: fix it with the CLI (`shares`)" });
    const next = await writeReg(env, r, etag);
    return next ? null : json(409, { error: "the shares changed meanwhile: reload" });
  };

  if (parts.length === 1) {
    if (m === "GET") {
      const all = Object.values(reg.shares), colls = await showsFor(env, all);
      const rows = await Promise.all(all.sort((a, b) => String(b.created || "").localeCompare(String(a.created || "")))
        .map((r) => shown(env, r, true, colls)));
      return json(200, { shares: rows, count: rows.length, rev: reg.rev || 0 });
    }
    if (m !== "POST") return json(405, { error: "GET or POST" });
    const sc = body.scope || {};
    let scope;
    if (sc.type === "artefact" && cleanPath(sc.address) && sc.address.split("/").length >= 2) scope = { type: "artefact", address: sc.address };
    else if (sc.type === "path" && cleanPath(sc.node || "") && (sc.location == null || cleanPath(sc.location))) {
      scope = { type: "path", node: sc.node || "", location: sc.location || null, live: !body.snapshot };
    } else if (sc.type === "collection" && COLL_ID.test(String(sc.id || ""))) {
      scope = { type: "collection", id: sc.id, live: !body.snapshot };
    } else return json(400, { error: "scope: {type: artefact, address}, {type: path, node, location} or {type: collection, id}" });
    const show = scope.type === "collection" ? getShow((await loadCollections(env)).doc, scope.id) : null;
    if (scope.type === "collection" && !show) return json(400, { error: "no such slide show on the site (is it saved to the site?)" });
    const isPeople = body.kind === "people";
    const people = isPeople ? cleanPeople(body.people) : [];
    if (isPeople && !env.ACCESS_SHARE_AUD) return json(400, { error: "people shares aren't set up on this site yet (`setup people`)" });
    if (isPeople && !people.length) return json(400, { error: "people: at least one email address" });
    const end = endOf(body.ttl || (isPeople ? "30d" : "7d"), isPeople);
    if (end.error) return json(400, { error: end.error });
    const rec = { id: newId(), label: String(body.label || "").slice(0, 200) || (show ? show.title : "") || (scope.address || scope.location || scope.node || "everything"),
      kind: isPeople ? "people" : "link", scope, hide: scope.type === "path" ? cleanHide(body.hide) : [], allow: { versions: !!body.versions },
      people, gen: 1, created: iso(), by, expires: end.expires, revoked: null };
    const vis = await visibleSet(env, rec, `new-${Date.now()}`);
    if (!vis.arts.size) return json(400, { error: scope.type === "collection" ? "nothing to share: none of its slides is published" : "nothing to share: no published artefact matches" });
    if (body.snapshot && scope.type === "path") rec.scope.only = [...vis.arts.keys()].sort();
    // a slide show's snapshot: the slides it shows now, in order, with their pins (never the unpublished ones)
    if (body.snapshot && scope.type === "collection") rec.collection = { title: show.title, opts: show.opts || {}, items: collectionOf(vis).items };
    const out = { ...(await shown(env, rec, false)), items: itemsOf(vis), count: vis.arts.size };
    if (body.dry) return json(200, { ...out, action: "would-share" });
    reg.shares[rec.id] = rec;
    const bad = await save(reg);
    if (bad) return bad;
    return json(201, { ...out, action: "shared", url: await linkOf(env, url.origin, rec) });
  }

  const sid = parts[1], rec = reg.shares[sid], sub = parts[2] || "";
  if (!rec) return json(404, { error: `no share ${sid}` });
  if (!sub && m === "GET") {
    const vis = await visibleSet(env, rec, reg.rev || 0);
    return json(200, { ...(await shown(env, rec)), items: itemsOf(vis), count: vis.arts.size });
  }
  if (sub === "items" && m === "GET") {
    const all = await visibleSet(env, { ...rec, id: `${rec.id}#all`, hide: [] }, reg.rev || 0);
    const vis = await visibleSet(env, rec, reg.rev || 0);
    return json(200, { share: sid, items: itemsOf(all).map((x) => ({ ...x, hidden: !vis.arts.has(x.address) })) });
  }
  if (sub === "log" && m === "GET") {
    const log = await readLog(env, sid);
    const limit = Math.max(1, Math.min(2000, Number(url.searchParams.get("limit")) || 100));
    return json(200, { share: sid, opened: Number(log.count || 0), first_opened: log.first || null, last_opened: log.last || null,
      kept: log.events.length, events: log.events.slice().reverse().slice(0, limit) });
  }
  if (sub === "link" && m === "GET") {
    if (statusOf(rec) !== "active") return json(409, { error: `share ${sid} is ${statusOf(rec)}` });
    return json(200, { share: sid, url: await linkOf(env, url.origin, rec), expires: rec.expires });
  }
  if (!sub && m === "DELETE") {
    if (!rec.revoked) return json(409, { error: "revoke it first; delete only forgets a revoked share" });
    delete reg.shares[sid];
    const bad = await save(reg);
    if (bad) return bad;
    if (url.searchParams.get("purge") === "1") await env.BUCKET.delete(logKey(sid));
    return json(200, { share: sid, action: "deleted" });
  }
  if (!sub && m === "PATCH") {
    if (body.label !== undefined) rec.label = String(body.label).slice(0, 200);
    if (body.hide || body.unhide) {
      if (rec.scope.type !== "path") return json(400, { error: "hide and show are for a folder share" });
      const have = rec.hide || [], add = cleanHide(body.hide), drop = new Set(cleanHide(body.unhide));
      rec.hide = [...have, ...add.filter((x) => !have.includes(x))].filter((x) => !drop.has(x));
    }
    if (body.ttl !== undefined) {
      const end = endOf(body.ttl, rec.kind === "people");
      if (end.error) return json(400, { error: end.error });
      rec.expires = end.expires;
    }
    if (body.invite || body.uninvite) {
      if (rec.kind !== "people") return json(400, { error: "invite and uninvite are for a people share" });
      const drop = new Set(cleanPeople(body.uninvite));
      rec.people = [...new Set([...(rec.people || []), ...cleanPeople(body.invite)])].filter((e) => !drop.has(e));
      if (!rec.people.length) return json(400, { error: "a people share needs someone: revoke it instead" });
    }
    if (body.versions !== undefined) rec.allow = { ...(rec.allow || {}), versions: !!body.versions };
  } else if (sub === "relink" && m === "POST") {
    if (rec.revoked) return json(409, { error: "it's revoked" });
    if (rec.kind === "people") return json(400, { error: "a people share has no secret link: uninvite someone instead" });
    rec.gen = Number(rec.gen || 1) + 1;
  } else if (sub === "revoke" && m === "POST") {
    if (rec.revoked) return json(200, { ...(await shown(env, rec)), action: "already-revoked" });
    rec.revoked = { at: iso(), by };
  } else {
    return json(405, { error: "not here" });
  }
  reg.shares[sid] = rec;
  const bad = await save(reg);
  if (bad) return bad;
  const out = { ...(await shown(env, rec)), action: sub || "updated" };
  if (sub === "relink") out.url = await linkOf(env, url.origin, rec);
  return json(200, out);
}
