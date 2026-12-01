import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertOctagon,
  Bot,
  Camera,
  FileBarChart2,
  FlaskConical,
  LayoutDashboard,
  Map as MapIcon,
  Menu,
  Play,
  Radar,
  RotateCcw,
  Satellite,
  Settings,
  ShieldAlert,
  Truck,
  UploadCloud,
  X,
} from "lucide-react";
import { AresLogo } from "../components/AresLogo";
import { MissionCommanderWidget } from "../components/MissionCommanderWidget";
import { AlertBanner, StatusBadge } from "../components/UI";
import { useIncidentContext } from "../hooks/useIncidentContext";

const NAV_ITEMS = [
  { to: "/app/overview", label: "Overview", icon: LayoutDashboard },
  { to: "/app/activate", label: "Activate Disaster", icon: AlertOctagon },
  { to: "/app/evidence", label: "Evidence Centre", icon: UploadCloud },
  { to: "/app/satellite", label: "Satellite Intelligence", icon: Satellite },
  { to: "/app/uav", label: "UAV Intelligence", icon: Camera },
  { to: "/app/agents", label: "AI Agent Command", icon: Bot },
  { to: "/app/map", label: "Geospatial Command Map", icon: MapIcon },
  { to: "/app/priority", label: "Rescue Priority Radar", icon: Radar },
  { to: "/app/gaps", label: "Rescue Gap Intelligence", icon: ShieldAlert },
  { to: "/app/resources", label: "Resource Deployment", icon: Truck },
  { to: "/app/simulator", label: "What-If Simulator", icon: FlaskConical },
  { to: "/app/reports", label: "Mission Reports", icon: FileBarChart2 },
  { to: "/app/settings", label: "Settings", icon: Settings },
];

export const CommandLayout: React.FC = () => {
  const {
    incidents,
    activeIncidentId,
    activeIncident,
    setActiveIncidentId,
    refreshIncidents,
    launchDemo,
    resetDemo,
    demoBusy,
    backendError,
  } = useIncidentContext();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const navigate = useNavigate();

  const handleLaunchDemo = async () => {
    const id = await launchDemo();
    if (id) navigate("/app/overview");
  };

  return (
    <div className="min-h-screen bg-[#060b14] text-slate-100 flex">
      {/* Skip link for keyboard accessibility */}
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:bg-cyan-400 focus:text-slate-950 focus:px-3 focus:py-1.5 focus:rounded-lg focus:font-semibold"
      >
        Skip to main content
      </a>

      {/* Mobile backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/70 lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Sidebar */}
      <aside
        aria-label="Command Centre Navigation"
        className={`fixed inset-y-0 left-0 z-40 w-64 bg-[#0b1220] border-r border-slate-800/90 flex flex-col transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="p-4 border-b border-slate-800 flex items-center justify-between">
          <NavLink to="/" className="focus:outline-none">
            <AresLogo size="sm" />
          </NavLink>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation menu"
            className="lg:hidden p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto p-3 space-y-1" aria-label="Primary Sidebar">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-lg text-xs font-medium transition-colors ${
                    isActive
                      ? "bg-cyan-500/15 text-cyan-300 border border-cyan-500/35"
                      : "text-slate-300 hover:bg-slate-800/70 hover:text-white border border-transparent"
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-800 space-y-2">
          <button
            type="button"
            disabled={demoBusy}
            onClick={handleLaunchDemo}
            className="w-full flex items-center justify-center gap-2 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-600 px-3 py-2 text-xs font-bold text-slate-950 hover:from-cyan-400 hover:to-blue-500 disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" aria-hidden="true" />
            {demoBusy ? "INITIALIZING DEMO..." : "LAUNCH LIVE DEMONSTRATION"}
          </button>
          <button
            type="button"
            disabled={demoBusy}
            onClick={resetDemo}
            className="w-full flex items-center justify-center gap-2 rounded-lg bg-slate-900 border border-slate-700 px-3 py-1.5 text-xs font-medium text-slate-300 hover:bg-slate-800 disabled:opacity-50"
          >
            <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
            Reset Demo Data
          </button>
        </div>
      </aside>

      {/* Main Content Shell */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 bg-[#0b1220]/95 backdrop-blur border-b border-slate-800 px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation menu"
              className="lg:hidden p-2 rounded-lg border border-slate-700 text-slate-300 hover:bg-slate-800"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="flex items-center gap-2">
              <Activity className="w-4 h-4 text-cyan-400" aria-hidden="true" />
              <label htmlFor="active-incident-select" className="text-xs font-medium text-slate-400">
                Active Incident:
              </label>
              <select
                id="active-incident-select"
                value={activeIncidentId}
                onChange={(e) => setActiveIncidentId(e.target.value)}
                className="rounded-lg bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs text-slate-100 max-w-[260px] sm:max-w-xs"
              >
                {incidents.length === 0 ? (
                  <option value="">No incidents registered</option>
                ) : (
                  incidents.map((inc) => (
                    <option key={inc.id} value={inc.id}>
                      {inc.is_demo ? "[DEMO] " : ""}
                      {inc.id} — {inc.location_name}
                    </option>
                  ))
                )}
              </select>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {activeIncident?.is_demo && <StatusBadge label="DEMO SYNTHETIC DATA" tone="demo" />}
            {activeIncident && (
              <StatusBadge label={activeIncident.activation_stage} tone="info" />
            )}
          </div>
        </header>

        <main id="main-content" className="flex-1 p-4 sm:p-6 max-w-7xl w-full mx-auto space-y-6">
          {backendError && (
            <AlertBanner tone="critical" title="Backend Connection Error">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span>{backendError}</span>
                <button
                  type="button"
                  onClick={() => refreshIncidents()}
                  className="rounded-lg bg-red-500/25 border border-red-400/50 px-3 py-1 text-xs font-semibold text-red-100 hover:bg-red-500/40"
                >
                  Retry Connection
                </button>
              </div>
            </AlertBanner>
          )}
          <Outlet />
        </main>

        <footer className="border-t border-slate-800/80 bg-[#0b1220]/70 px-4 py-3 text-[11px] text-slate-400 flex flex-wrap items-center justify-between gap-2">
          <span>
            PROTOTYPE WARNING: ARES AI is a decision-support prototype and NOT a replacement for trained emergency responders or official emergency coordination.
          </span>
          <span className="font-mono text-slate-500">ARES AI • PROMPTWARS × TECHSPARK</span>
        </footer>
      </div>

      <MissionCommanderWidget />
    </div>
  );
};
