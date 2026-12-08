// Runs the artefacts Worker against a folder bucket, for pytest: node tests/worker_run.mjs <bucket folder> <key>, with a
// JSON list of requests on stdin ({path, method, cookie, headers, body}); prints one result each ({status, headers, body}).
import { folderBucket } from "../tools/r2_folder.mjs";

const [, , root, key] = process.argv;
const worker = (await import(new URL("../src/scripts/artefacts_worker/index.js", import.meta.url))).default;
const env = { SIGNING_KEY: key, BUCKET: folderBucket(root) };
let raw = "";
for await (const c of process.stdin) raw += c;
const out = [];
for (const q of JSON.parse(raw)) {
  const headers = { ...(q.headers || {}) };
  if (q.cookie) headers.cookie = q.cookie;
  const waits = [];
  const r = await worker.fetch(new Request("https://h.example" + q.path, { method: q.method || "GET", headers, body: q.body }), env,
    { waitUntil: (p) => waits.push(p) });
  await Promise.allSettled(waits);
  const h = {};
  r.headers.forEach((v, k) => { h[k] = v; });
  out.push({ status: r.status, headers: h, body: r.body ? await r.text() : "" });
}
console.log(JSON.stringify(out));
