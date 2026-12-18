// Apply the stored theme before first paint (external file so CSP can forbid inline scripts).
try {
  var t = localStorage.getItem("ub.theme");
  var dark = t === "dark" || ((!t || t === "system") && matchMedia("(prefers-color-scheme: dark)").matches);
  if (dark) document.documentElement.classList.add("dark");
} catch (e) {}
