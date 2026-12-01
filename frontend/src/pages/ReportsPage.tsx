import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Download, FileBarChart2, FileSpreadsheet, FileText, MapPin } from "lucide-react";
import { EmptyState, SectionHeader, StatusBadge } from "../components/UI";
import { useIncidentContext } from "../hooks/useIncidentContext";
import { api } from "../services/api";
import type { MissionReport } from "../types/ares";

export const ReportsPage: React.FC = () => {
  const { activeIncidentId, announce } = useIncidentContext();
  const navigate = useNavigate();
  const [reports, setReports] = useState<MissionReport[]>([]);
  const [busy, setBusy] = useState(false);

  const loadReports = useCallback(async () => {
    if (!activeIncidentId) return;
    const list = await api.listReports(activeIncidentId);
    setReports(list);
  }, [activeIncidentId]);

  useEffect(() => {
    loadReports().catch(() => {});
  }, [loadReports]);

  const handleGenerate = async () => {
    if (!activeIncidentId) return;
    setBusy(true);
    try {
      await api.generateReport(activeIncidentId);
      await loadReports();
      announce("Mission report generated in PDF, CSV, and GeoJSON formats.");
    } finally {
      setBusy(false);
    }
  };

  if (!activeIncidentId) {
    return (
      <EmptyState
        title="No Active Incident"
        description="Activate a disaster or launch Demonstration Mode to generate downloadable PDF, CSV, and GeoJSON reports."
        action={
          <button
            type="button"
            onClick={() => navigate("/app/activate")}
            className="rounded-lg bg-cyan-500 px-4 py-2 text-xs font-bold text-slate-950"
          >
            Activate Disaster
          </button>
        }
      />
    );
  }

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Mission Reports & Geospatial Exports"
        subtitle="Generate full incident briefings in PDF, structured detection logs in CSV, and WGS84 [lon, lat] GeoJSON layers."
        actions={
          <button
            type="button"
            disabled={busy}
            onClick={handleGenerate}
            className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-2 text-xs font-bold text-slate-950 disabled:opacity-50"
          >
            <FileBarChart2 className="w-4 h-4" />
            {busy ? "Generating Exports..." : "Generate PDF + CSV + GeoJSON Report"}
          </button>
        }
      />

      {reports.length === 0 ? (
        <EmptyState
          title="No Reports Generated Yet"
          description="Click Generate Report above to compile incident identification, satellite analysis, UAV detections, priority zones, rescue gaps, and agent summaries."
        />
      ) : (
        <div className="space-y-3">
          {reports.map((r) => (
            <article key={r.id} className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-sm font-bold text-slate-100">{r.title}</h2>
                  {r.is_demo && <StatusBadge label="DEMO" tone="demo" />}
                </div>
                <p className="text-xs font-mono text-slate-400">
                  Report ID: {r.id} | Detections: {r.summary_json?.detections_count ?? 0} | Zones: {r.summary_json?.priority_zones_count ?? 0} | GeoJSON Features: {r.summary_json?.geojson_features ?? 0}
                </p>
              </div>

              <div className="flex flex-wrap gap-2">
                <a
                  href={api.downloadReportUrl(r.id, "pdf")}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-red-500/20 border border-red-500/40 px-3 py-2 text-xs font-semibold text-red-200 hover:bg-red-500/30"
                >
                  <FileText className="w-3.5 h-3.5" /> Download PDF
                </a>
                <a
                  href={api.downloadReportUrl(r.id, "csv")}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500/20 border border-emerald-500/40 px-3 py-2 text-xs font-semibold text-emerald-200 hover:bg-emerald-500/30"
                >
                  <FileSpreadsheet className="w-3.5 h-3.5" /> Download CSV
                </a>
                <a
                  href={api.downloadReportUrl(r.id, "geojson")}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-500/20 border border-cyan-500/40 px-3 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/30"
                >
                  <MapPin className="w-3.5 h-3.5" /> Download GeoJSON
                </a>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
};
