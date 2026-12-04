// Runs the artefacts Worker against a fake bucket: node tests/worker_check.mjs <worker.js> <key> <token-all> <token-scoped>
const [, , path, key, all, scoped] = process.argv;
const worker = (await import(path)).default;
const objects = { "index.html": "root", "g/p/x/index.html": "x", "g/p/y/index.html": "y", "_v/g/p/x/c1/index.html": "v1",
  "_viewer/app.js": "js", "_sdlc/index-check/index.html": "probe" };
const BUCKET = {
  async get(k) { return k in objects ? { body: objects[k], httpEtag: '"e"', writeHttpMetadata(h) { h.set("content-type", "text/html"); } } : null; },
  async head(k) { return k in objects ? {} : null; },
};
const env = { SIGNING_KEY: key, BUCKET };
const go = async (p, cookie, e = env) => worker.fetch(new Request("https://h.example" + p, { headers: cookie ? { cookie } : {} }), e);
const cookieOf = (r) => (r.headers.get("set-cookie") || "").split(";")[0];
const out = {};
out.anon_root = (await go("/")).status;
out.anon_probe = (await go("/_sdlc/index-check/")).status;
out.nokey = (await go("/", null, { BUCKET })).status;
const a = await go("/_auth?t=" + all);
out.auth_all = [a.status, a.headers.get("location")];
const c = cookieOf(a);
out.all_root = (await go("/", c)).status;
out.all_y = (await go("/g/p/y/", c)).status;
out.bad = (await go("/_auth?t=" + all.slice(0, -2) + "xx")).status;
const s = await go("/_auth?t=" + scoped);
out.scoped_loc = s.headers.get("location");
const sc = cookieOf(s);
out.scoped_x = (await go("/g/p/x/", sc)).status;
out.scoped_version = (await go("/_v/g/p/x/c1/", sc)).status;
out.scoped_viewer = (await go("/_viewer/app.js", sc)).status;
out.scoped_y = (await go("/g/p/y/", sc)).status;
out.scoped_root = (await go("/", sc)).status;
out.redirect = (await go("/g/p/x", c)).status;
out.missing = (await go("/nope/", c)).status;
console.log(JSON.stringify(out));
