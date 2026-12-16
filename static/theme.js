"use strict";

/* Apply the saved theme before the stylesheet paints. app.js owns changes
   after startup; this file only prevents a flash of the wrong theme. */
(() => {
  const themes = new Set(["dark", "light", "daemon"]);
  let theme = "dark";
  try {
    const stored = window.localStorage.getItem("loraPicker.theme");
    if (stored && themes.has(stored)) theme = stored;
  } catch (_) {
    /* localStorage may be unavailable; the default is dark. */
  }
  document.documentElement.setAttribute("data-theme", theme);
})();
