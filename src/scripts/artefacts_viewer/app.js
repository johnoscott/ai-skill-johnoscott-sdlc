/* Artefacts viewer: one static app, loaded by every node's _/index.html.
 * It reads the node's index.json (beside the page) and shows either the node's children or, for an
 * artefact, its current version and every version kept in the bucket. No server, no build step. */
(function () {
  const app = document.getElementById("app");
  const ROOT = app.dataset.root || "../"; // from this page up to the target's root
  const PATH = app.dataset.path || "";
  // 028: a public site (`artefacts.py site build`, e.g. GitHub Pages): static files only, read-only. No sign-in, stars
  // sync, owner panel, shares or push; its slide shows come with it, view-only. The build sets window.SDLC_SITE.
  const SITE = (typeof window.SDLC_SITE === "object" && window.SDLC_SITE) || null;
  const APP_NAME = (SITE && SITE.title) || "Artefacts";
  const docTitle = (t) => (t && t !== APP_NAME ? `${t} · ${APP_NAME}` : APP_NAME);
  const el = (tag, attrs = {}, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "class") n.className = v; else if (k.startsWith("on")) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v);
    }
    for (const kid of kids.flat()) if (kid !== null && kid !== undefined && kid !== false) n.append(kid.nodeType ? kid : String(kid));
    return n;
  };
  // Icons: Lucide (lucide.dev, ISC licence), inlined so the viewer needs nothing from the network
  const LUCIDE = {
    house: '<path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"/><path d="M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "layout-grid": '<rect width="7" height="7" x="3" y="3" rx="1"/><rect width="7" height="7" x="14" y="3" rx="1"/><rect width="7" height="7" x="14" y="14" rx="1"/><rect width="7" height="7" x="3" y="14" rx="1"/>',
    list: '<path d="M3 12h.01"/><path d="M3 18h.01"/><path d="M3 6h.01"/><path d="M8 12h13"/><path d="M8 18h13"/><path d="M8 6h13"/>',
    "gallery-horizontal": '<path d="M2 3v18"/><rect width="12" height="18" x="6" y="3" rx="2"/><path d="M22 3v18"/>',
    "chart-gantt": '<path d="M10 6h8"/><path d="M12 16h6"/><path d="M3 3v16a2 2 0 0 0 2 2h16"/><path d="M8 11h7"/>',
    "panel-left": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M9 3v18"/>',
    search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    "sliders-horizontal": '<path d="M21 4h-7"/><path d="M10 4H3"/><path d="M21 12h-9"/><path d="M8 12H3"/><path d="M21 20h-5"/><path d="M12 20H3"/><path d="M14 2v4"/><path d="M8 10v4"/><path d="M16 18v4"/>',
    history: '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/>',
    x: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
    smartphone: '<rect width="14" height="20" x="5" y="2" rx="2" ry="2"/><path d="M12 18h.01"/>',
    monitor: '<rect width="20" height="14" x="2" y="3" rx="2"/><path d="M8 21h8"/><path d="M12 17v4"/>',
    star: '<path d="M11.525 2.295a.53.53 0 0 1 .95 0l2.31 4.679a2.123 2.123 0 0 0 1.595 1.16l5.166.756a.53.53 0 0 1 .294.904l-3.736 3.638a2.123 2.123 0 0 0-.611 1.878l.882 5.14a.53.53 0 0 1-.771.56l-4.618-2.428a2.122 2.122 0 0 0-1.973 0L6.396 21.01a.53.53 0 0 1-.77-.56l.881-5.139a2.122 2.122 0 0 0-.611-1.879L2.16 9.795a.53.53 0 0 1 .294-.906l5.165-.755a2.122 2.122 0 0 0 1.597-1.16z"/>',
    "chevron-up": '<path d="m18 15-6-6-6 6"/>', "chevron-down": '<path d="m6 9 6 6 6-6"/>',
    "chevron-left": '<path d="m15 18-6-6 6-6"/>', "chevron-right": '<path d="m9 18 6-6-6-6"/>',
    "arrow-up-right": '<path d="M7 7h10v10"/><path d="M7 17 17 7"/>',
    "external-link": '<path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
    "move-horizontal": '<path d="m18 8 4 4-4 4"/><path d="M2 12h20"/><path d="m6 8-4 4 4 4"/>',
    "move-vertical": '<path d="M12 2v20"/><path d="m8 18 4 4 4-4"/><path d="m8 6 4-4 4 4"/>',
    box: '<path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/>',
    "rows-3": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M21 9H3"/><path d="M21 15H3"/>',
    minus: '<path d="M5 12h14"/>', plus: '<path d="M5 12h14"/><path d="M12 5v14"/>',
    "maximize-2": '<path d="M15 3h6v6"/><path d="m21 3-7 7"/><path d="m3 21 7-7"/><path d="M9 21H3v-6"/>',
    "minimize-2": '<path d="m14 10 7-7"/><path d="M20 10h-6V4"/><path d="m3 21 7-7"/><path d="M4 14h6v6"/>',
    "settings-2": '<path d="M14 17H5"/><path d="M19 7h-9"/><circle cx="17" cy="17" r="3"/><circle cx="7" cy="7" r="3"/>',
    info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
    play: '<polygon points="6 3 20 12 6 21 6 3"/>',
    pause: '<rect x="14" y="4" width="4" height="16" rx="1"/><rect x="6" y="4" width="4" height="16" rx="1"/>',
    "git-commit-horizontal": '<circle cx="12" cy="12" r="3"/><line x1="3" x2="9" y1="12" y2="12"/><line x1="15" x2="21" y1="12" y2="12"/>',
    "file-text": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>',
    "square-plus": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M8 12h8"/><path d="M12 8v8"/>',
    "square-minus": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M8 12h8"/>',
    folder: '<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>',
    "trash-2": '<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/>',
    "eye-off": '<path d="M10.733 5.076a10.744 10.744 0 0 1 11.205 6.575 1 1 0 0 1 0 .696 10.747 10.747 0 0 1-1.444 2.49"/><path d="M14.084 14.158a3 3 0 0 1-4.242-4.242"/><path d="M17.479 17.499a10.75 10.75 0 0 1-15.417-5.151 1 1 0 0 1 0-.696 10.75 10.75 0 0 1 4.446-5.143"/><path d="m2 2 20 20"/>',
    eye: '<path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0"/><circle cx="12" cy="12" r="3"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/>',
    moon: '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>',
    "rss": '<path d="M4 11a9 9 0 0 1 9 9"/><path d="M4 4a16 16 0 0 1 16 16"/><circle cx="5" cy="19" r="1"/>',
    "upload": '<path d="M12 3v12"/><path d="m17 8-5-5-5 5"/><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>',
    "folder-input": '<path d="M2 9V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H20a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-1"/><path d="M2 13h10"/><path d="m9 16 3-3-3-3"/>',
    "tag": '<path d="M12.586 2.586A2 2 0 0 0 11.172 2H4a2 2 0 0 0-2 2v7.172a2 2 0 0 0 .586 1.414l8.704 8.704a2.426 2.426 0 0 0 3.42 0l6.58-6.58a2.426 2.426 0 0 0 0-3.42z"/><circle cx="7.5" cy="7.5" r=".5" fill="currentColor"/>',
    "pencil": '<path d="M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z"/><path d="m15 5 4 4"/>',
    "rotate-ccw": '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>',
    "refresh-cw": '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/>',
    "settings": '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>',
    "bell": '<path d="M10.268 21a2 2 0 0 0 3.464 0"/><path d="M3.262 15.326A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.673C19.41 13.956 18 12.499 18 8A6 6 0 0 0 6 8c0 4.499-1.411 5.956-2.738 7.326"/>',
    "check-check": '<path d="M18 6 7 17l-5-5"/><path d="m22 10-7.5 7.5L13 16"/>',
    plus: '<path d="M5 12h14"/><path d="M12 5v14"/>',
    user: '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    "share-2": '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><line x1="8.59" x2="15.42" y1="13.51" y2="17.49"/><line x1="15.41" x2="8.59" y1="6.51" y2="10.49"/>',
    "link": '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
    pin: '<path d="M12 17v5"/><path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/>',
    "pin-off": '<path d="M12 17v5"/><path d="M15 9.34V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H7.89"/><path d="m2 2 20 20"/><path d="M9 9v1.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h11"/>',
    presentation: '<path d="M2 3h20"/><path d="M21 3v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V3"/><path d="m7 21 5-5 5 5"/>',
    "undo-2": '<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 5.5 5.5a5.5 5.5 0 0 1-5.5 5.5H11"/>',
    "redo-2": '<path d="m15 14 5-5-5-5"/><path d="M20 9H9.5A5.5 5.5 0 0 0 4 14.5A5.5 5.5 0 0 0 9.5 20H13"/>',
    "panel-left-close": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M9 3v18"/><path d="m16 15-3-3 3-3"/>',
    "panel-left-open": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M9 3v18"/><path d="m14 9 3 3-3 3"/>',
    "panel-right-close": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M15 3v18"/><path d="m8 9 3 3-3 3"/>',
    "panel-right-open": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M15 3v18"/><path d="m10 15-3-3 3-3"/>',
    "chevron-down": '<path d="m6 9 6 6 6-6"/>',
    "ellipsis": '<circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/><circle cx="5" cy="12" r="1"/>',
    "image": '<rect width="18" height="18" x="3" y="3" rx="2" ry="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/>',
    "app-window": '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="M10 4v4"/><path d="M2 8h20"/><path d="M6 4v4"/>',
    "gallery-vertical-end": '<path d="M7 2h10"/><path d="M5 6h14"/><rect width="18" height="12" x="3" y="10" rx="2"/>',
  };
  const ico = (name, size = 16, cls = "") => {
    const n = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    for (const [k, v] of Object.entries({ viewBox: "0 0 24 24", width: size, height: size, fill: "none", stroke: "currentColor",
      "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true", class: `ic ic-${name} ${cls}`.trim() })) n.setAttribute(k, v);
    n.innerHTML = LUCIDE[name] || "";
    return n;
  };
  const when = (iso) => iso ? new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "—";
  // one line in a list: "6 Dec, 17:03" this year, "6 Dec 2025" before it; the full date in its tooltip
  const short = (iso) => {
    if (!iso) return "—";
    const d = new Date(iso);
    return d.getFullYear() === new Date().getFullYear()
      ? d.toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })
      : d.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
  };
  const dateCell = (iso, cls) => el("td", { class: `date${cls ? " " + cls : ""}`, title: iso ? when(iso) : "" }, short(iso));
  const size = (b) => b == null ? "" : b < 1024 ? `${b} B` : b < 1048576 ? `${(b / 1024).toFixed(1)} KB` : `${(b / 1048576).toFixed(1)} MB`;
  const at = (...parts) => ROOT + parts.filter(Boolean).join("/");
  const viewerOf = (path) => path ? at(path, "_") + "/" : ROOT; // the root is its own page

  // An installable web app: the manifest and icons, added here too so that pages written before they
  // existed get them with the next viewer update. No service worker: _viewer/ is served no-cache, so a
  // new viewer shows on the next load, installed or not. The manifest is fetched with credentials, as
  // the site may be behind a sign-in.
  (() => {
    const head = document.head, v = at("_viewer") + "/";
    const add = (sel, tag, attrs) => { if (!head.querySelector(sel)) head.append(el(tag, attrs)); };
    add('link[rel="manifest"]', "link", { rel: "manifest", href: `${v}manifest.webmanifest`, crossorigin: "use-credentials" });
    add('link[rel="icon"]', "link", { rel: "icon", href: `${v}icon.svg`, type: "image/svg+xml" });
    add('link[rel="apple-touch-icon"]', "link", { rel: "apple-touch-icon", href: `${v}apple-touch-icon.png` });
    if (!head.querySelector('meta[name="theme-color"]')) {
      head.append(el("meta", { name: "theme-color", content: "#fbfaf7", media: "(prefers-color-scheme: light)" }),
        el("meta", { name: "theme-color", content: "#161614", media: "(prefers-color-scheme: dark)" }));
    }
    add('meta[name="mobile-web-app-capable"]', "meta", { name: "mobile-web-app-capable", content: "yes" });
    add('meta[name="apple-mobile-web-app-capable"]', "meta", { name: "apple-mobile-web-app-capable", content: "yes" });
    add('meta[name="apple-mobile-web-app-title"]', "meta", { name: "apple-mobile-web-app-title", content: APP_NAME });
  })();

  function crumbs(path) {
    const parts = path ? path.split("/") : [];
    const nav = el("nav", { class: "crumbs" }, el("a", { href: viewerOf("") }, APP_NAME));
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
  // an artefact off the site: unpublished ("gone"), and maybe deleted too (struck through)
  const goneCls = (c) => `${c.unpublished || c.deleted ? " gone" : ""}${c.deleted ? " deleted" : ""}`;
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
  // A file's icon in the tree: its type's mark in its colour, as VS Code's file icons are.
  const fileIcon = (c) => {
    const t = typeOf(c);
    return el("span", { class: "ficon", style: `--fc:${t.color}`, "aria-hidden": "true", title: t.label }, t.glyph || "•");
  };
  // Thumbnails (016) come in three sizes, light and (for pages with a dark look) dark: `thumbs` {s, m, l} and
  // `thumbs_dark`; older versions have one medium `thumb`. The image shows the theme's set, the size picked by the
  // browser from the width it is drawn at: it starts as if 300px wide, so the small one comes first, and a
  // ResizeObserver then says the real width, so a big view swaps in the large one once it has loaded.
  const THUMB_W = { s: 300, m: 600, l: 1200 };
  const thumbSet = (c) => {
    const L = c.thumbs && typeof c.thumbs === "object" ? c.thumbs : c.thumb ? { m: c.thumb } : null;
    return L ? { L, D: c.thumbs_dark && typeof c.thumbs_dark === "object" ? c.thumbs_dark : null } : null;
  };
  const thumbFields = (c) => ({ thumb: c.thumb, thumbs: c.thumbs, thumbs_dark: c.thumbs_dark });
  const themed = (set) => (set.D && dark()) ? set.D : set.L;
  const thumbUrl = (c, size = "m") => {  // one image, for places that can't pick (a system notification's icon)
    const set = thumbSet(c);
    if (!set) return "";
    const s = themed(set);
    return at(s[size] || s.m || s.l || s.s);
  };
  function paintThumb(img) {
    const s = themed(img._thumb);
    const want = Object.keys(THUMB_W).filter((k) => s[k]).map((k) => `${at(s[k])} ${THUMB_W[k]}w`).join(", ");
    if (img.getAttribute("srcset") !== want) { img.srcset = want; img.src = at(s.m || s.s || s.l); }
  }
  const thumbSizer = typeof ResizeObserver === "function" ? new ResizeObserver((es) => {
    for (const e of es) {
      const w = Math.ceil(e.contentRect.width);
      if (w > 0 && e.target.sizes !== `${w}px`) e.target.sizes = `${w}px`;
    }
  }) : null;
  function picture(c, cls) {
    const t = typeOf(c);
    const box = el("div", { class: `thumb ${cls || ""}` });
    const mark = () => el("div", { class: "icon" }, icon(t));
    const set = thumbSet(c);
    if (set) {  // a failed image swaps only itself for the icon, so a button in the box survives
      const img = el("img", { alt: "", loading: "lazy", sizes: "300px", class: "timg" });
      img._thumb = { L: { ...set.L }, D: set.D && { ...set.D } };
      paintThumb(img);
      img.addEventListener("error", () => {
        if (img._thumb.D && dark()) { img._thumb.D = null; paintThumb(img); return; }  // no dark copy: the light one
        thumbSizer && thumbSizer.unobserve(img);
        img.replaceWith(mark());
      });
      if (thumbSizer) thumbSizer.observe(img);
      box.append(img);
    } else box.append(mark());
    return box;
  }
  // Stars: pinned artefacts. Every star button for an artefact updates together; the index page's Starred section
  // and Home follow. Each is kept as {on, at} (when it was last starred or unstarred) in this browser, and, where
  // the site's Worker offers /_prefs (signed in, 015), with the signed-in person too: on load, when the tab comes
  // back, and after each change, the two are merged, the later change winning per star. Without /_prefs (a local
  // preview, a share link, an older Worker) they stay in this browser.
  const STAR_KEY = "sdlc-artefacts-stars-v2", OLD_STAR_KEY = "sdlc-artefacts-stars";
  const starLog = (() => {
    try { const v = JSON.parse(localStorage.getItem(STAR_KEY) || "null"); if (v && typeof v === "object" && !Array.isArray(v)) return v; } catch { /* below */ }
    const out = {};  // the older list of starred paths, taken over
    try { const v = JSON.parse(localStorage.getItem(OLD_STAR_KEY) || "[]"); if (Array.isArray(v)) for (const p of v) if (typeof p === "string") out[p] = { on: true, at: 0 }; } catch { /* none */ }
    return out;
  })();
  const stars = new Set(Object.keys(starLog).filter((p) => starLog[p] && starLog[p].on));
  const starWatch = new Set();
  const syncWatch = new Set();
  let starsSynced = false;
  const PREFS_URL = ROOT + "_prefs";
  const saveStarLog = () => { try { localStorage.setItem(STAR_KEY, JSON.stringify(starLog)); } catch { /* private mode */ } };
  const setSynced = (on) => { if (on !== starsSynced) { starsSynced = on; syncWatch.forEach((f) => f()); } };
  function mergeStars(remote) {  // the later change wins, per star; returns whether this browser had anything newer
    let changed = null, ahead = false;
    const seen = new Set();
    for (const [p, v] of Object.entries(remote || {})) {
      seen.add(p);
      if (!v || typeof v.at !== "number") continue;
      const mine = starLog[p];
      if (!mine || v.at > mine.at) { starLog[p] = { on: v.on === true, at: v.at }; changed = changed || p; }
      else if (mine.at > v.at) ahead = true;
    }
    if (Object.keys(starLog).some((p) => !seen.has(p))) ahead = true;
    if (changed) {
      stars.clear();
      for (const [p, v] of Object.entries(starLog)) if (v.on) stars.add(p);
      saveStarLog();
      document.querySelectorAll(".star").forEach(paintStar);
      starWatch.forEach((f) => f(changed));
    }
    return ahead;
  }
  let pushT = 0;
  const pushStars = () => {
    clearTimeout(pushT);
    pushT = setTimeout(async () => {
      try {
        const r = await fetch(PREFS_URL, { method: "PUT", credentials: "same-origin", cache: "no-store",
          headers: { "content-type": "application/json" }, body: JSON.stringify({ v: 1, stars: starLog }) });
        if (!r.ok) { setSynced(false); return; }
        mergeStars((await r.json()).stars); setSynced(true);
      } catch { setSynced(false); }
    }, 400);
  };
  async function pullStars() {
    if (SITE) { setSynced(false); return; }
    try {
      const r = await fetch(PREFS_URL, { credentials: "same-origin", cache: "no-store", headers: { accept: "application/json" } });
      if (!r.ok || !(r.headers.get("content-type") || "").includes("json")) { setSynced(false); return; }
      const d = await r.json();
      setSynced(true);
      if (mergeStars(d.stars)) pushStars();
    } catch { setSynced(false); }
  }
  if (location.protocol !== "file:" && !/\/_share\//.test(location.pathname)) {
    pullStars();
    document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") pullStars(); });
  }
  const paintStar = (b) => {
    const on = stars.has(b.dataset.p);
    b.classList.toggle("on", on); b.replaceChildren(ico("star", 15, on ? "fill" : ""));
    b.title = on ? "Unstar" : "Star: pin it to Home and the side bar"; b.setAttribute("aria-pressed", String(on));
  };
  function toggleStar(p) {
    const on = !stars.has(p);
    if (on) stars.add(p); else stars.delete(p);
    starLog[p] = { on, at: Date.now() };
    saveStarLog();
    if (starsSynced) pushStars();
    document.querySelectorAll(".star").forEach((b) => { if (b.dataset.p === p) paintStar(b); });
    starWatch.forEach((f) => f(p));
  }
  function starBtn(p) {
    const b = el("button", { type: "button", class: "star", "data-p": p, onclick: (e) => { e.preventDefault(); e.stopPropagation(); toggleStar(p); } });
    paintStar(b);
    return b;
  }
  const ago = (iso) => {
    const t = Date.parse(iso || ""); if (!Number.isFinite(t)) return "";
    const s = (Date.now() - t) / 1000;
    if (s < 60) return "just now";
    for (const [n, u] of [[31557600, "year"], [2629800, "month"], [604800, "week"], [86400, "day"], [3600, "hour"], [60, "minute"]]) {
      if (s >= n) { const k = Math.floor(s / n); return `${k} ${u}${k === 1 ? "" : "s"} ago`; }
    }
    return "";
  };
  const suffix = (c) => el("span", { class: "ext", title: c.source || "" }, c.source ? c.source.split("/").pop() : typeOf(c).ext || "folder");

  // Grid (thumbnails) or list, remembered per browser.
  const VIEW_KEY = "sdlc-artefacts-view-v3";  // v3: the default became Home
  const VIEWS = ["home", "feed", "grid", "list", "carousel", "timeline", "slides"];  // 020: the Feed is second (⌘2); 026: Slides last (⌘7)
  const URLQ = new URLSearchParams(location.search);  // ?view=timeline&dir=v: a link can pick the view
  const getView = () => {
    // under a share, Slides only for a slide show shared with them (027): its link names it
    const ok = (v) => VIEWS.includes(v) && !(v === "slides" && SHARED && !URLQ.get("show"));
    if (ok(URLQ.get("view"))) return URLQ.get("view");
    try { const v = localStorage.getItem(VIEW_KEY); return ok(v) ? v : "home"; } catch { return "home"; }
  };
  const setView = (v) => { try { localStorage.setItem(VIEW_KEY, v); } catch { /* private mode */ } };

  // Everything below a node, nested: the artefacts here and in every folder node beneath it (their index.json
  // fetched), each placed by where its files live in the repo (`location`), so the page mirrors the repo's
  // folders even when the bucket keeps every artefact flat under its project. An artefact's own address never
  // changes when its files move; only where it shows here does.
  const locDirs = (c) => {
    let loc = c.location;
    if (!loc && c.source) loc = c.source.startsWith("artefacts/") ? c.source.split("/").slice(0, 2).join("/") : c.source;
    return loc ? loc.split("/").slice(0, -1).map((label) => ({ label })) : [];
  };
  const feedPaths = new Set();  // 020: the nodes that hold artefacts, each with its feed.json
  async function collect(node, trail = []) {
    const rows = [], subs = [];
    for (const [name, c] of Object.entries(node.children || {})) {
      const bpath = node.path ? `${node.path}/${name}` : name;
      if (c.kind === "artefact") {
        feedPaths.add(node.path || "");
        const dirs = [...trail, ...locDirs(c)];
        rows.push({ name, c, bpath, dirs, folder: dirs.map((d) => d.label).join("/") });
      } else {
        subs.push(fetch(at(bpath, "_", "index.json"), { cache: "no-store" })
          .then((r) => r.ok ? r.json() : null)
          .then((sub) => sub ? collect(sub, [...trail, { label: c.title || name, href: viewerOf(bpath) }]) : [])
          .catch(() => []));
      }
    }
    return rows.concat(...(await Promise.all(subs)));
  }
  function tree(rows) {
    const root = { label: "", dirs: new Map(), items: [] };
    for (const r of rows) {
      let t = root;
      for (const d of r.dirs) {
        const k = `${d.label}\u0000${d.href || ""}`;
        if (!t.dirs.has(k)) t.dirs.set(k, { label: d.label, href: d.href, dirs: new Map(), items: [] });
        t = t.dirs.get(k);
      }
      t.items.push(r);
    }
    const squash = (t) => {  // a folder that only holds one folder reads as one line: changes / 000-ARCHIVED
      for (const s of t.dirs.values()) {
        while (!s.items.length && s.dirs.size === 1) {
          const [only] = s.dirs.values();
          s.label = `${s.label} / ${only.label}`; s.href = s.href || only.href; s.dirs = only.dirs; s.items = only.items;
        }
        squash(s);
      }
    };
    squash(root);
    return root;
  }
  const allIn = (t) => [...t.items, ...[...t.dirs.values()].flatMap(allIn)];  // every artefact in a folder, below too
  const count = (t) => t.items.length + [...t.dirs.values()].reduce((n, s) => n + count(s), 0);
  // folders newest first (feature numbers count down; 000-ARCHIVED after the current ones)
  const dirsOf = (t) => [...t.dirs.values()].sort((a, b) => b.label.localeCompare(a.label, undefined, { numeric: true }));

  async function renderNode(node) {
    let amOwner = false;  // 025: the owner sees Shares (set once /_owner/me answers)
    const all = await collect(node);
    let q = new URLSearchParams(location.search).get("q") || "";
    const tagsOf = (c) => Array.isArray(c.tags) ? c.tags : [];
    const hay = (r) => [r.c.title, r.name, r.c.source, r.c.location, r.folder, r.c.feature && `feature ${r.c.feature}`,
      r.c.current, r.c.type, r.c.description, ...tagsOf(r.c)].filter(Boolean).join(" ").toLowerCase();
    // a word "#name" (or "tag:name") must be one of the artefact's tags; any other word is searched for anywhere
    // What artefacts say (014): each one's text, kept beside it at publish (c.text), fetched the first time a search
    // has a word that isn't a tag, a few at a time, and kept for the visit. A word matches the details or the text.
    const texts = new Map();  // bpath → {raw, low}
    let textsLoading = 0, textsT = 0;
    const loadTexts = () => {
      const want = all.filter((r) => r.c.text && !texts.has(r.bpath));
      if (!want.length || textsLoading) return;
      textsLoading = want.length;
      let i = 0;
      const next = async () => {
        while (i < want.length) {
          const r = want[i++];
          try {
            const res = await fetch(at(r.c.text), { credentials: "same-origin" });
            const raw = res.ok ? await res.text() : "";
            texts.set(r.bpath, { raw, low: raw.toLowerCase() });
          } catch { texts.set(r.bpath, { raw: "", low: "" }); }
          textsLoading--;
          clearTimeout(textsT);
          textsT = setTimeout(() => show(), textsLoading ? 300 : 0);  // results fill in as the texts arrive
        }
      };
      for (let k = 0; k < 6; k++) next();
    };
    const inText = (r, w) => { const t = texts.get(r.bpath); return !!t && t.low.includes(w); };
    // The search's syntax, as Gmail's: a word is searched for anywhere (details and what it says); "field:value"
    // searches one field; "two words" keeps a phrase together; -word leaves out what matches. #name is tag:name.
    const OPS = { name: "name", title: "name", tag: "tag", folder: "folder", in: "folder", kind: "kind", type: "kind",
      text: "text", content: "text", desc: "desc", description: "desc", file: "file", feature: "feature", commit: "commit",
      is: "is", after: "after", before: "before" };
    const terms = (s = q) => {
      const out = [];
      for (const m of s.matchAll(/(-)?(?:([a-z]+):)?(?:"([^"]*)"?|(\S+))/gi)) {
        let op = m[2] && m[2].toLowerCase(), val = (m[3] ?? m[4] ?? "").toLowerCase();
        if (op && !OPS[op]) { val = `${op}:${val}`; op = null; }  // not ours (a URL, say): just a word
        else if (op) op = OPS[op];
        if (!op && /^[a-z]+:$/.test(val) && OPS[val.slice(0, -1)]) continue;  // "name:" still being typed
        if (!op && val.length > 1 && val.startsWith("#")) { op = "tag"; val = val.slice(1); }
        if (val) out.push({ neg: !!m[1], op, val });
      }
      return out;
    };
    const lc = (...xs) => xs.filter(Boolean).join(" ").toLowerCase();
    const dayOf = (v) => v.replace(/\//g, "-");
    const test = (r, t) => {
      const c = r.c;
      switch (t.op) {
        case "tag": return tagsOf(c).some((x) => x.toLowerCase() === t.val);
        case "text": return inText(r, t.val);
        case "name": return lc(c.title, r.name).includes(t.val);
        case "folder": return lc(r.folder, c.location).includes(t.val);
        case "kind": return lc(typeOf(c).label, c.type).includes(t.val);
        case "desc": return lc(c.description).includes(t.val);
        case "file": return lc(c.source, c.location, ...(c.files || [])).includes(t.val);
        case "feature": return c.feature != null && (/^\d+$/.test(t.val) && /^\d+/.test(String(c.feature))
          ? parseInt(c.feature, 10) === parseInt(t.val, 10) : String(c.feature).toLowerCase().includes(t.val));
        case "commit": return lc(c.current).startsWith(t.val);
        case "is": return t.val === "starred" ? stars.has(r.bpath) : t.val === "deleted" ? !!c.deleted : t.val === "unpublished" ? !!c.unpublished
          : t.val === "published" ? !c.unpublished : false;
        case "after": return !!bornOf(c) && bornOf(c).slice(0, 10) >= dayOf(t.val);
        case "before": return !!bornOf(c) && bornOf(c).slice(0, 10) < dayOf(t.val);
        default: return hay(r).includes(t.val) || inText(r, t.val);
      }
    };
    const matches = (r, t) => test(r, t) !== t.neg;
    const wantsText = () => terms().some((t) => !t.op || t.op === "text");
    // where the words matched in the text: a short line of it, the words marked
    const snip = (r, cls = "snip") => {
      const ws = terms().filter((t) => !t.neg && (t.op === "text" || (!t.op && !hay(r).includes(t.val))) && inText(r, t.val)).map((t) => t.val);
      if (!ws.length) return null;
      const { raw, low } = texts.get(r.bpath);
      const i = Math.min(...ws.map((w) => low.indexOf(w)));
      const a = Math.max(0, i - 50), z = Math.min(raw.length, i + 160);
      const line = (a ? "…" : "") + raw.slice(a, z).replace(/\s+/g, " ") + (z < raw.length ? "…" : "");
      const lowLine = line.toLowerCase(), parts = [];
      let k = 0;
      while (k < line.length) {
        let best = -1, len = 0;
        for (const w of ws) { const j = lowLine.indexOf(w, k); if (j >= 0 && (best < 0 || j < best)) { best = j; len = w.length; } }
        if (best < 0) { parts.push(line.slice(k)); break; }
        if (best > k) parts.push(line.slice(k, best));
        parts.push(el("mark", {}, line.slice(best, best + len)));
        k = best + len;
      }
      return el("div", { class: cls, title: "Where it matched, in what it says" }, ...parts);
    };
    const words = () => q.toLowerCase().split(/\s+/).filter(Boolean);
    const tagOn = (t) => words().includes(`#${t}`) || words().includes(`tag:${t}`);
    // A tag chooses only itself (clicking it again, when it is the only one, clears it); Shift adds or removes it
    // from the ones already chosen. The tags live in the search, as #name.
    const isTagWord = (w) => w.startsWith("#") || w.startsWith("tag:");
    const toggleTag = (t, add = false) => {
      const ws = words().filter((w) => w !== `#${t}` && w !== `tag:${t}`);
      const on = tagOn(t), others = ws.filter(isTagWord).length;
      const rest = add ? ws : ws.filter((w) => !isTagWord(w));
      q = (on && (add || !others) ? rest : [...rest, `#${t}`]).join(" ");
      search.value = q;
      pos = 0;
      show();
    };
    let rows = [], t = tree([]), flat = [], scope = t, scopeOk = [];  // scope: the folder chosen in the sidebar
    const current = (c) => c.deleted ? "deleted" : c.unpublished ? "unpublished" : el("code", {}, (c.current || "—").slice(0, 7));
    document.title = docTitle(node.title);

    // Sorting: every list heading sorts (click again to reverse); cards in a folder follow it too. Remembered.
    const SORT_KEY = "sdlc-artefacts-sort-v2";  // v2: the default became Created
    // the date an artefact is known by: when it was created (else first made); the publish time comes second
    const bornOf = (c) => c.created || c.made || c.updated || "";
    const day = (t) => (t || "").slice(0, 10);
    const dated = (c) => ` · ${when(bornOf(c))}` + (c.updated && day(c.updated) !== day(bornOf(c)) ? ` · published ${when(c.updated)}` : "");
    const COLS = {
      name: { label: "Name", val: (r) => (r.c.title || r.name).toLowerCase(), first: "asc" },
      file: { label: "File", val: (r) => (r.c.source ? r.c.source.split("/").pop() : "").toLowerCase(), first: "asc" },
      current: { label: "Current", val: (r) => r.c.unpublished ? "" : (r.c.current || ""), first: "asc" },
      created: { label: "Created", val: (r) => bornOf(r.c), first: "desc" },
      updated: { label: "Published", val: (r) => r.c.updated || "", first: "desc" },
    };
    let sort = (() => { try { const v = JSON.parse(localStorage.getItem(SORT_KEY)); if (v && COLS[v.col]) return v; } catch { /* none */ } return { col: "created", dir: "desc" }; })();
    const sorted = (list) => {
      const f = COLS[sort.col].val, k = sort.dir === "asc" ? 1 : -1;
      return [...list].sort((a, b) => k * f(a).localeCompare(f(b), undefined, { numeric: true }));
    };
    const walk = (tt) => [...sorted(tt.items), ...dirsOf(tt).flatMap(walk)];  // tree order
    const href = (r) => viewerOf(r.bpath);
    const tagChip = (t) => el("span", { class: `tag t${tagOn(t) ? " on" : ""}`, role: "button", tabindex: "0",
      title: tagOn(t) ? `Stop filtering by #${t} (Shift-click: keep the others)` : `Show only #${t} (Shift-click: add it to the chosen tags)`,
      onclick: (e) => { e.preventDefault(); e.stopPropagation(); toggleTag(t, e.shiftKey); },
      onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); e.stopPropagation(); toggleTag(t, e.shiftKey); } } }, `#${t}`);
    // its description (commentary), where there's room for it; in full in its tooltip
    const descOf = (c, cls = "desc") => c.description ? el("div", { class: cls, title: c.description }, c.description) : null;
    const tag = (c) => [c.feature ? el("span", { class: "tag" }, `feature ${c.feature}`) : null, ...tagsOf(c).map(tagChip)];

    // Thumbnail controls (017). Under QL_SMALL px wide a thumbnail is "small": hovering it shows a larger copy.
    // Wider, it carries a Quick Look button (labelled when large). The sizes are judged by the width drawn, so one
    // rule covers every view; app.css's @container queries on .thumb use the same numbers: keep them in step.
    const QL_SMALL = 112;
    const qlBtn = (r) => el("button", { type: "button", class: "qlbtn", title: "Quick Look (Space)", "aria-label": `Quick Look: ${r.c.title || r.name}`,
      onclick: (e) => { e.preventDefault(); e.stopPropagation(); openLook(r.bpath, e.currentTarget); } },
      ico("eye", 16), el("span", { class: "ql-l" }, "Quick Look"));
    const lookPic = (r, cls) => { const p = picture(r.c, cls); p.append(qlBtn(r)); return p; };
    const card = (r) => el("a", { class: `card${goneCls(r.c)}`, href: href(r), "data-p": r.bpath, "data-ql": "", title: r.folder ? `${r.folder} / ${r.c.title || r.name}` : r.c.title || r.name },
      el("div", { class: "pic" }, lookPic(r), starBtn(r.bpath), slideBtn([r.bpath], `“${r.c.title || r.name}”`)),
      el("div", { class: "meta" },
        el("strong", {}, r.c.title || r.name),
        el("div", { class: "line" }, suffix(r.c), tag(r.c)),
        el("div", { class: "line muted" }, current(r.c), dated(r.c)),
        descOf(r.c), snip(r)));
    const dirHead = (s) => el("summary", {},
      icon(TYPES.folder, 18),
      s.href ? el("a", { href: s.href, class: "dname", title: "Open this folder's own page" }, s.label) : el("span", { class: "dname" }, s.label),
      el("span", { class: "n" }, String(count(s))));
    const gridTree = (tt) => [
      tt.items.length ? el("div", { class: "cards" }, sorted(tt.items).map(card)) : null,
      ...dirsOf(tt).map((s) => el("details", { class: "dir", open: "" }, dirHead(s), el("div", { class: "dirbody" }, ...gridTree(s))))];
    // Cards: group by folder (nested, as before), by tag (an artefact shows under each of its tags), by the day it
    // was created (newest first), or not at all;
    // sorted with the List's sort (one setting for both). Both remembered.
    const GROUP_KEY = "sdlc-artefacts-card-group";
    let cardGroup = (() => { try { const v = localStorage.getItem(GROUP_KEY); return ["folder", "none", "tag", "day"].includes(v) ? v : "folder"; } catch { return "folder"; } })();
    const seg = (label, opts, cur, set) => el("div", { class: "seg", role: "group", "aria-label": label },
      el("span", { class: "seg-l" }, label),
      ...opts.map(([k, text]) => el("button", { type: "button", class: k === cur ? "on" : "", "aria-pressed": String(k === cur), onclick: () => set(k) }, text)));
    // how much each card shows: the thumbnail only, with its name, or the full details (the default)
    const DETAIL_KEY = "sdlc-artefacts-card-detail";
    let cardDetail = (() => { try { const v = localStorage.getItem(DETAIL_KEY); return ["thumb", "name", "details"].includes(v) ? v : "details"; } catch { return "details"; } })();
    const paintDetail = () => { for (const k of ["thumb", "name", "details"]) document.body.classList.toggle(`cd-${k}`, k === cardDetail); };
    paintDetail();
    const cardBar = () => el("div", { class: "cardbar" },
      seg("Details", [["thumb", "Thumbnail"], ["name", "Name"], ["details", "Details"]], cardDetail, (k) => {
        cardDetail = k; try { localStorage.setItem(DETAIL_KEY, k); } catch { /* private mode */ } paintDetail(); show();
      }),
      seg("Group by", [["folder", "Folder"], ["none", "None"], ["tag", "Tag"], ["day", "Day"]], cardGroup, (k) => {
        cardGroup = k; try { localStorage.setItem(GROUP_KEY, k); } catch { /* private mode */ } show();
      }),
      el("label", { class: "seg" }, el("span", { class: "seg-l" }, "Sort by"),
        el("select", { class: "sortsel", onchange: (e) => {
          const col = e.target.value; sort = { col, dir: COLS[col].first };
          try { localStorage.setItem(SORT_KEY, JSON.stringify(sort)); } catch { /* private mode */ } show();
        } }, ...Object.entries(COLS).map(([k, c]) => el("option", { value: k, selected: k === sort.col ? "" : null }, c.label))),
        el("button", { type: "button", class: "sortdir", title: sort.dir === "asc" ? "Ascending (click for descending)" : "Descending (click for ascending)",
          "aria-label": sort.dir === "asc" ? "Ascending" : "Descending", onclick: () => {
            sort = { col: sort.col, dir: sort.dir === "asc" ? "desc" : "asc" };
            try { localStorage.setItem(SORT_KEY, JSON.stringify(sort)); } catch { /* private mode */ } show();
          } }, ico(sort.dir === "asc" ? "chevron-up" : "chevron-down", 14))));
    // an artefact under each of its tags, the tags in order, Untagged ("") last
    const byTag = (list) => {
      const by = new Map();
      for (const r of list) for (const tg of (tagsOf(r.c).length ? tagsOf(r.c) : [""])) { if (!by.has(tg)) by.set(tg, []); by.get(tg).push(r); }
      return [...by].sort(([a], [b]) => (a === "") - (b === "") || a.localeCompare(b));
    };
    // by the day each was created (the Created column), newest first, Undated ("") last
    const byDay = (list) => {
      const by = new Map();
      for (const r of list) { const b = bornOf(r.c), k = b ? dayKey(b) : ""; if (!by.has(k)) by.set(k, []); by.get(k).push(r); }
      return [...by].sort(([a], [b]) => (a === "") - (b === "") || b.localeCompare(a));
    };
    const dayName = (k) => {
      if (!k) return "Undated";
      const today = dayKey(Date.now()), y = new Date(); y.setDate(y.getDate() - 1);
      return k === today ? "Today" : k === dayKey(y) ? "Yesterday"
        : new Date(`${k}T12:00:00`).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", year: "numeric" });
    };
    const dayGroups = (list) => byDay(list).map(([k, rs]) =>
      el("details", { class: "dir", open: "" },
        el("summary", {}, el("span", { class: "dname", title: k || "" }, dayName(k)), el("span", { class: "n" }, String(rs.length))),
        el("div", { class: "dirbody" }, el("div", { class: "cards" }, sorted(rs).map(card)))));
    const tagGroups = (list) => byTag(list).map(([tg, rs]) =>
        el("details", { class: "dir", open: "" },
          el("summary", {}, el("span", { class: "dname" }, tg ? `#${tg}` : "Untagged"), el("span", { class: "n" }, String(rs.length))),
          el("div", { class: "dirbody" }, el("div", { class: "cards" }, sorted(rs).map(card)))));
    const grid = () => [cardBar(), ...(cardGroup === "none" ? [el("div", { class: "cards" }, sorted(rows).map(card))]
      : cardGroup === "tag" ? tagGroups(rows) : cardGroup === "day" ? dayGroups(rows) : gridTree(scope))];

    const heading = (col) => {
      const on = sort.col === col;
      const arrow = on ? ico(sort.dir === "asc" ? "chevron-up" : "chevron-down", 12) : "";
      return el("th", { "aria-sort": on ? (sort.dir === "asc" ? "ascending" : "descending") : "none" },
        el("button", { type: "button", class: `sort${on ? " on" : ""}`, title: `Sort by ${COLS[col].label.toLowerCase()}`,
          onclick: () => {
            sort = on ? { col, dir: sort.dir === "asc" ? "desc" : "asc" } : { col, dir: COLS[col].first };
            try { localStorage.setItem(SORT_KEY, JSON.stringify(sort)); } catch { /* private mode */ }
            show();
          } }, COLS[col].label, el("span", { class: "arrow", "aria-hidden": "true" }, arrow)));
    };
    // The list is flat, so a folder bar above it walks the tree: where you are (All / changes / …) and the
    // folders one level down, each with its count. Clicking one narrows the list to everything inside it; a
    // folder with its own page (a feature or project node) also links there (↗). In the address as ?in=.
    let inDir = (URLQ.get("in") || "").split("|").filter(Boolean);
    // Deleted artefacts (artefacts.py delete): off the site, out of the registry, versions kept. They stand where they
    // were, marked, unless hidden there (remembered); the side bar's Deleted area lists them all (?deleted).
    const HIDE_DEL_KEY = "sdlc-artefacts-hide-deleted";
    let hideDel = (() => { try { return localStorage.getItem(HIDE_DEL_KEY) === "1"; } catch { return false; } })();
    let delOnly = URLQ.has("deleted");
    const setParam = (k, on) => {
      try {
        const u = new URL(location.href);
        if (on) u.searchParams.set(k, ""); else u.searchParams.delete(k);
        if (on) u.searchParams.delete("in");
        history.replaceState(history.state, "", u.href.replace(`${k}=&`, `${k}&`).replace(new RegExp(`${k}=$`), k));
      } catch { /* file: pages */ }
    };
    // "All Starred" (the first row of Starred): every view shows only the starred artefacts, like a folder; ?starred
    let starOnly = URLQ.has("starred");
    const setDelOnly = (on) => {
      delOnly = on; picked = null; pos = 0;
      if (on && starOnly) { starOnly = false; setParam("starred", false); }
      setParam("deleted", on);
      if (on) inDir = [];
      if (narrow()) setNav(false);
      show();
    };
    const setStarOnly = (on) => {
      if (on && delOnly) { delOnly = false; setParam("deleted", false); }
      starOnly = on; picked = null; pos = 0;
      try {
        const u = new URL(location.href);
        if (on) u.searchParams.set("starred", ""); else u.searchParams.delete("starred");
        if (on) u.searchParams.delete("in");
        history.replaceState(history.state, "", u.href.replace("starred=&", "starred&").replace(/starred=$/, "starred"));
      } catch { /* file: pages */ }
      if (on) inDir = [];
      if (narrow()) setNav(false);
      show();
    };
    const allRows = (tt) => [...tt.items, ...[...tt.dirs.values()].flatMap(allRows)];
    const setIn = (labels) => {
      inDir = labels;
      try {
        const u = new URL(location.href);
        if (labels.length) u.searchParams.set("in", labels.join("|")); else u.searchParams.delete("in");
        history.replaceState(history.state, "", u);
      } catch { /* file: pages */ }
      show();
    };
    const resolveIn = () => {  // the folder inDir names, as far as it still exists (a search can empty it)
      let at = t; const ok = [];
      for (const label of inDir) {
        const next = [...at.dirs.values()].find((d) => d.label === label);
        if (!next) break;
        at = next; ok.push(label);
      }
      return { at, ok };
    };
    // The list, grouped by folder: each folder below the chosen one is a heading over its rows (its path from
    // there, each part a link into it), sorted within; the column headings sort every group alike.
    const groupsOf = (tt, trail = []) => [...(tt.items.length ? [{ trail, tt }] : []),
      ...dirsOf(tt).flatMap((s) => groupsOf(s, [...trail, s]))];
    const COLN = 6;
    const groupHead = (trail, n) => {
      const last = trail[trail.length - 1];
      return el("tr", { class: "grp" }, el("th", { colspan: String(COLN + 1) }, el("div", { class: "grp-in" },
        icon(TYPES.folder, 15),
        el("span", { class: "gpath" }, ...trail.flatMap((d, i) => [i ? el("span", { class: "sep" }, "/") : null,
          el("button", { type: "button", class: "glink", title: `Show only what's in ${d.label}`,
            onclick: () => setIn([...scopeOk, ...trail.slice(0, i + 1).map((x) => x.label)]) }, d.label)])),
        el("span", { class: "n" }, String(n)),
        last.href ? el("a", { href: last.href, class: "fopen", title: "Open this folder's own page" }, ico("arrow-up-right", 14)) : null)));
    };
    // The List groups by folder (the default), by tag (a heading per tag, an artefact under each of its tags,
    // Untagged last), by the day each was created (newest first) or not at all; its own setting, remembered, beside the Cards' one.
    const LIST_GROUP_KEY = "sdlc-artefacts-list-group";
    let listGroup = (() => { try { const v = localStorage.getItem(LIST_GROUP_KEY); return ["folder", "none", "tag", "day"].includes(v) ? v : "folder"; } catch { return "folder"; } })();
    const tagHead = (tg, n) => el("tr", { class: "grp" }, el("th", { colspan: String(COLN + 1) }, el("div", { class: "grp-in" },
      tg ? el("button", { type: "button", class: "glink", title: `Show only #${tg} (Shift-click: add it to the chosen tags)`,
        onclick: (e) => toggleTag(tg, e.shiftKey) }, `#${tg}`) : el("span", { class: "gpath" }, "Untagged"),
      el("span", { class: "n" }, String(n)))));
    const dayHead = (k, n) => el("tr", { class: "grp" }, el("th", { colspan: String(COLN + 1) }, el("div", { class: "grp-in" },
      el("span", { class: "gpath", title: k || "" }, dayName(k)), el("span", { class: "n" }, String(n)))));
    const list = () => {
      const gs = listGroup === "none" ? [{ head: null, items: rows }]
        : listGroup === "tag" ? byTag(rows).map(([tg, rs]) => ({ head: tagHead(tg, rs.length), items: rs }))
        : listGroup === "day" ? byDay(rows).map(([k, rs]) => ({ head: dayHead(k, rs.length), items: rs }))
        : groupsOf(scope).map(({ trail, tt }) => ({ head: trail.length ? groupHead(trail, tt.items.length) : null, items: tt.items }));
      return [el("div", { class: "cardbar" },
        seg("Group by", [["folder", "Folder"], ["none", "None"], ["tag", "Tag"], ["day", "Day"]], listGroup, (k) => {
          listGroup = k; try { localStorage.setItem(LIST_GROUP_KEY, k); } catch { /* private mode */ } show();
        })),
      el("table", { class: "list" },
        el("thead", {}, el("tr", {}, el("th", { class: "st" }, ""), el("th", { class: "ico" }, ""), ...["name", "file", "current", "created", "updated"].map(heading))),
        ...gs.map(({ head, items }) => el("tbody", {},
          head,
          sorted(items).map((r) => el("tr", { class: goneCls(r.c).trim(), "data-p": r.bpath, "data-ql": "" },
            el("td", { class: "st" }, starBtn(r.bpath), slideBtn([r.bpath], `“${r.c.title || r.name}”`, "slbtn inrow")),
            el("td", { class: "ico" }, lookPic(r, "tiny")),
            el("td", { class: "name" }, el("div", { class: "nline" }, el("a", { href: href(r) }, r.c.title || r.name), tag(r.c)),
              descOf(r.c, "desc small"), snip(r, "snip small")),
            el("td", {}, suffix(r.c)),
            el("td", {}, current(r.c)),
            dateCell(bornOf(r.c)),
            dateCell(r.c.updated, "muted"))))))];
    };

    // Carousel: one artefact at a time, live in a frame (the page, or a PDF itself), in tree order, with a strip.
    let pos = 0;
    const liveUrl = (r) => {
      const file = r.c.type === "pdf" && r.c.source ? r.c.source.split("/").pop() : "";
      return file ? at(r.bpath, file) : at(r.bpath) + "/";
    };
    // 036: its context is what the views show (everything on the page, or the chosen folder, the search, Starred
    // or Deleted). A new context opens on its newest artefact (by created date); the one shown is kept in the
    // address (?at=<artefact>), so a reload or a link comes back to it while it is in the context.
    let carCtx = null;
    const carKey = () => [inDir.join("|"), q, starOnly, delOnly, flat.length].join("\u0001");
    const newestIn = (list) => list.reduce((b, r, i) => (bornOf(r.c) > bornOf(list[b].c) ? i : b), 0);
    const carousel = () => {
      if (!flat.length) return [];
      const key = carKey();
      if (key !== carCtx) {
        const want = carCtx === null ? URLQ.get("at") : null;  // the address only on opening
        const i = want ? flat.findIndex((x) => x.bpath === want) : -1;
        pos = i >= 0 ? i : newestIn(flat);
        carCtx = key;
      }
      pos = Math.min(Math.max(pos, 0), flat.length - 1);
      try {
        const u = new URL(location.href);
        if (u.searchParams.get("at") !== flat[pos].bpath) { u.searchParams.set("at", flat[pos].bpath); history.replaceState(history.state, "", u); }
      } catch { /* file: pages */ }
      const r = flat[pos], c = r.c;
      if (picked) picked = r.bpath;
      const go = (d) => { pos = (pos + d + flat.length) % flat.length; show(); };
      const arrow = (d, label, glyph) => el("button", { type: "button", class: "nav", title: label, "aria-label": label,
        onclick: () => go(d), disabled: flat.length < 2 }, glyph);
      const strip = el("div", { class: "strip" }, flat.map((ri, i) =>
        el("button", { type: "button", class: `pick${i === pos ? " on" : ""}`, "data-p": ri.bpath, title: [ri.folder, ri.c.title || ri.name].filter(Boolean).join(" / "),
          "aria-label": `Show ${ri.c.title || ri.name}`, onclick: () => { pos = i; show(); } }, picture(ri.c, "tiny"))));
      requestAnimationFrame(() => {  // centre the chosen thumbnail in the strip, without scrolling the page
        const on = strip.querySelector(".on");
        if (on) strip.scrollLeft = on.offsetLeft - strip.offsetLeft - (strip.clientWidth - on.offsetWidth) / 2;
      });
      return [el("section", { class: "carousel" },
        // above the preview: what it is (title, description, date); below it: previous / next, then the strip
        el("div", { class: "caption" },
          el("div", {}, r.folder ? el("span", { class: "muted" }, `${r.folder} / `) : null,
            starBtn(r.bpath), slideBtn([r.bpath], `“${c.title || r.name}”`, "slbtn inrow"), " ", el("a", { href: href(r) }, el("strong", {}, c.title || r.name)), " ", suffix(c), tag(c), descOf(c, "desc full"), snip(r)),
          el("span", { class: "muted cdate" }, current(c), dated(c))),
        c.unpublished
          ? el("div", { class: "slide gone" }, picture(c), el("p", { class: "muted" }, "Unpublished: every version is still kept."))
          : el("iframe", { class: `slide${c.type === "pdf" ? " pdf" : ""}`, src: liveUrl(r), title: c.title || r.name }),
        el("div", { class: "navs" },
          arrow(-1, "Previous (←)", ico("chevron-left", 22)),
          el("span", { class: "pos" }, `${pos + 1} / ${flat.length}`),
          arrow(1, "Next (→)", ico("chevron-right", 22))),
        strip)];
    };
    document.addEventListener("keydown", (e) => {
      if (view !== "carousel" || !flat.length || layers.length || /INPUT|TEXTAREA/.test(document.activeElement.tagName)) return;
      if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
        e.preventDefault();
        pos = (pos + (e.key === "ArrowRight" ? 1 : -1) + flat.length) % flat.length;
        show();
      }
    });

    // Timeline: every artefact on a zoomable time axis, placed by when its current version was made
    // (`made`, else when it was published). Cards sit in two lanes either side of the axis; when they
    // would overlap they merge into a cluster (a stack with a count and its date span). A cluster zooms
    // in when clicked, or (made at the same moment) opens as a sheet. A card opens a full-page preview.
    const TL_KEY = "sdlc-artefacts-timeline";
    const tl = (() => { try { return { dir: "h", by: "created", ...JSON.parse(localStorage.getItem(TL_KEY) || "{}") }; } catch { return { dir: "h", by: "created" }; } })();
    if (["h", "v", "iso"].includes(URLQ.get("dir"))) tl.dir = URLQ.get("dir");
    if (["created", "made"].includes(URLQ.get("by"))) tl.by = URLQ.get("by");
    // the cards: their layout (title below the thumbnail, beside it, or pictures only) and thumbnail height
    const LAYS = { below: "Title below", beside: "Title beside", pic: "Pictures only" };
    if (!(tl.lay in LAYS)) tl.lay = "beside";  // the default: small thumbnails, titles beside them
    if (URLQ.get("lay") in LAYS) tl.lay = URLQ.get("lay");
    const SIZE = [28, 220];
    tl.size = Math.round(Math.min(SIZE[1], Math.max(SIZE[0], Number(URLQ.get("size")) || Number(tl.size) || 44)));
    // tlFit: Fit was chosen, so the timeline fits rather than opening on the last month
    let tlScale = null, tlFitted = true, tlKey = "", tlFocus = null, tlFit = URLQ.get("span") === "fit";  // px per ms (null: fit); what it was fitted to; a time to centre on
    // placed by when each artefact was created (`created`), or by when its current version was made (`made`)
    const timeOf = (r) => { const t = Date.parse((tl.by === "made" ? r.c.made : r.c.created || r.c.made) || r.c.updated || ""); return Number.isFinite(t) ? t : null; };
    // Tracks (swimlanes): one band per value of a dimension (an artefact with several tags is in each of theirs).
    // Their values show as pills, which filter: none on shows everything, else only what has one that's on.
    // In the address as ?tracks=kind&only=PDF|Markdown.
    const DIMS = { tags: "Tags", group: "Group", project: "Group / project", kind: "Kind" };
    const UNTAGGED = "(untagged)";
    if (!(tl.tracks in DIMS)) tl.tracks = "";
    if (URLQ.has("tracks")) tl.tracks = URLQ.get("tracks") in DIMS ? URLQ.get("tracks") : "";
    let tlOnly = new Set(tl.tracks ? (URLQ.get("only") || "").split("|").filter(Boolean) : []);
    const segsOf = (r, n) => r.bpath.split("/").slice(0, n).join("/");
    const valuesOf = (r, dim = tl.tracks) => dim === "tags" ? (tagsOf(r.c).length ? tagsOf(r.c) : [UNTAGGED])
      : dim === "group" ? [segsOf(r, 1)] : dim === "project" ? [segsOf(r, 2)] : dim === "kind" ? [typeOf(r.c).label] : [];
    const passes = (r) => !tl.tracks || !tlOnly.size || valuesOf(r).some((v) => tlOnly.has(v));
    const byValue = (a, b) => (a === UNTAGGED) - (b === UNTAGGED) || a.localeCompare(b, undefined, { numeric: true });
    const LANE_COLORS = ["#3d6fb4", "#c0392b", "#2e8b57", "#b4562d", "#7b4fb4", "#1f8a9e", "#b08a1f", "#b4407a"];
    const MIN = 60e3, HOUR = 36e5, DAY = 864e5, MONTH = 30.44 * DAY;
    const tickUnits = [  // [step in ms, kind]: the first that leaves room between labels
      [MIN, "m"], [5 * MIN, "m"], [15 * MIN, "m"], [HOUR, "h"], [3 * HOUR, "h"], [6 * HOUR, "h"], [12 * HOUR, "h"],
      [DAY, "d"], [2 * DAY, "d"], [7 * DAY, "w"], [30 * DAY, "mo"], [91 * DAY, "q"], [365 * DAY, "y"], [5 * 365 * DAY, "y5"]];
    function ticks(t0, t1, scale, room) {
      const [step, kind] = tickUnits.find(([u]) => u * scale >= room) || tickUnits[tickUnits.length - 1];
      const out = [], d = new Date(t0);
      if (kind === "y" || kind === "y5") { d.setMonth(0, 1); d.setHours(0, 0, 0, 0); }
      else if (kind === "mo" || kind === "q") { d.setDate(1); d.setHours(0, 0, 0, 0); if (kind === "q") d.setMonth(d.getMonth() - d.getMonth() % 3); }
      else if (kind === "d" || kind === "w") { d.setHours(0, 0, 0, 0); if (kind === "w") d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); }
      else { d.setTime(Math.floor(t0 / step) * step); }
      let prevDay = "";
      for (let guard = 0; d.getTime() <= t1 && guard < 600; guard++) {
        const t = d.getTime();
        if (t >= t0) {
          const day = d.toLocaleDateString(undefined, { day: "numeric", month: "short" });
          let label;
          if (kind === "y" || kind === "y5") label = String(d.getFullYear());
          else if (kind === "mo" || kind === "q") label = d.toLocaleDateString(undefined, { month: "short", year: "numeric" });
          else if (kind === "d" || kind === "w") label = day;
          else { const hm = d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" }); label = day !== prevDay ? `${day} ${hm}` : hm; prevDay = day; }
          out.push({ t, label, major: kind === "m" || kind === "h" ? d.getHours() === 0 && d.getMinutes() === 0 : kind === "d" || kind === "w" ? d.getDate() === 1 : d.getMonth() === 0 });
        }
        if (kind === "y") d.setFullYear(d.getFullYear() + 1);
        else if (kind === "y5") d.setFullYear(d.getFullYear() + 5);
        else if (kind === "mo") d.setMonth(d.getMonth() + 1);
        else if (kind === "q") d.setMonth(d.getMonth() + 3);
        else if (kind === "d" || kind === "w") d.setDate(d.getDate() + step / DAY);
        else d.setTime(t + step);
      }
      return out;
    }
    const span = (a, b) => {
      const da = new Date(a), db = new Date(b);
      const f = (x, o) => x.toLocaleString(undefined, o);
      if (a === b) return f(da, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
      if (da.toDateString() === db.toDateString())
        return `${f(da, { day: "numeric", month: "short" })}, ${f(da, { hour: "2-digit", minute: "2-digit" })}–${f(db, { hour: "2-digit", minute: "2-digit" })}`;
      return `${f(da, { day: "numeric", month: "short" })} – ${f(db, { day: "numeric", month: "short", year: da.getFullYear() === db.getFullYear() ? undefined : "numeric" })}`;
    };

    // Layers over the page, each a step in the browser's history, so Back or Esc closes only the top one:
    //  - a day's grid (?group=YYYY-MM-DD): a cluster whose members all fall on one day opens as a grid of their
    //    thumbnails over three quarters of the screen, rather than zooming in;
    //  - the full-page preview (?open=<path>): the artefact live in a frame; ← → step through the day's grid, or
    //    through time. A preview opened from a grid goes back to the grid.
    // The layers follow the address: a link with ?group= or ?open= opens them, and Back walks them down.
    const layers = [];  // [{kind, key, node, back}]
    const dayKey = (t) => { const d = new Date(t); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
    const datedRows = () => rows.filter((r) => timeOf(r) !== null && passes(r)).sort((a, b) => timeOf(a) - timeOf(b));
    // a day's key, and in tracks the track's too: 2026-11-03@kind:PDF
    const splitKey = (key) => {
      const [d, lane = ""] = key.split(/@(.*)/s), i = lane.indexOf(":");
      return { d, dim: i > 0 ? lane.slice(0, i) : "", val: i > 0 ? lane.slice(i + 1) : "" };
    };
    const dayRows = (key) => {
      const { d, dim, val } = splitKey(key);
      return datedRows().filter((r) => dayKey(timeOf(r)) === d && (!dim || valuesOf(r, dim).includes(val)));
    };
    const dayLabel = (key) => new Date(`${splitKey(key).d}T12:00:00`).toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
    const addr = () => { const u = new URL(location.href); return { group: u.searchParams.get("group"), open: u.searchParams.get("open"), look: u.searchParams.get("look") }; };
    function navigate(params, push = true) {
      const back = document.activeElement;
      try {
        const u = new URL(location.href);
        for (const [k, v] of Object.entries(params)) if (v == null) u.searchParams.delete(k); else u.searchParams.set(k, v);
        if (push) history.pushState({ layer: (history.state && history.state.layer || 0) + 1 }, "", u);
        else history.replaceState(history.state, "", u);
      } catch { /* file: pages */ }
      syncLayers(back);
    }
    function closeTop() {
      const top = layers[layers.length - 1];
      if (!top) return;
      // opened here: Back undoes it (and the forward button can redo it); opened by a link: just drop it
      if (history.state && history.state.layer) history.back();
      else navigate(top.kind === "look" ? { look: null } : top.kind === "open" ? { open: null } : { group: null }, false);
    }
    const closeBtn = () => el("button", { type: "button", class: "nav close", title: "Close (Esc, or Back)", "aria-label": "Close", onclick: closeTop }, "×");
    function groupNode(key) {
      const items = dayRows(key);
      if (!items.length) return null;
      return el("div", { class: "popup-wrap", role: "presentation", onclick: (e) => { if (e.target === e.currentTarget) closeTop(); } },
        el("div", { class: "popup", role: "dialog", "aria-modal": "true", "aria-label": `${items.length} artefacts, ${dayLabel(key)}` },
          el("div", { class: "modal-bar" },
            el("div", { class: "modal-title" }, el("strong", {}, `${items.length} artefact${items.length === 1 ? "" : "s"}`),
              el("span", { class: "muted" }, ` · ${tl.by === "made" ? "last changed" : "created"} ${dayLabel(key)}`),
              splitKey(key).dim ? el("span", { class: "tag" }, splitKey(key).val) : null),
            el("div", { class: "navs" }, closeBtn())),
          el("div", { class: "sheet-body" }, el("div", { class: "cards" }, items.map((r) =>
            el("button", { type: "button", class: `card${goneCls(r.c)}`, title: r.folder ? `${r.folder} / ${r.c.title || r.name}` : r.c.title || r.name,
              onclick: () => navigate({ open: r.bpath }) },
              picture(r.c), el("div", { class: "meta" }, el("strong", {}, r.c.title || r.name),
                el("div", { class: "line" }, suffix(r.c)),
                el("div", { class: "line muted" }, when(r.c.made || r.c.updated)), descOf(r.c))))))));
    }
    function previewNode(group, open) {
      const list = group ? dayRows(group) : datedRows();
      let i = list.findIndex((r) => r.bpath === open);
      const r = i >= 0 ? list[i] : all.find((x) => x.bpath === open);
      if (!r) return null;
      const c = r.c, many = i >= 0 && list.length > 1;
      const step = (d) => navigate({ open: list[(i + d + list.length) % list.length].bpath }, false);
      const node = el("div", { class: "modal", role: "dialog", "aria-modal": "true", "aria-label": c.title || r.name },
        el("div", { class: "modal-bar" },
          el("div", { class: "modal-title" },
            r.folder ? el("span", { class: "muted" }, `${r.folder} / `) : null,
            el("strong", {}, c.title || r.name), " ", suffix(c),
            el("span", { class: "muted" }, (c.created ? ` · created ${when(c.created)}` : "") + ` · changed ${when(c.made || c.updated)}`),
            descOf(c, "desc full")),
          el("div", { class: "navs" },
            el("a", { href: href(r), class: "btn" }, "Versions"),
            el("button", { type: "button", class: "nav", title: "Earlier (←)", "aria-label": "Earlier", onclick: () => step(-1), disabled: !many }, ico("chevron-left", 18)),
            el("span", { class: "pos" }, i >= 0 ? `${i + 1} / ${list.length}` : ""),
            el("button", { type: "button", class: "nav", title: "Later (→)", "aria-label": "Later", onclick: () => step(1), disabled: !many }, ico("chevron-right", 18)),
            closeBtn())),
        c.unpublished
          ? el("div", { class: "modal-body gone" }, picture(c), el("p", { class: "muted" }, "Unpublished: every version is still kept."))
          : el("iframe", { class: "modal-body", src: liveUrl(r), title: c.title || r.name }));
      node.step = many ? step : null;
      return node;
    }
    // Quick Look (?look=<path>): the artefact live over three quarters of the window, the view behind it. ← → (and
    // ↑ ↓) step through the items the view shows, in its order (its sort, grouping and filters): those of the section
    // it was opened from, skipping closed groups; an artefact shown twice (grouped by tag) keeps both places.
    let lookList = [], lookIdx = 0;
    const lookScope = (from) => (from && from.closest(".home-recent, .home-side section")) || contentEl;
    const lookItems = (scope) => [...scope.querySelectorAll("[data-ql]")].filter((n) => !n.closest("details:not([open])"));
    function openLook(p, from) {
      const item = from && from.closest("[data-ql]");
      const items = lookItems(lookScope(item));
      lookList = items.map((n) => n.dataset.p);
      lookIdx = Math.max(0, item ? items.indexOf(item) : lookList.indexOf(p));
      picked = p; markPicked();
      navigate({ look: p });
    }
    const lookFocus = (p) => {  // where focus goes back to: the item last shown
      const n = [...contentEl.querySelectorAll("[data-ql]")].find((x) => x.dataset.p === p);
      return n && (n.matches("a, button") ? n : n.querySelector("a[href]"));  // a List row: its name
    };
    function lookNode(p) {
      const [bp, ver] = p.split("@");  // a Feed event: <path>@<commit>, the version it made
      const r = all.find((x) => x.bpath === bp);
      if (!r) return null;
      if (lookList[lookIdx] !== p) {  // a link or a reload: the list on screen, from the first place it's shown
        lookList = lookItems(contentEl).map((n) => n.dataset.p);
        lookIdx = lookList.indexOf(p);
        if (lookIdx < 0) { lookList = [p]; lookIdx = 0; }
      }
      const n = lookList.length, many = n > 1, c = r.c;
      const step = (d) => {
        lookIdx = (lookIdx + d + n) % n;
        picked = lookList[lookIdx]; markPicked();
        navigate({ look: lookList[lookIdx] }, false);
      };
      const wrap = el("div", { class: "popup-wrap", role: "presentation", onclick: (e) => { if (e.target === e.currentTarget && !e.currentTarget.dragged) closeTop(); } },
        el("div", { class: "popup look", role: "dialog", "aria-modal": "true", "aria-label": `Quick Look: ${c.title || r.name}` },
          el("div", { class: "modal-bar" },
            el("div", { class: "modal-title" }, starBtn(r.bpath), slideBtn([r.bpath], `“${c.title || r.name}”`, "slbtn inrow"), " ",
              r.folder ? el("span", { class: "muted" }, `${r.folder} / `) : null,
              el("strong", {}, c.title || r.name), " ", suffix(c),
              ver ? el("span", { class: "muted" }, ` · ${(() => { const ev = feedEvents.find((e) => e.address === bp && e.commit === ver); return ev && ev.version ? `v${ev.version} · ` : ""; })()}${ver.slice(0, 7)}`)
                : el("span", { class: "muted" }, (c.created ? ` · created ${when(c.created)}` : "") + ` · changed ${when(c.made || c.updated)}`)),
            el("div", { class: "navs" },
              el("button", { type: "button", class: "nav", title: "Previous (←)", "aria-label": "Previous", onclick: () => step(-1), disabled: !many }, ico("chevron-left", 18)),
              el("span", { class: "pos" }, `${lookIdx + 1} / ${n}`),
              el("button", { type: "button", class: "nav", title: "Next (→)", "aria-label": "Next", onclick: () => step(1), disabled: !many }, ico("chevron-right", 18)),
              el("a", { href: href(r), class: "btn" }, "Its page"),
              c.unpublished ? null : el("a", { href: liveUrl(r), class: "btn", target: "_blank", rel: "noopener" }, "Open ", ico("external-link", 13)),
              closeBtn())),
          ver ? calmFrame(el("iframe", { class: "modal-body", src: at("_v", bp, ver) + "/" + (c.type === "pdf" && c.source ? c.source.split("/").pop() : ""), title: `${c.title || r.name}, ${ver}` }))
            : c.unpublished
              ? el("div", { class: "modal-body gone" }, picture(c), el("p", { class: "muted" }, "Unpublished: every version is still kept."))
              : calmFrame(el("iframe", { class: "modal-body", src: liveUrl(r), title: c.title || r.name }))));
      lookBox(wrap.firstChild);
      wrap.step = many ? step : null;
      wrap.look = true;
      return wrap;
    }
    // Quick Look's box: full height and 85% wide at first; drag its title bar to move it, an edge or a corner to
    // resize it. Kept in this browser; a double click on the title bar puts it back. Not on a phone.
    const LOOK_BOX = "sdlc-artefacts-look-box";
    function lookBox(pop) {
      if (matchMedia("(max-width: 700px)").matches) return;
      const put = (b) => {
        const vw = innerWidth, vh = innerHeight;
        const w = Math.min(Math.max(b.w, 420), vw - 16), h = Math.min(Math.max(b.h, 300), vh - 16);
        const x = Math.min(Math.max(b.x, 8), vw - w - 8), y = Math.min(Math.max(b.y, 8), vh - h - 8);
        Object.assign(pop.style, { position: "fixed", left: x + "px", top: y + "px", width: w + "px", height: h + "px" });
        return { x, y, w, h };
      };
      let box = null;
      try { box = JSON.parse(localStorage.getItem(LOOK_BOX) || "null"); } catch { /* none */ }
      if (box) box = put(box);
      const save = () => { try { localStorage.setItem(LOOK_BOX, JSON.stringify(box)); } catch { /* private mode */ } };
      const now = () => { const r = pop.getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height }; };
      // dragging: the frame below would take the pointer, so frames ignore it until the drag ends
      const drag = (e, apply, cursor) => {
        if (e.button !== 0) return;
        e.preventDefault();
        const start = now(), x0 = e.clientX, y0 = e.clientY;
        document.body.classList.add("lookdrag");
        document.body.style.cursor = cursor;
        const move = (m) => { box = put(apply(start, m.clientX - x0, m.clientY - y0)); };
        const up = () => {
          removeEventListener("pointermove", move); removeEventListener("pointerup", up);
          document.body.classList.remove("lookdrag"); document.body.style.cursor = "";
          if (box) save();
          const w = pop.parentNode;  // a drag let go over the dimmed page is not a click outside
          if (w) { w.dragged = true; setTimeout(() => { w.dragged = false; }, 0); }
        };
        addEventListener("pointermove", move); addEventListener("pointerup", up);
      };
      const bar = pop.querySelector(".modal-bar");
      bar.addEventListener("pointerdown", (e) => {
        if (e.target.closest("button, a, input, select")) return;
        drag(e, (s, dx, dy) => ({ ...s, x: s.x + dx, y: s.y + dy }), "grabbing");
      });
      bar.addEventListener("dblclick", (e) => {
        if (e.target.closest("button, a")) return;
        box = null;
        try { localStorage.removeItem(LOOK_BOX); } catch { /* private mode */ }
        for (const k of ["position", "left", "top", "width", "height"]) pop.style[k] = "";
      });
      for (const edge of ["n", "s", "e", "w", "ne", "nw", "se", "sw"]) {
        const cur = { n: "ns", s: "ns", e: "ew", w: "ew", ne: "nesw", sw: "nesw", nw: "nwse", se: "nwse" }[edge] + "-resize";
        const h = el("div", { class: `lookgrip ${edge}`, "aria-hidden": "true" });
        h.addEventListener("pointerdown", (e) => drag(e, (s, dx, dy) => {
          const b = { ...s };
          if (edge.includes("e")) b.w = s.w + dx;
          if (edge.includes("s")) b.h = s.h + dy;
          if (edge.includes("w")) { b.w = s.w - dx; b.x = s.x + dx; }
          if (edge.includes("n")) { b.h = s.h - dy; b.y = s.y + dy; }
          return b;
        }, cur));
        pop.append(h);
      }
    }
    function syncLayers(back) {
      hidePop();
      const { group, open, look } = addr();
      const want = [];
      if (group) want.push({ kind: "group", key: group });
      if (open) want.push({ kind: "open", key: `${group || ""}|${open}` });
      if (look) want.push({ kind: "look", key: look });
      let keep = 0;
      while (keep < layers.length && keep < want.length && layers[keep].kind === want[keep].kind && layers[keep].key === want[keep].key) keep++;
      // Quick Look stepping to another item: swap the panel's contents in place, so it doesn't close and reopen
      const last = layers[layers.length - 1];
      if (last && last.kind === "look" && keep === layers.length - 1 && want.length === layers.length && want[keep].kind === "look") {
        const fresh = lookNode(look), pop = last.node.querySelector(".popup");
        if (fresh && pop) {
          const was = pop.contains(document.activeElement) ? document.activeElement.getAttribute("aria-label") : null;
          const np = fresh.querySelector(".popup");
          pop.replaceChildren(...np.childNodes);
          pop.setAttribute("aria-label", np.getAttribute("aria-label"));
          last.node.step = fresh.step; last.key = want[keep].key; keep++;
          const again = was && [...pop.querySelectorAll("[aria-label]")].find((n) => n.getAttribute("aria-label") === was);
          if (again) again.focus();
        }
      }
      let refocus = null;
      while (layers.length > keep) { const l = layers.pop(); l.node.remove(); refocus = (l.kind === "look" && lookFocus(l.key)) || l.back; }
      for (const w of want.slice(keep)) {
        const node = w.kind === "group" ? groupNode(group) : w.kind === "look" ? lookNode(look) : previewNode(group, open);
        if (!node) break;
        layers.push({ ...w, node, back: refocus || back });
        refocus = null;
        document.body.append(node);
      }
      document.body.classList.toggle("modal-open", layers.length > 0);
      const top = layers[layers.length - 1];
      if (top) { const b = top.node.querySelector(".close"); if (b && !top.node.contains(document.activeElement)) b.focus(); }
      else if (refocus && refocus.isConnected && refocus.focus) refocus.focus();
    }
    addEventListener("popstate", () => syncLayers());
    document.addEventListener("keydown", (e) => {
      if (layers.length) {
        const top = layers[layers.length - 1].node;
        if (e.key === "Escape") { e.preventDefault(); closeTop(); }
        else if (top.look && e.key === " ") { e.preventDefault(); closeTop(); }  // Space toggles, as Finder's
        else if (top.step && (e.key === "ArrowRight" || e.key === "ArrowLeft" || (top.look && (e.key === "ArrowDown" || e.key === "ArrowUp")))) {
          e.preventDefault(); top.step(e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : -1);
        }
        return;
      }
      if (view !== "timeline" || /INPUT|TEXTAREA/.test(document.activeElement.tagName) || !tlApi) return;
      if (e.key === "Escape" && tlApi.full()) { e.preventDefault(); tlApi.exitFull(); }
      else if (e.key === "+" || e.key === "=") { e.preventDefault(); tlApi.zoom(1.6); }
      else if (e.key === "-" || e.key === "_") { e.preventDefault(); tlApi.zoom(1 / 1.6); }
      else if (e.key === "0") { e.preventDefault(); tlApi.fit(); }
      else if (e.key === "t" || e.key === "T") { e.preventDefault(); tlApi.today(); }
      else if (/^[dwm]$/i.test(e.key) && !e.metaKey && !e.ctrlKey) {
        e.preventDefault(); tlApi.span({ d: DAY, w: 7 * DAY, m: 30.44 * DAY }[e.key.toLowerCase()]);
      }
    });

    let tlApi = null, tlFull = false, tlMore = false;  // tlMore: the options panel open (narrow screens)
    const timeline = () => {
      const datedAll = rows.filter((r) => timeOf(r) !== null).sort((a, b) => timeOf(a) - timeOf(b));
      const dated = datedAll.filter(passes);
      const undated = rows.length - datedAll.length;
      // the tracks: every value the dated artefacts have (a colour each, kept while filtering), those shown
      const counts = new Map();
      if (tl.tracks) for (const r of datedAll) for (const v of valuesOf(r)) counts.set(v, (counts.get(v) || 0) + 1);
      const allVals = [...counts.keys()].sort(byValue);
      const colorOf = (v) => LANE_COLORS[allVals.indexOf(v) % LANE_COLORS.length];
      const shownVals = allVals.filter((v) => !tlOnly.size || tlOnly.has(v));
      // Isometric: the horizontal layout laid on the ground, seen from above at an angle, as the town's avenue of
      // weeks: time runs away down to the right, the calendar is painted on the ground, and each card stands up on
      // its own plot, nearer ones in front.
      const ISO = tl.dir === "iso", H = tl.dir !== "v";
      let isoCross = 0, isoAxis = 0, isoOY = 0;
      const proj = (u, v) => [u - v + isoCross, (u + v) / 2 + isoOY];
      const key = `${tl.dir}|${tl.by}|${tl.tracks}|${dated.map((r) => r.bpath).join(",")}`;
      if (key !== tlKey) { tlScale = null; tlKey = key; }
      // card size along the axis (ext) and across it, grown to fill the view (sizeCards); the stem between the
      // axis and the cards (OFF); the calendar's label band along the top (H) or the left (V) edge (CAL)
      const GAP = 10, OFF = H ? 30 : 104, CAL = H ? 62 : 86;
      let CARD = H ? { w: 148, h: 136 } : { w: 250, h: 74 }, ext, M, BREAK_MIN, BREAK_W, maxScale, DEPTH = 1, PITCH = 0;
      const setCard = (c) => {
        CARD = c; ext = H ? c.w : c.h; M = ext / 2 + 24;
        BREAK_MIN = 5 * ext; BREAK_W = 1.6 * ext;  // an empty stretch longer than BREAK_MIN collapses to a break
        maxScale = (4 * ext) / MIN;  // at most: a minute spans four cards
      };
      setCard(CARD);
      const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
      // The card's size comes from the thumbnail height (the slider) and the layout; then as many rows each side
      // of the axis as fit (DEPTH), spread to fill the view across (PITCH, a row's step out from the axis).
      // Smaller thumbnails: more rows and narrower cards, so more of them interleave rather than cluster.
      function sizeCards() {
        const th = tl.size, tw = Math.round(th * 1.6), lay = tl.lay;
        const text = Math.round(clamp(th * 4, 220, 320));  // room for the whole title beside the thumbnail
        CARD = lay === "below" ? { w: Math.max(tw, 120), h: th + (th < 44 ? 26 : 44) }
          : lay === "beside" ? { w: tw + text, h: Math.max(th, 30) } : { w: tw, h: th };
        setCard(CARD);
        const cross = crossOf(), cs = ISO ? 2 * CARD.h + 14 : H ? CARD.h : CARD.w;
        const side = (cross - CAL) / 2 - OFF - 10;
        DEPTH = Math.max(1, Math.floor((side + GAP) / (cs + GAP)));
        PITCH = DEPTH > 1 ? Math.min((side - cs) / (DEPTH - 1), (cs + GAP) * 1.35) : cs + GAP;
        view.style.setProperty("--tl-th", `${th}px`);
        view.style.setProperty("--tl-tw", `${tw}px`);
        view.classList.toggle("tiny", th < 44);
      }
      const crossOf = () => ISO ? Math.round(Math.max(420, (view.clientHeight || 400) * 1.15)) : (H ? view.clientHeight : view.clientWidth) || 400;
      const wrap = el("div", { class: `tl${tlFull ? " full" : ""}` });
      const view = el("div", { class: `tl-view ${H ? "h" : "v"}${ISO ? " iso" : ""}`, tabindex: "0",
        "aria-label": H ? "Timeline: scroll or pinch to zoom, drag or Shift + scroll to pan" : "Timeline: scroll or drag to move through time, pinch or Shift + scroll to zoom" });
      const track = el("div", { class: "tl-track" });
      view.append(track);
      const save = () => { try { localStorage.setItem(TL_KEY, JSON.stringify({ dir: tl.dir, by: tl.by, lay: tl.lay, size: tl.size, tracks: tl.tracks })); } catch { /* private mode */ } };
      const relayout = () => {  // keep the time in the middle where it is
        if (!segs.length) return;
        const mid = timeAt(scrollPos() + len() / 2);
        layout();
        if (!tlFitted) setScroll(pos(mid) - len() / 2);
      };
      const layBtns = Object.entries(LAYS).map(([k, label]) => el("button", { type: "button", "aria-pressed": String(tl.lay === k), title: label,
        onclick: (e) => { tl.lay = k; save(); for (const b of layBtns) b.setAttribute("aria-pressed", String(b === e.currentTarget)); relayout(); } },
      el("span", { class: `lay-icon ${k}`, "aria-hidden": "true" }), el("span", { class: "sr-only" }, label)));
      const layToggle = el("div", { class: "toggle small", role: "group", "aria-label": "Card layout" }, ...layBtns);
      const sizeIn = el("input", { type: "range", min: String(SIZE[0]), max: String(SIZE[1]), step: "2", value: String(tl.size),
        "aria-label": "Thumbnail size", title: "Thumbnail size: smaller shows more" });
      let sizeRaf = 0;
      sizeIn.addEventListener("input", () => {
        tl.size = Number(sizeIn.value);
        cancelAnimationFrame(sizeRaf); sizeRaf = requestAnimationFrame(relayout);
      });
      sizeIn.addEventListener("change", save);
      const sizer = el("label", { class: "tl-size" }, el("span", { class: "muted small" }, "Size"), sizeIn);
      const setDir = (d) => { if (d === tl.dir) return; tl.dir = d; save(); show(); };
      const setBy = (b) => { if (b === tl.by) return; tl.by = b; tlKey = ""; save(); show(); };
      const byToggle = el("div", { class: "toggle small", role: "group", "aria-label": "Place by" },
        el("button", { type: "button", "aria-pressed": String(tl.by !== "made"), title: "Place each artefact by when it was created", onclick: () => setBy("created") }, "Created"),
        el("button", { type: "button", "aria-pressed": String(tl.by === "made"), title: "Place each artefact by when its current version was made", onclick: () => setBy("made") }, "Last changed"));
      const orient = el("div", { class: "toggle small", role: "group", "aria-label": "Orientation" },
        el("button", { type: "button", "aria-pressed": String(H && !ISO), title: "Time runs left to right", onclick: () => setDir("h") }, ico("move-horizontal", 14), " Horizontal"),
        el("button", { type: "button", "aria-pressed": String(!H), title: "Time runs top to bottom", onclick: () => setDir("v") }, ico("move-vertical", 14), " Vertical"),
        el("button", { type: "button", "aria-pressed": String(ISO), title: "Time runs along the ground, seen at an angle", onclick: () => setDir("iso") }, ico("box", 14), " Isometric"));
      const setAddr = () => {
        try {
          const u = new URL(location.href);
          if (tl.tracks) u.searchParams.set("tracks", tl.tracks); else u.searchParams.delete("tracks");
          if (tlOnly.size) u.searchParams.set("only", [...tlOnly].join("|")); else u.searchParams.delete("only");
          history.replaceState(history.state, "", u);
        } catch { /* file: pages */ }
      };
      const setTracks = (d) => { if (d === tl.tracks) return; tl.tracks = d; tlOnly = new Set(); tlKey = ""; save(); setAddr(); show(); };
      const tracksBtns = el("div", { class: "toggle small", role: "group", "aria-label": "Tracks" },
        el("button", { type: "button", "aria-pressed": String(!!tl.tracks), title: tl.tracks ? "Turn tracks off" : "Split the timeline into tracks (swimlanes)",
          onclick: () => setTracks(tl.tracks ? "" : "tags") }, ico("rows-3", 14), " Tracks"),
        ...(tl.tracks ? Object.entries(DIMS).map(([k, label]) => el("button", { type: "button", "aria-pressed": String(tl.tracks === k),
          title: `A track for each ${label.toLowerCase()}`, onclick: () => setTracks(k) }, label)) : []));
      const toggleOnly = (v) => { if (tlOnly.has(v)) tlOnly.delete(v); else tlOnly.add(v); tlKey = ""; setAddr(); show(); };
      const pills = tl.tracks ? el("div", { class: "tl-pills", role: "group", "aria-label": `Filter by ${DIMS[tl.tracks].toLowerCase()}` },
        ...allVals.map((v) => el("button", { type: "button", class: `tag t pill${tlOnly.has(v) ? " on" : ""}${tlOnly.size && !tlOnly.has(v) ? " off" : ""}`,
          style: `--lane:${colorOf(v)}`, "aria-pressed": String(tlOnly.has(v)),
          title: tlOnly.has(v) ? `Stop showing only ${v}` : `Show ${tlOnly.size ? "" : "only "}${v}`, onclick: () => toggleOnly(v) },
        el("span", { class: "sw", "aria-hidden": "true" }), v, el("span", { class: "n" }, String(counts.get(v))))),
        tlOnly.size ? el("button", { type: "button", class: "tag t pill clear", title: "Show every track", onclick: () => { tlOnly = new Set(); tlKey = ""; setAddr(); show(); } }, "Show all") : null) : null;
      const zoomBtns = el("div", { class: "toggle small", role: "group", "aria-label": "Zoom" },
        el("button", { type: "button", title: "Zoom out (−)", "aria-label": "Zoom out", onclick: () => zoomBy(1 / 1.6) }, ico("minus", 15)),
        el("button", { type: "button", title: "Fit everything (0)", onclick: () => fit() }, "Fit"),
        el("button", { type: "button", title: "Zoom in (+)", "aria-label": "Zoom in", onclick: () => zoomBy(1.6) }, ico("plus", 15)));
      // Today: glide to now (at the current zoom, or a week's if fitted); Day, Week, Month: glide to the zoom where
      // one of them fills the view, about the time in the middle
      const toToday = () => glide(tlFitted ? spanScale(7 * DAY) : tlScale, NOW);
      const spanBtns = el("div", { class: "toggle small", role: "group", "aria-label": "Go to" },
        el("button", { type: "button", title: "Go to today (T)", onclick: toToday }, "Today"),
        ...[["Day", DAY, "D"], ["Week", 7 * DAY, "W"], ["Month", 30.44 * DAY, "M"]].map(([label, ms, k]) =>
          el("button", { type: "button", title: `Zoom to a ${label.toLowerCase()} (${k})`, onclick: () => zoomSpan(ms) }, label)));
      const fullBtn = el("button", { type: "button", class: "tl-expand", title: tlFull ? "Leave full screen (Esc)" : "Full screen",
        "aria-label": tlFull ? "Leave full screen" : "Full screen", "aria-pressed": String(tlFull), onclick: () => setFull(!tlFull) }, ico(tlFull ? "minimize-2" : "maximize-2", 15));
      const rangeNote = el("span", { class: "muted small tl-range" });
      // Narrow screens: the settings fold into a panel behind ⚙ (it stays open while you change them, and
      // closes when you touch the timeline); zoom and Today/Day/Week/Month stay on the one row.
      const opts = el("div", { class: "tl-opts" }, orient, byToggle, tracksBtns, layToggle, sizer);
      const setMore = (on) => { tlMore = on; bar.classList.toggle("open", on); moreBtn.setAttribute("aria-expanded", String(on)); };
      const moreBtn = el("button", { type: "button", class: "tl-more", title: "Timeline settings", "aria-label": "Timeline settings",
        "aria-expanded": String(tlMore), onclick: () => setMore(!tlMore) }, ico("settings-2", 15));
      const bar = el("div", { class: `tl-bar${tlMore ? " open" : ""}` }, moreBtn, opts, zoomBtns, spanBtns, rangeNote,
        el("span", { class: "muted hint", tabindex: "0", role: "note",
          title: (H ? "Scroll or pinch to zoom · drag, swipe sideways or Shift + scroll to pan"
            : "Scroll or drag to move through time · pinch, swipe sideways or Shift + scroll to zoom")
            + " · click a card to preview · +, −, 0 zoom · Esc closes",
          "aria-label": H ? "Scroll or pinch to zoom, drag or Shift + scroll to pan, click a card to preview"
            : "Scroll or drag to move through time, pinch or Shift + scroll to zoom, click a card to preview" }, ico("info", 15)), fullBtn);
      wrap.append(bar, pills || "", view);
      const setFull = (on) => { tlFull = on; document.body.classList.toggle("tl-full-open", on); show(); };
      if (!datedAll.length) return [el("p", { class: "muted empty" }, "Nothing here has a date yet.")];
      if (!dated.length) return [bar, pills, el("p", { class: "muted empty" }, "Nothing in the tracks picked.")];
      const times = dated.map(timeOf);
      // the axis runs to today (an empty stretch before it shortened like any other), so Today can go there
      const NOW = Date.now(), t0 = times[0], t1 = Math.max(times[times.length - 1], NOW);
      // the length of time the view shows; isometric, the axis runs at a slope, so less of it fits across
      const len = () => ISO ? Math.round(Math.min(view.clientWidth || 800, 2 * (view.clientHeight || 400)) * 0.72)
        : (H ? view.clientWidth : view.clientHeight) || 800;

      // Time → position, piecewise: real time at the current scale, except that an empty stretch longer than
      // BREAK_MIN pixels is drawn as a break of fixed size (marked, with how long it was).
      const uniq = [...new Set([...times, t1])];
      function segments(scale) {
        const segs = [];  // {ta, tb, pa, pb, brk}
        let p = M;
        const lead = Math.max(HOUR, (t1 - t0) * 0.02);
        segs.push({ ta: t0 - lead, tb: t0, pa: p, pb: p += lead * scale, brk: false });
        for (let i = 1; i < uniq.length; i++) {
          const ta = uniq[i - 1], tb = uniq[i], d = (tb - ta) * scale;
          const brk = d > BREAK_MIN;
          segs.push({ ta, tb, pa: p, pb: p += brk ? BREAK_W : d, brk });
        }
        segs.push({ ta: t1, tb: t1 + lead, pa: p, pb: p += lead * scale, brk: false });
        return segs;
      }
      const lengthAt = (scale) => { const g = segments(scale); return g[g.length - 1].pb + M; };
      function fitScale() {  // the largest scale at which everything fits (breaks make length non-linear: bisect)
        let lo = 1e-15, hi = maxScale;
        if (lengthAt(hi) <= len()) return hi;
        for (let i = 0; i < 60; i++) { const mid = Math.sqrt(lo * hi); if (lengthAt(mid) <= len()) lo = mid; else hi = mid; }
        return lo;
      }
      let segs = [];
      const pos = (t) => {
        let lo = 0, hi = segs.length - 1;
        while (lo < hi) { const m = (lo + hi) >> 1; if (segs[m].tb < t) lo = m + 1; else hi = m; }
        const g = segs[lo];
        return g.tb === g.ta ? g.pa : g.pa + (g.pb - g.pa) * Math.min(1, Math.max(0, (t - g.ta) / (g.tb - g.ta)));
      };
      const timeAt = (p) => {
        const g = segs.find((x) => p <= x.pb) || segs[segs.length - 1];
        return g.pb === g.pa ? g.ta : g.ta + (g.tb - g.ta) * Math.min(1, Math.max(0, (p - g.pa) / (g.pb - g.pa)));
      };
      // Isometric: the view scrolls over the projected ground; a time position is where the axis crosses the view
      // (the time at the view's middle is where the axis crosses it: x = u − axis + cross, y = (u + axis) / 2 + oy)
      const scrollPos = () => ISO ? view.scrollLeft + view.clientWidth / 2 + isoAxis - isoCross - len() / 2 : H ? view.scrollLeft : view.scrollTop;
      const setScroll = (v) => {
        if (ISO) {
          const uc = v + len() / 2;
          view.scrollLeft = uc - isoAxis + isoCross - view.clientWidth / 2;
          view.scrollTop = (uc + isoAxis) / 2 + isoOY - view.clientHeight / 2;
        }
        else if (H) view.scrollLeft = v; else view.scrollTop = v;
      };

      // The calendar behind the cards, as on the town's ground: year, month, week and day lines in falling
      // strengths, alternate months shaded, and their names along the edge. Finer lines appear as you zoom in.
      function calendar(L, cross) {
        const out = [], perDay = tlScale * DAY;
        const real = (t) => segs.some((g) => !g.brk && t >= g.ta && t <= g.tb);  // not inside a shortened stretch
        const line = (t, kind) => out.push(el("div", { class: `tl-cal-line ${kind}`, style: H ? `left:${pos(t)}px` : `top:${pos(t)}px` }));
        const label = (t, kind, text, row = 0) => out.push(el("div", { class: `tl-cal-label ${kind}`,
          style: H ? `left:${pos(t)}px;top:${6 + row * 18}px` : `top:${pos(t)}px;left:${8}px;margin-top:${row * 16}px` }, text));
        const from = timeAt(0), to = timeAt(L);
        const d = new Date(from); d.setHours(0, 0, 0, 0); d.setDate(1);
        const mName = (x, year) => x.toLocaleDateString(undefined, year ? { month: "short", year: "numeric" } : { month: H && perDay * 30 > 160 ? "long" : "short" });
        // months: shade every other one, a line at each first, its name where there's room
        let lastLabel = -Infinity, first = true;
        for (; d.getTime() <= to; d.setMonth(d.getMonth() + 1)) {
          const a = d.getTime(), next = new Date(d); next.setMonth(next.getMonth() + 1);
          const pa = pos(Math.max(a, from)), pb = pos(Math.min(next.getTime(), to));
          if (d.getMonth() % 2) out.push(el("div", { class: "tl-cal-band", style: H ? `left:${pa}px;width:${pb - pa}px` : `top:${pa}px;height:${pb - pa}px` }));
          const isYear = d.getMonth() === 0;
          if (a >= from && real(a)) line(a, isYear ? "year" : "month");
          // the name goes where the month's real time starts (a month that begins in a shortened stretch too)
          const g = segs.find((x) => !x.brk && x.tb > a && x.ta < next.getTime() && x.pb - x.pa > 2);
          const at = first ? Math.max(a, from) : g ? Math.max(a, g.ta) : a, p = pos(at);
          if ((first || g) && p - lastLabel > (H ? 64 : 34) && pb - p > (H ? 30 : 16)) {
            label(at, isYear || first ? "year" : "month", mName(d, isYear || first));
            lastLabel = p;
          }
          first = false;
        }
        // weeks (Mondays) once a week is 14px; days once a day is 14px, numbered once a day is 26px
        if (perDay * 7 >= 14) {
          const w = new Date(from); w.setHours(0, 0, 0, 0);
          for (; w.getTime() <= to; w.setDate(w.getDate() + 1)) {
            const t = w.getTime();
            if (!real(t) || w.getDate() === 1) continue;
            if (w.getDay() === 1) line(t, "week");
            else if (perDay >= 14) line(t, "day");
            if (perDay >= 26) label(t + DAY / 2, "day", perDay >= 70 ? w.toLocaleDateString(undefined, { weekday: "short", day: "numeric" }) : String(w.getDate()), 1);
          }
        }
        // the weeks around today by name (This week, Last week, 2 weeks ago … Next week), across their middle,
        // once a week is wide enough to hold one; this week shaded
        if (perDay * 7 >= 72) {
          const monday = (t) => { const d = new Date(t); d.setHours(0, 0, 0, 0); d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); return d; };
          const now0 = monday(NOW).getTime();
          for (const w = monday(from); w.getTime() <= to; w.setDate(w.getDate() + 7)) {
            const a = w.getTime(), b = new Date(w).setDate(w.getDate() + 7);
            const k = Math.round((now0 - a) / (7 * DAY));
            if (k < -1 || k > 12 || !real(a + 3.5 * DAY)) continue;
            if (k === 0) out.push(el("div", { class: "tl-cal-week-now", style: H ? `left:${pos(a)}px;width:${pos(b) - pos(a)}px` : `top:${pos(a)}px;height:${pos(b) - pos(a)}px` }));
            const name = k === 0 ? "This week" : k === 1 ? "Last week" : k === -1 ? "Next week" : `${k} weeks ago`;
            label((a + b) / 2, `week-rel${k === 0 ? " now" : ""}`, name, 2);
          }
        }
        return out;
      }

      function layout() {
        sizeCards();
        const fs = fitScale();
        if (tlScale === null || tlFitted || tlScale < fs) { tlScale = fs; tlFitted = true; }  // fitted stays fitted on resize
        tlScale = Math.min(tlScale, maxScale);
        segs = segments(tlScale);
        const L = segs[segs.length - 1].pb + M;
        const viewCross = ISO ? crossOf() : H ? view.clientHeight : view.clientWidth;
        // Tracks: a band each, across the view (more scroll); a label strip, the track's own axis, then its rows of
        // cards. Few tracks: each gets more rows, filling the view; many: one row each.
        const RP = (ISO ? 2 * CARD.h + 14 : H ? CARD.h : CARD.w) + GAP, LBL = 22, IN = 12;
        const bands = [];
        if (tl.tracks && shownVals.length) {
          const avail = (viewCross - CAL) / shownVals.length;
          const nRows = clamp(Math.floor((avail - LBL - 2 * IN) / RP), 1, 6);
          const size = Math.max(LBL + 2 * IN + nRows * RP, avail);
          shownVals.forEach((v, i) => {
            const b0 = Math.round(CAL + i * size);
            bands.push({ v, b0, size, rows: nRows, ax: b0 + LBL, color: colorOf(v) });
          });
        }
        const cross = bands.length ? Math.max(viewCross, Math.ceil(CAL + bands.length * bands[0].size)) : viewCross;
        const axis = Math.round(CAL + (cross - CAL) / 2);
        if (ISO) {
          isoCross = cross; isoAxis = axis; isoOY = CARD.h + 24;
          track.style.width = `${L + cross}px`;
          track.style.height = `${(L + cross) / 2 + isoOY + 24}px`;
        } else {
          track.style.width = H ? `${L}px` : bands.length ? `${cross}px` : "100%";
          track.style.height = H ? (bands.length ? `${cross}px` : "100%") : `${L}px`;
        }
        const at = (p, c) => H ? `left:${p}px;top:${c}px` : `top:${p}px;left:${c}px`;
        // Lanes: DEPTH rows each side of the axis (lane l: side l % 2, 0 above or left; row l >> 1 out from the
        // axis). A card takes a free lane, nearest rows first and the sides alternating, so close cards interleave;
        // only when every lane is taken does it join the nearest cluster. Cards at one spot always cluster.
        const place = (list, NL, order, placed = () => {}) => {
          const lanes = Array(NL).fill(-Infinity), last = Array(NL).fill(null), out = [];
          for (const r of list) {
            const p = pos(timeOf(r));
            const here = last.find((cl) => cl && cl.t === timeOf(r));
            if (here) { here.items.push(r); continue; }
            const l = order().find((x) => lanes[x] + GAP <= p - ext / 2);
            if (l !== undefined) {
              placed(l);
              const cl = { items: [r], lane: l, at: p, t: timeOf(r) };
              out.push(cl); last[l] = cl; lanes[l] = p + ext / 2;
            } else {
              last.filter(Boolean).sort((x, y) => Math.abs(x.at - p) - Math.abs(y.at - p))[0].items.push(r);
            }
          }
          return out;
        };
        const cs = H ? CARD.h : CARD.w;
        let clusters;
        if (bands.length) {  // in a track: rows out from its axis, nearest first; the stem from its axis
          clusters = bands.flatMap((b) => place(dated.filter((r) => valuesOf(r).includes(b.v)), b.rows, () => [...Array(b.rows).keys()])
            .map((cl) => ({ ...cl, band: b, axisAt: b.ax, stemAt: b.ax, reach: IN + cl.lane * RP, crossAt: b.ax + IN + cl.lane * RP })));
        } else {
          let flip = 0;
          const order = () => { const o = []; for (let d = 0; d < DEPTH; d++) o.push(2 * d + flip, 2 * d + 1 - flip); return o; };
          clusters = place(dated, 2 * DEPTH, order, (l) => { flip = 1 - (l % 2); }).map((cl) => {
            const up = cl.lane % 2 === 0, reach = OFF + (cl.lane >> 1) * PITCH;
            return { ...cl, axisAt: axis, stemAt: up ? axis - reach : axis, reach, crossAt: up ? axis - reach - cs : axis + reach };
          });
        }
        const parts = calendar(L, cross);
        // the tracks' bands (alternate ones shaded) and their names along the label strip, repeated so one is
        // always in view
        bands.forEach((b, i) => {
          parts.push(el("div", { class: `tl-band${i % 2 ? " alt" : ""}`, style: `--lane:${b.color};${H ? `top:${b.b0}px;height:${b.size}px;width:${L}px` : `left:${b.b0}px;width:${b.size}px;height:${L}px`}` }));
          const every = Math.max(400, len() * 0.8);
          for (let p = M; p < L - M; p += every) {
            parts.push(el("div", { class: "tl-band-label", style: `--lane:${b.color};${H ? `left:${p}px;top:${b.b0 + 3}px` : `top:${p}px;left:${b.b0 + 3}px`}` }, b.v));
          }
        });
        const axes = bands.length ? bands.map((b) => b.ax) : [axis];
        parts.push(el("div", { class: "tl-today", style: H ? `left:${pos(NOW)}px` : `top:${pos(NOW)}px`, title: when(new Date(NOW).toISOString()) },
          el("span", {}, "Today")));
        // the axis, drawn per segment: solid for real time, a zigzag gap for a break
        axes.forEach((ax, i) => {
          for (const g of segs) {
            if (g.brk) {
              parts.push(el("div", { class: "tl-break", style: H ? `left:${g.pa}px;width:${g.pb - g.pa}px;top:${ax}px` : `top:${g.pa}px;height:${g.pb - g.pa}px;left:${ax}px`,
                title: `Nothing for ${dur(g.tb - g.ta)} (${span(g.ta, g.tb)}): this stretch is shortened` },
                i ? null : el("span", {}, `${dur(g.tb - g.ta)}`)));
            } else {
              parts.push(el("div", { class: "tl-axis", style: H ? `left:${g.pa}px;width:${g.pb - g.pa}px;top:${ax}px` : `top:${g.pa}px;height:${g.pb - g.pa}px;left:${ax}px` }));
            }
          }
        });
        // ticks, in each stretch of real time; the first one carries the full date
        let first = true;
        for (const g of segs) {
          if (g.brk || g.pb - g.pa < 20) continue;
          for (const tk of ticks(g.ta, g.tb, tlScale, H ? 110 : 56)) {
            if (tlScale * DAY < (H ? 220 : 112)) break;  // days and coarser: the calendar names them
            const label = first ? new Date(tk.t).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" })
              + (new Date(tk.t).getHours() || new Date(tk.t).getMinutes() ? ` ${new Date(tk.t).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })}` : "") : tk.label;
            first = false;
            parts.push(el("div", { class: `tl-tick${tk.major ? " major" : ""}`, style: at(pos(tk.t), axes[0]) }, el("span", {}, label)));
          }
        }
        // A cluster's members by name, in the text beside its stack: as many lines as the card's height holds
        // (the last saying how many more), each cut short with an ellipsis. Below or pictures-only: none.
        const LINE = 15, HEAD = 42;
        const names = (items) => {
          if (tl.lay !== "beside") return null;
          const lines = Math.floor((CARD.h - HEAD) / LINE), textW = CARD.w - Math.round(tl.size * 1.6) - 28;
          const cols = Math.max(1, Math.min(3, Math.floor(textW / 120))), room = lines * cols;
          if (room < 1) return null;
          const shown = items.length > room ? items.slice(0, room - 1) : items;
          return el("span", { class: "tl-names", style: `--cols:${cols}` }, ...shown.map((r) => el("span", {}, r.c.title || r.name)),
            items.length > shown.length ? el("span", { class: "more" }, `+${items.length - shown.length} more`) : null);
        };
        for (const cl of clusters) {
          const ts = cl.items.map(timeOf), lo = pos(Math.min(...ts)), hi = pos(Math.max(...ts));
          const { crossAt, stemAt, reach, axisAt } = cl;
          let style = `${at(cl.at - ext / 2, crossAt)};width:${CARD.w}px;height:${CARD.h}px`;
          if (ISO) {  // its plot on the ground, and the card standing on the plot's middle
            parts.push(el("div", { class: "tl-plot", style }));
            const [x, y] = proj(cl.at, crossAt + cs / 2);
            style = `left:${x - CARD.w / 2}px;top:${y - CARD.h - 6}px;width:${CARD.w}px;height:${CARD.h}px;z-index:${Math.round(y) + 10}`;
          }
          parts.push(el("div", { class: "tl-stem", style: H ? `left:${cl.at}px;top:${stemAt}px;height:${reach}px`
            : `top:${cl.at}px;left:${stemAt}px;width:${reach}px` }));
          if (hi - lo > 2) parts.push(el("div", { class: "tl-span", style: H ? `left:${lo}px;width:${hi - lo}px;top:${axisAt}px` : `top:${lo}px;height:${hi - lo}px;left:${axisAt}px` }));
          for (const t of ts) parts.push(el("div", { class: "tl-dot", style: at(pos(t), axisAt) }));
          if (cl.items.length === 1) {
            const r = cl.items[0];
            parts.push(el("button", { type: "button", class: `tl-card lay-${tl.lay}${goneCls(r.c)}`, style, "data-p": r.bpath,
              title: [r.folder, r.c.title || r.name, when(timeOf(r)), r.c.description].filter(Boolean).join("\n"),
              onclick: () => navigate({ open: r.bpath }) },
              picture(r.c, "tl-pic"),
              el("span", { class: "tl-meta" }, el("strong", {}, r.c.title || r.name), el("span", { class: "muted" }, when(timeOf(r))))));
          } else {
            const n = cl.items.length, tMin = Math.min(...ts), tMax = Math.max(...ts);
            // all on one day (or so close that even fully zoomed in they'd overlap): a grid of them, not a zoom
            const same = dayKey(tMin) === dayKey(tMax) || (tMax - tMin) * maxScale < ext;
            parts.push(el("button", { type: "button", class: `tl-card cluster lay-${tl.lay}`, style,
              title: cl.items.map((r) => `${r.c.title || r.name} · ${when(timeOf(r))}`).join("\n") + (same ? "\n\nClick to see them all" : "\n\nClick to zoom in"),
              onclick: () => same ? navigate({ group: dayKey(tMin) + (cl.band ? `@${tl.tracks}:${cl.band.v}` : "") }) : zoomTo(tMin, tMax) },
              el("span", { class: "tl-stack" }, cl.items.slice(0, 3).reverse().map((r, k, arr) =>
                el("span", { class: "tl-layer", style: `--k:${arr.length - 1 - k}` }, picture(r.c, "tl-pic")))),
              el("span", { class: "tl-count" }, String(n)),
              el("span", { class: "tl-meta" }, el("strong", {}, `${n} artefacts`), el("span", { class: "muted" }, span(tMin, tMax)),
                names(cl.items))));
          }
        }
        if (ISO) {
          const isCard = (n) => n.classList.contains("tl-card");
          const ground = el("div", { class: "tl-ground", style: `width:${L}px;height:${cross}px;transform:matrix(1,0.5,-1,0.5,${isoCross},${isoOY})` },
            ...parts.filter((n) => !isCard(n)));
          track.replaceChildren(ground, ...parts.filter(isCard));
          if (tlFitted) { setScroll(0); if (bands.length) view.scrollTop = 0; }  // fitted: the whole axis across the view (tracks: from the first)
        } else track.replaceChildren(...parts);
        const nBreaks = segs.filter((g) => g.brk).length;
        rangeNote.textContent = `${dated.length} artefact${dated.length === 1 ? "" : "s"}, ${span(t0, times[times.length - 1])}`
          + (nBreaks ? ` · ${nBreaks} empty stretch${nBreaks === 1 ? "" : "es"} shortened` : "");
      }
      const dur = (ms) => ms < HOUR ? `${Math.round(ms / MIN)} min` : ms < 2 * DAY ? `${Math.round(ms / HOUR)} h` : ms < 60 * DAY ? `${Math.round(ms / DAY)} days`
        : ms < 730 * DAY ? `${Math.round(ms / (30 * DAY))} months` : `${Math.round(ms / (365 * DAY))} years`;
      // zoom keeping the time under `client` (a pointer position, else the middle) where it is
      function zoom(f, client) {
        const rect = view.getBoundingClientRect();
        const rel = client === undefined ? len() / 2 : client - (H ? rect.left : rect.top) - (ISO ? (view.clientWidth - len()) / 2 : 0);
        const t = timeAt(scrollPos() + rel);
        tlScale = Math.min(Math.max(tlScale * f, fitScale()), maxScale);
        tlFitted = tlScale <= fitScale();
        layout();
        setScroll(pos(t) - rel);
      }
      // An animated zoom: the scale (on a log curve, so each frame looks like the same step) and the time in
      // the middle glide to their targets, the layout redrawn each frame. Reduce Motion: straight there.
      let glideRaf = 0;
      function glide(s1, c1, done) {
        cancelAnimationFrame(glideRaf);
        const s0 = tlScale, c0 = timeAt(scrollPos() + len() / 2), T = 420, start = performance.now();
        const frame = (k) => {
          tlScale = Math.exp(Math.log(s0) + (Math.log(s1) - Math.log(s0)) * k);
          tlFitted = false;
          layout();
          setScroll(pos(c0 + (c1 - c0) * k) - len() / 2);
        };
        if (matchMedia("(prefers-reduced-motion: reduce)").matches || !(s0 > 0)) { frame(1); if (done) done(); return; }
        const step = (now) => {
          const x = Math.min(1, (now - start) / T), k = x < 0.5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2;  // ease in-out
          frame(k);
          if (x < 1) glideRaf = requestAnimationFrame(step); else if (done) done();
        };
        glideRaf = requestAnimationFrame(step);
      }
      function zoomTo(lo, hi) {  // a cluster: glide in until it spreads out
        const w = Math.max(hi - lo, MIN);
        glide(Math.min(Math.max((len() - 2 * M) / (w * 1.8), fitScale()), maxScale), (lo + hi) / 2);
      }
      function zoomBy(f) {  // the − + buttons and keys: a glided step about the middle
        glide(Math.min(Math.max(tlScale * f, fitScale()), maxScale), timeAt(scrollPos() + len() / 2),
          () => { tlFitted = tlScale <= fitScale(); });
      }
      const spanScale = (ms) => Math.min(Math.max((len() - 2 * M) / ms, fitScale()), maxScale);
      function zoomSpan(ms) { glide(spanScale(ms), timeAt(scrollPos() + len() / 2)); }
      function fit() {
        const fs = fitScale(), now = segs;
        segs = segments(fs);  // the time that will be in the middle once fitted
        const c = timeAt(len() / 2);
        segs = now;
        tlFit = true;
        glide(fs, c, () => { tlScale = null; layout(); setScroll(0); });
      }
      tlApi = { zoom: zoomBy, fit, today: toToday, span: zoomSpan, full: () => tlFull, exitFull: () => setFull(false) };
      view.addEventListener("wheel", (e) => {
        e.preventDefault();
        cancelAnimationFrame(glideRaf);
        // Horizontal: the wheel (up/down) zooms; a sideways swipe or Shift + wheel pans along time.
        // Vertical, the other way round, so scrolling moves along time as on any page: the wheel pans; a
        // sideways swipe or Shift + wheel zooms. A pinch (ctrl + wheel) zooms in both.
        const side = Math.abs(e.deltaX) > Math.abs(e.deltaY), d = side ? e.deltaX : e.deltaY;
        const zooms = e.ctrlKey || (H ? !(e.shiftKey || side) : e.shiftKey || side);
        if (zooms) {
          zoom(Math.exp(-Math.max(-60, Math.min(60, d)) * (e.ctrlKey ? 0.02 : 0.006)), H ? e.clientX : e.clientY);
        } else if (ISO) setScroll(scrollPos() + d);
        else if (H) view.scrollLeft += d; else view.scrollTop += d;
      }, { passive: false });
      // drag anywhere to pan; a card opens on release only if the pointer didn't travel (a drag never opens one)
      // Touch (and pen): two fingers pinch to zoom about their middle, and move it to pan; one finger pans,
      // and a flick carries on, slowing. The page itself never zooms or scrolls under the timeline.
      let drag = null, pinch = null, coast = 0;
      const pts = new Map();
      const mid = () => { const [a, b] = [...pts.values()]; return { d: Math.hypot(a.x - b.x, a.y - b.y), x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }; };
      view.addEventListener("pointerdown", (e) => {
        if (e.button !== 0) return;
        cancelAnimationFrame(coast); cancelAnimationFrame(glideRaf);
        if (tlMore) setMore(false);
        if (e.isPrimary) { pts.clear(); pinch = null; }  // a fresh touch: nothing left over from the last
        pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
        if (pts.size === 2) {  // a second finger: from a drag to a pinch (and no card opens on release)
          // zooming redraws the cards, so the fingers' own targets go: keep their events on the view
          for (const pid of pts.keys()) try { view.setPointerCapture(pid); } catch { /* already gone */ }
          pinch = mid();
          if (drag) drag.moved = true; else drag = { moved: true };
          view.classList.add("dragging");
          return;
        }
        if (pts.size === 1) drag = { x: e.clientX, y: e.clientY, l: view.scrollLeft, t: view.scrollTop, moved: false, id: e.pointerId,
          touch: e.pointerType !== "mouse", vx: 0, vy: 0, at: performance.now(), px: e.clientX, py: e.clientY };
      });
      view.addEventListener("pointermove", (e) => {
        if (pts.has(e.pointerId)) pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
        if (pinch && pts.size >= 2) {
          const m = mid();
          if (pinch.d > 0 && m.d > 0) zoom(m.d / pinch.d, H ? m.x : m.y);
          const dx = m.x - pinch.x, dy = m.y - pinch.y;
          if (ISO) { view.scrollLeft -= dx; view.scrollTop -= dy; } else if (H) view.scrollLeft -= dx; else view.scrollTop -= dy;
          pinch = m;
          return;
        }
        if (!drag || pinch || drag.id !== e.pointerId) return;
        const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
        if (!drag.moved && Math.hypot(dx, dy) > 4) { drag.moved = true; view.setPointerCapture(drag.id); view.classList.add("dragging"); }
        if (drag.moved) {
          view.scrollLeft = drag.l - dx; view.scrollTop = drag.t - dy;
          const now = performance.now(), dt = Math.max(1, now - drag.at);
          drag.vx = 0.8 * ((e.clientX - drag.px) / dt) + 0.2 * drag.vx; drag.vy = 0.8 * ((e.clientY - drag.py) / dt) + 0.2 * drag.vy;
          drag.at = now; drag.px = e.clientX; drag.py = e.clientY;
        }
      });
      const stop = (e) => {
        pts.delete(e.pointerId);
        if (pts.size >= 1) { if (pinch && pts.size < 2) pinch = null; return; }  // lifting one finger of a pinch: wait for the other
        const d = drag;
        pinch = null;
        setTimeout(() => { drag = null; }, 0);
        view.classList.remove("dragging");
        // a flick: carry on at the finger's speed, slowing, unless it had stopped before lifting
        if (d && d.touch && d.moved && d.vx !== undefined && performance.now() - d.at < 80 && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
          let vx = d.vx, vy = d.vy, last = performance.now();
          const step = (now) => {
            const dt = now - last; last = now;
            view.scrollLeft -= vx * dt; view.scrollTop -= vy * dt;
            vx *= Math.pow(0.995, dt); vy *= Math.pow(0.995, dt);
            if (Math.hypot(vx, vy) > 0.02) coast = requestAnimationFrame(step);
          };
          coast = requestAnimationFrame(step);
        }
      };
      view.addEventListener("pointerup", stop);
      view.addEventListener("pointercancel", stop);
      view.addEventListener("click", (e) => { if (drag && drag.moved) { e.stopPropagation(); e.preventDefault(); } }, true);
      let resizeRaf = 0;
      new ResizeObserver(() => { cancelAnimationFrame(resizeRaf); resizeRaf = requestAnimationFrame(() => { if (view.isConnected) layout(); }); }).observe(view);
      // the view fills the rest of the window's height (the page itself stays put); full screen sizes by flex
      const fitHeight = () => {
        if (!view.isConnected) { removeEventListener("resize", fitHeight); return; }
        if (tlFull) { view.style.height = ""; return; }
        const top = view.getBoundingClientRect().top + scrollY;
        const sb = document.querySelector(".statusbar");  // the index page's status bar takes the bottom
        view.style.height = `${Math.max(360, innerHeight - top - 10 - (sb ? sb.offsetHeight : 0))}px`;
      };
      addEventListener("resize", fitHeight);
      requestAnimationFrame(() => {
        fitHeight();
        const fresh = tlScale === null && !tlFit && tlFocus === null;
        layout();
        // a fresh timeline opens on the last month, today near its right edge (all of it, if it's shorter)
        if (fresh) {
          const s = spanScale(MONTH);
          if (s > tlScale) { tlScale = s; tlFitted = false; layout(); setScroll(pos(NOW - 0.45 * MONTH) - len() / 2); }
        }
        if (tlFocus !== null) { setScroll(pos(tlFocus) - len() / 2); tlFocus = null; }
      });
      return [wrap, undated ? el("p", { class: "muted small" }, `${undated} without a date aren't shown.`) : null];
    };

    const body = el("div", { class: "vbody" });
    const buttons = {};
    let view = getView();
    const nFolders = (tt) => tt.dirs.size + [...tt.dirs.values()].reduce((n, s) => n + nFolders(s), 0);

    // Thumbnail sizes: a slider for each view that shows thumbnails (the timeline has its own), each view's
    // size remembered in this browser. They are CSS variables, so a change needs no re-render.
    const SIZE_KEY = "sdlc-artefacts-sizes";
    const SIZES = {
      grid: { min: 150, max: 460, def: 240, label: "Card size", css: "--card-w" },
      list: { min: 28, max: 160, def: 48, label: "Thumbnail size", css: "--list-thumb" },
      carousel: { min: 56, max: 220, def: 84, label: "Strip thumbnail size", css: "--strip-thumb" },
      home: { min: 32, max: 120, def: 56, label: "Thumbnail size", css: "--home-thumb" },
      "feed-list": { min: 56, max: 240, def: 96, label: "Thumbnail size", css: "--feed-thumb" },
      "feed-posts": { min: 360, max: 900, def: 560, label: "Post width", css: "--feed-col" },
      slides: { min: 96, max: 260, def: 150, label: "Slide strip width", css: "--film-w" },
    };
    const sizeKey = () => view === "feed" ? `feed-${feedLayout}` : view;  // the Feed: one size for each layout
    const sizes = (() => { try { const v = JSON.parse(localStorage.getItem(SIZE_KEY) || "{}"); return v && typeof v === "object" ? v : {}; } catch { return {}; } })();
    const sizeOf = (k) => { const z = SIZES[k], v = Number(sizes[k]); return Number.isFinite(v) && v > 0 ? Math.min(z.max, Math.max(z.min, v)) : z.def; };
    const applySizes = () => { for (const [k, z] of Object.entries(SIZES)) document.body.style.setProperty(z.css, `${sizeOf(k)}px`); };
    applySizes();
    const sizeInput = el("input", { type: "range", step: "1", "aria-label": "Thumbnail size" });
    const sizeBox = el("label", { class: "vsize" }, el("span", {}, "Size"), sizeInput);
    sizeInput.addEventListener("input", () => {
      if (!SIZES[sizeKey()]) return;
      sizes[sizeKey()] = Number(sizeInput.value);
      try { localStorage.setItem(SIZE_KEY, JSON.stringify(sizes)); } catch { /* private mode */ }
      applySizes();
    });
    const paintSize = () => {
      const z = SIZES[sizeKey()];
      sizeBox.hidden = !z;
      if (!z) return;
      sizeInput.min = z.min; sizeInput.max = z.max; sizeInput.value = sizeOf(sizeKey());
      sizeBox.title = `${z.label} (remembered for this view${view === "feed" ? " and layout" : ""})`;
    };

    // Home: a dashboard of what changed. The very latest is the hero; then a few figures, recent changes by
    // day, and the starred ones. "Changed" is when its current version was published.
    const changedAt = (r) => r.c.updated || r.c.made || r.c.created || "";
    const bucketOf = (iso) => {
      const d0 = new Date(); d0.setHours(0, 0, 0, 0);
      const t = Date.parse(iso), days = t >= d0 ? 0 : Math.floor((d0 - t) / 864e5) + 1;
      return days === 0 ? "Today" : days === 1 ? "Yesterday" : days < 7 ? "This week" : days < 31 ? "This month" : "Earlier";
    };
    const recentItem = (r) => el("a", { class: `recent${goneCls(r.c)}`, href: href(r), "data-p": r.bpath, "data-ql": "" },
      lookPic(r, "tiny"),
      el("div", { class: "rmeta" }, el("div", { class: "rtitle" }, r.c.title || r.name),
        el("div", { class: "rsub" }, r.folder ? el("span", { class: "mono" }, r.folder) : null, suffix(r.c)), snip(r, "snip small")),
      el("span", { class: "rwhen", title: when(changedAt(r)) }, ago(changedAt(r))),
      starBtn(r.bpath));
    // Home's hero: the last ten changes as a carousel that moves on by itself, one slide every HERO_MS, with their
    // thumbnails under it. A thin line under the current thumbnail runs down to the next slide; it waits while the
    // pointer is over the hero, and the play / pause button (remembered) stops it. Reduced motion starts paused.
    const HERO_MS = 7000, HERO_KEY = "sdlc-artefacts-hero-play";
    let heroIdx = 0;
    let heroPlay = (() => { try { const v = localStorage.getItem(HERO_KEY); return v === null ? !matchMedia("(prefers-reduced-motion: reduce)").matches : v === "1"; } catch { return true; } })();
    const heroShow = (list) => {
      if (!list.length) return null;
      heroIdx = Math.min(heroIdx, list.length - 1);
      const sec = el("section", { class: "hero" });
      const playBtn = el("button", { type: "button", class: "hero-play" });
      const paintPlay = () => {
        playBtn.replaceChildren(ico(heroPlay ? "pause" : "play", 14));
        playBtn.title = playBtn.ariaLabel = heroPlay ? "Pause the slides" : "Play the slides";
        sec.classList.toggle("paused", !heroPlay);
      };
      playBtn.addEventListener("click", () => {
        heroPlay = !heroPlay; paintPlay();
        try { localStorage.setItem(HERO_KEY, heroPlay ? "1" : "0"); } catch { /* private mode */ }
      });
      // the slide (picture and text) shows `i`: the current one, or the thumbnail under the pointer while it's there
      const left = el("div", { class: "hero-left" }), info = el("div", { class: "hero-info" });
      const fill = (i) => {
        const hero = list[i];
        const pic = el("a", { class: "hero-pic", href: href(hero), title: "Its page: versions and links" }, picture(hero.c));
        const old = left.querySelector(".hero-pic");
        if (old) old.replaceWith(pic); else left.prepend(pic);
        info.replaceChildren(...[
          el("div", { class: "eyebrow" }, i === 0 ? "Latest change " : `Change ${i + 1} of ${list.length} `,
            el("span", { title: when(changedAt(hero)) }, `· ${ago(changedAt(hero))}`)),
          el("h2", {}, el("a", { href: href(hero) }, hero.c.title || hero.name), " ", starBtn(hero.bpath)),
          descOf(hero.c, "desc full"),
          el("div", { class: "line" }, hero.folder ? el("span", { class: "mono muted" }, hero.folder) : null, suffix(hero.c), current(hero.c), tag(hero.c)),
          el("div", { class: "hero-actions" },
            el("button", { type: "button", class: "primary", onclick: () => navigate({ open: hero.bpath }) }, "Preview"),
            el("a", { class: "btn", href: href(hero) }, "Versions and links"),
            el("a", { class: "btn", href: liveUrl(hero), target: "_blank", rel: "noopener" }, "Open ", ico("external-link", 13)))].filter(Boolean));
      };
      // ▶ / ❚❚ sits outside the thumbnails' scrolling row, so it's always in view
      const strip = el("div", { class: "hero-strip" });
      const bar = el("div", { class: "hero-bar" }, playBtn, strip);
      const paint = () => {
        strip.replaceChildren(...list.map((r, i) =>
          el("button", { type: "button", class: `hero-pick${i === heroIdx ? " on" : ""}`, title: r.c.title || r.name, "aria-label": `Show ${r.c.title || r.name}`,
            "aria-current": i === heroIdx ? "true" : null, onclick: () => { heroIdx = i; sec.classList.remove("peek"); paint(); },
            onmouseenter: () => { sec.classList.add("peek"); fill(i); },
            onmouseleave: () => { sec.classList.remove("peek"); fill(heroIdx); } },
            picture(r.c, "tiny"),
            i === heroIdx && list.length > 1 ? el("span", { class: "hero-timer", style: `animation-duration:${HERO_MS}ms`,
              onanimationend: () => { heroIdx = (heroIdx + 1) % list.length; paint(); } }) : null)));
        fill(heroIdx);
        const on = strip.querySelector(".on");
        if (on) requestAnimationFrame(() => { strip.scrollLeft = on.offsetLeft - strip.offsetLeft - (strip.clientWidth - on.offsetWidth) / 2; });
      };
      if (list.length > 1) left.append(bar);
      sec.append(left, info);
      paintPlay(); paint();
      return sec;
    };
    // 029: a site's `featured` artefact (its introduction) leads Home, whatever changed since
    const featuredFirst = (list) => {
      const f = SITE && SITE.featured;
      const i = f ? list.findIndex((r) => r.bpath === f || r.bpath.endsWith("/" + f)) : -1;
      return i > 0 ? [list[i], ...list.slice(0, i), ...list.slice(i + 1)] : list;
    };
    const home = () => {
      const recent = rows.filter((r) => changedAt(r)).sort((a, b) => changedAt(b).localeCompare(changedAt(a)));
      const hero = recent.find((r) => !r.c.unpublished) || recent[0];  // the latest that's still published
      const week = Date.now() - 7 * 864e5;
      const starredRows = rows.filter((r) => stars.has(r.bpath));
      const tile = (n, label, onclick) => el(onclick ? "button" : "div", { class: "tile", type: onclick ? "button" : null, onclick },
        el("b", {}, String(n)), el("span", {}, label));
      const kinds = new Map();
      for (const r of rows) { const k = typeOf(r.c); kinds.set(k, (kinds.get(k) || 0) + 1); }
      const groups = new Map();
      for (const r of recent.filter((r) => r !== hero).slice(0, 40)) { const b = bucketOf(changedAt(r)); if (!groups.has(b)) groups.set(b, []); groups.get(b).push(r); }
      return [
        SITE && SITE.intro ? el("p", { class: "site-intro" }, SITE.intro) : null,
        hero ? heroShow(featuredFirst(recent.filter((r) => !r.c.unpublished)).slice(0, 10)) : null,
        el("div", { class: "tiles" },
          tile(rows.length, rows.length === 1 ? "artefact" : "artefacts", () => show("grid")),
          tile(nFolders(scope), "folders", () => setNav(true)),
          tile(rows.filter((r) => Date.parse(changedAt(r)) >= week).length, "changed this week", () => show("timeline")),
          tile(starredRows.length, "starred", () => { setNav(true); starSec.open = true; })),
        el("div", { class: "home-cols" },
          el("section", { class: "home-recent" }, el("h3", {}, "Recent changes"),
            groups.size ? [...groups].map(([b, rs]) => el("div", { class: "rgroup" }, el("h4", {}, b), el("div", { class: "rlist" }, rs.map(recentItem))))
              : el("p", { class: "muted" }, "Nothing else yet.")),
          el("aside", { class: "home-side" },
            el("section", {}, el("h3", {}, "Starred"), starredRows.length ? el("div", { class: "rlist" }, starredRows.map(recentItem))
              : el("p", { class: "muted small" }, "Star an artefact (", ico("star", 12), ") to pin it here and in the side bar.")),
            el("section", {}, el("h3", {}, "Kinds"), el("div", { class: "kinds" }, [...kinds].sort((a, b) => b[1] - a[1]).map(([k, n]) =>
              el("div", { class: "kind" }, icon(k, 15), el("span", {}, k.label), el("b", {}, String(n))))))))];
    };

    const show = (v = view) => {
      hidePop();
      view = v;
      setView(v);
      paintPills();
      if (v !== "carousel" && location.search.includes("at=")) {  // 036: ?at= is the carousel's alone
        try { const u = new URL(location.href); if (u.searchParams.has("at")) { u.searchParams.delete("at"); history.replaceState(history.state, "", u); } } catch { /* file: pages */ }
      }
      for (const k of VIEWS) document.body.classList.toggle(`v-${k}`, k === v);
      document.body.classList.toggle("tl-wide", v === "timeline");
      const ts = terms();
      if (wantsText()) loadTexts();
      const found = all.filter((r) => ts.every((t) => matches(r, t)) && (!starOnly || stars.has(r.bpath))
        && (delOnly ? !!r.c.deleted : !(hideDel && r.c.deleted)));
      const counts = new Map();
      for (const r of all) for (const tg of tagsOf(r.c)) counts.set(tg, (counts.get(tg) || 0) + 1);
      tagBar.replaceChildren(...[...counts.keys()].sort().map((tg) =>
        el("span", {}, tagChip(tg), el("span", { class: "n" }, String(counts.get(tg))))));
      tagSection.hidden = !counts.size;
      clearTags.hidden = !words().some(isTagWord);
      try {  // the search is in the address, so a filtered view can be linked
        const u = new URL(location.href);
        if (q) u.searchParams.set("q", q); else u.searchParams.delete("q");
        history.replaceState(history.state, "", u);
      } catch { /* file: pages */ }
      t = tree(found);
      ({ at: scope, ok: scopeOk } = resolveIn());
      rows = scopeOk.length ? allRows(scope) : found;
      flat = walk(scope);
      const n = rows.length, f = nFolders(scope);
      sbCount.textContent = `${n} artefact${n === 1 ? "" : "s"}${q ? ` match “${q}”` : f ? ` · ${f} folder${f === 1 ? "" : "s"}` : ""}${q && textsLoading ? " · searching contents…" : ""}`;
      sbStars.replaceChildren(ico("star", 12, "fill"), ` ${all.filter((r) => stars.has(r.bpath)).length}`);
      sbUpdated.textContent = node.updated ? `Published ${ago(node.updated)}` : "";
      sbUpdated.title = node.updated ? when(node.updated) : "";
      paintNav();
      paintWhere();
      paintStarred(); paintDeleted(); paintSlideShows(); paintSlSync();
      paintSize();
      paintAct();
      if (v !== "timeline") tlApi = null;
      if (v === "slides") {  // its own, kept between paints (see paintSlides); the search and folder don't narrow it
        if (body.firstChild !== slRoot || body.childNodes.length !== 1) { slStageKey = ""; body.replaceChildren(slRoot); }
        paintSlides();
        for (const [k, btn] of Object.entries(buttons)) { btn.setAttribute("aria-selected", String(k === v)); btn.classList.toggle("on", k === v); }
        return;
      }
      document.body.classList.remove("sl-editing");
      const content = rows.length ? (v === "home" ? home() : v === "feed" ? feedView() : v === "list" ? list() : v === "carousel" ? carousel() : v === "timeline" ? timeline() : grid()).filter(Boolean) : [];
      body.replaceChildren(...(content.length ? content : [el("p", { class: "muted empty" }, `Nothing here matches “${q}”.`)]));
      for (const [k, btn] of Object.entries(buttons)) { btn.setAttribute("aria-selected", String(k === v)); btn.classList.toggle("on", k === v); }
      if (picked) markPicked();
    };
    // ---- The Feed (020): what happened to the artefacts in view, newest first, from each project's feed.json.
    // List (three lines a row) or Posts (one column, the thumbnail full width), each with its size on the slider.
    // An event's artefact must be in view (the side bar's folder, the search, starred-only, hidden deleted).
    const FEED_LAYOUT_KEY = "sdlc-artefacts-feed-layout", FEED_SEEN_KEY = "sdlc-artefacts-feed-seen";
    let feedLayout = (() => { try { return localStorage.getItem(FEED_LAYOUT_KEY) === "posts" ? "posts" : "list"; } catch { return "list"; } })();
    let feedFilter = "all", feedEvents = [], feedLoaded = false, feedLoading = null;
    const feedOpen = new Set();  // folded runs of publishes the reader opened
    let feedSeen = (() => { try { return localStorage.getItem(FEED_SEEN_KEY) || ""; } catch { return ""; } })();  // the newest seen
    let feedLine = feedSeen;  // this visit's "new since your last visit" line
    const evKey = (e) => `${e.address}|${e.action}|${e.at}|${e.commit || ""}`;
    const saveSeen = (iso) => {
      if (!iso || iso <= feedSeen) return;
      feedSeen = iso;
      try { localStorage.setItem(FEED_SEEN_KEY, iso); } catch { /* private mode */ }
    };
    // every project's feed below this page, merged; the events new since the last load
    function loadFeed() {
      if (feedLoading) return feedLoading;
      feedLoading = Promise.all([...feedPaths].map((p) => fetch(at(p, "_", "feed.json"), { cache: "no-store" })
        .then((r) => r.ok ? r.json() : null).then((j) => (j && Array.isArray(j.events) ? j.events : [])).catch(() => [])))
        .then((lists) => {
          const keys = new Set(), out = [];
          for (const e of lists.flat()) { const k = evKey(e); if (e && e.at && e.address && !keys.has(k)) { keys.add(k); out.push(e); } }
          out.sort((a, b) => String(b.at).localeCompare(String(a.at)));
          const before = new Set(feedEvents.map(evKey)), first = !feedLoaded;
          feedEvents = out; feedLoaded = true; feedLoading = null;
          if (first && !feedSeen && out[0]) { saveSeen(out[0].at); feedLine = feedSeen; }  // a first visit: nothing is new yet
          return first ? [] : out.filter((e) => !before.has(evKey(e)));
        });
      return feedLoading;
    }
    const FEED_ACT = {
      published: ["pub", "upload", "Published", "published"], republished: ["pub", "upload", "Back online", "published"],
      "rolled-back": ["back", "history", "Rolled back", "published"], restored: ["back", "rotate-ccw", "Restored", "changed"],
      moved: ["chg", "folder-input", "Moved", "changed"], retagged: ["chg", "tag", "Tags changed", "changed"],
      described: ["chg", "pencil", "Described", "changed"], unpublished: ["gone", "eye-off", "Unpublished", "removed"],
      deleted: ["gone", "trash-2", "Deleted", "removed"],
    };
    const actOf = (e) => FEED_ACT[e.action] || ["chg", "history", e.action, "changed"];
    const isPub = (e) => actOf(e)[3] === "published";
    const vTxt = (e) => e.version ? `v${e.version}` : "";
    const feedVerb = (e) => {
      switch (e.action) {
        case "published": return ["published ", el("b", {}, vTxt(e))];
        case "republished": return ["back online as ", el("b", {}, vTxt(e))];
        case "rolled-back": return ["rolled back to ", el("b", {}, vTxt(e))];
        case "moved": return ["moved to ", el("code", {}, e.to || "")];
        case "retagged": return ["tags ", ...(e.added || []).map((t) => el("span", { class: "ftag add" }, `#${t}`)),
          ...(e.removed || []).map((t) => el("span", { class: "ftag rem" }, `#${t}`))];
        case "described": return ["new description"];
        case "restored": return ["restored ", el("span", { class: "muted" }, "(not yet online)")];
        default: return [actOf(e)[2].toLowerCase()];
      }
    };
    const feedWho = (e) => [e.author || "", e.by && e.by !== "cli" ? el("span", { class: "muted" }, `${e.author ? " via " : ""}${e.by}`) : null];
    const feedRec = (e) => all.find((x) => x.bpath === e.address);
    const feedPath = (e, r) => r ? [...r.dirs.map((d) => d.label), r.name].join(" / ") : e.location || e.address;
    const feedP = (e) => `${e.address}@${e.commit || ""}`;
    const feedPic = (e, r, cls) => {
      const p = picture({ ...thumbFields(e), type: r ? r.c.type : e.kind, source: r ? r.c.source : e.location }, cls);
      if (actOf(e)[0] === "gone") p.classList.add("dim");
      p.append(el("button", { type: "button", class: "qlbtn", title: "Quick Look (Space)", "aria-label": `Quick Look: ${e.title || e.id}`,
        onclick: (x) => { x.preventDefault(); x.stopPropagation(); openLook(feedP(e), x.currentTarget); } },
      ico("eye", 16), el("span", { class: "ql-l" }, "Quick Look")));
      // a click anywhere else on the thumbnail opens the item (its page), as a card's does
      return r ? el("a", { class: "fpic", href: href(r), title: `Open ${e.title || e.id}` }, p) : p;
    };
    const copyLink = (r) => el("button", { type: "button", class: "ficon-btn", title: "Copy its link", "aria-label": "Copy its link",
      onclick: (x) => { x.preventDefault(); try { navigator.clipboard.writeText(new URL(liveUrl(r), location.href).href); x.currentTarget.classList.add("done"); } catch { /* no clipboard */ } } }, ico("link", 14));
    const feedActs = (r, labelled) => r ? [
      r.c.unpublished ? null : el("a", { class: "ficon-btn", href: liveUrl(r), target: "_blank", rel: "noopener", title: "Open" }, ico("external-link", 14), labelled ? " Open" : null),
      el("a", { class: "ficon-btn", href: href(r), title: "Its page and versions" }, ico("history", 14), labelled ? " Versions" : null),
      copyLink(r)] : [];
    const feedMore = (run, k) => run > 1 ? el("button", { type: "button", class: "fmore", onclick: () => { feedOpen.has(k) ? feedOpen.delete(k) : feedOpen.add(k); show(); } },
      feedOpen.has(k) ? "Fold them" : `and ${run - 1} more`) : null;
    function feedRow(e, r, run, k) {
      const [cls, icon, label] = actOf(e), unread = e.at > feedLine;
      return el("div", { class: `fev${unread ? " unread" : ""}${r ? goneCls(r.c) : ""}`, "data-p": feedP(e), "data-ql": "", "data-ev": evKey(e) },
        el("span", { class: "fdot", "aria-label": unread ? "new" : null }),
        el("span", { class: `fchip ${cls}`, title: label }, ico(icon, 14)),
        feedPic(e, r, "fthumb"),
        el("div", { class: "fwhat" },
          el("div", { class: "l1" }, r ? el("a", { href: href(r), class: `ft${cls === "gone" ? " struck" : ""}` }, e.title || e.id) : el("span", { class: "ft" }, e.title || e.id),
            " ", el("span", { class: "fverb" }, ...feedVerb(e)), " ", feedMore(run, k)),
          el("div", { class: "l2" }, ...(e.commit && e.subject ? [ico("git-commit-horizontal", 12), el("code", {}, e.commit.slice(0, 7)), " ", el("span", {}, e.subject)]
            : [el("span", {}, `${label}: no new version`)])),
          el("div", { class: "l3" }, ico("folder", 12), el("span", { class: "fpath" }, feedPath(e, r)), el("span", {}, " · ", ...feedWho(e)))),
        el("span", { class: "fwhen", title: when(e.at) }, ago(e.at)),
        el("span", { class: "facts" }, ...feedActs(r, false)));
    }
    function feedPost(e, r, run, k) {
      const [cls, icon, label] = actOf(e), unread = e.at > feedLine;
      return el("article", { class: `fpost${unread ? " unread" : ""}${r ? goneCls(r.c) : ""}`, "data-p": feedP(e), "data-ql": "", "data-ev": evKey(e) },
        el("div", { class: "ph" }, el("span", { class: `fchip ${cls}` }, ico(icon, 14)),
          el("div", { class: "who" }, el("div", {}, ...feedWho(e)), el("div", { class: "muted" }, label)),
          el("span", { class: "fwhen", title: when(e.at) }, ago(e.at)), el("span", { class: "fdot" })),
        feedPic(e, r, "fbig"),
        el("div", { class: "pb" },
          el("div", { class: "t" }, r ? el("a", { href: href(r), class: cls === "gone" ? "struck" : "" }, e.title || e.id) : e.title || e.id, " ", el("span", { class: "fverb" }, ...feedVerb(e))),
          e.commit && e.subject ? el("div", { class: "m" }, ico("git-commit-horizontal", 12), el("code", {}, e.commit.slice(0, 7)), " ", e.subject) : null,
          el("div", { class: "l3" }, ico("folder", 12), el("span", { class: "fpath" }, feedPath(e, r)))),
        feedMore(run, k) ? el("div", { class: "pmore" }, feedMore(run, k)) : null,
        el("div", { class: "pa" }, ...feedActs(r, true), r ? starBtn(r.bpath) : null));
    }
    const markRead = () => { const n = feedEvents[0]; if (n) { saveSeen(n.at); feedLine = feedSeen; } paintBell(); show(); };
    const feedView = () => {
      if (!feedLoaded) { loadFeed().then(() => { paintBell(); if (view === "feed") show(); }); return [el("p", { class: "muted empty" }, "Loading the feed…")]; }
      const inView = new Set(rows.map((r) => r.bpath));
      const shown = feedEvents.filter((e) => inView.has(e.address) && (e.action !== "deleted" || !hideDel || delOnly));
      const counts = { all: shown.length, published: 0, changed: 0, removed: 0 };
      for (const e of shown) counts[actOf(e)[3]]++;
      const list = feedFilter === "all" ? shown : shown.filter((e) => actOf(e)[3] === feedFilter);
      const bar = el("div", { class: "cardbar feedbar" },
        seg("Layout", [["list", el("span", {}, ico("list", 13), " List")], ["posts", el("span", {}, ico("gallery-vertical-end", 13), " Posts")]], feedLayout, (k) => {
          feedLayout = k; try { localStorage.setItem(FEED_LAYOUT_KEY, k); } catch { /* private mode */ } applySizes(); paintSize(); show();
        }),
        seg("Show", [["all", `All ${counts.all}`], ["published", `Published ${counts.published}`], ["changed", `Changed ${counts.changed}`], ["removed", `Removed ${counts.removed}`]],
          feedFilter, (k) => { feedFilter = k; show(); }),
        el("button", { type: "button", class: `fstar${starOnly ? " on" : ""}`, "aria-pressed": String(starOnly), onclick: () => setStarOnly(!starOnly) }, ico("star", 13), " Starred only"),
        el("button", { type: "button", class: "flink", onclick: markRead }, ico("check-check", 13), " Mark all read"));
      if (!list.length) return [bar, el("p", { class: "muted empty" }, feedEvents.length ? "Nothing in the feed matches." : "Nothing has happened here yet: the feed starts with the next publish.")];
      const out = [], wrap = el("div", { class: feedLayout === "posts" ? "fposts" : "flist" });
      let day = "", lineDone = !list.some((e) => e.at > feedLine);
      for (let i = 0; i < list.length; i++) {
        const e = list[i], r = feedRec(e);
        let run = 1;  // repeated publishes of one artefact, one after another: one row, "and N more"
        while (isPub(e) && i + run < list.length && isPub(list[i + run]) && list[i + run].address === e.address && dayKey(list[i + run].at) === dayKey(e.at)) run++;
        const k = evKey(e);
        if (!lineDone && e.at <= feedLine) { wrap.append(el("div", { class: "fsince" }, "New since your last visit ↑")); lineDone = true; }
        const d = dayKey(e.at);
        if (d !== day) { day = d; wrap.append(el("div", { class: "fday" }, dayName(d), el("span", { class: "n" }, String(list.filter((x) => dayKey(x.at) === d).length)))); }
        const one = feedLayout === "posts" ? feedPost : feedRow;
        wrap.append(one(e, r, run, k));
        if (run > 1 && feedOpen.has(k)) for (let j = 1; j < run; j++) wrap.append(one(list[i + j], r, 1, ""));
        i += run - 1;
      }
      out.push(bar, wrap);
      if (view === "feed" && feedEvents[0]) saveSeen(feedEvents[0].at);  // seen: the bell clears; the line stays for this visit
      requestAnimationFrame(paintBell);
      return out;
    };
    // The views, as editor tabs
    const TABS = { home: ["Home", "house"], feed: ["Feed", "rss"], grid: ["Cards", "layout-grid"], list: ["List", "list"], carousel: ["Carousel", "gallery-horizontal"], timeline: ["Timeline", "chart-gantt"], slides: ["Slides", "presentation"] };
    const MAC = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent), MOD = MAC ? "⌘" : "Ctrl+";
    // holding ⌘ (Ctrl elsewhere) for 300 ms shows each shortcut on its control; letting go, or using one, hides them
    const kbd = (keys) => el("span", { class: "kbd", "aria-hidden": "true" }, keys);
    let keysTimer = 0;
    const hideKeys = () => { clearTimeout(keysTimer); keysTimer = 0; document.body.classList.remove("show-keys"); };
    document.addEventListener("keydown", (e) => {
      if (e.key === (MAC ? "Meta" : "Control") && !e.repeat) { clearTimeout(keysTimer); keysTimer = setTimeout(() => document.body.classList.add("show-keys"), 300); }
      else if (e.key !== "Meta" && e.key !== "Control") hideKeys();
    });
    document.addEventListener("keyup", (e) => { if (e.key === "Meta" || e.key === "Control") hideKeys(); });
    addEventListener("blur", hideKeys);
    document.addEventListener("visibilitychange", hideKeys);
    const TIPS = { slides: "Slides: collect artefacts into a slide show and present it", carousel: "Carousel (← → to move)", timeline: "Timeline (zoom with pinch, Ctrl/⌘ + scroll, + −)" };
    const tabs = el("div", { class: "tabs", role: "tablist", "aria-label": "View" }, ...Object.entries(TABS).map(([k, [label, g]]) =>
      (buttons[k] = el("button", { type: "button", role: "tab", class: "tab", title: `${TIPS[k] || label}  ${MOD}${VIEWS.indexOf(k) + 1}`, onclick: () => show(k) },
        el("span", { class: "tg", "aria-hidden": "true" }, ico(g, 16)), el("span", { class: "vl" }, label), kbd(`${MOD}${VIEWS.indexOf(k) + 1}`)))));
    if (SHARED) buttons.slides.hidden = !URLQ.get("show");  // 027: shown once a slide show is shared with them
    // 035: what narrows the views, as pills in the search box, each cleared by its ×: the page itself when it isn't
    // the site's root (a project or folder node: × goes to the root, keeping the view and the search), the folder
    // chosen in the side bar (?in=), and All Starred / All Deleted. Paths are orange; the others the accent.
    const scopePills = el("span", { class: "spills" });
    const pill = (cls, icn, label, tip, clear) => el("span", { class: `spill ${cls}`, title: tip },
      ico(icn, 12), el("span", { class: "spl" }, label),
      el("button", { type: "button", class: "spx", title: `Clear: ${tip}`, "aria-label": `Clear the filter: ${label}`,
        onclick: (e) => { e.preventDefault(); e.stopPropagation(); clear(); } }, ico("x", 11)));
    const toRoot = () => {
      const u = new URL(viewerOf(""), location.href), here = new URL(location.href);
      for (const k of ["view", "q"]) if (here.searchParams.get(k)) u.searchParams.set(k, here.searchParams.get(k));
      location.href = u.href;
    };
    function paintPills() {
      const list = [];
      if (PATH && !SHARED) {
        const name = node.title || PATH.split("/").pop();
        list.push(pill("path", "folder", name, `Only what is in ${PATH}: × shows everything on the site`, toRoot));
      }
      if (inDir.length) list.push(pill("path", "folder", inDir.join(" / "), `Only the folder ${inDir.join(" / ")}`, () => pickDir([])));
      if (starOnly) list.push(pill("flag", "star", "Starred", "Only the starred artefacts", () => setStarOnly(false)));
      if (delOnly) list.push(pill("flag", "trash-2", "Deleted", "Only the deleted artefacts", () => setDelOnly(false)));
      scopePills.replaceChildren(...list);
      scopePills.hidden = !list.length;
    }
    const search = el("input", { type: "search", class: "search", placeholder: `Search artefacts (${MOD}F)`, role: "combobox",
      "aria-label": "Search everything below this folder; name:, tag:, folder:, kind:, text:, is:starred and more",
      "aria-autocomplete": "list", "aria-expanded": "false", "aria-controls": "sdrop", autocomplete: "off", spellcheck: "false" });
    search.value = q;
    // Below the box: the recent searches while it has focus, or (▾) the "search by" form, as in Gmail
    const RECENT_KEY = "sdlc-artefacts-recent-searches";
    const recentQs = () => { try { const v = JSON.parse(localStorage.getItem(RECENT_KEY) || "[]"); return Array.isArray(v) ? v : []; } catch { return []; } };
    const saveRecent = (list) => { try { localStorage.setItem(RECENT_KEY, JSON.stringify(list.slice(0, 12))); } catch { /* private mode */ } };
    const remember = (v = q) => { v = v.trim(); if (v) saveRecent([v, ...recentQs().filter((x) => x !== v)]); };
    let rememberT = 0;
    const drop = el("div", { class: "sdrop", id: "sdrop", role: "listbox", hidden: "" });
    let dropMode = null, hi = -1;
    const closeDrop = () => { drop.hidden = true; dropMode = null; hi = -1; search.setAttribute("aria-expanded", "false"); optBtn.setAttribute("aria-expanded", "false"); };
    const runQuery = (v) => { q = v.trim(); search.value = q; pos = 0; remember(); closeDrop(); show(); };
    const paintRecent = () => {
      const typed = search.value.trim().toLowerCase();
      const list = recentQs().filter((x) => x.toLowerCase() !== typed && (!typed || x.toLowerCase().includes(typed))).slice(0, 8);
      if (!list.length) { closeDrop(); return; }
      hi = Math.min(hi, list.length - 1);
      drop.replaceChildren(el("div", { class: "sd-head" }, "Recent searches"), ...list.map((x, i) =>
        el("div", { class: `sd-row${i === hi ? " on" : ""}`, role: "option", "aria-selected": String(i === hi), "data-q": x,
          onpointerdown: (e) => { if (!e.target.closest(".sd-x")) { e.preventDefault(); runQuery(x); } } },
          el("span", { class: "sd-ic", "aria-hidden": "true" }, ico("history", 14)), el("span", { class: "sd-q" }, x),
          el("button", { type: "button", class: "sd-x", title: "Remove from recent searches", "aria-label": `Remove “${x}” from recent searches`,
            onpointerdown: (e) => { e.preventDefault(); saveRecent(recentQs().filter((y) => y !== x)); paintRecent(); } }, ico("x", 13)))));
      dropMode = "recent"; drop.hidden = false; search.setAttribute("aria-expanded", "true");
    };
    // the "search by" form: each field becomes an operator in the box, and what's in the box fills the form
    const FORM = [["name", "Name"], ["words", "Has the words"], ["text", "In its content"], ["tag", "Tag"], ["folder", "Folder"],
      ["kind", "Kind"], ["desc", "Description"], ["file", "File"], ["feature", "Feature"]];
    const quoteV = (v) => /\s/.test(v) ? `"${v}"` : v;
    const paintForm = () => {
      const ts = terms(search.value), f = {}, words = [];
      let starredOnly = false, after = "", before = "";
      for (const t of ts) {
        if (t.neg || !t.op) { words.push((t.neg ? "-" : "") + (t.op ? `${t.op}:` : "") + quoteV(t.val)); continue; }
        if (t.op === "is" && t.val === "starred") starredOnly = true;
        else if (t.op === "after") after = dayOf(t.val);
        else if (t.op === "before") before = dayOf(t.val);
        else if (FORM.some(([k]) => k === t.op) && !f[t.op]) f[t.op] = t.val;
        else words.push(`${t.op}:${quoteV(t.val)}`);
      }
      f.words = words.join(" ");
      const lists = { tag: [...new Set(all.flatMap((r) => tagsOf(r.c)))].sort(), folder: [...new Set(all.map((r) => r.folder).filter(Boolean))].sort(),
        kind: [...new Set(all.map((r) => r.c.type).filter(Boolean))].sort() };
      const inputs = {};
      const row = (k, label) => {
        const id = `sf-${k}`;
        inputs[k] = el("input", { id, type: "text", value: f[k] || "", autocomplete: "off", spellcheck: "false", list: lists[k] ? `${id}-l` : null });
        return el("label", { class: "sf-row", for: id }, el("span", {}, label), inputs[k],
          lists[k] ? el("datalist", { id: `${id}-l` }, ...lists[k].map((v) => el("option", { value: v }))) : null);
      };
      const aIn = el("input", { type: "date", value: after }), bIn = el("input", { type: "date", value: before });
      const star = el("input", { type: "checkbox" }); star.checked = starredOnly;
      const build = () => {
        const parts = [];
        for (const [k] of FORM) {
          const v = inputs[k].value.trim();
          if (v) parts.push(k === "words" ? v : `${k}:${quoteV(v.replace(/^#/, ""))}`);
        }
        if (aIn.value) parts.push(`after:${aIn.value}`);
        if (bIn.value) parts.push(`before:${bIn.value}`);
        if (star.checked) parts.push("is:starred");
        return parts.join(" ");
      };
      const form = el("form", { class: "sform", onsubmit: (e) => { e.preventDefault(); runQuery(build()); },
        onkeydown: (e) => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); closeDrop(); search.focus(); } } },
        ...FORM.map(([k, label]) => row(k, label)),
        el("div", { class: "sf-row" }, el("span", {}, "Created"), el("span", { class: "sf-dates" }, "after", aIn, "before", bIn)),
        el("label", { class: "sf-row sf-check" }, el("span", {}), el("span", {}, star, " Starred only")),
        el("div", { class: "sf-foot" },
          el("span", { class: "sf-syntax muted" }, "Or type: ", ...["name:bob", "tag:x", "#x", "folder:", "kind:pdf", "text:", "desc:",
            "file:", "feature:14", "commit:", "is:starred", "is:unpublished", "after:2026-01-31", "before:", "\"two words\"", "-leave-out"]
            .flatMap((x) => [el("code", {}, x), " "])),
          el("span", { class: "sf-btns" },
            el("button", { type: "button", class: "btn", onclick: () => { form.reset(); for (const i of Object.values(inputs)) i.value = ""; aIn.value = bIn.value = ""; star.checked = false; } }, "Clear"),
            el("button", { type: "submit", class: "btn primary" }, "Search"))));
      drop.replaceChildren(el("div", { class: "sd-head" }, "Search by"), form);
      dropMode = "form"; drop.hidden = false; optBtn.setAttribute("aria-expanded", "true");
      requestAnimationFrame(() => inputs.name.focus());
    };
    const optBtn = el("button", { type: "button", class: "sopt", title: "Search by name, tag, folder, kind, content, date…",
      "aria-label": "Search options", "aria-haspopup": "dialog", "aria-expanded": "false",
      onclick: () => { if (dropMode === "form") { closeDrop(); search.focus(); } else paintForm(); } },
      ico("sliders-horizontal", 15));
    const tagBar = el("div", { class: "tagbar", "aria-label": "Tags" });
    // the side bar's sections, VS Code style: Starred, Folders, Tags, each opening and closing
    const section = (title, ...kids) => el("details", { class: "sec", open: "" },
      el("summary", {}, el("span", { class: "st" }, title), el("span", { class: "n" })), ...kids);
    const starList = el("div", { class: "slist" });
    const starSec = section("Starred", starList);
    starSec.classList.add("starsec");
    const delList = el("div", { class: "slist" });
    const delSec = section("Deleted", delList);
    delSec.classList.add("delsec");
    const hideDelBtn = el("button", { type: "button", class: "secact", onclick: (e) => {
      e.preventDefault(); e.stopPropagation(); hideDel = !hideDel;
      try { localStorage.setItem(HIDE_DEL_KEY, hideDel ? "1" : "0"); } catch { /* private mode */ }
      paintDeleted(); show();
    } });
    delSec.querySelector("summary").insertBefore(hideDelBtn, delSec.querySelector("summary .n"));
    function paintDeleted() {
      const list = all.filter((r) => r.c.deleted).sort((a, b) => String(b.c.deleted).localeCompare(String(a.c.deleted)));
      delSec.hidden = !list.length && !delOnly;
      delSec.querySelector(".n").textContent = list.length ? String(list.length) : "";
      const tip = hideDel ? "Show deleted artefacts where they were" : "Hide deleted artefacts where they were (they stay listed here)";
      hideDelBtn.title = tip; hideDelBtn.setAttribute("aria-label", tip); hideDelBtn.setAttribute("aria-pressed", String(hideDel));
      hideDelBtn.classList.toggle("on", hideDel);
      hideDelBtn.replaceChildren(ico(hideDel ? "eye-off" : "eye", 15));
      const allRow = el("div", { class: `nrow srow sall${delOnly ? " sel" : ""}`, style: "--d:0" },
        el("button", { type: "button", class: "nlabel", "aria-current": delOnly ? "true" : null, title: "Show only the deleted artefacts, in every view",
          onclick: () => setDelOnly(!delOnly) },
          el("span", { class: "sicon" }, ico("trash-2", 14)), el("span", { class: "nl" }, "All Deleted"), el("span", { class: "n" }, String(list.length))));
      delList.replaceChildren(allRow, ...list.map((r) => el("div", { class: "nrow srow deleted", style: "--d:0" },
        el("a", { class: "nlabel", href: href(r), title: `${r.folder ? `${r.folder} / ` : ""}${r.c.title || r.name}: deleted ${short(r.c.deleted)}` },
          el("span", { class: "sicon" }, icon(typeOf(r.c), 13)), el("span", { class: "nl" }, r.c.title || r.name)))));
    }
    const tagSection = section("Tags", tagBar);
    // the Tags header's clear button, shown while any tag is chosen
    const clearTags = el("button", { type: "button", class: "secact", title: "Clear the chosen tags", "aria-label": "Clear the chosen tags",
      onclick: (e) => { e.preventDefault(); e.stopPropagation(); q = words().filter((w) => !isTagWord(w)).join(" "); search.value = q; pos = 0; show(); } },
      ico("x", 13, "x"));
    tagSection.querySelector("summary").insertBefore(clearTags, tagSection.querySelector("summary .n"));
    function paintStarred() {
      const list = all.filter((r) => stars.has(r.bpath)).sort((a, b) => (a.c.title || a.name).localeCompare(b.c.title || b.name));
      starSec.querySelector(".n").textContent = list.length ? String(list.length) : "";
      const allRow = el("div", { class: `nrow srow sall${starOnly ? " sel" : ""}`, style: "--d:0" },
        el("button", { type: "button", class: "nlabel", "aria-current": starOnly ? "true" : null, title: "Show only the starred artefacts, in every view",
          onclick: () => setStarOnly(!starOnly) },
          el("span", { class: "sicon" }, ico("star", 14, "fill")), el("span", { class: "nl" }, "All Starred"), el("span", { class: "n" }, String(list.length))));
      starList.replaceChildren(...(list.length || starOnly ? [allRow] : []), ...(list.length ? list.map((r) => el("div", { class: "nrow srow", style: "--d:0" },
        el("a", { class: "nlabel", href: href(r), title: r.folder ? `${r.folder} / ${r.c.title || r.name}` : r.c.title || r.name },
          el("span", { class: "sicon" }, icon(typeOf(r.c), 13)), el("span", { class: "nl" }, r.c.title || r.name)),
        starBtn(r.bpath)))
        : [el("p", { class: "muted small hint" }, "Star an artefact (", ico("star", 11), ") to pin it here."),
          ...(elsewhere() ? [el("p", { class: "small hint" }, el("a", { href: `${viewerOf("")}?starred`, title: "Your stars across the whole site" },
            `${elsewhere()} starred elsewhere on the site`))] : [])]));
    }
    // 035: stars outside this page (a project's page shows only its own); kept site-wide, so counted from the set
    const elsewhere = () => [...stars].filter((p) => !all.some((r) => r.bpath === p)).length;
    starWatch.add(() => { paintStarred(); sbStars.replaceChildren(ico("star", 12, "fill"), ` ${all.filter((r) => stars.has(r.bpath)).length}`); if (view === "home" || starOnly) show(); });
    // the status bar
    const sbWhere = el("span", { class: "sb-where" }), sbCount = el("span", {}), sbStars = el("span", {});
    const paintSync = () => { sbStars.title = starsSynced ? "Starred: kept with your sign-in, on every device" : "Starred: kept in this browser"; };
    paintSync(); syncWatch.add(paintSync);
    const sbUpdated = el("span", {});
    const statusBar = el("footer", { class: "statusbar" },
      el("div", { class: "sb-left" }, sbWhere, sbCount, sbStars),
      el("div", { class: "sb-right" }, sbUpdated));
    // ---- The Slides view (026), laid out as Google Slides: the show's title and Slideshow above, a toolbar, the
    // numbered slides down the left, the current one large in the middle (live, or its picture), tools on the right.
    // Built once and changed in place, so the slide's live frame isn't reloaded by every edit. Without a show
    // chosen: every slide show, and a card to make one. Search and the folder don't narrow it.
    const SL_UI_KEY = "sdlc-artefacts-slides-ui";
    const slUi = (() => { try { return { film: true, rail: true, tools: true, grid: false, zoom: "fit", ...JSON.parse(localStorage.getItem(SL_UI_KEY) || "{}") }; } catch { return { film: true, rail: true, tools: true, grid: false, zoom: "fit" }; } })();
    const saveSlUi = () => { try { localStorage.setItem(SL_UI_KEY, JSON.stringify(slUi)); } catch { /* private mode */ } };
    let curShow = URLQ.get("show") || null, slideIdx = Math.max(0, Number(URLQ.get("slide") || 1) - 1), askPresent = URLQ.has("present");
    const slAddr = (id, idx) => {
      try {
        const u = new URL(location.href);
        if (id) { u.searchParams.set("view", "slides"); u.searchParams.set("show", id); } else u.searchParams.delete("show");
        if (id && idx > 0) u.searchParams.set("slide", String(idx + 1)); else u.searchParams.delete("slide");
        u.searchParams.delete("present");
        history.replaceState(history.state, "", u);
      } catch { /* file: pages */ }
    };
    openSlideShow = (id) => { curShow = id; slideIdx = 0; if (narrow()) setNav(false); show("slides"); };
    // a slide pinned to a version (027): that version's page, and its picture from the artefact's own record
    const pinMetas = new Map();
    function pinnedRec(r, v) {
      const m = pinMetas.get(r.bpath);
      if (m === undefined) {
        pinMetas.set(r.bpath, null);
        fetch(at(r.bpath, "_", "index.json"), { cache: "no-store" }).then((x) => (x.ok ? x.json() : null)).catch(() => null)
          .then((d) => { pinMetas.set(r.bpath, d || false); if (view === "slides") { slStageKey = ""; paintSlides(); } });
      }
      const ver = m && (m.versions || []).find((x) => x.commit === v);
      return { ...r, pin: v, c: ver ? { ...r.c, ...thumbFields(ver) } : r.c };
    }
    const recsOf = (s) => s.items.map((it) => { const r = slideRec(it.a, all); return r && it.v ? pinnedRec(r, it.v) : r; });
    const slTitle = (r, it) => (r ? r.c.title || r.name : it.a.split("/").pop());
    // a recipient (027) can't change the show: zoom, shape and Picture/Live are theirs alone, kept in this browser
    const localOpts = (s) => ((SHARED || SITE) && slUi.local && slUi.local[s.id]) || {};
    const aspectOf = (s) => localOpts(s).aspect || (s.opts && s.opts.aspect) || "16:9";
    const modeOf = (s) => localOpts(s).show || (s.opts && s.opts.show) || "live";
    const setOpts = (s, o) => {
      if (SHARED || SITE) { slUi.local = { ...(slUi.local || {}), [s.id]: { ...localOpts(s), ...o } }; saveSlUi(); } else setShowOpts(s.id, o);
    };
    const ASPECT_WH = { "16:9": [1280, 720], "4:3": [1280, 960] };
    // the parts, made once
    const slRoot = el("section", { class: "slides" });
    const slFill = (n, ...kids) => n.replaceChildren(...kids.flat().filter((k) => k !== null && k !== undefined && k !== false));
    let slStageKey = "", slStageBox = null, slShownId = null;
    const slCanvas = el("div", { class: "sl-canvas" });
    const slHead = el("div", { class: "sl-head" }), slTools = el("div", { class: "sl-tools" }), slCap = el("div", { class: "sl-cap" });
    const slStart = el("div", { class: "sl-startbox" });
    const slStage = el("div", { class: "sl-stage" }, slCanvas, slCap, slStart);
    const slFilmFoot = el("div", { class: "sl-filmfoot" });
    const slRail = el("div", { class: "sl-rail" });
    const fitSlide = () => {
      const s = getShow(curShow);
      if (!slStageBox || !s) return;
      const asp = aspectOf(s);
      if (asp === "page") { Object.assign(slStageBox.style, { width: "", height: "", transform: "" }); return; }
      const [W, H] = ASPECT_WH[asp];
      const cw = slCanvas.clientWidth - 48, ch = slCanvas.clientHeight - 48;
      const k = slUi.zoom === "fit" ? Math.max(0.1, Math.min(cw / W, ch / H)) : Number(slUi.zoom);
      const live = slStageBox.classList.contains("live");
      // a live page lays out at W×H and is scaled to fit; a picture is simply drawn at the fitted size
      Object.assign(slStageBox.style, live ? { width: W + "px", height: H + "px", transform: `scale(${k})` }
        : { width: W * k + "px", height: H * k + "px", transform: "" });
      slStageBox.parentNode.style.width = W * k + "px"; slStageBox.parentNode.style.height = H * k + "px";
    };
    if (typeof ResizeObserver === "function") new ResizeObserver(() => fitSlide()).observe(slCanvas);
    function paintStage(s) {
      const it = s.items[slideIdx], r = it && recsOf(s)[slideIdx], asp = aspectOf(s), mode = modeOf(s);
      const key = it ? `${it.a}@${it.v || ""}|${asp}|${mode}|${r ? (r.c.current || "") + (r.c.unpublished ? "u" : "") : r === null ? "missing" : "loading"}` : "empty";
      if (key === slStageKey) { fitSlide(); return; }
      slStageKey = key;
      let inner;
      if (!it) inner = slRO ? el("div", { class: "sl-empty muted" }, el("p", {}, "No slides here.")) : el("div", { class: "sl-empty" }, el("p", {}, "No slides yet."),
        el("button", { type: "button", onclick: () => addSlidesPicker(s) }, ico("plus", 14), " Add slides"),
        el("p", { class: "muted small" }, "Or use ", ico("presentation", 12), " on any artefact (a card, a row, Quick Look, a folder in the side bar)."));
      else if (r === undefined) inner = el("div", { class: "sl-empty muted" }, "Loading…");
      else if (r === null) inner = el("div", { class: "sl-empty muted" }, el("p", {}, `Not found: ${it.a}`), el("p", { class: "small" }, "It may have been removed from the site."),
        slRO ? null : el("button", { type: "button", onclick: () => {
          const gone = s.items.map((x, i) => (slideRec(x.a, all) === null ? i : -1)).filter((i) => i >= 0);
          removeSlides(s.id, gone); slideIdx = 0; paintSlides();
          toast(`Removed ${gone.length} missing slide${gone.length === 1 ? "" : "s"}`, "Undo", () => { undoShow(s.id); paintSlides(); });
        } }, "Remove the missing slides"));
      else if (mode === "picture" || !playable(r)) inner = el("div", { class: "sl-pic" }, picture(r.c, "sl-thumb"),
        playable(r) ? null : el("p", { class: "muted sl-gone" }, r.c.deleted ? "Deleted" : "Unpublished: skipped when presenting"));
      else inner = calmFrame(el("iframe", { class: `sl-if${r.c.type === "pdf" ? " pdf" : ""}`, src: slideUrl(r), title: slTitle(r, it) }));
      const box = el("div", { class: `sl-box${it && r && mode === "live" && playable(r) ? " live" : ""}${asp === "page" ? " page" : ""}` }, inner);
      slStageBox = box;
      slCanvas.classList.toggle("page", asp === "page");
      slCanvas.classList.toggle("zoomed", slUi.zoom !== "fit");
      slCanvas.replaceChildren(el("div", { class: "sl-shadow" }, box));
      requestAnimationFrame(fitSlide);
    }
    const slNum = (i) => el("span", { class: "fnum" }, String(i + 1));
    function slThumb(s, i, r, it) {
      const b = el("button", { type: "button", class: `fslide${i === slideIdx ? " on" : ""}${r && !playable(r) ? " gone" : ""}${r === null ? " missing" : ""}`,
        "data-i": String(i), title: slTitle(r, it) + (r === null ? " (not found)" : r && !playable(r) ? (r.c.deleted ? " (deleted)" : " (unpublished)") : ""),
        "aria-label": `Slide ${i + 1}: ${slTitle(r, it)}`, "aria-current": i === slideIdx ? "true" : null,
        onclick: () => { if (b.dragged) return; selectSlide(i); if (slUi.grid) { slUi.grid = false; saveSlUi(); paintSlides(); } },
        ondblclick: () => { if (slUi.grid) return; presentFrom(i); } },
        el("div", { class: "fthumb" }, r ? picture(r.c, "fpic") : el("div", { class: "fph muted" }, r === null ? "Not found" : "…"),
          it.v ? el("span", { class: "fpin", title: `Pinned to ${it.v.slice(0, 7)}` }, ico("pin", 11)) : null),
        slUi.grid ? el("span", { class: "fcap" }, slTitle(r, it)) : null);
      return el("div", { class: "frow" }, slNum(i), b);
    }
    // drag to reorder (the filmstrip or the grid): the mouse after a few pixels, a finger after a long press
    function filmDrag(box, horizontal) {
      let st = null;
      const line = el("div", { class: "fdrop", hidden: "" });
      const targetAt = (x, y) => {
        const rows = [...box.querySelectorAll(".frow")];
        let best = rows.length;
        for (let i = 0; i < rows.length; i++) {
          const r = rows[i].getBoundingClientRect();
          if (slUi.grid ? (y < r.bottom && (y < r.top || x < r.left + r.width / 2)) : horizontal ? x < r.left + r.width / 2 : y < r.top + r.height / 2) { best = i; break; }
        }
        return best;
      };
      const showLine = (i) => {
        const rows = [...box.querySelectorAll(".frow")], ref = rows[Math.min(i, rows.length - 1)];
        if (!ref) return;
        const r = ref.getBoundingClientRect(), b = box.getBoundingClientRect(), after = i >= rows.length;
        line.hidden = false;
        if (slUi.grid || horizontal) Object.assign(line.style, { left: (after ? r.right : r.left) - b.left + box.scrollLeft - 3 + "px", top: r.top - b.top + box.scrollTop + "px", width: "3px", height: r.height + "px" });
        else Object.assign(line.style, { left: "6px", top: (after ? r.bottom : r.top) - b.top + box.scrollTop - 2 + "px", width: "calc(100% - 12px)", height: "3px" });
      };
      box.addEventListener("pointerdown", (e) => {
        const btn = e.target.closest(".fslide"); if (!btn || e.button !== 0 || slRO) return;
        st = { from: Number(btn.dataset.i), x: e.clientX, y: e.clientY, on: false, btn, touch: e.pointerType !== "mouse", t: 0 };
        if (st.touch) st.t = setTimeout(() => { if (st) { st.on = true; btn.classList.add("dragging"); box.classList.add("dragging"); } }, 300);
      });
      addEventListener("pointermove", (e) => {
        if (!st) return;
        if (!st.on) {
          if (st.touch) { if (Math.hypot(e.clientX - st.x, e.clientY - st.y) > 8) { clearTimeout(st.t); st = null; } return; }
          if (Math.hypot(e.clientX - st.x, e.clientY - st.y) < 6) return;
          st.on = true; st.btn.classList.add("dragging"); box.classList.add("dragging");
        }
        e.preventDefault();
        st.to = targetAt(e.clientX, e.clientY); showLine(st.to);
        const b = box.getBoundingClientRect();  // scroll near the ends
        if (!horizontal && !slUi.grid) { if (e.clientY < b.top + 30) box.scrollTop -= 12; else if (e.clientY > b.bottom - 30) box.scrollTop += 12; }
      }, { passive: false });
      const end = () => {
        if (!st) return;
        clearTimeout(st.t);
        const { on, from, to, btn } = st; st = null;
        line.hidden = true; box.classList.remove("dragging");
        if (!on) return;
        btn.classList.remove("dragging");
        btn.dragged = true; setTimeout(() => { btn.dragged = false; }, 0);
        if (to == null) return;
        const dest = to > from ? to - 1 : to;
        if (dest !== from) { moveSlide(curShow, from, dest); slideIdx = dest; paintSlides(); }
      };
      addEventListener("pointerup", end); addEventListener("pointercancel", end);
      box.addEventListener("touchmove", (e) => { if (st && st.on) e.preventDefault(); }, { passive: false });
      box.addEventListener("dragstart", (e) => e.preventDefault());  // an image's own drag would take the pointer
      box.append(line);
      return box;
    }
    const slFilm = filmDrag(el("div", { class: "sl-film", role: "listbox", "aria-label": "Slides" }), false);
    const slGrid = filmDrag(el("div", { class: "sl-grid", role: "listbox", "aria-label": "Slides" }), false);
    const slFilmBox = el("div", { class: "sl-filmbox" }, slFilm, slFilmFoot);
    const slGridBox = el("div", { class: "sl-stage grid" }, slGrid);
    const slMain = el("div", { class: "sl-main" }, slFilmBox, slStage, slGridBox, slRail);
    function selectSlide(i) {
      const s = getShow(curShow); if (!s) return;
      slideIdx = Math.max(0, Math.min(s.items.length - 1, i));
      slAddr(curShow, slideIdx);
      paintSlides();
      const on = (slUi.grid ? slGrid : slFilm).querySelector(".fslide.on");
      if (on) on.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
    const presentFrom = (i) => {
      const s = getShow(curShow); if (!s) return;
      presentSlides(recsOf(s), i, s.title, (j) => { slideIdx = j; paintSlides(); });
    };
    const slRO = !!SHARED || !!SITE;  // read-only: a slide show shared with them (027)
    document.body.classList.toggle("slides-ro", slRO);
    const tbtn = (iconName, label, onclick, opts = {}) => el("button", { type: "button", class: `tbtn${opts.on ? " on" : ""}${opts.cls ? " " + opts.cls : ""}`, title: label + (opts.keys ? `  ${opts.keys}` : ""),
      "aria-label": label, "aria-pressed": opts.on != null ? String(!!opts.on) : null, disabled: opts.disabled || null, onclick },
      ico(iconName, 16), opts.text ? el("span", { class: "tl" }, opts.text) : null);
    const railBtn = (iconName, label, onclick, opts = {}) => el(opts.href ? "a" : "button", { type: opts.href ? null : "button", class: "rbtn", title: label, href: opts.href || null,
      target: opts.blank ? "_blank" : null, rel: opts.blank ? "noopener" : null, disabled: opts.disabled || null, onclick: opts.href ? null : onclick },
      ico(iconName, 18), el("span", {}, opts.short || label));
    function slideshowBtn(s) {
      const main = el("button", { type: "button", class: "sl-play", title: `Present from this slide  ${MOD}↵`, onclick: () => presentFrom(slideIdx) },
        ico("play", 15), el("span", {}, "Slideshow"));
      const more = el("button", { type: "button", class: "sl-play-more smenu-open", title: "More ways to present", "aria-label": "More ways to present",
        onclick: (e) => popMenu(e.currentTarget,
          menuItem("From the beginning", () => { closeMenu(); presentFrom(0); }, { icon: "play", hint: `${MOD}⇧↵` }),
          menuItem("From this slide", () => { closeMenu(); presentFrom(slideIdx); }, { icon: "play", hint: `${MOD}↵` }),
          menuItem("In a new window", () => {
            closeMenu();
            const u = new URL(location.href); u.searchParams.set("view", "slides"); u.searchParams.set("show", s.id); u.searchParams.set("slide", String(slideIdx + 1)); u.searchParams.set("present", "");
            window.open(u.href, "_blank", "noopener");
          }, { icon: "app-window" })) }, ico("chevron-down", 15));
      return el("div", { class: "sl-playbox" }, main, more);
    }
    function slideGallery() {
      const shows = slideShows();
      const newCard = slRO ? null : el("button", { type: "button", class: "card sl-card sl-new", onclick: () => { const s = newShow(""); openSlideShow(s.id); requestAnimationFrame(() => { const t = slRoot.querySelector(".sl-title"); if (t) { t.focus(); t.select(); } }); } },
        el("div", { class: "thumb sl-newpic" }, ico("plus", 36)), el("div", { class: "meta" }, el("strong", {}, "New slide show")));
      const need = shows.flatMap((s) => s.items.slice(0, 1).map((it) => it.a));
      loadSlides(need, all, () => { if (view === "slides" && !getShow(curShow)) paintSlides(); });
      return [el("div", { class: "sl-gallery" },
        el("div", { class: "sl-ghead" }, el("h2", {}, "Slide shows"),
          el("span", { class: "muted" }, slRO ? "Shared with you" : collSynced ? "Kept on the site, for every device you sign in on" : "Kept in this browser")),
        el("div", { class: "cards" }, ...[newCard, ...shows.map((s) => {
          const it = s.items[0], r = it && slideRec(it.a, all);
          return el("div", { class: "card sl-card", role: "link", tabindex: "0", onclick: (e) => { if (!e.target.closest("button")) openSlideShow(s.id); },
            onkeydown: (e) => { if (e.key === "Enter") openSlideShow(s.id); } },
            el("div", { class: "pic" }, r ? picture(r.c) : el("div", { class: "thumb" }, el("div", { class: "icon" }, ico("presentation", 40))),
              slRO ? null : el("button", { type: "button", class: "sl-del", title: "Delete this slide show", "aria-label": `Delete ${s.title}`, onclick: () => {
                const was = deleteShow(s.id); paintSlides(); deletedToast(was, () => { restoreShow(was); paintSlides(); });
              } }, ico("trash-2", 14))),
            el("div", { class: "meta" }, el("strong", {}, s.title),
              el("div", { class: "line muted" }, `${s.items.length} slide${s.items.length === 1 ? "" : "s"}` + (slRO ? "" : ` · changed ${ago(new Date(s.updated).toISOString()) || when(new Date(s.updated).toISOString())}`))));
        })].filter(Boolean)))];
    }
    function paintSlides() {
      if (view !== "slides") return;
      const s = getShow(curShow);
      document.body.classList.toggle("sl-editing", !!s);
      if (!s && SHARED && curShow) {  // the show the link names: still loading, or not (or no longer) shared with them
        slShownId = null; slStageKey = ""; slCanvas.replaceChildren();
        slRoot.replaceChildren(el("div", { class: "sl-gallery" }, el("p", { class: "sl-wait muted" },
          shareSeen ? "This slide show isn't shared with you, or is no longer shared." : "Loading the slide show…")));
        paintSlideShows(); return;
      }
      if (!s) { if (slShownId || curShow) slAddr(null); slShownId = null; slStageKey = ""; slCanvas.replaceChildren(); slRoot.replaceChildren(...slideGallery()); paintSlideShows(); return; }
      if (slRoot.firstChild !== slHead) { slRoot.replaceChildren(slHead, slTools, slMain); slStageKey = ""; }
      const fresh = slShownId !== s.id;
      slShownId = s.id;
      slideIdx = Math.max(0, Math.min(slideIdx, s.items.length - 1));
      slAddr(s.id, slideIdx);
      const recs = recsOf(s);
      loadSlides(s.items.map((it) => it.a), all, () => { if (view === "slides" && curShow === s.id) { slStageKey = ""; paintSlides(); } });
      const asp = aspectOf(s), mode = modeOf(s), it = s.items[slideIdx], r = recs[slideIdx];
      // the head
      const title = slRO ? el("h2", { class: "sl-title ro" }, s.title) : el("input", { type: "text", class: "sl-title", value: s.title, "aria-label": "The slide show's name", maxlength: "200",
        onkeydown: (e) => { if (e.key === "Enter") e.target.blur(); if (e.key === "Escape") { e.target.value = s.title; e.target.blur(); } },
        onchange: (e) => { renameShow(s.id, e.target.value); paintSlideShows(); } });
      slFill(slHead, 
        el("button", { type: "button", class: "tbtn", title: "Every slide show", "aria-label": "Every slide show", onclick: () => { curShow = null; slAddr(null); paintSlides(); } }, ico("chevron-left", 18)),
        el("div", { class: "sl-name" }, title,
          el("div", { class: "muted small" }, `${s.items.length} slide${s.items.length === 1 ? "" : "s"} · `,
            slRO ? el("span", {}, SITE ? "view only" : "shared with you · view only")
              : el("span", { title: collSynced ? "Kept on the site: on every device you sign in on" : "Kept in this browser only" }, collSynced ? "saved to the site" : "saved in this browser"))),
        el("span", { class: "grow" }),
        slRO ? null : tbtn("trash-2", "Delete this slide show", () => {
          const was = deleteShow(s.id); curShow = null; slAddr(null); paintSlides();
          deletedToast(was, () => { restoreShow(was); openSlideShow(was.id); });
        }),
        slideshowBtn(s),
        // 027: share it, once it is kept on the site (the Worker shares what it can see)
        !slRO && collSynced ? el("button", { type: "button", class: "sl-share", title: "Share this slide show: a link, or with named people",
          onclick: async () => {
            try { await flushColls(); } catch (e) { toast(`Couldn't save it to the site first: ${e.message}`); return; }
            const p = showPreset(getShow(s.id) || s); sharesPanel().open(p, [p]);
          } }, ico("share-2", 15), el("span", {}, "Share")) : null);
      // the toolbar
      const seg = (label, opts, cur, set) => el("div", { class: "tseg", role: "group", "aria-label": label },
        ...opts.map(([k, t, tip]) => el("button", { type: "button", class: `tsb${k === cur ? " on" : ""}`, "aria-pressed": String(k === cur), title: tip || t, onclick: () => set(k) }, t)));
      slTools.classList.toggle("folded", !slUi.tools);
      slFill(slTools, 
        ...(slRO ? [] : [tbtn("plus", "Add slides", () => addSlidesPicker(s), { text: "Add" }),
          el("span", { class: "tsep" }),
          tbtn("undo-2", "Undo", () => { undoShow(s.id); paintSlides(); }, { keys: `${MOD}Z`, disabled: !canUndo(s.id) }),
          tbtn("redo-2", "Redo", () => { undoShow(s.id, true); paintSlides(); }, { keys: `${MOD}⇧Z`, disabled: !canUndo(s.id, true) }),
          el("span", { class: "tsep" })]),
        seg("Zoom", [["fit", "Fit"], ["0.5", "50%"], ["1", "100%"]], slUi.zoom, (k) => { slUi.zoom = k; saveSlUi(); slStageKey = ""; paintSlides(); }),
        el("span", { class: "tsep" }),
        seg("Shape", [["16:9", "16:9", "Widescreen, as a projector"], ["4:3", "4:3"], ["page", "Page", "Fill the space"]], asp, (k) => { setOpts(s, { aspect: k }); paintSlides(); }),
        el("span", { class: "tsep" }),
        seg("Show", [["live", "Live", "The page itself"], ["picture", "Picture", "Its thumbnail: quick to flick through"]], mode, (k) => { setOpts(s, { show: k }); paintSlides(); }),
        el("span", { class: "grow" }),
        tbtn(slUi.tools ? "chevron-up" : "chevron-down", slUi.tools ? "Hide the toolbar" : "Show the toolbar", () => { slUi.tools = !slUi.tools; saveSlUi(); paintSlides(); }, { cls: "tfold" }));
      // the filmstrip (or the grid)
      const thumbs = s.items.map((x, i) => slThumb(s, i, recs[i], x));
      const line = (slUi.grid ? slGrid : slFilm).querySelector(".fdrop");
      (slUi.grid ? slGrid : slFilm).replaceChildren(...thumbs, line);
      slFilmBox.classList.toggle("folded", !slUi.film);
      slFilmBox.classList.toggle("is-grid", slUi.grid);
      slFill(slFilmFoot, 
          tbtn("layout-grid", slUi.grid ? "Back to the slide" : "Every slide, as a grid", () => { slUi.grid = !slUi.grid; saveSlUi(); paintSlides(); }, { on: slUi.grid }),
          tbtn(slUi.film ? "panel-left-close" : "panel-left-open", slUi.film ? "Hide the slides" : "Show the slides", () => { slUi.film = !slUi.film; saveSlUi(); paintSlides(); }));
      // the caption under the slide
      slCap.replaceChildren(...(it ? [
        el("span", { class: "fnum" }, String(slideIdx + 1)),
        r ? [r.folder ? el("span", { class: "muted" }, `${r.folder} / `) : null, el("strong", {}, slTitle(r, it)), " ", suffix(r.c),
          el("span", { class: "muted" }, r.c.deleted ? " · deleted" : r.c.unpublished ? " · unpublished"
            : it.v ? ` · pinned ${it.v.slice(0, 7)}` + (!slRO && r.c.current && r.c.current !== it.v ? ` · newer: ${r.c.current.slice(0, 7)} (${when(r.c.updated)})` : "")
            : r.c.current ? ` · ${r.c.current.slice(0, 7)} · ${when(r.c.updated)}` : "")]
          : el("span", { class: "muted" }, it.a)].flat(2).filter(Boolean) : []));
      slStart.replaceChildren(...(askPresent && s.items.length ? [el("button", { type: "button", class: "sl-start", onclick: () => { askPresent = false; slStart.replaceChildren(); presentFrom(slideIdx); } },
        ico("play", 18), " Start slide show")] : []));
      // the rail
      const inAll = r && all.some((x) => x.bpath === r.bpath);
      slRail.classList.toggle("folded", !slUi.rail);
      slFill(slRail, 
        slRO ? null : railBtn("plus", "Add slides", () => addSlidesPicker(s), { short: "Add" }),
        railBtn("arrow-up-right", "Its own page", null, { href: r ? viewerOf(r.bpath) : null, short: "Its page", disabled: !r }),
        railBtn("external-link", "Open the page in a new tab", null, { href: r && playable(r) ? slideUrl(r) : null, blank: true, short: "Open", disabled: !r || !playable(r) }),
        railBtn("eye", "Quick Look", () => openLook(r.bpath), { short: "Look", disabled: !inAll }),
        r && !slRO ? el("div", { class: "rstar" }, starBtn(r.bpath), el("span", {}, "Star")) : null,
        // 027: pin a slide to the version it is at now (a recipient then sees that one), or follow new ones again
        slRO || !it ? null : railBtn(it.v ? "pin-off" : "pin", it.v ? `Unpin: follow new versions (pinned to ${it.v.slice(0, 7)})` : "Pin this version: later publishes won't change this slide",
          () => {
            const was = it.v, v = was ? null : r && r.c.current;
            if (!was && !v) return;
            pinSlide(s.id, slideIdx, v); paintSlides();
            toast(was ? "Unpinned: it follows new versions" : `Pinned to ${v.slice(0, 7)}`, "Undo", () => { undoShow(s.id); paintSlides(); });
          }, { short: it.v ? "Unpin" : "Pin", disabled: !it.v && !(r && r.c.current) }),
        slRO ? null : railBtn("trash-2", "Remove this slide (Delete)", () => removeAt(slideIdx), { short: "Remove", disabled: !it }),
        el("span", { class: "grow" }),
        el("button", { type: "button", class: "rfold", title: slUi.rail ? "Hide the tools" : "Show the tools", "aria-label": slUi.rail ? "Hide the tools" : "Show the tools",
          onclick: () => { slUi.rail = !slUi.rail; saveSlUi(); paintSlides(); } }, ico(slUi.rail ? "panel-right-close" : "panel-right-open", 16)));
      // the canvas holds the live frame: it is hidden for the grid, never moved, so it doesn't reload
      slMain.classList.toggle("is-grid", slUi.grid);
      slStage.hidden = slUi.grid; slGridBox.hidden = !slUi.grid;
      paintStage(s);
      if (fresh) requestAnimationFrame(() => { const on = slFilm.querySelector(".fslide.on"); if (on) on.scrollIntoView({ block: "nearest" }); });
      paintSlideShows();
    }
    function removeAt(i) {
      const s = getShow(curShow); if (!s || !s.items[i]) return;
      const r = slideRec(s.items[i].a, all), name = slTitle(r, s.items[i]);
      removeSlides(s.id, [i]);
      if (slideIdx >= getShow(s.id).items.length) slideIdx = Math.max(0, slideIdx - 1);
      paintSlides();
      toast(`Removed “${name}”`, "Undo", () => { undoShow(s.id); paintSlides(); });
    }
    // Add slides: everything on this page, searched as the search box is (#tag, folder:, kind:…), ticked to add
    function addSlidesPicker(s) {
      const chosen = new Set();
      const input = el("input", { type: "search", class: "search", placeholder: "Search: words, #tag, folder:, kind:…", "aria-label": "Find artefacts to add" });
      const grid = el("div", { class: "cards pick-cards" });
      const addBtn = el("button", { type: "button", class: "primary", disabled: "" }, "Add");
      const paint = () => {
        const ts = terms(input.value);
        const found = all.filter((r) => !r.c.deleted && ts.every((t) => matches(r, t)));
        grid.replaceChildren(...walk(tree(found)).slice(0, 400).map((r) => {
          const inShow = s.items.some((it) => it.a === r.bpath);
          const box = el("input", { type: "checkbox", tabindex: "-1", "aria-hidden": "true" });
          box.checked = chosen.has(r.bpath) || inShow; box.disabled = inShow;
          return el("button", { type: "button", class: `card pick${chosen.has(r.bpath) ? " on" : ""}${inShow ? " has" : ""}${goneCls(r.c)}`, title: inShow ? "Already in this slide show" : r.folder ? `${r.folder} / ${r.c.title || r.name}` : r.c.title || r.name,
            onclick: () => { if (inShow) return; if (chosen.has(r.bpath)) chosen.delete(r.bpath); else chosen.add(r.bpath); paint(); } },
            el("div", { class: "pic" }, picture(r.c), box),
            el("div", { class: "meta" }, el("strong", {}, r.c.title || r.name), el("div", { class: "line muted" }, r.folder || "")));
        }));
        addBtn.disabled = !chosen.size;
        addBtn.textContent = chosen.size ? `Add ${chosen.size}` : "Add";
      };
      input.addEventListener("input", paint);
      let wrap;
      const close = () => { wrap.remove(); document.body.classList.remove("modal-open"); };
      addBtn.addEventListener("click", () => {
        const order = walk(tree(all)).map((r) => r.bpath).filter((p) => chosen.has(p));
        const at = s.items.length ? slideIdx + 1 : 0;
        addToShow(s.id, order, at);
        slideIdx = at; close(); paintSlides();
        toast(`Added ${order.length} slide${order.length === 1 ? "" : "s"}`, "Undo", () => { undoShow(s.id); paintSlides(); });
      });
      wrap = el("div", { class: "popup-wrap", role: "presentation", onclick: (e) => { if (e.target === e.currentTarget) close(); },
        onkeydown: (e) => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); } } },
        el("div", { class: "popup sl-picker", role: "dialog", "aria-modal": "true", "aria-label": `Add slides to ${s.title}` },
          el("div", { class: "modal-bar" }, el("div", { class: "modal-title" }, el("strong", {}, "Add slides"), el("span", { class: "muted" }, ` to “${s.title}”, after slide ${s.items.length ? slideIdx + 1 : 0}`)),
            el("div", { class: "navs" }, addBtn, el("button", { type: "button", class: "nav close", title: "Close (Esc)", "aria-label": "Close", onclick: close }, "×"))),
          el("div", { class: "sl-pickbar" }, input),
          el("div", { class: "sheet-body" }, grid)));
      document.body.append(wrap); document.body.classList.add("modal-open");
      paint(); input.focus();
    }
    // the view's keys (none while presenting, in a dialog, or typing)
    document.addEventListener("keydown", (e) => {
      if (view !== "slides" || layers.length || menuEl || document.body.classList.contains("presenting") || document.body.classList.contains("modal-open")) return;
      const s = getShow(curShow); if (!s) return;
      const a = document.activeElement;
      if (a && /INPUT|TEXTAREA|SELECT/.test(a.tagName)) return;
      const cmd = e.metaKey || e.ctrlKey, n = s.items.length;
      const k = e.key;
      if (cmd && k === "Enter") { e.preventDefault(); presentFrom(e.shiftKey ? 0 : slideIdx); return; }
      if (slRO && ((cmd && /^(z|Z|ArrowUp|ArrowDown)$/.test(k)) || (!cmd && (k === "Delete" || k === "Backspace")))) { e.preventDefault(); return; }  // a recipient changes nothing
      if (cmd && (k === "z" || k === "Z")) { e.preventDefault(); undoShow(s.id, e.shiftKey); paintSlides(); return; }
      if (cmd && (k === "ArrowUp" || k === "ArrowDown")) {
        e.preventDefault();
        const to = e.shiftKey ? (k === "ArrowUp" ? 0 : n - 1) : slideIdx + (k === "ArrowUp" ? -1 : 1);
        if (to >= 0 && to < n && to !== slideIdx) { moveSlide(s.id, slideIdx, to); slideIdx = to; selectSlide(to); }
        return;
      }
      if (cmd || e.altKey) return;
      if (k === "ArrowDown" || k === "ArrowRight" || k === "PageDown") { e.preventDefault(); selectSlide(slideIdx + 1); }
      else if (k === "ArrowUp" || k === "ArrowLeft" || k === "PageUp") { e.preventDefault(); selectSlide(slideIdx - 1); }
      else if (k === "Home") { e.preventDefault(); selectSlide(0); }
      else if (k === "End") { e.preventDefault(); selectSlide(n - 1); }
      else if ((k === "Delete" || k === "Backspace") && n) { e.preventDefault(); removeAt(slideIdx); }
    });
    collWatch.add(() => { if (SHARED) buttons.slides.hidden = !slideShows().length && !URLQ.get("show"); paintSlideShows(); if (view === "slides" && !(document.activeElement && document.activeElement.classList.contains("sl-title"))) paintSlides(); paintSlSync(); });
    // the side bar's Slide shows section
    const slList = el("div", { class: "slist" });
    const slSec = section("Slide shows", slList);
    slSec.classList.add("slsec");
    slSec.querySelector("summary").insertBefore(el("button", { type: "button", class: "secact", title: "New slide show", "aria-label": "New slide show",
      onclick: (e) => { e.preventDefault(); e.stopPropagation(); const s = newShow(""); openSlideShow(s.id); requestAnimationFrame(() => { const t = slRoot.querySelector(".sl-title"); if (t) { t.focus(); t.select(); } }); } },
      ico("plus", 15)), slSec.querySelector("summary .n"));
    function paintSlideShows() {
      const shows = slideShows();
      slSec.hidden = (!!SHARED || !!SITE) && !shows.length;
      slSec.querySelector(".secact").hidden = slRO;
      slSec.querySelector(".n").textContent = shows.length ? String(shows.length) : "";
      slList.replaceChildren(...(shows.length ? shows.map((s) => el("div", { class: `nrow srow${view === "slides" && curShow === s.id ? " sel" : ""}`, style: "--d:0" },
        el("button", { type: "button", class: "nlabel", title: s.title, "aria-current": view === "slides" && curShow === s.id ? "true" : null, onclick: () => openSlideShow(s.id) },
          el("span", { class: "sicon" }, ico("presentation", 13)), el("span", { class: "nl" }, s.title), el("span", { class: "n" }, String(s.items.length)))))
        : [el("p", { class: "muted small hint" }, "Collect artefacts into a slide show with ", ico("presentation", 11), ", then present them.")]));
    }
    const sbSlides = el("span", { class: "sb-slides" });
    const paintSlSync = () => {
      const n = slideShows().length;
      sbSlides.hidden = !!SHARED || !!SITE || !n;
      sbSlides.replaceChildren(ico("presentation", 12), ` ${n}`);
      sbSlides.title = `${n} slide show${n === 1 ? "" : "s"}: ${collSynced ? "kept on the site, on every device you sign in on" : "kept in this browser"}`;
    };
    statusBar.querySelector(".sb-left").append(sbSlides);
    paintSlSync();

    // The sidebar: search, the folder tree (choosing a folder shows only what's in it, in every view; in the
    // address as ?in=), and the tags. Folders open and close with their chevron, remembered; the way to the
    // chosen folder is always open. Hidden with ☰ (remembered); on a narrow screen it slides over the page.
    const NAV_KEY = "sdlc-artefacts-nav";
    const navState = (() => { try { return { closed: false, open: null, ...JSON.parse(localStorage.getItem(NAV_KEY) || "{}") }; } catch { return { closed: false, open: null }; } })();
    const opened = new Set(Array.isArray(navState.open) ? navState.open : []);
    const saveNav = () => { try { localStorage.setItem(NAV_KEY, JSON.stringify({ closed: navState.closed, open: [...opened] })); } catch { /* private mode */ } };
    const narrow = () => matchMedia("(max-width: 900px)").matches;
    const setNav = (show) => {
      if (narrow()) document.body.classList.toggle("nav-open", show);
      else { navState.closed = !show; saveNav(); document.body.classList.toggle("nav-closed", !show); }
      paintAct();
      if (view === "timeline") dispatchEvent(new Event("resize"));  // the timeline refits its width
    };
    document.body.classList.toggle("nav-closed", !!navState.closed);
    const navOpen = () => narrow() ? document.body.classList.contains("nav-open") : !document.body.classList.contains("nav-closed");
    const NS = "http://www.w3.org/2000/svg";
    const navTree = el("nav", { class: "ntree", "aria-label": "Folders" });
    // Artefacts in the tree too, as files with their type's icon (VS Code's explorer): a toggle in the Folders
    // header, remembered. Each folder lists its sub-folders first, then its artefacts.
    const FILES_KEY = "sdlc-artefacts-tree-files";
    let treeFiles = (() => { try { return localStorage.getItem(FILES_KEY) === "1"; } catch { return false; } })();
    // Clicking an artefact in the tree selects it in the view that's open (the carousel moves to it; the others
    // highlight it and scroll it into sight), choosing its folder first if the view doesn't hold it. On hover the
    // row offers its own page (↗) and a copy of its link.
    let picked = null;
    const pickFile = (r, labels) => {
      picked = r.bpath;
      if (!flat.some((x) => x.bpath === r.bpath)) setIn(labels);
      const i = flat.findIndex((x) => x.bpath === r.bpath);
      if (i >= 0) pos = i;
      if (narrow()) setNav(false);
      show();
    };
    const markPicked = () => {
      let first = null;
      for (const n of contentEl.querySelectorAll("[data-p]")) {
        const on = n.dataset.p === picked;
        n.classList.toggle("picked", on);
        if (on && !first) first = n;
      }
      if (first) requestAnimationFrame(() => first.scrollIntoView({ block: "nearest", inline: "nearest" }));
    };
    const fileRow = (r, depth, labels) => el("div", { class: `nrow frow${goneCls(r.c)}${picked === r.bpath ? " sel" : ""}`, style: `--d:${depth}` },
      el("span", { class: "chev none" }),
      el("button", { type: "button", class: "nlabel", title: r.folder ? `${r.folder} / ${r.c.title || r.name}` : r.c.title || r.name,
        "aria-current": picked === r.bpath ? "true" : null, onclick: () => pickFile(r, labels) },
        fileIcon(r.c), el("span", { class: "nl" }, r.c.title || r.name)),
      el("span", { class: "nacts" },
        el("a", { class: "nact", href: href(r), title: "Open its own page", "aria-label": `Open ${r.c.title || r.name}'s own page` }, ico("arrow-up-right", 14)),
        copyButton(() => new URL(href(r), location.href).href, "Copy its link"),
        slideBtn([r.bpath], `“${r.c.title || r.name}”`, "nact"),
        amOwner && !r.c.unpublished && !r.c.deleted ? el("button", { type: "button", class: "nact", title: "Share it…", "aria-label": `Share ${r.c.title || r.name}`,
          onclick: () => sharesPanel().open(artPreset(r), sharePresets()) }, ico("share-2", 14)) : null));
    const filesBtn = el("button", { type: "button", class: "secact", onclick: (e) => {
      e.preventDefault(); e.stopPropagation();
      treeFiles = !treeFiles;
      try { localStorage.setItem(FILES_KEY, treeFiles ? "1" : "0"); } catch { /* private mode */ }
      paintFilesBtn(); paintNav();
    } }, ico("file-text", 16));
    const paintFilesBtn = () => {
      filesBtn.classList.toggle("on", treeFiles);
      filesBtn.setAttribute("aria-pressed", String(treeFiles));
      filesBtn.title = filesBtn.ariaLabel = treeFiles ? "Hide the artefacts in the tree" : "Show the artefacts in the tree";
    };
    const pickDir = (labels) => { pos = 0; picked = null; if (delOnly) { delOnly = false; setParam("deleted", false); } if (starOnly) { starOnly = false; try { const u = new URL(location.href); u.searchParams.delete("starred"); history.replaceState(history.state, "", u); } catch { /* file: pages */ } } setIn(labels); if (narrow()) setNav(false); contentEl.scrollTo({ top: 0 }); };
    // Which folders are open is kept explicitly (remembered): the top level at first, then whatever the chevrons,
    // the folder names and the expand / collapse buttons leave. Choosing a folder opens the way to it.
    const SEP = "\u0001";
    const explicit = () => {
      if (navState.open === null) { navState.open = []; dirsOf(t).forEach((x) => opened.add(x.label)); }
    };
    const openPath = (labels) => { for (let i = 1; i < labels.length; i++) opened.add(labels.slice(0, i).join(SEP)); };
    const keysBelow = (d, labels) => [labels.join(SEP), ...dirsOf(d).flatMap((k) => keysBelow(k, [...labels, k.label]))];
    const setOpen = (fn) => { explicit(); fn(); navState.open = [...opened]; saveNav(); paintNav(); };
    let pathShown = false;  // the folder chosen in the address (?in=) is shown open on the first paint
    function paintNav() {
      const selKey = scopeOk.join(SEP);
      if (!pathShown && scopeOk.length && navState.open !== null) { openPath(scopeOk); }
      pathShown = true;
      const row = (d, labels, depth) => {
        const key = labels.join(SEP), kids = dirsOf(d), files = treeFiles ? sorted(d.items) : [];
        const has = kids.length || files.length;
        const onPath = selKey.startsWith(key + SEP);
        const isOpen = has && (navState.open === null ? depth < 1 || onPath : opened.has(key));
        const toggle = () => setOpen(() => { if (isOpen) opened.delete(key); else opened.add(key); });
        const chev = has
          ? el("button", { type: "button", class: `chev${isOpen ? " open" : ""}`, "aria-label": isOpen ? "Close" : "Open", "aria-expanded": String(!!isOpen), onclick: toggle }, ico("chevron-right", 14))
          : el("span", { class: "chev none" });
        // a folder's name chooses it and opens it; clicking the chosen folder's name again closes it
        const choose = () => {
          explicit();
          if (has) { if (isOpen && selKey === key) opened.delete(key); else opened.add(key); }
          openPath(labels); navState.open = [...opened]; saveNav();
          pickDir(labels);
        };
        const shareAct = amOwner ? el("button", { type: "button", class: "nact", title: "Share this folder…", "aria-label": `Share ${d.label}`,
          onclick: () => sharesPanel().open(scopeFor(allIn(d), d.label), sharePresets()) }, ico("share-2", 14)) : null;
        const slideAct = slideBtn(() => walk(d).filter((x) => !x.c.deleted).map((x) => x.bpath), `the folder “${d.label}”`, "nact");
        const acts = has ? el("span", { class: "nacts" }, shareAct, slideAct,
          el("button", { type: "button", class: "nact", title: "Expand everything in this folder", "aria-label": `Expand everything in ${d.label}`,
            onclick: () => setOpen(() => keysBelow(d, labels).forEach((k) => opened.add(k))) },
            ico("square-plus", 16)),
          el("button", { type: "button", class: "nact", title: "Collapse everything in this folder", "aria-label": `Collapse everything in ${d.label}`,
            onclick: () => setOpen(() => keysBelow(d, labels).forEach((k) => opened.delete(k))) },
            ico("square-minus", 16))) : null;
        return [el("div", { class: `nrow${selKey === key ? " sel" : ""}`, style: `--d:${depth}` },
          chev,
          el("button", { type: "button", class: "nlabel", title: d.label, "aria-current": selKey === key ? "true" : null, "aria-expanded": has ? String(!!isOpen) : null, onclick: choose },
            icon(TYPES.folder, 15), el("span", { class: "nl" }, d.label), el("span", { class: "n" }, String(count(d)))),
          acts,
          d.href ? el("a", { href: d.href, class: "fopen", title: "Open this folder's own page", "aria-label": `Open ${d.label}'s own page` }, ico("arrow-up-right", 14)) : null),
          isOpen ? kids.flatMap((k) => row(k, [...labels, k.label], depth + 1)) : null,
          isOpen ? files.map((r) => fileRow(r, depth + 1, labels)) : null];
      };
      navTree.replaceChildren(
        el("div", { class: `nrow root${scopeOk.length || starOnly || delOnly ? "" : " sel"}`, style: "--d:0" },
          el("span", { class: "chev none" }),
          el("button", { type: "button", class: "nlabel", "aria-current": scopeOk.length || starOnly || delOnly ? null : "true", onclick: () => pickDir([]) },
            el("span", { class: "nl" }, PATH ? `Everything in ${node.title || PATH.split("/").pop()}` : "Everything"), el("span", { class: "n" }, String(count(t)))),
          el("span", { class: "nacts" },
            el("button", { type: "button", class: "nact", title: "Expand every folder", "aria-label": "Expand every folder",
              onclick: () => setOpen(() => dirsOf(t).forEach((d) => keysBelow(d, [d.label]).forEach((k) => opened.add(k)))) },
              ico("square-plus", 16)),
            el("button", { type: "button", class: "nact", title: "Collapse every folder", "aria-label": "Collapse every folder",
              onclick: () => setOpen(() => opened.clear()) },
              ico("square-minus", 16)))),
        ...dirsOf(t).flatMap((d) => row(d, [d.label], 0)).flat(Infinity).filter(Boolean),
        ...(treeFiles ? sorted(t.items).map((r) => fileRow(r, 0, [])) : []));
      const sel = navTree.querySelector(".nrow.sel");
      if (sel && navOpen()) requestAnimationFrame(() => sel.scrollIntoView({ block: "nearest" }));
    }
    // the header: this page's place in the site (its own pages up the address), then the folder chosen below it
    const where = el("nav", { class: "where", "aria-label": "Where" });
    const titleEl = el("h1", { class: "sr-only" });
    function paintWhere() {
      const parts = node.path ? node.path.split("/") : [];
      // the pages up the address, then the folder chosen here; this page's own name clears the choice
      const names = [APP_NAME, ...parts], bits = [];
      names.forEach((p, i) => {
        if (i) bits.push(el("span", { class: "sep" }, "/"));
        const mine = i === names.length - 1;
        bits.push(mine && (scopeOk.length || starOnly || delOnly) ? el("button", { type: "button", class: "wlink", title: "Show everything here", onclick: () => pickDir([]) }, p)
          : mine ? el("strong", {}, p) : el("a", { href: viewerOf(parts.slice(0, i).join("/")) }, p));
      });
      if (starOnly) bits.push(el("span", { class: "sep" }, "/"), el("strong", {}, ico("star", 12, "fill"), " All Starred"));
      if (delOnly) bits.push(el("span", { class: "sep" }, "/"), el("strong", {}, ico("trash-2", 12), " All Deleted"));
      if (scopeOk.length) {
        scopeOk.forEach((label, i) => bits.push(el("span", { class: "sep" }, "/"), i === scopeOk.length - 1
          ? el("strong", {}, label) : el("button", { type: "button", class: "wlink", onclick: () => pickDir(scopeOk.slice(0, i + 1)) }, label)));
      }
      where.replaceChildren(...bits);
      const title = delOnly ? "All Deleted" : starOnly ? "All Starred" : scopeOk.length ? scopeOk[scopeOk.length - 1] : node.title || APP_NAME;
      titleEl.textContent = title;
      sbWhere.textContent = [...parts, ...scopeOk, ...(starOnly ? ["All Starred"] : []), ...(delOnly ? ["All Deleted"] : [])].join(" / ") || APP_NAME;
      document.title = docTitle(title);
    }
    // ☰ in the tab bar shows and hides the side bar (no activity bar: Home is a tab, search is "/")
    function paintAct() { navButton.classList.toggle("on", navOpen()); navButton.setAttribute("aria-pressed", String(navOpen())); }
    const folderSec = section("Folders", navTree);
    folderSec.querySelector("summary").insertBefore(filesBtn, folderSec.querySelector("summary .n"));
    paintFilesBtn();
    const navButton = el("button", { type: "button", class: "navbtn", title: "Folders and tags", "aria-label": "Folders and tags",
      onclick: () => setNav(!navOpen()) }, ico("panel-left", 17));
    navButton.title = `Show or hide the side bar (${MOD}\\)`;
    navButton.append(kbd(`${MOD}\\`));
    const tabsBar = el("div", { class: "tabsbar" }, tabs);
    const contentEl = el("main", { class: "content" },
      el("div", { class: "crumbbar" }, where, titleEl, sizeBox),
      body);
    // 033: opening an artefact's own page from a view remembers that view's artefacts, in the order shown, so the
    // page's ‹ › step through them. Read from what's on screen, so it is whatever the view shows (its sort, search,
    // folder and tags); kept for this tab only.
    contentEl.addEventListener("click", (e) => {
      const a = e.target.closest && e.target.closest("a[href]");
      if (!a) return;
      const pathOf = (href) => { try { return new URL(href, location.href).pathname; } catch { return ""; } };
      const pages = new Map(all.map((r) => [pathOf(viewerOf(r.bpath)), r]));
      if (!pages.has(pathOf(a.href))) return;
      const seen = new Set(), items = [];
      for (const x of contentEl.querySelectorAll("a[href]")) {
        const p = pathOf(x.href);
        if (!pages.has(p) || seen.has(p)) continue;
        seen.add(p); const r = pages.get(p); items.push({ href: p, title: r.c.title || r.name, type: r.c.type, t: thumbFields(r.c) });  // 038: t for the strip
      }
      saveTrail({ from: location.href, label: (TABS[view] || [view])[0], items });
    }, true);
    search.addEventListener("input", () => {
      q = search.value.trim(); pos = 0; show(); hi = -1; paintRecent();
      clearTimeout(rememberT); rememberT = setTimeout(() => remember(), 2500);  // a search left standing is remembered
    });
    search.addEventListener("focus", () => { if (dropMode !== "form") paintRecent(); });
    search.addEventListener("blur", () => { remember(); setTimeout(() => { if (dropMode === "recent" && document.activeElement !== search) closeDrop(); }, 0); });
    search.addEventListener("keydown", (e) => {
      const rowsEl = dropMode === "recent" ? [...drop.querySelectorAll(".sd-row")] : [];
      if ((e.key === "ArrowDown" || e.key === "ArrowUp") && rowsEl.length) {
        e.preventDefault();
        const n = rowsEl.length;  // past either end: back to what was typed (-1)
        hi = e.key === "ArrowDown" ? (hi + 1 >= n ? -1 : hi + 1) : (hi - 1 < -1 ? n - 1 : hi - 1);
        rowsEl.forEach((n, i) => { n.classList.toggle("on", i === hi); n.setAttribute("aria-selected", String(i === hi)); });
        return;
      }
      if (e.key === "Enter") { e.preventDefault(); runQuery(hi >= 0 && rowsEl[hi] ? rowsEl[hi].dataset.q : search.value); return; }
      if (e.key === "Escape") {
        if (!drop.hidden) { closeDrop(); return; }
        search.value = ""; q = ""; show();
      }
    });
    document.addEventListener("pointerdown", (e) => { if (!drop.hidden && !e.target.closest(".searchbox")) closeDrop(); });
    // keys: ⌘1–⌘5 (Ctrl elsewhere) the views, ⌘F (or "/") the search, ⌘\ the side bar
    document.addEventListener("keydown", (e) => {
      const cmd = (e.metaKey || e.ctrlKey) && !e.altKey && !e.shiftKey;
      if (cmd && /^[1-9]$/.test(e.key) && VIEWS[+e.key - 1]) { e.preventDefault(); show(VIEWS[+e.key - 1]); return; }
      if (cmd && e.key.toLowerCase() === "f") { e.preventDefault(); search.focus(); search.select(); return; }
      if (cmd && e.key === "\\") { e.preventDefault(); setNav(!navOpen()); return; }
      if (e.key === "/" && !cmd && document.activeElement !== search && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) {
        e.preventDefault(); search.focus();
      }
      if (e.key === "Escape" && document.body.classList.contains("nav-open")) setNav(false);
      // Space, as in Finder: Quick Look on the focused item, else the one picked in the tree; else it scrolls
      if (e.key === " " && !cmd && !e.defaultPrevented && !layers.length && ["home", "grid", "list"].includes(view)) {
        const a = document.activeElement;
        if (a && /INPUT|TEXTAREA|SELECT|BUTTON/.test(a.tagName)) return;
        const item = (a && contentEl.contains(a) && a.closest("[data-ql]"))
          || (picked && [...contentEl.querySelectorAll("[data-ql]")].find((n) => n.dataset.p === picked));
        if (item) { e.preventDefault(); openLook(item.dataset.p, item); }
      }
    });
    // Hover to enlarge: a small thumbnail (under QL_SMALL wide) shows a larger copy beside it after 300 ms; the
    // same image, no live frame. Moving to a neighbour soon after shows the next at once, as tooltips do.
    const thumbPop = el("div", { class: "thumbpop", "aria-hidden": "true" });
    let popT = 0, popFor = null, popGone = 0;
    function hidePop() {
      clearTimeout(popT);
      if (popFor) { popFor = null; thumbPop.classList.remove("on"); popGone = Date.now(); }
    }
    const showPop = (th, r) => {
      const img = th.querySelector("img");
      if (!img || !th.isConnected) return;
      popFor = th;
      const big = el("img", { src: img.currentSrc || img.src, alt: "" });
      if (img._thumb) {  // the large size, swapped in once loaded (the one already on screen shows meanwhile)
        const s = themed(img._thumb), want = s.l && at(s.l);
        if (want && want !== big.src) { const pre = new Image(); pre.onload = () => { if (big.isConnected) big.src = want; }; pre.src = want; }
      }
      thumbPop.replaceChildren(big,
        el("div", { class: "tp-t" }, r.c.title || r.name),
        el("div", { class: "tp-s" }, [typeOf(r.c).label, when(bornOf(r.c))].filter(Boolean).join(" · ")));
      if (!thumbPop.isConnected) document.body.append(thumbPop);
      thumbPop.classList.add("on");
      const b = th.getBoundingClientRect(), w = thumbPop.offsetWidth, h = thumbPop.offsetHeight, m = 8;
      let x = b.right + m;
      if (x + w > innerWidth - m) x = b.left - m - w;
      x = Math.max(m, Math.min(x, innerWidth - m - w));
      const y = Math.max(m, Math.min(b.top + b.height / 2 - h / 2, innerHeight - m - h));
      thumbPop.style.left = `${x}px`; thumbPop.style.top = `${y}px`;
    };
    contentEl.addEventListener("pointerover", (e) => {
      if (e.pointerType !== "mouse") return;
      const th = e.target.closest && e.target.closest(".thumb");
      if (!th || th === popFor) return;
      hidePop();
      const item = th.closest("[data-p]");
      if (!item || !th.querySelector("img") || th.closest(".cluster, .pick.on, .hero") || th.getBoundingClientRect().width >= QL_SMALL) return;
      const r = all.find((x) => x.bpath === item.dataset.p.split("@")[0]);
      if (!r) return;
      if (Date.now() - popGone < 300) showPop(th, r);
      else popT = setTimeout(() => showPop(th, r), 300);
    });
    contentEl.addEventListener("pointerout", (e) => {
      const th = e.target.closest && e.target.closest(".thumb");
      if (th && !th.contains(e.relatedTarget)) hidePop();
    });
    for (const ev of ["pointerdown", "keydown", "wheel"]) document.addEventListener(ev, hidePop, true);
    document.addEventListener("scroll", hidePop, true);
    if (all.length) { show(); syncLayers(); }
    // ---- Notifications (020): while the tab is visible, the feeds are read every minute. Events made since the tab
    // opened arrive as cards in the top right (one style: wide and short, the thumbnail on the left); a publish goes
    // after 8 s (the strip counts down), a removal stays; pointing at the cards pauses them and shows Dismiss all.
    // The bell counts events not yet seen (since the Feed was last open, in this browser) and hides or shows the cards.
    const TAB_START = new Date(Date.now() - 1000).toISOString().replace(/\.\d+Z$/, "Z");
    const bellBadge = el("span", { class: "bbadge", hidden: "" });
    const bellBtn = el("button", { type: "button", class: "bellbtn", title: "Notifications", "aria-label": "Notifications" }, ico("bell", 16), bellBadge);
    const nCount = el("span", {});
    const nHead = el("div", { class: "nhead" }, nCount, el("button", { type: "button", class: "flink", onclick: () => dismissAll() }, "Dismiss all"));
    const nStack = el("div", { class: "ncards", role: "region", "aria-label": "Notifications", "aria-live": "polite" }, nHead);
    let nPaused = false, nHidden = false;
    function paintBell() {
      const n = feedEvents.filter((e) => e.at > feedSeen).length;
      bellBadge.hidden = !n; bellBadge.textContent = n > 99 ? "99+" : String(n);
      bellBtn.title = n ? `${n} new in the Feed` : "Notifications";
      if (buttons.feed) buttons.feed.classList.toggle("has-new", n > 0 && view !== "feed");
      const k = nStack.querySelectorAll(".ncard").length;
      nCount.textContent = `${k} notification${k === 1 ? "" : "s"}`;
      nStack.hidden = nHidden || !k;
    }
    const dismissAll = () => { nStack.querySelectorAll(".ncard").forEach((n) => n.remove()); paintBell(); };
    bellBtn.addEventListener("click", () => {
      if (!nStack.querySelector(".ncard")) { show("feed"); return; }  // nothing showing: the bell opens the Feed
      nHidden = !nHidden; bellBtn.classList.toggle("on", nHidden); paintBell();
    });
    nStack.addEventListener("pointerenter", () => { nPaused = true; nStack.classList.add("solid"); });
    nStack.addEventListener("pointerleave", () => { nPaused = false; nStack.classList.remove("solid"); });
    const showInFeed = (e) => {
      feedFilter = "all"; show("feed");
      requestAnimationFrame(() => { const n = contentEl.querySelector(`[data-ev="${CSS.escape(evKey(e))}"]`); if (n) { n.scrollIntoView({ block: "center" }); n.classList.add("flash"); } });
    };
    function notify(e) {
      banner(e);
      const r = feedRec(e), [cls, icon, label] = actOf(e), life = cls === "gone" ? 0 : 8000;
      const strip = life ? el("span", { class: "nlife" }) : null;
      const card = el("div", { class: `ncard ${cls}` },
        picture({ ...thumbFields(e), type: r ? r.c.type : e.kind, source: e.location }, `nthumb${cls === "gone" ? " dim" : ""}`),
        el("div", { class: "ninfo" },
          el("div", { class: "na" }, ico(icon, 12), ` ${label}${e.version ? ` · v${e.version}` : ""}`),
          el("div", { class: `nt${cls === "gone" ? " struck" : ""}` }, e.title || e.id),
          el("div", { class: "nm" }, e.subject || (e.action === "moved" ? `to ${e.to}` : feedPath(e, r))),
          el("div", { class: "nw" }, feedPath(e, r).split(" / ").slice(-2).join(" / "), " · ", ...feedWho(e)),
          el("div", { class: "nbtns" },
            r && !r.c.unpublished ? el("a", { class: "nbtn p", href: liveUrl(r), target: "_blank", rel: "noopener" }, "Open") : null,
            el("button", { type: "button", class: "nbtn", onclick: () => { card.remove(); paintBell(); showInFeed(e); } }, "Show in Feed"))),
        el("button", { type: "button", class: "nx", title: "Dismiss", "aria-label": "Dismiss", onclick: () => { card.remove(); paintBell(); } }, ico("x", 12)),
        strip);
      nHead.after(card);
      if (life) {
        let left = life;
        const tick = setInterval(() => {
          if (!card.isConnected) { clearInterval(tick); return; }
          if (nPaused) return;
          left -= 100; strip.style.transform = `scaleX(${Math.max(0, left / life)})`;
          if (left <= 0) { clearInterval(tick); card.remove(); paintBell(); }
        }, 100);
      }
      paintBell();
    }
    // ---- Settings (023): notification banners, and Auto-refresh. Behind ⚙ beside the bell; kept in this browser.
    const BANNERS_KEY = "sdlc-artefacts-banners", AUTO_KEY = "sdlc-artefacts-autorefresh";
    const pref = (k, d) => { try { const v = localStorage.getItem(k); return v === null ? d : v === "1"; } catch { return d; } };
    const savePref = (k, v) => { try { localStorage.setItem(k, v ? "1" : "0"); } catch { /* private mode */ } };
    let bannersOn = pref(BANNERS_KEY, false), autoOn = pref(AUTO_KEY, true);
    // iPhone and iPad: a Safari tab can't ask for notifications at all, and a Home Screen app only shows them from a
    // service worker, for a push (Web Push, 024): the page's own banners never reach them, so the switch is off there
    const IOS = /iPhone|iPad|iPod/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
    const STANDALONE = navigator.standalone === true || matchMedia("(display-mode: standalone)").matches;
    const canBanner = () => !IOS && typeof Notification !== "undefined";
    // Web Push (024): banners from the site's service worker, also with the viewer closed and on the iPhone's Home
    // Screen app. Only the owner adds devices (the Worker's /_push); where there's no Worker (make dev), or for a
    // share's visitor, the switch is 023's page banners instead. Never both on one device.
    const PUSH_ID = "sdlc-artefacts-push-id", PUSH_SEEN = "sdlc-artefacts-push-seen";
    const pushCapable = () => "serviceWorker" in navigator && "PushManager" in window && typeof Notification !== "undefined"
      && !SHARED && !SITE && location.protocol !== "file:" && (!IOS || STANDALONE);
    let push = null, swReg = null;  // push: {key, devices, last_sent} from the Worker; false: not here
    const lsGet = (k) => { try { return localStorage.getItem(k) || ""; } catch { return ""; } };
    const lsSet = (k, v) => { try { if (v) localStorage.setItem(k, v); else localStorage.removeItem(k); } catch { /* private mode */ } };
    const pushOn = () => !!(push && lsGet(PUSH_ID) && push.devices.some((d) => d.id === lsGet(PUSH_ID)));
    async function pushApi(method, p = "", body) {
      const r = await fetch(at("_push") + p, { method, cache: "no-store", credentials: "same-origin",
        headers: method === "GET" ? { accept: "application/json" } : { "content-type": "application/json", "x-sdlc-owner": "1", accept: "application/json" },
        body: method === "GET" ? undefined : JSON.stringify(body || {}) });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw Object.assign(new Error(d.error || `${r.status}`), { status: r.status });
      return d;
    }
    const keyBytes = (k) => Uint8Array.from(atob(k.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
    const deviceLabel = () => {
      const ua = navigator.userAgent;
      const b = /Edg\//.test(ua) ? "Edge" : /Firefox\//.test(ua) ? "Firefox" : /Chrome\//.test(ua) ? "Chrome" : /Safari\//.test(ua) ? "Safari" : "Browser";
      const os = /iPad/.test(ua) || (IOS && !/iPhone/.test(ua)) ? "iPad" : /iPhone/.test(ua) ? "iPhone" : /Android/.test(ua) ? "Android"
        : /Macintosh/.test(ua) ? "Mac" : /Windows/.test(ua) ? "Windows" : "Linux";
      return IOS && STANDALONE ? `Home Screen app · ${os}` : `${b} · ${os}`;
    };
    async function sendSub(sub, extra = {}) {
      const d = await pushApi("POST", "", { subscription: sub.toJSON(), label: deviceLabel(), ...extra });
      const was = lsGet(PUSH_ID);
      lsSet(PUSH_ID, d.id); lsSet(PUSH_SEEN, String(Date.now()));
      if (was && was !== d.id) await pushApi("DELETE", `?id=${encodeURIComponent(was)}`, {}).catch(() => null);  // a new address
      push = await pushApi("GET");
    }
    const pushReady = (async () => {
      if (!pushCapable()) { push = false; return; }
      try { push = await pushApi("GET"); } catch { push = false; return; }
      if (!push.on) { push = false; return; }  // the site's banners aren't set up (`setup push`)
      try { swReg = await navigator.serviceWorker.register(at("_viewer/sw.js"), { scope: new URL(ROOT, location.href).pathname }); }
      catch { push = false; return; }
      navigator.serviceWorker.addEventListener("message", (m) => { if (m.data && m.data.type === "sdlc-push") pollFeed(); });
      // once a day: tell the Worker this device is still here (and its address, if the browser changed it)
      if (lsGet(PUSH_ID) && Date.now() - Number(lsGet(PUSH_SEEN) || 0) > 86400e3) {
        const sub = await swReg.pushManager.getSubscription().catch(() => null);
        if (sub && Notification.permission === "granted") await sendSub(sub).catch(() => null);
        else if (!sub) lsSet(PUSH_ID, "");
      }
    })();
    const bannersLive = () => bannersOn && canBanner() && Notification.permission === "granted" && !pushOn();
    // A system notification (a macOS banner) for an event, when the viewer isn't in front: behind other windows,
    // or in a background tab. In front, the card is enough. Clicking it brings the viewer forward on that event.
    function banner(e) {
      if (!bannersLive() || (!document.hidden && document.hasFocus())) return;
      const r = feedRec(e), [, , label] = actOf(e);
      try {
        const n = new Notification(`${label}: ${e.title || e.id}`, {
          body: [e.version ? `v${e.version}` : "", e.subject || feedPath(e, r), e.author ? `by ${e.author}` : ""].filter(Boolean).join(" · "),
          icon: new URL(thumbUrl(e) || `${ROOT}_viewer/icon-192.png`, location.href).href,
          tag: evKey(e) });
        n.onclick = () => { window.focus(); n.close(); showInFeed(e); };
      } catch { /* a browser that only notifies from a service worker */ }
    }
    // Auto-refresh: new artefacts and events appear without a reload (the indexes read again, the view drawn again
    // where you were); a new viewer version reloads the page when you're idle. Off, a note in the status bar
    // offers it instead.
    let lastInput = Date.now(), pending = { data: false, viewer: false }, viewerSig = null;
    for (const t of ["pointerdown", "keydown", "wheel", "touchstart"]) addEventListener(t, () => { lastInput = Date.now(); }, { passive: true, capture: true });
    const idle = () => document.hidden || (Date.now() - lastInput > 60000 && !document.body.classList.contains("modal-open")
      && !(document.activeElement && /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)));
    const sbNote = el("button", { type: "button", class: "sb-note", hidden: "", onclick: () => applyUpdates(true) });
    statusBar.querySelector(".sb-right").prepend(sbNote, viewerChip());
    const paintNote = () => {
      const any = pending.viewer || pending.data;
      sbNote.hidden = !any || (autoOn && !pending.viewer);
      sbNote.replaceChildren(ico("rotate-ccw", 12), pending.viewer ? " A new version of the viewer: reload" : " New changes: refresh");
    };
    async function refreshData() {
      const res = await fetch(app.dataset.index || "index.json", { cache: "no-store" }).catch(() => null);
      const fresh = res && res.ok ? await res.json().catch(() => null) : null;
      if (!fresh || fresh.kind === "artefact") return;
      const rowsNow = await collect(fresh);
      Object.assign(node, fresh);
      all.splice(0, all.length, ...rowsNow);
      texts.clear();
      const y = contentEl.scrollTop;
      show();
      contentEl.scrollTop = y;
    }
    async function applyUpdates(asked = false) {
      if (pending.viewer && (asked || (autoOn && idle()))) { location.reload(); return; }
      if (pending.data && (asked || autoOn)) { pending.data = false; await refreshData(); }
      paintNote();
    }
    async function checkViewer() {
      const r = await fetch(`${ROOT}_viewer/app.js`, { method: "HEAD", cache: "no-store" }).catch(() => null);
      if (!r || !r.ok) return;
      const sig = r.headers.get("etag") || r.headers.get("last-modified") || r.headers.get("content-length");
      if (viewerSig === null) viewerSig = sig; else if (sig && sig !== viewerSig) pending.viewer = true;
    }
    async function pollFeed() {
      if (document.hidden && !bannersLive() && !autoOn) return;
      const fresh = await loadFeed();
      for (const e of fresh.filter((x) => x.at >= TAB_START).reverse()) notify(e);
      if (fresh.length) pending.data = true;
      await checkViewer();
      await applyUpdates();
      if (fresh.length && view === "feed") show(); else paintBell();
    }
    loadFeed().then(() => {
      paintBell(); if (view === "feed") show();
      const ev = URLQ.get("ev");  // from a banner (024): that event, in the Feed
      if (ev && view === "feed") requestAnimationFrame(() => {
        const n = contentEl.querySelector(`[data-ev="${CSS.escape(ev)}"]`);
        if (n) { n.scrollIntoView({ block: "center" }); n.classList.add("flash"); }
      });
    });
    checkViewer();
    setInterval(pollFeed, 60000);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) pollFeed(); });

    // Shares (025): the owner's panel, from the title bar; folders and artefacts in the side bar offer a share too
    const sharePresets = () => {
      const ps = [];
      if (scope !== t && allIn(scope).length) ps.push(scopeFor(allIn(scope), scopeOk.join(" / ")));
      if (all.length) ps.push(scopeFor(all, node.title || node.path));
      return ps.filter((p, i) => ps.findIndex((q) => q.label === p.label) === i);
    };
    const shareBtn = el("button", { type: "button", class: "shbtnbar", title: "Shares", "aria-label": "Shares", hidden: "",
      onclick: () => sharesPanel().open(null, sharePresets()) }, ico("share-2", 16));
    isOwner().then((ok) => { amOwner = ok; shareBtn.hidden = !ok; document.body.classList.toggle("is-owner", ok); if (ok) paintNav(); });
    const setBtn = el("button", { type: "button", class: "setbtn", title: "Settings", "aria-label": "Settings", "aria-haspopup": "dialog",
      "aria-expanded": "false" }, ico("settings", 16));
    const setPop = el("div", { class: "setpop", role: "dialog", "aria-label": "Settings", hidden: "" });
    const toggle = (label, hint, on, change, disabled = false) => {
      const box = el("input", { type: "checkbox", role: "switch" });
      box.checked = on; box.disabled = disabled;
      box.addEventListener("change", () => change(box));
      return el("label", { class: "setrow" }, box, el("span", {}, el("strong", {}, label), el("span", { class: "muted" }, hint)));
    };
    const pushText = () => Notification.permission === "denied"
      ? "Blocked: allow notifications for this site in the browser's settings, then turn this on."
      : pushOn() ? "On: banners for new changes on this device, also with the viewer closed (within about a minute)."
      : "Banners for new changes on this device, also with the viewer closed. Turning it on asks your permission, once.";
    const permText = () => IOS && !STANDALONE
      ? "On iPhone and iPad, banners come to the Home Screen app: Share → Add to Home Screen, open it from there and sign in once, then turn this on there."
      : IOS ? "Banners here need the site's Web Push turned on, and you signed in to this app as the site's owner. Until then, new changes show as cards while it's open."
      : !canBanner() ? "This browser can't show system notifications."
      : Notification.permission === "denied" ? "Blocked: allow notifications for this site in the browser's settings, then turn this on."
      : Notification.permission === "granted" ? (bannersOn ? "On: new changes show as banners when the viewer isn't in front." : "Allowed; off here.")
      : "Turning it on asks your permission, once.";
    async function pushSwitch(box) {
      try {
        if (box.checked) {
          // the first thing in the click: iOS asks only from a tap
          const reg = swReg || await navigator.serviceWorker.ready;
          const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyBytes(push.key) });
          await sendSub(sub);
        } else {
          const id = lsGet(PUSH_ID);
          const sub = swReg && await swReg.pushManager.getSubscription();
          if (sub) await sub.unsubscribe().catch(() => null);
          if (id) await pushApi("DELETE", `?id=${encodeURIComponent(id)}`, {}).catch(() => null);
          lsSet(PUSH_ID, ""); push = await pushApi("GET").catch(() => push);
        }
      } catch (err) { pushErr = err.message || String(err); }
      paintSettings();
    }
    let pushErr = "";
    function pushRows() {
      const me = lsGet(PUSH_ID), mine = push.devices.find((d) => d.id === me);
      const rows = push.devices.map((d) => el("div", { class: "setdev" + (d.id === me ? " me" : "") },
        ico(/iPhone|iPad|Home Screen/.test(d.label) ? "smartphone" : "monitor", 14),
        el("span", { class: "setdevname" }, d.label, d.id === me ? el("span", { class: "muted" }, " (this device)") : null,
          d.only === "publishes" ? el("span", { class: "muted" }, " · publishes only") : null),
        el("button", { type: "button", class: "setx", title: `Stop banners on ${d.label}`, "aria-label": `Remove ${d.label}`, onclick: async () => {
          await pushApi("DELETE", `?id=${encodeURIComponent(d.id)}`, {}).catch(() => null);
          if (d.id === me) { const sub = swReg && await swReg.pushManager.getSubscription(); if (sub) await sub.unsubscribe().catch(() => null); lsSet(PUSH_ID, ""); }
          push = await pushApi("GET").catch(() => push); paintSettings();
        } }, ico("x", 12))));
      return [
        mine ? toggle("Only publishes", "Banners here for new versions only, not moves, tags or deletions.", mine.only === "publishes", async () => {
          const sub = await swReg.pushManager.getSubscription();
          if (sub) await sendSub(sub, { only: mine.only === "publishes" ? "all" : "publishes" }).catch((e) => { pushErr = e.message; });
          paintSettings();
        }) : null,
        mine ? el("div", { class: "setrow2" }, el("button", { type: "button", class: "setbtn2", onclick: async (ev) => {
          const b = ev.currentTarget; b.disabled = true; b.textContent = "Sending…";
          try { await pushApi("POST", "/test", { id: me }); b.textContent = "Sent: it should show in a few seconds"; }
          catch (e) { b.textContent = `Not sent (${e.message})`; }
          setTimeout(() => { b.disabled = false; b.textContent = "Send a test"; }, 6000);
        } }, "Send a test")) : null,
        push.devices.length ? el("div", { class: "setsec" }, "Devices with banners") : null,
        ...rows,
        pushErr ? el("div", { class: "seterr" }, pushErr) : null,
      ].filter(Boolean);
    }
    function paintSettings() {
      if (push) {
        setPop.replaceChildren(el("div", { class: "sethead" }, "Settings"),
          el("div", { class: "setsec" }, "Notifications"),
          toggle("Notification banners", pushText(), pushOn(), pushSwitch, Notification.permission === "denied"),
          ...pushRows(),
          el("div", { class: "setsec" }, "Updates"),
          toggle("Auto-refresh", "New artefacts and changes appear without a reload; a new version of the viewer reloads the page when you're idle. Checks every minute.", autoOn, (box) => {
            autoOn = box.checked; savePref(AUTO_KEY, autoOn); applyUpdates(); paintSettings();
          }));
        pushErr = "";
        return;
      }
      setPop.replaceChildren(el("div", { class: "sethead" }, "Settings"),
        el("div", { class: "setsec" }, "Notifications"),
        toggle("Notification banners", permText(), bannersOn && canBanner(), async (box) => {
          if (box.checked && canBanner() && Notification.permission === "default") {
            try { await Notification.requestPermission(); } catch { /* an old Safari: callback form only */ }
          }
          bannersOn = box.checked && canBanner() && Notification.permission === "granted";
          savePref(BANNERS_KEY, bannersOn);
          paintSettings();
        }, !canBanner()),
        el("div", { class: "setsec" }, "Updates"),
        toggle("Auto-refresh", "New artefacts and changes appear without a reload; a new version of the viewer reloads the page when you're idle. Checks every minute.", autoOn, (box) => {
          autoOn = box.checked; savePref(AUTO_KEY, autoOn); applyUpdates(); paintSettings();
        }));
    }
    const closeSettings = () => { setPop.hidden = true; setBtn.setAttribute("aria-expanded", "false"); setBtn.classList.remove("on"); };
    setBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      if (!setPop.hidden) { closeSettings(); return; }
      paintSettings(); setPop.hidden = false; setBtn.setAttribute("aria-expanded", "true"); setBtn.classList.add("on");
      if (push === null) pushReady.then(() => { if (!setPop.hidden) paintSettings(); });
      else if (push) pushApi("GET").then((p) => { if (p.on) { push = p; if (!setPop.hidden) paintSettings(); } }).catch(() => null);  // devices added elsewhere
    });
    document.addEventListener("pointerdown", (e) => { if (!setPop.hidden && !setPop.contains(e.target) && e.target !== setBtn && !setBtn.contains(e.target)) closeSettings(); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !setPop.hidden) closeSettings(); });
    if (all.length) document.body.append(nStack);

    if (!all.length) {
      return el("main", {}, crumbs(node.path), el("h1", {}, node.title || APP_NAME), el("p", {}, "Nothing published here yet."));
    }
    document.body.classList.add("index");
    // the theme button lives in the status bar here
    requestAnimationFrame(() => statusBar.querySelector(".sb-right").append(themeBtn));
    // the side bar's width: drag its right edge (remembered; a double-click goes back to 280px)
    const SIDE_KEY = "sdlc-artefacts-side-w", SIDE_DEF = 280, sideClamp = (w) => Math.round(Math.min(Math.max(w, 180), Math.min(640, innerWidth - 320)));
    let sideW = (() => { try { return +localStorage.getItem(SIDE_KEY) || SIDE_DEF; } catch { return SIDE_DEF; } })();
    const setSideW = (w, save) => {
      sideW = sideClamp(w); shellEl.style.setProperty("--side-w", `${sideW}px`);
      if (save) try { localStorage.setItem(SIDE_KEY, String(sideW)); } catch { /* private mode */ }
    };
    const sash = el("div", { class: "sash", role: "separator", "aria-orientation": "vertical", "aria-label": "Side bar width", tabindex: "0",
      title: "Drag to resize the side bar; double-click to reset" });
    sash.addEventListener("pointerdown", (e) => {
      e.preventDefault(); sash.setPointerCapture(e.pointerId); document.body.classList.add("resizing");
      const move = (ev) => setSideW(ev.clientX, false);
      const up = () => { sash.removeEventListener("pointermove", move); sash.removeEventListener("pointerup", up); document.body.classList.remove("resizing"); setSideW(sideW, true); };
      sash.addEventListener("pointermove", move); sash.addEventListener("pointerup", up);
    });
    sash.addEventListener("dblclick", () => setSideW(SIDE_DEF, true));
    sash.addEventListener("keydown", (e) => {
      if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); setSideW(sideW + (e.key === "ArrowRight" ? 16 : -16), true); }
    });
    const shellEl = el("div", { class: "shell" },
      // the title bar, across the top: ☰ (the side bar) and the name on the left, the search in the middle, the
      // views (Home, Cards, List, …) on the right
      el("header", { class: "titlebar" },
        el("div", { class: "tb-left" }, navButton, el("a", { href: viewerOf(""), class: "brand" }, APP_NAME)),
        el("div", { class: "searchbox" }, el("span", { class: "s-ic", "aria-hidden": "true" }, ico("search", 15)), scopePills, search, optBtn, kbd(`${MOD}F`), drop),
        tabsBar, shareBtn, setBtn, bellBtn, setPop),
      el("aside", { class: "sidenav" }, starSec, slSec, folderSec, tagSection, delSec),
      el("div", { class: "scrim", onclick: () => setNav(false) }),
      contentEl,
      sash,
      statusBar);
    setSideW(sideW, false);
    // centre the search on the content area: reserve, right of it, as much as the tabs take from the content's left
    // and when the tabs' names would leave it narrower than ~460px, the tabs show their icons only
    let fullTabsW = 0;
    const leadSync = () => {
      const compact = shellEl.classList.contains("tabs-compact");
      if (!compact) fullTabsW = tabsBar.getBoundingClientRect().width;
      const c = contentEl.getBoundingClientRect(), lead0 = tabsBar.getBoundingClientRect().left - c.left;
      const want = innerWidth > 900 && c.width - 2 * (lead0 + fullTabsW) - 24 < 460;
      if (want !== compact) { shellEl.classList.toggle("tabs-compact", want); return; }  // the observer comes back
      const lead = Math.max(0, tabsBar.getBoundingClientRect().right - c.left);
      shellEl.style.setProperty("--tb-lead", `${Math.round(lead)}px`);
    };
    if (window.ResizeObserver) { const ro = new ResizeObserver(leadSync); ro.observe(tabsBar); ro.observe(contentEl); }
    return shellEl;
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
  // ---- Shares (025). The owner's panel: a drawer on the right listing every share (what, until when, how often
  // opened), each with its link, a new link, more time, hide and show, its access log, revoke and delete; and a
  // form to make one, from a folder, an artefact or this page. It talks to the Worker's /_owner/* (the owner only),
  // which keeps the same records as `artefacts.py share` / `shares`. Where there's no such Worker (a static preview)
  // or the visitor isn't the owner, none of it shows. Under a share link, the recipient's side instead: a banner
  // saying what's shared and until when, no stars or Deleted area, the way up stopping at the share, and "this share
  // has ended" the moment it's revoked.
  const SHARED = /\/_share\/(s_[A-Za-z0-9_-]+)\//.exec(location.pathname) || /^\/_for\//.exec(location.pathname);
  const FOR = !!SHARED && SHARED[0] === "/_for/";  // a people share: signed in by email, no link token
  const OWNER_API = (p) => at("_owner", p);
  // 027: what the share's _info says is handed to the slide shows (set below), and a check while presenting
  let shareInfoHook = null, shareCheck = () => null;
  let ownerP = null, ownerMe = null;
  const isOwner = () => ownerP || (ownerP = (SHARED || SITE || location.protocol === "file:") ? Promise.resolve(false)
    : fetch(OWNER_API("me"), { cache: "no-store", credentials: "same-origin", headers: { accept: "application/json" } })
      .then((r) => r.ok && (r.headers.get("content-type") || "").includes("json") ? r.json() : null)
      .then((d) => (ownerMe = d && d.owner ? d : false)).catch(() => false));
  async function api(method, p, body) {
    const r = await fetch(OWNER_API(p), { method, cache: "no-store", credentials: "same-origin",
      headers: method === "GET" ? { accept: "application/json" } : { "content-type": "application/json", "x-sdlc-owner": "1", accept: "application/json" },
      body: method === "GET" ? undefined : JSON.stringify(body || {}) });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw Object.assign(new Error(d.error || `${r.status}`), { status: r.status });
    return d;
  }
  const until = (iso) => {
    if (!iso) return "no end";
    const s = (Date.parse(iso) - Date.now()) / 1000;
    if (s <= 0) return `ended ${ago(iso)}`;
    const d = Math.floor(s / 86400), h = Math.floor(s / 3600);
    return d >= 2 ? `${d} days left` : h >= 1 ? `${h} hour${h === 1 ? "" : "s"} left` : "less than an hour left";
  };
  const chip = (st) => el("span", { class: `shchip ${st}` }, st);
  const TTLS = [["12h", "12 hours"], ["1d", "a day"], ["7d", "a week"], ["30d", "30 days"], ["90d", "90 days"]];
  const ttlSel = (v = "7d", never = false) => {
    const s = el("select", { class: "shsel" }, [...TTLS, ...(never ? [["never", "until I revoke it"]] : [])].map(([k, t]) => el("option", { value: k }, t)));
    s.value = v; return s;
  };
  const emailsIn = (text) => [...new Set(String(text).split(/[\s,;]+/).map((x) => x.trim().toLowerCase()).filter((x) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(x)))];

  let panel = null;
  function sharesPanel() {
    if (panel) return panel;
    const body = el("div", { class: "shbody" });
    const titleEl = el("strong", {}, "Shares");
    const backBtn = el("button", { type: "button", class: "shic", title: "All shares", "aria-label": "All shares", hidden: "" }, ico("chevron-left", 16));
    const newBtn = el("button", { type: "button", class: "shbtn shgo" }, ico("plus", 14), " New share");
    const closeBtn = el("button", { type: "button", class: "shic", title: "Close (Esc)", "aria-label": "Close" }, ico("x", 16));
    const root = el("aside", { class: "shpanel", role: "dialog", "aria-label": "Shares", hidden: "" },
      el("div", { class: "shhead" }, backBtn, titleEl, el("span", { class: "grow" }), newBtn, closeBtn), body);
    const fill = (...k) => body.replaceChildren(...k.filter((x) => x !== null && x !== undefined && x !== false));
    const note = (t, bad) => el("p", { class: `shnote${bad ? " bad" : ""}` }, t);
    const busy = () => fill(note("Loading…"));
    const fail = (e) => fill(note(e.status === 409 ? "The shares changed meanwhile: showing them again." : `Couldn't: ${e.message}`, true));
    let presets = [];
    const close = () => { root.hidden = true; document.body.classList.remove("sh-open"); };
    closeBtn.onclick = close;
    backBtn.onclick = () => list();
    newBtn.onclick = () => form(presets[0]);
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !root.hidden && !document.body.classList.contains("modal-open")) close(); });

    async function list() {
      titleEl.textContent = "Shares"; backBtn.hidden = true; newBtn.hidden = false; busy();
      let d;
      try { d = await api("GET", "shares"); } catch (e) { fail(e); return; }
      if (!d.shares.length) { fill(note("Nothing is shared. New share makes a link to an artefact or a folder; you can end it at any time.")); return; }
      fill(el("div", { class: "shlist" }, d.shares.map((s) => el("button", { type: "button", class: `shrow ${s.status}`, onclick: () => detail(s.share) },
        el("div", { class: "l1" }, el("span", { class: "shlabel" }, s.label || s.share), chip(s.status)),
        el("div", { class: "l2" }, s.kind === "people" ? `${s.people.join(", ")} · ` : "", s.what, s.hidden ? ` · ${s.hidden} hidden` : ""),
        el("div", { class: "l3" }, s.status === "active" ? (s.expires ? until(s.expires) : "until revoked") : s.status === "revoked" ? "revoked" : `ended ${ago(s.expires)}`,
          " · ", s.opened ? `opened ${s.opened}× · last ${ago(s.last_opened)}` : "not opened yet")))));
    }

    async function detail(sid) {
      titleEl.textContent = "Share"; backBtn.hidden = false; newBtn.hidden = true; busy();
      let s, items, log;
      try { [s, items, log] = await Promise.all([api("GET", `shares/${sid}`), api("GET", `shares/${sid}/items`), api("GET", `shares/${sid}/log?limit=200`)]); }
      catch (e) { fail(e); return; }
      const act = async (fn) => { try { await fn(); } catch (e) { if (e.status === 409) { detail(sid); return; } alert(`Couldn't: ${e.message}`); } };
      const linkBox = el("div", { class: "shlink" });
      const showLink = (url) => linkBox.replaceChildren(el("input", { class: "shurl", readonly: "", value: url, onfocus: (e) => e.target.select() }),
        copyButton(() => url, "Copy the link"));
      const active = s.status === "active", people = s.kind === "people";
      const ext = ttlSel("30d", people);
      const path = s.scope.type === "path";
      const sec = (t, ...kids) => el("section", { class: "shsec" }, el("h3", {}, t), ...kids);
      fill(
        el("div", { class: "shtop" }, el("div", { class: "l1" }, el("span", { class: "shlabel big" }, s.label || s.share), chip(s.status),
          s.gone ? el("span", { class: "shchip gone" }, "show deleted") : null),
          el("div", { class: "l2" }, s.what), el("div", { class: "l2" }, `made ${when(s.created)}${s.by && s.by !== "cli" ? ` by ${s.by}` : ""} · ${s.versions ? "every version" : "current versions only"}`)),
        active && !people ? sec("Link", linkBox,
          el("div", { class: "shacts" },
            el("button", { type: "button", class: "shbtn", onclick: () => act(async () => showLink((await api("GET", `shares/${sid}/link`)).url)) }, ico("link", 14), " Show the link"),
            el("button", { type: "button", class: "shbtn", onclick: () => act(async () => {
              if (!confirm("Make a new link? The link you've given out stops working.")) return;
              showLink((await api("POST", `shares/${sid}/relink`)).url);
            }) }, ico("rotate-ccw", 14), " New link"))) : null,
        people ? sec(`Who (${s.people.length})`,
          el("p", { class: "shp muted" }, "Only these people: each signs in with a code emailed to them. Send them the address below; anyone else who signs in sees nothing."),
          active ? (() => { setTimeout(() => act(async () => showLink((await api("GET", `shares/${sid}/link`)).url))); return linkBox; })() : null,
          el("div", { class: "shitems" }, s.people.map((e) => el("div", { class: "shitem" }, el("span", { class: "nl" }, e), el("span", {}),
            active && s.people.length > 1 ? el("button", { type: "button", class: "shic", title: "Take them off", "aria-label": `Take ${e} off`,
              onclick: () => act(async () => { if (!confirm(`Take ${e} off this share? They lose access on their next click.`)) return;
                await api("PATCH", `shares/${sid}`, { uninvite: [e] }); detail(sid); }) }, ico("x", 14)) : el("span", {})))),
          active ? (() => {
            const inp = el("input", { class: "shin", placeholder: "Add people: email addresses" });
            return el("div", { class: "shacts", style: "margin-top:8px" }, inp, el("button", { type: "button", class: "shbtn", onclick: () => act(async () => {
              const add = emailsIn(inp.value);
              if (!add.length) { inp.focus(); return; }
              await api("PATCH", `shares/${sid}`, { invite: add }); detail(sid);
            }) }, ico("plus", 14), " Add"));
          })() : null) : null,
        sec("Until", el("p", { class: "shp" }, s.expires ? `${when(s.expires)} (${until(s.expires)})` : "Until you revoke it"),
          active ? el("div", { class: "shacts" }, el("span", {}, "Make it last "), ext,
            el("button", { type: "button", class: "shbtn", onclick: () => act(async () => { await api("PATCH", `shares/${sid}`, { ttl: ext.value }); detail(sid); }) }, "from now")) : null),
        sec(`What it shows (${items.items.filter((x) => !x.hidden).length} of ${items.items.length})`,
          path ? el("p", { class: "shp muted" }, s.scope.live === false ? "A snapshot: later publishes stay out." : "Later publishes into it appear too. The eye hides or shows one.") : null,
          s.scope.type === "collection" ? el("p", { class: "shp muted" }, s.gone ? "The slide show was deleted, so this share shows nothing until it is brought back (Undo)."
            : s.scope.live === false ? "A snapshot: the slides it had when shared, in order. A slide shows its newest version unless it is pinned."
              : "Follows the slide show: your edits, its order and its name reach them on their next load. Unpublished slides stay out.") : null,
          el("div", { class: "shitems" }, items.items.map((x, i) => el("div", { class: `shitem${x.hidden ? " off" : ""}` },
            el("span", { class: "nl", title: x.address }, s.scope.type === "collection" ? `${i + 1}. ${x.title}` : x.title),
            el("span", { class: "muted loc" }, x.v ? `pinned ${x.v.slice(0, 7)}` : x.location || ""),
            path && active ? el("button", { type: "button", class: "shic", title: x.hidden ? "Show it" : "Hide it", "aria-label": `${x.hidden ? "Show" : "Hide"} ${x.title}`,
              onclick: () => act(async () => {
                const byFolder = (s.hide || []).find((h) => h.startsWith("location:") && (x.location === h.slice(9) || x.location.startsWith(h.slice(9) + "/")));
                await api("PATCH", `shares/${sid}`, x.hidden ? { unhide: [byFolder || x.address] } : { hide: [x.address] });
                detail(sid);
              }) }, ico(x.hidden ? "eye-off" : "eye", 15)) : null)))),
        sec(`Who opened it (${log.opened})`,
          el("p", { class: "shp muted" }, people ? "Kept by the site: each page viewed, by whom (their signed-in email; the same person within 15 minutes counts once). A record, not tamper-proof proof."
            : "Kept by the site: each opening of the link and each page viewed (the same viewer within 15 minutes counts once). A record, not tamper-proof proof; a link can't say who someone is."),
          log.events.length ? el("table", { class: "shlog" }, el("tbody", {}, log.events.map((e) => el("tr", {},
            el("td", { title: when(e.at) }, ago(e.at)),
            el("td", {}, e.ev === "open-link" ? "opened the link" : (items.items.find((x) => x.address === e.address) || {}).title
              || (/\/_\/index\.html$|^_\/index\.html$/.test(e.key) ? "the folder page" : e.key)),
            el("td", { class: "muted" }, [e.who && e.who.email, e.ua, e.country].filter(Boolean).join(" · ")))))) : el("p", { class: "shp" }, "Nobody yet.")),
        el("div", { class: "shacts end" },
          active ? el("button", { type: "button", class: "shbtn danger", onclick: () => act(async () => {
            if (!confirm(people ? "Revoke this share? They lose access on their next click." : "Revoke this share? Its link stops working on the next click.")) return;
            await api("POST", `shares/${sid}/revoke`); detail(sid);
          }) }, "Revoke") : null,
          s.status === "revoked" ? el("button", { type: "button", class: "shbtn danger", onclick: () => act(async () => {
            if (!confirm("Forget this share and its access log?")) return;
            await api("DELETE", `shares/${sid}?purge=1`); list();
          }) }, ico("trash-2", 14), " Delete") : null));
    }

    // Making one: what (from where it was asked: a folder, an artefact, this page), a label, how long, versions; a
    // look at what it would show first, then the link.
    function form(preset) {
      titleEl.textContent = "New share"; backBtn.hidden = false; newBtn.hidden = true;
      const choices = preset ? [preset, ...presets.filter((p) => p !== preset && p.label !== preset.label)] : presets;
      if (!choices.length) { fill(note("Open a folder or an artefact to share it.")); return; }
      const what = el("select", { class: "shsel wide" }, choices.map((p, i) => el("option", { value: String(i) }, p.label)));
      const label = el("input", { class: "shin", placeholder: "A name for it (who it's for, or why)" });
      const ttl = ttlSel("7d");
      const peopleOn = !!(ownerMe && ownerMe.people);
      const whoSel = el("select", { class: "shsel wide" }, el("option", { value: "link" }, "Anyone with the link"),
        el("option", { value: "people", disabled: peopleOn ? null : "" }, peopleOn ? "Only these people (they sign in by email)" : "Only these people (set up first: `setup people`)"));
      const emails = el("input", { class: "shin", placeholder: "Their email addresses" });
      const emailsRow = el("label", { class: "shf", hidden: "" }, el("span", {}, "Emails"), emails);
      whoSel.onchange = () => {
        const p = whoSel.value === "people";
        emailsRow.hidden = !p;
        const keep = ttl.value;
        ttl.replaceWith(Object.assign(ttlSel(p ? "30d" : (keep === "never" ? "7d" : keep), p), { className: "shsel" }));
        out.replaceChildren();
      };
      const vers = el("input", { type: "checkbox" }), snap = el("input", { type: "checkbox" });
      const snapText = el("span", {});
      const out = el("div", { class: "shout" });
      const req = (dry) => {
        const p = choices[Number(what.value)];
        const tsel = body.querySelector(".shf select.shsel:not(.wide)") || ttl;
        const people = whoSel.value === "people";
        return { scope: p.scope, label: label.value.trim() || p.name, ttl: tsel.value, versions: vers.checked, snapshot: snap.checked, dry,
          ...(people ? { kind: "people", people: emailsIn(emails.value) } : {}) };
      };
      const look = async () => {
        out.replaceChildren(note("Looking…"));
        try {
          const d = await api("POST", "shares", req(true));
          const slides = d.scope.type === "collection";
          out.replaceChildren(el("p", { class: "shp" }, slides ? `It would show ${d.count} slide${d.count === 1 ? "" : "s"}, in this order (unpublished ones stay out):`
            : `It would show ${d.count} artefact${d.count === 1 ? "" : "s"}:`),
            el("div", { class: "shitems" }, d.items.slice(0, 60).map((x, i) => el("div", { class: "shitem" },
              el("span", { class: "nl" }, slides ? `${i + 1}. ${x.title}` : x.title), el("span", { class: "muted loc" }, x.v ? `pinned ${x.v.slice(0, 7)}` : x.location)))),
            ...(d.count > 60 ? [el("p", { class: "shp muted" }, `and ${d.count - 60} more`)] : []),
            el("div", { class: "shacts" }, el("button", { type: "button", class: "shbtn shgo", onclick: make }, ico("link", 14), " Make the link")));
        } catch (e) { out.replaceChildren(note(`Couldn't: ${e.message}`, true)); }
      };
      const make = async () => {
        try {
          const d = await api("POST", "shares", req(false));
          const box = el("div", { class: "shlink" }, el("input", { class: "shurl", readonly: "", value: d.url, onfocus: (e) => e.target.select() }), copyButton(() => d.url, "Copy the link"));
          const what = d.count === 1 ? "it" : `these ${d.count}`, end = d.expires ? `until ${when(d.expires)}` : "until you revoke it";
          out.replaceChildren(el("p", { class: "shp" }, d.kind === "people"
            ? `Shared with ${d.people.join(", ")}: send them this address. They sign in with a code emailed to them and can open ${what} ${end}.`
            : `Shared: anyone with this link can open ${what} ${end}.`), box,
            el("div", { class: "shacts" }, el("button", { type: "button", class: "shbtn", onclick: () => detail(d.share) }, "Manage it")));
          box.querySelector("input").select();
        } catch (e) { out.replaceChildren(note(`Couldn't: ${e.message}`, true)); }
      };
      const paintSnap = () => {
        const t = choices[Number(what.value)].scope.type;
        snap.closest("label").hidden = t !== "path" && t !== "collection";
        snapText.textContent = t === "collection" ? " Only the slides there now (later edits to the show stay out)" : " Only what's there now (later publishes stay out)";
        out.replaceChildren();
      };
      what.onchange = paintSnap;
      fill(
        el("label", { class: "shf" }, el("span", {}, "What"), what),
        el("label", { class: "shf" }, el("span", {}, "Who"), whoSel),
        emailsRow,
        el("label", { class: "shf" }, el("span", {}, "Name"), label),
        el("label", { class: "shf" }, el("span", {}, "For"), ttl),
        el("label", { class: "shck" }, vers, " Earlier versions too"),
        el("label", { class: "shck" }, snap, snapText),
        el("div", { class: "shacts" }, el("button", { type: "button", class: "shbtn", onclick: look }, "See what it shows")),
        out);
      paintSnap();
      label.focus();
    }
    document.body.append(root);
    panel = {
      open(pre, ps) {
        presets = ps || presets;
        root.hidden = false; document.body.classList.add("sh-open");
        if (pre) form(pre); else list();
      },
    };
    return panel;
  }
  // a folder's or an artefact's share, as the panel's form offers it
  const nodeOf = (bpath) => bpath.split("/").slice(0, -1).join("/");
  function scopeFor(rows, name) {
    const nodes = [...new Set(rows.map((r) => nodeOf(r.bpath)))];
    if (nodes.length !== 1) {
      const segs = nodes.map((n) => n.split("/"));
      const common = segs[0].filter((s, i) => segs.every((x) => x[i] === s)).join("/");
      return { label: `Everything in ${name || common || "the site"}`, name: name || common || "everything", scope: { type: "path", node: common, location: null } };
    }
    const dirs = rows.map((r) => (r.c.location || "").split("/").filter(Boolean).slice(0, -1));
    const loc = dirs[0].filter((s, i) => dirs.every((x) => x[i] === s)).join("/");
    return { label: loc ? `The folder ${loc}` : `Everything in ${nodes[0]}`, name: name || loc || nodes[0], scope: { type: "path", node: nodes[0], location: loc || null } };
  }
  const artPreset = (r) => ({ label: `The artefact “${r.c.title || r.name}”`, name: r.c.title || r.name, scope: { type: "artefact", address: r.bpath } });
  const showPreset = (s) => ({ label: `The slide show “${s.title}”`, name: s.title, scope: { type: "collection", id: s.id } });

  // The recipient's side, under a share link
  if (SHARED) {
    document.body.classList.add("shared");
    const base = location.pathname.slice(0, location.pathname.indexOf(SHARED[0]) + SHARED[0].length);
    const ended = () => {
      if (document.querySelector(".shended")) return;
      dispatchEvent(new Event("sdlc-share-ended"));
      document.body.append(el("div", { class: "shended", role: "alertdialog", "aria-label": "This share has ended" },
        el("div", {}, el("h2", {}, "This share has ended"), el("p", {}, "Ask whoever sent it for a new link."))));
    };
    const check = () => fetch(base + "_info", { cache: "no-store", credentials: "same-origin" })
      .then((r) => { if (r.status === 401) { ended(); return null; } return r.ok ? r.json() : null; }).catch(() => null)
      .then((info) => { if (info && shareInfoHook) shareInfoHook(info); return info; });
    let lastCheck = Date.now();
    shareCheck = () => { if (Date.now() - lastCheck > 10000) { lastCheck = Date.now(); check(); } };  // at most every 10 s
    check().then((info) => {
      if (!info) return;
      // a link share has one root; a people share's page shows every share naming them, so one root each
      const list = info.kind === "people" ? info.shares : [info];
      const roots = list.map((x) => (x.scope.type === "artefact" ? x.scope.address : x.scope.node || ""));
      const ends = list.map((x) => x.expires).filter(Boolean).sort();
      const what = info.kind === "people" ? (list.length === 1 ? list[0].label : `${list.length} shares`) : info.label;
      const bar = el("div", { class: "shbanner", role: "note" }, ico(info.kind === "people" ? "user" : "link", 14),
        el("span", {}, el("strong", {}, "Shared with you"), info.kind === "people" ? ` (${info.who})` : "", what ? ` · ${what}` : "",
          ends.length === list.length && ends.length ? ` · until ${when(ends[ends.length - 1])}` : ""));
      document.body.prepend(bar);
      document.body.classList.add("has-shbanner");
      // the way up stops at what's shared: links above it would only say "not found"
      const inside = (href) => {
        try {
          const p = new URL(href, location.href).pathname;
          if (!p.startsWith(base)) return false;
          const rest = p.slice(base.length).replace(/\/_\/(index\.html)?$/, "").replace(/\/$/, "");
          return roots.some((root) => !root || rest === root || rest.startsWith(root + "/"));
        } catch { return true; }
      };
      const trim = () => document.querySelectorAll(".crumbs a, .where a, .brand").forEach((a) => {
        if (a.getAttribute("href") && !inside(a.href)) a.replaceWith(el("span", { class: "crumb-off" }, a.textContent));
      });
      trim();
      new MutationObserver(trim).observe(document.body, { childList: true, subtree: true });
    });
    setInterval(check, 60000);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) check(); });
  }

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

  // 033: the view an artefact's page was opened from (see renderNode), for its ‹ › buttons
  const TRAIL_KEY = "sdlc-artefacts-trail";
  const DOCW_PRESETS = [720, 900, 1200];  // 033: the document widths ⌥-click and a grabber's double-click cycle through
  const saveTrail = (t) => { try { sessionStorage.setItem(TRAIL_KEY, JSON.stringify(t)); } catch { /* private mode */ } };
  const readTrail = () => { try { const t = JSON.parse(sessionStorage.getItem(TRAIL_KEY)); return t && Array.isArray(t.items) ? t : null; } catch { return null; } };

  // 033: ‹ › swap the page in place (its index.json, then a new render) instead of loading a new one, so the
  // bars stay put and nothing repaints in the default theme. Another depth of address: a plain load.
  let pageStep = null;
  addEventListener("keydown", (e) => {
    if (!pageStep || e.metaKey || e.ctrlKey || e.altKey || e.shiftKey || (e.key !== "ArrowLeft" && e.key !== "ArrowRight")) return;
    if (e.target.closest && e.target.closest("input, textarea, select, [contenteditable], .tablewrap, .shpanel, [role=dialog]")) return;
    e.preventDefault(); pageStep(e.key === "ArrowLeft" ? -1 : 1);
  });
  let stepping = 0;
  function stepPage(href) {
    const depth = (p) => p.split("/").filter(Boolean).length;
    if (depth(href) !== depth(location.pathname)) { location.replace(href); return; }
    const n = ++stepping;
    fetch(href + "index.json", { cache: "no-store" })
      .then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
      .then((data) => {
        if (n !== stepping || data.kind !== "artefact") { if (n === stepping) location.replace(href); return; }
        const tab = location.hash === "#details" ? "#details" : "";
        history.replaceState(history.state, "", href + tab);
        app.replaceChildren(renderArtefact(data));
      })
      .catch(() => { if (n === stepping) location.replace(href); });
  }

  function renderArtefact(a) {
    document.title = docTitle(a.title || a.id);
    const versions = [...(a.versions || [])].reverse().sort((x, y) => (y.at || "").localeCompare(x.at || "")); // newest first; ties keep publish order
    const verUrl = (v, file = "") => at("_v", a.path, v.commit) + "/" + file;
    // A PDF artefact's index.html is a wrapper page (title, download link, the PDF embedded) for people
    // opening its URL directly. In here, frame the PDF itself, or it shows as a frame within a frame.
    const pdfOf = (files) => a.artefact_kind === "pdf" ? (files || []).find((f) => f.toLowerCase().endsWith(".pdf")) : null;
    const pdf = pdfOf(a.files);
    const currentUrl = pdf ? at(a.path, pdf) : at(a.path) + "/";
    const frame = el("iframe", { class: `preview${pdf ? " pdf" : ""}`, src: a.unpublished ? "about:blank" : currentUrl, title: "preview" });
    if (!a.unpublished) calmFrame(frame);  // 033: hidden until themed, so a step never flashes light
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
        el("td", { class: "vthumb" }, picture({ ...thumbFields(v), type: a.artefact_kind, kind: "artefact" }, "small")),
        el("td", {}, el("a", { href: verUrl(v), target: "_blank" }, el("code", {}, v.commit)), v.commit === a.current ? el("span", { class: "tag on" }, "current") : null),
        el("td", {}, v.subject || ""),
        el("td", {}, when(v.at)),
        el("td", {}, v.by || ""),
        el("td", { class: "num" }, size(v.size)),
        el("td", {}, src ? el("a", { href: verUrl(v, src), download: "" }, src) : "",
          " ", copyButton(() => new URL(verUrl(v), location.href).href, `Copy the link to ${v.commit.slice(0, 7)}`)));
    });
    const cmp = el("button", { disabled: true, onclick: showCompare }, "Compare the two selected");

    // VS Code style, keeping the page's own layout: a top bar (Back, then where it is) and the status bar.
    // Back returns to the index page it was opened from, as it was left (its view, folder and search live in
    // its address and this browser); opened directly, it goes to the artefact's folder page.
    document.body.classList.add("page");
    const parent = viewerOf((a.path || PATH).split("/").slice(0, -1).join("/"));
    const cameFromHere = () => {
      try { return history.length > 1 && !!document.referrer && new URL(document.referrer).origin === location.origin; } catch { return false; }
    };
    const back = el("a", { class: "back", href: parent, title: "Back to the index", onclick: (e) => {
      if (cameFromHere()) { e.preventDefault(); history.back(); }
    } }, el("span", { class: "barrow", "aria-hidden": "true" }, "←"), "Back");
    const shareA = el("button", { type: "button", class: "shbtn", hidden: "", title: "Share it with someone: a link you can end at any time",
      onclick: () => sharesPanel().open({ label: `The artefact “${a.title || a.id}”`, name: a.title || a.id, scope: { type: "artefact", address: a.path || PATH } }, []) },
      ico("share-2", 14), " Share…");
    if (!a.unpublished && !a.deleted) isOwner().then((ok) => { shareA.hidden = !ok; });
    const slideA = a.deleted ? null : slideBtn([a.path || PATH], `“${a.title || a.id}”`, "shbtn");
    if (slideA) slideA.append(el("span", { class: "lbl" }, " Add to slide show"));
    shareA.lastChild.replaceWith(el("span", { class: "lbl" }, " Share…"));
    // 033: ‹ › step through the view this page was opened from (its artefacts, in the order it showed them),
    // replacing this page in the history so Back still returns to that view. None: opened some other way.
    const trail = readTrail(), here = location.pathname;
    const pos = trail ? trail.items.findIndex((t) => t.href === here) : -1;
    const stepTo = (d) => { const t = pos >= 0 ? trail.items[pos + d] : null; if (t) stepPage(t.href); };
    const stepBtn = (d) => {
      const t = pos >= 0 ? trail.items[pos + d] : null, what = d < 0 ? "Previous" : "Next";
      return el("button", { type: "button", class: "stepbtn", disabled: !t, "aria-label": `${what} artefact`,
        title: t ? `${what} in ${trail.label} (${d < 0 ? "←" : "→"}): ${t.title}` : `No ${what.toLowerCase()} artefact in ${trail.label}`,
        onclick: () => stepTo(d) }, ico(d < 0 ? "chevron-left" : "chevron-right", 16));
    };
    const stepper = pos < 0 ? null : el("span", { class: "stepper" },
      stepBtn(-1), el("span", { class: "steppos", tabindex: "0", "aria-haspopup": "true" }, `${pos + 1} / ${trail.items.length}`), stepBtn(1));
    // 038: hovering the count (or focusing it) shows the view's artefacts as a strip of tiny thumbnails under the
    // bar, this one marked and centred; a click jumps there (in place, as ‹ › do). Built on first show.
    if (stepper) {
      const count = stepper.querySelector(".steppos");
      let strip = null, showT = 0, hideT = 0;
      const build = () => {
        const row = el("div", { class: "pstrip-row" }, trail.items.map((t, i) => el("button", {
          type: "button", class: `pstrip-i${i === pos ? " on" : ""}`, title: `${i + 1}. ${t.title}`, "aria-label": `Open ${t.title}`,
          "aria-current": i === pos ? "true" : null, onclick: () => { hide(true); if (i !== pos) stepPage(t.href); } },
          picture({ ...(t.t || {}), type: t.type, kind: "artefact" }, "tiny"))));
        strip = el("div", { class: "pstrip", role: "dialog", "aria-label": `The artefacts in ${trail.label}`, hidden: "" },
          el("div", { class: "pstrip-head" }, `${trail.label} · ${pos + 1} of ${trail.items.length}`), row);
        strip.addEventListener("pointerenter", () => clearTimeout(hideT));
        strip.addEventListener("pointerleave", () => hide());
        strip.addEventListener("keydown", (e) => { if (e.key === "Escape") { hide(true); count.focus(); } });
        document.body.append(strip);
        const mo = new MutationObserver(() => { if (!count.isConnected) { strip.remove(); mo.disconnect(); } });  // a step re-renders
        mo.observe(app, { childList: true });
      };
      const show = () => {
        clearTimeout(hideT);
        if (!strip) build();
        if (!strip.hidden) return;
        strip.hidden = false;
        const on = strip.querySelector(".pstrip-i.on"), row = strip.querySelector(".pstrip-row");
        if (on) row.scrollLeft = on.offsetLeft - (row.clientWidth - on.offsetWidth) / 2;
      };
      const hide = (now) => { clearTimeout(showT); clearTimeout(hideT); if (!strip) return; if (now) strip.hidden = true; else hideT = setTimeout(() => { strip.hidden = true; }, 300); };
      count.addEventListener("pointerenter", () => { clearTimeout(hideT); showT = setTimeout(show, 150); });
      count.addEventListener("pointerleave", () => hide());
      count.addEventListener("focus", show);
      count.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === "ArrowDown") { e.preventDefault(); show(); const on = strip.querySelector(".pstrip-i.on"); if (on) on.focus(); } if (e.key === "Escape") hide(true); });
    }
    pageStep = stepper ? stepTo : null;
    if (cameFromHere() && trail) back.title = `Back to ${trail.label}`;
    const tabSlot = el("div", { class: "ptabs", role: "tablist", "aria-label": "Preview or details" });
    const topBar = el("header", { class: "pagebar" },
      el("div", { class: "pb-left" }, back, crumbs(a.path)),
      el("div", { class: "pb-doc" }, el("h1", { class: "with-star", title: a.title || a.id }, el("span", { class: "pt" }, a.title || a.id), starBtn(a.path || PATH)), tabSlot),
      el("div", { class: "pb-right" }, stepper, slideA, shareA));
    const kind = typeOf({ type: a.artefact_kind, kind: "artefact" });
    const statusBar = el("footer", { class: "statusbar" },
      el("div", { class: "sb-left" },
        el("span", { class: "sb-where" }, a.path || PATH),
        el("span", {}, `${versions.length} version${versions.length === 1 ? "" : "s"}`),
        a.deleted ? el("span", {}, "deleted") : a.unpublished ? el("span", {}, "unpublished") : a.current ? el("span", { title: "The current version" }, ico("git-commit-horizontal", 14), ` ${a.current.slice(0, 7)}`) : null),
      el("div", { class: "sb-right" },
        el("span", {}, kind.label),
        a.updated ? el("span", { title: when(a.updated) }, `published ${ago(a.updated) || when(a.updated)}`) : null));
    requestAnimationFrame(() => statusBar.querySelector(".sb-right").prepend(viewerChip()));
    requestAnimationFrame(() => statusBar.querySelector(".sb-right").append(themeBtn));

    // 033: two tabs under the bar. Preview: the artefact, the full height of the window. Details: everything else.
    // The tab is kept in the address (#details), so a reload or a link keeps it.
    const canPreview = !a.unpublished;
    const details = el("main", { class: "pdetails", id: "pdetails", role: "tabpanel", "aria-labelledby": "ptab-details" },
      a.description ? el("p", { class: "lede" }, a.description) : null,
      el("div", { class: "infoline" },
        el("p", { class: "muted" },
          a.deleted ? `Deleted ${short(a.deleted)}: off the site and out of the registry; every version below is still kept, and \`artefacts.py restore\` brings it back. `
            : a.unpublished ? "Unpublished (every version below is still kept). " : null,
          `${typeOf({ type: a.artefact_kind, kind: "artefact" }).label}${a.location || a.source ? ` · ${a.location || a.source}` : ""} · ${versions.length} version${versions.length === 1 ? "" : "s"} · updated ${when(a.updated)}`,
          a.feature ? ` · feature ${a.feature}` : "",
          ...(Array.isArray(a.tags) ? a.tags : []).map((t) => el("a", { class: "tag t",
            href: `${viewerOf(a.path.split("/").slice(0, -1).join("/"))}?q=${encodeURIComponent("#" + t)}`,
            title: `Everything tagged #${t} in this folder` }, `#${t}`)),
          (a.moves || []).length ? el("span", { class: "moves", title: a.moves.map((m) => `${when(m.at)}: ${m.from} → ${m.to}`).join("\n") },
            ` · moved ${a.moves.length}×, last ${when(a.moves[a.moves.length - 1].at)}`) : null)),
      a.unpublished ? null : el("p", { class: "files" }, "Files: ", (a.files || []).map((f) =>
        el("a", { href: at(a.path, f), target: "_blank" }, el("code", {}, f)))),
      el("h2", {}, "Versions"),
      el("div", { class: "tablewrap" }, el("table", {},
        el("thead", {}, el("tr", {}, el("th", {}, ""), el("th", {}, ""), el("th", {}, "Commit"), el("th", {}, "Subject"), el("th", {}, "Published"), el("th", {}, "By"), el("th", {}, "Size"), el("th", {}, ""))),
        el("tbody", {}, rows))),
      el("p", {}, cmp),
      compare,
      inspector(a, versions));
    const previewPane = canPreview ? el("main", { class: "ppreview", id: "ppreview", role: "tabpanel", "aria-labelledby": "ptab-preview" }, frame) : null;
    const tabBtn = (key, label, panel) => el("button", { type: "button", class: "ptab", id: `ptab-${key}`, role: "tab",
      "aria-controls": panel ? panel.id : null, disabled: !panel, onclick: () => pick(key, true) }, ...label);
    const tPreview = tabBtn("preview", [ico("eye", 14), el("span", { class: "lbl" }, " Preview")], previewPane);
    const tDetails = tabBtn("details", [ico("info", 14), el("span", { class: "lbl" }, " Details"), el("span", { class: "ptn" }, String(versions.length))], details);
    tDetails.title = `The description, files and ${versions.length} version${versions.length === 1 ? "" : "s"}`;
    const shell = el("div", { class: "pageshell" });
    function pick(key, user) {
      const k = key === "details" || !canPreview ? "details" : "preview";
      tPreview.setAttribute("aria-selected", String(k === "preview")); tDetails.setAttribute("aria-selected", String(k === "details"));
      if (previewPane) previewPane.hidden = k !== "preview";
      details.hidden = k !== "details";
      document.body.classList.toggle("ptab-preview", k === "preview");
      if (user) history.replaceState(history.state, "", k === "details" ? "#details" : location.pathname + location.search);
    }
    // 033: the preview's own light / dark, and its width (the window, or the document column), both remembered
    const PV_KEY = "sdlc-artefacts-preview";
    let pv = {}; try { pv = JSON.parse(localStorage.getItem(PV_KEY)) || {}; } catch { /* none */ }
    const savePv = () => { try { localStorage.setItem(PV_KEY, JSON.stringify(pv)); } catch { /* private mode */ } };
    const pvTheme = el("button", { type: "button", class: "pvbtn", onclick: () => {
      pv.theme = (frame.dataset.theme || (dark() ? "dark" : "light")) === "dark" ? "light" : "dark";
      if (pv.theme === (dark() ? "dark" : "light")) delete pv.theme;  // back to the viewer's: follow it again
      savePv(); paintPv();
    } });
    const pvWidth = el("button", { type: "button", class: "pvbtn", onclick: (e) => {
      if (e.altKey) { pv.doc = true; cycleDocw(); } else pv.doc = !pv.doc;  // ⌥-click: the next preset width
      savePv(); paintPv();
    } });
    function paintPv() {
      if (pv.theme) frame.dataset.theme = pv.theme; else delete frame.dataset.theme;
      themeFrame(frame);
      const t = frame.dataset.theme || (dark() ? "dark" : "light"), own = !!pv.theme;
      pvTheme.replaceChildren(ico(t === "dark" ? "moon" : "sun", 15));
      pvTheme.classList.toggle("on", own);
      pvTheme.title = pvTheme.ariaLabel = `Preview in ${t === "dark" ? "light" : "dark"} mode` +
        (own ? ` (it is in ${t} mode, not the viewer's; click again to follow the viewer)` : ` (it follows the viewer: ${t})`);
      if (previewPane) previewPane.classList.toggle("docw", !!pv.doc);
      topBar.classList.toggle("nodocw", !pv.doc);  // 034: no width grabbers in the bar while the preview is full width
      pvWidth.replaceChildren(ico(pv.doc ? "move-horizontal" : "file-text", 15));
      pvWidth.title = pvWidth.ariaLabel = (pv.doc ? "Preview the full width of the window" : "Preview at the document's width") +
        ` (${/Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent) ? "⌥" : "Alt"}-click: the next of ${DOCW_PRESETS.join(", ")}px)`;
    }
    if (previewPane) {
      paintPv();
      // the viewer's own theme button, or the system's, changes what "following the viewer" means
      new MutationObserver(() => frame.isConnected && paintPv()).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
      matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => frame.isConnected && paintPv());
    }
    tabSlot.append(...[tPreview, tDetails,  // 037: DOM append writes a null as "null": leave the absent ones out
      previewPane ? el("span", { class: "pvsep" }) : null, previewPane ? pvTheme : null, previewPane ? pvWidth : null,
      a.unpublished ? null : el("a", { class: "expand", href: currentUrl, title: "Open the current version full page", "aria-label": "Open the current version full page" }, expandIcon())].filter(Boolean));
    shell.append(topBar, ...[previewPane, details].filter(Boolean), statusBar);
    // Details' text lines up with the document column of the top bar (the title's left edge), where that is wide enough
    const docEl = topBar.querySelector(".pb-doc");
    // 037: both sides of the bar keep room for the right-hand buttons (at least 300px), so they never run into the
    // document column, which stays centred (the left side's path shortens itself with "…")
    const rightEnd = topBar.querySelector(".pb-right");
    const fitSides = () => {
      const need = [...rightEnd.children].reduce((w, c) => w + c.getBoundingClientRect().width + 4, 0) + 12;
      topBar.style.setProperty("--side", `${Math.ceil(Math.max(300, need))}px`);
    };
    for (const e of rightEnd.children) new ResizeObserver(fitSides).observe(e);
    // 033: a grabber at each edge of the document column (shown while the pointer is over the bar) sets its width,
    // both edges at once as it stays centred; Details and the preview's document width follow. Double-click resets.
    const DOCW_KEY = "sdlc-artefacts-docw", DOCW = 900;
    let docwNow = DOCW;  // what was asked for (the bar may show it narrower)
    const setDocw = (w, save) => {
      w = docwNow = Math.round(Math.max(480, Math.min(2400, w)));
      document.body.style.setProperty("--docw", `${w}px`);
      if (save) { try { if (w === DOCW) localStorage.removeItem(DOCW_KEY); else localStorage.setItem(DOCW_KEY, String(w)); } catch { /* private mode */ } }
      return w;
    };
    try { const w = Number(localStorage.getItem(DOCW_KEY)); if (w) setDocw(w); } catch { /* none */ }
    // ⌥-click on the width button or a double-click on a grabber: the next preset, round again after the widest
    const cycleDocw = () => {
      setDocw(DOCW_PRESETS.find((p) => p > docwNow + 4) || DOCW_PRESETS[0], true);
    };
    const grabber = (side, box) => {  // box: what it is the edge of (the bar's column, or the preview)
      const g = el("div", { class: `docgrab ${side}`, role: "separator", "aria-orientation": "vertical", "aria-label": "Document width",
        title: `Drag to change the document width (double-click: the next of ${DOCW_PRESETS.join(", ")}px)` });
      g.addEventListener("pointerdown", (e) => {
        e.preventDefault(); g.setPointerCapture(e.pointerId);
        const x0 = e.clientX, w0 = box.getBoundingClientRect().width;
        document.body.classList.add("docgrabbing");
        let moved = false;
        const move = (m) => { moved = true; setDocw(w0 + 2 * (side === "r" ? m.clientX - x0 : x0 - m.clientX), false); };
        const up = (u) => {
          g.removeEventListener("pointermove", move); g.removeEventListener("pointerup", up); g.removeEventListener("pointercancel", up);
          document.body.classList.remove("docgrabbing");
          if (moved) setDocw(box.getBoundingClientRect().width, true);  // what it came to (the window may hold it narrower)
        };
        g.addEventListener("pointermove", move); g.addEventListener("pointerup", up); g.addEventListener("pointercancel", up);
      });
      g.addEventListener("dblclick", cycleDocw);
      return g;
    };
    const grabL = grabber("l", docEl), grabR = grabber("r", docEl);
    topBar.append(grabL, grabR);
    // and at the preview's sides, when it is at the document's width (shown while the pointer is over the margin)
    if (previewPane) {
      const pgL = grabber("l", frame), pgR = grabber("r", frame);
      // shown only once the pointer has rested on an edge for 300 ms (and while dragging it)
      for (const g of [pgL, pgR]) {
        let t = 0;
        g.addEventListener("pointerenter", () => { clearTimeout(t); t = setTimeout(() => g.classList.add("show"), 300); });
        g.addEventListener("pointerleave", () => { clearTimeout(t); if (!document.body.classList.contains("docgrabbing")) g.classList.remove("show"); });
        g.addEventListener("lostpointercapture", () => { if (!g.matches(":hover")) g.classList.remove("show"); });
      }
      previewPane.append(pgL, pgR);
      const ro = new ResizeObserver(() => {
        const f = frame.getBoundingClientRect(), p = previewPane.getBoundingClientRect(), show = f.width < p.width - 20;
        pgL.hidden = pgR.hidden = !show;
        pgL.style.left = `${Math.round(f.left - p.left) - 14}px`; pgR.style.left = `${Math.round(f.right - p.left) - 2}px`;  // 16px, over the edge
      });
      ro.observe(frame); ro.observe(previewPane);  // the frame moves without resizing when the window does
    }
    new ResizeObserver(() => {
      const r = docEl.getBoundingClientRect(), on = r.width >= 480;
      details.classList.toggle("aligned", on);
      shell.style.setProperty("--docl", `${Math.round(r.left)}px`);
      shell.style.setProperty("--docr", `${Math.round(r.width)}px`);
      const b = topBar.getBoundingClientRect().left;
      grabL.style.left = `${Math.round(r.left - b) - 11}px`; grabR.style.left = `${Math.round(r.right - b) + 2}px`;  // just outside it
    }).observe(docEl);
    pick(location.hash === "#details" ? "details" : "preview");
    return shell;
  }

  // The viewer's version, in the status bar: the one this page loaded (the site's _viewer/version.json when it
  // opened). Hovering it shows a card with its details and a button that checks the site for a newer one.
  const VIEWER_INFO = fetch(`${ROOT}_viewer/version.json`, { cache: "no-store" }).then((r) => r.ok ? r.json() : null).catch(() => null);
  const verName = (v) => v && (v.version || (v.built ? v.built.slice(0, 16).replace(/-/g, ".").replace("T", "-").replace(":", "") : "")) || "";
  function viewerChip() {
    const chip = el("button", { type: "button", class: "sb-ver", "aria-haspopup": "dialog" }, ico("info", 12), " viewer");
    let card = null, hideT = 0, loaded = null, latest = null, checked = null, busy = false;
    VIEWER_INFO.then((v) => { loaded = v; chip.replaceChildren(ico("info", 12), ` viewer ${verName(v) || "?"}`); });
    const newer = () => latest && loaded && latest.sha256 !== loaded.sha256;
    const row = (k, ...v) => el("tr", {}, el("th", {}, k), el("td", {}, ...v));
    const paint = () => {
      if (!card) return;
      const v = loaded || {};
      const status = busy ? el("span", { class: "muted" }, "Checking…")
        : newer() ? el("span", {}, el("strong", {}, "A newer viewer is on the site: "), verName(latest) || latest.sha256.slice(0, 12), " ",
          el("button", { type: "button", class: "btn primary", onclick: () => location.reload() }, "Reload"))
        : checked ? el("span", { class: "muted" }, `Up to date · checked ${when(checked)}`) : null;
      card.replaceChildren(
        el("div", { class: "vc-head" }, el("strong", {}, "Artefacts viewer"), " ", el("code", {}, verName(v) || "version unknown")),
        el("table", { class: "kv" }, el("tbody", {},
          row("Built", v.built ? `${when(v.built)} (${ago(v.built) || v.built})` : "—"),
          row("Commit", v.commit ? el("code", {}, v.commit) : "—"),
          row("Content", v.sha256 ? el("code", { title: v.sha256 }, v.sha256.slice(0, 12)) : "—"),
          row("On this site since", v.at ? `${when(v.at)} (${ago(v.at) || v.at})` : "—"))),
        el("div", { class: "vc-foot" },
          el("button", { type: "button", class: "btn", disabled: busy, onclick: check }, ico("refresh-cw", 13), " Check for updates"),
          status));
      chip.classList.toggle("newer", !!newer());
    };
    async function check() {
      busy = true; paint();
      latest = await fetch(`${ROOT}_viewer/version.json`, { cache: "no-store" }).then((r) => r.ok ? r.json() : null).catch(() => null);
      busy = false; checked = new Date().toISOString(); paint();
    }
    const place = () => {
      const r = chip.getBoundingClientRect();
      card.style.right = Math.max(8, innerWidth - r.right) + "px";
      card.style.bottom = (innerHeight - r.top + 6) + "px";
    };
    const show = () => {
      clearTimeout(hideT);
      if (!card) {
        card = el("div", { class: "vcard", role: "dialog", "aria-label": "Viewer version" });
        card.addEventListener("pointerenter", () => clearTimeout(hideT));
        card.addEventListener("pointerleave", hide);
        document.body.append(card);
        paint();
      }
      place();
    };
    const hide = () => { clearTimeout(hideT); hideT = setTimeout(() => { if (card) { card.remove(); card = null; } }, 250); };
    chip.addEventListener("pointerenter", show);
    chip.addEventListener("pointerleave", hide);
    chip.addEventListener("focus", show);
    chip.addEventListener("blur", (e) => { if (!card || !card.contains(e.relatedTarget)) hide(); });
    chip.addEventListener("click", () => { show(); check(); });
    addEventListener("keydown", (e) => { if (e.key === "Escape" && card) { card.remove(); card = null; } });
    return chip;
  }

  // The Inspector: everything the record holds, and every version's thumbnails (light and dark, each size)
  // with when each was written, for checking what the site has. Closed at first; its state is remembered.
  const INSPECT_KEY = "sdlc-artefacts-inspector";
  function inspector(a, versions) {
    const box = el("details", { class: "inspector" });
    try { box.open = localStorage.getItem(INSPECT_KEY) === "open"; } catch { /* private mode */ }
    const body = el("div", { class: "insp-body" });
    let built = false;
    const build = () => {
      if (built) return;
      built = true;
      const record = { ...a };
      delete record.versions;
      const big = (v) => Array.isArray(v) ? v.length > 6 : v && typeof v === "object";
      const val = (k, v) => {
        if (v === null || v === undefined) return el("span", { class: "muted" }, String(v));
        if (typeof v === "boolean" || typeof v === "number") return el("code", {}, String(v));
        if (typeof v === "string") {
          if (/^\d{4}-\d\d-\d\dT/.test(v)) return el("span", { title: v }, `${when(v)} `, el("span", { class: "muted" }, `(${ago(v) || v})`));
          if (/\/_\/(thumbs|text)/.test(v) || k === "text") return el("a", { href: at(v), target: "_blank" }, el("code", {}, v));
          return el("code", {}, v);
        }
        const json = JSON.stringify(v, null, 1);
        return big(v) ? el("details", {}, el("summary", {}, Array.isArray(v) ? `${v.length} items` : `${Object.keys(v).length} fields`), el("pre", {}, json))
          : el("code", {}, JSON.stringify(v));
      };
      const kv = (o) => el("table", { class: "kv" }, el("tbody", {}, Object.keys(o).sort().map((k) =>
        el("tr", {}, el("th", {}, k), el("td", {}, val(k, o[k]))))));

      // one image: the picture, then its size, bytes and when it was written (the bucket's upload time)
      const cell = (k, label) => {
        if (!k) return el("td", { class: "muted" }, "—");
        const url = at(k);
        const meta = el("div", { class: "insp-meta muted" }, label);
        const img = el("img", { src: url, alt: `${label} thumbnail`, loading: "lazy",
          onload: () => meta.prepend(`${img.naturalWidth}×${img.naturalHeight} · `),
          onerror: () => meta.prepend("missing · ") });
        fetch(url, { method: "HEAD" }).then((r) => {
          const n = +r.headers.get("content-length"), lm = r.headers.get("last-modified");
          if (n) meta.append(` · ${size(n)}`);
          if (lm) meta.append(el("br"), el("span", { title: new Date(lm).toISOString() }, `written ${when(new Date(lm).toISOString())}`));
        }).catch(() => {});
        return el("td", {}, el("a", { href: url, target: "_blank", title: k }, img), meta);
      };
      const darkNote = (v) => v.thumbs_dark === false ? "no dark look (one image for both themes)"
        : v.thumbs_dark === undefined ? "dark copy not checked yet" : null;
      const thumbs = versions.map((v, i) => {
        const n = versions.length - i;
        const light = v.thumbs || {}, dk = v.thumbs_dark && typeof v.thumbs_dark === "object" ? v.thumbs_dark : {};
        return el("section", { class: "insp-ver" },
          el("h4", {}, `v${n} `, el("code", {}, v.commit), v.commit === a.current ? el("span", { class: "tag on" }, "current") : null,
            el("span", { class: "muted" }, ` · published ${when(v.at)}`,
              v.thumbs_at ? ` · thumbnails made ${when(v.thumbs_at)}` : " · thumbnails made: not recorded (see each image's written time)")),
          v.thumbs ? el("table", { class: "insp-thumbs" },
            el("thead", {}, el("tr", {}, el("th", {}, ""), ...["s", "m", "l"].map((z) => el("th", {}, `${{ s: "small", m: "medium", l: "large" }[z]} · ${THUMB_W[z]}w`)))),
            el("tbody", {},
              el("tr", {}, el("th", {}, "Light"), ...["s", "m", "l"].map((z) => cell(light[z], `light ${z}`))),
              el("tr", {}, el("th", {}, "Dark"), ...(darkNote(v) ? [el("td", { colspan: 3, class: "muted" }, darkNote(v))]
                : ["s", "m", "l"].map((z) => cell(dk[z], `dark ${z}`))))))
            : el("p", { class: "muted" }, v.thumb ? "Only the older single image: " : "No thumbnail. ", v.thumb ? el("a", { href: at(v.thumb), target: "_blank" }, el("code", {}, v.thumb)) : null),
          el("details", {}, el("summary", {}, "This version's record"), kv(v)));
      });
      const raw = JSON.stringify(a, null, 1);
      body.append(
        el("h3", {}, "Record"), kv(record),
        el("h3", {}, `Thumbnails · ${versions.length} version${versions.length === 1 ? "" : "s"}`), ...thumbs,
        el("h3", {}, "Raw JSON ", copyButton(() => raw, "Copy the record as JSON")),
        el("details", {}, el("summary", {}, `index.json · ${size(raw.length)}`), el("pre", {}, raw)));
    };
    box.append(el("summary", {}, el("h2", {}, "Inspector"), el("span", { class: "muted" }, " the record, and every thumbnail with when it was made")), body);
    box.addEventListener("toggle", () => {
      if (box.open) build();
      try { localStorage.setItem(INSPECT_KEY, box.open ? "open" : "closed"); } catch { /* private mode */ }
    });
    if (box.open) build();
    return box;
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
  try { const t = localStorage.getItem(THEME_KEY); if (t === "light" || t === "dark") document.documentElement.dataset.theme = t; } catch { /* private mode */ }
  const themeBtn = el("button", { type: "button", class: "theme" });
  // Previews follow the theme: an iframe's prefers-color-scheme comes from its element's color-scheme
  // (set here, and inherited from :root), and the page inside gets data-theme + color-scheme too, for
  // pages that key their colours off either. Same origin, so the viewer can reach in.
  const themeFrame = (f) => {
    const t = f.dataset.theme || (dark() ? "dark" : "light");  // 033: a page's preview can have its own
    f.style.colorScheme = t;
    try {
      const root = f.contentDocument && f.contentDocument.documentElement;
      if (root) { root.dataset.theme = t; root.style.colorScheme = t; }
    } catch { /* not reachable: leave it to color-scheme */ }
  };
  document.addEventListener("load", (e) => { if (e.target.tagName === "IFRAME") themeFrame(e.target); }, true);
  // No white flash: the load event waits for every image and font, and a page painted before it shows in
  // its light default. So a frame stays hidden (over the viewer's own background) until its document
  // exists, is themed at once, and has parsed; then it shows. A slow page shows after 2 s regardless.
  function calmFrame(f) {
    f.classList.add("calm");
    const t0 = performance.now();
    const tick = () => {
      if (!f.isConnected && performance.now() - t0 > 100) return;
      let doc = null;
      try { doc = f.contentDocument; } catch { /* another origin: wait for load */ }
      const real = doc && doc.documentElement && doc.URL !== "about:blank";
      if (real) themeFrame(f);
      if ((real && doc.readyState !== "loading") || performance.now() - t0 > 2000) { f.classList.remove("calm"); return; }
      requestAnimationFrame(tick);
    };
    f.addEventListener("load", () => { themeFrame(f); f.classList.remove("calm"); }, { once: false });
    requestAnimationFrame(tick);
    return f;
  }
  const paintTheme = () => {
    document.querySelectorAll("iframe").forEach(themeFrame);
    document.querySelectorAll("img.timg").forEach((i) => i._thumb && paintThumb(i));  // thumbnails follow the theme
    const d = dark();
    // the installed app's title bar follows the theme the button picked, not only the system's
    for (const m of document.querySelectorAll('meta[name="theme-color"]')) {
      if (!m.dataset.media) m.dataset.media = m.getAttribute("media") || "";
      if (document.documentElement.dataset.theme) { m.removeAttribute("media"); m.content = d ? "#161614" : "#fbfaf7"; }
      else { if (m.dataset.media) m.setAttribute("media", m.dataset.media); m.content = /dark/.test(m.dataset.media) ? "#161614" : "#fbfaf7"; }
    }
    themeBtn.replaceChildren(ico(d ? "sun" : "moon", 16));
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

  // ---- Slides (026): slide shows, each an ordered list of artefact addresses. Kept in this browser, and, for the
  // owner where the site's Worker offers /_owner/collections, once for the whole site (_owner/collections.json): on
  // load, when the tab comes back and after each change the two are merged, the later change winning per show. A
  // deleted show is kept as {id, deleted} so a merge can't bring it back. `kind` leaves room for groups (025.B1).
  const COLL_KEY = "sdlc-artefacts-collections-v1";
  const coll = (() => {
    if (SITE) return Object.fromEntries(Object.entries(SITE.slideshows || {}).map(([id, r]) => [id, { ...r, id }]));  // 028
    if (SHARED) return {};  // 027: a recipient's slide shows come from the share (seedShared), never this browser's own
    try { const v = JSON.parse(localStorage.getItem(COLL_KEY) || "null"); if (v && typeof v === "object" && !Array.isArray(v)) return v; } catch { /* none */ }
    return {};
  })();
  const collWatch = new Set(), collDirty = new Set();
  let collSynced = false, collPushT = 0;
  const saveColl = () => { if (SHARED || SITE) return; try { localStorage.setItem(COLL_KEY, JSON.stringify(coll)); } catch { /* private mode */ } };
  const collStamp = (r) => (r ? Number(r.deleted || r.updated || 0) : -1);
  const collChanged = () => { saveColl(); collWatch.forEach((f) => f()); };
  function mergeColls(remote) {  // returns whether anything here changed
    let changed = false;
    for (const [id, r] of Object.entries(remote || {})) {
      if (!r || typeof r !== "object") continue;
      if (collStamp(r) > collStamp(coll[id])) { coll[id] = r; changed = true; }
      if (collStamp(r) >= collStamp(coll[id])) collDirty.delete(id);
    }
    for (const id of Object.keys(coll)) if (!remote || collStamp(coll[id]) > collStamp(remote[id])) collDirty.add(id);
    if (changed) collChanged();
    return changed;
  }
  const setCollSynced = (on) => { if (on !== collSynced) { collSynced = on; collWatch.forEach((f) => f()); } };
  const pushColls = () => {
    if (!collSynced) return;
    clearTimeout(collPushT);
    collPushT = setTimeout(async () => {
      if (!collDirty.size) return;
      const send = {};
      for (const id of collDirty) if (coll[id]) send[id] = coll[id];
      try { mergeColls((await api("PUT", "collections", { collections: send })).collections); }
      catch (e) { if (e.status === 404 || e.status === 401) setCollSynced(false); }
    }, 400);
  };
  // send what's waiting now (before a share is made of a show only just changed); throws when the site refuses
  async function flushColls() {
    clearTimeout(collPushT);
    if (!collSynced || !collDirty.size) return;
    const send = {};
    for (const id of collDirty) if (coll[id]) send[id] = coll[id];
    mergeColls((await api("PUT", "collections", { collections: send })).collections);
  }
  async function pullColls() {
    if (!(await isOwner())) return;
    try {
      const d = await api("GET", "collections");
      setCollSynced(true);
      mergeColls(d.collections);
      if (collDirty.size) pushColls();
    } catch { setCollSynced(false); }
  }
  if (!SHARED && !SITE && location.protocol !== "file:") {
    setTimeout(pullColls, 0);
    document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") pullColls(); });
  }
  const newCollId = () => "c_" + Array.from(crypto.getRandomValues(new Uint8Array(9)), (b) => "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"[b & 63]).join("");
  const slideShows = () => Object.values(coll).filter((r) => r && !r.deleted && r.kind === "slides").sort((a, b) => b.updated - a.updated);
  const getShow = (id) => { const r = coll[id]; return r && !r.deleted && r.kind === "slides" ? r : null; };
  // edits: each one remembered for undo (per show, this visit), stamped, kept and sent
  const undos = new Map(), redos = new Map();
  const stackOf = (m, id) => { if (!m.has(id)) m.set(id, []); return m.get(id); };
  function putShow(rec, undoable = true) {
    const was = coll[rec.id];
    if (undoable && was && !was.deleted) { stackOf(undos, rec.id).push({ items: was.items, title: was.title, opts: was.opts }); redos.delete(rec.id); }
    coll[rec.id] = { ...rec, updated: Math.max(Date.now(), collStamp(was) + 1) };
    collDirty.add(rec.id);
    collChanged(); pushColls();
    return coll[rec.id];
  }
  function newShow(title, addrs = []) {
    const id = newCollId();
    return putShow({ id, kind: "slides", title: (title || "").trim() || "Untitled slide show", items: addrs.map((a) => ({ a })), opts: {},
      created: new Date().toISOString() }, false);
  }
  const hasAll = (show, addrs) => addrs.every((a) => show.items.some((it) => it.a === a));
  function addToShow(id, addrs, at = null) {
    const s = getShow(id); if (!s) return null;
    const add = addrs.filter((a, i) => addrs.indexOf(a) === i && !s.items.some((it) => it.a === a)).map((a) => ({ a }));
    const items = [...s.items]; items.splice(at == null ? items.length : at, 0, ...add);
    return putShow({ ...s, items });
  }
  const removeFromShow = (id, addrs) => { const s = getShow(id); return s && putShow({ ...s, items: s.items.filter((it) => !addrs.includes(it.a)) }); };
  const removeSlides = (id, idxs) => { const s = getShow(id); return s && putShow({ ...s, items: s.items.filter((_, i) => !idxs.includes(i)) }); };
  function moveSlide(id, from, to) {
    const s = getShow(id); if (!s || from === to || from < 0 || from >= s.items.length) return s;
    const items = [...s.items]; const [it] = items.splice(from, 1);
    items.splice(Math.max(0, Math.min(items.length, to)), 0, it);
    return putShow({ ...s, items });
  }
  const renameShow = (id, title) => { const s = getShow(id); return s && title.trim() && title.trim() !== s.title ? putShow({ ...s, title: title.trim().slice(0, 200) }) : s; };
  const setShowOpts = (id, o) => { const s = getShow(id); return s && putShow({ ...s, opts: { ...(s.opts || {}), ...o } }, false); };
  function deleteShow(id) {
    const was = coll[id];
    coll[id] = { id, deleted: Math.max(Date.now(), collStamp(was) + 1) };
    collDirty.add(id); collChanged(); pushColls();
    return was;
  }
  const restoreShow = (rec) => putShow({ ...rec }, false);
  // 027: a slide fixed to one version (a commit), or following new ones again (null)
  function pinSlide(id, idx, v) {
    const s = getShow(id); if (!s || !s.items[idx]) return s;
    const items = [...s.items]; items[idx] = v ? { a: items[idx].a, v } : { a: items[idx].a };
    return putShow({ ...s, items });
  }
  // Under a share (027): the slide shows shared with them, from the share's _info (a link share has one, a people
  // share one per share naming them), read-only and in memory; each check (every minute) brings the owner's edits
  let shareSeen = false;
  shareInfoHook = (info) => {
    shareSeen = true;
    const list = info.kind === "people" ? info.shares || [] : [info];
    const keep = new Set();
    let changed = false;
    for (const x of list) {
      const c = x && x.collection;
      if (!c || !c.id) continue;
      keep.add(c.id);
      const rec = { id: c.id, kind: "slides", title: c.title || "Slide show", items: Array.isArray(c.items) ? c.items : [], opts: c.opts || {}, created: "", updated: 0 };
      if (JSON.stringify(coll[c.id]) !== JSON.stringify(rec)) { coll[c.id] = rec; changed = true; }
    }
    for (const id of Object.keys(coll)) if (!keep.has(id)) { delete coll[id]; changed = true; }
    if (changed || !list.some((x) => x && x.collection)) collWatch.forEach((f) => f());
  };
  // "Deleted", with Undo; when the show has live shares, they end with it (until Undo brings it back)
  function deletedToast(was, undo) {
    const t = `Deleted “${was.title}”`;
    toast(t, "Undo", undo);
    if (collSynced) api("GET", "shares").then((d) => {
      if ((d.shares || []).some((x) => x.status === "active" && x.scope.type === "collection" && x.scope.id === was.id && x.scope.live !== false)) {
        toast(`${t}: its live shares end too, until you undo`, "Undo", undo);
      }
    }).catch(() => null);
  }
  function undoShow(id, back = false) {
    const from = back ? redos : undos, to = back ? undos : redos;
    const s = getShow(id), st = stackOf(from, id);
    if (!s || !st.length) return false;
    const prev = st.pop();
    stackOf(to, id).push({ items: s.items, title: s.title, opts: s.opts });
    putShow({ ...s, ...prev }, false);
    return true;
  }
  const canUndo = (id, back = false) => stackOf(back ? redos : undos, id).length > 0;

  // a slide's artefact, from anywhere on the site: what the page already loaded, else its folder's index.json
  const slideRecs = new Map();  // address → row ({name, c, bpath, folder}) or null (not found)
  const slideLoads = new Map();
  function slideRec(addr, known) {
    const k = known && known.find((r) => r.bpath === addr);
    if (k) return k;
    if (slideRecs.has(addr)) return slideRecs.get(addr);
    return undefined;  // not yet known: loadSlides fetches it
  }
  function loadSlides(addrs, known, done) {
    const want = addrs.filter((a) => slideRec(a, known) === undefined && !slideLoads.has(a));
    if (!want.length) return;
    const byNode = new Map();
    for (const a of want) { const i = a.lastIndexOf("/"); const n = a.slice(0, i); if (!byNode.has(n)) byNode.set(n, []); byNode.get(n).push(a); }
    const jobs = [...byNode].map(([n, as]) => {
      const job = fetch(at(n, "_", "index.json"), { cache: "no-store" }).then((r) => (r.ok ? r.json() : null)).catch(() => null).then((idx) => {
        for (const a of as) {
          const name = a.slice(n.length + 1), c = idx && idx.children && idx.children[name];
          slideRecs.set(a, c && c.kind === "artefact" ? { name, c, bpath: a, dirs: [], folder: n } : null);
          slideLoads.delete(a);
        }
      });
      for (const a of as) slideLoads.set(a, job);
      return job;
    });
    Promise.all(jobs).then(done);
  }
  const slideUrl = (r) => {
    const file = r.c.type === "pdf" && r.c.source ? r.c.source.split("/").pop() : "";
    if (r.pin && r.pin !== r.c.current) return at("_v", r.bpath, r.pin) + "/" + file;  // 027: a pinned slide's version
    return file ? at(r.bpath, file) : at(r.bpath) + "/";
  };
  const playable = (r) => !!r && !r.c.unpublished && !r.c.deleted;

  // a short note at the bottom of the window, with an action (Undo)
  let toastEl = null, toastT = 0;
  function toast(text, actLabel, act) {
    if (toastEl) toastEl.remove();
    clearTimeout(toastT);
    toastEl = el("div", { class: "toast", role: "status" }, el("span", {}, text),
      act ? el("button", { type: "button", class: "link", onclick: () => { act(); toastEl && toastEl.remove(); toastEl = null; } }, actLabel) : null);
    document.body.append(toastEl);
    toastT = setTimeout(() => { if (toastEl) { toastEl.remove(); toastEl = null; } }, 6000);
  }

  // A small menu beside a button: the items, closed by a choice, Esc or a click elsewhere
  let menuEl = null;
  const closeMenu = () => { if (menuEl) { menuEl.remove(); menuEl = null; } };
  function popMenu(anchor, ...kids) {
    closeMenu();
    menuEl = el("div", { class: "smenu", role: "menu" }, ...kids);
    document.body.append(menuEl);
    const a = anchor.getBoundingClientRect(), m = menuEl.getBoundingClientRect();
    let x = a.left, y = a.bottom + 4;
    if (x + m.width > innerWidth - 8) x = Math.max(8, a.right - m.width);
    if (y + m.height > innerHeight - 8) y = Math.max(8, a.top - m.height - 4);
    Object.assign(menuEl.style, { left: x + "px", top: y + "px" });
    const first = menuEl.querySelector("input, button");
    if (first) first.focus();
    return menuEl;
  }
  document.addEventListener("pointerdown", (e) => { if (menuEl && !menuEl.contains(e.target) && !e.target.closest(".smenu-open")) closeMenu(); }, true);
  document.addEventListener("keydown", (e) => { if (menuEl && e.key === "Escape") { e.preventDefault(); e.stopPropagation(); closeMenu(); } }, true);
  const menuItem = (label, onclick, opts = {}) => el("button", { type: "button", role: opts.check != null ? "menuitemcheckbox" : "menuitem",
    class: `mi${opts.check ? " on" : ""}`, "aria-checked": opts.check != null ? String(!!opts.check) : null, disabled: opts.disabled || null,
    onclick: (e) => { e.preventDefault(); e.stopPropagation(); onclick(e); } },
    opts.check != null ? el("span", { class: "mi-ck" }, opts.check ? ico("check-check", 14) : "") : opts.icon ? el("span", { class: "mi-ck" }, ico(opts.icon, 14)) : null,
    el("span", { class: "mi-l" }, label), opts.hint ? el("span", { class: "mi-h" }, opts.hint) : null);
  // "Add to slide show": the shows, ticked where they hold all of these; a click adds or takes them out
  function slidesMenu(addrs, anchor, what) {
    const paint = () => {
      const shows = slideShows();
      const name = el("input", { type: "text", class: "mi-new", placeholder: "New slide show…", "aria-label": "Name a new slide show",
        onkeydown: (e) => {
          if (e.key === "Enter" && name.value.trim()) {
            const s = newShow(name.value, addrs); closeMenu();
            toast(`Added ${what || "it"} to “${s.title}”`, "Open it", () => openSlideShow(s.id));
          }
        } });
      return [el("div", { class: "mi-head" }, addrs.length > 1 ? `Add ${addrs.length} artefacts to a slide show` : "Add to a slide show"),
        ...shows.map((s) => menuItem(s.title, () => {
          if (hasAll(s, addrs)) { removeFromShow(s.id, addrs); toast(`Taken out of “${s.title}”`); }
          else { addToShow(s.id, addrs); toast(`Added ${what || "it"} to “${s.title}”`, "Open it", () => openSlideShow(s.id)); }
          closeMenu();
        }, { check: hasAll(s, addrs), hint: String(s.items.length) })),
        el("div", { class: "mi-newrow" }, ico("plus", 14), name)];
    };
    popMenu(anchor, ...paint());
  }
  let openSlideShow = (id) => { location.href = viewerOf("") + `?view=slides&show=${encodeURIComponent(id)}`; };  // an index page sets its own
  function slideBtn(addrs, what, cls = "slbtn") {
    if (SHARED) return null;
    return el("button", { type: "button", class: `${cls} smenu-open`, title: "Add to a slide show", "aria-label": `Add ${what || "it"} to a slide show`,
      onclick: (e) => { e.preventDefault(); e.stopPropagation(); slidesMenu(typeof addrs === "function" ? addrs() : addrs, e.currentTarget, what); } },
      ico("presentation", 14));
  }

  // Presenting: full screen (else the whole window), the live page of each playable slide, two frames taking turns
  // so a step never flashes. → Space PageDown Enter next; ← PageUp Backspace back; Home End; a number then Enter;
  // B black; F full screen; Esc leaves. The keys work inside a slide's own page too (same site).
  function presentSlides(recs, start, title, onSlide) {
    const list = recs.map((r, i) => ({ r, i })).filter((x) => playable(x.r));
    const skipped = recs.length - list.length;
    if (!list.length) { toast("Nothing to present: no slide here is published."); return; }
    let k = Math.max(0, list.findIndex((x) => x.i >= start)), typed = "", idleT = 0, fs = false;
    const frames = [0, 1].map(() => el("iframe", { class: "pframe", title: "slide", hidden: "" }));
    const black = el("div", { class: "pblack", hidden: "" });
    const posEl = el("span", { class: "ppos" });
    const ov = el("div", { class: "present", role: "dialog", "aria-modal": "true", "aria-label": `Slide show: ${title}`, tabindex: "-1" },
      ...frames, black,
      el("div", { class: "pbar" },
        el("button", { type: "button", class: "nav", title: "Previous (←)", "aria-label": "Previous", onclick: () => go(k - 1) }, ico("chevron-left", 20)),
        posEl,
        el("button", { type: "button", class: "nav", title: "Next (→)", "aria-label": "Next", onclick: () => go(k + 1) }, ico("chevron-right", 20)),
        skipped ? el("span", { class: "pskip" }, `${skipped} skipped (not published, or not found)`) : null,
        el("button", { type: "button", class: "nav", title: "Full screen (F)", "aria-label": "Full screen", onclick: () => toggleFull() }, ico("maximize-2", 17)),
        el("button", { type: "button", class: "nav", title: "Leave (Esc)", "aria-label": "Leave the slide show", onclick: () => leave() }, ico("x", 18))));
    let cur = 0;  // which frame shows
    const src = (x) => slideUrl(x.r);
    const wire = (f) => {  // the presenter's keys and swipes inside a same-site page
      try {
        const w = f.contentWindow; if (!w || w.__sdlcPresent) return;
        w.__sdlcPresent = true;
        w.addEventListener("keydown", onKey);
        w.addEventListener("mousemove", wake);
        swipe(w);
      } catch { /* another site: the bar still works */ }
    };
    frames.forEach((f) => f.addEventListener("load", () => { themeFrame(f); wire(f); }));
    function paint() {
      const x = list[k], want = src(x);
      const show = frames[cur].dataset.src === want ? cur : frames[1 - cur].dataset.src === want ? 1 - cur : -1;
      const swap = (i) => { frames[i].hidden = false; frames[1 - i].hidden = true; cur = i; preload(); };
      if (show >= 0) swap(show);
      else {
        const n = 1 - cur, f = frames[n];
        f.dataset.src = want; f.src = want;
        let done = false;
        const ready = () => { if (!done) { done = true; swap(n); } };
        f.addEventListener("load", ready, { once: true });
        setTimeout(ready, 1500);
      }
      posEl.textContent = `${k + 1} / ${list.length}`;
      if (onSlide) onSlide(x.i);
      try { const u = new URL(location.href); u.searchParams.set("slide", String(x.i + 1)); u.searchParams.delete("present"); history.replaceState(history.state, "", u); } catch { /* file: pages */ }
    }
    function preload() {  // the next slide, into the frame not showing
      const nx = list[k + 1]; if (!nx) return;
      const f = frames[1 - cur], want = src(nx);
      if (f.dataset.src !== want) { f.dataset.src = want; f.src = want; }
    }
    function go(n) { if (n < 0 || n >= list.length) return; k = n; black.hidden = true; paint(); shareCheck(); }
    function wake() {
      ov.classList.remove("idle"); clearTimeout(idleT);
      idleT = setTimeout(() => ov.classList.add("idle"), 2500);
    }
    function onKey(e) {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      const t = e.target && e.target.tagName;
      if (/INPUT|TEXTAREA|SELECT/.test(t || "") || (e.target && e.target.isContentEditable)) return;
      const key = e.key;
      if (/^[0-9]$/.test(key)) { typed += key; e.preventDefault(); return; }
      if (key === "Enter" && typed) { e.preventDefault(); go(Math.min(list.length, Number(typed)) - 1); typed = ""; return; }
      typed = "";
      if (["ArrowRight", "ArrowDown", " ", "PageDown", "Enter"].includes(key)) { e.preventDefault(); go(k + 1); }
      else if (["ArrowLeft", "ArrowUp", "PageUp", "Backspace"].includes(key)) { e.preventDefault(); go(k - 1); }
      else if (key === "Home") { e.preventDefault(); go(0); }
      else if (key === "End") { e.preventDefault(); go(list.length - 1); }
      else if (key === "b" || key === "B" || key === ".") { e.preventDefault(); black.hidden = !black.hidden; }
      else if (key === "f" || key === "F") { e.preventDefault(); toggleFull(); }
      else if (key === "Escape") { e.preventDefault(); if (!fs) leave(); }
      wake();
    }
    function swipe(target) {
      let x0 = null, y0 = 0;
      target.addEventListener("touchstart", (e) => { if (e.touches.length === 1) { x0 = e.touches[0].clientX; y0 = e.touches[0].clientY; } }, { passive: true });
      target.addEventListener("touchend", (e) => {
        if (x0 === null) return;
        const dx = e.changedTouches[0].clientX - x0, dy = e.changedTouches[0].clientY - y0; x0 = null;
        if (Math.abs(dx) > 60 && Math.abs(dx) > 1.5 * Math.abs(dy)) go(k + (dx < 0 ? 1 : -1));
        wake();
      }, { passive: true });
    }
    const fsEl = () => document.fullscreenElement || document.webkitFullscreenElement;
    function toggleFull() {
      if (fsEl()) { (document.exitFullscreen || document.webkitExitFullscreen).call(document); return; }
      const req = ov.requestFullscreen || ov.webkitRequestFullscreen;
      if (req) { try { const p = req.call(ov); if (p && p.catch) p.catch(() => {}); } catch { /* not allowed: the window it is */ } }
    }
    const onFs = () => { if (fsEl() === ov) fs = true; else if (fs) leave(); };
    function leave() {
      removeEventListener("sdlc-share-ended", leave);
      document.removeEventListener("keydown", onKey, true);
      document.removeEventListener("fullscreenchange", onFs); document.removeEventListener("webkitfullscreenchange", onFs);
      if (fsEl()) { try { (document.exitFullscreen || document.webkitExitFullscreen).call(document); } catch { /* gone */ } }
      ov.remove(); document.body.classList.remove("presenting");
      clearTimeout(idleT);
    }
    addEventListener("sdlc-share-ended", leave);  // 027: revoked while presenting: out of full screen, to the notice
    document.addEventListener("keydown", onKey, true);
    document.addEventListener("fullscreenchange", onFs); document.addEventListener("webkitfullscreenchange", onFs);
    ov.addEventListener("mousemove", wake);
    swipe(ov);
    document.body.append(ov); document.body.classList.add("presenting");
    toggleFull();
    ov.focus();
    paint(); wake();
  }

  fetch(app.dataset.index || "index.json", { cache: "no-store" })
    .then((r) => { if (!r.ok) throw new Error(`index.json: ${r.status}`); return r.json(); })
    .then(async (data) => app.replaceChildren(data.kind === "artefact" ? renderArtefact(data) : await renderNode(data)))
    .catch((err) => app.replaceChildren(el("main", {}, crumbs(PATH), el("h1", {}, "Can't load this node"), el("p", {}, String(err)))));
})();
