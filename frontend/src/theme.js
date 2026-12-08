// Light or dark. Follows the computer's setting until the player chooses, then
// remembers the choice in this browser. index.html applies the same rule before
// the app loads, so a dark page does not flash white.

export const THEME_KEY = "sudorank_theme";
const DARK_QUERY = "(prefers-color-scheme: dark)";

export function chooseTheme(saved, systemPrefersDark) {
  if (saved === "light" || saved === "dark") return saved;
  return systemPrefersDark ? "dark" : "light";
}

export function currentTheme() {
  return chooseTheme(localStorage.getItem(THEME_KEY), window.matchMedia(DARK_QUERY).matches);
}

export function saveTheme(theme) {
  localStorage.setItem(THEME_KEY, theme);
}

// Run `handler` when the computer's setting changes or another tab chooses.
export function onThemeChangedElsewhere(handler) {
  const system = window.matchMedia(DARK_QUERY);
  const refresh = () => handler(currentTheme());
  system.addEventListener("change", refresh);
  window.addEventListener("storage", refresh);
  return () => {
    system.removeEventListener("change", refresh);
    window.removeEventListener("storage", refresh);
  };
}
