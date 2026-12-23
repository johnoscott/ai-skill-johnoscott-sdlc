#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""Progress dashboards: one template, filled with one subject's data, drawn as a self-contained page.

A dashboard is two things kept apart:
  - its data: one JSON per dashboard in the neutral `sdlc.dashboard/1` shape (docs/proposals/dashboards.md), built
    from the ledger's own files and never edited by hand;
  - its template: a layout of shared parts at three sizes (S: a glance row, M: a card, L: a full page), kept as
    data in dashboard_templates/<name>.json, not drawn by hand per output.
dashboard_template.html is the one renderer: the page draws the layout over the data at S, M or L (from #S/#M/#L,
else the width it's given), in light and dark, loading nothing from the network. The same page is the live view,
the Deckosaurus widget and the snapshot archived at ship.

  dashboard.py check [--data F ...]          the templates (and any data files) are valid; exit 1 on a problem
  dashboard.py render --data F [--template T] [--size S|M|L] --out F
                                             one page from a data file (the template named in it, unless given)
  dashboard.py gallery --data-dir D --out DIR
                                             every template over the sample data in D, at every size, light and dark
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE_HTML = HERE / "dashboard_template.html"
TEMPLATES_DIR = HERE / "dashboard_templates"
SCHEMA = "sdlc.dashboard/1"
SIZES = ("S", "M", "L")
MAX_BYTES = 256 * 1024  # a dashboard's data, as a Deckosaurus widget source allows

# The data's top-level fields: the subject and its state, then one slot per kind of part.
TOP_FIELDS = {"schema", "id", "template", "subject", "generated", "status", "final", "sample", "options", "summary",
              "links", "sources", "progress", "phase", "steps", "checklist", "attention", "metrics", "lanes", "log",
              "releases", "rows", "trimmed"}
STATUSES = {"active", "waiting", "stalled", "failed", "ok", "shipped"}
# The shared parts, and the options each takes in a layout node.
PARTS = {
    "head": set(), "glance": set(), "progress": {"mini"}, "steps": {"max"}, "phases": set(),
    "attention": {"max", "quiet"}, "checklist": set(), "metrics": set(), "lanes": set(), "log": {"max"},
    "links": set(), "table": {"max"}, "releases": {"max"}, "timeline": {"max"},
}
LISTS = ("log", "attention", "steps", "rows", "releases", "checklist", "lanes", "links")  # trimmed, in this order


class Fail(Exception):
    pass


def template_names() -> list[str]:
    return sorted(p.stem for p in TEMPLATES_DIR.glob("*.json"))


def load_template(name: str) -> dict:
    path = TEMPLATES_DIR / f"{name}.json"
    if not path.is_file():
        raise Fail(f"no template {name!r} (there are: {', '.join(template_names())})")
    return json.loads(path.read_text(encoding="utf-8"))


def _walk(node, where: str, options: set[str], problems: list[str]) -> None:
    if isinstance(node, list):
        if not node or node[0] not in PARTS:
            problems.append(f"{where}: unknown part {node[0] if node else '(empty)'!r}")
            return
        part = node[0]
        if len(node) < 2 or not isinstance(node[1], str) or not node[1].startswith("/"):
            problems.append(f"{where}: {part} needs a data path like /progress")
        elif node[1] != "/" and node[1].split("/")[1] not in TOP_FIELDS:
            problems.append(f"{where}: {part} reads {node[1]}, which isn't a field of {SCHEMA}")
        extra = set((node[2] if len(node) > 2 and isinstance(node[2], dict) else {}).keys()) - PARTS[part]
        if extra:
            problems.append(f"{where}: {part} takes no option {', '.join(sorted(extra))}")
        return
    if not isinstance(node, dict):
        problems.append(f"{where}: a node is a part [name, path, options] or a row/col/box")
        return
    unknown = set(node) - {"row", "col", "box", "when"}
    if unknown:
        problems.append(f"{where}: unknown key(s) {', '.join(sorted(unknown))}")
    if ("row" in node) == ("col" in node):
        problems.append(f"{where}: give exactly one of row or col")
    if node.get("when") and node["when"] not in options:
        problems.append(f"{where}: when {node['when']!r} isn't one of the template's options")
    for i, kid in enumerate(node.get("row") or node.get("col") or []):
        _walk(kid, f"{where}.{i}", options, problems)


def check_template(t: dict, name: str = "") -> list[str]:
    name = name or t.get("template", "?")
    problems = []
    for k in ("template", "version", "title", "subject", "sizes"):
        if k not in t:
            problems.append(f"{name}: missing {k}")
    if name and t.get("template") not in (None, name):
        problems.append(f"{name}: says template {t.get('template')!r}")
    opts = set((t.get("options") or {}).keys())
    for size in SIZES:
        if size not in (t.get("sizes") or {}):
            problems.append(f"{name}: no {size} layout")
        else:
            _walk(t["sizes"][size], f"{name}.{size}", opts, problems)
    return problems


def check_data(d: dict, where: str = "data") -> list[str]:
    problems = []
    if d.get("schema") != SCHEMA:
        problems.append(f"{where}: schema is {d.get('schema')!r}, not {SCHEMA}")
    for k in ("id", "template", "subject", "generated"):
        if not d.get(k):
            problems.append(f"{where}: missing {k}")
    unknown = set(d) - TOP_FIELDS
    if unknown:
        problems.append(f"{where}: unknown field(s) {', '.join(sorted(unknown))}")
    if d.get("status") and d["status"] not in STATUSES:
        problems.append(f"{where}: status {d['status']!r} isn't one of {', '.join(sorted(STATUSES))}")
    if d.get("template") and d["template"] not in template_names():
        problems.append(f"{where}: no template {d['template']!r}")
    size = len(json.dumps(d, ensure_ascii=False).encode())
    if size > MAX_BYTES:
        problems.append(f"{where}: {size} bytes, over {MAX_BYTES} (trim() it)")
    return problems


def trim(d: dict, limit: int = MAX_BYTES) -> dict:
    """The data under `limit` bytes: the longest lists are halved (oldest log lines first) until it fits; what was
    cut is noted under `trimmed`."""
    d = json.loads(json.dumps(d))
    cut: dict[str, int] = {}
    while len(json.dumps(d, ensure_ascii=False).encode()) > limit:
        name = max((k for k in LISTS if isinstance(d.get(k), list) and len(d[k]) > 1), key=lambda k: len(json.dumps(d[k])),
                   default=None)
        if not name:
            break
        keep = len(d[name]) // 2
        cut[name] = cut.get(name, 0) + len(d[name]) - keep
        d[name] = d[name][:keep]
    if cut:
        d["trimmed"] = cut
    return d


def summary_text(d: dict) -> str:
    """One line that reads without the script (and in a thumbnail): the subject, its progress, what needs the owner."""
    s, sm = d.get("subject") or {}, d.get("summary") or {}
    bits = [s.get("title") or d.get("id", "")]
    if sm.get("label"):
        bits.append(sm["label"])
    if sm.get("total"):
        bits.append(f"{sm.get('done', 0)} of {sm['total']}")
    if sm.get("needs"):
        bits.append(f"{sm['needs']} need you")
    return " · ".join(str(b) for b in bits if b)


def _json_in_script(obj) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def render_page(t: dict, d: dict, size: str = "L") -> str:
    layout = {"template": t["template"], "sizes": t["sizes"], "size": size,
              "option_defaults": t.get("options") or {}}
    title = f"{(d.get('subject') or {}).get('title') or d.get('id')} · {t['title']}"
    return (TEMPLATE_HTML.read_text(encoding="utf-8")
            .replace("@TITLE@", html.escape(title))
            .replace("@SUMMARY@", html.escape(summary_text(d)))
            .replace("/*@LAYOUT@*/null", _json_in_script(layout))
            .replace("/*@DATA@*/null", _json_in_script(trim(d))))


def write_if_changed(path: Path, text: str) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return False
    path.write_text(text, encoding="utf-8")
    return True


# ----------------------------------------------------------------- the gallery (every template, size and theme)

GALLERY_CSS = """
:root { color-scheme: light dark; --bg: #f1efe9; --fg: #1d1c19; --muted: #6b6860; --line: #e2dfd6; }
@media (prefers-color-scheme: dark) { :root { --bg: #121210; --fg: #ecebe6; --muted: #9c998f; --line: #34322d; } }
body { margin: 0; background: var(--bg); color: var(--fg); font: 15px/1.5 ui-sans-serif, system-ui, -apple-system, sans-serif; }
.wrap { max-width: 1320px; margin: 0 auto; padding: 28px 28px 80px; }
h1 { margin: 0 0 .2em; } h2 { margin: 2.2em 0 .2em; } p { color: var(--muted); max-width: 90ch; }
nav { display: flex; gap: 6px; flex-wrap: wrap; margin: 12px 0; } nav a { color: var(--muted); font-size: 14px; }
.theme { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; align-items: start; }
.theme > div > b { display: block; font-size: 12px; text-transform: uppercase; letter-spacing: .05em; color: var(--muted); margin: 10px 0 6px; }
.lab { font-size: 11px; color: var(--muted); margin: 8px 0 4px; text-transform: uppercase; letter-spacing: .05em; }
iframe { display: block; border: 0; border-radius: 10px; box-shadow: 0 0 0 1px var(--line); width: 100%; background: transparent; }
iframe.S { height: 44px; max-width: 380px; box-shadow: none; } iframe.M { max-width: 340px; height: 320px; } iframe.L { height: 560px; }
.big { margin-top: 12px; }
"""

GALLERY_JS = """
addEventListener("message", (e) => {
  const m = e.data && e.data.sdlcDashboard; if (!m) return;
  for (const f of document.querySelectorAll("iframe")) {
    if (f.contentWindow !== e.source || f.classList.contains("S")) continue;
    const h = Math.max(40, Math.min(4000, m.height + 2));  // the content's height, bounded
    if (Math.abs(parseFloat(f.style.height || 0) - h) >= 2) f.style.height = h + "px";
  }
});
"""


def gallery(data_dir: Path, out: Path) -> dict:
    """index.html (every template at S, M and L, light and dark) and one page per template, from the sample data."""
    pages, problems = [], []
    for name in template_names():
        t = load_template(name)
        src = data_dir / f"{name}.json"
        if not src.is_file():
            problems.append(f"no sample data {src}")
            continue
        d = json.loads(src.read_text(encoding="utf-8"))
        problems += check_data(d, src.name) + check_template(t, name)
        write_if_changed(out / f"{name}.html", render_page(t, d))
        pages.append((name, t))
    sections = []
    for name, t in pages:
        cols = []
        for theme in ("light", "dark"):
            cols.append(f'<div><b>{theme}</b><div class="lab">S · glance row</div>'
                        f'<iframe class="S" src="{name}.html?theme={theme}#S" title="{t["title"]} S {theme}"></iframe>'
                        f'<div class="lab">M · card</div><iframe class="M" src="{name}.html?theme={theme}#M" '
                        f'title="{t["title"]} M {theme}"></iframe></div>')
        sections.append(
            f'<section id="{name}"><h2>{html.escape(t["title"])}</h2><p>{html.escape(t.get("description", ""))} '
            f'<a href="{name}.html">Open the page</a>.</p><div class="theme">{"".join(cols)}</div>'
            + "".join(f'<div class="lab big">L · full page, {theme}</div><iframe class="L" src="{name}.html?theme={theme}#L" '
                      f'title="{t["title"]} L {theme}"></iframe>' for theme in ("light", "dark"))
            + "</section>")
    nav = "".join(f'<a href="#{n}">{html.escape(t["title"])}</a>' for n, t in pages)
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, '
            f'initial-scale=1"><title>Progress dashboards: the template gallery</title><style>{GALLERY_CSS}</style></head>'
            f'<body><div class="wrap"><h1>Progress dashboards: the template gallery</h1><p>Every template ({len(pages)}) '
            f'drawn by the one renderer over sample data, at its three sizes, in light and dark. Each frame is the same '
            f'page with <code>#S</code>, <code>#M</code> or <code>#L</code> and <code>?theme=</code>; nothing is loaded '
            f'from the network. The repos, steps, numbers and times are sample data.</p><nav>{nav}</nav>'
            f'{"".join(sections)}</div><script>{GALLERY_JS}</script></body></html>\n')
    write_if_changed(out / "index.html", page)
    return {"out": str(out), "templates": [n for n, _ in pages], "problems": problems, "ok": not problems}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="dashboard.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("check")
    s.add_argument("--data", nargs="*", default=[])
    s = sub.add_parser("render")
    s.add_argument("--data", required=True)
    s.add_argument("--template")
    s.add_argument("--size", choices=SIZES, default="L")
    s.add_argument("--out", required=True)
    s = sub.add_parser("gallery")
    s.add_argument("--data-dir", required=True)
    s.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "check":
            problems = [p for n in template_names() for p in check_template(load_template(n), n)]
            for f in a.data:
                problems += check_data(json.loads(Path(f).read_text(encoding="utf-8")), f)
            out = {"templates": template_names(), "problems": problems, "ok": not problems}
        elif a.cmd == "render":
            d = json.loads(Path(a.data).read_text(encoding="utf-8"))
            t = load_template(a.template or d.get("template", ""))
            changed = write_if_changed(Path(a.out), render_page(t, d, a.size))
            out = {"out": a.out, "template": t["template"], "changed": changed, "problems": check_data(d), "ok": True}
        else:
            out = gallery(Path(a.data_dir), Path(a.out))
    except (Fail, OSError, ValueError) as e:
        out = {"ok": False, "error": str(e)}
    if a.json:
        print(json.dumps(out, indent=1))
    else:
        for p in out.get("problems") or []:
            print(f"✗ {p}", file=sys.stderr)
        print(out.get("error") or ("ok" if out.get("ok") else "problems found"), file=sys.stderr if not out.get("ok") else sys.stdout)
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
