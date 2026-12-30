"use client";

import { Moon, Sun } from "lucide-react";
import Link from "next/link";

export function Brand() {
  return (
    <Link href="/" className="brand" aria-label="FigmaFlow home">
      <img src="/icon.svg" width="32" height="32" alt="" />
      FigmaFlow
    </Link>
  );
}

export function ThemeSwitch() {
  function toggleTheme() {
    const root = document.documentElement;
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    try { localStorage.setItem("theme", root.dataset.theme); } catch {}
  }

  return (
    <button type="button" className="icon-button theme-switch" onClick={toggleTheme}>
      <Moon size={19} aria-hidden className="moon" />
      <Sun size={19} aria-hidden className="sun" />
      <span className="sr-only">Switch to <span className="moon">dark</span><span className="sun">light</span> mode</span>
    </button>
  );
}
