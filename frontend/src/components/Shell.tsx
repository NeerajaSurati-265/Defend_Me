import { useEffect, useRef } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router";
import type { Health } from "../api";
import { useTheme } from "./theme";
import { useLoad } from "./useLoad";

const BANNERS = {
  fake: "Fake AI mode: verdicts are made up for testing and kept apart from your real history.",
  sample: "Sample data: these interviews are examples, not your history.",
  real: null,
};

export function Shell() {
  const [theme, toggleTheme] = useTheme();
  const { data: health } = useLoad<Health>("/health");
  const { pathname } = useLocation();
  const main = useRef<HTMLElement>(null);
  const first = useRef(true);

  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    window.scrollTo(0, 0);
    main.current?.focus();
  }, [pathname]);

  const banner = health && BANNERS[health.mode];
  return (
    <>
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      {banner && <p className="mode-banner">{banner}</p>}
      <header className="topbar">
        <Link to="/" className="wordmark">
          Defend It
        </Link>
        <nav aria-label="Main" hidden={pathname.startsWith("/interviews/")}>
          <ul>
            <li>
              <NavLink to="/" end>
                Home
              </NavLink>
            </li>
            <li>
              <NavLink to="/new">Interview</NavLink>
            </li>
            <li>
              <NavLink to="/growth">Growth</NavLink>
            </li>
            <li>
              <NavLink to="/history">History</NavLink>
            </li>
          </ul>
        </nav>
        <button
          type="button"
          className="icon-button"
          onClick={toggleTheme}
          aria-label={theme === "dark" ? "Use light theme" : "Use dark theme"}
        >
          <svg width="20" height="20" viewBox="0 0 20 20" aria-hidden="true">
            <circle cx="10" cy="10" r="7" fill="none" stroke="currentColor" strokeWidth="1.75" />
            <path d="M10 3a7 7 0 0 1 0 14z" fill="currentColor" />
          </svg>
        </button>
      </header>
      <main id="main" ref={main} tabIndex={-1} className="page">
        <Outlet />
      </main>
    </>
  );
}
