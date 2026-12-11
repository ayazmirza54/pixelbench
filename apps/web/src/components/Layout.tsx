import { NavLink, Outlet, Link } from "react-router-dom";
import { useEffect, useState } from "react";
import { Trophy, LayoutGrid, Columns2, Play, BookOpen, Settings, Moon, Sun, Menu, X, Code2 } from "lucide-react";
import { Logo, cx } from "./ui";
import { STATIC, REPO_URL } from "../lib/api";

const NAV = [
  { to: "/leaderboard", label: "Leaderboard", icon: Trophy },
  { to: "/arena", label: "Arena", icon: Columns2 },
  { to: "/challenges", label: "Challenges", icon: LayoutGrid },
  { to: "/run", label: "Runner", icon: Play },
  { to: "/methodology", label: "Methodology", icon: BookOpen },
];

export function useTheme() {
  const [theme, setTheme] = useState<string>(() => document.documentElement.dataset.theme ?? "dark");
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);
  return {
    theme,
    set: (t: "dark" | "light" | "system") => {
      localStorage.setItem("pb-theme", t);
      setTheme(t === "system" ? (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark") : t);
    },
  };
}

export default function Layout() {
  const { theme, set } = useTheme();
  const [open, setOpen] = useState(false);
  return (
    <div className="min-h-screen">
      {STATIC && (
        <div className="border-b border-line bg-accent-hl px-5 py-2 text-center text-[12px] text-body">
          Read-only snapshot. The results shown come from mock adapters used to validate the harness, not real models.{" "}
          <a href={REPO_URL} className="text-accent underline underline-offset-2">Run PixelBench yourself →</a>
        </div>
      )}
      <header className="sticky top-0 z-40 border-b border-line bg-bg/85 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-[1440px] items-center gap-6 px-5">
          <Link to="/" className="flex items-center gap-2.5" onClick={() => setOpen(false)}>
            <Logo />
            <span className="text-[15px] font-semibold tracking-tight">PixelBench</span>
            <span className="hidden rounded border border-line px-1.5 font-mono text-[10px] text-faint sm:inline">core-v1</span>
          </Link>
          <nav className="hidden items-center gap-0.5 md:flex">
            {NAV.map((n) => (
              <NavLink
                key={n.to}
                to={n.to}
                className={({ isActive }) =>
                  cx("flex h-8 items-center gap-2 rounded-md px-3 text-[13px] font-medium transition-colors", isActive ? "bg-surface-2 text-fg" : "text-muted hover:text-fg")
                }
              >
                <n.icon size={15} />
                {n.label}
              </NavLink>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-1">
            <button
              aria-label="Toggle theme"
              onClick={() => set(theme === "dark" ? "light" : "dark")}
              className="flex h-8 w-8 items-center justify-center rounded-md text-muted hover:bg-surface-2 hover:text-fg"
            >
              {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            </button>
            <NavLink to="/settings" aria-label="Settings" className={({ isActive }) => cx("flex h-8 w-8 items-center justify-center rounded-md hover:bg-surface-2", isActive ? "text-fg" : "text-muted hover:text-fg")}>
              <Settings size={16} />
            </NavLink>
            <button aria-label="Menu" className="flex h-8 w-8 items-center justify-center rounded-md text-muted md:hidden" onClick={() => setOpen(!open)}>
              {open ? <X size={18} /> : <Menu size={18} />}
            </button>
          </div>
        </div>
        {open && (
          <nav className="border-t border-line px-5 py-2 md:hidden">
            {NAV.map((n) => (
              <NavLink key={n.to} to={n.to} onClick={() => setOpen(false)} className="flex items-center gap-2 py-2 text-sm text-muted">
                <n.icon size={15} /> {n.label}
              </NavLink>
            ))}
          </nav>
        )}
      </header>
      <main className="mx-auto max-w-[1440px] px-5 py-8">
        <Outlet />
      </main>
      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-5 py-6 text-xs text-faint">
          <span className="flex items-center gap-2"><Logo size={14} /> PixelBench — Every pixel counts. Open-source, MIT.</span>
          <span className="flex items-center gap-4">
            <Link to="/methodology" className="hover:text-fg">Methodology</Link>
            <a href={REPO_URL} className="hover:text-fg">GitHub</a>
            <span className="flex items-center gap-1"><Code2 size={13} /> self-hosted</span>
          </span>
        </div>
      </footer>
    </div>
  );
}
