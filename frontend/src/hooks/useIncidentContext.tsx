import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../services/api";
import type { Incident } from "../types/ares";

interface IncidentContextValue {
  incidents: Incident[];
  activeIncidentId: string;
  activeIncident: Incident | null;
  setActiveIncidentId: (id: string) => void;
  refreshIncidents: (selectId?: string) => Promise<void>;
  launchDemo: () => Promise<string | null>;
  resetDemo: () => Promise<void>;
  loading: boolean;
  demoBusy: boolean;
  backendError: string | null;
  announcement: string;
  announce: (msg: string) => void;
}

const IncidentContext = createContext<IncidentContextValue | null>(null);

export const IncidentProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [activeIncidentId, setActiveIncidentIdState] = useState<string>(
    () => localStorage.getItem("ares_active_incident") || ""
  );
  const [loading, setLoading] = useState(false);
  const [demoBusy, setDemoBusy] = useState(false);
  const [backendError, setBackendError] = useState<string | null>(null);
  const [announcement, setAnnouncement] = useState("");

  const announce = useCallback((msg: string) => {
    setAnnouncement(msg);
  }, []);

  const setActiveIncidentId = useCallback((id: string) => {
    setActiveIncidentIdState(id);
    if (id) localStorage.setItem("ares_active_incident", id);
    else localStorage.removeItem("ares_active_incident");
  }, []);

  const refreshIncidents = useCallback(
    async (selectId?: string) => {
      setLoading(true);
      setBackendError(null);
      try {
        const list = await api.listIncidents(true);
        setIncidents(list);
        if (selectId) {
          setActiveIncidentId(selectId);
        } else if (list.length > 0 && !list.some((i) => i.id === activeIncidentId)) {
          setActiveIncidentId(list[0].id);
        } else if (list.length === 0) {
          setActiveIncidentId("");
        }
      } catch (err: any) {
        const target = import.meta.env.VITE_API_BASE_URL || window.location.origin;
        setBackendError(
          `Cannot connect to ARES AI backend (${target}): ${err?.message || "Network/CORS error"}. If using Render free tier, wait 30-50s for cold-start or verify VITE_API_BASE_URL & CORS_ORIGINS.`
        );
      } finally {
        setLoading(false);
      }
    },
    [activeIncidentId, setActiveIncidentId]
  );

  useEffect(() => {
    refreshIncidents();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const launchDemo = useCallback(async () => {
    setDemoBusy(true);
    setBackendError(null);
    try {
      const res = await api.launchDemo();
      await refreshIncidents(res.incident_id);
      announce("Live flood disaster demonstration launched with synthetic demo data.");
      return res.incident_id;
    } catch (err: any) {
      const target = import.meta.env.VITE_API_BASE_URL || window.location.origin;
      setBackendError(`Demo launch failed (${target}): ${err?.message || "Backend unreachable"}`);
      return null;
    } finally {
      setDemoBusy(false);
    }
  }, [refreshIncidents, announce]);

  const resetDemo = useCallback(async () => {
    setDemoBusy(true);
    try {
      await api.resetDemo();
      await refreshIncidents();
      announce("Demo data reset cleanly.");
    } finally {
      setDemoBusy(false);
    }
  }, [refreshIncidents, announce]);

  const activeIncident = incidents.find((i) => i.id === activeIncidentId) || null;

  return (
    <IncidentContext.Provider
      value={{
        incidents,
        activeIncidentId,
        activeIncident,
        setActiveIncidentId,
        refreshIncidents,
        launchDemo,
        resetDemo,
        loading,
        demoBusy,
        backendError,
        announcement,
        announce,
      }}
    >
      <div className="sr-only" role="status" aria-live="polite">
        {announcement}
      </div>
      {children}
    </IncidentContext.Provider>
  );
};

export function useIncidentContext() {
  const ctx = useContext(IncidentContext);
  if (!ctx) throw new Error("useIncidentContext must be used inside IncidentProvider");
  return ctx;
}
