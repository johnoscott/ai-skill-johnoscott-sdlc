#!/usr/bin/env bash
# Build a sample artefacts set — three repos in two groups, many versions — published to a local
# folder that stands in for the bucket, then (optionally) serve it so the viewer can be reviewed.
#
#   tools/artefacts_sample.sh <out-dir> [--serve PORT]
#
# <out-dir>/bucket   what R2 would hold (open http://localhost:PORT/_/ when served)
# <out-dir>/repos    the sample repos the artefacts were published from (real git history)
# <out-dir>/user.yaml the throwaway user config (a `dir` target); your real config is not touched
set -euo pipefail

OUT="${1:?usage: artefacts_sample.sh <out-dir> [--serve PORT]}"
PORT=""
[[ "${2:-}" == "--serve" ]] && PORT="${3:-8765}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
SCRIPT="$HERE/src/scripts/artefacts.py"

rm -rf "$OUT"
mkdir -p "$OUT/repos"
OUT="$(cd "$OUT" && pwd)"
export SDLC_ARTEFACTS_CONFIG="$OUT/user.yaml"
export GIT_AUTHOR_NAME="Sample" GIT_AUTHOR_EMAIL="sample@example.invalid"
export GIT_COMMITTER_NAME="Sample" GIT_COMMITTER_EMAIL="sample@example.invalid"

a() { uv run --quiet "$SCRIPT" "$@"; }
commit() { git add -A && git commit -qm "$1"; }
publish() { SDLC_AGENT="$1" a publish "$2" >/dev/null && echo "  published $2 ($1)"; }

a setup target --name sample --backend dir --path "$OUT/bucket" --default >/dev/null

new_repo() {  # new_repo <owner> <name>
  local dir="$OUT/repos/$2"
  git init -q -b main "$dir"
  git -C "$dir" remote add origin "git@github.com:$1/$2.git"
  cd "$dir"
  a init >/dev/null
  commit "artefacts: init"
}

# ---------------------------------------------------------------- 1. johnoscott/sdlc-skill-pack
echo "johnoscott/sdlc-skill-pack"
new_repo johnoscott sdlc-skill-pack

# an HTML page with diagrams: the real CONCEPTS.html, three versions
a new concepts --kind html --title "SDLC skill pack — concepts" >/dev/null
cp "$HERE/CONCEPTS.html" artefacts/concepts/index.html
sed -i '' 's/<h1>Concepts<\/h1>/<h1>Concepts (draft)<\/h1>/' artefacts/concepts/index.html
commit "Concepts: first draft"
publish claude concepts
cp "$HERE/CONCEPTS.html" artefacts/concepts/index.html
commit "Concepts: diagrams fixed, adopt section added"
publish claude concepts
sed -i '' 's/<h1>Concepts<\/h1>/<h1>Concepts<\/h1><p class="lede"><strong>v3:<\/strong> board and artefacts skills proposed.<\/p>/' artefacts/concepts/index.html
commit "Concepts: note the two new skills"
publish john concepts

# markdown documents: the two proposals, as they evolved
a new board-proposal --title "Proposal: board (work tracks)" >/dev/null
head -60 "$HERE/docs/proposals/board.md" > artefacts/board-proposal/index.md
commit "Board proposal: first half"
publish claude board-proposal
cp "$HERE/docs/proposals/board.md" artefacts/board-proposal/index.md
commit "Board proposal: complete"
publish claude board-proposal

a new artefacts-proposal --title "Proposal: artefacts" >/dev/null
cp "$HERE/docs/proposals/artefacts.md" artefacts/artefacts-proposal/index.md
commit "Artefacts proposal"
publish claude artefacts-proposal

# a feature's artefact, symlinked from its feature folder
mkdir -p changes/101-PLUGIN-NAMESPACE && echo "# 101 — plugin namespace" > changes/101-PLUGIN-NAMESPACE/101.00-PROMPT.md
commit "feature 101: open"
a new design --feature 101 --title "Plugin namespace — design" >/dev/null
cat > artefacts/101-design/index.md <<'MD'
# Plugin namespace — design

**Problem.** Claude Code's own `/ship` collides with ours.

**Decision.** Ship the pack as a plugin, so every skill is `/<namespace>:<skill>`.

| Option | Clash-free | Works for every vendor |
|---|---|---|
| `--prefix sdlc-` | yes | yes |
| plugin `/sdlc:x` | yes | Claude Code only |

