// House behaviour for template pages: the theme button, and the thumbnail switch.
//
// Thumbnail: the publisher loads the page as index.html?thumbnail (with reduced motion) and takes a
// 1200x800 screenshot. Here that sets data-thumbnail on <html> and window.ARTEFACT_THUMBNAIL = true,
// before the page draws. A page with animation shows the state to remember it by:
//   CSS:  [data-thumbnail] .chart rect { animation: none; }          (the end state, no motion)
//   JS:   if (window.ARTEFACT_THUMBNAIL) drawFrame(chosenT); else requestAnimationFrame(loop);
// <meta name="artefact:thumbnail" content="poster.png"> uses an image of the page instead.
(function () {
  var root = document.documentElement;
  var thumb = /[?&]thumbnail(=|&|$)/.test(location.search);
  window.ARTEFACT_THUMBNAIL = thumb;
  if (thumb) root.setAttribute("data-thumbnail", "");

  var KEY = "house-theme";
  try { var t = localStorage.getItem(KEY); if (t === "light" || t === "dark") root.dataset.theme = t; } catch (e) { /* private mode */ }
  var dark = function () {
    return root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  };
  var SUN = '<svg viewBox="0 0 20 20"><circle cx="10" cy="10" r="3.6" fill="none" stroke="currentColor" stroke-width="1.7"/><path d="M10 1.8v2.2M10 16v2.2M1.8 10h2.2M16 10h2.2M4.2 4.2l1.6 1.6M14.2 14.2l1.6 1.6M4.2 15.8l1.6-1.6M14.2 5.8l1.6-1.6" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg>';
  var MOON = '<svg viewBox="0 0 20 20"><path d="M16.5 12.6A7 7 0 0 1 7.4 3.5a7 7 0 1 0 9.1 9.1z" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/></svg>';
  var addButton = function () {
    if (thumb || root.hasAttribute("data-no-theme-button") || window.self !== window.top) return; // the viewer has its own
    var b = document.createElement("button");
    b.type = "button"; b.className = "btn house-theme";
    var paint = function () { b.innerHTML = dark() ? SUN : MOON; b.title = dark() ? "Light theme" : "Dark theme"; };
    b.onclick = function () {
      root.dataset.theme = dark() ? "light" : "dark";
      try { localStorage.setItem(KEY, root.dataset.theme); } catch (e) { /* private mode */ }
      paint();
    };
    paint();
    document.body.appendChild(b);
  };
  if (document.body) addButton(); else document.addEventListener("DOMContentLoaded", addButton);
})();
