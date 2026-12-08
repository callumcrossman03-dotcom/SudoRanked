import { useEffect, useState } from "react";
import { currentTheme, onThemeChangedElsewhere, saveTheme } from "../theme";

// A moon offers dark mode; a sun offers light mode.
const ICONS = {
  light: <path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5Z" />,
  dark: (
    <>
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
    </>
  ),
};

export default function ThemeToggle() {
  const [theme, setTheme] = useState(currentTheme);

  useEffect(() => onThemeChangedElsewhere(setTheme), []);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  const other = theme === "dark" ? "light" : "dark";
  const label = `Switch to ${other} mode`;

  return (
    <button
      type="button"
      className="tab theme-toggle"
      aria-label={label}
      title={label}
      onClick={() => {
        saveTheme(other);
        setTheme(other);
      }}
    >
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        {ICONS[theme]}
      </svg>
    </button>
  );
}
