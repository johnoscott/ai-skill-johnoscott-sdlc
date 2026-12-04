/* Artefacts viewer: one static app, loaded by every node's _/index.html.
 * It reads the node's index.json (beside the page) and shows either the node's children or, for an
 * artefact, its current version and every version kept in the bucket. No server, no build step. */
(function () {
  const app = document.getElementById("app");
  const ROOT = app.dataset.root || "../"; // from this page up to the target's root
  const PATH = app.dataset.path || "";
  const el = (tag, attrs = {}, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "class") n.className = v; else if (k.startsWith("on")) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v);
    }
    for (const kid of kids.flat()) if (kid !== null && kid !== undefined && kid !== false) n.append(kid.nodeType ? kid : String(kid));
    return n;
  };
  const when = (iso) => iso ? new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "—";
  const size = (b) => b == null ? "" : b < 1024 ? `${b} B` : b < 1048576 ? `${(b / 1024).toFixed(1)} KB` : `${(b / 1048576).toFixed(1)} MB`;
  const at = (...parts) => ROOT + parts.filter(Boolean).join("/");
  const viewerOf = (path) => path ? at(path, "_") + "/" : ROOT; // the root is its own page

  function crumbs(path) {
    const parts = path ? path.split("/") : [];
    const nav = el("nav", { class: "crumbs" }, el("a", { href: viewerOf("") }, "Artefacts"));
    parts.forEach((p, i) => {
      nav.append(el("span", { class: "sep" }, "/"));
      const sub = parts.slice(0, i + 1).join("/");
      nav.append(i === parts.length - 1 ? el("strong", {}, p) : el("a", { href: viewerOf(sub) }, p));
    });
    return nav;
  }

  // Document-type icons: shown when an artefact has no thumbnail (or it hasn't loaded).
  const TYPES = {
    md: { label: "Markdown", ext: ".md", color: "#3d6fb4", glyph: "M↓" },
    html: { label: "HTML page", ext: ".html", color: "#b4562d", glyph: "</>" },
    pdf: { label: "PDF", ext: ".pdf", color: "#c0392b", glyph: "PDF" },
    folder: { label: "Folder", ext: "", color: "#8a8577", glyph: "" },
  };
  const typeOf = (c) => TYPES[c.type] || (c.kind === "artefact" ? TYPES.html : TYPES.folder);
  function icon(t, size = 56) {
    const svg = (inner) => {
      const n = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      n.setAttribute("viewBox", "0 0 48 56"); n.setAttribute("width", size); n.setAttribute("height", Math.round(size * 56 / 48));
      n.setAttribute("aria-hidden", "true"); n.innerHTML = inner; return n;
    };
    if (t === TYPES.folder) {
      return svg(`<path d="M3 12a4 4 0 0 1 4-4h11l5 5h18a4 4 0 0 1 4 4v27a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4z" fill="${t.color}" opacity=".85"/>`);
    }
    return svg(`<path d="M6 2h25l13 13v37a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2z" fill="var(--card)" stroke="var(--line)" stroke-width="2"/>
      <path d="M31 2v11a2 2 0 0 0 2 2h11" fill="none" stroke="var(--line)" stroke-width="2"/>
      <rect x="4" y="30" width="40" height="16" rx="2" fill="${t.color}"/>
      <text x="24" y="42" text-anchor="middle" font-family="ui-monospace,Menlo,monospace" font-size="10" font-weight="700" fill="#fff">${t.glyph}</text>`);
  }
  function picture(c, cls) {
    const t = typeOf(c);
    const box = el("div", { class: `thumb ${cls || ""}` });
    const fallback = () => box.replaceChildren(el("div", { class: "icon" }, icon(t)));
    if (c.thumb) {
      const img = el("img", { src: at(c.thumb), alt: "", loading: "lazy" });
      img.addEventListener("error", fallback);
      box.append(img);
    } else fallback();
    return box;
  }
  const suffix = (c) => el("span", { class: "ext", title: c.source || "" }, c.source ? c.source.split("/").pop() : typeOf(c).ext || "folder");

  // Grid (thumbnails) or list, remembered per browser.
  const VIEW_KEY = "sdlc-artefacts-view";
  const VIEWS = ["grid", "list", "carousel"];
  const getView = () => { try { const v = localStorage.getItem(VIEW_KEY); return VIEWS.includes(v) ? v : "grid"; } catch { return "grid"; } };
  const setView = (v) => { try { localStorage.setItem(VIEW_KEY, v); } catch { /* private mode */ } };

  function renderNode(node) {
    const kids = Object.entries(node.children || {}).sort((a, b) => (b[1].updated || "").localeCompare(a[1].updated || ""));
    // Search: this page's items only, by title, name, file, feature or commit.
    let q = "";
    const hay = ([name, c]) => [c.title, name, c.source, c.feature && `feature ${c.feature}`, c.current, c.type]
      .filter(Boolean).join(" ").toLowerCase();
    const shown = () => {
      const words = q.toLowerCase().split(/\s+/).filter(Boolean);
      return kids.filter((k) => words.every((w) => hay(k).includes(w)));
    };
    let folders = [], items = [];
    const href = (name) => viewerOf(node.path ? `${node.path}/${name}` : name);
    const current = (c) => c.unpublished ? "unpublished" : el("code", {}, (c.current || "—").slice(0, 7));
    document.title = `${node.title || "Artefacts"} · Artefacts`;

    const grid = () => [
      folders.length ? el("div", { class: "folders" }, folders.map(([name, c]) =>
        el("a", { class: "folder", href: href(name) }, icon(TYPES.folder, 30),
          el("span", {}, el("strong", {}, c.title || name), el("span", { class: "muted" }, `updated ${when(c.updated)}`))))) : null,
      items.length ? el("div", { class: "cards" }, items.map(([name, c]) =>
        el("a", { class: `card${c.unpublished ? " gone" : ""}`, href: href(name) },
          picture(c),
          el("div", { class: "meta" },
            el("strong", {}, c.title || name),
            el("div", { class: "line" }, suffix(c), c.feature ? el("span", { class: "tag" }, `feature ${c.feature}`) : null),
            el("div", { class: "line muted" }, current(c), ` · ${when(c.updated)}`))))) : null];

    // List view: every column heading sorts (click again to reverse). Remembered per browser.
    const SORT_KEY = "sdlc-artefacts-sort";
    const COLS = {
      name: { label: "Name", val: ([n, c]) => (c.title || n).toLowerCase(), first: "asc" },
      file: { label: "File", val: ([, c]) => (c.source ? c.source.split("/").pop() : "").toLowerCase(), first: "asc" },
      current: { label: "Current", val: ([, c]) => c.unpublished ? "" : (c.current || ""), first: "asc" },
      updated: { label: "Updated", val: ([, c]) => c.updated || "", first: "desc" },
    };
    let sort = (() => { try { const v = JSON.parse(localStorage.getItem(SORT_KEY)); if (v && COLS[v.col]) return v; } catch { /* none */ } return { col: "updated", dir: "desc" }; })();
    const sorted = (rows) => {
      const f = COLS[sort.col].val, k = sort.dir === "asc" ? 1 : -1;
      return [...rows].sort((a, b) => k * f(a).localeCompare(f(b), undefined, { numeric: true }));
    };
    const heading = (col) => {
      const on = sort.col === col;
      const arrow = on ? (sort.dir === "asc" ? "▲" : "▼") : "";
      return el("th", { "aria-sort": on ? (sort.dir === "asc" ? "ascending" : "descending") : "none" },
        el("button", { type: "button", class: `sort${on ? " on" : ""}`, title: `Sort by ${COLS[col].label.toLowerCase()}`,
          onclick: () => {
            sort = on ? { col, dir: sort.dir === "asc" ? "desc" : "asc" } : { col, dir: COLS[col].first };
            try { localStorage.setItem(SORT_KEY, JSON.stringify(sort)); } catch { /* private mode */ }
            show();
          } }, COLS[col].label, el("span", { class: "arrow", "aria-hidden": "true" }, arrow)));
    };
    const list = () => folders.length + items.length === 0 ? null : el("table", { class: "list" },
      el("thead", {}, el("tr", {}, el("th", {}, ""), ...["name", "file", "current", "updated"].map(heading))),
      el("tbody", {}, [...sorted(folders), ...sorted(items)].map(([name, c]) => {
        const isArt = c.kind === "artefact";
        return el("tr", { class: c.unpublished ? "gone" : "" },
          el("td", { class: "ico" }, isArt ? picture(c, "tiny") : icon(TYPES.folder, 22)),
          el("td", {}, el("a", { href: href(name) }, c.title || name), c.feature ? el("span", { class: "tag" }, `feature ${c.feature}`) : null),
          el("td", {}, isArt ? suffix(c) : el("span", { class: "muted" }, "folder")),
          el("td", {}, isArt ? current(c) : ""),
          el("td", {}, when(c.updated)));
      })));

    // Carousel: one artefact at a time, live in a frame (the page, or a PDF itself), with a strip to jump.
    let pos = 0;
    const liveUrl = (name, c) => {
      const path = node.path ? `${node.path}/${name}` : name;
      const file = c.type === "pdf" && c.source ? c.source.split("/").pop() : "";
      return file ? at(path, file) : at(path) + "/";
    };
    const carousel = () => {
      const tiles = grid()[0];  // folders stay as tiles above
      if (!items.length) return [tiles];
      pos = Math.min(Math.max(pos, 0), items.length - 1);
      const [name, c] = items[pos];
      const go = (d) => { pos = (pos + d + items.length) % items.length; show(); };
      const arrow = (d, label, glyph) => el("button", { type: "button", class: "nav", title: label, "aria-label": label,
        onclick: () => go(d), disabled: items.length < 2 }, glyph);
      const strip = el("div", { class: "strip" }, items.map(([n, ci], i) =>
        el("button", { type: "button", class: `pick${i === pos ? " on" : ""}`, title: ci.title || n,
          "aria-label": `Show ${ci.title || n}`, onclick: () => { pos = i; show(); } }, picture(ci, "tiny"))));
      requestAnimationFrame(() => {  // centre the chosen thumbnail in the strip, without scrolling the page
        const on = strip.querySelector(".on");
        if (on) strip.scrollLeft = on.offsetLeft - strip.offsetLeft - (strip.clientWidth - on.offsetWidth) / 2;
      });
      return [tiles, el("section", { class: "carousel" },
        c.unpublished
          ? el("div", { class: "slide gone" }, picture(c), el("p", { class: "muted" }, "Unpublished: every version is still kept."))
          : el("iframe", { class: `slide${c.type === "pdf" ? " pdf" : ""}`, src: liveUrl(name, c), title: c.title || name }),
        el("div", { class: "caption" },
          el("div", {}, el("a", { href: viewerOf(node.path ? `${node.path}/${name}` : name) }, el("strong", {}, c.title || name)),
            " ", suffix(c), c.feature ? el("span", { class: "tag" }, `feature ${c.feature}`) : null),
          el("div", { class: "navs" },
            el("span", { class: "muted" }, c.unpublished ? "unpublished" : el("code", {}, (c.current || "—").slice(0, 7)),
              ` · ${when(c.updated)}`),
            arrow(-1, "Previous (←)", "‹"),
            el("span", { class: "pos" }, `${pos + 1} / ${items.length}`),
            arrow(1, "Next (→)", "›"))),
        strip)];
    };
    document.addEventListener("keydown", (e) => {
      if (view !== "carousel" || !items.length || /INPUT|TEXTAREA/.test(document.activeElement.tagName)) return;
      if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
        e.preventDefault();
        pos = (pos + (e.key === "ArrowRight" ? 1 : -1) + items.length) % items.length;
        show();
      }
    });

    const body = el("div", {});
    const buttons = {};
    let view = getView();
    const count = el("p", { class: "muted" });
    const show = (v = view) => {
      view = v;
      setView(v);
      const hits = shown();
      folders = hits.filter(([, c]) => c.kind !== "artefact");
      items = hits.filter(([, c]) => c.kind === "artefact");
      count.textContent = q
        ? `${hits.length} of ${kids.length} item${kids.length === 1 ? "" : "s"} match`
        : `${kids.length} item${kids.length === 1 ? "" : "s"} · updated ${when(node.updated)}`;
      const content = (v === "list" ? [list()] : v === "carousel" ? carousel() : grid()).filter(Boolean);
      body.replaceChildren(...(content.length ? content : [el("p", { class: "muted empty" }, `Nothing here matches “${q}”.`)]));
      for (const [k, btn] of Object.entries(buttons)) btn.setAttribute("aria-pressed", String(k === v));
    };
    const toggle = el("div", { class: "toggle", role: "group", "aria-label": "View" },
      buttons.grid = el("button", { type: "button", title: "Thumbnails", onclick: () => show("grid") }, "▦ Thumbnails"),
      buttons.list = el("button", { type: "button", title: "List", onclick: () => show("list") }, "☰ List"),
      buttons.carousel = el("button", { type: "button", title: "Carousel (← → to move)", onclick: () => show("carousel") }, "◧ Carousel"));
    const search = el("input", { type: "search", class: "search", placeholder: "Search this page  (/)",
      "aria-label": "Search this page", autocomplete: "off", spellcheck: "false" });
    search.addEventListener("input", () => { q = search.value.trim(); pos = 0; show(); });
    search.addEventListener("keydown", (e) => { if (e.key === "Escape") { search.value = ""; q = ""; show(); } });
    document.addEventListener("keydown", (e) => {  // "/" jumps to the search box
      if (e.key === "/" && document.activeElement !== search && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) {
        e.preventDefault(); search.focus();
      }
    });
    if (kids.length) show();

    return el("main", {},
      crumbs(node.path),
      el("div", { class: "head" },
        el("div", {}, el("h1", {}, node.title || "Artefacts"), count),
        kids.length ? el("div", { class: "toolbar" }, search, toggle) : null),
      kids.length ? body : el("p", {}, "Nothing published here yet."));
  }

  function expandIcon() {
    const n = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    n.setAttribute("viewBox", "0 0 20 20"); n.setAttribute("width", "18"); n.setAttribute("height", "18"); n.setAttribute("aria-hidden", "true");
    n.innerHTML = '<path d="M12 3h5v5M17 3l-6 6M8 17H3v-5M3 17l6-6" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>';
    return n;
  }

  // A clipboard glyph that copies a link and confirms with a small popover beside it.
  const CLIP = '<rect x="5.5" y="3.5" width="9" height="13" rx="1.6" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M8 3.5V2.8a.8.8 0 0 1 .8-.8h2.4a.8.8 0 0 1 .8.8v.7" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M8 8.5h4M8 11.5h4" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>';
  const TICK = '<path d="M5 10.5l3.2 3.2L15 6.8" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>';
  function copyButton(text, label) {
    const btn = el("button", { type: "button", class: "copy", title: label, "aria-label": label });
    const glyph = (path) => { btn.innerHTML = `<svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true">${path}</svg>`; };
    glyph(CLIP);
    let timer;
    btn.addEventListener("click", async () => {
      let ok = true;
      try { await navigator.clipboard.writeText(text()); } catch { ok = false; }
      glyph(ok ? TICK : CLIP);  // also clears an earlier popover
      const pop = el("span", { class: `pop${ok ? "" : " bad"}`, role: "status" }, ok ? "Copied to clipboard" : "Couldn't copy");
      btn.append(pop);
      clearTimeout(timer);
      timer = setTimeout(() => { pop.classList.add("out"); setTimeout(() => { pop.remove(); glyph(CLIP); }, 200); }, 1600);
    });
    return btn;
  }

  function renderArtefact(a) {
    document.title = `${a.title || a.id} · Artefacts`;
    const versions = [...(a.versions || [])].reverse().sort((x, y) => (y.at || "").localeCompare(x.at || "")); // newest first; ties keep publish order
    const verUrl = (v, file = "") => at("_v", a.path, v.commit) + "/" + file;
    // A PDF artefact's index.html is a wrapper page (title, download link, the PDF embedded) for people
    // opening its URL directly. In here, frame the PDF itself, or it shows as a frame within a frame.
    const pdfOf = (files) => a.artefact_kind === "pdf" ? (files || []).find((f) => f.toLowerCase().endsWith(".pdf")) : null;
    const pdf = pdfOf(a.files);
    const currentUrl = pdf ? at(a.path, pdf) : at(a.path) + "/";
    const frame = el("iframe", { class: `preview${pdf ? " pdf" : ""}`, src: a.unpublished ? "about:blank" : currentUrl, title: "preview" });
    const compare = el("section", { class: "compare", hidden: true });
    const picked = new Set();

    function showCompare() {
      const [x, y] = [...picked].map((c) => versions.find((v) => v.commit === c)).sort((p, q) => p.at.localeCompare(q.at));
      compare.hidden = false;
      compare.replaceChildren(
        el("h2", {}, "Compare ", el("code", {}, x.commit), " → ", el("code", {}, y.commit)),
        el("div", { class: "side" },
          el("iframe", { src: verUrl(x, pdfOf(x.files) || ""), title: x.commit }),
          el("iframe", { src: verUrl(y, pdfOf(y.files) || ""), title: y.commit })));
      const md = (x.files || []).find((f) => f.endsWith(".md") && (y.files || []).includes(f));
      if (md) {
        compare.append(el("button", { onclick: async (e) => {
          e.target.disabled = true;
          const [p, q] = await Promise.all([fetch(verUrl(x, md)).then((r) => r.text()), fetch(verUrl(y, md)).then((r) => r.text())]);
          compare.append(el("h3", {}, `Text diff of ${md}`), diff(p.split("\n"), q.split("\n")));
        } }, `Show text diff of ${md}`));
      }
      compare.scrollIntoView({ behavior: "smooth" });
    }

    const rows = versions.map((v) => {
      const box = el("input", { type: "checkbox", "aria-label": `select ${v.commit} to compare`, onchange: (e) => {
        if (e.target.checked) picked.add(v.commit); else picked.delete(v.commit);
        if (picked.size > 2) { const first = [...picked][0]; picked.delete(first); app.querySelector(`input[data-c="${first}"]`).checked = false; }
        cmp.disabled = picked.size !== 2;
      } });
      box.dataset.c = v.commit;
      const src = (v.files || []).find((f) => /\.(md|pdf)$/.test(f));
      return el("tr", { class: v.commit === a.current ? "current" : "" },
        el("td", {}, box),
        el("td", { class: "vthumb" }, picture({ thumb: v.thumb, type: a.artefact_kind, kind: "artefact" }, "small")),
        el("td", {}, el("a", { href: verUrl(v), target: "_blank" }, el("code", {}, v.commit)), v.commit === a.current ? el("span", { class: "tag on" }, "current") : null),
        el("td", {}, v.subject || ""),
        el("td", {}, when(v.at)),
        el("td", {}, v.by || ""),
        el("td", { class: "num" }, size(v.size)),
        el("td", {}, src ? el("a", { href: verUrl(v, src), download: "" }, src) : "",
          " ", copyButton(() => new URL(verUrl(v), location.href).href, `Copy the link to ${v.commit.slice(0, 7)}`)));
    });
    const cmp = el("button", { disabled: true, onclick: showCompare }, "Compare the two selected");

    return el("main", {},
      crumbs(a.path),
      el("h1", {}, a.title || a.id),
      el("div", { class: "infoline" },
        el("p", { class: "muted" },
          a.unpublished ? "Unpublished (every version below is still kept). " : null,
          `${typeOf({ type: a.artefact_kind, kind: "artefact" }).label}${a.source ? ` · ${a.source}` : ""} · ${versions.length} version${versions.length === 1 ? "" : "s"} · updated ${when(a.updated)}`,
          a.feature ? ` · feature ${a.feature}` : ""),
        a.unpublished ? null : el("a", { class: "expand", href: currentUrl, title: "Open the current version full page", "aria-label": "Open the current version full page" }, expandIcon())),
      a.unpublished ? null : frame,
      a.unpublished ? null : el("p", { class: "files" }, "Files: ", (a.files || []).map((f) =>
        el("a", { href: at(a.path, f), target: "_blank" }, el("code", {}, f)))),
      el("h2", {}, "Versions"),
      el("table", {},
        el("thead", {}, el("tr", {}, el("th", {}, ""), el("th", {}, ""), el("th", {}, "Commit"), el("th", {}, "Subject"), el("th", {}, "Published"), el("th", {}, "By"), el("th", {}, "Size"), el("th", {}, ""))),
        el("tbody", {}, rows)),
      el("p", {}, cmp),
      compare);
  }

  // A small line diff (longest common subsequence), enough for documents.
  function diff(a, b) {
    const n = a.length, m = b.length, dp = Array.from({ length: n + 1 }, () => new Uint32Array(m + 1));
    for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) dp[i][j] = a[i] === b[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
    const out = el("pre", { class: "diff" });
    let i = 0, j = 0;
    while (i < n || j < m) {
      if (i < n && j < m && a[i] === b[j]) { out.append(el("div", {}, "  " + a[i])); i++; j++; }
      else if (j < m && (i >= n || dp[i][j + 1] >= dp[i + 1][j])) { out.append(el("div", { class: "add" }, "+ " + b[j])); j++; }
      else { out.append(el("div", { class: "del" }, "- " + a[i])); i++; }
    }
    return out;
  }

  // Dark mode: the system setting until the button is used, then the choice, remembered per browser.
  const THEME_KEY = "sdlc-artefacts-theme";
  const dark = () => document.documentElement.dataset.theme
    ? document.documentElement.dataset.theme === "dark"
    : matchMedia("(prefers-color-scheme: dark)").matches;
  const SUN = '<circle cx="10" cy="10" r="3.6" fill="none" stroke="currentColor" stroke-width="1.7"/><path d="M10 1.8v2.2M10 16v2.2M1.8 10h2.2M16 10h2.2M4.2 4.2l1.6 1.6M14.2 14.2l1.6 1.6M4.2 15.8l1.6-1.6M14.2 5.8l1.6-1.6" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>';
  const MOON = '<path d="M16.5 12.6A7 7 0 0 1 7.4 3.5a7 7 0 1 0 9.1 9.1z" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/>';
  try { const t = localStorage.getItem(THEME_KEY); if (t === "light" || t === "dark") document.documentElement.dataset.theme = t; } catch { /* private mode */ }
  const themeBtn = el("button", { type: "button", class: "theme" });
  // Previews follow the theme: an iframe's prefers-color-scheme comes from its element's color-scheme
  // (set here, and inherited from :root), and the page inside gets data-theme + color-scheme too, for
  // pages that key their colours off either. Same origin, so the viewer can reach in.
  const themeFrame = (f) => {
    const t = dark() ? "dark" : "light";
    f.style.colorScheme = t;
    try {
      const root = f.contentDocument && f.contentDocument.documentElement;
      if (root) { root.dataset.theme = t; root.style.colorScheme = t; }
    } catch { /* not reachable: leave it to color-scheme */ }
  };
  document.addEventListener("load", (e) => { if (e.target.tagName === "IFRAME") themeFrame(e.target); }, true);
  const paintTheme = () => {
    document.querySelectorAll("iframe").forEach(themeFrame);
    const d = dark();
    themeBtn.innerHTML = `<svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true">${d ? SUN : MOON}</svg>`;
    themeBtn.title = themeBtn.ariaLabel = d ? "Switch to light mode" : "Switch to dark mode";
  };
  themeBtn.addEventListener("click", () => {
    const next = dark() ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem(THEME_KEY, next); } catch { /* private mode */ }
    paintTheme();
  });
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", paintTheme);
  paintTheme();
  document.body.append(themeBtn);

  fetch(app.dataset.index || "index.json", { cache: "no-store" })
    .then((r) => { if (!r.ok) throw new Error(`index.json: ${r.status}`); return r.json(); })
    .then((data) => app.replaceChildren(data.kind === "artefact" ? renderArtefact(data) : renderNode(data)))
    .catch((err) => app.replaceChildren(el("main", {}, crumbs(PATH), el("h1", {}, "Can't load this node"), el("p", {}, String(err)))));
})();
