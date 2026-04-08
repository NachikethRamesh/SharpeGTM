import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { usePipeline } from "../hooks/usePipelineContext";
import { shutdownServer } from "../api";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/attribution-records", label: "Attribution Records" },
  { to: "/settings", label: "Settings" },
  { to: "/faq", label: "FAQ" },
];

export function Layout() {
  const { banner } = usePipeline();
  const [shuttingDown, setShuttingDown] = useState(false);

  async function handleShutdown() {
    if (!window.confirm("Are you sure you want to logout?")) return;
    setShuttingDown(true);
    try {
      await shutdownServer();
    } catch {
      /* server will close the connection */
    }
  }

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <h2>Sharpe.</h2>
          <p className="sidebar-tagline">Attribution Engine for Smart GTM Teams</p>
        </div>
        <nav className="sidebar-nav">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => `sidebar-link${isActive ? " active" : ""}`}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-footer">
          <button
            className="shutdown-btn"
            onClick={handleShutdown}
            disabled={shuttingDown}
          >
            {shuttingDown ? "Logging out..." : "Logout"}
          </button>
        </div>
      </aside>
      <div className="main-content">
        {banner.text && (
          <div className="main-banner-area">
            <div className={`banner banner-${banner.tone}`}>{banner.text}</div>
          </div>
        )}
        <div className="main-body">
          <Outlet />
        </div>
      </div>
    </div>
  );
}
