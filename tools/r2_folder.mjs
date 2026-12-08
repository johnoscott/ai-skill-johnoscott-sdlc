// A stand-in for an R2 bucket binding, backed by a folder (a dir target): for the Worker's tests and for running the
// real Worker locally (worker_dev.mjs). get/head/put (with onlyIf.etagMatches)/delete/list, as the Worker uses them.
import { readFile, writeFile, mkdir, rm, stat, readdir } from "node:fs/promises";
import { createHash } from "node:crypto";
import { dirname, join, extname } from "node:path";

const TYPES = { ".html": "text/html; charset=utf-8", ".json": "application/json", ".js": "text/javascript", ".css": "text/css",
  ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".pdf": "application/pdf", ".txt": "text/plain; charset=utf-8",
  ".md": "text/markdown; charset=utf-8", ".webmanifest": "application/manifest+json" };

export function folderBucket(root) {
  const path = (k) => join(root, ...k.split("/"));
  const obj = (k, data) => {
    const etag = createHash("sha256").update(data).digest("hex").slice(0, 16);
    return { key: k, size: data.length, etag, httpEtag: `"${etag}"`, body: data,
      text: async () => data.toString("utf8"), json: async () => JSON.parse(data.toString("utf8")),
      arrayBuffer: async () => data.buffer.slice(data.byteOffset, data.byteOffset + data.length),
      writeHttpMetadata(h) { h.set("content-type", TYPES[extname(k).toLowerCase()] || "application/octet-stream"); } };
  };
  const read = async (k) => { try { if ((await stat(path(k))).isFile()) return await readFile(path(k)); } catch { /* none */ } return null; };
  return {
    async get(k) { const d = await read(k); return d ? obj(k, d) : null; },
    async head(k) { const d = await read(k); return d ? obj(k, d) : null; },
    async put(k, value, opts = {}) {
      const want = opts.onlyIf && opts.onlyIf.etagMatches;
      if (want) { const cur = await read(k); if (!cur || obj(k, cur).etag !== String(want).replace(/"/g, "")) return null; }
      const data = typeof value === "string" ? Buffer.from(value) : Buffer.from(value instanceof ArrayBuffer ? new Uint8Array(value) : value);
      await mkdir(dirname(path(k)), { recursive: true });
      await writeFile(path(k), data);
      return obj(k, data);
    },
    async delete(k) { await rm(path(k), { force: true }); },
    async list({ prefix = "" } = {}) {
      const out = [];
      const walk = async (dir, rel) => {
        for (const e of await readdir(dir, { withFileTypes: true }).catch(() => [])) {
          const r = rel ? `${rel}/${e.name}` : e.name;
          if (e.isDirectory()) await walk(join(dir, e.name), r); else if (r.startsWith(prefix)) out.push({ key: r });
        }
      };
      await walk(root, "");
      return { objects: out, truncated: false };
    },
  };
}
