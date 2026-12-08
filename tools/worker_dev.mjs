// Runs the real artefacts Worker on localhost against a folder bucket, so share links can be tried in a browser
// with nothing published: node tools/worker_dev.mjs <bucket folder> <port> (SIGNING_KEY from the environment).
// `make dev-share` sets it up. Access is off here: you're the owner through a signin link (it prints one).
import { createServer } from "node:http";
import { folderBucket } from "./r2_folder.mjs";

const [, , root, port = "8796"] = process.argv;
const worker = (await import(new URL("../src/scripts/artefacts_worker/index.js", import.meta.url))).default;
const env = { SIGNING_KEY: process.env.SIGNING_KEY, BUCKET: folderBucket(root) };
if (!env.SIGNING_KEY) { console.error("SIGNING_KEY isn't set"); process.exit(2); }
createServer(async (req, res) => {
  const chunks = [];
  for await (const c of req) chunks.push(c);
  const body = chunks.length ? Buffer.concat(chunks) : undefined;
  const waits = [];
  const request = new Request(`http://localhost:${port}${req.url}`, { method: req.method, headers: req.headers,
    body: req.method === "GET" || req.method === "HEAD" ? undefined : body });
  try {
    const r = await worker.fetch(request, env, { waitUntil: (p) => waits.push(p), passThroughOnException() {} });
    const headers = {};
    r.headers.forEach((v, k) => { headers[k] = k === "set-cookie" ? v.replace(/;\s*Secure/i, "") : v; });  // http on localhost
    res.writeHead(r.status, headers);
    res.end(r.body ? Buffer.from(await r.arrayBuffer()) : undefined);
  } catch (e) {
    res.writeHead(500, { "content-type": "text/plain" }); res.end(String(e && e.stack || e));
  }
  await Promise.allSettled(waits);
}).listen(Number(port), "127.0.0.1", () => console.log(`worker at http://localhost:${port}/ (bucket ${root})`));
