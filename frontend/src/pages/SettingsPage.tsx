import React, { useEffect, useState } from "react";
import { RefreshCw, Server, ShieldCheck } from "lucide-react";
import { AlertBanner, SectionHeader, StatusBadge } from "../components/UI";
import { api } from "../services/api";
import type { IntegrationStatus } from "../types/ares";

export const SettingsPage: React.FC = () => {
  const [integrations, setIntegrations] = useState<IntegrationStatus[]>([]);
  const [testing, setTesting] = useState(false);

  useEffect(() => {
    api.getIntegrations().then(setIntegrations).catch(() => {});
  }, []);

  const handleTest = async () => {
    setTesting(true);
    try {
      const res = await api.testIntegrations();
      setIntegrations(res);
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="space-y-6">
      <SectionHeader
        title="System Integrations & Security Settings"
        subtitle="Live connectivity diagnostics for Google Gemini, Google Maps Platform, Google Earth Engine, and YOLO vision weights."
        actions={
          <button
            type="button"
            disabled={testing}
            onClick={handleTest}
            className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-4 py-2 text-xs font-bold text-slate-950 disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${testing ? "animate-spin" : ""}`} />
            {testing ? "Testing Live APIs..." : "Test Live Connections"}
          </button>
        }
      />

      <AlertBanner tone="info" title="Credential Protection Policy">
        All external API keys (GEMINI_API_KEY, GOOGLE_MAPS_API_KEY, GOOGLE_APPLICATION_CREDENTIALS) remain strictly inside backend environment variables and are never exposed to the browser client. All features remain operational via verified fallbacks when external keys are absent.
      </AlertBanner>

      <div className="grid md:grid-cols-2 gap-4">
        {integrations.map((item) => (
          <article key={item.integration_key} className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Server className="w-4 h-4 text-cyan-400" />
                <h2 className="text-sm font-bold text-slate-100">{item.display_name}</h2>
              </div>
              <StatusBadge
                label={item.connected ? "CONNECTED" : item.configured ? "CONFIGURED / UNVERIFIED" : "FALLBACK ACTIVE"}
                tone={item.connected ? "verified" : item.configured ? "warning" : "info"}
              />
            </div>
            <p className="text-xs text-slate-300 font-mono">{item.status_message}</p>
            {item.last_checked_at && (
              <p className="text-[11px] text-slate-500">Last tested: {new Date(item.last_checked_at).toLocaleString()}</p>
            )}
          </article>
        ))}
      </div>

      <section className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-2 text-xs text-slate-300">
        <h2 className="text-sm font-bold text-slate-100 flex items-center gap-2">
          <ShieldCheck className="w-4 h-4 text-emerald-400" />
          Configuring External Google Cloud APIs
        </h2>
        <p>
          Edit <code className="text-cyan-300">backend/.env</code> (copied from <code className="text-cyan-300">backend/.env.example</code>) with:
        </p>
        <pre className="rounded-lg bg-slate-950 border border-slate-800 p-3 font-mono text-[11px] text-slate-200 overflow-x-auto">
{`GEMINI_API_KEY=your_gemini_key
GEMINI_MODEL=gemini-2.5-flash
GOOGLE_MAPS_API_KEY=your_maps_platform_key
EARTH_ENGINE_ENABLED=true
GOOGLE_CLOUD_PROJECT=your_gcp_project
GOOGLE_APPLICATION_CREDENTIALS=/path/to/service-account.json`}
        </pre>
      </section>
    </div>
  );
};
