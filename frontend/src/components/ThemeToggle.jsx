import { useEffect, useState } from "react";

function initialTheme() {
  const saved = localStorage.getItem("theme");
  if (saved) return saved;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export default function ThemeToggle() {
  const [theme, setTheme] = useState(initialTheme);
  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("theme", theme);
  }, [theme]);
  const dark = theme === "dark";
  return (
    <button className="toggle" onClick={() => setTheme(dark ? "light" : "dark")} aria-pressed={dark}>
      {dark ? "Mode jour" : "Mode nuit"}
    </button>
  );
}
