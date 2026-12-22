"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { ChevronDown, RouteIcon, Search } from "./Icons";
import { modules } from "./modules";

export default function DashboardShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const activeHref = pathname === "/" ? "/" : pathname;
  const activeModule = modules.find((module) => module.href === activeHref);
  const isDashboard = activeHref === "/";

  return (
    <div className="dashboard-shell">
      <aside className="sidebar">
        <Link className="brand" href="/" aria-label="RouteWise dashboard">
          <div className="brand-mark"><RouteIcon /></div>
          <span>Route<span>Wise</span></span>
        </Link>
        <nav className="side-nav" aria-label="Main navigation">
          {modules.map(({ href, label, icon: Icon }) => (
            <Link key={href} href={href} className={activeHref === href ? "active" : ""} aria-current={activeHref === href ? "page" : undefined} aria-label={label} title={label}>
              <Icon aria-hidden="true" /><span>{label}</span>
            </Link>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="workspace-note">
            <span className="workspace-dot" />
            <div><strong>Pre-term planning</strong><small>PS-09 workspace</small></div>
          </div>
          <div className="admin-profile">
            <div className="avatar">PS</div>
            <div><strong>School Admin</strong><small>Planning workspace</small></div>
            <ChevronDown aria-hidden="true" />
          </div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div>
            <p className="eyebrow">PS-09 · SCHOOL BUS ROUTE PLANNING</p>
            <h1>{isDashboard ? "Planning dashboard" : activeModule?.label ?? "RouteWise"}</h1>
          </div>
          <div className="top-actions">
            <label className="search-box">
              <Search aria-hidden="true" />
              <input placeholder="Search planning data..." aria-label="Search planning data" />
              <kbd>⌘ K</kbd>
            </label>
            <div className="top-user"><div className="avatar">PS</div><span>School Admin</span></div>
          </div>
        </header>
        {children}
      </main>
    </div>
  );
}