```bash
uv run sdlc install -v claude-plugin --scope user --namespace sdlc
```
MD
commit "101: design"
publish claude 101-design
sed -i '' 's/Claude Code only |/Claude Code only (others keep --prefix) |/' artefacts/101-design/index.md
echo -e "\n**Status.** Built and installed; validated with \`claude plugin validate\`." >> artefacts/101-design/index.md
commit "101: design — final"
publish claude 101-design

# ---------------------------------------------------------------- 2. johnoscott/isometric-diagrams
echo "johnoscott/isometric-diagrams"
new_repo johnoscott isometric-diagrams

# a PDF (a tiny, valid one-page PDF)
python3 - <<'PY'
def pdf(text):
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    stream = f"BT /F1 28 Tf 72 760 Td ({text}) Tj ET".encode()
    objs[3] = f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream"
    out, offs = bytearray(b"%PDF-1.4\n"), []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n".encode() + (o if isinstance(o, bytes) else o.encode()) + b"\nendobj\n"
    x = len(out)
    out += f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode() + b"".join(f"{o:010d} 00000 n \n".encode() for o in offs)
    out += f"trailer << /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n".encode()
    return bytes(out)
open("artefacts/engine-spec.pdf", "wb").write(pdf("Isometric engine - release checklist"))
PY
uv run --quiet --with pyyaml python - <<'PY'
import yaml
p = "artefacts/artefacts.yaml"; c = yaml.safe_load(open(p))
c["artefacts"]["engine-spec"] = {"title": "Engine release checklist (PDF)", "source": "artefacts/engine-spec.pdf", "kind": "pdf"}
yaml.safe_dump(c, open(p, "w"), sort_keys=False)
PY
commit "Engine release checklist"
publish claude engine-spec

# an HTML page with its own assets (an SVG beside it)
a new motion-demo --kind html --title "Motion — demo page" >/dev/null
mkdir -p artefacts/motion-demo/img
cat > artefacts/motion-demo/img/cube.svg <<'SVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200"><polygon points="100,20 180,60 100,100 20,60" fill="#e08a5f"/><polygon points="20,60 100,100 100,180 20,140" fill="#b4562d"/><polygon points="180,60 100,100 100,180 180,140" fill="#7a3a1d"/></svg>
SVG
cat > artefacts/motion-demo/index.html <<'HTML'
<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Motion — demo</title>
<style>body{font:16px/1.5 system-ui;margin:40px;background:#fbfaf7;color:#1d1d1b}img{width:180px;animation:spin 6s linear infinite}@keyframes spin{to{transform:rotate(360deg)}}</style></head>
<body><h1>Motion — demo</h1><p>An HTML artefact with an asset beside it (<code>img/cube.svg</code>).</p><img src="img/cube.svg" alt="an isometric cube"></body></html>
HTML
commit "Motion demo page"
publish isodiag motion-demo
sed -i '' 's/6s linear/2s linear/; s/<\/p>/ Now spinning faster.<\/p>/' artefacts/motion-demo/index.html
commit "Motion demo: faster"
publish isodiag motion-demo
# … the faster spin was a mistake: roll back to the first version
first=$(git log --format=%h -n1 --skip=1 -- artefacts/motion-demo | cut -c1-7)
a rollback motion-demo "$first" >/dev/null && echo "  rolled back motion-demo to $first"

# ---------------------------------------------------------------- 3. roundrect/company
echo "roundrect/company"
new_repo roundrect company
a new board-review --title "Weekly board review" >/dev/null
printf '# Weekly board review — w48\n\n- motion/M4 shipped\n- cloud-editor/M5 blocked on a decision\n' > artefacts/board-review/index.md
commit "Board review w48"
publish hobs board-review
printf '# Weekly board review — w49\n\n- isometric-engine 0.60 tagged\n- user-testing round 3 booked\n' > artefacts/board-review/index.md
commit "Board review w49"
publish hobs board-review
a new old-plan --title "Retired plan" >/dev/null
commit "Old plan"
publish hobs old-plan
a unpublish old-plan >/dev/null && echo "  unpublished old-plan (versions kept)"

echo
echo "bucket:  $OUT/bucket"
echo "repos:   $OUT/repos"
if [[ -n "$PORT" ]]; then
  echo "viewer:  http://localhost:$PORT/_/"
  cd "$OUT/bucket" && exec python3 -m http.server "$PORT" --bind 127.0.0.1
fi
