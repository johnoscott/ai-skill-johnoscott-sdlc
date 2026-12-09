# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml"]
# ///
"""Try shares locally: the real Worker (tools/worker_dev.mjs) serves `make dev`'s preview copy (.dev/preview) on
localhost, and the real CLI shares into it. Nothing reaches the live site: the CLI runs with its own config
(.dev/share/artefacts.yaml), whose only target is that folder.

  uv run tools/dev_share.py serve [--port 8796]   # print your owner link, then run the Worker
  uv run tools/dev_share.py cli share <id>|--path <folder> …   /   cli shares [action …]
"""
import os
import secrets
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEV = ROOT / ".dev" / "share"
CFG = DEV / "artefacts.yaml"
SCRIPT = ROOT / "src" / "scripts" / "artefacts.py"


def setup(port: int) -> str:
    preview = ROOT / ".dev" / "preview"
    if not (preview / "_" / "index.json").exists():
        sys.exit("no preview yet: run `make dev` first (it builds .dev/preview)")
    DEV.mkdir(parents=True, exist_ok=True)
    CFG.write_text(yaml.safe_dump({"default": "dev-share", "targets": {"dev-share": {
        "backend": "dir", "path": str(preview), "serve": "worker", "base_url": f"http://localhost:{port}",
        "people": True, "push": True}}}))  # people shares (025) through worker_dev.mjs's stand-in for Access; banners (024)
    keyf = DEV / "keys" / "artefacts-dev-share.key"  # where artefacts.py looks under this config
    if not keyf.exists():
        keyf.parent.mkdir(parents=True, exist_ok=True)
        keyf.write_text(secrets.token_urlsafe(32) + "\n")
        keyf.chmod(0o600)
    return keyf.read_text().strip()


def main() -> None:
    args = sys.argv[1:]
    port = 8796
    if "--port" in args:
        i = args.index("--port")
        port = int(args[i + 1])
        del args[i:i + 2]
    key = setup(port)
    if args[:1] == ["serve"]:
        sys.path.insert(0, str(SCRIPT.parent))
        import artefacts as art  # noqa: E402
        if art.port_in_use(port):
            sys.exit(f"port {port} is in use by another program: pick another with --port N (and pass the same "
                     f"--port to `cli`, so links point at it)")
    env = {**os.environ, "SDLC_ARTEFACTS_CONFIG": str(CFG)}
    if args[:1] == ["cli"]:
        sys.exit(subprocess.run(["uv", "run", str(SCRIPT), *args[1:]], env=env, cwd=ROOT).returncode)
    if args[:1] != ["serve"]:
        sys.exit(__doc__)
    sys.path.insert(0, str(SCRIPT.parent))
    import artefacts as art  # noqa: E402  (for mint)
    owner = art.mint(key, "", 30 * 86400)
    print(f"owner (you): http://localhost:{port}/_auth?t={owner}", flush=True)
    print("share something: make share ARGS='share <id>'  (or --path <folder>; --to <email> for people); list: make share "
          "ARGS=shares", flush=True)
    print(f"people shares sign in at http://localhost:{port}/_for/ with any email (a local stand-in: no code is sent)",
          flush=True)
    os.execvpe("node", ["node", str(ROOT / "tools" / "worker_dev.mjs"), str(ROOT / ".dev" / "preview"), str(port)],
               {**env, "SIGNING_KEY": key})


if __name__ == "__main__":
    main()
