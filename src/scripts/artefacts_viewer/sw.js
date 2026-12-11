// The artefacts viewer's service worker (024): Web Push banners, also with the viewer closed. It has no fetch
// handler, so pages, caching and shared links work exactly as without it. The Worker sends it Apple's Declarative
// Web Push JSON ({web_push: 8030, notification: {title, body, navigate, tag}, sdlc: {ev, thumb}}): on iOS 18.4+ the
// banner shows from that alone if this fails; everywhere else this shows it.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));

const APP_ICON = new URL("icon-192.png", self.location).href;

async function iconFor(thumb) {
  if (!thumb) return APP_ICON;
  const url = new URL(thumb, self.registration.scope).href;
  try {
    const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 3000);
    const r = await fetch(url, { credentials: "same-origin", signal: ctl.signal, redirect: "manual" });
    clearTimeout(t);
    return r.ok && (r.headers.get("content-type") || "").startsWith("image/") ? url : APP_ICON;
  } catch { return APP_ICON; }
}

self.addEventListener("push", (e) => e.waitUntil((async () => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch { /* not ours: still show something, never a silent push */ }
  const n = d.notification || { title: "Artefacts", body: "Something changed." };
  const sd = d.sdlc || {};
  const wins = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
  for (const c of wins) c.postMessage({ type: "sdlc-push", ev: sd.ev || null, test: !!sd.test });  // open viewers look now
  const focused = wins.some((c) => c.focused);
  // always a notification (iOS takes the permission away after pushes that show nothing); quiet when the viewer is
  // in front, where its own card shows the change
  await self.registration.showNotification(n.title || "Artefacts", {
    body: n.body || "", tag: n.tag || undefined, icon: await iconFor(sd.thumb), badge: APP_ICON,
    data: { url: n.navigate || self.registration.scope }, silent: focused && !sd.test,
  });
})()));

self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const url = (e.notification.data && e.notification.data.url) || self.registration.scope;
  e.waitUntil((async () => {
    const wins = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    // only a whole tab or window: an artefact's own page shows the artefact in an <iframe> on this origin, and that
    // frame is a window client too; navigating it put the whole viewer inside the page's preview. Prefer the
    // window in front, then one showing the viewer
    const tops = wins.filter((c) => c.frameType !== "nested" && new URL(c.url).origin === new URL(url).origin);
    const here = tops.find((c) => c.focused) || tops.find((c) => new URL(c.url).pathname.includes("/_/")) || tops[0];
    if (here) {
      await here.focus();
      try { await here.navigate(url); return; } catch { /* not controlled by this worker: open one instead */ }
    }
    await self.clients.openWindow(url);
  })());
});
