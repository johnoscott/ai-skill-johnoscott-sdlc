// The owner's collections (026): slide shows, kept once per site in _owner/collections.json (never served as a file:
// serve() refuses every _owner* key). Reached only through ownerRoute (the owner, and for writes the same-site checks).
//
//     GET /_owner/collections   → {v: 1, collections: {id: record}, synced: true}
//     PUT /_owner/collections   ← {collections: {id: record}}: merged in, the later `updated` (or `deleted`) winning per
//                                 id; answers the merged set. Written conditionally on the etag, retried on a race.
//
// A record: {id: "c_…", kind: "slides", title, items: [{a: "<address>", v?: "<commit>"}], opts: {aspect, show},
// created, updated: <ms>}; a deleted one is a tombstone {id, deleted: <ms>}, kept 90 days so a merge can't revive it.
// `kind` leaves room for groups (backlog 025.B1) in the same store.
export const COLL_KEY = "_owner/collections.json";
export const COLL_LIMITS = { live: 200, items: 500, title: 200 };
const KINDS = new Set(["slides"]);
export const COLL_ID = /^c_[A-Za-z0-9_-]{6,24}$/;
const ID = COLL_ID;
const COMMIT = /^[0-9a-f]{7,40}$/;
const TOMB_DAYS = 90;
const ASPECTS = new Set(["16:9", "4:3", "page"]);
const SHOWS = new Set(["live", "picture"]);

const json = (status, body) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json",
  "cache-control": "no-store", "x-content-type-options": "nosniff" } });
const cleanAddr = (p) => typeof p === "string" && p.length < 400 && p.split("/").length >= 2
  && !p.split("/").some((x) => !x || x === ".." || x === "." || x.startsWith("_"));
const ms = (x) => (Number.isFinite(Number(x)) && Number(x) > 0 ? Math.floor(Number(x)) : 0);

// one record, cleaned; {error} when it can't be kept
export function cleanCollection(id, rec) {
  if (!ID.test(id) || !rec || typeof rec !== "object") return { error: `bad collection id ${JSON.stringify(id)}` };
  if (rec.deleted) return { rec: { id, deleted: ms(rec.deleted) || Date.now() } };
  if (!KINDS.has(rec.kind)) return { error: `${id}: kind must be one of ${[...KINDS].join(", ")}` };
  const items = (Array.isArray(rec.items) ? rec.items : []).map((it) => (typeof it === "string" ? { a: it } : it))
    .filter((it) => it && cleanAddr(it.a))
    .map((it) => ({ a: it.a, ...(typeof it.v === "string" && COMMIT.test(it.v) ? { v: it.v } : {}) }));
  if (items.length > COLL_LIMITS.items) return { error: `${id}: at most ${COLL_LIMITS.items} slides`, status: 413 };
  const o = rec.opts && typeof rec.opts === "object" ? rec.opts : {};
  const opts = { ...(ASPECTS.has(o.aspect) ? { aspect: o.aspect } : {}), ...(SHOWS.has(o.show) ? { show: o.show } : {}) };
  return { rec: { id, kind: rec.kind, title: String(rec.title || "Untitled slide show").slice(0, COLL_LIMITS.title), items, opts,
    created: typeof rec.created === "string" ? rec.created.slice(0, 40) : new Date().toISOString(), updated: ms(rec.updated) || Date.now() } };
}

const stamp = (r) => (r ? (r.deleted ? ms(r.deleted) : ms(r.updated)) : -1);
// later wins per id; tombstones older than 90 days are dropped
export function mergeCollections(have, add, now = Date.now()) {
  const out = { ...(have || {}) };
  for (const [id, r] of Object.entries(add || {})) if (stamp(r) > stamp(out[id])) out[id] = r;
  for (const [id, r] of Object.entries(out)) if (r.deleted && now - ms(r.deleted) > TOMB_DAYS * 86400e3) delete out[id];
  return out;
}

// a live slide show by id, or null (missing, a tombstone, another kind)
export function getShow(doc, id) {
  const r = doc && doc.collections && doc.collections[id];
  return r && !r.deleted && r.kind === "slides" ? r : null;
}

export async function loadCollections(env) {
  const o = await env.BUCKET.get(COLL_KEY);
  if (!o) return { doc: { v: 1, collections: {} }, etag: null, damaged: false };
  try {
    const d = JSON.parse(await o.text());
    if (d && d.collections && typeof d.collections === "object") return { doc: d, etag: o.etag, damaged: false };
  } catch { /* below */ }
  return { doc: { v: 1, collections: {} }, etag: o.etag, damaged: true };
}

export async function collectionsRoute(env, method, body) {
  if (method === "GET" || method === "HEAD") {
    const { doc, damaged } = await loadCollections(env);
    if (damaged) return json(500, { error: `${COLL_KEY} is damaged: fix it by hand` });
    return json(200, { v: 1, collections: doc.collections, synced: true });
  }
  if (method !== "PUT") return json(405, { error: "GET or PUT" });
  const sent = body && body.collections;
  if (!sent || typeof sent !== "object" || Array.isArray(sent)) return json(400, { error: "send {collections: {id: record}}" });
  const add = {};
  for (const [id, rec] of Object.entries(sent)) {
    const c = cleanCollection(id, rec);
    if (c.error) return json(c.status || 400, { error: c.error });
    add[id] = c.rec;
  }
  for (let i = 0; i < 4; i++) {
    const { doc, etag, damaged } = await loadCollections(env);
    if (damaged) return json(500, { error: `${COLL_KEY} is damaged: fix it by hand` });
    const collections = mergeCollections(doc.collections, add);
    if (Object.values(collections).filter((r) => !r.deleted).length > COLL_LIMITS.live) return json(413, { error: `at most ${COLL_LIMITS.live} collections` });
    const text = JSON.stringify({ v: 1, updated: new Date().toISOString(), collections }) + "\n";
    const meta = { httpMetadata: { contentType: "application/json; charset=utf-8" } };
    const put = etag ? await env.BUCKET.put(COLL_KEY, text, { ...meta, onlyIf: { etagMatches: etag } }) : await env.BUCKET.put(COLL_KEY, text, meta);
    if (put) return json(200, { v: 1, collections, synced: true });
  }
  return json(409, { error: "the collections changed meanwhile: try again" });
}
